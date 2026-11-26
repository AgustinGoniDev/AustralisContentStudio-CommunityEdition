#!/usr/bin/env python3
"""
Los parches: tapar una zona de la imagen sin sacar el tramo.

Cuando en la pantalla se ve algo que no puede salir (el nombre de un cliente en
una barra lateral, un correo, una clave), cortar el tramo se lleva tambien lo
que se dice en ese momento, que suele servir. Un parche deja el tramo y tapa
solo el rectangulo donde esta el dato.

Este modulo no decide que tapar. Eso lo declara quien edita, mirando la imagen,
en cortes.json. Aca se valida lo declarado, se lo lleva a cuadros, se arma el
pedazo de filtergraph que lo aplica y el que lo verifica, y se deja la lista de
lo aplicado para que una persona la revise.

COMO SE DECLARA. En cortes.json, en la entrada de cada archivo, en segundos y
pixeles del ORIGINAL (el archivo que entro a analyze), igual que los cortes:

    {"sacar": [[66.8, 73.5]],
     "parches": [
       {"desde": 510.0, "hasta": 620.0,
        "x": 460, "y": 790, "ancho": 200, "alto": 160,
        "motivo": "barra lateral con nombres de clientes"}
     ]}

    desde, hasta   segundos del original. "hasta" acepta "fin"
    x, y           esquina de arriba a la izquierda de la zona
    ancho, alto    tamano de la zona
    motivo         que se tapa, para la lista. Se describe el dato, no se copia
    tipo           "blur" (por defecto) u "opaco"

POR QUE ANTES DEL CORTE. El parche se aplica sobre la imagen de la fuente,
antes de que el grafo la parta en tramos (editar.armar_filtergraph). Cada
cuadro del original sale tapado o no segun su propio numero, asi que no importa
en que tramo termine ni que despues se mueva un corte: no hay nada que
recalcular. Y va en el mismo pase de encode del render, sin una generacion de
mas.

EL REDONDEO ES HACIA AFUERA, al reves que en un corte. Un corte se redondea al
cuadro mas cercano; un parche empieza en el cuadro que contiene a "desde" y
termina en el que contiene a "hasta", y la zona se agranda hasta pixeles pares
(el croma del video va a la mitad de resolucion). Tapar un cuadro o un pixel de
mas no cuesta nada; uno de menos deja el dato a la vista.

LOS DOS TIPOS, y por que hay dos:

  blur    Desenfoque gaussiano (config.PARCHE_SIGMA). Es lo que se usa para un
          nombre o un dato de un cliente: no se lee, y la pantalla sigue
          pareciendo la pantalla.
  opaco   Un rectangulo negro. Es lo que se usa para una credencial (una clave
          SSH, una API key, una contrasena). Un desenfoque deja pasar algo de
          informacion, y hay trabajos publicados que recuperan texto
          desenfocado o pixelado cuando se conoce la fuente; el rectangulo no
          deja pasar nada. Aca no se midio cuanto resiste el desenfoque de
          config.PARCHE_SIGMA: por eso para una credencial no se usa. Y tapar
          no reemplaza lo otro: una credencial que estuvo en pantalla durante
          una grabacion se rota.

COMO ESTA ARMADO EL FILTRO, con lo que se midio el 13/10/2026 en ffmpeg 9.0.1
sobre 596 cuadros de 2560x1440:

  - Por parche: split, crop de la zona, el relleno con enable='between(n,a,b)'
    y overlay de vuelta en el mismo lugar. El enable va en el relleno, que es
    un filtro de una sola entrada y cuenta los cuadros como trim; overlay queda
    siempre prendido y fuera del rango vuelve a pegar la zona tal cual. Medido:
    con un parche en los cuadros 300 a 399, cambian esos 100 cuadros y los
    demas salen identicos al original (PSNR inf).
  - overlay con format=yuv420. Con format=auto convierte el cuadro ENTERO a
    yuva420p en cada cuadro: 1,64 s contra 0,97 s para los mismos 596 cuadros.
  - Los parches van encadenados, cada uno sobre el resultado del anterior. Con
    todos saliendo de la misma copia de la fuente, un parche fuera de su rango
    volveria a pegar la imagen sin tapar arriba de otro que si esta en rango.
  - El costo: cada parche copia el cuadro entero, unos 0,5 ms por cuadro del
    original, este o no en rango (0,64 s sin parche, 0,97 s con uno).
  - Con muchos parches ese costo no suma lineal. Medido el 29/10/2026 con 16
    parches: 13 cuadros por segundo contra 362 sin parches, y un render de 20
    minutos de fuente que no termino en tres horas. Por eso, cuando la fuente
    viene renumerada (que es lo normal), la cadena se arma por tramos: la
    fuente se parte donde empieza o termina un parche y cada tramo lleva solo
    los parches que lo tapan, encadenados igual (_cadena_por_tramos). Medido
    sobre 600 cuadros con parches solapados, uno de un solo cuadro, uno opaco y
    uno hasta el ultimo cuadro: los 600 cuadros salen identicos a la cadena
    continua (mismo framemd5).

LA VERIFICACION esta explicada en editar.psnr_de, que es quien la corre.

Lo usa editar.py (build, render) y ensamblar.py, que lee el registro.
"""

