#!/usr/bin/env python3
"""
Mide que sobrevivio de la propuesta de corte en el video que se entrego.

Es la vuelta de tuerca sobre aprender.py. Aquel compara crudo contra entregado
y dice que se corto; este compara LO QUE EL MOTOR PROPUSO contra lo que la
persona entrego de verdad, y separa tres cosas distintas:

  - cortes confirmados: se propuso sacarlos y no estan. El motor acerto.
  - cortes revertidos: se propuso sacarlos y siguen ahi. El motor se paso.
  - cortes nuevos: no se propusieron y no estan. Los saco la persona.

Los nuevos son la senal de aprendizaje real: son el criterio que el motor
todavia no tiene. Los revertidos dicen donde esta siendo agresivo de mas.

Dos correcciones metodologicas, que son aprendizaje caro y no dependen del
material:

  1. Anti-artefacto. Un corte que figura como revertido y cuyo texto se repite
     igual en el video suele ser el alineador enganchando la copia equivocada.
     Se verifica contando instancias del texto: si en el entregado aparece
     menos veces que en el crudo, el corte SI se aplico.
  2. Lo que aparece en el entregado y no esta en el crudo puede ser un bloque
     movido de lugar o habla regrabada. Se distinguen buscando el arranque del
     fragmento en el crudo.

Entra por la carpeta de trabajo del video: de ahi lee cortes.json (los tramos
que el plan deja adentro) y transcripcion.json (el crudo ya transcripto). Los
cortes propuestos salen de restar: lo que el plan NO deja es lo que propone
sacar.

Con varias partes, editar.py escribe "tramos_por_archivo" en cortes.json y una
transcripcion por parte (transcripcion.json, transcripcion-1.json, ...). Se
leen todas, se concatenan en el orden del timeline y cada palabra conserva el
indice de su archivo. Cada transcripcion se verifica contra
el archivo que trabajo.json dice que le corresponde.

No toca ningun original y no escribe criterio en ningun lado: imprime el
informe y deja el detalle en la carpeta del video.

Uso:
    python comparar.py --slug charla --export "export/final.mp4"
    python comparar.py --slug charla --export ... --tramos "12.4-30.1,95-103.2"
"""

import argparse
import json
import sys
from bisect import bisect_left, bisect_right
from difflib import SequenceMatcher
from pathlib import Path

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, 'reconfigure'):
        _stream.reconfigure(encoding='utf-8')

# El tool es una carpeta plana: con esto los vecinos se resuelven igual
# corriendo este archivo suelto que importandolo desde editar.py.
sys.path.insert(0, str(Path(__file__).resolve().parent))

try:
    import aprender  # noqa: E402
    import config  # noqa: E402
    import ritmo  # noqa: E402
    import silencios  # noqa: E402
except ModuleNotFoundError as fallo:
    raise ModuleNotFoundError(
        f'Falta aprender.py, config.py, ritmo.py o silencios.py en '
        f'{Path(__file__).resolve().parent}.',
    ) from fallo

_FALTAN = (
    [f'config.{n}' for n in ('carpeta_trabajo',) if not hasattr(config, n)]
    + [f'ritmo.{n}' for n in ('parsear_tramos',) if not hasattr(ritmo, n)]
    + [f'silencios.{n}' for n in ('duracion_de',) if not hasattr(silencios, n)]
)
if _FALTAN:
    raise ImportError(
        f'config.py no define {", ".join(_FALTAN)}. Esos son los nombres que este modulo '
        'espera; si cambiaron, se cambian en los dos lados.',
    )

# Cuanto de un corte propuesto tiene que seguir hablando en el entregado para
# considerarlo revertido, y cuanto tiene que faltar para darlo por confirmado.
# En el medio queda el corte que se aplico a medias, que casi siempre es un
# borde movido a mano. Valores de partida, hasta medir con material propio.
SOBREVIVE_CONFIRMADO = 0.15
SOBREVIVE_REVERTIDO = 0.70

# Que hacer con un hueco del entregado que la propuesta explica solo en parte.
#
# Una fraccion sobre el hueco entero no alcanza: mas del 70% cubierto
# seria un corte propuesto confirmado, mas del 15% un borde que la persona
# estiro, y menos que eso un corte nuevo. Verificado con
# transcripciones fabricadas: un hueco de 13.7s que mezclaba un corte propuesto
# con una frase que la persona saco por su cuenta salia como un solo "borde
# extendido al 62%", y los segundos que la persona agrego —que son justamente
# la senal que se busca— no aparecian en ningun lado.
#
# Aca el hueco se parte en la frontera de los cortes propuestos, palabra por
# palabra, y cada pedazo se clasifica solo. Un pedazo que la propuesta no cubre
# y que toca a uno que si es la propuesta estirada; uno suelto es una decision
# que el motor no vio. La palabra cuenta por su punto medio, igual que en
# ritmo.py, para que la que queda partida al medio no cuente dos veces.

