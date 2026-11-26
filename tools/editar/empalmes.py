#!/usr/bin/env python3
"""
Refina los empalmes de un corte calculado para que ninguno suene brusco.

Solo ACHICA cortes: nunca saca nada que el corte calculado dejaba, y nunca
destapa nada de un corte de contenido (un "sacar" o una marca hablada).

POR QUE EXISTE. El corte por silencios deja PAD de aire a cada lado de cada
silencio, pero silencedetect decide que hay silencio con el nivel de la voz
plena (UMBRAL_DB). La cola de una palabra, el respiro antes de hablar o el
arrastre de una consonante quedan por debajo de ese nivel, y el corte se los
come. El 02/11/2026, con el PAD de 0,12, la pausa que quedaba en cada empalme
era de 0,17 s y los cortes se escuchaban bruscos. Con MARGEN_REFINADO (0,20)
y este refinado la pausa mediana quedo en unos 0,33 s y ningun corte cayo
sobre sonido; el cuerpo y la intro de ese dia se entregaron asi y los aprobo.

Para cada corte [d, h] entre dos tramos que quedan:

  1. Cola: el tramo que queda tiene que terminar con al menos REFINAR_AIRE s de
     quietud despues de su ultimo sonido (un bloque de 10 ms por encima de
     REFINAR_SONIDO_DB). Si no, d se corre hacia adelante, solo por audio
     quieto, hasta REFINAR_BUSCA_COLA s.
  2. Arranque: el tramo siguiente tiene que empezar con REFINAR_AIRE s de
     quietud antes de su primer sonido; un respiro cuenta como sonido y queda
     entero. Si no, h se corre hacia atras, hasta REFINAR_BUSCA_ARRANQUE s.
  3. Pantalla, solo si "refinar" declara "pantalla": un corte no puede mostrar
     un pedazo de un movimiento de la pantalla grabada (un paneo del canvas).
     Un movimiento que cruza d o h achica el corte para que quede entero; uno
     que cae entero adentro del corte se va con el (un cambio limpio entre dos
     diapositivas quietas). Un movimiento que solo asomaria uno o dos cuadros
     no cuenta.
  4. Micro cortes: un corte de silencio que queda mas corto que
     REFINAR_CORTE_MINIMO no se hace: seria un salto visible a cambio de nada.

Ninguna regla destapa una parte de un corte de contenido.

Es refinar.py, el script con que se cortaron el cuerpo y la intro aprobados del
02/11/2026, portado sin cambiar la cuenta. Comprobado el 05/11/2026: sobre la
intro da los mismos 31 tramos que se renderizaron y las mismas 36 notas; sobre
el cuerpo, con "pantalla", la misma medicion del movimiento cuadro por cuadro y
los mismos 124 tramos y 191 notas que dejo el script (el cuerpo entregado lleva
ademas un borde corrido a mano despues de escucharlo, 165,65 en vez de 165,779).

LA SENAL sale del original y se mide una vez: el audio en mono a 48 kHz, en
bloques de 10 ms, y, si hay pantalla, la diferencia media de cada cuadro con el
anterior en esa zona, sobre una copia gris de 256x144. Quedan en la carpeta de
trabajo (empalmes-<indice>-audio.npz y -pantalla.npz), atadas al archivo por
ruta, tamano y fecha: build y render las vuelven a leer sin decodificar.

COMO SE PIDE. En cortes.json, por archivo o en la raiz para todos:

    {"sacar": [[430.3, 430.8]], "refinar": true}
    {"sacar": [], "refinar": {"pantalla": [0, 0, 1400, 1360]}}

Con "refinar", el margen de silencio pasa a MARGEN_REFINADO salvo que "margen"
diga otro. "pantalla" es la zona de la pantalla grabada (x, y, ancho, alto en
pixeles del original) donde un movimiento no se puede cortar; sin ella no hay
regla 3, que es lo que corresponde a una grabacion a camara completa.

Numpy se importa adentro de las funciones: sin numpy el motor sigue cortando
como siempre, y solo un cortes.json que pide "refinar" lo necesita.
"""