import json
import math
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import config  # noqa: E402

TIPOS = ('blur', 'opaco')

CLAVES = ('desde', 'hasta', 'x', 'y', 'ancho', 'alto', 'motivo', 'tipo')

COLOR_OPACO = 'black'
"""Color del parche de tipo "opaco"."""

MARGEN_CAPTURA = 160
"""Pixeles de contexto que se dejan alrededor de la zona en la captura de un
parche. No es un umbral: es cuanto de la pantalla se ve alrededor, para que se
note si el dato asoma por un costado."""

ANCHO_CAPTURA = 640
"""Ancho maximo, en pixeles, de cada uno de los cuadros de una captura. Con
cinco cuadros al lado, mas que esto da una imagen que no se puede mirar."""

LISTA = 'parches-aplicados.txt'
REGISTRO = 'parches-aplicados.json'


def _correr(comando):
    return subprocess.run(comando, capture_output=True, text=True,
                          encoding='utf-8', errors='replace')


# ---------------------------------------------------------------------------
# De cortes.json a cuadros
# ---------------------------------------------------------------------------

def normalizar(crudo, desde, hasta, info, duracion, donde):
    """Un parche de cortes.json, validado y llevado a cuadros y pixeles pares.

    `desde` y `hasta` llegan ya en segundos: los resuelve editar.leer_parches
    con la misma lectura de rangos que usan los cortes, que es la que entiende
    "fin". `info` es la del archivo en trabajo.json (tamano y fps).

    Todo lo que no cierra corta con el nombre del parche. Una zona que se sale
    del cuadro no se ajusta sola: casi siempre quiere decir que las coordenadas
    se tomaron de una imagen de otro tamano, y entonces el parche entero esta
    en otro lado.
    """
    sobran = sorted(set(crudo) - set(CLAVES))
    if sobran:
        raise RuntimeError(
            f'No entiendo {sobran} en {donde}. Un parche lleva: {", ".join(CLAVES)}.',
        )
    faltan = [clave for clave in ('x', 'y', 'ancho', 'alto', 'motivo') if clave not in crudo]
    if faltan:
        raise RuntimeError(f'Falta {faltan} en {donde}.')

    numeros = {}
    for clave in ('x', 'y', 'ancho', 'alto'):
        valor = crudo[clave]
        if isinstance(valor, bool) or not isinstance(valor, (int, float)) or valor < 0:
            raise RuntimeError(
                f'"{clave}" es {valor!r} en {donde}. Se espera un numero de pixeles del '
                'original, de cero para arriba.',
            )
        numeros[clave] = valor
    if numeros['ancho'] <= 0 or numeros['alto'] <= 0:
        raise RuntimeError(f'{donde}: la zona no tiene tamano. "ancho" y "alto" van en pixeles.')
    ancho_cuadro, alto_cuadro = info['ancho'], info['alto']
    if (numeros['x'] + numeros['ancho'] > ancho_cuadro
            or numeros['y'] + numeros['alto'] > alto_cuadro):
        raise RuntimeError(
            f'{donde}: la zona se sale del cuadro, que mide {ancho_cuadro}x{alto_cuadro}. '
            'Las coordenadas van en pixeles del original, no de una captura achicada.',
        )

    tipo = crudo.get('tipo', 'blur')
    if tipo not in TIPOS:
        raise RuntimeError(f'"tipo" es {tipo!r} en {donde}. Los valores posibles son "blur" y "opaco".')
    motivo = crudo['motivo']
    if not isinstance(motivo, str) or not motivo.strip():
        raise RuntimeError(
            f'Falta el "motivo" en {donde}: que se tapa, con palabras. Es lo que lee quien '
            'revisa la lista.',
        )
    if desde < 0:
        raise RuntimeError(f'{donde}: "desde" es negativo.')
    if hasta > duracion + 0.001:
        raise RuntimeError(
            f'{donde}: llega hasta {hasta} s y el archivo dura {duracion:.2f} s. Para tapar '
            'hasta el final, escribir "fin".',
        )

    # Hacia afuera en las dos cosas: ver el docstring del modulo.
    izquierda = math.floor(numeros['x'] / 2) * 2
    arriba = math.floor(numeros['y'] / 2) * 2
    derecha = min(math.ceil((numeros['x'] + numeros['ancho']) / 2) * 2, ancho_cuadro)
    abajo = min(math.ceil((numeros['y'] + numeros['alto']) / 2) * 2, alto_cuadro)
    num, den = info['fps_num'], info['fps_den']
    return {
        'desde': round(desde, 3),
        'hasta': round(hasta, 3),
        'x': izquierda,
        'y': arriba,
        'ancho': derecha - izquierda,
        'alto': abajo - arriba,
        'tipo': tipo,
        'motivo': motivo.strip(),
        'cuadro_inicio': math.floor(desde * num / den),
        'cuadro_fin': math.ceil(hasta * num / den),
    }


