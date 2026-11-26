#!/usr/bin/env python3
"""
Transcribe un archivo de audio o video local, con tiempos.

Existe para un caso puntual: video propio que NO esta en YouTube. Para un video
publicado, la transcripcion con tiempos ya esta disponible sin credenciales ni
GPU (ver tools/youtube-transcript/), y bajarla es gratis e instantaneo. Esto es
el camino de al lado, no el principal.

La salida es identica a la de `transcript.py --segmentos`:

    [12.4s -> 16.1s] texto del tramo

Esa forma no es casual: es lo que el paso de eleccion de sacar-clips lee. Que
las dos fuentes emitan el mismo formato es lo que permite que el resto del
pipeline no sepa ni le importe de donde salio el texto.

Dependencia OPCIONAL. Sin `faster-whisper` instalado esto no corre, y el camino
comun del sistema no lo necesita nunca.

EL GLOSARIO. Lo que Whisper escribe mal y como va (Reglas -> Palabras del
panel, en la API del Hub) se corrige aca, una sola vez, al escribir la
transcripcion: el texto que sale por pantalla y el --json, segmentos y
palabras, ya lo traen corregido, y el --json dice con que glosario
(`glosario`: cuantas entradas, de cuando y si salio de la API o de su copia).
Ver glosario.py.

Uso:
    python transcribir.py <archivo> [--modelo large-v3-turbo] [--idioma es] [--json salida.json]
"""

import argparse
import importlib
import json
import os
import pathlib
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import glosario  # noqa: E402  lo que Whisper escribe mal, desde la API del Hub

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, 'reconfigure'):
        _stream.reconfigure(encoding='utf-8')

# Con GPU se usa `large-v3-turbo`: en espanol es bastante mejor que `medium`,
# y con cuatro capas de decoder rinde mas rapido en una placa de gama media.
# Sin GPU se cae a `small`, el punto de equilibrio para LEER: alcanza para
# elegir momentos y tarda un quinto del tiempo real. Para un subtitulo que se
# quema en el video, `small` NO alcanza: escribe "clod" por Claude, "prom" por
# prompt, y no pone un solo signo de puntuacion; ahi va el modelo grande con
# --vocabulario.
# WHISPER_MODELO fuerza uno u otro y lo comparten los dos scripts que
# transcriben.
MODELO_GPU = 'large-v3-turbo'
MODELO_CPU = 'small'


def _cargar_dll_cuda():
    """Suma al PATH de DLLs las librerias CUDA que vienen por pip.

    Sin esto, ctranslate2 no encuentra cuBLAS ni cuDNN cuando estan instaladas
    como paquetes de Python en vez de como toolkit del sistema, y la carga del
    modelo falla con `Library cublas64_12.dll is not found`.

    Tiene que correr ANTES de que se importe ctranslate2: el directorio de DLLs
    se lee al cargar la libreria nativa, no al usarla. Por eso se llama al
    importar este modulo y no dentro de la funcion que elige dispositivo.
    """
    carpetas = []
    for paquete in ('nvidia.cublas', 'nvidia.cudnn'):
        try:
            modulo = importlib.import_module(paquete)
        except ImportError:
            continue
        for ruta in getattr(modulo, '__path__', []):
            carpeta = pathlib.Path(ruta) / 'bin'
            if carpeta.is_dir():
                carpetas.append(str(carpeta))
    if not carpetas:
        return
    # Las dos cosas hacen falta: add_dll_directory no alcanza porque la libreria
    # nativa de ctranslate2 resuelve cublas por el PATH del proceso.
    os.environ['PATH'] = os.pathsep.join(carpetas) + os.pathsep + os.environ.get('PATH', '')
    if hasattr(os, 'add_dll_directory'):
        for carpeta in carpetas:
            try:
                os.add_dll_directory(carpeta)
            except OSError:
                pass


_cargar_dll_cuda()


def detectar_dispositivo():
    """GPU si hay una utilizable, CPU si no. Nunca falla: elige y sigue."""
    try:
        import ctranslate2  # noqa: PLC0415

        if ctranslate2.get_cuda_device_count() > 0:
            return 'cuda', 'float16'
    except Exception:
        # ctranslate2 viene con faster-whisper; si falla la consulta, CPU.
        pass
    return 'cpu', 'int8'


def modelo_por_defecto(dispositivo):
    """El de WHISPER_MODELO si esta seteado; si no, el que aguanta el equipo."""
    forzado = os.environ.get('WHISPER_MODELO', '').strip()
    if forzado:
        return forzado
    return MODELO_GPU if dispositivo == 'cuda' else MODELO_CPU