import json
import subprocess
import sys
from pathlib import Path

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, 'reconfigure'):
        _stream.reconfigure(encoding='utf-8')

sys.path.insert(0, str(Path(__file__).resolve().parent))

import config  # noqa: E402

FRECUENCIA = 48000
"""Hz con que se lee el audio para medirlo. Es la de las grabaciones de OBS."""

BLOQUES_POR_SEGUNDO = 100
BLOQUE = FRECUENCIA // BLOQUES_POR_SEGUNDO
"""10 ms: lo bastante corto para ver la cola de una palabra, lo bastante largo
para que el RMS no tiemble con la forma de onda."""

BUSCA_SONIDO = 200
"""Bloques (2 s) que se miran hacia atras o hacia adelante buscando el sonido
mas cercano a un corte."""

ANCHO_COPIA, ALTO_COPIA = 256, 144
"""La copia gris donde se mide el movimiento de la pantalla. Un paneo mueve la
diapositiva entera: no hace falta mas resolucion para verlo."""


# ---------------------------------------------------------------------------
# Lo que pide cortes.json
# ---------------------------------------------------------------------------

def opciones(valor, donde):
    """Lee "refinar" de cortes.json. Devuelve None (no refinar) o {"pantalla": zona o None}."""
    if valor is None or valor is False:
        return None
    if valor is True:
        return {'pantalla': None}
    if isinstance(valor, dict):
        sobran = set(valor) - {'pantalla'}
        if sobran:
            raise RuntimeError(f'{donde} -> "refinar": no entiendo {sorted(sobran)}. Solo lleva "pantalla".')
        zona = valor.get('pantalla')
        if zona is None:
            return {'pantalla': None}
        if (not isinstance(zona, list) or len(zona) != 4
                or not all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in zona)
                or zona[2] <= 0 or zona[3] <= 0):
            raise RuntimeError(
                f'{donde} -> "refinar" -> "pantalla" es la zona de la pantalla grabada: '
                '[x, y, ancho, alto] en pixeles del original.',
            )
        return {'pantalla': [float(v) for v in zona]}
    raise RuntimeError(f'{donde} -> "refinar" vale true, false o {{"pantalla": [x, y, ancho, alto]}}.')


# ---------------------------------------------------------------------------
# La senal
# ---------------------------------------------------------------------------

def _firma(archivo, **extra):
    return json.dumps(dict({'ruta': archivo['ruta'], 'tamano': archivo.get('tamano'),
                            'modificado': archivo.get('modificado')}, **extra), sort_keys=True)


def _leer_cache(ruta, firma, clave):
    import numpy as np

    if not ruta.exists():
        return None
    try:
        with np.load(ruta) as datos:
            if str(datos['firma']) == firma:
                return np.array(datos[clave])
    except (OSError, KeyError, ValueError):
        return None
    return None


def nivel_por_bloque(archivo, carpeta, indice):
    """dBFS (RMS) de cada bloque de 10 ms del audio del original, en mono a 48 kHz."""
    import numpy as np

    ruta = Path(carpeta) / f'empalmes-{indice}-audio.npz'
    firma = _firma(archivo)
    db = _leer_cache(ruta, firma, 'db')
    if db is not None:
        return db
    config.exigir_ffmpeg()
    resultado = subprocess.run(
        [config.FFMPEG, '-v', 'error', '-i', archivo['ruta'], '-vn', '-ac', '1', '-ar', str(FRECUENCIA),
         '-f', 'f32le', '-'],
        capture_output=True,
    )
    if resultado.returncode != 0:
        detalle = resultado.stderr.decode('utf-8', 'replace').strip()[-500:]
        raise RuntimeError(f'ffmpeg no pudo leer el audio de {archivo["ruta"]} para refinar:\n{detalle}')
    x = np.frombuffer(resultado.stdout, dtype=np.float32)
    nb = len(x) // BLOQUE
    db = 20 * np.log10(np.sqrt(np.mean(x[:nb * BLOQUE].reshape(nb, BLOQUE) ** 2, axis=1)) + 1e-9)
    np.savez(ruta, db=db, firma=np.array(firma))
    return db


