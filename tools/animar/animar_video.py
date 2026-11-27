#!/usr/bin/env python3
"""
Animates a finished 16:9 video: camera moves and motion graphics anchored to
spoken words, rendered only where something happens.

The input is any finished MP4 (in editar-yt-mid, the base that ensamblar.py
--base-animar leaves: the cut with its clean audio; or another 16:9 video). It
is never modified: the result is a new file, <slug>-animado.mp4, in
workspace/editar/<slug>/. This tool does not read anything of the
editing engine: it transcribes the video itself. EDITAR_RAIZ_TRABAJO, the
override of the editing engine's work root (editar/config.py), moves this
tool's work root too: it is the same tree.

How a frame is made:

- The recording goes through ffmpeg only, in one encode: the camera
  (camara.py: `perspective` with eased expressions, enabled only while it
  moves) and the blur behind full-screen moments (`gblur`, driven by
  `sendcmd`). Outside a move the frame is the input decoded and encoded once.
- The graphics are a transparent layer rendered by HyperFrames (pinned version,
  same calls as the presentation tool) only inside windows: each graphic, or
  group of graphics close together, with a margin. The windows are rendered
  as one composition, back to back, as a PNG sequence with alpha, and ffmpeg
  overlays each window at its exact frame.
- The audio of the input is kept whole. Sound effects are mixed at their
  absolute sample with adelay; with no effects the audio stream is copied.
- The brand comes from brand/brand.json: the compositions carry
  studio_config.theme_head() (fonts and CSS variables) and the stylesheets of
  tipos.py and escenas.py write variables, never a colour or a family.
- Every encode picks the encoder of the platform the editing engine finds with
  a real test (editar/config.py, encoder_de_video): VideoToolbox on macOS,
  NVENC with an NVIDIA card, libx264 otherwise.

    acelerar   speed a base up once (a presentation, VELOCIDAD_INTRO of editar/config.py)
    preparar   probe the video, transcribe it with word times, find the person
    palabras   the words with their time
    fotograma  stills of the video, to measure zones (zoom, strokes)
    catalogo   the graphic types and the camera moves
    validar    resolve the plan and print windows, camera and sounds; writes nothing
    armar      write the preview and the layer compositions, and the camera filters
    lint       npx hyperframes lint on the preview
    snapshot   contact sheets of the preview at the plan's moments, without rendering
    render     render the transparent layer (PNG sequence), with its log
    progreso   how far the render is
    componer   one encode: camera, blur, layer and sounds over the input
    verificar  frames, durations, audio sync at the window edges, alignment, stills

Usage:
    python tools/animar/animar_video.py acelerar --slug <slug>
    python tools/animar/animar_video.py preparar --slug <slug> --video <video.mp4>
    python tools/animar/animar_video.py validar --slug <slug>
    python tools/animar/animar_video.py armar --slug <slug>
    python tools/animar/animar_video.py snapshot --slug <slug>
    python tools/animar/animar_video.py render --slug <slug>
    python tools/animar/animar_video.py componer --slug <slug>
"""

import argparse
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, 'reconfigure'):
        _stream.reconfigure(encoding='utf-8')

AQUI = Path(__file__).resolve().parent
PRESENTACION = AQUI.parent / 'presentacion'
sys.path.insert(0, str(AQUI))
sys.path.insert(1, str(PRESENTACION))
sys.path.insert(2, str(AQUI.parent))

import studio_config  # noqa: E402  the root, the language and brand/brand.json

import camara as cam  # noqa: E402
import persona  # noqa: E402
import tipos  # noqa: E402
import escenas  # noqa: E402,F401  registers escena, wireframe, cinetica, malla and ascii

import animar as hf  # noqa: E402  presentacion/animar.py: HyperFrames calls and frame counts
import catalogo  # noqa: E402
import config  # noqa: E402  presentacion/config.py: pinned version, npx, brand folder
import tiempos  # noqa: E402

TRABAJO = Path(os.environ.get('EDITAR_RAIZ_TRABAJO') or studio_config.WORKSPACE / 'editar')
TRANSCRIBIR = studio_config.TOOLS / 'transcribir' / 'transcribir.py'
MOTION = studio_config.TOOLS / 'motion'
SLUG = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_-]*$')

VOCABULARIO = (studio_config.brand().get('vocabulary')
               or 'Claude, Claude Code, ChatGPT, CRM, Google Drive, prompt, skill, IA, SOP')
"""Hint for Whisper (transcribir.py --vocabulario): the person's own terms, `vocabulary` of
brand/brand.json, with the same fallback as clips/afinar.py. Without a hint, "Claude" comes out as "clod"."""

CALIDAD_NVENC = 15
PRESET_NVENC = 'p7'
"""The one encode of this tool. editar-yt-low delivers with NVENC p5 CQ 17
(editar/config.py, CALIDAD_ENTREGA_PEGAR and PRESET_NVENC_ENTREGA); this
re-encode is one more generation, so it goes higher: CQ 15 and preset p7,
the editor's own render quality."""

CALIDAD_X264 = 15
BITRATE_AUDIO = '320k'
"""Only when sound effects are mixed: the input's audio (AAC 256k from
ensamblar.py) is decoded, summed and encoded once more, above the 256k of the
delivery. Without effects the audio stream is copied as it is."""

CAPTURA_BYTES_MAX = float(os.environ.get('ANIMAR_CAPTURA_BYTES_MAX') or 90e9)
"""Largest disk estimate one HyperFrames render of the layer may carry.

Before capturing a PNG sequence, HyperFrames 0.8.140 estimates the temporary
disk it needs as frames x width x height x 4 (raw RGBA, no compression) and
refuses to start when that passes 90 % of the free space of the temp folder.
Measured on 2026-10-29: 16015 frames at 2560x1440 asked for 236 GB with 158 GB
free and the render stopped before the first frame, although the real PNGs of
the showcase layer weigh 0.63 MB per frame (about 10 GB for those 16015). Above
this value the layer is rendered in parts (partes_de_capa); 90 GB is 6103
frames at 2560x1440. The part size is also capped by the free space
(CAPTURA_FRACCION_LIBRE). ANIMAR_CAPTURA_BYTES_MAX overrides it."""

CAPTURA_FRACCION_LIBRE = float(os.environ.get('ANIMAR_CAPTURA_FRACCION_LIBRE') or 0.6)
"""Fraction of the free space of HyperFrames' temp folder that one part may estimate.

The 90 GB above assume a drive with well over 100 GB free. On 2026-11-03 the
temp folder (HYPERFRAMES_TMP_DIR in presentacion/config.py, folders.hyperframes_tmp
of config.json) had about 98 GB free, HyperFrames would have refused parts of 90 GB, and the intro
rendered in four parts of at most 60 GB (4069 frames at 2560x1440): 0.6 of the
free space. That is the value used here. HyperFrames' own limit is 0.9; the
margin between the two is not measured, it is the value that worked.
ANIMAR_CAPTURA_FRACCION_LIBRE overrides it."""

MARGEN_VENTANA = 0.05
UNION_VENTANAS = 1.0
"""Two graphics windows closer than this many seconds are rendered as one: each
window has a fixed cost (it is a cut in the layer) and a short gap is cheaper
rendered than split."""

LIMITE_PICO = 0.84
"""Sample peak ceiling of the mix with effects (-1.5 dBFS), so a sound effect
on top of a voice peak does not pass the -1.5 dBTP of the delivery
(editar/config.py, TRUE_PEAK_MAXIMO). The voice alone sits under it."""

EXTENSION = None
"""A style built on this pipeline sets it before running a command; None for
editar-yt-mid, and then nothing below changes. This version ships none. The
object has:

- `claves`: the plan keys of the style, accepted next to this tool's own;
- `escena(e, plan, zonas, fuente, base)`: called once the scene exists,
  before the graphics are built (the style's types read what it leaves);
- `camara(e, camara, plan, zonas, fuente)`: called after the plan's camera
  moves and before the punches, so the punches land on the style's camera.
  It returns the person zones the cut check uses from then on, or None to
  keep them."""


class Parar(RuntimeError):
    """A problem that ends the command with a message for the person."""


# ---------------------------------------------------------------------------
# Folders and the input
# ---------------------------------------------------------------------------

def carpeta(slug, crear=False):
    if not SLUG.match(slug or ''):
        raise Parar(f'El slug "{slug}" tiene que ser un nombre de carpeta simple, sin espacios.')
    base = TRABAJO / slug
    trabajo = base / 'animar'
    if crear:
        trabajo.mkdir(parents=True, exist_ok=True)
    elif not trabajo.is_dir():
        raise Parar(f'No existe {trabajo}. Correr antes: animar_video.py preparar --slug {slug} --video <video>')
    return base, trabajo


def correr(comando, cwd=None, que='ffmpeg'):
    resultado = subprocess.run(comando, cwd=cwd, capture_output=True, text=True, encoding='utf-8', errors='replace')
    if resultado.returncode != 0:
        raise Parar(f'{que} falló:\n{(resultado.stderr or "")[-1500:]}')
    return resultado


def sondear(ruta):
    """Everything this tool needs to know of a video, with frames counted from packets."""
    salida = correr(['ffprobe', '-v', 'error', '-count_packets', '-show_entries',
                     'stream=index,codec_type,codec_name,width,height,r_frame_rate,pix_fmt,nb_read_packets,duration,'
                     'duration_ts,time_base,sample_rate,channels,color_range,color_space,color_transfer,color_primaries,start_time',
                     '-of', 'json', str(ruta)], que='ffprobe')
    flujos = json.loads(salida.stdout or '{}').get('streams') or []
    video = next((s for s in flujos if s.get('codec_type') == 'video'), None)
    audio = next((s for s in flujos if s.get('codec_type') == 'audio'), None)
    if video is None:
        raise Parar(f'{ruta} no tiene video.')
    num, den = (int(x) for x in video['r_frame_rate'].split('/'))
    datos = {
        'ancho': int(video['width']), 'alto': int(video['height']), 'fps_num': num, 'fps_den': den,
        'cuadros': int(video['nb_read_packets']), 'duracion_video': float(video.get('duration') or 0),
        'pix_fmt': video.get('pix_fmt'), 'codec': video.get('codec_name'),
        'color': {k: video.get(k) for k in ('color_range', 'color_space', 'color_transfer', 'color_primaries') if video.get(k)},
        'inicio_video': float(video.get('start_time') or 0),
    }
    if audio:
        frecuencia = int(audio.get('sample_rate') or 48000)
        base_num, base_den = (int(x) for x in (audio.get('time_base') or f'1/{frecuencia}').split('/'))
        muestras = round(int(audio.get('duration_ts') or 0) * base_num * frecuencia / base_den)
        datos['audio'] = {'frecuencia': frecuencia, 'canales': int(audio.get('channels') or 2),
                          'duracion': float(audio.get('duration') or 0), 'muestras': muestras,
                          'codec': audio.get('codec_name'), 'inicio': float(audio.get('start_time') or 0)}
    return datos


def cuadricula(ruta, num, den):
    """(packets, gaps): whether the video is a continuous grid of frames, which renumbering needs."""
    salida = correr(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'packet=pts_time',
                     '-of', 'csv=p=0', str(ruta)], que='ffprobe')
    tiempos_ = sorted(float(x.strip().strip(',')) for x in salida.stdout.splitlines() if x.strip().strip(',') not in ('', 'N/A'))
    paso = den / num
    huecos = sum(1 for a, b in zip(tiempos_, tiempos_[1:]) if b - a > 1.5 * paso or b - a < 0.5 * paso)
    return len(tiempos_), huecos


def leer_fuente(trabajo):
    ruta = trabajo / 'fuente.json'
    if not ruta.exists():
        raise Parar(f'Falta {ruta}: correr preparar.')
    fuente = json.loads(ruta.read_text(encoding='utf-8'))
    video = Path(fuente['ruta'])
    if not video.exists():
        raise Parar(f'El video de entrada ya no está en {video}.')
    estado = video.stat()
    if (estado.st_size, int(estado.st_mtime)) != (fuente['tamano'], fuente['mtime']):
        raise Parar(f'{video} cambió desde preparar. Volver a correr preparar.')
    return fuente


# ---------------------------------------------------------------------------
# Words
# ---------------------------------------------------------------------------