def main():
    parser = argparse.ArgumentParser(
        description='Transcribe un archivo local con tiempos, en el formato que consume sacar-clips.',
    )
    parser.add_argument('archivo', help='Ruta al audio o video')
    parser.add_argument('--modelo', default=None,
                        help=f'Modelo whisper. Sin esto: {MODELO_GPU} con GPU, {MODELO_CPU} sin ella, '
                             'o lo que diga WHISPER_MODELO')
    parser.add_argument('--idioma', default=None, help='Codigo de idioma. Sin esto, lo detecta')
    parser.add_argument('--json', dest='json_salida', help='Ademas, escribe los segmentos crudos a este archivo')
    parser.add_argument('--desfase', type=float, default=0.0,
                        help='Segundos a sumar a cada tiempo. Sirve cuando se transcribe un recorte '
                             'y los tiempos tienen que quedar sobre la linea del video entero')
    parser.add_argument('--vocabulario', default=None,
                        help='Terminos propios separados por coma (marcas, productos). El modelo los usa '
                             'como pista: sin esto escribe "clod" donde dice Claude')
    parser.add_argument(
        '--palabras',
        action='store_true',
        help='Incluye el tiempo de cada palabra en el --json. Es lo que necesita subtitular.py',
    )
    args = parser.parse_args()

    fuente = Path(args.archivo)
    if not fuente.exists():
        print(f'No existe: {fuente}', file=sys.stderr)
        return 1

    try:
        from faster_whisper import WhisperModel  # noqa: PLC0415
    except ImportError:
        print(
            'Falta `faster-whisper`, que es una dependencia OPCIONAL.\n'
            '\n'
            'Solo hace falta para video que no esta en YouTube. Si el video esta\n'
            'publicado, usa tools/youtube-transcript/transcript.py --segmentos:\n'
            'es gratis, instantaneo y no necesita esto.\n'
            '\n'
            'Para instalarlo: pip install faster-whisper',
            file=sys.stderr,
        )
        return 1

    if shutil.which('ffmpeg') is None:
        print('No encontre `ffmpeg`, que hace falta para leer el audio del archivo.', file=sys.stderr)
        return 1

    dispositivo, precision = detectar_dispositivo()
    nombre_modelo = args.modelo or modelo_por_defecto(dispositivo)
    print(f'Transcribiendo con modelo {nombre_modelo} en {dispositivo} ...', file=sys.stderr)

    try:
        modelo = WhisperModel(nombre_modelo, device=dispositivo, compute_type=precision)
    except Exception as error:  # noqa: BLE001
        # Una GPU presente pero sin las librerias de CUDA correctas falla aca.
        # Caer a CPU es mas util que abortar: tarda mas y funciona.
        if dispositivo == 'cuda':
            print(f'No pude usar la GPU ({error}). Sigo por CPU.', file=sys.stderr)
            modelo = WhisperModel(nombre_modelo, device='cpu', compute_type='int8')
        else:
            print(f'No pude cargar el modelo: {error}', file=sys.stderr)
            return 1

    pista = None
    if args.vocabulario:
        # initial_prompt sesga el vocabulario del modelo. Se cierra con punto a
        # proposito: el modelo copia la puntuacion de la pista, y sin eso
        # devuelve un chorro de texto sin un solo punto.
        pista = ', '.join(t.strip() for t in args.vocabulario.split(',') if t.strip()) + '.'

    segmentos, info = modelo.transcribe(
        str(fuente),
        language=args.idioma,
        initial_prompt=pista,
        # Sin esto, un silencio largo hace que el modelo alucine texto para
        # llenarlo, y ese texto termina como un momento que nadie dijo.
        vad_filter=True,
        word_timestamps=True,
    )

    print(f'Idioma: {info.language} (confianza {info.language_probability:.2f})', file=sys.stderr)
    glosario_vigente = glosario.load()

    crudos = []
    for segmento in segmentos:
        texto = segmento.text.strip()
        if not texto:
            continue
        inicio, fin = segmento.start + args.desfase, segmento.end + args.desfase
        crudo = {
            'inicio': round(inicio, 2),
            'fin': round(fin, 2),
            'texto': texto,
        }
        # El modelo ya calcula el tiempo de cada palabra: es el mismo trabajo con
        # o sin esto. Guardarlo es lo que permite subtitular sin transcribir dos
        # veces, y lo que deja medir los silencios sin volver a leer el audio.
        if args.palabras:
            crudo['palabras'] = [
                {
                    'inicio': round(palabra.start + args.desfase, 2),
                    'fin': round(palabra.end + args.desfase, 2),
                    'texto': palabra.word.strip(),
                }
                for palabra in (segmento.words or [])
                if palabra.word.strip()
            ]
        glosario.correct_segment(crudo, glosario_vigente.entries)
        print(f'[{inicio:.1f}s -> {fin:.1f}s] {crudo["texto"]}')
        crudos.append(crudo)

    if not crudos:
        print('No salio texto. ¿El archivo tiene audio?', file=sys.stderr)
        return 1

    if args.json_salida:
        salida = Path(args.json_salida)
        salida.parent.mkdir(parents=True, exist_ok=True)
        salida.write_text(
            json.dumps(
                {'archivo': str(fuente), 'idioma': info.language, 'glosario': glosario_vigente.summary(), 'segmentos': crudos},
                ensure_ascii=False,
                indent=2,
            ),
            encoding='utf-8',
        )
        print(f'Segmentos crudos en {salida}', file=sys.stderr)

    print(f'{len(crudos)} segmentos.', file=sys.stderr)
    return 0


if __name__ == '__main__':
    sys.exit(main())