def movimiento_por_cuadro(archivo, carpeta, indice, zona):
    """Diferencia media de cada cuadro con el anterior (0-255) dentro de `zona`, en la copia gris."""
    import numpy as np

    ruta = Path(carpeta) / f'empalmes-{indice}-pantalla.npz'
    firma = _firma(archivo, zona=zona)
    guardado = _leer_cache(ruta, firma, 'pantalla')
    if guardado is not None:
        return guardado
    info = archivo['info']
    x0 = max(0, round(zona[0] * ANCHO_COPIA / info['ancho']))
    y0 = max(0, round(zona[1] * ALTO_COPIA / info['alto']))
    x1 = min(ANCHO_COPIA, round((zona[0] + zona[2]) * ANCHO_COPIA / info['ancho']))
    y1 = min(ALTO_COPIA, round((zona[1] + zona[3]) * ALTO_COPIA / info['alto']))
    if x1 <= x0 or y1 <= y0:
        raise RuntimeError(f'La zona de pantalla {zona} queda fuera del cuadro de {info["ancho"]}x{info["alto"]}.')
    config.exigir_ffmpeg()
    # -hwaccel auto decodifica con la placa si puede y si no por CPU: la
    # decodificacion de h264 da los mismos pixeles por los dos caminos, y la
    # copia chica se arma igual despues de bajar el cuadro.
    proceso = subprocess.Popen(
        [config.FFMPEG, '-v', 'error', '-hwaccel', 'auto', '-i', archivo['ruta'], '-an',
         '-vf', f'scale={ANCHO_COPIA}:{ALTO_COPIA}:flags=area,format=gray', '-f', 'rawvideo', '-'],
        stdout=subprocess.PIPE, bufsize=ANCHO_COPIA * ALTO_COPIA * 64,
    )
    tamano = ANCHO_COPIA * ALTO_COPIA
    previo = None
    diferencias = []
    while True:
        crudo = proceso.stdout.read(tamano)
        if len(crudo) < tamano:
            break
        cuadro = np.frombuffer(crudo, dtype=np.uint8).reshape(ALTO_COPIA, ANCHO_COPIA).astype(np.int16)
        if previo is None:
            diferencias.append(0.0)
        else:
            diferencias.append(float(np.abs(cuadro - previo)[y0:y1, x0:x1].mean()))
        previo = cuadro
    proceso.wait()
    if proceso.returncode != 0 or not diferencias:
        raise RuntimeError(f'ffmpeg no pudo leer la imagen de {archivo["ruta"]} para medir la pantalla.')
    pantalla = np.array(diferencias, dtype=np.float32)
    np.savez(ruta, pantalla=pantalla, firma=np.array(firma))
    return pantalla


def movimientos(pantalla, fps):
    """Los movimientos de la pantalla, [(desde, hasta)] en segundos del original."""
    activo = pantalla > config.REFINAR_MOVIMIENTO_UMBRAL
    corridas = []
    k = 0
    while k < len(activo):
        if activo[k]:
            j = k
            while j < len(activo) and activo[j]:
                j += 1
            corridas.append([k, j])
            k = j
        else:
            k += 1
    juntas = []
    for corrida in corridas:
        if juntas and corrida[0] - juntas[-1][1] <= config.REFINAR_MOVIMIENTO_JUNTAR:
            juntas[-1][1] = corrida[1]
        else:
            juntas.append(corrida)
    return [(a / fps, b / fps) for a, b in juntas if b - a >= config.REFINAR_MOVIMIENTO_MINIMO]