def en_la_salida(parche, segmentos, base):
    """Los cuadros del render donde cae un parche, como [[inicio, fin), ...].

    `segmentos` son los tramos del archivo ya cuantizados (editar.cuantizar),
    en el orden en que se pegan, y `base` los cuadros que el render ya lleva
    cuando arranca este archivo. Un parche que cruza un corte sale como un solo
    rango si los dos tramos quedan pegados, y uno cuyo rango cae entero en lo
    que se corto no devuelve nada.

    Esta cuenta no la usa el render, que tapa por numero de cuadro del
    original. La usan la lista, las capturas y la verificacion, que mira el
    render terminado. Que las dos cuentas salgan por caminos distintos es lo
    que le da sentido a la verificacion.
    """
    rangos = []
    posicion = base
    for frame_inicio, frame_fin, _, _ in segmentos:
        desde = max(frame_inicio, parche['cuadro_inicio'])
        hasta = min(frame_fin, parche['cuadro_fin'])
        if desde < hasta:
            inicio = posicion + desde - frame_inicio
            fin = posicion + hasta - frame_inicio
            if rangos and rangos[-1][1] == inicio:
                rangos[-1][1] = fin
            else:
                rangos.append([inicio, fin])
        posicion += frame_fin - frame_inicio
    return rangos


def aplicados(plan, segmentos_por_entrada):
    """Cada parche del plan, con el archivo del que sale y donde cae en el render.

    `plan` y `segmentos_por_entrada` van en el orden en que se pegan las
    partes, que es el de armar_filtergraph. Devuelve una lista plana: el parche
    normalizado mas `indice` (el archivo del analisis), `numero` (su lugar en
    "parches", desde 1), `archivo` y `salida` (en_la_salida).
    """
    lista = []
    base = 0
    for parte, segmentos in zip(plan, segmentos_por_entrada):
        for numero, parche in enumerate(parte['parches'], 1):
            lista.append(dict(
                parche,
                indice=parte['indice'],
                numero=numero,
                archivo=Path(parte['ruta']).name,
                salida=en_la_salida(parche, segmentos, base),
            ))
        base += sum(fin - inicio for inicio, fin, _, _ in segmentos)
    return lista


def huella(por_archivo):
    """Lo que identifica a un juego de parches: que se tapa, donde y en que cuadros.

    `por_archivo` es {indice: [parche normalizado, ...]}. No entra el motivo,
    que es texto para la persona, ni donde caen en el render, que cambia con
    los cortes y ya lo cuida la cuenta de cuadros de ensamblar.py. La comparan
    render, que la guarda en el registro, y ensamblar.py, que la vuelve a
    calcular desde cortes.json.
    """
    return [
        [int(indice), p['cuadro_inicio'], p['cuadro_fin'], p['x'], p['y'], p['ancho'], p['alto'],
         p['tipo']]
        for indice in sorted(por_archivo, key=int)
        for p in por_archivo[indice]
    ]


# ---------------------------------------------------------------------------
# Filtergraph
# ---------------------------------------------------------------------------

def relleno(parche):
    """El filtro que tapa una zona ya recortada. Acepta enable."""
    if parche['tipo'] == 'opaco':
        return f'drawbox=x=0:y=0:w=iw:h=ih:color={COLOR_OPACO}:t=fill'
    return f'gblur=sigma={config.PARCHE_SIGMA:g}'