# Un agregado del entregado se reporta a partir de este largo; por debajo es
# ruido de reconocimiento. Y se busca su origen en el crudo con sus primeras
# palabras: con el fragmento entero no matchea nunca. Valores de partida.
AGREGADO_MINIMO = 5
AGREGADO_HUELLA = 12

# Un corte nuevo de la persona se reporta a partir de dos palabras: una sola
# palabra ausente es, casi siempre, diferencia de reconocimiento. Valor de partida.
NUEVO_MINIMO = 2

# Restos de redondeo al restar tramos. Un hueco mas corto que esto entre dos
# tramos no es una decision de nadie.
CORTE_DESPRECIABLE = 0.05


def leer_tramos(ruta):
    """Los tramos que el plan deja adentro, por archivo, desde cortes.json.

    Se aceptan varias formas a proposito: este archivo lo escribe el motor y
    conviene que un cambio de shape se vea como un error con nombre y no como
    una comparacion contra nada. Lo que no se entiende aborta diciendo que
    formas si entiende; no se adivina.

    Se acepta:
        [[12.4, 30.1], ...]
        [{"inicio": 12.4, "fin": 30.1}, ...]
        {"tramos": [...]}  |  {"momentos": [{"inicio","fin","tramos":[...]}]}
        {"tramos_por_archivo": {"0": [...], "1": [...]}, "orden": [1, 0]}

    La ultima es la que escribe editar.py cuando el analisis tiene varias
    partes. Devuelve ({indice: tramos}, orden): `orden` es el del timeline si
    cortes.json lo dice, y si no el de los indices.
    """
    ruta = Path(ruta)
    try:
        datos = json.loads(ruta.read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError) as fallo:
        raise SystemExit(f'No pude leer {ruta}: {fallo}') from fallo

    if isinstance(datos, dict) and 'tramos_por_archivo' in datos:
        por_archivo = datos['tramos_por_archivo']
        if not isinstance(por_archivo, dict) or not por_archivo:
            raise SystemExit(f'{ruta}: "tramos_por_archivo" tiene que ser un objeto con un indice por archivo.')
        tramos = {}
        for clave, lista in por_archivo.items():
            if not str(clave).isdigit():
                raise SystemExit(f'{ruta}: "tramos_por_archivo" trae la clave {clave!r}, que no es un indice.')
            # Una parte sin tramos es una parte que el plan saca entera.
            tramos[int(clave)] = _tramos_de_lista(lista, f'{ruta}, archivo {clave}', vacia_ok=True)
        orden = datos.get('orden')
        if orden is None:
            orden = sorted(tramos)
        elif sorted(orden) != sorted(tramos):
            raise SystemExit(
                f'{ruta}: "orden" nombra {orden!r} y "tramos_por_archivo" trae {sorted(tramos)!r}. '
                'Tienen que ser los mismos indices.',
            )
        return tramos, list(orden)

    crudos = datos
    if isinstance(datos, dict):
        for clave in ('tramos', 'momentos'):
            if clave in datos:
                crudos = datos[clave]
                break
        else:
            pendiente = ' Con varias partes, correr antes `editar.py build` o `render`.' if 'archivos' in datos else ''
            raise SystemExit(
                f'{ruta} no tiene "tramos", "momentos" ni "tramos_por_archivo". Es el archivo con los '
                f'tramos que quedan.{pendiente}',
            )
    return {0: _tramos_de_lista(crudos, str(ruta))}, [0]


def _tramos_de_lista(crudos, ruta, vacia_ok=False):
    """Una lista de tramos en cualquiera de las formas aceptadas, a pares."""
    if isinstance(crudos, list) and not crudos and vacia_ok:
        return []
    if not isinstance(crudos, list) or not crudos:
        raise SystemExit(f'{ruta} no trae ningun tramo.')

    tramos = []
    for item in crudos:
        if isinstance(item, (list, tuple)) and len(item) == 2:
            tramos.append((float(item[0]), float(item[1])))
        elif isinstance(item, dict) and item.get('tramos'):
            # El contrato de tramos: un momento puede ser varios pedazos no
            # contiguos. Para saber que quedo adentro alcanza con todos ellos.
            for pedazo in item['tramos']:
                tramos.append((float(pedazo[0]), float(pedazo[1])))
        elif isinstance(item, dict) and 'inicio' in item and 'fin' in item:
            tramos.append((float(item['inicio']), float(item['fin'])))
        else:
            raise SystemExit(
                f'No entiendo un tramo de {ruta}: {item!r}. Se esperan pares [inicio, fin] o '
                'objetos con "inicio" y "fin".',
            )
    return tramos