class Palabras(tiempos.Timeline):
    """The words of the finished video, with the anchor resolution of tiempos.Timeline.

    The video is already final, so its own transcription is the timeline: no
    cuts to map through. Only resolve() and its helpers of the parent class are
    used.
    """

    def __init__(self, transcripcion, duracion):  # noqa: D107  (the parent init reads editing files)
        self.duration = float(duracion)
        self.speed = 1.0
        palabras = []
        for segmento in transcripcion.get('segmentos') or []:
            for p in segmento.get('palabras') or []:
                texto = str(p.get('texto', '')).strip()
                if not texto or tiempos.normalize(texto) == '':
                    continue
                palabras.append({'texto': texto, 'norm': tiempos.normalize(texto), 'start': round(float(p['inicio']), 3),
                                 'end': round(float(p['fin']), 3), 'src_start': float(p['inicio'])})
        if not palabras:
            raise Parar('La transcripción no trae tiempos por palabra.')
        self.words = palabras
        self.all_words = palabras


def cargar_palabras(trabajo, fuente):
    ruta = trabajo / 'transcripcion.json'
    if not ruta.exists():
        raise Parar(f'Falta {ruta}: correr preparar.')
    return Palabras(json.loads(ruta.read_text(encoding='utf-8')), fuente['duracion'])


# ---------------------------------------------------------------------------
# acelerar
# ---------------------------------------------------------------------------

def cmd_acelerar(args):
    """<base>-<v>x.mp4: the base for animar sped up once, before the graphics and the subtitles.

    A presentation goes at VELOCIDAD_INTRO (editar/config.py); it is sped up
    here, once, so preparar and `subs.py palabras --video` transcribe the sped-up
    voice and every anchor lands on it. Nothing speeds it up again afterwards:
    ensamblar.py, which glues it in front of the body, does not touch the speed.
    The picture is resampled to the input's frame rate (fps filter after
    setpts), so the result is a constant-rate grid that preparar accepts; the
    audio goes through atempo, which keeps the pitch and the level. Both end on
    the frame count of the sped-up base: atempo alone leaves a few milliseconds
    more audio than picture (421 samples on a 43 s base, measured on
    2026-11-26), and subs.py quemar refuses a video whose audio and picture
    differ by more than half a frame.
    """
    if not SLUG.match(args.slug or ''):
        raise Parar(f'El slug "{args.slug}" tiene que ser un nombre de carpeta simple, sin espacios.')
    base = TRABAJO / args.slug
    if args.video:
        base.mkdir(parents=True, exist_ok=True)  # a video that comes edited has no work folder yet
    elif not base.is_dir():
        raise Parar(f'No existe la carpeta de trabajo {base}: la crean editar.py analyze y ensamblar.py --base-animar.')
    motor = config.load_editor().config
    velocidad = float(args.velocidad if args.velocidad is not None else motor.VELOCIDAD_INTRO)
    if not 1.0 < velocidad <= 2.0:
        raise Parar(f'La velocidad es {velocidad}: se espera más de 1 y hasta 2.')
    entrada = Path(args.video).resolve() if args.video else base / f'{args.slug}-base-animar.mp4'
    if not entrada.exists():
        raise Parar(f'Falta {entrada}. Correr antes: ensamblar.py --slug {args.slug} --sin-presentacion --base-animar')
    if re.search(r'-\d+(\.\d+)?x$', entrada.stem):
        raise Parar(f'{entrada.name} ya está acelerado: nunca una aceleración arriba de otra.')
    salida = base / f'{entrada.stem}-{velocidad:g}x.mp4'
    if salida.exists() and not args.forzar:
        raise Parar(f'{salida} ya existe. --forzar lo reemplaza (es una salida de esta herramienta).')
    datos = sondear(entrada)
    if 'audio' not in datos:
        raise Parar(f'{entrada} no tiene audio.')
    fps = f'{datos["fps_num"]}/{datos["fps_den"]}'
    codificador = encoder(gpu=not args.cpu)
    cuadros = round(datos['cuadros'] / velocidad)
    muestras = round(cuadros * datos['audio']['frecuencia'] * datos['fps_den'] / datos['fps_num'])
    grafo = (f'[0:v]setpts=PTS/{velocidad:g},fps={fps},tpad=stop_mode=clone:stop=2,trim=end_frame={cuadros}[v];'
             f'[0:a]atempo={velocidad:g},apad,atrim=end_sample={muestras}[a]')
    parcial = base / f'{salida.stem}.parcial.mp4'
    print(f'Acelerando {entrada.name} a {velocidad:g}x con {codificador}...', flush=True)
    correr(['ffmpeg', '-y', '-hide_banner', '-v', 'error', '-i', str(entrada), '-filter_complex', grafo,
            '-map', '[v]', '-map', '[a]', *argumentos_de_video(codificador), '-pix_fmt', 'yuv420p',
            '-fps_mode', 'cfr', '-r', fps, '-c:a', 'aac', '-b:a', BITRATE_AUDIO,
            '-ar', str(datos['audio']['frecuencia']), '-ac', str(datos['audio']['canales']),
            '-movflags', '+faststart', str(parcial)], que='La aceleración')
    parcial.replace(salida)
    nueva = sondear(salida)
    esperado = datos['duracion_video'] / velocidad
    print(f'Listo: {salida} ({nueva["cuadros"]} cuadros, {nueva["duracion_video"]:.2f} s; la base dura '
          f'{datos["duracion_video"]:.2f} s, que a {velocidad:g}x son {esperado:.2f} s).')
    medio_cuadro = 0.5 * datos['fps_den'] / datos['fps_num']
    if nueva['cuadros'] != cuadros or abs(nueva['duracion_video'] - esperado) > 4 * medio_cuadro:
        raise Parar(f'La duración no es la esperada ({cuadros} cuadros): no se sigue con esta base.')
    if abs(nueva['audio']['duracion'] - nueva['duracion_video']) > medio_cuadro:
        raise Parar(f'El audio dura {nueva["audio"]["duracion"]:.4f} s y la imagen {nueva["duracion_video"]:.4f} s: '
                    'no se sigue con esta base.')
    print(f'Siguiente: animar_video.py preparar --slug {args.slug} --video {salida}')


# ---------------------------------------------------------------------------
# preparar, palabras, fotograma, catalogo
# ---------------------------------------------------------------------------