def cadena(cabecera, lista, prefijo, renumerada=False):
    """Los parches de una fuente, como lineas de filtergraph.

    `cabecera` es lo que el grafo ya tiene escrito para esa fuente, listo para
    que le siga un filtro: '[0:v]' o '[0:v]settb=1/60,setpts=N,'. Devuelve
    (lineas, cabecera): las lineas que se suman al grafo y la cabecera nueva,
    que es la imagen ya tapada y a la que le sigue el split de los tramos.

    El rango va en numero de cuadro (n), no en segundos: es la misma cuenta
    con la que trim corta los tramos, y vale igual cuando la fuente no se
    renumera. El porque de cada pieza esta en el docstring del modulo.

    `renumerada` dice si la fuente viene con `setpts=N` (la rejilla de
    editar.armar_filtergraph). Solo en ese caso se arma por tramos de parches
    activos (_cadena_por_tramos), que da la misma imagen y no le cobra nada a
    los cuadros sin parche; sin renumerar se usa la cadena continua, que no
    toca las marcas de tiempo.
    """
    if renumerada:
        return _cadena_por_tramos(cabecera, lista, prefijo)
    return _cadena_continua(cabecera, lista, prefijo)


def _tramos_de_parches(lista):
    """Parte la linea de cuadros donde empieza o termina algun parche.

    Devuelve [(inicio, fin, activos)], con `fin` None en el ultimo tramo (llega
    hasta el final de la fuente) y `activos` los indices de `lista` que tapan
    ese tramo entero, en el orden de la lista. Un tramo sin activos pasa tal
    cual.
    """
    bordes = sorted({0} | {p['cuadro_inicio'] for p in lista} | {p['cuadro_fin'] for p in lista})
    tramos = []
    for inicio, fin in zip(bordes, bordes[1:] + [None]):
        activos = [
            k for k, p in enumerate(lista)
            if p['cuadro_inicio'] <= inicio and fin is not None and fin <= p['cuadro_fin']
        ]
        if tramos and tramos[-1][2] == activos:
            tramos[-1] = (tramos[-1][0], fin, activos)
        else:
            tramos.append((inicio, fin, activos))
    return tramos


def _cadena_por_tramos(cabecera, lista, prefijo):
    """La cadena de parches, aplicada solo en los cuadros donde hay alguno.

    Medido el 29/10/2026 con 16 parches sobre una fuente de 2560x1440 a 60 fps:
    la cadena continua procesaba 13 cuadros por segundo, contra 362 sin
    parches, porque cada overlay cuesta en todos los cuadros aunque su relleno
    este apagado; un render de 20 minutos de fuente no termino en tres horas.

    Aca la fuente se parte con trim en los tramos de _tramos_de_parches y cada
    tramo lleva solo los parches que lo tapan, encadenados en el orden de la
    lista como en la cadena continua: el cuadro que sale es el mismo. Los
    tramos sin parche no pasan por ningun overlay.

    Despues del concat se vuelve a renumerar con la misma rejilla de la
    cabecera: concat calcula donde arranca cada tramo con la duracion media de
    los cuadros del anterior, que en un tramo de un solo cuadro da cero, y
    ademas cambia la base de tiempo. Renumerando, cada cuadro queda en su n.
    """
    rejilla = re.search(r'settb=[^,]+,setpts=N,', cabecera)
    if rejilla is None:
        raise ValueError(f'La cadena por tramos necesita una fuente renumerada: {cabecera!r}')
    tramos = _tramos_de_parches(lista)
    lineas = [f'{cabecera}split={len(tramos)}' + ''.join(f'[{prefijo}s{i}]' for i in range(len(tramos)))]
    for i, (inicio, fin, activos) in enumerate(tramos):
        corte = f'start_frame={inicio}' + (f':end_frame={fin}' if fin is not None else '')
        actual = f'[{prefijo}s{i}]trim={corte},setpts=PTS-STARTPTS,'
        for j, k in enumerate(activos):
            parche = lista[k]
            fondo, zona, tapada = (f'[{prefijo}{letra}{i}_{j}]' for letra in 'fzt')
            lineas.append(f'{actual}split{fondo}{zona}')
            lineas.append(
                f"{zona}crop={parche['ancho']}:{parche['alto']}:{parche['x']}:{parche['y']},"
                f'{relleno(parche)}{tapada}',
            )
            actual = f"{fondo}{tapada}overlay={parche['x']}:{parche['y']}:format=yuv420,"
        lineas.append(f'{actual.rstrip(",")}[{prefijo}c{i}]')
    entradas = ''.join(f'[{prefijo}c{i}]' for i in range(len(tramos)))
    return lineas, f'{entradas}concat=n={len(tramos)}:v=1:a=0,{rejilla.group(0)}'


