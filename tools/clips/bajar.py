#!/usr/bin/env python3
"""
Baja el video de una URL a la carpeta del clip.

Paso 0 de sacar-clips, y solo hace falta cuando el video no esta ya en disco.
El cortador exige una ruta local — deliberadamente, porque cortar contra una
URL significaria re-descargar el video una vez por clip — asi que esto es el
puente entre "tengo un link" y "tengo un archivo".

Es un envoltorio fino sobre yt-dlp: no reintenta, no elige formatos exoticos,
no post-procesa. Si yt-dlp falla, el error de yt-dlp es la respuesta.

Uso:
    python bajar.py <url> <slug>
    python bajar.py <url> <slug> --destino otra/carpeta
"""

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

# Windows consoles default to a legacy codepage that cannot encode most of what
# a video title contains. Force UTF-8 so output is identical on every platform.
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, 'reconfigure'):
        _stream.reconfigure(encoding='utf-8')

# mp4 + m4a, hasta 1080p: es lo que ffmpeg corta sin recodificar contenedor y lo
# que un clip de 1080x1920 necesita. El tope va en el lado corto (`res:1080` de
# --format-sort) y no en el alto: con `height<=1080`, un video vertical bajaba
# a 480x848, porque su alto es el lado largo. Pedir mas resolucion agranda la
# descarga sin cambiar el resultado.
FORMATO = 'bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best'
ORDEN = 'res:1080'

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import studio_config  # noqa: E402  workspace/ del estudio

RAIZ_CLIPS = studio_config.WORKSPACE / 'clips'


def main():
    parser = argparse.ArgumentParser(description='Baja un video a la carpeta de su clip.')
    parser.add_argument('url', help='URL del video (YouTube u otra fuente que yt-dlp soporte)')
    parser.add_argument('slug', help='Slug de la carpeta bajo workspace/clips/')
    parser.add_argument(
        '--destino',
        help='Carpeta alternativa. Por defecto workspace/clips/<slug>/',
    )
    args = parser.parse_args()

    if shutil.which('yt-dlp') is None:
        print(
            'No encontre `yt-dlp` en el PATH.\n'
            'Instalalo con: pip install yt-dlp',
            file=sys.stderr,
        )
        return 1

    carpeta = Path(args.destino) if args.destino else RAIZ_CLIPS / args.slug
    carpeta.mkdir(parents=True, exist_ok=True)
    destino = carpeta / 'fuente.mp4'

    # Ya bajado: no se vuelve a bajar. Bajar de nuevo un video de una hora
    # porque alguien repitio el comando es caro y no aporta nada.
    if destino.exists():
        print(f'Ya estaba: {destino} ({destino.stat().st_size / 1_000_000:.1f} MB)')
        return 0

    print(f'Bajando a {destino} ...', file=sys.stderr)
    # --no-playlist: un link de un video que vino desde una lista (`&list=...`)
    # baja ese video y no la lista entera dentro de fuente.mp4.
    # --newline cuando la salida no es una terminal: el panel lee el avance de
    # a una linea, y sin esto yt-dlp lo reescribe con retornos de carro que
    # recien llegan juntos al final.
    comando = ['yt-dlp', '-f', FORMATO, '-S', ORDEN, '--merge-output-format', 'mp4', '--no-playlist']
    if not sys.stdout.isatty():
        comando.append('--newline')
    resultado = subprocess.run([*comando, '-o', str(destino), args.url], check=False)

    if resultado.returncode != 0:
        print(f'yt-dlp termino con codigo {resultado.returncode}.', file=sys.stderr)
        return resultado.returncode

    if not destino.exists():
        print(
            'yt-dlp dijo que salio bien pero el archivo no esta. '
            f'Conviene revisar {carpeta} por si quedo con otro nombre.',
            file=sys.stderr,
        )
        return 1

    print(f'{destino} ({destino.stat().st_size / 1_000_000:.1f} MB)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