def cortes_propuestos(tramos, duracion):
    """Lo que el plan propone SACAR: el complemento de los tramos que quedan.

    Los tramos pueden venir desordenados —el plan puede mover un bloque de
    lugar— y pueden solaparse. Para saber que se va, el orden no importa: se
    ordenan, se unen los que se tocan, y lo que queda entre medio es el corte.
    """
    if not tramos:
        return [(0.0, duracion)]
    ordenados = sorted(tramos)
    unidos = [list(ordenados[0])]
    for inicio, fin in ordenados[1:]:
        if inicio <= unidos[-1][1]:
            unidos[-1][1] = max(unidos[-1][1], fin)
        else:
            unidos.append([inicio, fin])

    cortes = []
    borde = 0.0
    for inicio, fin in unidos:
        if inicio - borde > CORTE_DESPRECIABLE:
            cortes.append((round(borde, 2), round(inicio, 2)))
        borde = max(borde, fin)
    if duracion - borde > CORTE_DESPRECIABLE:
        cortes.append((round(borde, 2), round(duracion, 2)))
    return cortes


def alinear(palabras_crudo, palabras_entregado):
    """Que palabra del crudo sobrevivio, que falta y que aparecio de mas.

    Devuelve (vivas, ausentes, agregados). `vivas` es una lista de booleanos
    paralela a las palabras del crudo: es lo que despues permite preguntarle a
    cada corte propuesto cuanto de lo suyo sigue hablando en el entregado.
    """
    tokens_crudo = [aprender.normalizar(p['texto']) for p in palabras_crudo]
    tokens_entregado = [aprender.normalizar(p['texto']) for p in palabras_entregado]
    comparador = SequenceMatcher(None, tokens_crudo, tokens_entregado, autojunk=False)
    texto_crudo = ' ' + ' '.join(tokens_crudo) + ' '

    vivas = [False] * len(palabras_crudo)
    ausentes = []
    agregados = []
    for etiqueta, i1, i2, j1, j2 in comparador.get_opcodes():
        if etiqueta == 'equal':
            for indice in range(i1, i2):
                vivas[indice] = True
            continue
        if etiqueta == 'insert' or (etiqueta == 'replace'
                                    and (i2 - i1) - (j2 - j1) < aprender.DIFERENCIA_MINIMA):
            if (j2 - j1) >= AGREGADO_MINIMO:
                huella = ' '.join(tokens_entregado[j1:min(j2, j1 + AGREGADO_HUELLA)])
                # Si el arranque del fragmento existe en el crudo, la persona lo
                # movio de lugar y el alineador perdio el match. Si no existe en
                # ningun lado, volvio a grabar ese puente. Ojo: con una frase muy
                # comun esto puede decir "movido" cuando en realidad se regrabo.
                movido = f' {huella} ' in texto_crudo
                agregados.append({
                    'palabras': j2 - j1,
                    'texto': ' '.join(p['texto'] for p in palabras_entregado[j1:j2])[:300],
                    'en_entregado_s': round(float(palabras_entregado[j1]['inicio']), 1),
                    'origen': 'movido_del_crudo' if movido else 'regrabado (no esta en el crudo)',
                })
            if etiqueta == 'replace':
                # Un replace corto es la misma frase reconocida distinto: esas
                # palabras siguen ahi, no se cortaron.
                for indice in range(i1, i2):
                    vivas[indice] = True
            continue

        if i2 <= i1:
            continue
        ausentes.append({
            'desde': i1,
            'hasta': i2,
            'posible_repeticion': aprender.es_repeticion(tokens_crudo, i1, i2),
        })
    return vivas, ausentes, agregados


def _cubierta(palabra, propuestos, arranques):
    """Si el punto medio de la palabra cae adentro de algun corte propuesto.

    Los cortes propuestos salen ordenados y sin solaparse, asi que alcanza con
    buscar el ultimo que arranca antes del punto medio. En un video de una hora
    la propuesta puede tener cientos de cortes: recorrerlos todos por cada
    palabra convierte el informe en una espera.
    """
    medio = (palabra['inicio'] + palabra['fin']) / 2
    indice = bisect_right(arranques, medio) - 1
    return indice >= 0 and propuestos[indice][1] > medio


