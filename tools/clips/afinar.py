#!/usr/bin/env python3
"""
Transcribe con un modelo bueno los tramos que el plan eligio, y solo esos.

Existe para cerrar un hueco del proceso. Elegir momentos y montarlos usan dos
transcripciones distintas y por buenas razones:

  Para ELEGIR   `small` sobre el video entero. Cuarenta y siete minutos en unos
                diez. Alcanza para leer y decidir.
  Para QUEMAR   `medium` sobre los tramos elegidos. Escribe bien los nombres
                propios y pone puntuacion, que es lo que necesita el montaje
                para cortar en fin de frase.

El problema es que la segunda solo se puede hacer DESPUES de elegir, y hasta
ahora era un paso manual que se olvidaba. El resultado: se volvia a elegir, el
plan quedaba con momentos en tramos sin transcripcion fina, y el montaje los
salteaba. Esto lo automatiza: lee el plan, mira que tramos ya estan cubiertos, y
transcribe unicamente los que faltan.

Es incremental a proposito. Volver a correrlo despues de agregar un momento
transcribe ese y nada mas.

Un momento puede ser varios rangos no contiguos del video (`tramos` en el
plan), y la cobertura se evalua rango por rango: que el primero ya este
transcrito no dice nada del segundo, que puede estar diez minutos despues.

Que ya esta transcrito no se deduce de las palabras: se lee de un registro. El
JSON de salida guarda en `cubierto` los rangos del video que efectivamente se
escucharon. Las palabras no alcanzan para saberlo, porque un silencio no deja
palabras: un hueco sin texto puede ser una pausa ya transcrita o audio que nadie
escucho. Antes se daba un rango por cubierto con que tuviera UNA palabra, y un
momento que se superponia apenas con otro quedaba sin afinar; el montaje lo
cortaba en la ultima palabra que encontraba, sin avisar.

Uso:
    python afinar.py --plan workspace/clips/<slug>/momentos.json
    python afinar.py --plan ... --rehacer          # ignora lo ya cubierto
    python afinar.py --plan ... --dry-run          # dice que haria
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

# Que rangos forman un momento lo decide montar.py, que es quien los corta. Se
# usa su lector y no se escribe otro: si cada uno leyera el plan a su manera,
# esto podria transcribir rangos distintos de los que despues se montan, y el
# momento se saltearia sin que se entienda por que.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from montar import rangos_de  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import studio_config  # noqa: E402  el idioma del contenido, de config.json

IDIOMA = os.environ.get('EDITAR_IDIOMA') or studio_config.language()

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, 'reconfigure'):
        _stream.reconfigure(encoding='utf-8')

MODELO = 'medium'

# Terminos propios del canal. Sin esto el modelo escribe "clod" donde se dice
# Claude y "prom" donde se dice prompt, y eso termina quemado en el video.
VOCABULARIO = studio_config.brand().get('vocabulary') or 'Claude, Claude Code, ChatGPT, CRM, Google Drive, prompt, skill, IA, SOP'

# Aire alrededor del tramo. El montaje mueve los bordes a fin de frase, asi que
# necesita palabras un poco antes y un poco despues de lo que pidio el plan.
AIRE = 6.0

# Los rangos se guardan y se comparan con la precision con la que se le pasan a
# ffmpeg. Sin redondear, 90.0 - 6.0 podria no dar igual a los 84.0 registrados
# y un rango ya hecho se volveria a transcribir en cada corrida.
DECIMALES = 3


def correr(comando):
    return subprocess.run(comando, capture_output=True, text=True, encoding='utf-8', errors='replace')


def unir(rangos):
    """Junta los rangos que se tocan o se pisan, ordenados y sin repetir."""
    unidos = []
    for inicio, fin in sorted(rangos):
        if unidos and inicio <= unidos[-1][1]:
            unidos[-1][1] = max(unidos[-1][1], fin)
        else:
            unidos.append([inicio, fin])
    return [(inicio, fin) for inicio, fin in unidos]


def cubierto(cubiertos, inicio, fin):
    """Si el rango entero ya se transcribio, de punta a punta.

    Tiene que caer completo dentro de lo registrado. Que haya palabras adentro
    no alcanza: un rango de 100 a 300 con palabras solo entre 100 y 110 tiene
    doscientos segundos que nadie escucho.
    """
    return any(desde <= inicio and fin <= hasta for desde, hasta in unir(cubiertos))


def necesario(inicio, fin, aire):
    """Lo que hay que escuchar para un rango del plan: el rango mas su aire.

    La cobertura se mide sobre esto y no sobre el rango pelado: un rango que
    queda a menos de `aire` del borde de lo transcrito deja al montaje sin
    palabras para mover el corte a fin de frase.
    """
    return round(max(0.0, inicio - aire), DECIMALES), round(fin + aire, DECIMALES)


def planificar(momentos, cubiertos, aire):
    """Decide que se escucha. No toca disco: es lo que muestra --dry-run.

    Devuelve (listos, bloques, invalidos). `listos` son los rangos del plan que
    ya estaban cubiertos; `bloques`, lo que hay que transcribir, cada uno con
    las etiquetas de los rangos que lo piden; `invalidos`, los momentos cuyo
    `tramos` no se puede leer, que el montaje tambien va a saltear.

    Un bloque absorbe cualquier otro rango, pendiente o ya cubierto, con el que
    se toque. Transcribir por separado dos rangos que se pisan duplicaria las
    palabras del medio, y el montaje las quemaria dos veces. Transcribir solo el
    pedazo que falta dejaria una costura: audio cortado a mitad de palabra en un
    punto que puede caer adentro de un tramo. Volver a escuchar lo ya cubierto
    cuesta segundos de GPU; la costura cuesta un subtitulo roto.
    """
    cubiertos = unir(cubiertos)
    listos, pendientes, invalidos = [], [], []
    for numero, momento in enumerate(momentos, start=1):
        if momento.get('incluido') is False:
            continue
        try:
            rangos, problema = rangos_de(momento)
        except (KeyError, TypeError, ValueError):
            rangos, problema = None, 'le faltan `inicio` y `fin` numericos'
        if problema:
            invalidos.append((numero, problema))
            continue
        for posicion, (inicio, fin) in enumerate(rangos, start=1):
            # Un momento de un solo rango se sigue nombrando por su numero, como
            # siempre; el sufijo aparece solo cuando hay mas de uno.
            etiqueta = str(numero) if len(rangos) == 1 else f'{numero}.{posicion}'
            desde, hasta = necesario(inicio, fin, aire)
            if cubierto(cubiertos, desde, hasta):
                listos.append((etiqueta, inicio, fin))
            else:
                pendientes.append((desde, hasta, etiqueta))

    # Barrido por inicio sobre lo registrado y lo pendiente juntos. Lo que queda
    # conectado forma un bloque; un bloque sin pendientes no se toca.
    bloques = []
    todos = sorted([(a, b, None) for a, b in cubiertos] + pendientes, key=lambda rango: (rango[0], rango[1]))
    for desde, hasta, etiqueta in todos:
        if bloques and desde <= bloques[-1]['hasta']:
            bloque = bloques[-1]
            bloque['hasta'] = max(bloque['hasta'], hasta)
        else:
            bloque = {'desde': desde, 'hasta': hasta, 'etiquetas': [], 'rehace': False}
            bloques.append(bloque)
        if etiqueta is None:
            bloque['rehace'] = True
        else:
            bloque['etiquetas'].append(etiqueta)
    return listos, [bloque for bloque in bloques if bloque['etiquetas']], invalidos


def _rangos_validos(registro):
    return isinstance(registro, list) and all(
        isinstance(rango, list) and len(rango) == 2
        and all(isinstance(valor, (int, float)) and not isinstance(valor, bool) for valor in rango)
        and rango[1] > rango[0]
        for rango in registro
    )


def leer_previo(salida):
    """Lo que ya se transcribio: (segmentos, rangos cubiertos).

    Un archivo que no se puede leer, o que no registra que rangos cubre, se
    rehace entero. Lo segundo pasa con un JSON escrito por una version anterior
    de este script: tiene palabras pero no dice que audio se escucho, y
    deducirlo de las palabras es el error que este registro corrige. Rehacerlo
    cuesta transcribir una vez los tramos del plan.
    """
    try:
        datos = json.loads(salida.read_text(encoding='utf-8'))
    except (json.JSONDecodeError, UnicodeDecodeError):
        print(f'{salida.name} no es JSON valido: se rehace entero.', file=sys.stderr)
        return [], []
    registro = datos.get('cubierto') if isinstance(datos, dict) else None
    if not _rangos_validos(registro):
        print(
            f'{salida.name} no registra que rangos del video cubre (lo escribio una version '
            f'anterior de afinar.py): se rehace entero, por unica vez.',
            file=sys.stderr,
        )
        return [], []
    return datos.get('segmentos', []), unir((float(a), float(b)) for a, b in registro)


def guardar(salida, video, segmentos, cubiertos):
    """Escribe el JSON con la forma de transcribir.py, mas el registro.

    Se escribe despues de cada bloque y no al final: si el quinto falla, los
    cuatro anteriores quedan hechos y registrados, y la corrida siguiente
    arranca desde ahi. Va a un .tmp y despues se reemplaza, para que un corte a
    mitad de escritura no deje un archivo roto que obligue a rehacer todo.
    """
    # Ordenados por tiempo: el montaje recorre la lista asumiendo que avanza.
    ordenados = sorted(segmentos, key=lambda segmento: segmento['inicio'])
    temporal = salida.with_name(salida.name + '.tmp')
    temporal.write_text(
        json.dumps(
            {
                'archivo': str(video),
                'idioma': IDIOMA,
                'segmentos': ordenados,
                'cubierto': [[round(a, DECIMALES), round(b, DECIMALES)] for a, b in unir(cubiertos)],
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding='utf-8',
    )
    temporal.replace(salida)
    return ordenados


def main():
    parser = argparse.ArgumentParser(
        description='Transcribe con un modelo bueno los tramos que el plan eligio.',
    )
    parser.add_argument('--plan', required=True, help='El momentos.json')
    parser.add_argument('--salida', default=None,
                        help='JSON a escribir (default: palabras_medium.json junto al plan)')
    parser.add_argument('--modelo', default=MODELO, help=f'Modelo whisper (default: {MODELO})')
    parser.add_argument('--vocabulario', default=VOCABULARIO, help='Terminos propios, separados por coma')
    parser.add_argument('--aire', type=float, default=AIRE, help=f'Segundos de margen (default: {AIRE})')
    parser.add_argument('--rehacer', action='store_true', help='Transcribe todo, ignorando lo ya cubierto')
    parser.add_argument('--dry-run', action='store_true', help='Dice que haria, sin transcribir')
    args = parser.parse_args()

    plan_ruta = Path(args.plan)
    if not plan_ruta.exists():
        print(f'No existe el plan: {plan_ruta}', file=sys.stderr)
        return 1

    try:
        plan = json.loads(plan_ruta.read_text(encoding='utf-8'))
    except json.JSONDecodeError as error:
        print(f'El plan no es JSON valido: {error}', file=sys.stderr)
        return 1

    carpeta = plan_ruta.parent
    video = Path(plan.get('video', ''))
    if not video.exists():
        print(f'El plan apunta a un video que no existe: {video}', file=sys.stderr)
        return 1

    momentos = plan.get('momentos', [])
    if not momentos:
        print('El plan no tiene momentos.', file=sys.stderr)
        return 1

    salida = Path(args.salida) if args.salida else carpeta / 'palabras_medium.json'

    segmentos, cubiertos = [], []
    if salida.exists() and not args.rehacer:
        segmentos, cubiertos = leer_previo(salida)

    listos, bloques, invalidos = planificar(momentos, cubiertos, args.aire)

    for numero, problema in invalidos:
        print(f'[{numero}] {problema}. El montaje tambien lo va a saltear: hay que corregirlo en el plan.',
              file=sys.stderr)
    for etiqueta, inicio, fin in listos:
        print(f'[{etiqueta}] {inicio:.0f}-{fin:.0f}s: ya cubierto.', file=sys.stderr)

    if not bloques:
        print('\nNada que transcribir: los tramos incluidos ya estan cubiertos.', file=sys.stderr)
        return 0

    print(f'\nFaltan {len(bloques)} bloque(s):', file=sys.stderr)
    for bloque in bloques:
        desde, hasta = bloque['desde'], bloque['hasta']
        extra = '  (rehace audio ya cubierto que se toca con este bloque)' if bloque['rehace'] else ''
        print(f'  [{", ".join(bloque["etiquetas"])}] {desde:.0f}-{hasta:.0f}s  ({hasta - desde:.0f}s){extra}',
              file=sys.stderr)

    if args.dry_run:
        return 0

    if shutil.which('ffmpeg') is None:
        print('No encontre `ffmpeg`. En Windows: winget install Gyan.FFmpeg', file=sys.stderr)
        return 1

    transcribir = Path(__file__).resolve().parent.parent / 'transcribir' / 'transcribir.py'
    if not transcribir.exists():
        print(f'No encontre el transcriptor en {transcribir}', file=sys.stderr)
        return 1

    salida.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        for indice, bloque in enumerate(bloques, start=1):
            desde, hasta = bloque['desde'], bloque['hasta']
            quien = ', '.join(bloque['etiquetas'])
            recorte = Path(tmp) / f'bloque_{indice}.wav'
            print(f'\n[{quien}] extrayendo {desde:.0f}-{hasta:.0f}s ...', file=sys.stderr)
            extraccion = correr([
                'ffmpeg', '-v', 'error', '-ss', f'{desde:.3f}', '-t', f'{hasta - desde:.3f}',
                '-i', str(video.resolve()), '-vn', '-ac', '1', '-ar', '16000',
                '-y', str(recorte),
            ])
            if extraccion.returncode != 0 or not recorte.exists():
                print(f'     no se pudo extraer el audio:\n{extraccion.stderr[-500:]}', file=sys.stderr)
                return 1

            parcial = Path(tmp) / f'bloque_{indice}.json'
            print(f'[{quien}] transcribiendo con {args.modelo} ...', file=sys.stderr)
            resultado = correr([
                sys.executable, str(transcribir), str(recorte),
                '--modelo', args.modelo, '--idioma', IDIOMA, '--palabras',
                '--desfase', f'{desde:.3f}',
                '--vocabulario', args.vocabulario,
                '--json', str(parcial),
            ])
            if resultado.returncode != 0 or not parcial.exists():
                print(f'     fallo la transcripcion:\n{resultado.stderr[-800:]}', file=sys.stderr)
                return 1

            nuevos = json.loads(parcial.read_text(encoding='utf-8')).get('segmentos', [])
            # Lo viejo que cae adentro del bloque se reemplaza, no se suma: el
            # bloque ya lo volvio a escuchar entero, y sumarlo duplicaria cada
            # palabra. Se decide por el punto medio del segmento, el mismo
            # criterio con el que el montaje asigna una palabra a un tramo.
            segmentos = [
                segmento for segmento in segmentos
                if not desde <= (segmento['inicio'] + segmento['fin']) / 2 <= hasta
            ] + nuevos
            cubiertos = unir(cubiertos + [(desde, hasta)])
            segmentos = guardar(salida, video, segmentos, cubiertos)
            print(f'[{quien}] {len(nuevos)} segmento(s).', file=sys.stderr)

    palabras = sum(len(segmento.get('palabras', [])) for segmento in segmentos)
    print(f'\n{salida}: {len(segmentos)} segmento(s), {palabras} palabras.', file=sys.stderr)
    return 0


if __name__ == '__main__':
    sys.exit(main())