# ---------------------------------------------------------------------------
# El refinado
# ---------------------------------------------------------------------------

def refinar(tramos, contenido, db, movs, fps):
    """Los tramos con los cortes refinados, y una nota por corte que cambio.

    `tramos` son los que calculo el motor, en orden; `contenido`, los rangos que
    sacan palabras (los "sacar" y las marcas), que ninguna regla destapa; `db`,
    el nivel de cada bloque de 10 ms; `movs`, los movimientos de la pantalla
    (vacio sin "pantalla"). Solo se tocan los cortes ENTRE tramos: lo que se
    saca antes del primero y despues del ultimo queda como estaba.
    """
    aire = config.REFINAR_AIRE
    sonido = db > config.REFINAR_SONIDO_DB
    nb = len(db)
    tramos = [list(t) for t in tramos]
    contenido = [list(r) for r in contenido]

    def bloque(t):
        return min(nb - 1, max(0, int(round(t * BLOQUES_POR_SEGUNDO))))

    def quieto(t0, t1):
        a, b = bloque(t0), bloque(t1)
        return b <= a or not sonido[a:b].any()

    def fin_de_sonido_antes(t):
        """Donde termina el ultimo bloque con sonido antes de t (mirando 2 s), o None.

        Si t cae adentro de un sonido, el final de ese sonido, que esta despues de t.
        """
        k = bloque(t) - 1
        limite = max(0, k - BUSCA_SONIDO)
        while k >= limite and not sonido[k]:
            k -= 1
        if k < limite:
            return None
        j = k
        while j + 1 < nb and sonido[j + 1]:
            j += 1
        return (j + 1) / BLOQUES_POR_SEGUNDO

    def inicio_de_sonido_despues(t):
        """Donde empieza el primer sonido despues de t (mirando 2 s), o None.

        Si t cae adentro de un sonido, el arranque de ese sonido.
        """
        k = bloque(t)
        if sonido[k]:
            while k - 1 >= 0 and sonido[k - 1]:
                k -= 1
            return k / BLOQUES_POR_SEGUNDO
        limite = min(nb - 1, k + BUSCA_SONIDO)
        while k <= limite and not sonido[k]:
            k += 1
        return k / BLOQUES_POR_SEGUNDO if k <= limite else None

    notas = []
    cortes = []
    for i in range(len(tramos) - 1):
        d, h = tramos[i][1], tramos[i + 1][0]
        d0, h0 = d, h
        nota = []
        tocados = [(max(a, d), min(b, h)) for a, b in contenido if not (b <= d or a >= h)]
        tope_d = min(a for a, _ in tocados) if tocados else float('inf')
        tope_h = max(b for _, b in tocados) if tocados else float('-inf')

        # 1. Cola: aire quieto despues del ultimo sonido antes de d.
        e = fin_de_sonido_antes(d)
        if e is not None and d - e < aire - 0.005:
            limite = min(d + config.REFINAR_BUSCA_COLA, h - 0.10, tope_d)
            # Una cola puede ser varios sonidos con huecos chicos (un respiro): se saltan.
            while e + aire <= limite and not quieto(e, e + aire):
                k = bloque(e)
                while k < nb and not sonido[k]:
                    k += 1
                while k < nb and sonido[k]:
                    k += 1
                e = k / BLOQUES_POR_SEGUNDO
            if e + aire <= limite:
                nota.append(f'cola: {d:.3f} -> {e + aire:.3f}')
                d = e + aire
            else:
                nota.append(f'cola: el sonido sigue hasta {e:.2f}, no hay {aire:g} s quietos a mano; queda')
        # 2. Arranque: aire quieto antes del primer sonido despues de h.
        s = inicio_de_sonido_despues(h)
        if s is not None and s - h < aire - 0.005:
            limite = max(h - config.REFINAR_BUSCA_ARRANQUE, d + 0.10, tope_h)
            # Un respiro puede ser varios sonidos con huecos chicos: queda entero.
            while s - aire >= limite and not quieto(s - aire, s):
                k = bloque(s) - 1
                while k >= 0 and not sonido[k]:
                    k -= 1
                while k >= 0 and sonido[k]:
                    k -= 1
                s = (k + 1) / BLOQUES_POR_SEGUNDO
            if s - aire >= limite:
                nota.append(f'arranque: {h:.3f} -> {s - aire:.3f}')
                h = s - aire
            else:
                nota.append(f'arranque: el sonido empieza en {s:.2f}, no hay {aire:g} s quietos a mano; queda')
        # 3. Movimientos de la pantalla.
        piezas = [[d, h]]
        for a, b in movs:
            nuevas = []
            for pd, ph in piezas:
                if b <= pd or a >= ph:
                    nuevas.append([pd, ph])
                    continue
                if a <= pd and b >= ph:
                    if tocados:
                        nota.append(f'movimiento {a:.2f}-{b:.2f} cubre un corte de contenido: queda el corte')
                        nuevas.append([pd, ph])
                    else:
                        nota.append(f'movimiento {a:.2f}-{b:.2f} cubre el corte: no se corta')
                    continue
                if a <= pd < b:
                    if pd - a <= 2.5 / fps:
                        nuevas.append([pd, ph])
                    elif b + 1 / fps > tope_d:
                        nota.append(f'movimiento {a:.2f}-{b:.2f} cruza el inicio, pero correrlo destapa contenido: queda')
                        nuevas.append([pd, ph])
                    else:
                        nota.append(f'movimiento {a:.2f}-{b:.2f} cruza el inicio: el corte arranca en {b:.3f}')
                        nuevas.append([b + 1 / fps, ph])
                elif a < ph <= b:
                    if b - ph <= 2.5 / fps:
                        nuevas.append([pd, ph])
                    elif a - 1 / fps < tope_h:
                        nota.append(f'movimiento {a:.2f}-{b:.2f} cruza el final, pero correrlo destapa contenido: queda')
                        nuevas.append([pd, ph])
                    else:
                        nota.append(f'movimiento {a:.2f}-{b:.2f} cruza el final: el corte termina en {a:.3f}')
                        nuevas.append([pd, a - 1 / fps])
                else:
                    nuevas.append([pd, ph])
            piezas = nuevas
        # 4. Micro cortes.
        for pd, ph in piezas:
            if ph - pd < config.REFINAR_CORTE_MINIMO and not tocados:
                nota.append(f'corte de {ph - pd:.2f} s: no vale el salto, no se corta')
            elif ph > pd:
                cortes.append([round(pd, 3), round(ph, 3)])
        if nota:
            notas.append(f'corte {i:3d} [{d0:.3f} - {h0:.3f}]{" (contenido)" if tocados else ""}: '
                         + ' | '.join(nota))

    # Los tramos que quedan, rearmados desde los cortes refinados.
    inicio, fin = tramos[0][0], tramos[-1][1]
    nuevos = []
    t = inicio
    for a, b in sorted(cortes):
        if a > t:
            nuevos.append([round(t, 3), round(a, 3)])
        t = max(t, b)
    if fin > t:
        nuevos.append([round(t, 3), round(fin, 3)])
    return nuevos, notas, cortes