def _por_parte(palabras):
    """Parte una corrida de palabras donde cambia el archivo del que salieron.

    Con varias partes, un hueco del alineamiento puede cruzar de un archivo al
    siguiente, y el segundo 12 de uno no tiene nada que ver con el segundo 12
    del otro. Por eso se agrupa por indice.
    """
    grupos = []
    for palabra in palabras:
        if grupos and grupos[-1][-1]['indice'] == palabra['indice']:
            grupos[-1].append(palabra)
        else:
            grupos.append([palabra])
    return grupos


def clasificar_ausentes(ausentes, propuestos, palabras_crudo):
    """Parte cada hueco del entregado en la frontera de la propuesta y lo clasifica.

    `propuestos` es {indice de archivo: [(inicio, fin), ...]}: cada palabra se
    mira contra los cortes de su propio archivo.

    Devuelve una lista plana de pedazos. Cada uno dice de que hueco salio, asi
    que el informe puede mostrar los segundos que la persona agrego sin perder
    de vista que venian pegados a un corte propuesto.
    """
    arranques = {parte: [inicio for inicio, _ in cortes] for parte, cortes in propuestos.items()}
    pedazos = []
    for hueco in ausentes:
        for palabras in _por_parte(palabras_crudo[hueco['desde']:hueco['hasta']]):
            pedazos.extend(_clasificar_hueco(hueco, palabras, propuestos, arranques))
    return pedazos


def _clasificar_hueco(hueco, palabras, propuestos, arranques):
    """Los pedazos de un hueco que cae entero dentro de un mismo archivo."""
    parte = palabras[0]['indice']
    cortes = propuestos.get(parte, [])
    bloque = (round(float(palabras[0]['inicio']), 2), round(float(palabras[-1]['fin']), 2))

    # Corridas de palabras seguidas que caen del mismo lado de la frontera.
    corridas = []
    for palabra in palabras:
        cubierta = _cubierta(palabra, cortes, arranques.get(parte, []))
        if corridas and corridas[-1][0] == cubierta:
            corridas[-1][1].append(palabra)
        else:
            corridas.append((cubierta, [palabra]))

    pedazos = []
    for indice, (cubierta, grupo) in enumerate(corridas):
        pegado_a_propuesto = any(
            corridas[vecino][0] for vecino in (indice - 1, indice + 1)
            if 0 <= vecino < len(corridas)
        )
        if cubierta:
            clase = 'confirmado'
        elif pegado_a_propuesto:
            clase = 'borde_extendido'
        elif len(grupo) >= NUEVO_MINIMO:
            clase = 'nuevo_de_la_persona'
        else:
            # Una palabra suelta lejos de todo: casi siempre es diferencia
            # de reconocimiento entre las dos pasadas del modelo.
            clase = 'menor'
        pedazos.append({
            'inicio': round(float(grupo[0]['inicio']), 2),
            'fin': round(float(grupo[-1]['fin']), 2),
            'duracion': round(float(grupo[-1]['fin']) - float(grupo[0]['inicio']), 2),
            'palabras': len(grupo),
            'texto': ' '.join(p['texto'] for p in grupo),
            'clase': clase,
            'posible_repeticion': hueco['posible_repeticion'],
            'hueco_completo': bloque,
            'indice': parte,
        })
    return pedazos


def instancias(texto, fragmento):
    """Cuantas veces aparece el fragmento, contando tambien las pegadas.

    `str.count` no sirve aca: los tokens van separados por un
    espacio y el fragmento se busca con espacio de los dos lados, asi que dos
    copias seguidas COMPARTEN el espacio del medio y el conteo sin solape se
    come la segunda.

    Verificado con una frase repetida dos veces al hilo: `str.count` devuelve 1
    donde hay 2, y el chequeo anti-artefacto concluye exactamente lo contrario
    de lo que paso —dice que el corte se revirtio cuando en realidad se aplico.
    """
    aguja = f' {fragmento} '
    total = 0
    desde = 0
    while True:
        donde = texto.find(aguja, desde)
        if donde < 0:
            return total
        total += 1
        # El espacio del final puede ser el del principio de la copia que sigue.
        desde = donde + len(aguja) - 1