def cmd_preparar(args):
    base, trabajo = carpeta(args.slug, crear=True)
    video = Path(args.video).resolve()
    if not video.exists():
        raise Parar(f'No existe {video}.')
    datos = sondear(video)
    if datos['ancho'] * 9 != datos['alto'] * 16:
        raise Parar(f'El video es {datos["ancho"]}x{datos["alto"]}; estos gráficos van sobre 16:9.')
    if 'audio' not in datos:
        raise Parar('El video no tiene audio: sin palabras no hay dónde anclar nada.')
    paquetes, huecos = cuadricula(video, datos['fps_num'], datos['fps_den'])
    if huecos:
        raise Parar(f'El video tiene {huecos} huecos de cuadros: no es de tasa constante y renumerarlo correría la '
                    'imagen. Se anima un video ya entregado (tasa constante), no una grabación cruda.')
    duracion = datos['cuadros'] * datos['fps_den'] / datos['fps_num']
    estado = video.stat()
    fuente = dict(datos, ruta=str(video), tamano=estado.st_size, mtime=int(estado.st_mtime), duracion=round(duracion, 4),
                  creado=datetime.now(timezone.utc).isoformat(timespec='seconds'))
    previo = trabajo / 'fuente.json'
    transcripcion = trabajo / 'transcripcion.json'
    misma = False
    if previo.exists() and transcripcion.exists():
        anterior = json.loads(previo.read_text(encoding='utf-8'))
        misma = (anterior.get('ruta'), anterior.get('tamano'), anterior.get('mtime')) == (fuente['ruta'], fuente['tamano'], fuente['mtime'])
    print(f'Video: {video.name}, {datos["ancho"]}x{datos["alto"]} a {datos["fps_num"]}/{datos["fps_den"]}, '
          f'{datos["cuadros"]} cuadros ({duracion:.2f} s), audio {datos["audio"]["frecuencia"]} Hz.')
    if misma and not args.transcribir:
        print('La transcripción ya es de este video: no se vuelve a transcribir (--transcribir la rehace).')
    else:
        print('Transcribiendo con tiempos por palabra...', flush=True)
        comando = [sys.executable, str(TRANSCRIBIR), str(video), '--palabras', '--idioma', studio_config.language(),
                   '--vocabulario', args.vocabulario, '--json', str(transcripcion)]
        if args.modelo:
            comando += ['--modelo', args.modelo]
        with open(trabajo / 'transcribir.log', 'w', encoding='utf-8') as log:
            resultado = subprocess.run(comando, stdout=subprocess.DEVNULL, stderr=log)
        if resultado.returncode != 0 or not transcripcion.exists():
            raise Parar(f'La transcripción falló (código {resultado.returncode}). Ver {trabajo / "transcribir.log"}.')
    previo.write_text(json.dumps(fuente, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    palabras = cargar_palabras(trabajo, fuente)
    (trabajo / 'palabras.txt').write_text(legibles(palabras.words), encoding='utf-8')
    print('Buscando a la persona por movimiento...', flush=True)
    zonas = persona.detectar(video, datos['ancho'], datos['alto'], duracion, None)
    (trabajo / 'persona.json').write_text(json.dumps(zonas, indent=2) + '\n', encoding='utf-8')
    for zona in zonas:
        print(f'  persona {zona["desde"]:7.1f} a {zona["hasta"]:7.1f} s: x {zona["zona"][0]}, y {zona["zona"][1]}, '
              f'{zona["zona"][2]}x{zona["zona"][3]}')
    print(f'{len(palabras.words)} palabras -> {trabajo / "palabras.txt"}')
    print(f'Siguiente: escribir {trabajo / "plan.json"} (ver la capacidad editar-yt-mid) y correr validar.')


def legibles(palabras, por_linea=12):
    lineas = []
    for i in range(0, len(palabras), por_linea):
        bloque = palabras[i:i + por_linea]
        lineas.append(f'[{bloque[0]["start"]:8.2f}] ' + ' '.join(p['texto'] for p in bloque))
    return '\n'.join(lineas) + '\n'


def cmd_palabras(args):
    _base, trabajo = carpeta(args.slug)
    fuente = leer_fuente(trabajo)
    palabras = cargar_palabras(trabajo, fuente)
    elegidas = [p for p in palabras.words if args.desde <= p['start'] <= args.hasta]
    if args.detalle:
        for p in elegidas:
            print(f'  {p["start"]:8.2f} - {p["end"]:8.2f}  {p["texto"]}')
    else:
        print(legibles(elegidas), end='')


def cmd_fotograma(args):
    _base, trabajo = carpeta(args.slug)
    fuente = leer_fuente(trabajo)
    destino = trabajo / 'fotogramas'
    destino.mkdir(exist_ok=True)
    for segundo in args.en:
        salida = destino / f'f-{catalogo.fmt(segundo)}.png'
        filtro = []
        if args.zona:
            x, y, w, h = args.zona
            filtro = ['-vf', f'drawbox=x={x}:y={y}:w={w}:h={h}:color=red@0.9:t=6']
        correr(['ffmpeg', '-v', 'error', '-y', '-ss', f'{segundo:.3f}', '-i', fuente['ruta'], '-frames:v', '1',
                *filtro, str(salida)])
        print(salida)


def cmd_catalogo(_args):
    print(tipos.describir())
    print('# Movimientos de cámara\n')
    for nombre, doc in MOVIMIENTOS.items():
        print(f'- `{nombre}`: {doc}')


# ---------------------------------------------------------------------------
# The plan
# ---------------------------------------------------------------------------

MOVIMIENTOS = {
    'acercar': 'zoom lento de acercamiento sobre la persona, de "desde" a "hasta", y vuelve. "zoom" (default 1.15, tope '
               f'{cam.ZOOM_MAXIMO_PERSONA}).',
    'golpe': 'golpe de zoom en la palabra "en". "fuerza" (default 1.08), "sacudida" en px (default 0).',
    'reencuadre': 'la persona se corre hacia "lado" (izquierda o derecha) y le hace lugar a lo que entra del otro lado, '
                  'de "desde" a "hasta". "zoom" (default 1.12).',
    'deriva': 'deriva sutil de "desde" a "hasta": zoom hasta "zoom" (default 1.05) con un corrimiento hacia "direccion".',
    'zona': 'zoom a una zona de la pantalla grabada {"x","y","ancho","alto"} en px del video, de "desde" a "hasta". '
            f'Tope {cam.ZOOM_MAXIMO_PANTALLA}.',
}

COMUNES = {'tipo', 'id', 'desde', 'hasta', 'duracion'}


def persona_por_union(plan, palabras, bloques):
    """The person zones of `"persona": "union"`: persona.union_por_movimiento over the plan's camera.

    Each reencuadre, acercar and deriva spans from its "desde" to its "hasta",
    and a golpe its "en", with the margins of persona.MARGEN_UNION. A zoom to a
    zone of the screen is left out: it may leave the person out of the frame on
    purpose. An anchor that does not resolve is skipped here; the camera loop of
    construir reports it.
    """
    margen = persona.MARGEN_UNION
    movimientos = []
    for crudo in plan.get('camara') or []:
        if not isinstance(crudo, dict):
            continue
        try:
            if crudo.get('tipo') in ('reencuadre', 'acercar', 'deriva'):
                a = palabras.resolve(crudo.get('desde'), 'persona')
                b = palabras.resolve(crudo.get('hasta'), 'persona')
                movimientos.append((a - margen['antes'], b + margen['despues']))
            elif crudo.get('tipo') == 'golpe':
                t = palabras.resolve(crudo.get('en', crudo.get('desde')), 'persona')
                movimientos.append((t - margen['golpe_antes'], t + margen['golpe_despues']))
        except tiempos.PlanError:
            continue
    return persona.union_por_movimiento(bloques, movimientos)


def resolver_recurso(valor, base):
    for candidata in (config.ROOT / valor, base / valor, Path(valor)):
        if candidata.exists():
            return candidata.resolve()
    return None


def construir(plan, fuente, palabras, zonas_persona, base):
    """Validates the plan and builds everything in memory: scene, camera, windows. Raises tipos.PlanInvalido."""
    marca = catalogo.Brand(config.BRAND_ASSETS)
    sys.path.insert(0, str(MOTION))
    import mg_reel  # noqa: PLC0415  the sound table and the whoosh synth of the reel engine
    e = tipos.Escena(palabras, marca, fuente['ancho'], fuente['alto'], tipos.leer_iconos(config.BRAND_ASSETS),
                     set(mg_reel.SONIDOS))
    e.video_fuente = fuente['ruta']
    duracion = fuente['duracion']
    if not isinstance(plan, dict):
        raise tipos.PlanInvalido(['El plan es un objeto JSON con "graficos" y "camara".'])
    desconocidas = {k for k in plan if not k.startswith('_')} - {'titulo', 'graficos', 'camara', 'persona',
                                                                   'volumen_sfx', 'sonido', 'sin_sonidos'}
    if EXTENSION is not None:
        desconocidas -= set(EXTENSION.claves)
    if desconocidas:
        e.error(f'plan: no entiendo {sorted(desconocidas)}.')
    # Sounds the plan turns off everywhere. The starting style of editar-yt-mid lists the impacts
    # (pop, pop2, golpe): on a horizontal video they sound like someone hitting the desk or the microphone.
    sin_sonidos = plan.get('sin_sonidos') or []
    if not isinstance(sin_sonidos, list) or any(s not in mg_reel.SONIDOS for s in sin_sonidos):
        e.error(f'plan: "sin_sonidos" es una lista de sonidos que existen. Hay: {", ".join(sorted(mg_reel.SONIDOS))}.')
    else:
        e.silenciados = set(sin_sonidos)
    if plan.get('persona') == 'union':
        zonas_persona = persona_por_union(plan, palabras, zonas_persona)
    elif isinstance(plan.get('persona'), str):
        e.error('plan: "persona" es "union" o una lista de zonas [{"desde", "hasta", "zona"}].')
    elif plan.get('persona'):
        zonas_persona = []
        for z in plan['persona']:
            zonas_persona.append({'desde': float(z.get('desde', 0)), 'hasta': float(z.get('hasta', duracion)),
                                  'zona': [float(v) for v in z['zona']]})
    if EXTENSION is not None:
        EXTENSION.escena(e, plan, zonas_persona, fuente, base)
    # Graphics -------------------------------------------------------------
    vistos = set()
    for posicion, crudo in enumerate(plan.get('graficos') or [], 1):
        nombre = crudo.get('tipo') if isinstance(crudo, dict) else None
        if nombre not in tipos.TIPOS:
            e.error(f'gráfico {posicion}: el tipo "{nombre}" no existe. Tipos: {", ".join(tipos.TIPOS)}.')
            continue
        gid = crudo.get('id') or f'g{posicion}'
        donde = f'gráfico {posicion} ({nombre})'
        if not re.match(r'^[a-z][a-z0-9-]{0,30}$', gid) or gid in vistos:
            e.error(f'{donde}: el id "{gid}" no sirve o está repetido.')
            continue
        vistos.add(gid)
        campos = set(tipos.TIPOS[nombre]['campos'])
        sobran = set(crudo) - COMUNES - campos - {'en', 'bajada_en'}
        if sobran:
            e.error(f'{donde}: {nombre} no tiene {sorted(sobran)}. Campos: {", ".join(sorted(campos))}.')
            continue
        faltan = [c for c, doc in tipos.TIPOS[nombre]['campos'].items() if doc.startswith('obligatorio') and c not in crudo]
        if faltan:
            e.error(f'{donde}: falta {", ".join(faltan)}.')
            continue
        if 'desde' not in crudo:
            e.error(f'{donde}: falta "desde".')
            continue
        e.actual = {'id': gid, 'donde': donde}
        ancla = e.t(crudo['desde'], f'{donde} -> desde')
        if ancla is None:
            continue
        tapa = nombre == 'transicion' and crudo.get('mitad') == 'tapa'
        if nombre == 'transicion':
            if crudo.get('mitad') not in (None, 'tapa', 'destapa'):
                e.error(f'{donde}: "mitad" vale tapa o destapa (o no va).')
                continue
            largo = float(crudo.get('duracion', 0.8))
            if crudo.get('mitad') == 'destapa':
                t0, t1 = ancla, ancla + largo / 2
            else:
                t0, t1 = ancla - largo / 2, (duracion if tapa else ancla + largo / 2)
            if tapa and ancla > duracion - 0.1:
                e.error(f'{donde}: tapa en {ancla:.2f} s y el video termina en {duracion:.2f} s; '
                        f'no llega a quedar tapado. Anclala a una palabra anterior.')
                continue
        else:
            t0 = max(0.0, ancla - tipos.ENTRADA)
            if 'hasta' in crudo:
                fin = e.t(crudo['hasta'], f'{donde} -> hasta')
                if fin is None:
                    continue
                t1 = fin - tipos.ENTRADA
            elif 'duracion' in crudo:
                t1 = t0 + float(crudo['duracion'])
            else:
                e.error(f'{donde}: falta "hasta" (la palabra con la que se va) o "duracion".')
                continue
        if nombre != 'transicion' and t1 - t0 < 0.8:
            e.error(f'{donde}: queda {t1 - t0:.2f} s en pantalla ({t0:.2f} a {t1:.2f}); el mínimo es 0,8 s.')
            continue
        if t0 < 0 or (t1 > duracion - 0.05 and not tapa):
            e.error(f'{donde}: {t0:.2f} a {t1:.2f} s se sale del video ({duracion:.2f} s).')
            continue
        datos = {k: v for k, v in crudo.items() if k not in COMUNES}
        if tapa:
            datos['_tapado'] = ancla
        es_imagen_ascii = (nombre == 'ascii' and not str(crudo.get('fuente', '')).startswith(('figura:', 'texto:'))
                           and crudo.get('fuente') != 'video')
        if nombre in ('captura', 'inserto') or es_imagen_ascii:
            clave = {'captura': 'imagen', 'inserto': 'video', 'ascii': 'fuente'}[nombre]
            origen = resolver_recurso(str(datos[clave]), base)
            if origen is None:
                e.error(f'{donde}: no existe "{datos[clave]}".')
                continue
            if nombre == 'ascii':
                e.recursos[gid] = {'origen': str(origen)}
            else:
                info = sondear(origen) if nombre == 'inserto' else imagen_info(origen)
                e.recursos[gid] = {'origen': str(origen), 'src': f'recursos/{gid}{origen.suffix.lower()}',
                                   'ancho': info['ancho'], 'alto': info['alto']}
        g = {'id': gid, 'tipo': nombre, 'datos': datos, 'desde': crudo['desde'], 'donde': donde, 'inicio': round(t0, 3),
             'fin': round(t1, 3), 'capturas': [], 'estallidos': {}, 'anclado': False}
        e.actual = g
        antes = len(e.errores)
        marca_html = tipos.TIPOS[nombre]['armar'](e, g, t0, t1)
        for clave, piezas in g['estallidos'].items():
            marca_html = marca_html.replace(f'<span class="burst" id="{clave}"></span>',
                                            f'<span class="burst" id="{clave}">{piezas}</span>')
        g['marca'] = marca_html
        if len(e.errores) == antes:
            e.graficos.append(g)
        e.actual = None
    # Camera ------------------------------------------------------------------
    camara = cam.Camara(fuente['ancho'], fuente['alto'], fuente['fps_num'], fuente['fps_den'])
    movimientos = []
    for posicion, crudo in enumerate(plan.get('camara') or [], 1):
        donde = f'cámara {posicion} ({crudo.get("tipo")})'
        if crudo.get('tipo') not in MOVIMIENTOS:
            e.error(f'{donde}: el movimiento no existe. Hay: {", ".join(MOVIMIENTOS)}.')
            continue
        e.actual = {'id': None, 'donde': donde}
        if crudo['tipo'] == 'golpe':
            t = e.t(crudo.get('en', crudo.get('desde')), f'{donde} -> en')
            if t is not None:
                e.golpes.append({'t': round(t - 0.03, 3), 'fuerza': float(crudo.get('fuerza', 1.08)),
                                 'sacudida': float(crudo.get('sacudida', 0)), 'plan': True})
            continue
        a = e.t(crudo.get('desde'), f'{donde} -> desde')
        b = e.t(crudo.get('hasta'), f'{donde} -> hasta')
        if a is None or b is None:
            continue
        if b - a < 0.8:
            e.error(f'{donde}: dura {b - a:.2f} s; el mínimo es 0,8 s.')
            continue
        movimientos.append((a - 0.1, b - 0.1, crudo, donde))
    e.actual = None
    movimientos.sort(key=lambda m: m[0])
    fin_previo = -1.0
    # A zoom to a zone of the screen can leave the person out of the frame on
    # purpose; while the camera travels there, the edge of the view crosses
    # the person. Those travels are the only frames where a partial cut is
    # accepted: at rest, the person is either whole or out.
    de_paso = []
    for a, b, crudo, donde in movimientos:
        persona_ahi = persona.zona_en(zonas_persona, a)
        tipo_mov = crudo['tipo']
        if tipo_mov == 'zona':
            z = crudo.get('zona') or {}
            try:
                zona = (float(z['x']), float(z['y']), float(z['ancho']), float(z['alto']))
            except (KeyError, TypeError, ValueError):
                e.error(f'{donde}: "zona" lleva x, y, ancho y alto en px del video.')
                continue
            destino = cam.zona_a_estado(camara, zona, min(float(crudo.get('zoom', 9)), cam.ZOOM_MAXIMO_PANTALLA))
            entrada, salida_, curva = 0.7, 0.7, 'power2.inOut'
        elif tipo_mov in ('acercar', 'deriva'):
            z = min(float(crudo.get('zoom', 1.15 if tipo_mov == 'acercar' else 1.05)), cam.ZOOM_MAXIMO_PERSONA)
            if persona_ahi:
                cx = persona_ahi[0] + persona_ahi[2] / 2
                cy = persona_ahi[1] + persona_ahi[3] / 2
            else:
                cx, cy = camara.W / 2, camara.H / 2
            if tipo_mov == 'deriva':
                corrimiento = 0.025 * camara.W * (-1 if crudo.get('direccion') == 'izquierda' else 1)
                cx = camara.W / 2 + corrimiento
                cy = camara.H / 2
            destino = cam.centrar_en(camara, z, cx, cy)
            entrada, salida_, curva = b - a, 0.8, 'sine.inOut'
        else:
            z = min(float(crudo.get('zoom', 1.12)), cam.ZOOM_MAXIMO_PERSONA)
            lado = crudo.get('lado', 'izquierda')
            if not persona_ahi:
                e.error(f'{donde}: no sé dónde está la persona en {a:.1f} s. Declararla en "persona" del plan.')
                continue
            objetivo = 0.24 if lado == 'izquierda' else 0.76
            destino = cam.encuadrar(camara, z, persona_ahi, objetivo * camara.W)
            if destino is None:
                e.error(f'{donde}: con ningún zoom entra la persona entera en el cuadro.')
                continue
            if destino[0] < z - 1e-6:
                e.avisos.append(f'{donde}: el zoom baja de {z} a {destino[0]:.2f} para no cortar la cara.')
            entrada, salida_, curva = 0.6, 0.6, 'power2.inOut'
        if a < fin_previo:
            e.error(f'{donde}: empieza en {a:.2f} s y el movimiento anterior todavía no volvió ({fin_previo:.2f} s).')
            continue
        llegada = min(a + entrada, b)
        camara.mover(a, llegada, destino, curva, tipo_mov)
        if b > llegada:
            camara.sostener(llegada, b)
        camara.mover(b, b + salida_, (1.0, 0.0, 0.0), 'power2.inOut', f'{tipo_mov} (vuelve)')
        if tipo_mov == 'zona':
            de_paso += [(a, llegada), (b, b + salida_)]
        fin_previo = b + salida_
    if EXTENSION is not None:
        e.actual = None
        zonas_persona = EXTENSION.camara(e, camara, plan, zonas_persona, fuente) or zonas_persona
    # Punches: from the plan and from the graphics, one at a time.
    ultimo_golpe = -9.0
    for golpe in sorted(e.golpes, key=lambda g_: g_['t']):
        if golpe['t'] < ultimo_golpe + 0.7:
            e.avisos.append(f'golpe en {golpe["t"]:.2f} s: cae sobre el anterior y se omite.')
            continue
        # The punch zooms to the face: its center, where the base camera puts it.
        # If zooming right at the face would trim the forehead or the chin, the
        # center moves the least it has to so the whole zone stays in.
        centro = None
        sacudida = golpe['sacudida']
        cara = persona.cara_en(zonas_persona, golpe['t'])
        # The zone over the whole punch: it may cross into the next detection block.
        zonas_golpe = [z for z in (persona.zona_en(zonas_persona, golpe['t'] + d_) for d_ in (0.0, 0.33, 0.66)) if z]
        zona_golpe = None
        if zonas_golpe:
            x0_ = min(z[0] for z in zonas_golpe)
            y0_ = min(z[1] for z in zonas_golpe)
            zona_golpe = (x0_, y0_, max(z[0] + z[2] for z in zonas_golpe) - x0_, max(z[1] + z[3] for z in zonas_golpe) - y0_)
        if cara:
            s_, tx_, ty_ = camara.base(golpe['t'])
            centro = (s_ * (cara[0] + cara[2] / 2) + tx_, s_ * (cara[1] + cara[3] / 2) + ty_)
        deseado = centro if centro is not None else (camara.W / 2, camara.H / 2)
        ajustado = cam.centro_de_golpe(camara, golpe['t'], golpe['fuerza'], deseado, zona_golpe, sacudida)
        if ajustado is None and sacudida:
            ajustado = cam.centro_de_golpe(camara, golpe['t'], golpe['fuerza'], deseado, zona_golpe)
            if ajustado is not None:
                e.avisos.append(f'golpe en {golpe["t"]:.2f} s: sin lugar para la sacudida; va sin sacudir.')
                sacudida = 0.0
        if ajustado is None:
            e.avisos.append(f'golpe en {golpe["t"]:.2f} s: con fuerza {golpe["fuerza"]} la cara no entra; se omite.')
            continue
        centro = ajustado
        camara.golpe(golpe['t'], golpe['fuerza'], sacudida=sacudida, semilla=int(golpe['t'] * 100),
                     centro=centro)
        ultimo_golpe = golpe['t']
    for d in e.desenfoques:
        camara.desenfocar(d['desde'], d['hasta'], d['sigma'] * fuente['ancho'] / 1920)
    # The person is never cut: checked frame by frame where the camera moves.
    paso = fuente['fps_den'] / fuente['fps_num']
    cortes = []
    for a, b in cam.fusionar(camara.intervalos):
        n = int(a / paso)
        while n * paso <= b:
            t = n * paso
            if not any(x <= t <= y for x, y in de_paso) and                     cam.corta_a_la_persona(camara.vista(t), persona.zona_en(zonas_persona, t)):
                cortes.append(t)
            n += 2
    if cortes:
        e.error(f'cámara: la persona queda cortada en {len(cortes)} cuadros, desde {cortes[0]:.2f} s hasta '
                f'{cortes[-1]:.2f} s. Bajar el zoom, cambiar la zona o declarar "persona".')
    for a, b in cam.fusionar(camara.intervalos):
        izquierda, arriba, derecha, abajo = min((camara.vista(t) for t in _muestras(a, b, paso)),
                                                key=lambda v: min(v[0], v[1], camara.W - v[2], camara.H - v[3]))
        if izquierda < -0.5 or arriba < -0.5 or derecha > camara.W + 0.5 or abajo > camara.H + 0.5:
            e.error(f'cámara: entre {a:.2f} y {b:.2f} s el cuadro se sale de la imagen. Bajar la sacudida o el zoom.')
    if e.errores:
        raise tipos.PlanInvalido(e.errores)
    ventanas = calcular_ventanas(e.graficos, fuente)
    return e, camara, ventanas, zonas_persona


def _muestras(a, b, paso):
    n = int(a / paso)
    while n * paso <= b:
        yield n * paso
        n += 1


def imagen_info(ruta):
    import cv2  # noqa: PLC0415
    imagen = cv2.imread(str(ruta), cv2.IMREAD_UNCHANGED)
    if imagen is None:
        raise Parar(f'No pude leer la imagen {ruta}.')
    return {'ancho': int(imagen.shape[1]), 'alto': int(imagen.shape[0])}


def calcular_ventanas(graficos, fuente):
    """Frame ranges of the layer: [{'a', 'b', 'local', 'graficos'}], a and b in frames of the video (b exclusive)."""
    fps = fuente['fps_num'] / fuente['fps_den']
    tramos = sorted((g['inicio'] - MARGEN_VENTANA, g['fin'] + tipos.SALIDA_LIMPIA, g['id']) for g in graficos)
    unidas = []
    for a, b, gid in tramos:
        if unidas and a <= unidas[-1]['hasta'] + UNION_VENTANAS:
            unidas[-1]['hasta'] = max(unidas[-1]['hasta'], b)
            unidas[-1]['graficos'].append(gid)
        else:
            unidas.append({'desde': a, 'hasta': b, 'graficos': [gid]})
    ventanas = []
    local = 0
    for v in unidas:
        a = max(0, int(math.floor(v['desde'] * fps)))
        b = min(fuente['cuadros'], int(math.ceil(v['hasta'] * fps)) + 1)
        ventanas.append({'a': a, 'b': b, 'local': local, 'graficos': v['graficos']})
        local += b - a
    return ventanas


def tope_de_captura():
    """(bytes, folder, free bytes): the largest estimate one part may carry on this machine now.

    The smaller of CAPTURA_BYTES_MAX and CAPTURA_FRACCION_LIBRE of the free space
    of the folder HyperFrames captures into (presentacion/config.py,
    hyperframes_tmp).
    """
    carpeta_tmp = config.hyperframes_tmp()
    libre = shutil.disk_usage(carpeta_tmp).free
    return min(CAPTURA_BYTES_MAX, CAPTURA_FRACCION_LIBRE * libre), carpeta_tmp, libre


def partes_de_capa(ventanas, fuente, tope_bytes=None):
    """Consecutive groups of windows whose render fits under `tope_bytes` (CAPTURA_BYTES_MAX by default).

    A part is cut only between windows, so every window keeps its frames and
    its local numbering. A single window larger than the limit goes alone.
    """
    tope_bytes = CAPTURA_BYTES_MAX if tope_bytes is None else tope_bytes
    tope = max(1, int(tope_bytes // (fuente['ancho'] * fuente['alto'] * 4)))
    partes, actual, cuadros = [], [], 0
    for v in ventanas:
        n = v['b'] - v['a']
        if actual and cuadros + n > tope:
            partes.append(actual)
            actual, cuadros = [], 0
        actual.append(v)
        cuadros += n
    if actual:
        partes.append(actual)
    return partes


def documento_de_parte(e, camara, parte, fuente):
    """The layer document of one part: its windows only, with local time from 0.

    Returns (document, first local frame of the part, frames of the part). The
    graphics and tweens of the other windows are left out; the camera is set at
    the first frame of every window, so a part does not depend on what came
    before it.
    """
    base = parte[0]['local']
    ventanas = [{**v, 'local': v['local'] - base} for v in parte]
    ids = {gid for v in parte for gid in v['graficos']}
    solo = SimpleNamespace(graficos=[g for g in e.graficos if g['id'] in ids],
                           tweens=[tw for tw in e.tweens if tw['g'] in ids],
                           marca=e.marca, logos=e.logos)
    doc, _duracion, total = documento(solo, camara, ventanas, fuente, con_video=False)
    return doc, base, total


def tiempo_local(ventanas, gid, t, fps):
    for v in ventanas:
        if gid in v['graficos']:
            return t - v['a'] / fps + v['local'] / fps, v
    raise RuntimeError(gid)


# ---------------------------------------------------------------------------
# The compositions
# ---------------------------------------------------------------------------

def documento(e, camara, ventanas, fuente, con_video):
    """The HyperFrames document of the layer (con_video=False) or of the preview (True)."""
    fps = fuente['fps_num'] / fuente['fps_den']
    W, H = fuente['ancho'], fuente['alto']
    total = sum(v['b'] - v['a'] for v in ventanas)
    duracion = hf.composition_duration(total, fps)
    hud, plano, js = [], [], []
    videos = []
    for g in e.graficos:
        t_ini, v = tiempo_local(ventanas, g['id'], g['inicio'], fps)
        t_fin, _v = tiempo_local(ventanas, g['id'], g['fin'] + tipos.SALIDA_LIMPIA * 0.5, fps)
        marca = g['marca']
        if g.get('video'):
            clip = g['video']
            inicio_local, _ = tiempo_local(ventanas, g['id'], clip['desde'], fps)
            largo = clip['hasta'] - clip['desde']
            etiqueta = (f'<video id="{clip["id"]}" class="clip" src="{clip["src"]}" muted playsinline '
                        f'data-start="{catalogo.fmt(inicio_local)}" data-duration="{catalogo.fmt(largo)}" '
                        f'data-media-start="{catalogo.fmt(clip["inicio"])}" data-track-index="{10 + len(videos)}" '
                        f'data-has-audio="false"></video>')
            videos.append(clip)
            marca = marca.replace(f'@@VIDEO:{g["id"]}@@', etiqueta)
        (plano if g['anclado'] else hud).append(f'<div class="g" id="w-{g["id"]}">{marca}</div>')
        js.append(f'tl.set("#w-{g["id"]}", {{opacity:1}}, {max(v["local"] / fps, t_ini - 0.01):.3f});')
        js.append(f'tl.set("#w-{g["id"]}", {{opacity:0}}, {min((v["local"] + v["b"] - v["a"]) / fps - 0.001, t_fin):.3f});')
    for tw in e.tweens:
        if tw['g'] is None:
            continue
        t_local, _v = tiempo_local(ventanas, tw['g'], tw['t'], fps)
        js.append(tipos.js_tween(tw, t_local))
    # The camera, frame by frame, from the same model ffmpeg uses.
    previo = None
    previo_blur = None
    for v in ventanas:
        for j in range(v['b'] - v['a']):
            t_abs = (v['a'] + j) / fps
            t_loc = (v['local'] + j) / fps
            S, Tx, Ty, f, hx, hy = camara.estado(t_abs)
            valores = (round(S, 5), round(Tx, 2), round(Ty, 2), round(f, 5), round(hx, 2), round(hy, 2))
            if valores != previo or j == 0:
                selector = '#plano, #fondo' if con_video else '#plano'
                js.append(f'tl.set("{selector}", {{x:{valores[1]}, y:{valores[2]}, scale:{valores[0]}}}, {t_loc:.4f});')
                js.append(f'tl.set("#hud", {{x:{valores[4]}, y:{valores[5]}, scale:{valores[3]}}}, {t_loc:.4f});')
                previo = valores
            if con_video:
                sigma = round(camara.desenfoque.valor(t_abs) / max(S, 1e-6), 2)
                if sigma != previo_blur or j == 0:
                    js.append(f'tl.set("#fondo", {{filter:"blur({sigma}px)"}}, {t_loc:.4f});')
                    previo_blur = sigma
    defs = ''.join(e.marca.symbols[i] for i in sorted(e.logos))
    fondo = ''
    if con_video:
        fondo = (f'<video id="fondo" class="clip" src="fondo.mp4" muted playsinline data-start="0" '
                 f'data-duration="{duracion}" data-track-index="0" data-has-audio="false"></video>')
    return f'''<!doctype html>
<html lang="{studio_config.language()}">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width={W}, height={H}" />
    {studio_config.theme_head()}
    <script src="vendor/gsap.min.js"></script>
    <script src="vendor/CustomEase.min.js"></script>
    <style>{tipos.hoja_de_estilo(e.marca, W, H, transparente=not con_video)}{escenas.hoja_de_estilo(e.marca)}{"".join(f(e.marca) for f in tipos.ESTILOS_EXTRA)}
    </style>
  </head>
  <body>
    <svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs>{defs}</defs></svg>
    <div id="root" data-composition-id="main" data-start="0" data-duration="{duracion}" data-width="{W}" data-height="{H}">
      {fondo}
      <div id="plano" class="clip" data-start="0" data-duration="{duracion}" data-track-index="1">{"".join(plano)}</div>
      <div id="hud" class="clip" data-start="0" data-duration="{duracion}" data-track-index="2"><div class="escena">{"".join(hud)}<div id="flash"></div></div></div>
    </div>
    <script>
      {tipos.CURVAS}      window.__timelines = window.__timelines || {{}};
      const tl = gsap.timeline({{ paused: true }});
      tl.set("{'#plano, #fondo' if con_video else '#plano'}", {{transformOrigin:"0 0"}}, 0);
      tl.set("#hud", {{transformOrigin:"0 0"}}, 0);
      {chr(10).join('      ' + linea for linea in js)}
      window.__timelines["main"] = tl;
    </script>
  </body>
</html>
''', duracion, total


def escribir_proyecto(carpeta_proyecto, html_doc, recursos, fondo=None):
    carpeta_proyecto.mkdir(parents=True, exist_ok=True)
    (carpeta_proyecto / 'index.html').write_text(html_doc, encoding='utf-8')
    (carpeta_proyecto / 'hyperframes.json').write_text(json.dumps(hf.HYPERFRAMES_JSON, indent=2) + '\n', encoding='utf-8')
    (carpeta_proyecto / 'package.json').write_text(json.dumps({'name': carpeta_proyecto.name, 'private': True,
                                                               'type': 'module'}, indent=2) + '\n', encoding='utf-8')
    # GSAP goes with the project, never from a CDN during the render (THIRD_PARTY.md).
    (carpeta_proyecto / 'vendor').mkdir(exist_ok=True)
    for nombre in ('gsap.min.js', 'CustomEase.min.js'):
        shutil.copyfile(AQUI / 'vendor' / nombre, carpeta_proyecto / 'vendor' / nombre)
    destino = carpeta_proyecto / 'recursos'
    if recursos:
        destino.mkdir(exist_ok=True)
    for gid, r in recursos.items():
        if 'src' not in r:
            continue
        archivo = carpeta_proyecto / r['src']
        if not archivo.exists() or archivo.stat().st_size != Path(r['origen']).stat().st_size:
            shutil.copyfile(r['origen'], archivo)


def fondo_de_ventanas(fuente, ventanas, destino):
    """The preview background: the windows of the input, back to back, frame exact. Preview only."""
    fps = fuente['fps_num'] / fuente['fps_den']
    entradas, partes = [], []
    for i, v in enumerate(ventanas):
        entradas += ['-ss', f'{max(0.0, (v["a"] - 0.5) / fps):.6f}', '-i', fuente['ruta']]
        partes.append(f'[{i}:v]trim=end_frame={v["b"] - v["a"]},setpts=PTS-STARTPTS,'
                      f'settb={fuente["fps_den"]}/{fuente["fps_num"]},setpts=N[v{i}]')
    grafo = ';'.join(partes) + ';' + ''.join(f'[v{i}]' for i in range(len(ventanas))) + f'concat=n={len(ventanas)}:v=1:a=0[v]'
    codificador = encoder()
    if codificador == 'h264_nvenc':
        video_args = ['-c:v', 'h264_nvenc', '-preset', 'p4', '-cq', '24', '-b:v', '0']
    elif codificador == 'h264_videotoolbox':
        video_args = config.load_editor().config.argumentos_videotoolbox(24)
    else:
        video_args = ['-c:v', 'libx264', '-preset', 'veryfast', '-crf', '24']
    correr(['ffmpeg', '-v', 'error', '-y', *entradas, '-filter_complex', grafo, '-map', '[v]', *video_args,
            '-pix_fmt', 'yuv420p', '-fps_mode', 'cfr',
            '-r', f'{fuente["fps_num"]}/{fuente["fps_den"]}', str(destino)], que='El fondo de la vista previa')


def preparar_sonidos(e, trabajo, volumen):
    """The effects as files in animar/sfx/, and [(t, file, volume)]."""
    sys.path.insert(0, str(MOTION))
    import mg_reel  # noqa: PLC0415
    carpeta_sfx = trabajo / 'sfx'
    carpeta_sfx.mkdir(exist_ok=True)
    eventos, ultimos, rotacion = [], {}, {}
    for ev in sorted(e.sonidos, key=lambda s: s['t']):
        nombre = ev['sonido']
        if ev['t'] - ultimos.get(nombre, -9) < 0.07:
            continue
        ultimos[nombre] = ev['t']
        spec = mg_reel.SONIDOS[nombre]
        if 'sintesis' in spec:
            archivo = carpeta_sfx / f'{nombre}.wav'
            if not archivo.exists():
                mg_reel.sintetizar_whoosh(archivo, *spec['sintesis'], semilla=11 if nombre == 'whoosh' else 23)
        else:
            if 'archivos' in spec:
                i = rotacion.get(nombre, 0)
                origen = spec['archivos'][i % len(spec['archivos'])]
                rotacion[nombre] = i + 1
            else:
                origen = spec['archivo']
            archivo = carpeta_sfx / Path(origen).name
            if not archivo.exists():
                shutil.copyfile(mg_reel.SFX_DIR / origen, archivo)
        vol = min(1.0, (ev['vol'] if ev.get('vol') is not None else spec['vol']) * volumen)
        eventos.append({'t': max(0.0, ev['t']), 'archivo': archivo.name, 'vol': round(vol, 3), 'sonido': nombre})
    return eventos


def cmd_validar(args, escribir=False):
    base, trabajo = carpeta(args.slug)
    fuente = leer_fuente(trabajo)
    palabras = cargar_palabras(trabajo, fuente)
    ruta_plan = Path(args.plan) if args.plan else trabajo / 'plan.json'
    if not ruta_plan.exists():
        raise Parar(f'Falta {ruta_plan}. El plan lo escribe Claude (ver la capacidad editar-yt-mid).')
    try:
        plan = json.loads(ruta_plan.read_text(encoding='utf-8'))
    except json.JSONDecodeError as error:
        raise Parar(f'{ruta_plan} no es JSON válido: {error}') from error
    try:
        e, camara, ventanas, zonas = construir(plan, fuente, palabras, persona.leer(trabajo / 'persona.json'), base)
    except tipos.PlanInvalido as invalido:
        lineas = '\n'.join(f'  - {p}' for p in invalido.problemas)
        raise Parar(f'El plan tiene {len(invalido.problemas)} problema(s). No se escribió nada.\n{lineas}') from invalido
    fps = fuente['fps_num'] / fuente['fps_den']
    print(f'Plan válido: {len(e.graficos)} gráficos, {len(camara.movimientos)} movimientos de cámara, '
          f'{len(e.sonidos)} efectos de sonido.')
    if plan.get('persona') == 'union':
        print(f'Persona: unión de las caras en cada movimiento de cámara ({len(zonas)} bloques).')
    for g in e.graficos:
        print(f'  {g["id"]:<6} {g["tipo"]:<11} {g["inicio"]:7.2f} a {g["fin"]:7.2f} s'
              f'{"  (sigue a la cámara)" if g["anclado"] else ""}')
    for m in camara.movimientos:
        print(f'  cámara {m["etiqueta"]:<20} {m["desde"]:7.2f} a {m["hasta"]:7.2f} s  estado {m["estado"]}')
    segundos = sum(v['b'] - v['a'] for v in ventanas) / fps
    print(f'Ventanas de la capa: {len(ventanas)}, {segundos:.2f} s de {fuente["duracion"]:.2f} s.')
    for v in ventanas:
        print(f'  {v["a"] / fps:7.2f} a {v["b"] / fps:7.2f} s ({v["b"] - v["a"]} cuadros): {", ".join(v["graficos"])}')
    peor = camara.verificar_expresiones(range(0, fuente['cuadros'], 3))
    print(f'Expresiones de cámara contra el modelo: diferencia máxima {peor:.6f} px.')
    if peor > 0.01:
        raise Parar('Las expresiones de ffmpeg no dan lo mismo que el modelo de la cámara.')
    for aviso in e.avisos:
        print(f'Aviso: {aviso}')
    if not escribir:
        return None
    return base, trabajo, fuente, plan, ruta_plan, e, camara, ventanas, zonas


def cmd_armar(args):
    resultado = cmd_validar(args, escribir=True)
    base, trabajo, fuente, plan, ruta_plan, e, camara, ventanas, _zonas = resultado  # noqa: F841
    fps = fuente['fps_num'] / fuente['fps_den']
    vista_doc, duracion, total = documento(e, camara, ventanas, fuente, con_video=True)
    capas_doc, _d, _t = documento(e, camara, ventanas, fuente, con_video=False)
    escribir_proyecto(trabajo / 'vista', vista_doc, e.recursos)
    escribir_proyecto(trabajo / 'capas', capas_doc, e.recursos)
    # 'capas' stays whole for lint; when it is too large for one render, the
    # render goes through capas-1, capas-2, ... (CAPTURA_BYTES_MAX).
    for viejo in trabajo.glob('capas-*'):
        if viejo.is_dir() and re.fullmatch(r'capas-\d+', viejo.name):
            shutil.rmtree(viejo)
    partes = []
    tope, carpeta_tmp, libre = tope_de_captura()
    grupos = partes_de_capa(ventanas, fuente, tope)
    print(f'Partes de la capa de hasta {tope / 1e9:.0f} GB estimados: {libre / 1e9:.0f} GB libres en {carpeta_tmp} '
          f'(tope {CAPTURA_BYTES_MAX / 1e9:.0f} GB, fracción {CAPTURA_FRACCION_LIBRE:g}).', flush=True)
    if len(grupos) > 1:
        for k, grupo in enumerate(grupos, 1):
            doc, desde, cuadros_parte = documento_de_parte(e, camara, grupo, fuente)
            escribir_proyecto(trabajo / f'capas-{k}', doc, e.recursos)
            partes.append({'proyecto': f'capas-{k}', 'desde': desde, 'cuadros': cuadros_parte})
        print(f'La capa se renderiza en {len(partes)} partes: '
              + ', '.join(f'{p["proyecto"]} ({p["cuadros"]} cuadros)' for p in partes) + '.', flush=True)
    if args.sin_fondo:
        # A background from an earlier plan would not match these windows.
        (trabajo / 'vista' / 'fondo.mp4').unlink(missing_ok=True)
        print('Sin fondo de la vista previa (--sin-fondo): el snapshot pide volver a armar sin esa opción.', flush=True)
    else:
        print('Armando el fondo de la vista previa (las ventanas del video, una detrás de otra)...', flush=True)
        fondo_de_ventanas(fuente, ventanas, trabajo / 'vista' / 'fondo.mp4')
    filtro = camara.filtro_perspectiva()
    (trabajo / 'camara.txt').write_text(filtro + '\n', encoding='utf-8')
    comandos, habilitado = camara.comandos_desenfoque()
    (trabajo / 'desenfoque.cmd').write_text(comandos, encoding='utf-8')
    volumen = float(plan.get('volumen_sfx', 1.0)) if plan.get('sonido', True) is not False else 0.0
    sonidos = preparar_sonidos(e, trabajo, volumen) if volumen > 0 else []
    capturas = []
    for g in e.graficos:
        for t in g['capturas']:
            t_local, _v = tiempo_local(ventanas, g['id'], t, fps)
            capturas.append(round(t_local, 3))
    cara_salida = []
    for v in ventanas:
        for j in range(0, v['b'] - v['a'], 3):
            t = (v['a'] + j) / fps
            cara = persona.cara_en(_zonas, t) or persona.zona_en(_zonas, t)
            if not cara:
                continue
            S, Tx, Ty, *_ = camara.estado(t)
            activos = [g['tipo'] for g in e.graficos if g['inicio'] <= t <= g['fin'] + tipos.SALIDA_LIMPIA]
            cara_salida.append([v['a'] + j, round(cara[0] * S + Tx), round(cara[1] * S + Ty),
                                round((cara[0] + cara[2]) * S + Tx), round((cara[1] + cara[3]) * S + Ty), activos])
    armado = {
        'generador': 'animar_video.py', 'creado': datetime.now(timezone.utc).isoformat(timespec='seconds'),
        'plan': str(ruta_plan), 'plan_sha256': hashlib.sha256(ruta_plan.read_bytes()).hexdigest(),
        'hyperframes': config.HYPERFRAMES_VERSION, 'fps': f'{fuente["fps_num"]}/{fuente["fps_den"]}',
        'cuadros_capa': total, 'duracion_capa': duracion, 'ventanas': ventanas,
        'graficos': [{k: g[k] for k in ('id', 'tipo', 'inicio', 'fin', 'anclado', 'capturas')} for g in e.graficos],
        'camara': camara.movimientos, 'intervalos_camara': cam.fusionar(camara.intervalos),
        'intervalos_desenfoque': cam.fusionar(camara.intervalos_desenfoque), 'desenfoque_habilitado': habilitado,
        'sonidos': sonidos, 'capturas': sorted(set(capturas)), 'cara_salida': cara_salida,
        'partes': partes, 'captura': {'tope_bytes': tope, 'carpeta_tmp': str(carpeta_tmp), 'libre_bytes': libre},
    }
    (trabajo / 'armado.json').write_text(json.dumps(armado, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(f'Armado: vista en {trabajo / "vista"}, capa en {trabajo / "capas"} ({total} cuadros, {total / fps:.2f} s), '
          f'{len(sonidos)} efectos.')
    print('Siguiente: lint y snapshot, mirar las hojas con Read, y recién después render.')


# ---------------------------------------------------------------------------
# HyperFrames: lint, snapshot, render, progreso
# ---------------------------------------------------------------------------

def leer_armado(trabajo):
    ruta = trabajo / 'armado.json'
    if not ruta.exists():
        raise Parar('Falta armado.json: correr armar.')
    return json.loads(ruta.read_text(encoding='utf-8'))


def correr_hf(proyecto, argumentos, log=None):
    try:
        return hf.run_hyperframes(proyecto, argumentos, log=log)
    except hf.Stop as problema:
        raise Parar(str(problema)) from problema


def cmd_lint(args):
    _base, trabajo = carpeta(args.slug)
    for nombre in ('capas', 'vista'):
        resultado = correr_hf(trabajo / nombre, ['lint', '.'])
        salida = (resultado.stdout or '') + (resultado.stderr or '')
        hallado = re.search(r'(\d+) error\(s\), (\d+) warning\(s\)', salida)
        if not hallado:
            print(salida[-2500:])
            raise Parar('No encontré el resumen de lint.')
        codigos = sorted(set(re.findall(r'[⚠✖✗] (?:\[[^\]]*\] )?([a-z_]+)', salida)))
        errores = int(hallado.group(1))
        # Armado with --sin-fondo, the preview has no background on purpose.
        sin_fondo = len(re.findall(r'✗ missing_local_asset:[^\n]*\bfondo\.mp4', salida))
        if nombre == 'vista' and sin_fondo and not (trabajo / 'vista' / 'fondo.mp4').exists():
            errores -= sin_fondo
            print('vista: sin fondo (se armó con --sin-fondo); ese error no cuenta.')
        print(f'{nombre}: {errores} error(es), {hallado.group(2)} aviso(s). Códigos: {", ".join(codigos) or "ninguno"}.')
        if errores:
            print(salida[-3500:])
            raise Parar('lint tiene que dar 0 errores.')


def cmd_snapshot(args):
    _base, trabajo = carpeta(args.slug)
    armado = leer_armado(trabajo)
    momentos = [float(x) for x in args.at.split(',')] if args.at else armado['capturas']
    if not momentos:
        raise Parar('No hay momentos para capturar.')
    if not (trabajo / 'vista' / 'fondo.mp4').exists():
        raise Parar('La vista previa no tiene fondo (se armó con --sin-fondo). Volver a correr armar sin esa opción.')
    salida = trabajo / 'vista' / args.capturas
    if salida.exists():
        shutil.rmtree(salida)
    at = ','.join(catalogo.fmt(t) for t in momentos)
    resultado = correr_hf(trabajo / 'vista', ['snapshot', '.', '--at', at, '--no-end', '--describe', 'false',
                                              '--timeout', '30000', '-o', args.capturas])
    hojas = sorted(salida.glob('contact-sheet*.jpg'))
    if resultado.returncode != 0 or not hojas:
        print(((resultado.stdout or '') + (resultado.stderr or ''))[-3000:])
        raise Parar('El snapshot falló.')
    for hoja in hojas:
        print(f'Hoja de contacto: {hoja}')
    print(f'Momentos (tiempo de la capa): {at}')
    print('La vista previa muestra la cámara y el desenfoque aproximados por CSS; en el render los hace ffmpeg.')


def cmd_render(args):
    _base, trabajo = carpeta(args.slug)
    armado = leer_armado(trabajo)
    proyecto = trabajo / 'capas'
    cuadros = proyecto / 'cuadros'
    log = trabajo / 'render-capas.log'
    if cuadros.exists():
        if not args.forzar:
            raise Parar(f'{cuadros} ya existe. --forzar lo reemplaza (es un render propio).')
        shutil.rmtree(cuadros)
    inicio = datetime.now()
    with open(log, 'w', encoding='utf-8') as handle:
        handle.write(f'# inicio {inicio.isoformat(timespec="seconds")}\n# cuadros esperados {armado["cuadros_capa"]}\n')
    print(f'Renderizando la capa ({armado["cuadros_capa"]} cuadros, PNG con transparencia). Log: {log}', flush=True)
    # Without parts the whole layer renders straight into capas/cuadros. With
    # parts, each one renders into its own project and its frames move to
    # capas/cuadros renumbered from where the part starts (frame_000001 is the
    # local frame 0), so componer reads the same sequence either way.
    partes = armado.get('partes') or [{'proyecto': 'capas', 'desde': 0, 'cuadros': armado['cuadros_capa']}]
    fuente = json.loads((trabajo / 'fuente.json').read_text(encoding='utf-8'))
    revisar_espacio(max(partes, key=lambda x: x['cuadros']), fuente)
    codigo = 0
    for parte in partes:
        proyecto_parte = trabajo / parte['proyecto']
        revisar_espacio(parte, fuente)
        salida = proyecto_parte / 'cuadros'
        if len(partes) > 1:
            if salida.exists():
                shutil.rmtree(salida)
            with open(log, 'a', encoding='utf-8') as handle:
                handle.write(f'\n# parte {parte["proyecto"]}: {parte["cuadros"]} cuadros desde el {parte["desde"]}\n')
            print(f'  {parte["proyecto"]}: {parte["cuadros"]} cuadros...', flush=True)
        resultado = correr_hf(proyecto_parte, ['render', '.', '--format', 'png-sequence', '-f', armado['fps'],
                                               '-w', str(args.workers), '--frames-cache-dir', '.cache', '-o', 'cuadros'],
                              log=log)
        codigo = resultado.returncode
        de_la_parte = len(list(salida.glob('frame_*.png'))) if salida.exists() else 0
        if codigo != 0 or de_la_parte != parte['cuadros']:
            codigo = codigo or 1
            break
        if len(partes) > 1:
            cuadros.mkdir(exist_ok=True)
            for archivo in salida.glob('frame_*.png'):
                numero = int(archivo.stem.split('_')[1])
                archivo.replace(cuadros / f'frame_{parte["desde"] + numero:06d}.png')
            salida.rmdir()
    segundos = (datetime.now() - inicio).total_seconds()
    with open(log, 'a', encoding='utf-8') as handle:
        handle.write(f'\n# fin {datetime.now().isoformat(timespec="seconds")} codigo {codigo} '
                     f'segundos {segundos:.0f}\n')
    hechos = len(list(cuadros.glob('frame_*.png'))) if cuadros.exists() else 0
    if codigo != 0 or hechos != armado['cuadros_capa']:
        raise Parar(f'El render falló o quedó incompleto (código {codigo}, {hechos} de '
                    f'{armado["cuadros_capa"]} cuadros). Ver {log}.')
    fps = eval_fps(armado['fps'])
    print(f'Render en {segundos:.0f} s: {segundos / (hechos / fps):.1f} s por segundo de animación.')
    cambiados = normalizar_cuadros(cuadros)
    if cambiados:
        print(f'{cambiados} cuadros sin transparencia pasados a RGBA (ver normalizar_cuadros).')


def revisar_espacio(parte, fuente):
    """Stops before a part HyperFrames would refuse: its estimate above 90 % of the free space.

    HyperFrames says so only in its log, after starting. Checked before the
    first part (the largest one) and again before each part, because the free
    space changes while the render runs.
    """
    estimado = parte['cuadros'] * fuente['ancho'] * fuente['alto'] * 4
    carpeta_tmp = config.hyperframes_tmp()
    libre = shutil.disk_usage(carpeta_tmp).free
    if estimado > 0.9 * libre:
        raise Parar(f'{parte["proyecto"]} pide {estimado / 1e9:.0f} GB estimados y en {carpeta_tmp} hay '
                    f'{libre / 1e9:.0f} GB libres: HyperFrames no arranca por encima del 90 %. Liberar espacio, '
                    'apuntar "folders.hyperframes_tmp" de config.json a un disco con lugar o volver a correr armar, que '
                    'arma partes más chicas con lo libre de ahora. Después, render --forzar.')


def normalizar_cuadros(cuadros):
    """Leaves every PNG of the layer as 8-bit RGBA. Returns how many were rewritten.

    Chrome writes a frame without any transparent pixel as plain RGB. In the
    showcase of 2026-10-29 that happened on the 19 frames where a transition
    covers the whole picture, and the change of pixel format in the middle of
    the image sequence made ffmpeg rebuild the filter graph: the frame counter
    of setpts started again and the encode stalled at that frame. With every
    frame in the same format the graph is never rebuilt.
    """
    import struct  # noqa: PLC0415
    import cv2  # noqa: PLC0415
    import numpy as np  # noqa: PLC0415
    cambiados = 0
    for archivo in sorted(cuadros.glob('frame_*.png')):
        with open(archivo, 'rb') as handle:
            cabecera = handle.read(26)
        profundidad, tipo_color = struct.unpack('>BB', cabecera[24:26])
        if (profundidad, tipo_color) == (8, 6):
            continue
        imagen = cv2.imread(str(archivo), cv2.IMREAD_UNCHANGED)
        if imagen is None:
            raise Parar(f'No pude leer {archivo}.')
        if imagen.ndim == 2:
            imagen = cv2.cvtColor(imagen, cv2.COLOR_GRAY2BGRA)
        elif imagen.shape[2] == 3:
            imagen = np.dstack([imagen, np.full(imagen.shape[:2], 255, dtype=imagen.dtype)])
        if imagen.dtype != np.uint8:
            imagen = (imagen / 257).astype(np.uint8)
        if not cv2.imwrite(str(archivo), imagen):
            raise Parar(f'No pude reescribir {archivo}.')
        cambiados += 1
    return cambiados


def eval_fps(texto):
    num, den = (int(x) for x in texto.split('/'))
    return num / den


def cmd_progreso(args):
    _base, trabajo = carpeta(args.slug)
    log = trabajo / 'render-capas.log'
    if not log.exists():
        raise Parar('No hay render-capas.log.')
    texto = log.read_text(encoding='utf-8', errors='replace')
    inicio = re.search(r'^# inicio (\S+)', texto, re.MULTILINE)
    fin = re.search(r'^# fin \S+ codigo (-?\d+)', texto, re.MULTILINE)
    porcentajes = re.findall(r'"pct":\s*(\d+)', texto)
    pasados = (datetime.now() - datetime.fromisoformat(inicio.group(1))).total_seconds() if inicio else 0
    if fin:
        print(f'El render terminó con código {fin.group(1)}.')
    else:
        print(f'Render al {porcentajes[-1] if porcentajes else 0}%. Pasaron {int(pasados // 60)} min {int(pasados % 60)} s. '
              f'El log se escribió hace {int(time.time() - log.stat().st_mtime)} s.')


# ---------------------------------------------------------------------------
# componer and verificar
# ---------------------------------------------------------------------------

def encoder(gpu=True):
    """The encoder of this platform, from the editing engine's real test (editar/config.py, encoder_de_video).

    h264_videotoolbox on macOS, h264_nvenc with an NVIDIA card, libx264 when
    neither answers or gpu=False.
    """
    return config.load_editor().config.encoder_de_video(gpu=gpu)


def argumentos_de_video(codificador):
    """The flags of this tool's encodes, in the scale of each encoder (CALIDAD_NVENC, CALIDAD_X264).

    VideoToolbox receives the same quality through the engine's translation
    (editar/config.py, calidad_videotoolbox), not measured on a Mac.
    """
    if codificador == 'h264_nvenc':
        return ['-c:v', 'h264_nvenc', '-preset', PRESET_NVENC, '-tune', 'hq', '-rc', 'vbr', '-cq', str(CALIDAD_NVENC),
                '-b:v', '0', '-spatial-aq', '1', '-profile:v', 'high']
    if codificador == 'h264_videotoolbox':
        return config.load_editor().config.argumentos_videotoolbox(CALIDAD_NVENC)
    return ['-c:v', 'libx264', '-preset', 'slow', '-crf', str(CALIDAD_X264), '-profile:v', 'high']


def cmd_componer(args):
    base, trabajo = carpeta(args.slug)
    fuente = leer_fuente(trabajo)
    armado = leer_armado(trabajo)
    fps_txt = armado['fps']
    num, den = fuente['fps_num'], fuente['fps_den']
    salida = base / f'{args.slug}-animado.mp4'
    if Path(fuente['ruta']).resolve() == salida.resolve():
        raise Parar('La salida sería el mismo archivo que la entrada.')
    if salida.exists() and not args.forzar:
        raise Parar(f'{salida} ya existe. --forzar lo reemplaza (es un render de esta herramienta).')
    cuadros = trabajo / 'capas' / 'cuadros'
    ventanas = armado['ventanas']
    if ventanas and len(list(cuadros.glob('frame_*.png'))) != armado['cuadros_capa']:
        raise Parar('La capa no está renderizada entera: correr render.')
    if ventanas:
        cambiados = normalizar_cuadros(cuadros)
        if cambiados:
            print(f'{cambiados} cuadros de la capa sin transparencia pasados a RGBA antes de componer.')
    entradas = ['-i', fuente['ruta']]
    lineas = []
    cadena = f'[0:v]settb={den}/{num},setpts=N'
    camara_txt = (trabajo / 'camara.txt').read_text(encoding='utf-8').strip()
    if camara_txt:
        cadena += f',{camara_txt}'
    if armado['intervalos_desenfoque']:
        cadena += f",sendcmd=f=desenfoque.cmd,gblur=sigma=0.01:steps=3:enable='{armado['desenfoque_habilitado']}'"
    lineas.append(cadena + '[v0]')
    if ventanas:
        # One input for the whole layer and one overlay. The layer's frame N
        # (its windows back to back) is moved to its frame of the video by a
        # setpts that is piecewise per window, and the overlay is enabled only
        # inside the windows, so outside them the frame is not touched. With
        # one image input and one overlay per window, the encode of
        # 2026-10-29 stalled without an error at the same frame every time.
        entradas += ['-framerate', fps_txt, '-start_number', '1', '-i', 'capas/cuadros/frame_%06d.png']
        mapa = f"N-{ventanas[-1]['local']}+{ventanas[-1]['a']}"
        for v, siguiente in reversed(list(zip(ventanas[:-1], ventanas[1:]))):
            mapa = f"if(lt(N,{siguiente['local']}),N-{v['local']}+{v['a']},{mapa})"
        dentro = '+'.join(f"between(n,{v['a']},{v['b'] - 1})" for v in ventanas)
        lineas.append(f"[1:v]format=rgba,scale=out_color_matrix=bt709:out_range=tv:flags=accurate_rnd+full_chroma_int,"
                      f"format=yuva420p,settb={den}/{num},setpts='{mapa}'[g]")
        lineas.append(f"[v0][g]overlay=format=yuv420:eof_action=pass:repeatlast=0:enable='{dentro}'[v1]")
    final_video = '[v1]' if ventanas else '[v0]'
    sonidos = armado['sonidos']
    audio = fuente['audio']
    mapa_audio = ['-map', '0:a:0', '-c:a', 'copy']
    if sonidos:
        # The effects are laid on one track in Python, at their exact sample,
        # and that track is the only extra audio input. With one ffmpeg input
        # per effect (45 in the showcase of 2026-10-29) the encode stalled
        # without an error at the same frame, so the many-input graph is gone.
        efectos = pista_de_efectos(trabajo, sonidos, audio)
        indice = 2 if ventanas else 1
        entradas += ['-i', efectos.name]
        lineas.append(f'[0:a]aformat=sample_fmts=fltp:channel_layouts=stereo,aresample={audio["frecuencia"]}[a0]')
        lineas.append(f'[{indice}:a]aformat=sample_fmts=fltp:channel_layouts=stereo[ef]')
        lineas.append(f'[a0][ef]amix=inputs=2:normalize=0:duration=first:dropout_transition=0,'
                      f'alimiter=limit={LIMITE_PICO}:attack=5:release=50:level=false:latency=true,'
                      f'apad=whole_len={audio["muestras"]},atrim=end_sample={audio["muestras"]}[aout]')
        mapa_audio = ['-map', '[aout]', '-c:a', 'aac', '-b:a', BITRATE_AUDIO, '-ar', str(audio['frecuencia']),
                      '-ac', str(audio['canales'])]
    lineas.append(f'{final_video}format=yuv420p[vout]')
    grafo = ';\n'.join(lineas)
    (trabajo / 'filtergraph.txt').write_text(grafo, encoding='utf-8')
    codificador = encoder(gpu=not args.cpu)
    video_args = argumentos_de_video(codificador)
    color = []
    for clave, bandera in (('color_range', '-color_range'), ('color_space', '-colorspace'),
                           ('color_transfer', '-color_trc'), ('color_primaries', '-color_primaries')):
        if fuente['color'].get(clave):
            color += [bandera, fuente['color'][clave]]
    parcial = base / f'{args.slug}-animado.parcial.mp4'
    comando = ['ffmpeg', '-y', '-hide_banner', '-loglevel', 'info', '-stats', *entradas, '-/filter_complex', 'filtergraph.txt',
               '-map', '[vout]', *mapa_audio, *video_args, '-pix_fmt', 'yuv420p', *color, '-fps_mode', 'cfr',
               '-r', f'{num}/{den}', '-movflags', '+faststart', str(parcial)]
    log = trabajo / 'componer.log'
    print(f'Componiendo con {codificador}: {len(ventanas)} ventanas, cámara {"sí" if camara_txt else "no"}, '
          f'{len(sonidos)} efectos. Log: {log}', flush=True)
    inicio = datetime.now()
    with open(log, 'w', encoding='utf-8', errors='replace') as handle:
        handle.write(f'# {inicio.isoformat(timespec="seconds")} {" ".join(comando)}\n')
        handle.flush()
        resultado = subprocess.run(comando, cwd=trabajo, stdout=handle, stderr=subprocess.STDOUT)
    if resultado.returncode != 0:
        texto = log.read_text(encoding='utf-8', errors='replace')
        raise Parar(f'ffmpeg falló componiendo (código {resultado.returncode}):\n{texto[-1500:]}')
    parcial.replace(salida)
    print(f'Compuesto en {(datetime.now() - inicio).total_seconds():.0f} s: {salida}')
    verificar(base, trabajo, fuente, armado, salida)


def pista_de_efectos(trabajo, sonidos, audio):
    """animar/efectos.wav: every effect at its sample, as long as the input's audio (float, stereo)."""
    import numpy as np  # noqa: PLC0415
    frecuencia, muestras = audio['frecuencia'], audio['muestras']
    pista = np.zeros((muestras, 2), dtype=np.float32)
    cache = {}
    for s in sonidos:
        if s['archivo'] not in cache:
            resultado = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(trabajo / 'sfx' / s['archivo']),
                                        '-f', 'f32le', '-ac', '2', '-ar', str(frecuencia), '-'], capture_output=True)
            if resultado.returncode != 0:
                raise Parar(f'No pude leer el efecto {s["archivo"]}.')
            cache[s['archivo']] = np.frombuffer(resultado.stdout, dtype=np.float32).reshape(-1, 2)
        datos = cache[s['archivo']] * float(s['vol'])
        inicio = int(round(s['t'] * frecuencia))
        largo = max(0, min(len(datos), muestras - inicio))
        pista[inicio:inicio + largo] += datos[:largo]
    destino = trabajo / 'efectos.wav'
    resultado = subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'f32le', '-ar', str(frecuencia), '-ac', '2', '-i', '-',
                                '-c:a', 'pcm_f32le', str(destino)], input=pista.tobytes(), capture_output=True)
    if resultado.returncode != 0:
        raise Parar(f'No pude escribir {destino}: {resultado.stderr.decode("utf-8", "replace")[-300:]}')
    return destino


def pista_mono(ruta, frecuencia):
    """The whole first audio track as mono float samples, decoded from the start."""
    import numpy as np  # noqa: PLC0415
    resultado = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(ruta), '-map', '0:a:0', '-ac', '1',
                                '-ar', str(frecuencia), '-f', 'f32le', '-'], capture_output=True)
    if resultado.returncode != 0:
        raise Parar(f'No pude decodificar el audio de {ruta}.')
    return np.frombuffer(resultado.stdout, dtype=np.float32)