def pausas_en_empalmes(tramos, db, fps):
    """Como quedan los empalmes: la pausa en cada uno y cuantos cortan sobre sonido.

    La pausa es el aire de los dos lados del empalme (hasta el bloque con sonido
    mas cercano), en el corte ya llevado al cuadro como lo corta el render. Un
    empalme corta sobre sonido si el bloque de 10 ms pegado al corte, de
    cualquiera de los dos lados, suena. Es la medicion con que se eligio el
    margen el 02/11/2026; se informa, no frena nada.
    """
    import numpy as np

    sonido = db > config.REFINAR_SONIDO_DB
    nb = len(db)

    def bloque_de(t):
        muestra = round(round(t * fps) * FRECUENCIA / fps)
        return muestra // BLOQUE

    def aire(k, paso):
        n = 0
        while 0 <= k < nb and not sonido[k] and n < 300:
            k += paso
            n += 1
        return n / BLOQUES_POR_SEGUNDO

    pausas, sobre_sonido = [], 0
    for (_, fin), (inicio, _) in zip(tramos, tramos[1:]):
        k_fin, k_ini = bloque_de(fin), bloque_de(inicio)
        pausas.append(aire(k_fin - 1, -1) + aire(k_ini, 1))
        if (0 <= k_fin - 1 < nb and sonido[k_fin - 1]) or (0 <= k_ini < nb and sonido[k_ini]):
            sobre_sonido += 1
    if not pausas:
        return None
    p = np.array(pausas)
    return {'empalmes': len(pausas), 'mediana': float(np.median(p)), 'p10': float(np.percentile(p, 10)),
            'p90': float(np.percentile(p, 90)), 'menos_de_0_2': int((p < 0.2).sum()), 'sobre_sonido': sobre_sonido}