def evaluar_propuestos(propuestos, palabras_crudo, vivas, tokens_crudo, tokens_entregado):
    """Que paso con cada corte que el motor propuso.

    `propuestos` es {indice de archivo: [(inicio, fin), ...]} y cada palabra
    del crudo trae el 'indice' del archivo del que salio.

    Un corte sin palabras adentro es aire puro: el alineamiento de texto no
    tiene nada que decir sobre el, y se marca asi en vez de darlo por bueno.
    """
    texto_crudo = ' ' + ' '.join(tokens_crudo) + ' '
    texto_entregado = ' ' + ' '.join(tokens_entregado) + ' '

    # Con varias partes los tiempos vuelven a cero en cada archivo: un corte
    # solo se mira contra las palabras de su propio archivo. `globales` lleva
    # de la posicion dentro de la parte a la posicion en la lista concatenada.
    globales = {}
    for posicion, palabra in enumerate(palabras_crudo):
        globales.setdefault(palabra['indice'], []).append(posicion)
    arranques_por_parte = {
        parte: [palabras_crudo[g]['inicio'] for g in posiciones] for parte, posiciones in globales.items()
    }

    cortes = [(parte, inicio, fin) for parte, lista in propuestos.items() for inicio, fin in lista]
    resultados = []
    for parte, inicio, fin in cortes:
        de_la_parte = globales.get(parte, [])
        arranques = arranques_por_parte.get(parte, [])
        # Las palabras estan ordenadas por tiempo: se entra por busqueda binaria
        # y se sale al pasarse. Recorrerlas todas por cada corte es lo que hace
        # que un video largo con cientos de cortes tarde en vez de responder.
        adentro = []
        local = max(0, bisect_left(arranques, inicio - 0.05))
        while local < len(de_la_parte) and palabras_crudo[de_la_parte[local]]['inicio'] <= fin + 0.05:
            if palabras_crudo[de_la_parte[local]]['fin'] <= fin + 0.05:
                adentro.append(de_la_parte[local])
            local += 1
        if not adentro:
            resultados.append({
                'indice': parte, 'inicio': inicio, 'fin': fin, 'duracion': round(fin - inicio, 2),
                'palabras': 0, 'estado': 'solo_aire',
            })
            continue
        sobreviven = sum(1 for indice in adentro if vivas[indice])
        fraccion = sobreviven / len(adentro)
        if fraccion <= SOBREVIVE_CONFIRMADO:
            estado = 'confirmado'
        elif fraccion >= SOBREVIVE_REVERTIDO:
            estado = 'revertido_total'
        else:
            estado = 'revertido_parcial'
        resultado = {
            'indice': parte,
            'inicio': inicio,
            'fin': fin,
            'duracion': round(fin - inicio, 2),
            'palabras': len(adentro),
            'sobreviven': sobreviven,
            'fraccion_viva': round(fraccion, 2),
            'estado': estado,
            'texto_vivo': ' '.join(palabras_crudo[i]['texto'] for i in adentro if vivas[i])[:200],
        }
        if estado.startswith('revertido'):
            # Anti-artefacto: si la frase se dice varias veces, el alineador
            # puede haber matcheado la copia que no es. Contar instancias lo
            # resuelve: si en el entregado aparece menos veces que en el crudo,
            # una se fue, y el corte esta aplicado.
            fragmento = ' '.join(tokens_crudo[i] for i in adentro if tokens_crudo[i])
            if fragmento:
                en_entregado = instancias(texto_entregado, fragmento)
                en_crudo = instancias(texto_crudo, fragmento)
                resultado['instancias_crudo'] = en_crudo
                resultado['instancias_entregado'] = en_entregado
                resultado['probable_artefacto'] = en_entregado < en_crudo
        resultados.append(resultado)
    return resultados


def informe(resumen, nuevos, bordes, revertidos, agregados, varias_partes=False):
    """El informe legible. Va a stdout; el ruido de proceso va a stderr.

    Con varias partes cada linea lleva el indice del archivo delante: el
    segundo que sigue es sobre ese archivo, no sobre el timeline.
    """
    mmss = aprender.mmss

    def parte(item):
        return f'#{item["indice"]} ' if varias_partes else ''

    print('\n========== RESUMEN ==========')
    print(json.dumps(resumen, ensure_ascii=False, indent=1))

    print('\n========== CORTES NUEVOS DE LA PERSONA (lo que el motor no vio) ==========')
    if not nuevos:
        print('Ninguno: todo lo que falta en el entregado ya estaba propuesto.')
    for hueco in sorted(nuevos, key=lambda h: (h['indice'], h['inicio'])):
        repetido = '  [repeticion]' if hueco['posible_repeticion'] else ''
        print(f'{parte(hueco)}[{mmss(hueco["inicio"])}-{mmss(hueco["fin"])}] '
              f'{hueco["duracion"]:>5.1f}s{repetido}  "{hueco["texto"][:130]}"')

    print('\n========== CORTES REVERTIDOS (el motor se paso) ==========')
    if not revertidos:
        print('Ninguno.')
    for corte in sorted(revertidos, key=lambda c: (c['indice'], c['inicio'])):
        artefacto = '  [probable artefacto del alineador]' if corte.get('probable_artefacto') else ''
        print(f'{parte(corte)}[{mmss(corte["inicio"])}-{mmss(corte["fin"])}] {corte["estado"]:<17} '
              f'sobrevive {corte["fraccion_viva"]:.0%}{artefacto}  "{corte["texto_vivo"][:110]}"')

    if bordes:
        print('\n========== BORDES EXTENDIDOS (pegado a un corte propuesto) ==========')
        for hueco in sorted(bordes, key=lambda h: (h['indice'], h['inicio'])):
            print(f'{parte(hueco)}[{mmss(hueco["inicio"])}-{mmss(hueco["fin"])}] '
                  f'{hueco["duracion"]:>5.1f}s  {hueco["palabras"]} palabras  "{hueco["texto"][:100]}"')

    if agregados:
        print('\n========== EN EL ENTREGADO Y NO EN EL CRUDO ==========')
        for agregado in agregados:
            print(f'~{agregado["en_entregado_s"]}s [{agregado["origen"]}] '
                  f'"{agregado["texto"][:110]}"')


