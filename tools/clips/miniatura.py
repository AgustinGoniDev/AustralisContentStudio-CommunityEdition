#!/usr/bin/env python3
"""
Baja la miniatura del video completo de YouTube a la carpeta de sus clips.

Los clips de un video largo cierran con la miniatura del video completo: es lo
que se promete mandar a quien comenta. Esto la deja lista para el montaje, en
`miniatura.jpg` a 1280x720, junto con `miniatura.json` ({id, url, titulo}),
que es lo que `montar.py` mira para saber que la imagen corresponde al link
del plan y no a otro.

Lo que hace, en orden:

  1. Saca el id del link. Acepta `youtu.be/<id>`, `watch?v=<id>` y
     `shorts/<id>`; el parser es `id_de_youtube()`, y `montar.py` lo importa
     de aca para que el id se lea en un solo lugar.
  2. Si en la carpeta ya esta la miniatura de ese mismo id, no hace nada.
  3. Baja la mejor miniatura con yt-dlp, sin bajar el video.
  4. Si la imagen es 4:3 con barras negras (la `hqdefault` de un video 16:9,
     que es lo que YouTube da cuando no hay una en alta), se queda con la
     franja 16:9 del medio. Cualquier otra proporcion se recorta al centro
     para llenar 16:9, sin deformar.
  5. La lleva a 1280x720 con ffmpeg. No usa Pillow: ffmpeg ya es una
     dependencia del pipeline y lee el webp que devuelve YouTube.

Con `--desde-archivo` no baja nada: normaliza esa imagen. Sirve cuando el
video es privado, o para poner otra imagen que la de YouTube. Una imagen
pasada a mano se escribe siempre, aunque ya hubiera una del mismo id.

Uso:
    python miniatura.py https://youtu.be/<id> workspace/clips/<slug>
    python miniatura.py <url> <carpeta> --desde-archivo captura.png
    python miniatura.py <url> <carpeta> --rehacer
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import parse_qs, urlparse

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, 'reconfigure'):
        _stream.reconfigure(encoding='utf-8')

ANCHO = 1280
ALTO = 720

IMAGEN = 'miniatura.jpg'
DATOS = 'miniatura.json'

# Un id de YouTube: once caracteres de este alfabeto.
FORMA_ID = re.compile(r'^[A-Za-z0-9_-]{11}$')
HOSTS = {'youtube.com', 'm.youtube.com', 'music.youtube.com'}

# Barras: la imagen tiene barras si lo que no es negro ocupa, de alto, poco
# mas que la franja 16:9. `cropdetect` cuenta como negro lo que esta por debajo
# de LIMITE_NEGRO (de 0 a 1). Holgura para el borde que deja el JPEG.
LIMITE_NEGRO = 0.1
HOLGURA_BARRAS = 1.05


def id_de_youtube(url):
    """El id del video de un link de YouTube, o None si el link no es de un video.

    Acepta `youtu.be/<id>`, `youtube.com/watch?v=<id>` y `youtube.com/shorts/<id>`,
    con o sin `https://`, `www.` o parametros de mas (`&t=30s`, `?si=...`).
    """
    texto = (url or '').strip()
    if not texto:
        return None
    partes = urlparse(texto if '://' in texto else f'https://{texto}')
    host = (partes.hostname or '').lower()
    if host.startswith('www.'):
        host = host[4:]
    candidato = ''
    if host == 'youtu.be':
        candidato = partes.path.lstrip('/').split('/')[0]
    elif host in HOSTS:
        if partes.path.rstrip('/') == '/watch':
            candidato = parse_qs(partes.query).get('v', [''])[0]
        else:
            hallado = re.match(r'^/shorts/([^/]+)', partes.path)
            candidato = hallado.group(1) if hallado else ''
    return candidato if FORMA_ID.match(candidato) else None


def correr(comando):
    return subprocess.run(comando, capture_output=True, text=True, encoding='utf-8', errors='replace')


def leer_previo(carpeta):
    """Lo que dice `miniatura.json`, o None si no esta o no se puede leer."""
    ruta = carpeta / DATOS
    try:
        datos = json.loads(ruta.read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError):
        return None
    return datos if isinstance(datos, dict) else None


def medidas(imagen):
    """Ancho y alto de una imagen, via ffprobe, o None."""
    salida = correr([
        'ffprobe', '-v', 'error', '-select_streams', 'v:0',
        '-show_entries', 'stream=width,height', '-of', 'csv=p=0', str(imagen),
    ])
    try:
        ancho, alto = (int(valor) for valor in salida.stdout.strip().split(',')[:2])
    except ValueError:
        return None
    return ancho, alto


def caja_sin_barras(imagen):
    """Lo que no es negro, segun `cropdetect`: (ancho, alto, x, y), o None."""
    salida = correr([
        'ffmpeg', '-hide_banner', '-i', str(imagen),
        '-vf', f'cropdetect=limit={LIMITE_NEGRO}:round=2:skip=0:reset=0', '-f', 'null', '-',
    ])
    hallados = re.findall(r'crop=(\d+):(\d+):(\d+):(\d+)', salida.stderr)
    return tuple(int(valor) for valor in hallados[-1]) if hallados else None


def recorte_16_9(ancho, alto, imagen):
    """El filtro que deja la imagen en 16:9, y por que.

    Una 4:3 con barras arriba y abajo trae la imagen 16:9 entera en la franja
    del medio: se recorta un 16:9 adentro de lo que no es negro, para que no
    quede ni una linea de la barra. Cualquier otra se recorta al centro para
    llenar 16:9, que es lo que se ve en la placa; deformarla se nota mas que
    perder un borde.
    """
    if abs(ancho * 3 - alto * 4) <= 4:
        caja = caja_sin_barras(imagen)
        if caja is not None and caja[1] <= ancho * 9 / 16 * HOLGURA_BARRAS:
            ancho_c, alto_c, x, y = caja
            if ancho_c * 9 > alto_c * 16:
                nuevo = round(alto_c * 16 / 9)
                x, ancho_c = x + (ancho_c - nuevo) // 2, nuevo
            else:
                nuevo = round(ancho_c * 9 / 16)
                y, alto_c = y + (alto_c - nuevo) // 2, nuevo
            return f'crop={ancho_c}:{alto_c}:{x}:{y}', '4:3 con barras, recortada a 16:9'
    return (
        f'scale={ANCHO}:{ALTO}:force_original_aspect_ratio=increase,crop={ANCHO}:{ALTO}',
        f'{ancho}x{alto}, recortada al centro' if ancho * 9 != alto * 16 else f'{ancho}x{alto}',
    )


def normalizar(origen, destino):
    """Lleva la imagen a 1280x720 en JPEG. Devuelve (ok, detalle)."""
    tam = medidas(origen)
    if tam is None:
        return False, f'no pude leer {origen} como imagen'
    recorte, detalle = recorte_16_9(*tam, origen)
    temporal = destino.with_name(destino.stem + '.tmp.jpg')
    salida = correr([
        'ffmpeg', '-hide_banner', '-v', 'error', '-y', '-i', str(origen),
        '-vf', f'{recorte},scale={ANCHO}:{ALTO}:flags=lanczos,setsar=1',
        '-frames:v', '1', '-q:v', '2', str(temporal),
    ])
    if salida.returncode != 0 or not temporal.exists():
        temporal.unlink(missing_ok=True)
        return False, f'ffmpeg no pudo convertir la imagen:\n{salida.stderr[-600:]}'
    os.replace(temporal, destino)
    return True, detalle


def escribir_datos(carpeta, id_video, url, titulo):
    ruta = carpeta / DATOS
    temporal = ruta.with_name(ruta.name + '.tmp')
    temporal.write_text(
        json.dumps({'id': id_video, 'url': url, 'titulo': titulo}, ensure_ascii=False, indent=2),
        encoding='utf-8',
    )
    os.replace(temporal, ruta)


def remedio(stderr, url):
    """Que decirle a quien corrio esto cuando yt-dlp no pudo."""
    ultima = next((linea for linea in reversed(stderr.strip().splitlines()) if linea.strip()), '')
    if re.search(r'private video|video is private', stderr, re.IGNORECASE):
        causa = 'El video es privado y yt-dlp no puede leerlo.'
    elif re.search(r'members-only|join this channel', stderr, re.IGNORECASE):
        causa = 'El video es solo para miembros y yt-dlp no puede leerlo.'
    elif re.search(r'unavailable|does not exist|not available', stderr, re.IGNORECASE):
        causa = 'YouTube dice que ese video no existe o no esta disponible. Revisar el link.'
    else:
        causa = f'yt-dlp no pudo leer {url}.'
    return (
        f'{causa}\n'
        f'  yt-dlp: {ultima}\n'
        f'Se resuelve de una de dos formas:\n'
        f'  - dejar el video como publico o no listado y volver a correr esto;\n'
        f'  - bajar la miniatura a mano y pasarla con --desde-archivo <imagen>.'
    )


def bajar(url, id_video, tmp):
    """Baja miniatura y datos con yt-dlp. Devuelve (imagen, titulo, None) o (None, None, error)."""
    salida = correr([
        'yt-dlp', '--skip-download', '--write-thumbnail', '--write-info-json', '--no-playlist',
        '-o', str(Path(tmp) / 'miniatura.%(ext)s'), f'https://www.youtube.com/watch?v={id_video}',
    ])
    if salida.returncode != 0:
        return None, None, remedio(salida.stderr, url)
    try:
        info = json.loads((Path(tmp) / 'miniatura.info.json').read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError):
        info = {}
    if info.get('id') and info['id'] != id_video:
        return None, None, f'yt-dlp devolvio el video {info["id"]} y el link es de {id_video}.'
    imagenes = [
        archivo for archivo in Path(tmp).iterdir()
        if archivo.name.startswith('miniatura.') and not archivo.name.endswith('.json')
    ]
    if not imagenes:
        return None, None, (
            f'yt-dlp leyo el video pero no devolvio ninguna miniatura.\n'
            f'Se puede bajar a mano y pasar con --desde-archivo <imagen>.'
        )
    return imagenes[0], info.get('title'), None


def main():
    parser = argparse.ArgumentParser(description='Baja la miniatura del video completo de YouTube.')
    parser.add_argument('url', help='Link del video completo (youtu.be/..., watch?v=... o shorts/...)')
    parser.add_argument('carpeta', help='Carpeta del video, workspace/clips/<slug>/')
    parser.add_argument('--desde-archivo', default=None,
                        help='Usa esta imagen en vez de bajar la de YouTube')
    parser.add_argument('--rehacer', action='store_true',
                        help='La baja de nuevo aunque ya este la de ese mismo video')
    args = parser.parse_args()

    url = args.url.strip()
    id_video = id_de_youtube(url)
    if id_video is None:
        print(
            f'No reconozco el link: {url}\n'
            f'Tiene que ser de un video de YouTube: youtu.be/<id>, youtube.com/watch?v=<id> '
            f'o youtube.com/shorts/<id>.',
            file=sys.stderr,
        )
        return 1

    carpeta = Path(args.carpeta)
    if not carpeta.is_dir():
        print(f'No existe la carpeta: {carpeta}', file=sys.stderr)
        return 1

    if shutil.which('ffmpeg') is None or shutil.which('ffprobe') is None:
        print('No encontre `ffmpeg`. En Windows: winget install Gyan.FFmpeg', file=sys.stderr)
        return 1

    imagen = carpeta / IMAGEN
    if args.desde_archivo:
        origen = Path(args.desde_archivo)
        if not origen.is_file():
            print(f'No existe la imagen: {origen}', file=sys.stderr)
            return 1
        listo, detalle = normalizar(origen, imagen)
        if not listo:
            print(detalle, file=sys.stderr)
            return 1
        previo = leer_previo(carpeta) or {}
        # El titulo solo se conserva si la imagen anterior era del mismo video.
        titulo = previo.get('titulo') if previo.get('id') == id_video else None
        escribir_datos(carpeta, id_video, url, titulo)
        print(f'{imagen} ({detalle}, desde {origen.name})')
        return 0

    # La misma miniatura del mismo video ya esta: bajarla de nuevo no cambia
    # nada y cuesta una consulta a YouTube.
    previo = leer_previo(carpeta)
    if previo and previo.get('id') == id_video and imagen.exists() and not args.rehacer:
        print(f'Ya estaba: {imagen} ({id_video})')
        return 0

    if shutil.which('yt-dlp') is None:
        print('No encontre `yt-dlp` en el PATH. Instalalo con: pip install yt-dlp', file=sys.stderr)
        return 1

    with tempfile.TemporaryDirectory() as tmp:
        bajada, titulo, error = bajar(url, id_video, tmp)
        if error:
            print(error, file=sys.stderr)
            return 1
        listo, detalle = normalizar(bajada, imagen)
        if not listo:
            print(detalle, file=sys.stderr)
            return 1
    escribir_datos(carpeta, id_video, url, titulo)
    print(f'{imagen} ({detalle}) - {titulo or "sin titulo"}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