def pcm(ruta, desde, largo, frecuencia):
    import numpy as np  # noqa: PLC0415
    resultado = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{desde:.4f}', '-t', f'{largo:.4f}', '-i', str(ruta),
                                '-map', '0:a:0', '-ac', '1', '-ar', str(frecuencia), '-f', 'f32le', '-'], capture_output=True)
    return np.frombuffer(resultado.stdout, dtype=np.float32)


def desfase(a, b, maximo):
    import numpy as np  # noqa: PLC0415
    largo = min(len(a), len(b))
    a = a[:largo].astype(np.float64)
    b = b[:largo].astype(np.float64)
    n = 1 << (2 * largo - 1).bit_length()
    cruzada = np.fft.irfft(np.fft.rfft(b, n) * np.conj(np.fft.rfft(a, n)), n)
    ventana = np.concatenate([cruzada[-maximo:], cruzada[:maximo + 1]])
    atraso = int(np.argmax(ventana)) - maximo
    energia = math.sqrt(float(np.dot(a, a)) * float(np.dot(b, b))) or 1.0
    return atraso, float(ventana[atraso + maximo]) / energia


def cuadro_y(ruta, n, fps, ancho, alto):
    """The luma of frame n of a video, decoded by an accurate seek half a frame before."""
    import numpy as np  # noqa: PLC0415
    resultado = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{max(0.0, (n - 0.5) / fps):.6f}', '-i', str(ruta),
                                '-frames:v', '1', '-f', 'rawvideo', '-pix_fmt', 'gray', '-'], capture_output=True)
    datos = np.frombuffer(resultado.stdout, dtype=np.uint8)
    if len(datos) != ancho * alto:
        raise Parar(f'No pude leer el cuadro {n} de {ruta}.')
    return datos.reshape(alto, ancho).astype(np.float64)