def leer_trabajo(carpeta):
    """Los archivos del analisis de editar.py, o None si la carpeta no tiene.

    De trabajo.json salen la ruta de cada parte —para verificar que cada
    transcripcion es del archivo que corresponde— y su duracion medida por
    ffprobe al analizar. Sin el, comparar sigue, pero con menos certeza.
    """
    ruta = Path(carpeta) / 'trabajo.json'
    if not ruta.exists():
        return None
    try:
        datos = json.loads(ruta.read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError) as fallo:
        raise SystemExit(f'No pude leer {ruta}: {fallo}') from fallo
    archivos = datos.get('archivos') if isinstance(datos, dict) else None
    return archivos if isinstance(archivos, list) else None


def ruta_de_transcripcion(carpeta, indice, archivos):
    """Donde dejo editar.py la transcripcion de la parte `indice`.

    Lo que diga trabajo.json manda. Si no lo dice, el nombre que usa
    editar.py: transcripcion.json para la primera, transcripcion-<i>.json
    para las demas.
    """
    if archivos and indice < len(archivos) and archivos[indice].get('transcripcion'):
        return Path(archivos[indice]['transcripcion'])
    sufijo = '' if indice == 0 else f'-{indice}'
    return Path(carpeta) / f'transcripcion{sufijo}.json'


def transcripcion_de_parte(carpeta, indice, archivos, crudo, modelo):
    """La transcripcion de una parte del crudo, verificada contra su archivo.

    El origen esperado es --crudo (una sola parte) o la ruta que trabajo.json
    guarda para esa parte. Se compara con el campo 'archivo' de la
    transcripcion; si no coinciden, se aborta: esa transcripcion es del
    analisis de editar.py y no se pisa. Sin origen esperado no hay contra que
    verificar, y se dice de que archivo es la que se va a usar.
    """
    ruta_json = ruta_de_transcripcion(carpeta, indice, archivos)
    esperado = None
    if crudo is not None:
        esperado = Path(crudo)
    elif archivos and indice < len(archivos) and archivos[indice].get('ruta'):
        esperado = Path(archivos[indice]['ruta'])

    if esperado is not None and esperado.exists():
        datos, _ = aprender.transcripcion_de(esperado, ruta_json, modelo, ajena=True)
        return datos

    if not ruta_json.exists():
        if esperado is not None:
            raise SystemExit(f'No existe {esperado} ni su transcripcion {ruta_json}.')
        raise SystemExit(
            f'No se encontro {ruta_json} y no se indico cual es el crudo. Indicarlo con --crudo.',
        )
    registrado = aprender.origen_de(ruta_json)
    if esperado is not None:
        # El original ya no esta donde decia el analisis, pero su transcripcion
        # si: sirve, siempre que sea de ese archivo.
        if registrado is None or not aprender.mismo_archivo(registrado, esperado):
            raise SystemExit(
                f'{ruta_json} es de {registrado or "un archivo no registrado"}, no de {esperado}.',
            )
    else:
        print(
            f'Aviso: sin --crudo ni trabajo.json no hay contra que verificar {ruta_json.name}; '
            f'segun su contenido es de {registrado or "un archivo no registrado"}.',
            file=sys.stderr,
        )
    try:
        return json.loads(ruta_json.read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError) as fallo:
        raise SystemExit(f'No pude leer {ruta_json}: {fallo}') from fallo


