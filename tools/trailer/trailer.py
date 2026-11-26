#!/usr/bin/env python3
"""Turn the vertical recording of a YouTube intro into a trailer reel for Instagram.

The reel comes from the vertical OBS recording of the intro. The tool cuts exact
segments, gives each one a different zoom, removes the silences, burns the
subtitles and speeds the result up to 1.1x. Then mg_reel.py draws the motion
graphics over it. This tool does the video work around mg_reel, on fixed paths
inside workspace/clips/<slug>/.

Usage, from the repository root:
  python tools/trailer/trailer.py preparar --slug S --video V [--vocabulario "a,b"]
  python tools/trailer/trailer.py palabras --slug S [--desde 10 --hasta 40] [--clip]
  python tools/trailer/trailer.py cortar   --slug S
  python tools/trailer/trailer.py montar   --slug S [--con-cierre]
  python tools/trailer/trailer.py armar    --slug S
  python tools/trailer/trailer.py lint     --slug S
  python tools/trailer/trailer.py snapshot --slug S [--at 1.2,3.4] [--capturas snaps]
  python tools/trailer/trailer.py render   --slug S [--salida trailer-v2.mp4] [--forzar]

Files in the work folder:
  corte.json            source, measurements and segments. preparar writes it; the
                        segments are written by hand
  palabras_fuente.json  words of the source, used to choose the segments
  hoja-fuente.jpg       contact sheet of the source
  corte.mp4             the segments, each with its zoom (cortar)
  palabras.json         words of corte.mp4, read by montar.py
  momentos.json         one moment covering corte.mp4 (montar writes it)
  NN-<titulo>.mp4       the subtitled clip from montar.py
  mg/clip-cola.mp4      that clip plus a frozen tail for the closing screen
  mg/palabras.json      words of the clip, which the plan anchors to
  mg/plan.json          the motion graphics plan (written by hand)
  mg/proyecto/          the HyperFrames project
  trailer-vN.mp4        each render, numbered so earlier versions stay
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from collections import Counter
from pathlib import Path

import numpy as np

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, 'reconfigure'):
        _stream.reconfigure(encoding='utf-8')

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import studio_config  # noqa: E402  the root and the language of the studio

RAIZ = studio_config.ROOT
CLIPS = studio_config.WORKSPACE / 'clips'
TRANSCRIBIR = HERE.parent / 'transcribir' / 'transcribir.py'
MONTAR = HERE.parent / 'clips' / 'montar.py'
MG_REEL = HERE.parent / 'motion' / 'mg_reel.py'
# The face detector of tools/animar/ (persona.py). It is imported, not copied:
# one engine per job.
sys.path.insert(0, str(HERE.parent / 'animar'))

W, H = 1080, 1920
ZOOM_MAXIMO = 1.3
"""Starting rule: never more than 1.3 on the person."""
FADE = 0.012
"""Audio fade at each side of a cut, so joins do not click."""
RADIO_AJUSTE = 0.15
"""How far, in seconds, an edge may move to reach the quietest instant."""
MARGEN_SILENCIO = 6.0
"""dB above the quietest hop of the window that still counts as silence."""
VOZ_DB = -35.0
"""An edge louder than this is probably cutting through a word or a breath."""
MENTON = 0.12
"""How far above the bottom of the YuNet box the chin sits, as a fraction of
the box height. The box reaches into the neck: on the vertical recording of
2026-10-29 the median box ends at y=1132 and the chin, checked on a frame, is
at about 1060, 0.12 of the 558 px box above it."""
COLA = 1.6
"""Frozen tail added after the voice, for the closing screen."""
ESCENA_CAMARA = 1.05
"""How much wider than 9:16 the camera image has to be to call it the camera
between bars: the OBS vertical scene gives 4:5 (0.80 against 0.5625). A frame
filled by the screen and the camera, or by the camera alone, is left as is."""
DEBAJO_DE_LA_PANTALLA = 813 / 1920
"""Where the camera starts, as a fraction of the frame height, in the OBS
vertical scene with the screen above and the camera below: the screen panel
ends at row 813 of 1920 (montar.py's PANEL_POR_DEFECTO, measured on the
verticals of this PC). In that scene the whole face is under it: on the
13-10 20-52 recording the top of the face box sat at 1160-1192. With the
camera alone filling the frame the face starts higher: 399 on the REA intro,
and anchoring a 1.3 zoom to the top (cortar) only brings it to about 520."""
VOCABULARIO = 'Claude,Claude Code,skills,prompt,YouTube,inteligencia artificial,IA'


# ---------------------------------------------------------------- helpers

def carpeta(slug):
    if not re.fullmatch(r'[a-z0-9][a-z0-9-]*', slug):
        sys.exit(f'Slug invalido: {slug!r}. Minusculas, numeros y guiones.')
    return CLIPS / slug


def rel(ruta):
    return os.path.relpath(ruta, RAIZ).replace('\\', '/')


def leer_json(ruta):
    return json.loads(Path(ruta).read_text(encoding='utf-8'))


def escribir_json(ruta, datos):
    Path(ruta).write_text(json.dumps(datos, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def sondear(video):
    comando = ['ffprobe', '-v', 'error', '-show_entries', 'stream=codec_type,width,height,avg_frame_rate',
               '-show_entries', 'format=duration', '-of', 'json', str(video)]
    r = subprocess.run(comando, capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(f'ffprobe no pudo leer {video}: {r.stderr[-400:]}')
    datos = json.loads(r.stdout)
    video_s = next((s for s in datos['streams'] if s.get('codec_type') == 'video'), None)
    audio_s = next((s for s in datos['streams'] if s.get('codec_type') == 'audio'), None)
    if video_s is None:
        sys.exit(f'{video} no tiene video.')
    num, den = (video_s.get('avg_frame_rate') or '30/1').split('/')
    fps = float(num) / float(den or 1) if float(den or 1) else 30.0
    return {'ancho': int(video_s['width']), 'alto': int(video_s['height']), 'fps': fps,
            'duracion': float(datos['format']['duration']), 'audio': audio_s is not None}


def cargar_palabras(ruta):
    """[{'texto', 'inicio', 'fin'}] from a transcribir.py --palabras JSON."""
    datos = leer_json(ruta)
    if isinstance(datos, dict):
        segmentos = datos.get('segmentos') or datos.get('segments') or []
    else:
        segmentos = datos
    palabras = []
    for seg in segmentos:
        for p in seg.get('palabras') or seg.get('words') or []:
            texto = (p.get('palabra') or p.get('word') or p.get('texto') or '').strip()
            inicio = p.get('inicio', p.get('start'))
            fin = p.get('fin', p.get('end'))
            if texto and inicio is not None:
                palabras.append({'texto': texto, 'inicio': float(inicio), 'fin': float(fin)})
    return palabras


def transcribir(video, salida_json, salida_txt, vocabulario, rehacer=False):
    """Transcribe with word times. Skipped when the JSON is newer than the video."""
    if not rehacer and salida_json.exists() and salida_json.stat().st_mtime > Path(video).stat().st_mtime:
        print(f'  ya transcripto: {rel(salida_json)}')
        return
    comando = [sys.executable, str(TRANSCRIBIR), str(video), '--idioma', studio_config.language(), '--palabras',
               '--json', str(salida_json), '--vocabulario', vocabulario]
    print(f'  transcribiendo {Path(video).name}...')
    r = subprocess.run(comando, capture_output=True, text=True, encoding='utf-8')
    if r.returncode != 0:
        sys.exit(f'transcribir.py fallo con {video}:\n{r.stderr[-2000:]}')
    Path(salida_txt).write_text(r.stdout, encoding='utf-8')


GPU_ENCODE = {
    'h264_nvenc': ['-c:v', 'h264_nvenc', '-preset', 'p7', '-rc', 'vbr', '-cq', '15', '-b:v', '0'],
    # VideoToolbox (macOS): -q:v 77 is the starting translation of CRF 14 (editar/config.py,
    # calidad_videotoolbox). Not measured and not tried on a Mac.
    'h264_videotoolbox': ['-c:v', 'h264_videotoolbox', '-q:v', '77', '-profile:v', 'high'],
}


def codificar(comando_base, salida):
    """Encode with the GPU encoder of this platform (NVENC, VideoToolbox); without it, fall back to libx264."""
    x264 = ['-c:v', 'libx264', '-preset', 'slow', '-crf', '14']
    color = ['-pix_fmt', 'yuv420p', '-color_range', 'tv', '-colorspace', 'bt709',
             '-color_primaries', 'bt709', '-color_trc', 'bt709']
    cola = ['-c:a', 'aac', '-b:a', '320k', '-ar', '48000', '-movflags', '+faststart', str(salida)]
    forzado = os.environ.get('EDITAR_ENCODER')
    encoder = forzado or studio_config.encoder_candidates()[0]
    video = GPU_ENCODE.get(encoder, x264 if encoder == 'libx264' else ['-c:v', encoder])
    r = subprocess.run(comando_base + video + color + cola, capture_output=True, text=True)
    if r.returncode != 0 and encoder != 'libx264' and not forzado:
        print(f'  {encoder} no disponible: codifico con libx264 (tarda mas).')
        r = subprocess.run(comando_base + x264 + color + cola, capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(f'ffmpeg fallo al escribir {salida}:\n{r.stderr[-3000:]}')


def hoja(video, salida, duracion, columnas=4, filas=2):
    n = columnas * filas
    paso = max(duracion / n, 0.5)
    comando = ['ffmpeg', '-v', 'error', '-y', '-i', str(video), '-vf',
               f'fps=1/{paso:.3f},scale=270:-1,tile={columnas}x{filas}', '-frames:v', '1', str(salida)]
    subprocess.run(comando, capture_output=True, check=False)


# ---------------------------------------------------------------- preparar

def en_rangos(rangos, fraccion):
    """The second of the video at `fraccion` of the length of `rangos`, counted only inside them."""
    total = sum(b - a for a, b in rangos)
    falta = total * fraccion
    for a, b in rangos:
        if falta <= b - a:
            return a + falta
        falta -= b - a
    return rangos[-1][1]


def detectar_imagen(video, info, rangos=None):
    """The camera image inside the canvas: the most common cropdetect box.

    The vertical OBS scene carries the camera as a 4:5 image between black
    bars. Without bars the whole frame is the image. With `rangos` (seconds of
    the video) the samples fall inside those stretches; without them, over the
    whole video.
    """
    cajas = []
    for k in range(1, 7):
        t = info['duracion'] * k / 7 if rangos is None else en_rangos(rangos, k / 7)
        r = subprocess.run(['ffmpeg', '-v', 'info', '-ss', f'{t:.2f}', '-t', '1', '-i', str(video),
                            '-vf', 'cropdetect=24:2:0', '-f', 'null', '-'], capture_output=True, text=True)
        halladas = re.findall(r'crop=(\d+):(\d+):(\d+):(\d+)', r.stderr)
        if halladas:
            cajas.append(tuple(int(v) for v in halladas[-1]))
    if not cajas:
        return {'x': 0, 'y': 0, 'ancho': info['ancho'], 'alto': info['alto']}
    w, h, x, y = Counter(cajas).most_common(1)[0][0]
    if w < info['ancho'] * 0.5 or h < info['alto'] * 0.3:
        return {'x': 0, 'y': 0, 'ancho': info['ancho'], 'alto': info['alto']}
    return {'x': x, 'y': y, 'ancho': w, 'alto': h}


def caras_de(video, info, rangos=None):
    """The median face box [x, y, ancho, alto] of each block of persona.detectar_caras, in source pixels.

    Over the whole video, or only inside `rangos` (seconds of the video). None
    without the face model; an empty list when it finds no face.
    """
    import persona  # noqa: PLC0415
    if not persona.MODELO_CARA.exists():
        return None
    if rangos is None:
        zonas = persona.detectar_caras(video, info['ancho'], info['alto'], info['duracion'])
    else:
        zonas = [z for a, b in rangos
                 for z in persona.detectar_caras(video, info['ancho'], info['alto'], b - a, desde=a)]
    return [z['cara'] for z in zonas if z.get('cara')]


def cara_de(caras):
    """(centre x of the face, chin y) from the boxes of caras_de(), or None without a face."""
    if not caras:
        return None
    centro = float(np.median([c[0] + c[2] / 2 for c in caras]))
    menton = float(np.median([c[1] + c[3] * (1 - MENTON) for c in caras]))
    return round(centro), round(menton)


def detectar_cara(video, info, rangos=None):
    """(centre x of the face, chin y), in source pixels, or None without the face model."""
    return cara_de(caras_de(video, info, rangos))


def entre_franjas(imagen, info):
    """Whether the camera image sits between bars: shorter than the canvas and wider than 9:16 by ESCENA_CAMARA."""
    return imagen['alto'] < info['alto'] * 0.95 and imagen['ancho'] / imagen['alto'] > W / H * ESCENA_CAMARA


def ventana_916(imagen, centro_x):
    """[ancho, alto, x, y] of the 9:16 window of a camera image between bars.

    As tall as the image and anchored to its top, centred on `centro_x` (the
    face, in source pixels) without leaving the image. It is the full-bleed
    crop of reel.py fuente and of the clips' dopamine edit (clips/dopaminica.py).
    """
    cw = min(round(imagen['alto'] * W / H / 2) * 2, imagen['ancho'] - imagen['ancho'] % 2)
    ch = imagen['alto'] - imagen['alto'] % 2
    cx = round(min(max(centro_x - cw / 2, imagen['x']), imagen['x'] + imagen['ancho'] - cw))
    return [cw, ch, cx, imagen['y']]


def encuadre_con_zoom(zoom, cara_x, ancho=W, alto=H):
    """(ancho, alto, x) of the crop that gives `zoom` on a full frame: anchored to the top, centred on the face.

    The crop is scaled back to the full frame, so a point at height y lands at
    y * zoom (menton_con_zoom). reel.py encuadrar and the clips' dopamine edit
    share it.
    """
    cw = round(ancho / zoom / 2) * 2
    ch = round(alto / zoom / 2) * 2
    cx = round(min(max(cara_x - cw / 2, 0), ancho - cw))
    return cw, ch, cx


def menton_con_zoom(menton, zoom):
    """Where the chin lands at `zoom`, with the crop anchored to the top (encuadre_con_zoom)."""
    return round(menton * zoom)


def escena_de(video, info, rangos=None, imagen=None):
    """What a vertical recording shows, over the whole video or inside `rangos` (seconds of the video).

    Returns {escena, imagen, cara, recorte, toma}:

      - `imagen`: the camera image inside the canvas (detectar_imagen), or the
        box given in `imagen` (measured by hand);
      - `cara`: (centre x, chin y) of the face in source pixels, or None
        without the face model or without a face;
      - `escena` and `recorte`: how a reel takes the frame (reel.py fuente).
        'camara' is the camera between bars, an image wider than 9:16 by
        ESCENA_CAMARA, and `recorte` [ancho, alto, x, y] is the 9:16 window of
        it anchored to its top and centred on the face. 'completa' is a frame
        the image fills, left as is (`recorte` None);
      - `toma`: what the shot shows, for the style a clip suggests. 'camara'
        when the camera is alone: between bars, or filling the frame with the
        face starting above DEBAJO_DE_LA_PANTALLA. 'pantalla' when the frame
        is full and the face starts under it: the OBS scene with the screen
        above and the camera below. None when the frame is full and no face
        was measured: nothing says which of the two it is.
    """
    if imagen is None:
        imagen = detectar_imagen(video, info, rangos)
    caras = caras_de(video, info, rangos)
    cara = cara_de(caras)
    if entre_franjas(imagen, info):
        centro = cara[0] if cara else imagen['x'] + imagen['ancho'] / 2
        return {'escena': 'camara', 'imagen': imagen, 'cara': cara, 'recorte': ventana_916(imagen, centro),
                'toma': 'camara'}
    toma = None
    if caras:
        arriba = float(np.median([c[1] for c in caras]))
        toma = 'pantalla' if arriba >= info['alto'] * DEBAJO_DE_LA_PANTALLA else 'camara'
    return {'escena': 'completa', 'imagen': imagen, 'cara': cara, 'recorte': None, 'toma': toma}


def preparar(args):
    d = carpeta(args.slug)
    video = Path(args.video)
    if not video.exists():
        sys.exit(f'No existe {video}.')
    info = sondear(video)
    if info['alto'] <= info['ancho']:
        sys.exit(f'{video.name} es {info["ancho"]}x{info["alto"]}: el trailer sale de la grabacion vertical.')
    if not info['audio']:
        sys.exit(f'{video.name} no tiene audio.')
    d.mkdir(parents=True, exist_ok=True)
    print(f'{video.name}: {info["ancho"]}x{info["alto"]}, {info["fps"]:.0f} fps, {info["duracion"]:.1f} s')

    if args.imagen:
        x, y, w, h = (int(v) for v in args.imagen.split(','))
        imagen = {'x': x, 'y': y, 'ancho': w, 'alto': h}
    else:
        imagen = detectar_imagen(video, info)
    print(f'  imagen de la camara: {imagen["ancho"]}x{imagen["alto"]} en ({imagen["x"]}, {imagen["y"]})')

    cara = detectar_cara(video, info)
    if cara:
        cara_x, menton_y = cara
        print(f'  cara: centro x={cara_x}, menton y={menton_y} (pixeles de la fuente)')
    else:
        cara_x, menton_y = imagen['x'] + imagen['ancho'] // 2, None
        print('  sin el modelo de cara: centro en el medio de la imagen y sin menton medido')

    ruta = d / 'corte.json'
    corte = leer_json(ruta) if ruta.exists() else {}
    # Measurements already in corte.json may have been set by hand: they are
    # kept unless --rehacer, or --imagen for the camera box.
    medidas = {'imagen': imagen, 'cara_x': cara_x, 'menton_y': menton_y}
    for clave, valor in medidas.items():
        if args.rehacer or corte.get(clave) is None or (clave == 'imagen' and args.imagen):
            corte[clave] = valor
        elif corte[clave] != valor:
            print(f'  {clave}: queda el de corte.json ({corte[clave]}); medido ahora: {valor}. '
                  'Con --rehacer se reemplaza.')
    corte.update({'fuente': video.resolve().as_posix(), 'fps': round(info['fps'], 3)})
    corte.setdefault('titulo', '')
    corte.setdefault('velocidad', 1.1)
    corte.setdefault('cola', COLA)
    corte.setdefault('vocabulario', args.vocabulario or VOCABULARIO)
    if args.vocabulario:
        corte['vocabulario'] = args.vocabulario
    corte.setdefault('tramos', [])
    escribir_json(ruta, corte)
    print(f'  {rel(ruta)}')

    hoja(video, d / 'hoja-fuente.jpg', info['duracion'])
    print(f'  {rel(d / "hoja-fuente.jpg")}')
    transcribir(video, d / 'palabras_fuente.json', d / 'transcripcion_fuente.txt',
                corte['vocabulario'], args.rehacer)
    print()
    print((d / 'transcripcion_fuente.txt').read_text(encoding='utf-8'))


# ---------------------------------------------------------------- palabras

def palabras(args):
    d = carpeta(args.slug)
    ruta = d / 'mg' / 'palabras.json' if args.clip else d / 'palabras_fuente.json'
    if not ruta.exists():
        sys.exit(f'No existe {rel(ruta)}: corré {"montar" if args.clip else "preparar"} primero.')
    lista = cargar_palabras(ruta)
    anterior = None
    for p in lista:
        if p['fin'] < args.desde or p['inicio'] > args.hasta:
            anterior = p
            continue
        if anterior is not None and p['inicio'] - anterior['fin'] >= 0.3:
            print(f'        ·· {p["inicio"] - anterior["fin"]:.2f} s ··')
        print(f'{p["inicio"]:7.2f}-{p["fin"]:6.2f}  {p["texto"]}')
        anterior = p


# ---------------------------------------------------------------- cortar

def energia(video):
    """dB per 5 ms hop (20 ms window) of the audio, mono at 16 kHz."""
    sr = 16000
    r = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(video), '-ac', '1', '-ar', str(sr),
                        '-f', 's16le', '-'], capture_output=True)
    if r.returncode != 0:
        sys.exit(f'ffmpeg no pudo leer el audio de {video}.')
    audio = np.frombuffer(r.stdout, dtype=np.int16).astype(np.float64) / 32768.0
    hop, win = sr // 200, sr // 50
    acumulado = np.concatenate([[0.0], np.cumsum(audio ** 2)])
    n = max(0, (len(audio) - win) // hop)
    inicios = np.arange(n) * hop
    rms = np.sqrt((acumulado[inicios + win] - acumulado[inicios]) / win)
    return 20 * np.log10(rms + 1e-6)


def ajustar(t, db):
    """The quiet instant closest to t, within RADIO_AJUSTE: (seconds, dB).

    Quiet means within MARGEN_SILENCIO of the quietest hop of the window. The
    closest one wins, not the quietest: a gated recording sits at the floor
    for the whole pause, and its deepest hop can be right at the next word.
    """
    i0 = max(0, int((t - RADIO_AJUSTE) * 200))
    i1 = min(len(db), int((t + RADIO_AJUSTE) * 200) + 1)
    if i1 <= i0:
        return t, float('nan')
    ventana = db[i0:i1]
    quietos = np.flatnonzero(ventana <= ventana.min() + MARGEN_SILENCIO) + i0
    k = int(quietos[np.argmin(np.abs(quietos / 200 + 0.01 - t))])
    return round(k / 200 + 0.01, 3), float(db[k])


def cortar(args):
    """corte.json -> corte.mp4: each segment cropped and zoomed, one resample.

    Each segment crops a 9:16 window of the camera image, narrower at a higher
    zoom. The window is anchored to the top of the image and centred on the
    face, then scaled to 1080x1920 with lanczos. At zoom z the chin lands at
    menton(1) * z in the output, which tells where the chest graphics fit.
    """
    d = carpeta(args.slug)
    ruta = d / 'corte.json'
    if not ruta.exists():
        sys.exit(f'No existe {rel(ruta)}: corré preparar primero.')
    corte = leer_json(ruta)
    tramos = corte.get('tramos') or []
    if not tramos:
        sys.exit(f'{rel(ruta)} no tiene tramos todavia. Elegilos con la transcripcion de la fuente.')
    fuente = Path(corte['fuente'])
    info = sondear(fuente)
    img = corte['imagen']
    errores = []
    for i, t in enumerate(tramos, 1):
        z = float(t.get('zoom', 1.0))
        if not 0 <= t['desde'] < t['hasta'] <= info['duracion'] + 0.01:
            errores.append(f'tramo {i}: {t["desde"]}-{t["hasta"]} fuera de la fuente (0-{info["duracion"]:.2f})')
        if not 1.0 <= z <= ZOOM_MAXIMO:
            errores.append(f'tramo {i}: zoom {z} fuera de 1.0-{ZOOM_MAXIMO}')
    if errores:
        sys.exit('\n'.join(errores))

    db = energia(fuente)
    print('Bordes, llevados al instante mas silencioso cerca:')
    for i, t in enumerate(tramos, 1):
        for lado in ('desde', 'hasta'):
            if t.get('fijo'):
                continue
            nuevo, nivel = ajustar(t[lado], db)
            aviso = '  <- suena: puede cortar una palabra' if nivel > VOZ_DB else ''
            if abs(nuevo - t[lado]) >= 0.005:
                print(f'  tramo {i} {lado}: {t[lado]:.3f} -> {nuevo:.3f} s ({nivel:.0f} dB){aviso}')
            elif aviso:
                print(f'  tramo {i} {lado}: {t[lado]:.3f} s ({nivel:.0f} dB){aviso}')
            t[lado] = nuevo
    escribir_json(ruta, corte)

    base_w = img['alto'] * W / H
    menton = corte.get('menton_y')
    n = len(tramos)
    partes = [f'[0:v]split={n}' + ''.join(f'[v{i}]' for i in range(n)),
              f'[0:a]asplit={n}' + ''.join(f'[a{i}]' for i in range(n))]
    etiquetas = []
    print('\nTramos:')
    acumulado = 0.0
    for i, t in enumerate(tramos):
        z = float(t.get('zoom', 1.0))
        cw = min(round(base_w / z / 2) * 2, img['ancho'] - img['ancho'] % 2)
        ch = round(img['alto'] / z / 2) * 2
        cx = min(max(corte['cara_x'] - cw / 2, img['x']), img['x'] + img['ancho'] - cw)
        a, b = t['desde'], t['hasta']
        dur = b - a
        partes.append(f'[v{i}]trim=start={a}:end={b},setpts=PTS-STARTPTS,'
                      f'crop={cw}:{ch}:{cx:.0f}:{img["y"]},scale={W}:{H}:flags=lanczos,setsar=1[vv{i}]')
        partes.append(f'[a{i}]atrim=start={a}:end={b},asetpts=PTS-STARTPTS,'
                      f'afade=t=in:st=0:d={FADE},afade=t=out:st={dur - FADE:.3f}:d={FADE}[aa{i}]')
        etiquetas.append(f'[vv{i}][aa{i}]')
        pecho = ''
        if menton:
            pecho = f'  menton en y={round((menton - img["y"]) * H / img["alto"] * z)}'
        texto = (t.get('texto') or '')[:60]
        print(f'  {i + 1}. {acumulado:6.2f} s  zoom {z:.2f}{pecho}  {texto}')
        acumulado += dur
    partes.append(''.join(etiquetas) + f'concat=n={n}:v=1:a=1[v][a]')

    salida = d / 'corte.mp4'
    comando = ['ffmpeg', '-v', 'error', '-y', '-i', str(fuente), '-filter_complex', ';'.join(partes),
               '-map', '[v]', '-map', '[a]', '-r', f'{info["fps"]:g}']
    codificar(comando, salida)
    print(f'\n{rel(salida)}: {n} tramos, {acumulado:.2f} s (antes de sacar silencios y acelerar)')
    transcribir(salida, d / 'palabras.json', d / 'transcripcion.txt', corte.get('vocabulario', VOCABULARIO), True)
    print((d / 'transcripcion.txt').read_text(encoding='utf-8'))


# ---------------------------------------------------------------- montar

def montar(args):
    """corte.mp4 -> subtitled clip (montar.py) -> words of the clip and the frozen tail."""
    d = carpeta(args.slug)
    corte = leer_json(d / 'corte.json')
    corte_mp4 = d / 'corte.mp4'
    if not corte_mp4.exists():
        sys.exit(f'No existe {rel(corte_mp4)}: corré cortar primero.')
    titulo = (corte.get('titulo') or '').strip()
    if not titulo:
        sys.exit('Falta "titulo" en corte.json: es el nombre del clip en el panel.')
    duracion = sondear(corte_mp4)['duracion']
    lista = cargar_palabras(d / 'palabras.json')

    ruta_momentos = d / 'momentos.json'
    plan = leer_json(ruta_momentos) if ruta_momentos.exists() else {}
    plan['video'] = corte_mp4.resolve().as_posix()
    plan['slug'] = args.slug
    plan.setdefault('opciones', {})['velocidad'] = corte.get('velocidad', 1.1)
    momento = (plan.get('momentos') or [{}])[0]
    momento.update({'inicio': 0.0, 'fin': round(duracion, 2), 'titulo': titulo,
                    'arranca_en': ' '.join(p['texto'] for p in lista[:6])})
    momento.setdefault('razon', 'trailer de un video de YouTube, cortado de su presentacion vertical; '
                                'las animaciones las dibuja mg_reel.py')
    # montar.py puts the YouTube watermark on every clip unless told otherwise
    # (2026-11-13). A trailer is not a clip: its graphics are mg_reel's, and the
    # watermark would land among them. A plan that asks for it keeps it.
    momento.setdefault('marca_agua', False)
    plan['momentos'] = [momento]
    escribir_json(ruta_momentos, plan)

    # The opening title is not burned (a title is burned only above 0.5 s):
    # mg_reel draws it, animated, above the head.
    comando = [sys.executable, str(MONTAR), '--plan', str(ruta_momentos), '--palabras', str(d / 'palabras.json'),
               '--salida', str(d), '--titulo-segundos', '0.3', '--rehacer']
    if not args.con_cierre:
        comando.append('--sin-cierre')
    print('Montando con montar.py...')
    r = subprocess.run(comando, cwd=RAIZ, capture_output=True, text=True, encoding='utf-8')
    if r.returncode != 0:
        sys.exit(f'montar.py fallo:\n{r.stdout[-1500:]}\n{r.stderr[-2000:]}')
    clips = sorted(d.glob('[0-9][0-9]-*.mp4'), key=lambda p: p.stat().st_mtime)
    if not clips:
        sys.exit(f'montar.py no dejo ningun clip en {rel(d)}.')
    clip = clips[-1]
    print(f'  {rel(clip)}: {sondear(clip)["duracion"]:.2f} s')

    mg = d / 'mg'
    mg.mkdir(exist_ok=True)
    transcribir(clip, mg / 'palabras.json', mg / 'transcripcion.txt', corte.get('vocabulario', VOCABULARIO), True)
    lineas = []
    for p in cargar_palabras(mg / 'palabras.json'):
        lineas.append(f'{p["inicio"]:6.2f}  {p["texto"]}')
    (mg / 'palabras.txt').write_text('\n'.join(lineas) + '\n', encoding='utf-8')

    cola = float(corte.get('cola', COLA)) if not args.con_cierre else 0.0
    salida = mg / 'clip-cola.mp4'
    if cola > 0:
        comando = ['ffmpeg', '-v', 'error', '-y', '-i', str(clip),
                   '-vf', f'tpad=stop_mode=clone:stop_duration={cola}', '-af', f'apad=pad_dur={cola}']
        codificar(comando, salida)
    else:
        shutil.copyfile(clip, salida)
    print(f'  {rel(salida)}: {sondear(salida)["duracion"]:.2f} s, con {cola:.1f} s de cola')
    print(f'  {rel(mg / "palabras.txt")}: las palabras del clip, para anclar el plan')


# ---------------------------------------------------------------- mg_reel

def mg_reel(argumentos):
    r = subprocess.run([sys.executable, str(MG_REEL)] + argumentos, cwd=RAIZ)
    if r.returncode != 0:
        sys.exit(r.returncode)


def rutas_mg(slug):
    d = carpeta(slug)
    mg = d / 'mg'
    return d, mg, mg / 'clip-cola.mp4', mg / 'palabras.json', mg / 'plan.json', mg / 'proyecto'


def armar(args):
    _, _, clip, pal, plan, proyecto = rutas_mg(args.slug)
    for ruta, paso in ((clip, 'montar'), (pal, 'montar'), (plan, 'escribir el plan')):
        if not ruta.exists():
            sys.exit(f'No existe {rel(ruta)}: falta {paso}.')
    mg_reel(['armar', rel(clip), rel(pal), rel(plan), rel(proyecto)])


def lint(args):
    mg_reel(['lint', rel(rutas_mg(args.slug)[5])])


def snapshot(args):
    extra = []
    if args.at:
        extra += ['--at', args.at]
    if args.capturas:
        extra += ['--capturas', args.capturas]
    mg_reel(['snapshot', rel(rutas_mg(args.slug)[5])] + extra)


def render(args):
    d, _, _, _, _, proyecto = rutas_mg(args.slug)
    if args.salida:
        salida = d / args.salida
    else:
        versiones = [int(m.group(1)) for p in d.glob('trailer-v*.mp4')
                     if (m := re.fullmatch(r'trailer-v(\d+)\.mp4', p.name))]
        salida = d / f'trailer-v{max(versiones, default=0) + 1}.mp4'
    mg_reel(['render', rel(proyecto), rel(salida)] + (['--forzar'] if args.forzar else []))


def main():
    parser = argparse.ArgumentParser(description='Trailer de un video de YouTube para Instagram')
    sub = parser.add_subparsers(dest='comando', required=True)

    c = sub.add_parser('preparar', help='Carpeta, medidas de la camara y transcripcion de la fuente')
    c.add_argument('--slug', required=True)
    c.add_argument('--video', required=True, help='La grabacion vertical de la presentacion')
    c.add_argument('--imagen', default=None, help='x,y,ancho,alto de la imagen de la camara, si cropdetect falla')
    c.add_argument('--vocabulario', default=None, help='Palabras que whisper tiene que escribir bien')
    c.add_argument('--rehacer', action='store_true', help='Vuelve a transcribir aunque ya este hecho')
    c.set_defaults(func=preparar)

    c = sub.add_parser('palabras', help='Las palabras con su tiempo y los huecos entre ellas')
    c.add_argument('--slug', required=True)
    c.add_argument('--desde', type=float, default=0.0)
    c.add_argument('--hasta', type=float, default=1e9)
    c.add_argument('--clip', action='store_true', help='Las del clip montado, no las de la fuente')
    c.set_defaults(func=palabras)

    c = sub.add_parser('cortar', help='corte.json -> corte.mp4')
    c.add_argument('--slug', required=True)
    c.set_defaults(func=cortar)

    c = sub.add_parser('montar', help='corte.mp4 -> clip con subtitulos, cola y palabras')
    c.add_argument('--slug', required=True)
    c.add_argument('--con-cierre', action='store_true',
                   help='Con el cierre de montar.py (numero y miniatura), cuando el video ya tiene link')
    c.set_defaults(func=montar)

    for nombre, funcion in (('armar', armar), ('lint', lint)):
        c = sub.add_parser(nombre, help=f'mg_reel.py {nombre}')
        c.add_argument('--slug', required=True)
        c.set_defaults(func=funcion)

    c = sub.add_parser('snapshot', help='mg_reel.py snapshot: hojas de contacto')
    c.add_argument('--slug', required=True)
    c.add_argument('--at', default=None)
    c.add_argument('--capturas', default=None)
    c.set_defaults(func=snapshot)

    c = sub.add_parser('render', help='mg_reel.py render, a trailer-vN.mp4')
    c.add_argument('--slug', required=True)
    c.add_argument('--salida', default=None, help='Nombre del archivo (default: la version siguiente)')
    c.add_argument('--forzar', action='store_true')
    c.set_defaults(func=render)

    args = parser.parse_args()
    args.func(args)


if __name__ == '__main__':
    main()