def _cadena_continua(cabecera, lista, prefijo):
    """La cadena de parches sobre todos los cuadros, con el relleno por rango."""
    lineas = []
    for k, parche in enumerate(lista):
        fondo, zona, tapada = (f'[{prefijo}{letra}{k}]' for letra in 'fzt')
        rango = f"between(n,{parche['cuadro_inicio']},{parche['cuadro_fin'] - 1})"
        lineas.append(f'{cabecera}split{fondo}{zona}')
        lineas.append(
            f"{zona}crop={parche['ancho']}:{parche['alto']}:{parche['x']}:{parche['y']},"
            f"{relleno(parche)}:enable='{rango}'{tapada}",
        )
        cabecera = f"{fondo}{tapada}overlay={parche['x']}:{parche['y']}:format=yuv420,"
    return lineas, cabecera


def _unir_rangos(rangos):
    """Los rangos [inicio, fin) ordenados, con los que se tocan unidos en uno."""
    unidos = []
    for inicio, fin in sorted(rangos):
        if unidos and inicio <= unidos[-1][1]:
            unidos[-1][1] = max(unidos[-1][1], fin)
        else:
            unidos.append([inicio, fin])
    return unidos


def _en_rangos(rangos):
    """La expresion de ffmpeg que vale distinto de cero en los cuadros de `rangos`."""
    return '+'.join(f'between(n,{inicio},{fin - 1})' for inicio, fin in rangos)


# Dos zonas se miden en una sola caja si la caja que las junta no pasa de este
# multiplo del area de la mas chica. Por encima, la diferencia de la chica se
# diluiria en la caja grande y un parche mal puesto podria pasar el minimo.
UNIR_CAJAS = 1.25


def _cajas(verificados):
    """Las cajas donde se comparan las zonas, y la caja de cada parche.

    Muchos parches tapan casi el mismo lugar en momentos distintos (la barra
    lateral de una app, un selector que vuelve a abrirse). Se juntan en una
    caja cuando el rectangulo que las cubre no pasa de UNIR_CAJAS veces el area
    de la mas chica. Devuelve (cajas, caja_de): cajas como (x, y, ancho, alto)
    y caja_de[k] el indice de la caja del parche verificados[k].
    """
    grupos = [
        [(p['x'], p['y'], p['x'] + p['ancho'], p['y'] + p['alto']), p['ancho'] * p['alto'], [k]]
        for k, p in enumerate(verificados)
    ]
    unido = True
    while unido:
        unido = False
        for i in range(len(grupos)):
            for j in range(i + 1, len(grupos)):
                (ax0, ay0, ax1, ay1), amin, ak = grupos[i]
                (bx0, by0, bx1, by1), bmin, bk = grupos[j]
                caja = (min(ax0, bx0), min(ay0, by0), max(ax1, bx1), max(ay1, by1))
                area = (caja[2] - caja[0]) * (caja[3] - caja[1])
                minimo = min(amin, bmin)
                if area <= UNIR_CAJAS * minimo:
                    grupos[i] = [caja, minimo, ak + bk]
                    del grupos[j]
                    unido = True
                    break
            if unido:
                break
    cajas, caja_de = [], [0] * len(verificados)
    for c, ((x0, y0, x1, y1), _, miembros) in enumerate(grupos):
        cajas.append((x0, y0, x1 - x0, y1 - y0))
        for k in miembros:
            caja_de[k] = c
    return cajas, caja_de