def main():
    parser = argparse.ArgumentParser(
        description='Compara los cortes que propuso el motor contra el video que se entrego.',
    )
    parser.add_argument('--export', required=True, help='El video final, ya entregado o publicado')
    parser.add_argument('--slug', default=None, help='Carpeta de trabajo del video')
    parser.add_argument('--carpeta', default=None,
                        help='Carpeta de trabajo por ruta, cuando no esta bajo workspace/editar/')
    parser.add_argument('--cortes', default=None,
                        help='El JSON con los tramos que quedan. Sin esto: <carpeta>/cortes.json')
    parser.add_argument('--tramos', default=None,
                        help='Los tramos a mano, "12.4-30.1,95-103.2", en vez de leerlos del archivo. '
                             'Solo con un archivo')
    parser.add_argument('--crudo', default=None,
                        help='El crudo, cuando es un solo archivo. Hace falta si la carpeta no tiene '
                             'transcripcion.json ni trabajo.json. Con varias partes, las rutas salen '
                             'de trabajo.json')
    parser.add_argument('--salida', default=None,
                        help='JSON de salida. Sin esto: <carpeta>/comparacion.json')
    parser.add_argument('--modelo', default=None,
                        help='Modelo de Whisper para transcribir el entregado. Tiene que ser el mismo '
                             'con el que se transcribio el crudo')
    parser.add_argument('--rehacer', action='store_true',
                        help='Vuelve a transcribir el entregado aunque ya este en la carpeta')
    args = parser.parse_args()

    if args.carpeta:
        carpeta = Path(args.carpeta)
        carpeta.mkdir(parents=True, exist_ok=True)
    elif args.slug:
        carpeta = config.carpeta_trabajo(args.slug)
    else:
        print('Falta --slug (o --carpeta): es la carpeta de trabajo del video.', file=sys.stderr)
        return 1
    salida = Path(args.salida) if args.salida else carpeta / 'comparacion.json'
    entregado = Path(args.export)
    print(f'Carpeta de trabajo: {carpeta}', file=sys.stderr)

    archivos = leer_trabajo(carpeta)

    # Los tramos que el plan deja adentro, por archivo.
    if args.tramos:
        if archivos and len(archivos) > 1:
            print(
                f'--tramos sirve para un solo archivo y el analisis tiene {len(archivos)}. '
                'Con varias partes, los tramos se leen de cortes.json.',
                file=sys.stderr,
            )
            return 1
        try:
            tramos_por_parte, orden = {0: ritmo.parsear_tramos(args.tramos)}, [0]
        except ValueError as fallo:
            print(fallo, file=sys.stderr)
            return 1
    else:
        ruta_cortes = Path(args.cortes) if args.cortes else carpeta / 'cortes.json'
        if not ruta_cortes.exists():
            print(
                f'No encontre {ruta_cortes}. Es el plan de corte del motor, y sin el no hay '
                'propuesta contra la cual comparar. Se puede pasar a mano con --tramos.',
                file=sys.stderr,
            )
            return 1
        tramos_por_parte, orden = leer_tramos(ruta_cortes)

    varias_partes = len(tramos_por_parte) > 1
    if varias_partes and args.crudo:
        print(
            f'El plan tiene {len(tramos_por_parte)} partes y --crudo nombra un solo archivo. '
            'Con varias partes, las rutas salen de trabajo.json.',
            file=sys.stderr,
        )
        return 1
    if archivos and max(tramos_por_parte) >= len(archivos):
        print(
            f'El plan nombra la parte {max(tramos_por_parte)} y el analisis tiene '
            f'{len(archivos)} archivos. cortes.json y trabajo.json no son del mismo analisis.',
            file=sys.stderr,
        )
        return 1

    # Las transcripciones del crudo las escribio el motor en esta misma
    # carpeta, una por parte. Se concatenan en el orden del timeline —el del
    # video entregado— y cada palabra lleva el indice de su archivo: los
    # tiempos vuelven a cero en cada parte y sin el indice no se
    # sabe a que archivo pertenece un segundo. Se validan ANTES de transcribir
    # el entregado: descubrir que falta el tiempo por palabra despues de pasar
    # el video final por la GPU es tirar el tiempo.
    print('[1/2] Transcripcion del crudo...', file=sys.stderr)
    palabras_crudo = []
    duraciones = {}
    origenes_duracion = {}
    for indice in orden:
        datos = transcripcion_de_parte(carpeta, indice, archivos, args.crudo, args.modelo)
        etiqueta = f'del crudo, parte {indice}' if varias_partes else 'del crudo'
        palabras = aprender.leer_palabras(datos, etiqueta)
        for palabra in palabras:
            palabra['indice'] = indice
        palabras_crudo.extend(palabras)

        # La duracion de cada parte cierra su ultimo corte: lo que va del final
        # del ultimo tramo al final del archivo tambien se propone sacar.
        if args.crudo:
            try:
                duraciones[indice] = silencios.duracion_de(Path(args.crudo))
            except RuntimeError as fallo:
                print(fallo, file=sys.stderr)
                return 1
            origenes_duracion[indice] = 'ffprobe sobre el crudo'
        elif archivos and archivos[indice].get('duracion'):
            duraciones[indice] = float(archivos[indice]['duracion'])
            origenes_duracion[indice] = 'trabajo.json (medida al analizar)'
        else:
            # Sin el archivo, el ultimo tiempo conocido es el de la ultima
            # palabra. Es menos que la duracion real y se dice, en vez de
            # estimar de mas.
            fin_tramos = max((fin for _, fin in tramos_por_parte[indice]), default=0.0)
            duraciones[indice] = max(palabras[-1]['fin'], fin_tramos)
            origenes_duracion[indice] = 'ultima palabra de la transcripcion (sin --crudo ni trabajo.json)'

    print('[2/2] Transcripcion del entregado...', file=sys.stderr)
    datos_entregado, _ = aprender.transcripcion_de(
        entregado, carpeta / 'transcripcion-entregado.json', args.modelo, args.rehacer)
    palabras_entregado = aprender.leer_palabras(datos_entregado, 'del entregado')

    propuestos = {
        indice: cortes_propuestos(tramos_por_parte[indice], duraciones[indice]) for indice in orden
    }
    vivas, ausentes, agregados = alinear(palabras_crudo, palabras_entregado)
    ausentes = clasificar_ausentes(ausentes, propuestos, palabras_crudo)

    tokens_crudo = [aprender.normalizar(p['texto']) for p in palabras_crudo]
    tokens_entregado = [aprender.normalizar(p['texto']) for p in palabras_entregado]
    resultados = evaluar_propuestos(propuestos, palabras_crudo, vivas, tokens_crudo, tokens_entregado)

    nuevos = [h for h in ausentes if h['clase'] == 'nuevo_de_la_persona' and h['palabras'] >= NUEVO_MINIMO]
    bordes = [h for h in ausentes if h['clase'] == 'borde_extendido']
    revertidos = [r for r in resultados if str(r.get('estado', '')).startswith('revertido')]
    confirmados = [r for r in resultados if r.get('estado') == 'confirmado']
    con_palabras = [r for r in resultados if r.get('palabras')]

    todos_los_propuestos = [corte for lista in propuestos.values() for corte in lista]
    resumen = {
        'entregado': str(entregado),
        'partes': len(orden),
        'orden_de_las_partes': orden,
        'duracion_crudo_s': round(sum(duraciones.values()), 1),
        'origen_duracion': (origenes_duracion[orden[0]] if not varias_partes
                            else {str(i): origenes_duracion[i] for i in orden}),
        'palabras_crudo': len(palabras_crudo),
        'palabras_entregado': len(palabras_entregado),
        'tramos_que_quedan': sum(len(lista) for lista in tramos_por_parte.values()),
        'cortes_propuestos': len(todos_los_propuestos),
        'segundos_propuestos': round(sum(fin - inicio for inicio, fin in todos_los_propuestos), 1),
        'propuestos_confirmados': len(confirmados),
        'propuestos_revertidos': len(revertidos),
        'revertidos_probable_artefacto': sum(1 for r in revertidos if r.get('probable_artefacto')),
        # De los cortes que tenian habla adentro, cuantos aguantaron. Los de
        # solo aire quedan afuera: el texto no puede decir nada sobre ellos.
        'acuerdo_pct': (round(len(confirmados) / len(con_palabras) * 100, 1)
                        if con_palabras else None),
        'cortes_nuevos_de_la_persona': len(nuevos),
        'segundos_nuevos': round(sum(h['duracion'] for h in nuevos), 1),
        'bordes_extendidos': len(bordes),
        'segundos_extendidos': round(sum(h['duracion'] for h in bordes), 1),
        'agregados_en_entregado': len(agregados),
    }

    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_text(
        json.dumps(
            {
                'resumen': resumen,
                'cortes_nuevos_de_la_persona': sorted(nuevos, key=lambda h: (h['indice'], h['inicio'])),
                'bordes_extendidos': sorted(bordes, key=lambda h: (h['indice'], h['inicio'])),
                'cortes_propuestos': resultados,
                'agregados_en_entregado': agregados,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding='utf-8',
    )

    informe(resumen, nuevos, bordes, revertidos, agregados, varias_partes)
    print(f'\nDetalle completo en {salida}')
    print('Lo que se aprenda de esto lo consolida una persona: el sistema no escribe criterio solo.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