def refinar_archivo(archivo, carpeta, indice, tramos, contenido, pedido):
    """Refina los tramos de un archivo del analisis. Devuelve (tramos, informe).

    `pedido` es lo que devolvio opciones(). El informe trae las notas por corte
    y el resumen que imprime build.
    """
    if not tramos:
        return tramos, None
    info = archivo['info']
    fps = info['fps_num'] / info['fps_den']
    db = nivel_por_bloque(archivo, carpeta, indice)
    movs = []
    if pedido.get('pantalla'):
        movs = movimientos(movimiento_por_cuadro(archivo, carpeta, indice, pedido['pantalla']), fps)
    nuevos, notas, cortes = refinar(tramos, contenido, db, movs, fps)
    antes = sum(b - a for a, b in tramos)
    despues = sum(b - a for a, b in nuevos)
    largos = [b - a for a, b in cortes]
    informe = {
        'cabecera': [
            f'movimientos en la pantalla: {len(movs)}'
            + (f' (umbral {config.REFINAR_MOVIMIENTO_UMBRAL:g}, desde {config.REFINAR_MOVIMIENTO_MINIMO} cuadros)'
               if pedido.get('pantalla') else ' (sin "pantalla": no se mira)'),
            f'tramos: {len(tramos)} -> {len(nuevos)} | queda {antes:.1f} s -> {despues:.1f} s ({despues - antes:+.1f} s)',
            f'cortes cambiados: {len(notas)}',
            'cortes por largo: ' + ', '.join(f'<{u:g}s: {sum(1 for x in largos if x < u)}' for u in (0.3, 0.5, 1.0))
            + f', total {len(largos)}',
        ],
        'notas': notas,
        'tramos_antes': len(tramos),
        'tramos': len(nuevos),
        'cambiados': len(notas),
        'segundos_antes': antes,
        'segundos': despues,
        'empalmes': pausas_en_empalmes(nuevos, db, fps),
    }
    return nuevos, informe


def texto_del_informe(plan):
    """refinar-informe.txt: la cabecera y las notas de cada archivo refinado."""
    lineas = []
    for parte in plan:
        informe = parte.get('refinado')
        if not informe:
            continue
        lineas.append(f'== [{parte["indice"]}] {Path(parte["ruta"]).name} ==')
        lineas += informe['cabecera']
        if informe['empalmes']:
            e = informe['empalmes']
            lineas.append(f'pausa en los empalmes: mediana {e["mediana"]:.2f} s, p10 {e["p10"]:.2f} s, '
                          f'p90 {e["p90"]:.2f} s; menos de 0,2 s: {e["menos_de_0_2"]}; '
                          f'cortes con sonido en el borde: {e["sobre_sonido"]} de {e["empalmes"]}')
        lineas.append('')
        lineas += informe['notas']
        lineas.append('')
    return '\n'.join(lineas)