def grafo_de_verificacion(aplicados_, indice_render):
    """Lo que psnr_de le suma a su grafo cuando el render lleva parches.

    Parte de [vout], que es el original recortado SIN parches, y de la entrada
    `indice_render`, que es el render. Arma dos comparaciones:

      [cmp]  todo el cuadro, con la zona de cada parche tapada de negro de los
             dos lados mientras dura. Es el PSNR de siempre, sobre todo lo que
             no es parche.
      [zC]   por cada caja (_cajas), la caja del render contra la del original
             con TODOS los parches puestos, en los cuadros de sus parches; en
             los demas la caja va en negro de los dos lados. Los parches
             se ponen sobre [vout] con su rango en cuadros del render
             (p['salida']), no con la cuenta del render: si las dos cuentas no
             coinciden en un cuadro, ese cuadro sale con parche de un lado y
             sin parche del otro, y el peor cuadro de la caja lo muestra.

    Devuelve (lineas, salidas, verificados, caja_de). `verificados` son los
    parches que tienen algun cuadro en el render; los que quedaron enteros en
    un tramo cortado no tienen nada que comparar. caja_de[k] es la caja de
    verificados[k], en el orden de [z0], [z1], ...

    Todas las salidas reciben todos los cuadros y cada caja cuesta un psnr por
    cuadro, no cada parche. Las formas anteriores fallaron:

      - un psnr por parche, como salida de ffmpeg, con `select`: una salida que
        no recibe cuadros durante un tramo largo hace que ffmpeg le pida
        cuadros al grafo para ella mientras los de las otras salidas se
        acumulan enteros en memoria. Con 20 parches sobre 26 minutos a
        2560x1440 se quedo sin memoria a los 3,5 minutos (11/11/2026).
      - lo mismo con TODOS los cuadros y la zona en negro fuera del rango: no
        se queda sin memoria, pero cada parche cuesta un psnr por cuadro del
        video entero. Con 20 parches tardo 1 h 50; con 33, a las 5 horas iba
        por menos de la mitad (12/11/2026).
      - un psnr por parche con `select` que termina en un `nullsink` adentro
        del grafo: nadie le pide cuadros a esa rama, los que le llegan se
        acumulan y se quedo sin memoria a los 4 minutos (12/11/2026).

    Medido el 12/11/2026 sobre un recorte sintetico de 640x360 con tres
    parches, dos de ellos en la misma caja: con los parches bien puestos el
    peor cuadro de cada caja dio 51,7 y 51,4 dB; con un parche empezando un
    cuadro tarde, 21,3; con una zona corrida 40 pixeles, 17,6.
    """
    verificados = [p for p in aplicados_ if p['salida']]
    cajas, caja_de = _cajas(verificados)
    tapa = ','.join(
        f"drawbox=x={p['x']}:y={p['y']}:w={p['ancho']}:h={p['alto']}:color=black:t=fill:"
        f"enable='{_en_rangos(p['salida'])}'"
        for p in verificados
    )
    lineas = [
        '[vout]settb=AVTB,setpts=N,split=2[ref][refp]',
        f'[{indice_render}:v]settb=AVTB,setpts=N,split={len(cajas) + 1}[dis]'
        + ''.join(f'[zd{c}]' for c in range(len(cajas))),
        f'[ref]{tapa}[reftapada]',
        f'[dis]{tapa}[distapada]',
        '[distapada][reftapada]psnr[cmp]',
    ]
    # El original con los parches puestos, en el orden de la lista, como el
    # render, pero con el rango en cuadros del render. Se arma por tramos
    # (_cadena_por_tramos), como el render: una cadena de overlays sobre todos
    # los cuadros cobra cada overlay en cada cuadro, y con 33 parches no salio
    # ni un cuadro en 45 segundos (12/11/2026).
    por_rango = [
        dict(p, cuadro_inicio=inicio, cuadro_fin=fin)
        for p in verificados for inicio, fin in p['salida']
    ]
    tramos, actual = _cadena_por_tramos('[refp]settb=AVTB,setpts=N,', por_rango, 'qv')
    lineas += tramos
    lineas.append(f'{actual}split={len(cajas)}' + ''.join(f'[zr{c}]' for c in range(len(cajas))))
    for c, (x, y, ancho, alto) in enumerate(cajas):
        # Fuera de los rangos de sus parches la caja va en negro de los dos
        # lados: ahi la imagen ya la mide [cmp], y un cuadro nitido sin parche
        # en una caja chica baja el peor valor por el encode, no por el parche.
        rangos = _unir_rangos(
            r for k, p in enumerate(verificados) if caja_de[k] == c for r in p['salida']
        )
        fuera = f"drawbox=x=0:y=0:w=iw:h=ih:color=black:t=fill:enable='not({_en_rangos(rangos)})'"
        zona = f'crop={ancho}:{alto}:{x}:{y}'
        lineas.append(f'[zr{c}]{zona},{fuera}[zrc{c}]')
        lineas.append(f'[zd{c}]{zona},{fuera}[zdc{c}]')
        lineas.append(f'[zdc{c}][zrc{c}]psnr[z{c}]')
    return lineas, ['[cmp]'] + [f'[z{c}]' for c in range(len(cajas))], verificados, caja_de


# ---------------------------------------------------------------------------
# Lo que queda a la vista
# ---------------------------------------------------------------------------

def _cuadro_del_medio(rangos):
    """El cuadro que parte en dos la cantidad de cuadros de `rangos`."""
    mitad = sum(fin - inicio for inicio, fin in rangos) // 2
    for inicio, fin in rangos:
        if mitad < fin - inicio:
            return inicio + mitad
        mitad -= fin - inicio
    return rangos[-1][1] - 1