def psnr(a, b):
    import numpy as np  # noqa: PLC0415
    mse = float(np.mean((a - b) ** 2))
    return 99.0 if mse == 0 else 10 * math.log10(255 * 255 / mse)


def verificar(base, trabajo, fuente, armado, salida):
    import numpy as np  # noqa: PLC0415
    import cv2  # noqa: PLC0415
    fps = fuente['fps_num'] / fuente['fps_den']
    W, H = fuente['ancho'], fuente['alto']
    out = sondear(salida)
    lineas, fallas = [], []

    def chequeo(ok, texto):
        lineas.append(f'  {"ok   " if ok else "FALLA"} {texto}')
        if not ok:
            fallas.append(texto)

    chequeo(out['cuadros'] == fuente['cuadros'], f'cuadros: {out["cuadros"]} (entrada {fuente["cuadros"]})')
    chequeo((out['ancho'], out['alto'], out['fps_num'], out['fps_den']) == (W, H, fuente['fps_num'], fuente['fps_den']),
            f'formato: {out["ancho"]}x{out["alto"]} a {out["fps_num"]}/{out["fps_den"]}')
    chequeo(abs(out['duracion_video'] - fuente['duracion_video']) < 0.5 / fps,
            f'duración del video: {out["duracion_video"]:.4f} s (entrada {fuente["duracion_video"]:.4f} s)')
    ain, aout = fuente['audio'], out.get('audio') or {}
    lineas.append(f'  dato  duración del audio que declara el contenedor: {aout.get("duracion", 0):.4f} s '
                  f'(entrada {ain["duracion"]:.4f} s); lo que cuenta son las muestras decodificadas, abajo')
    # Audio: the whole tracks, decoded without seeking (a seek into the
    # re-encoded AAC lands a few milliseconds off and measures the seek, not
    # the file: +239 samples on 2026-10-29 where the full decode gave 0).
    frecuencia = ain['frecuencia']
    voz_in = pista_mono(fuente['ruta'], frecuencia)
    voz_out = pista_mono(salida, frecuencia)
    chequeo(len(voz_in) == len(voz_out), f'muestras de audio: {len(voz_out)} (entrada {len(voz_in)})')
    bordes = sorted({v['a'] / fps for v in armado['ventanas']} | {v['b'] / fps for v in armado['ventanas']})
    peores = []
    for borde in bordes:
        i0 = max(0, int((borde - 1.0) * frecuencia))
        i1 = min(len(voz_in), len(voz_out), int((borde + 1.0) * frecuencia))
        if i1 - i0 < frecuencia // 2:
            continue
        atraso, corr = desfase(voz_in[i0:i1], voz_out[i0:i1], frecuencia // 50)
        peores.append((abs(atraso), atraso, corr, borde))
    if peores:
        peor = max(peores)
        chequeo(peor[0] == 0, f'sincronía del audio en {len(peores)} bordes de ventana (2 s alrededor de cada uno): '
                f'peor {peor[1]:+d} muestras en {peor[3]:.2f} s, correlación mínima {min(p[2] for p in peores):.3f}')
    # Frames: outside every window and camera move the image is the input, one encode later.
    quietos = []
    activos = [(v['a'], v['b']) for v in armado['ventanas']]
    activos += [(int(a * fps) - 1, int(b * fps) + 2) for a, b in armado['intervalos_camara'] + armado['intervalos_desenfoque']]

    def libre(n):
        return all(not (a <= n < b) for a, b in activos)

    candidatos = [n for n in range(5, fuente['cuadros'] - 5, max(1, fuente['cuadros'] // 40)) if libre(n)]
    for v in armado['ventanas']:
        for n in (v['a'] - 1, v['b']):
            if 0 <= n < fuente['cuadros'] and libre(n):
                candidatos.append(n)
    valores, alineados = [], 0
    for n in sorted(set(candidatos)):
        o = cuadro_y(salida, n, fps, W, H)
        mejor = max((psnr(o, cuadro_y(fuente['ruta'], n + d, fps, W, H)), d) for d in (-1, 0, 1)
                    if 0 <= n + d < fuente['cuadros'])
        valores.append(psnr(o, cuadro_y(fuente['ruta'], n, fps, W, H)))
        alineados += mejor[1] == 0
    if valores:
        chequeo(min(valores) >= 40 and alineados == len(valores),
                f'cuadros sin animación ({len(valores)}, incluidos los bordes de cada ventana): PSNR mínimo '
                f'{min(valores):.1f} dB, medio {np.mean(valores):.1f} dB; alineados al mismo cuadro de la entrada: '
                f'{alineados} de {len(valores)}')
    # Graphics at the right frame. Where the camera is still and the layer
    # changes a lot from one frame to the next, the output frame is rebuilt
    # as input + layer frame j (the same bt709 conversion and alpha blend the
    # overlay does) and compared with j-1, j and j+1 on the pixels that change:
    # j has to win. A layer shifted by one frame would make j-1 or j+1 win.
    def luma_y_alfa(png):
        imagen = cv2.imread(str(png), cv2.IMREAD_UNCHANGED).astype(np.float64)
        b, g, r, a = imagen[:, :, 0], imagen[:, :, 1], imagen[:, :, 2], imagen[:, :, 3] / 255.0
        return 16 + 219 * (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255.0, a

    quieto = [(int(a * fps) - 2, int(b * fps) + 2) for a, b in armado['intervalos_camara'] + armado['intervalos_desenfoque']]
    pruebas, margenes = [], []
    carpeta_capa = trabajo / 'capas' / 'cuadros'
    for v in armado['ventanas']:
        candidatos = []
        for j in range(2, v['b'] - v['a'] - 2, 6):
            n = v['a'] + j
            if any(a <= n <= b for a, b in quieto):
                continue
            k = v['local'] + j + 1
            antes = cv2.imread(str(carpeta_capa / f'frame_{k - 1:06d}.png'), cv2.IMREAD_UNCHANGED)
            ahora = cv2.imread(str(carpeta_capa / f'frame_{k:06d}.png'), cv2.IMREAD_UNCHANGED)
            # A full-screen fade (a mesh coming in) is translucent over most of the
            # frame: there the test measures the alpha blend, not the timing, and
            # the next frame can win by a few dB with no shift. Measured on
            # 2026-10-29 on the intro's thesis: frames with the mesh opaque all
            # picked their own layer frame.
            if float(((ahora[:, :, 3] > 5) & (ahora[:, :, 3] < 250)).mean()) > 0.5:
                continue
            cambio = int((np.abs(ahora.astype(np.int16) - antes.astype(np.int16)).max(axis=2) > 24).sum())
            candidatos.append((cambio, n, k))
        for cambio, n, k in sorted(candidatos, reverse=True)[:3]:
            if cambio < 20000:
                continue
            fuente_y = cuadro_y(fuente['ruta'], n, fps, W, H)
            salida_y = cuadro_y(salida, n, fps, W, H)
            capas = {d: luma_y_alfa(carpeta_capa / f'frame_{k + d:06d}.png') for d in (-1, 0, 1)}
            esperados = {d: fuente_y * (1 - al) + y * al for d, (y, al) in capas.items()}
            zona = (np.abs(esperados[-1] - esperados[0]) > 4) | (np.abs(esperados[1] - esperados[0]) > 4)
            if zona.sum() < 5000:
                continue
            puntos = {d: psnr(salida_y[zona], esperados[d][zona]) for d in (-1, 0, 1)}
            gana = max(puntos, key=puntos.get)
            pruebas.append((gana, n, puntos))
            margenes.append(puntos[0] - max(puntos[-1], puntos[1]))
    if pruebas:
        # A neighbor within 0.1 dB of j is a tie: that layer frame did not change
        # there, so the test cannot tell; it is counted apart, not as a pass.
        empates = [n for _g, n, p in pruebas if max(p[-1], p[1]) >= p[0] - 0.1 and max(p[-1], p[1]) <= p[0] + 0.1]
        malas = [n for _g, n, p in pruebas if max(p[-1], p[1]) > p[0] + 0.1]
        claras = [p[0] - max(p[-1], p[1]) for _g, n, p in pruebas if n not in empates and n not in malas]
        chequeo(not malas and bool(claras),
                f'gráficos en su cuadro: {len(claras)} de {len(pruebas)} cuadros de mucho movimiento se parecen más a la '
                f'entrada con la capa de ese cuadro que con la del anterior y la del siguiente (margen '
                f'{min(claras) if claras else 0:.1f} a {max(claras) if claras else 0:.1f} dB); {len(empates)} empate(s) '
                f'con un vecino idéntico, que no deciden; {len(malas)} con un vecino mejor'
                + (f' (cuadro {", ".join(str(m) for m in malas)})' if malas else ''))
    # The face is never under a graphic: the layer's alpha inside the face box
    # (where the camera puts it), every third frame of the windows. Full-screen
    # moments cover it on purpose and are counted apart: a screen, a
    # transition, the thesis in kinetic type and the gradient mesh.
    peor_cara, peor_pantalla = (0.0, -1, ''), (0.0, -1)
    a_proposito = tipos.PANTALLA_COMPLETA
    for n, x0, y0, x1, y1, activos in armado.get('cara_salida') or []:
        v = next((v for v in armado['ventanas'] if v['a'] <= n < v['b']), None)
        if v is None:
            continue
        imagen = cv2.imread(str(trabajo / 'capas' / 'cuadros' / f'frame_{v["local"] + n - v["a"] + 1:06d}.png'),
                            cv2.IMREAD_UNCHANGED)
        x0, y0 = max(0, int(x0)), max(0, int(y0))
        recorte = imagen[y0:max(y0 + 1, int(y1)), x0:max(x0 + 1, int(x1)), 3]
        cubierto = float((recorte > 64).mean()) if recorte.size else 0.0
        if a_proposito & set(activos):
            peor_pantalla = max(peor_pantalla, (cubierto, n))
        else:
            peor_cara = max(peor_cara, (cubierto, n, ', '.join(activos)))
    if armado.get('cara_salida'):
        chequeo(peor_cara[0] <= 0.02,
                f'la cara bajo un gráfico: como máximo el {peor_cara[0] * 100:.1f} % de la cara'
                + (f' (cuadro {peor_cara[1]}, con {peor_cara[2]})' if peor_cara[1] >= 0 else '')
                + f'; en las pantallas completas, a propósito, hasta el {peor_pantalla[0] * 100:.0f} %')
    # Stills to look at: around each window edge and in the middle.
    destino = trabajo / 'verificacion'
    if destino.exists():
        shutil.rmtree(destino)
    destino.mkdir()
    for i, v in enumerate(armado['ventanas']):
        for etiqueta, n in (('antes', v['a'] - 1), ('primero', v['a']), ('medio', (v['a'] + v['b']) // 2),
                            ('ultimo', v['b'] - 1), ('despues', v['b'])):
            if 0 <= n < fuente['cuadros']:
                correr(['ffmpeg', '-v', 'error', '-y', '-ss', f'{max(0.0, (n - 0.5) / fps):.6f}', '-i', str(salida),
                        '-frames:v', '1', '-vf', 'scale=1280:-2', '-q:v', '3',
                        str(destino / f'v{i + 1:02d}-{etiqueta}-{n}.jpg')])
    medido = trabajo / 'verificacion.txt'
    print('\n== VERIFICACIÓN ==')
    print('\n'.join(lineas))
    medido.write_text('\n'.join(lineas) + '\n', encoding='utf-8')
    print(f'Cuadros para mirar con Read: {destino}')
    if fallas:
        raise Parar('La verificación no pasó: el archivo queda, pero no se da por bueno.')


def cmd_verificar(args):
    base, trabajo = carpeta(args.slug)
    fuente = leer_fuente(trabajo)
    armado = leer_armado(trabajo)
    salida = base / f'{args.slug}-animado.mp4'
    if not salida.exists():
        raise Parar(f'Falta {salida}: correr componer.')
    verificar(base, trabajo, fuente, armado, salida)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description='Cámara y motion graphics sobre un video terminado.')
    sub = parser.add_subparsers(dest='comando', required=True)

    def con_slug(nombre, ayuda):
        c = sub.add_parser(nombre, help=ayuda)
        c.add_argument('--slug', required=True, help='carpeta de trabajo en workspace/editar/')
        return c

    c = con_slug('acelerar', 'acelera una vez la base para animar (una presentación)')
    c.add_argument('--video', help='la base a acelerar (default: <slug>-base-animar.mp4 de la carpeta de trabajo)')
    c.add_argument('--velocidad', type=float, help='default: VELOCIDAD_INTRO de editar/config.py')
    c.add_argument('--forzar', action='store_true', help='reemplaza una salida anterior de esta herramienta')
    c.add_argument('--cpu', action='store_true', help='codifica con libx264 aunque haya placa')
    c = con_slug('preparar', 'sondea, transcribe y ubica a la persona')
    c.add_argument('--video', required=True)
    c.add_argument('--modelo', help='modelo de Whisper (default: el de transcribir.py)')
    c.add_argument('--vocabulario', default=VOCABULARIO)
    c.add_argument('--transcribir', action='store_true', help='vuelve a transcribir aunque ya esté')
    c = con_slug('palabras', 'las palabras con su tiempo')
    c.add_argument('--desde', type=float, default=0.0)
    c.add_argument('--hasta', type=float, default=1e9)
    c.add_argument('--detalle', action='store_true', help='una palabra por línea, con inicio y fin')
    c = con_slug('fotograma', 'cuadros del video para medir zonas')
    c.add_argument('--en', type=float, nargs='+', required=True)
    c.add_argument('--zona', type=int, nargs=4, metavar=('X', 'Y', 'ANCHO', 'ALTO'))
    sub.add_parser('catalogo', help='los tipos y los movimientos')
    for nombre in ('validar', 'armar'):
        c = con_slug(nombre, 'valida el plan' if nombre == 'validar' else 'escribe las composiciones')
        c.add_argument('--plan')
        if nombre == 'armar':
            c.add_argument('--sin-fondo', action='store_true',
                           help='no codifica el fondo de la vista previa (para armar y pasar lint sin usar la placa)')
    con_slug('lint', 'lint de HyperFrames')
    c = con_slug('snapshot', 'hojas de contacto de la vista previa')
    c.add_argument('--at')
    c.add_argument('--capturas', default='snaps')
    c = con_slug('render', 'render de la capa transparente')
    c.add_argument('--forzar', action='store_true')
    c.add_argument('--workers', type=int, default=4)
    con_slug('progreso', 'avance del render')
    c = con_slug('componer', 'la codificación final')
    c.add_argument('--forzar', action='store_true')
    c.add_argument('--cpu', action='store_true')
    con_slug('verificar', 'mediciones sobre la salida')
    args = parser.parse_args()
    comandos = {'acelerar': cmd_acelerar, 'preparar': cmd_preparar, 'palabras': cmd_palabras, 'fotograma': cmd_fotograma, 'catalogo': cmd_catalogo,
                'validar': cmd_validar, 'armar': cmd_armar, 'lint': cmd_lint, 'snapshot': cmd_snapshot,
                'render': cmd_render, 'progreso': cmd_progreso, 'componer': cmd_componer, 'verificar': cmd_verificar}
    try:
        comandos[args.comando](args)
    except (Parar, config.ConfigError, tiempos.PlanError) as problema:
        print(problema, file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