def capturar(render, parche, fps_num, fps_den, ancho, alto, cuadros_totales, destino):
    """Una imagen con cinco cuadros del render alrededor de un parche.

    De izquierda a derecha: el cuadro anterior al parche, el primero tapado, el
    del medio, el ultimo tapado y el posterior. Cada uno recortado a la zona
    con MARGEN_CAPTURA pixeles de contexto. Los de las puntas son los que
    muestran si el rango quedo corto: si en el anterior o en el posterior el
    dato se ve, el parche empieza tarde o termina antes. Contra el borde del
    video no hay cuadro anterior o posterior y la imagen trae menos.

    Sale del render y no del original a proposito: lo que se mira es lo que se
    va a entregar. Devuelve los numeros de cuadro que quedaron en la imagen.
    """
    primero = parche['salida'][0][0]
    ultimo = parche['salida'][-1][1] - 1
    cuadros = [
        cuadro for cuadro in (primero - 1, primero, _cuadro_del_medio(parche['salida']),
                              ultimo, ultimo + 1)
        if 0 <= cuadro < cuadros_totales
    ]
    x = max(0, parche['x'] - MARGEN_CAPTURA)
    y = max(0, parche['y'] - MARGEN_CAPTURA)
    recorte = (
        f"crop={min(ancho, parche['x'] + parche['ancho'] + MARGEN_CAPTURA) - x}:"
        f"{min(alto, parche['y'] + parche['alto'] + MARGEN_CAPTURA) - y}:{x}:{y},"
        f"scale='min(iw,{ANCHO_CAPTURA})':-2,pad=iw+8:ih:0:0:white"
    )
    comando = [config.FFMPEG, '-v', 'error', '-y']
    for cuadro in cuadros:
        # Medio cuadro antes: el primero que ffmpeg entrega despues de buscar
        # es el primero con marca de tiempo igual o posterior a la pedida.
        comando += ['-ss', f'{max(0.0, (cuadro - 0.5) * fps_den / fps_num):.6f}', '-i', str(render)]
    grafo = ';'.join(f'[{k}:v]{recorte}[c{k}]' for k in range(len(cuadros)))
    grafo += ';' + ''.join(f'[c{k}]' for k in range(len(cuadros)))
    grafo += f'hstack=inputs={len(cuadros)}[v]' if len(cuadros) > 1 else 'null[v]'
    comando += ['-filter_complex', grafo, '-map', '[v]', '-frames:v', '1', '-update', '1',
                str(destino)]
    resultado = _correr(comando)
    if resultado.returncode != 0 or not Path(destino).exists():
        raise RuntimeError(
            f'ffmpeg no pudo sacar la captura del parche {parche["numero"]} de '
            f'[{parche["indice"]}]:\n{(resultado.stderr or "").strip()[-600:]}',
        )
    return cuadros


def nombre_de_captura(parche):
    return f'parche-{parche["indice"]}-{parche["numero"]}.png'


def _segundos(cuadro, fps_num, fps_den):
    return cuadro * fps_den / fps_num


def _reloj(segundos):
    return f'{int(segundos // 60)}:{segundos % 60:05.2f}'


def donde_cae(parche, fps_num, fps_den, corrimiento=0.0):
    """Los rangos de un parche en el render, como texto: "1:02.50 - 1:40.00".

    `corrimiento` son los segundos que hay adelante del cuerpo en el archivo
    que se entrega (la presentacion): ensamblar.py lo usa para decir donde
    mirar en el video final.
    """
    return ', '.join(
        f'{_reloj(_segundos(inicio, fps_num, fps_den) + corrimiento)} - '
        f'{_reloj(_segundos(fin, fps_num, fps_den) + corrimiento)}'
        for inicio, fin in parche['salida']
    )


def texto_de_lista(slug, aplicados_, fps_num, fps_den, registro=None):
    """parches-aplicados.txt: cada parche, donde cae y como quedo verificado.

    Es la lista que se le muestra a la persona al entregar, igual que
    cortes-aplicados.txt: que se tapo, con que, en que momento del cuerpo hay
    que mirar y cual es su captura. `registro` es el del render que corresponde
    a estos parches (registro_vigente), o None: sin el, la lista dice que
    todavia no hay un render verificado con ellos, que es el estado en que la
    deja build.
    """
    lineas = [f'Parches de {slug}: zonas de la imagen tapadas sin sacar el tramo.']
    if registro:
        lineas.append(
            f'Aplicados y verificados en {registro["cuerpo"]}. De cada uno hay una captura con '
            'cinco cuadros del render: el anterior al parche, el primero, el del medio, el '
            'ultimo y el posterior. En los tres del medio el dato no se tiene que leer; en los '
            'de las puntas no tiene que estar.',
        )
    else:
        lineas.append(
            'Declarados en cortes.json. Todavia no hay un render verificado con estos parches: '
            'correr render.',
        )
    lineas += [
        'Para corregir o sacar uno: editar "parches" en cortes.json y volver a correr build, '
        'render y el ensamblado.',
        '',
    ]
    medidos = {
        (p['indice'], p['numero']): p for p in (registro or {}).get('parches', [])
    }
    archivo = None
    for parche in aplicados_:
        if parche['archivo'] != archivo:
            if archivo is not None:
                lineas.append('')
            archivo = parche['archivo']
            lineas.append(f'== [{parche["indice"]}] {archivo} ==')
        declarados = parche['cuadro_fin'] - parche['cuadro_inicio']
        quedan = sum(fin - inicio for inicio, fin in parche['salida'])
        lineas.append(
            f'{parche["numero"]}. {parche["tipo"]}, zona de {parche["ancho"]}x{parche["alto"]} '
            f'en ({parche["x"]}, {parche["y"]})',
        )
        lineas.append(f'   motivo: {parche["motivo"]}')
        lineas.append(
            f'   en el original: {parche["desde"]:.2f} - {parche["hasta"]:.2f} s '
            f'({declarados} cuadros)',
        )
        if not quedan:
            lineas.append('   en el cuerpo: no aparece, todo su rango cae en tramos cortados')
            continue
        resto = (
            '' if quedan >= declarados
            else f'; los otros {declarados - quedan} caen en tramos cortados o fuera del archivo'
        )
        lineas.append(
            f'   en el cuerpo: {donde_cae(parche, fps_num, fps_den)} ({quedan} cuadros{resto})',
        )
        medido = medidos.get((parche['indice'], parche['numero']))
        if medido and medido.get('peor') is not None:
            lineas.append(
                f'   verificado: {medido["peor"]} dB en el peor cuadro de la zona, contra el '
                'original con el parche puesto',
            )
        if medido and medido.get('captura'):
            lineas.append(f'   captura: {medido["captura"]}')
    return '\n'.join(lineas) + '\n'


# ---------------------------------------------------------------------------
# El registro del render
# ---------------------------------------------------------------------------

def _identidad(cuerpo):
    estado = Path(cuerpo).stat()
    return {'cuerpo': Path(cuerpo).name, 'tamano': estado.st_size, 'modificado': int(estado.st_mtime)}


def escribir_registro(carpeta, cuerpo, por_archivo, aplicados_, fps_num, fps_den):
    """parches-aplicados.json: lo que este render dejo tapado y verificado.

    Lo escribe render, y solo cuando la verificacion paso. Guarda de que
    archivo habla (nombre, tamano y fecha del cuerpo) y la huella de los
    parches, y con eso ensamblar.py puede negarse a entregar un cuerpo que no
    tiene los parches que cortes.json declara: agregar un parche y olvidarse de
    volver a renderizar no cambia la cantidad de cuadros, asi que el chequeo
    que ya habia no lo ve.
    """
    datos = dict(
        _identidad(cuerpo),
        huella=huella(por_archivo),
        fps=[fps_num, fps_den],
        parches=[
            {clave: parche.get(clave) for clave in (
                'indice', 'numero', 'archivo', 'tipo', 'motivo', 'x', 'y', 'ancho', 'alto',
                'desde', 'hasta', 'salida', 'peor', 'captura',
            )}
            for parche in aplicados_
        ],
    )
    ruta = Path(carpeta) / REGISTRO
    ruta.write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding='utf-8')
    return datos


def registro_vigente(carpeta, cuerpo):
    """El registro del render, si habla del cuerpo que hay hoy en la carpeta.

    None si no hay registro, si no hay cuerpo o si el cuerpo cambio de tamano o
    de fecha desde que se escribio: en ese caso el registro es de otro archivo
    y no dice nada de este.
    """
    ruta = Path(carpeta) / REGISTRO
    if not ruta.exists() or not Path(cuerpo).exists():
        return None
    try:
        datos = json.loads(ruta.read_text(encoding='utf-8'))
    except ValueError:
        return None
    identidad = _identidad(cuerpo)
    if any(datos.get(clave) != valor for clave, valor in identidad.items()):
        return None
    return datos


def borrar_registro(carpeta):
    """Saca el registro y las capturas de un render anterior.

    Render lo llama antes de escribir el cuerpo: desde ese momento lo que
    decian ya no vale, y si este render falla no tiene que quedar un registro
    viejo dando por tapado un archivo nuevo.
    """
    carpeta = Path(carpeta)
    for viejo in [carpeta / REGISTRO, *carpeta.glob('parche-*-*.png')]:
        if viejo.is_file():
            viejo.unlink()
