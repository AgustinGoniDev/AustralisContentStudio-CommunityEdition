#!/usr/bin/env python3
"""
The vertical reel of editar-reel-low, editar-reel-mid and editar-reel-full.

A native Instagram reel is recorded with OBS in vertical (1080x1920). The
camera comes as a 4:5 image between black bars; a scene with the screen above
and the camera below fills the whole frame. The three levels cut it with the
same engine as the YouTube levels (editar.py, with "refinar"), clean and level
its audio with ensamblar.py, subtitle it with subs.py (the 9:16 layout) and, in
mid and full, draw the motion graphics with mg_reel.py. This tool only adds
what is particular to the reel, and imports the rest instead of copying it
(one engine per job):

  fuente     the recording turned into the source of the cut: 1080x1920 at 30
             fps, the camera filling the frame (one crop, one lanczos resample,
             centred on the face), optionally sped up; face and chin measured
  ensamblar  ensamblar.py at the reel's size and loudness: the subtitles in
             the same encode (low), or the base for the graphics (mid, full)
  encuadrar  the zooms of encuadre.json, [second, zoom] on the edited timeline,
             anchored to the top of the frame and centred on the face (mid,
             full), plus the frozen tail where the closing card goes
  armar, lint, snapshot, render
             mg_reel.py on the fixed paths of the work folder
  terminar   the render levelled again (HyperFrames mixes the sound effects and
             moves the level), its sync measured, and the subtitles burned with
             subs.py quemar
  nivelar    terminar without the subtitles: the render checked against its
             clip and its sound levelled, for a clip whose subtitles montar.py
             already burned (the clips' dopamine edit, clips/edicion.py)
  temas      the tracks of MUSICA_DIR, with what its musica.json says of each
  musica     the finished reel with a music bed under the voice (dopaminica/
             musica.py), levelled again and checked; the same step for the three
             levels, after ensamblar (low) or terminar (mid, full)
  entregar   the copy into the reel's folder, never over another file; in panel
             mode (--variante), into the variant's folder, with the result of
             the edit written in its variante.json
  fallo      panel mode: the variant marked as failed, with the reason
  receta     the recipe of a body (receta.py, issue #98): `preparar` chooses the
             pilot, analyses the body at 1.0x and opens the recipe; `palabras`,
             `ubicar` and `texto` help the body edit write it in seconds of the
             takes; `validar` and `cerrar` check it and close a version; `copiar`
             gives a variant that did not come out alone its own copy (#99)
  variante   one variant of a body rendered from its recipe, stage by stage,
             each stage run only when what it reads changed: the preview of the
             body edit, or the delivery (--entregar) from a closed version. A
             delivery with nothing new exits 3 («sin cambios») and writes nothing;
             one the recipe cannot render alone exits 4 and writes why in the
             variant's state (receta_fallo), for its edit with Claude (#99)

THE REEL FORMAT comes from the vertical pieces already in production, not from
a new measurement:
  - 1080x1920 at 30 fps: montar.py (ANCHO, ALTO, FPS), the clips of
    armar-clips and the trailer of armar-trailer-yt approved on 2026-10-29.
  - -14 LUFS integrated and -1.5 dBTP: montar.py, loudnorm=I=-14:TP=-1.5.
    Here with ensamblar.py's two-pass linear loudnorm and its limiter instead
    of montar's single dynamic pass.
  - The zoom up to 1.3, the frozen tail of 1.6 s, the full-bleed crop anchored
    to the top of the camera image, the face box and the chin: trailer.py
    (ZOOM_MAXIMO, COLA, cortar, escena_de).
The size and the loudness reach the editing engine through the overrides
editar/config.py already reads (EDITAR_RESOLUCION_ENTREGA, EDITAR_LUFS,
EDITAR_TRUE_PEAK). They are set here, before anything loads that config, and
passed on to the commands this tool runs, so the YouTube defaults never change.

THE SPEED of editar-reel-full (1.1x, the trailer's) is applied in `fuente`,
before the cut: everything after it (the silences, the words, the subtitles,
the anchors of the graphics) already lives on the fast timeline, and nothing
has to be retimed. The trailer speeds up after cutting (montar.py); the result
is the same speech at the same speed.

THE SELLO of a batch variant (sello.py, decision 52) is applied in `fuente`
too, in the same encode: its speed, its colour (saturation and a slight warm
or cool shift, after the resample) and its base zoom, a smaller crop towards
the face that keeps the chin where it was, so the subtitle rule still holds.
In panel mode `fuente --variante <variante.json>` reads the speed and the sello
from the variant's state, so nobody copies them by hand; `entregar --variante`
refuses a reel whose source does not carry them (sello.no_aplicado). A full
frame scene ("completa") takes the base zoom here, where it is a crop of the
recording; `encuadrar` still refuses its zooms there.

THE LEVEL AFTER THE GRAPHICS. HyperFrames mixes the clip with the sound
effects and does not keep its level: on 2026-11-06 the mid test came out of
the render at -14.2 LUFS with the peak at -1.2 dBTP, and the full test, with 27
effects, at -16.5 LUFS. `terminar` levels it again with the same two passes
before the subtitles are burned, and `subs.py quemar` checks the result.

THE MUSIC (decision 53). Commercial songs cannot go into a reel published by
the API: Instagram's library is for personal use and is added in the app, and
Rights Manager mutes or blocks a match. The tracks come from a library whose
licence covers a business's own channels, downloaded by the person into
MUSICA_DIR. `musica` mixes one of them under the whole reel at the end of the
edit, when the image, the subtitles and the sound effects are final: the
music is not sped up with the variant, the cut does not see it, and the video
is copied, so the sync and the frames do not change. The bed is musica.bus of
the dopamínica (a fixed distance under the voice, 18 LU, no ducking, a slow
level curve, looped if short) with the reel's fade in, drops in the
full-screen moments and fade out under the closing card (musica.plan_de_cama).
The mixed sound is levelled again with the same two passes, and the
loudness, the true peak, the frames and the sync are checked as in terminar.
In panel mode the track is the variant's (`ajustes.musica`, chosen by the
panel) and `entregar --variante` refuses a reel that does not carry it, or one
that carries music the variant does not ask for (sello.musica_no_aplicada).
Without a track the step changes nothing and says so.

`fuente` takes the first audio track of the recording: the vertical
recordings of OBS on this machine carry one.

Everything lands in workspace/editar/<slug>/, next to the cut. The only
write outside it is `entregar`, into workspace/instagram/<date>-<slug>/,
which never replaces a file.

PANEL MODE. The local worker runs the three levels unattended on the variants
of a reel batch, whose sources variantes.py builds (armar-variantes-reel). The
skills carry the contract (editar-reel-low, "Modo panel"): no question is asked,
each one has a written default, and what the edit decided is recorded for the
Revision screen of the panel. This tool takes part in it through `--variante
<variante.json>`: `entregar` copies the reel into the variant's folder as
reel-<level>-vN.mp4 (a redo adds a version, never replaces one) and writes the
result in the variant's state, with the hash of the reel and what the work
folder says was decided (cortes.json and cortes-aplicados.txt, encuadre.json,
mg/plan.json and the decisiones.json Claude writes, which `entregar` requires:
it refuses a work folder without it, without a decision in it, or with the one
of the edit before); `fallo` writes the reason when the edit could not be
delivered. Neither one publishes, approves or touches the panel's piece.

Usage, from the repository root:
  python tools/reel/reel.py fuente    --slug S --video V [--desde 12.5 --hasta 70] [--velocidad 1.1]
                                                      [--saturacion 1.05 --temperatura 6100 --zoom 1.04]
  python tools/reel/reel.py fuente    --slug S --variante <variante.json>
  python tools/reel/reel.py ensamblar --slug S --subtitulos
  python tools/reel/reel.py ensamblar --slug S --base-animar
  python tools/reel/reel.py encuadrar --slug S
  python tools/reel/reel.py armar     --slug S
  python tools/reel/reel.py lint      --slug S
  python tools/reel/reel.py snapshot  --slug S [--at 1.2,3.4]
  python tools/reel/reel.py render    --slug S
  python tools/reel/reel.py terminar  --slug S --video <S>-mg-v1.mp4
  python tools/reel/reel.py nivelar   --slug S --video <render.mp4> [--referencia <clip.mp4>]
  python tools/reel/reel.py temas
  python tools/reel/reel.py musica    --slug S --video <final.mp4> --tema <file in MUSICA_DIR> [--inicio 4.5]
  python tools/reel/reel.py musica    --slug S --video <final.mp4> --variante <variante.json>
  python tools/reel/reel.py entregar  --slug S --video <final.mp4> --nivel low --reel <folder>
  python tools/reel/reel.py entregar  --slug S --video <final.mp4> --nivel low --variante <variante.json>
  python tools/reel/reel.py fallo     --slug S --variante <variante.json> --motivo "..."
  python tools/reel/reel.py receta preparar --variante <variante.json> [--tope-s 60] [--nota "<arreglo>"]
  python tools/reel/reel.py receta palabras --receta <receta.json> --desde 40 --hasta 60 [--gancho A]
  python tools/reel/reel.py receta ubicar   --variante <variante.json> --segundo 12.3
  python tools/reel/reel.py receta texto    --variante <variante.json> --receta <receta.json>
  python tools/reel/reel.py receta validar  --receta <receta.json>
  python tools/reel/reel.py receta cerrar   --receta <receta.json>
  python tools/reel/reel.py receta copiar   --variante <variante.json> [--receta <historial/x.json>] [--rehacer]
  python tools/reel/reel.py variante --variante <variante.json> --receta <receta> [--hasta corte]
                                                     [--entregar] [--forzar]
"""

import argparse
import copy
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, 'reconfigure'):
        _stream.reconfigure(encoding='utf-8')

LUFS = -14.0
"""Integrated loudness of a reel: montar.py's loudnorm=I=-14, the level of the clips and the trailer."""
TRUE_PEAK = -1.5
"""True peak ceiling of a reel: montar.py's loudnorm TP=-1.5."""

MARGEN_LIMITADOR = 1.5
"""dB the engine's limiter leaves under the true-peak ceiling in a reel, 0.5 more than YouTube's
(EDITAR_MARGEN_LIMITADOR, editar/config.py). On 2026-11-12, 2A·T of lote 2 came out of
`ensamblar` at -1.4 dBTP against the reel's -1.5 with the engine's 1.0, and passed with 1.5.
A reel is short and loud for its length: the voice reaches the ceiling more often than in a
long video. Set only when the environment does not set it already."""

# Before anything loads editar/config.py: the engine reads these once, at import.
os.environ['EDITAR_RESOLUCION_ENTREGA'] = '1080x1920'
os.environ['EDITAR_LUFS'] = f'{LUFS:g}'
os.environ['EDITAR_TRUE_PEAK'] = f'{TRUE_PEAK:g}'
os.environ.setdefault('EDITAR_MARGEN_LIMITADOR', f'{MARGEN_LIMITADOR:g}')

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
sys.path.insert(0, str(TOOLS))
import studio_config  # noqa: E402  the root and workspace/ of the studio

RAIZ = studio_config.ROOT
INSTAGRAM = studio_config.WORKSPACE / 'instagram'
ENSAMBLAR = TOOLS / 'editar' / 'ensamblar.py'
SUBS = TOOLS / 'subs' / 'subs.py'
MG_REEL = TOOLS / 'motion' / 'mg_reel.py'

sys.path.insert(0, str(TOOLS / 'presentacion'))
import config  # noqa: E402  presentacion/config.py: loads the editing engine by path (load_assembler)

sys.path.insert(0, str(TOOLS / 'trailer'))
import trailer  # noqa: E402  the camera box, the face, the crop and the encode of the trailer

sys.path.insert(0, str(TOOLS / 'clips'))
import montar  # noqa: E402  the size, the frame rate and the colour range of the vertical clips

sys.path.insert(0, str(TOOLS / 'dopaminica'))
import musica  # noqa: E402  dopaminica/musica.py: the music bed, the catalogue of MUSICA_DIR (decision 53)

import variantes  # noqa: E402  reel/variantes.py: the state of a batch variant (panel mode)
import sello  # noqa: E402  reel/sello.py: the sello of a batch variant (decisions 52 and 53)
import receta as recetas  # noqa: E402  reel/receta.py: the recipe of a body (issue #98)
import insertos  # noqa: E402  reel/insertos.py: the video inserts a recipe bakes into the framed clip


def _cargar_subs():
    """subs.py, for its 9:16 layout. Loaded by path: it is a script, not a package."""
    spec = importlib.util.spec_from_file_location('hub_subs', SUBS)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


subs = _cargar_subs()

W, H, FPS = montar.ANCHO, montar.ALTO, montar.FPS
FORMATO_SUBS = '9:16'
CUARTO_DE_CUADRO = 0.25 / FPS
"""Shift before fps=30, as montar.py does: OBS writes times in whole
milliseconds (16, 17, 17 ms at 60 fps) and, without it, the frame that fps
keeps jumps from one side of the rounding to the other (montar.filtro)."""


class Parar(RuntimeError):
    """A problem that ends the command with a message for the person."""


# ---------------------------------------------------------------- helpers

def asm():
    """ensamblar.py of the editing engine, already reading the reel's format."""
    return config.load_assembler()


def carpeta(slug, crear=False):
    return asm().config.carpeta_trabajo(slug, crear=crear)


def rel(ruta):
    """Repository-relative with forward slashes, through a link of a workspace folder too; absolute when outside it
    (a work root set by EDITAR_RAIZ_TRABAJO)."""
    return variantes.ruta_para_json(ruta)


def leer_json(ruta, que):
    if not ruta.exists():
        raise Parar(f'Falta {rel(ruta)} ({que}).')
    return json.loads(ruta.read_text(encoding='utf-8'))


def escribir_json(ruta, datos):
    ruta.write_text(json.dumps(datos, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def linea_de_subtitulos():
    """The top of the subtitle line in the 9:16 layout, in pixels of the frame."""
    capa = subs.FORMATOS[FORMATO_SUBS]
    return capa['centre'] - capa['font_size'] * 1.05 / 2


def correr(comando, **extra):
    return subprocess.run(comando, cwd=RAIZ, **extra)


# ---------------------------------------------------------------- fuente

def conformar_sonido(video):
    """The source's sound made exactly as long as its image, the image copied.

    `atempo` keeps every sample and `fps` rounds the image to whole frames, so a
    sped-up source can end its sound up to half a frame before or after its
    image. When the sound ends first by more than the 17 ms the engine accepts,
    the cut's last segment fails `editar.py render --verify` ("el video y el
    audio quedaron corridos"): 2C·T of lote 2, at 1.16x, ended 17 ms short on
    2026-11-12, and its hand-written script cut the last 0.06 s to deliver. Here
    the sound is padded with silence, or trimmed, to the image's length, and the
    edit sees one timeline from its first frame to its last.
    """
    datos = asm().probar(video)
    largo = datos['cuadros'] * datos['fps_den'] / datos['fps_num']
    diferencia = datos['duracion_audio'] - largo
    if abs(diferencia) < 0.001:
        return
    temporal = video.with_name(video.stem + '.conformado.mp4')
    resultado = subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(video), '-map', '0:v:0', '-map', '0:a:0',
                                '-c:v', 'copy', '-af', f'apad=whole_dur={largo:.6f},atrim=end={largo:.6f}',
                                '-c:a', 'aac', '-b:a', '320k', '-ar', '48000', '-movflags', '+faststart', str(temporal)],
                               capture_output=True, text=True, encoding='utf-8', errors='replace')
    if resultado.returncode != 0:
        temporal.unlink(missing_ok=True)
        raise Parar(f'No pude igualar el sonido de {video.name} con su imagen:\n{resultado.stderr[-800:]}')
    temporal.replace(video)
    quedo = asm().probar(video)['duracion_audio']
    print(f'  el sonido {"terminaba" if diferencia < 0 else "seguía"} {abs(diferencia) * 1000:.0f} ms '
          f'{"antes" if diferencia < 0 else "después"} que la imagen: se igualó a {largo:.3f} s '
          f'(queda en {quedo:.3f} s)')


def pedido_de_fuente(args):
    """(recording, speed, sello) for `fuente`: from the variant's state with --variante, or from the flags.

    The sello is {'numero', 'saturacion', 'temperatura', 'zoom'}; without one, the
    camera's look ({'numero': None} and neutral values)."""
    a_mano = [nombre for nombre in ('velocidad', 'saturacion', 'temperatura', 'zoom') if getattr(args, nombre) is not None]
    if args.variante:
        if a_mano:
            raise Parar(f'Con --variante, la velocidad y el sello salen de su variante.json: sobra --{", --".join(a_mano)}.')
        _, variante = variante_de(args)
        fuente = variante.get('fuente') or {}
        if fuente.get('estado') != 'lista' or not fuente.get('archivo'):
            raise Parar(f'La variante {variante.get("id")} no tiene su fuente armada (variantes.py armar).')
        video = variantes.ruta_desde_json(fuente['archivo'])
        if args.video and Path(args.video).resolve() != video.resolve():
            raise Parar(f'--video {args.video} no es la fuente de la variante ({fuente["archivo"]}).')
        ajustes = variante.get('ajustes') or {}
        velocidad = float(ajustes.get('velocidad') or 1.0)
        try:
            pedido = sello.validar(ajustes.get('sello'))
        except ValueError as error:
            raise Parar(f'variante.json: {error}') from error
        if pedido is None:
            pedido = {'numero': None, **sello.valores()}
        return video, velocidad, pedido
    if not args.video:
        raise Parar('Falta --video (la grabación vertical), o --variante en modo panel.')
    try:
        valores = sello.valores(1.0 if args.saturacion is None else args.saturacion,
                                sello.TEMPERATURA_NEUTRA if args.temperatura is None else args.temperatura,
                                1.0 if args.zoom is None else args.zoom)
    except ValueError as error:
        raise Parar(str(error)) from error
    return Path(args.video), (1.0 if args.velocidad is None else args.velocidad), {'numero': None, **valores}


def cmd_fuente(args):
    video, velocidad, pedido = pedido_de_fuente(args)
    if not video.is_file():
        raise Parar(f'No existe {video}.')
    info = trailer.sondear(video)
    if info['alto'] <= info['ancho']:
        raise Parar(f'{video.name} es {info["ancho"]}x{info["alto"]}: un reel sale de la grabación vertical.')
    if not info['audio']:
        raise Parar(f'{video.name} no tiene audio.')
    desde = args.desde or 0.0
    hasta = args.hasta if args.hasta is not None else info['duracion']
    if not 0 <= desde < hasta <= info['duracion'] + 0.01:
        raise Parar(f'El tramo {desde}-{hasta} s no cae dentro de {video.name} (0-{info["duracion"]:.2f} s).')
    if not 1.0 <= velocidad <= 1.3:
        raise Parar(f'Velocidad {velocidad}: va entre 1.0 y 1.3.')
    trabajo = carpeta(args.slug, crear=True)
    salida = trabajo / f'{args.slug}-fuente.mp4'
    if salida.exists() and not args.rehacer:
        raise Parar(f'{rel(salida)} ya existe. El análisis del corte apunta a ese archivo: --rehacer lo reemplaza, '
                    'y después hay que volver a correr analyze y todo lo que sigue.')

    print(f'{video.name}: {info["ancho"]}x{info["alto"]}, {info["fps"]:.0f} fps, {info["duracion"]:.1f} s')
    a_mano = None
    if args.imagen:
        x, y, ancho, alto = (int(v) for v in args.imagen.split(','))
        a_mano = {'x': x, 'y': y, 'ancho': ancho, 'alto': alto}
    # The camera box, the face and the 9:16 window: trailer.escena_de, the scene
    # the clips measure too (pantalla.py), over the whole recording.
    medida = trailer.escena_de(video, info, imagen=a_mano)
    imagen, cara, escena, recorte = medida['imagen'], medida['cara'], medida['escena'], medida['recorte']
    if recorte:
        cw, ch, cx, cy = recorte
    else:
        cw, ch, cx, cy = info['ancho'], info['alto'], 0, 0
    if escena == 'camara':
        print(f'  la cámara viene en {imagen["ancho"]}x{imagen["alto"]} entre franjas, en y={imagen["y"]}: '
              f'se recorta {cw}x{ch} en x={cx} y se lleva a {W}x{H}')
    else:
        print(f'  la imagen ocupa el cuadro ({imagen["ancho"]}x{imagen["alto"]}): queda como está, en {W}x{H}')
    tope = linea_de_subtitulos()
    avisos = []
    # The base zoom of the sello: a smaller crop of the same box, towards the face,
    # with the chin where it was. Without the face, or with the chin already under
    # the subtitle line (the screen-and-camera scene), it is not applied.
    zoom = 1.0
    if pedido['zoom'] > 1.0:
        menton_sin_zoom = round((cara[1] - cy) * H / ch) if cara else None
        if cara is None:
            avisos.append(f'el zoom {pedido["zoom"]:g} del sello no se aplica: sin el modelo de cara no se sabe hacia '
                          'dónde acercar ni dónde queda el mentón')
        elif menton_sin_zoom >= tope:
            avisos.append(f'el zoom {pedido["zoom"]:g} del sello no se aplica: el mentón (y={menton_sin_zoom}) ya cae '
                          f'debajo del arranque del subtítulo (y={tope:.0f})')
        else:
            caja = (cw, ch, cx, cy)
            cw, ch, cx, cy = sello.recorte_con_zoom(caja, cara[0], cara[1], pedido['zoom'])
            zoom = round(caja[1] / ch, 4)
            recorte = [cw, ch, cx, cy]
            print(f'  zoom del sello {pedido["zoom"]:g}: se recorta {cw}x{ch} en x={cx}, y={cy} (hacia la cara, '
                  'con el mentón en su lugar)')
    escala_x, escala_y = W / cw, H / ch
    cara_x = round((cara[0] - cx) * escala_x) if cara else W // 2
    menton = round((cara[1] - cy) * escala_y) if cara else None
    if cara:
        print(f'  cara: centro x={cara_x}, mentón y={menton} (en el reel, sin los zooms de encuadrar)')
    else:
        print('  sin el modelo de cara (tools/animar/modelos/): el recorte va al medio y el mentón no se mide')
    color = sello.filtro_color(pedido['saturacion'], pedido['temperatura'])
    if pedido['numero'] is not None or color or zoom != 1.0:
        print(f'  sello{" " + str(pedido["numero"]) if pedido["numero"] is not None else ""}: velocidad {velocidad:g}x, '
              f'saturación {pedido["saturacion"]:g}, temperatura {pedido["temperatura"]} K '
              f'({sello.tono(pedido["temperatura"])}), zoom {zoom:g}')

    rango, _motivo = montar.rango_de(video)
    tiempo = f'PTS/{velocidad:g}+{CUARTO_DE_CUADRO:.6f}/TB' if velocidad != 1.0 \
        else f'PTS+{CUARTO_DE_CUADRO:.6f}/TB'
    imagen_f = f'setpts={tiempo},fps={FPS}'
    if recorte:
        imagen_f += f',crop={cw}:{ch}:{cx}:{cy}'
    imagen_f += f',scale={W}:{H}:flags=lanczos:in_range={rango}:out_range=limited,setsar=1'
    if color:
        imagen_f += f',{color}'
    sonido_f = 'aresample=48000' + (f',atempo={velocidad:g}' if velocidad != 1.0 else '')
    comando = ['ffmpeg', '-v', 'error', '-y', '-ss', f'{desde:.3f}', '-to', f'{hasta:.3f}', '-i', str(video),
               '-filter_complex', f'[0:v:0]{imagen_f}[v];[0:a:0]{sonido_f}[a]',
               '-map', '[v]', '-map', '[a]', '-r', str(FPS)]
    print(f'  codificando {hasta - desde:.1f} s' + (f' a {velocidad:g}x' if velocidad != 1.0 else '')
          + f' -> {rel(salida)}')
    trailer.codificar(comando, salida)
    conformar_sonido(salida)
    resultado = trailer.sondear(salida)

    datos = {
        'fuente': video.resolve().as_posix(), 'desde': round(desde, 3), 'hasta': round(hasta, 3),
        'velocidad': velocidad, 'escena': escena, 'imagen': imagen, 'recorte': recorte,
        'cara_x': cara_x, 'menton_y': menton, 'zooms': [[0, 1.0]],
        'sello': {'numero': pedido['numero'], 'saturacion': pedido['saturacion'],
                  'temperatura': pedido['temperatura'], 'zoom_pedido': pedido['zoom'], 'zoom': zoom},
    }
    previo = trabajo / 'encuadre.json'
    if previo.exists():
        datos['zooms'] = json.loads(previo.read_text(encoding='utf-8')).get('zooms') or datos['zooms']
    escribir_json(previo, datos)
    trailer.hoja(salida, trabajo / 'hoja-fuente.jpg', resultado['duracion'])
    print(f'\n{rel(salida)}: {resultado["ancho"]}x{resultado["alto"]} a {resultado["fps"]:g} fps, '
          f'{resultado["duracion"]:.2f} s')
    print(f'{rel(previo)}: escena "{escena}", las medidas y los zooms')
    print(f'{rel(trabajo / "hoja-fuente.jpg")}: se mira con Read antes de seguir')
    for aviso in avisos:
        print(f'AVISO: {aviso}.')
    if menton is not None and menton >= tope:
        print(f'AVISO: el mentón (y={menton}) cae debajo del arranque del subtítulo (y={tope:.0f}): el subtítulo '
              'taparía la cara. Se mira la hoja y se corrige el encuadre con --imagen antes de seguir.')
    print(f'Siguiente: python tools/editar/editar.py analyze --slug {args.slug} {rel(salida)} '
          '--transcribe all --ruidos --marcas')


# ---------------------------------------------------------------- ensamblar

def cmd_ensamblar(args):
    """ensamblar.py --sin-presentacion --sin-copia, at 1080x1920 and -14 LUFS."""
    comando = [sys.executable, str(ENSAMBLAR), '--slug', args.slug, '--sin-presentacion', '--sin-copia']
    comando.append('--subtitulos' if args.subtitulos else '--base-animar')
    print(f'ensamblar.py con el formato del reel: {W}x{H}, {LUFS:g} LUFS, pico {TRUE_PEAK:g} dBTP\n', flush=True)
    resultado = correr(comando)
    if resultado.returncode != 0:
        raise Parar(f'ensamblar.py terminó con el código {resultado.returncode}: no se sigue.')
    trabajo = carpeta(args.slug)
    if args.subtitulos:
        print(f'\nEl reel con subtítulos, verificado: {rel(trabajo / f"{args.slug}-youtube.mp4")} '
              '(ensamblar.py lo nombra así). Siguiente: entregar.')
    else:
        print(f'\nLa base para los gráficos: {rel(trabajo / f"{args.slug}-base-animar.mp4")}. Siguiente: encuadrar.')


# ---------------------------------------------------------------- encuadrar

def costuras_de(trabajo):
    """(the first frame of each kept tramo after the first, total frames), from subs/palabras.json."""
    palabras = leer_json(trabajo / 'subs' / 'palabras.json', 'correr subs.py palabras')
    if 'corte' not in (palabras.get('fuente') or {}):
        raise Parar('subs/palabras.json se hizo sobre un video entero (--video): los tramos no son los del corte.')
    costuras, total = [], 0
    for tramo in palabras['tramos']:
        if total:
            costuras.append(total)
        total += int(tramo['cuadros'])
    return costuras, total


def corridas(zooms, total, fps):
    """[(first frame, end frame, zoom)] from the [second, zoom] changes of encuadre.json.

    Each second is on the edited timeline and goes to the nearest frame.
    Before the first change the zoom is 1.0.
    """
    cambios = []
    for entrada in zooms or []:
        try:
            segundo, zoom = (float(x) for x in entrada)
        except (TypeError, ValueError) as error:
            raise Parar(f'encuadre.json: cada zoom es [segundo, zoom]; vino {entrada!r}.') from error
        cuadro = round(segundo * fps)
        if not 0 <= cuadro < total:
            raise Parar(f'encuadre.json: el segundo {segundo:g} cae fuera del corte (0-{total / fps:.2f} s).')
        if not 1.0 <= zoom <= trailer.ZOOM_MAXIMO:
            raise Parar(f'encuadre.json: zoom {zoom:g} en {segundo:g} s; va entre 1.0 y {trailer.ZOOM_MAXIMO}.')
        cambios.append((cuadro, zoom))
    cambios.sort()
    if not cambios or cambios[0][0] != 0:
        cambios.insert(0, (0, 1.0))
    for (a, _), (b, _) in zip(cambios, cambios[1:]):
        if a == b:
            raise Parar(f'encuadre.json: dos zooms caen en el mismo cuadro ({a / fps:.2f} s).')
    salida = []
    for k, (cuadro, zoom) in enumerate(cambios):
        fin = cambios[k + 1][0] if k + 1 < len(cambios) else total
        if salida and salida[-1][2] == zoom:
            salida[-1] = (salida[-1][0], fin, zoom)
        else:
            salida.append((cuadro, fin, zoom))
    return salida


def cmd_encuadrar(args):
    trabajo = carpeta(args.slug)
    base = trabajo / f'{args.slug}-base-animar.mp4'
    if not base.exists():
        raise Parar(f'Falta {rel(base)}: correr antes reel.py ensamblar --slug {args.slug} --base-animar.')
    encuadre = leer_json(trabajo / 'encuadre.json', 'correr reel.py fuente')
    salida = trabajo / f'{args.slug}-encuadrado.mp4'
    if salida.exists() and not args.forzar:
        raise Parar(f'{rel(salida)} ya existe. --forzar lo reemplaza (es una salida de esta herramienta).')
    costuras, total = costuras_de(trabajo)
    info = asm().probar(base)
    if total != info['cuadros']:
        raise Parar(f'subs/palabras.json suma {total} cuadros y la base tiene {info["cuadros"]}: las palabras no son '
                    'de este corte. Volver a correr subs.py palabras.')
    if (info['ancho'], info['alto']) != (W, H):
        raise Parar(f'La base es {info["ancho"]}x{info["alto"]} y un reel es {W}x{H}.')
    fps = info['fps_num'] / info['fps_den']
    grupos = corridas(encuadre.get('zooms'), total, fps)
    # The sello's base zoom is already in the source: on top of it the ceiling over the person still holds.
    zoom_sello = float((encuadre.get('sello') or {}).get('zoom') or 1.0)
    de_mas = [z for _, _, z in grupos if z * zoom_sello > trailer.ZOOM_MAXIMO + 1e-9]
    if de_mas:
        raise Parar(f'encuadre.json: el zoom {max(de_mas):g} sobre el {zoom_sello:g} del sello pasa {trailer.ZOOM_MAXIMO} '
                    f'sobre la persona: va hasta {trailer.ZOOM_MAXIMO / zoom_sello:.2f}.')
    if encuadre.get('escena') != 'camara' and any(z != 1.0 for _, _, z in grupos):
        raise Parar('La imagen ocupa el cuadro entero (pantalla y cámara, o una escena sin franjas): un zoom anclado '
                    'arriba cortaría la cámara o la pantalla. En esa escena los zooms quedan en 1.0.')
    menton = encuadre.get('menton_y')
    tope = linea_de_subtitulos()
    cara_x = encuadre.get('cara_x', W // 2)
    print(f'{len(costuras) + 1} tramos del corte, {len(grupos)} encuadres:')
    partes = [f'[0:v]split={len(grupos)}' + ''.join(f'[e{i}]' for i in range(len(grupos)))]
    etiquetas, problemas = [], []
    for i, (cuadro0, cuadro1, zoom) in enumerate(grupos):
        # The crop and the chin of each zoom: trailer.py's, shared with the clips' dopamine edit.
        cw, ch, cx = trailer.encuadre_con_zoom(zoom, cara_x, W, H)
        if cuadro0 == 0:
            donde = 'arranque'
        elif cuadro0 in costuras:
            donde = 'en una costura'
        else:
            donde = 'en el medio de un tramo: un corte de cámara'
        linea = f'  desde {cuadro0 / fps:6.2f} s ({donde}): zoom {zoom:.2f}'
        if menton is not None:
            baja = trailer.menton_con_zoom(menton, zoom)
            linea += f', mentón en y={baja}'
            if baja >= tope:
                problemas.append(f'desde {cuadro0 / fps:.2f} s: con zoom {zoom:.2f} el mentón baja a y={baja} y el '
                                 f'subtítulo arranca en y={tope:.0f}')
        print(linea)
        filtro = f'[e{i}]trim=start_frame={cuadro0}:end_frame={cuadro1},setpts=PTS-STARTPTS'
        if zoom != 1.0:
            filtro += f',crop={cw}:{ch}:{cx}:0,scale={W}:{H}:flags=lanczos,setsar=1'
        partes.append(filtro + f'[c{i}]')
        etiquetas.append(f'[c{i}]')
    if problemas:
        raise Parar('El subtítulo taparía la cara:\n  ' + '\n  '.join(problemas) + '\nSe baja el zoom ahí.')
    cola = args.cola
    partes.append(''.join(etiquetas) + f'concat=n={len(grupos)}:v=1:a=0[vc]')
    partes.append(f'[vc]tpad=stop_mode=clone:stop_duration={cola}[v]' if cola > 0 else '[vc]null[v]')
    partes.append(f'[0:a]apad=pad_dur={cola}[a]' if cola > 0 else '[0:a]anull[a]')
    comando = ['ffmpeg', '-v', 'error', '-y', '-i', str(base), '-filter_complex', ';'.join(partes),
               '-map', '[v]', '-map', '[a]', '-r', f'{info["fps_num"]}/{info["fps_den"]}']
    trailer.codificar(comando, salida)
    hecho = asm().probar(salida)
    esperados = info['cuadros'] + round(cola * fps)
    if hecho['cuadros'] != esperados:
        raise Parar(f'{rel(salida)} tiene {hecho["cuadros"]} cuadros y se esperaban {esperados} '
                    f'({info["cuadros"]} de la base y {cola:g} s de cola).')
    # The tail is where the music fades out when there is no closing card (reel.py musica).
    escribir_json(trabajo / 'encuadre.json', dict(encuadre, cola=round(cola, 3)))
    print(f'\n{rel(salida)}: {hecho["cuadros"]} cuadros, {hecho["duracion_video"]:.2f} s, con {cola:g} s de cola '
          'congelada para la placa final')
    print(f'Siguiente: escribir {rel(trabajo / "mg" / "plan.json")} y correr reel.py armar --slug {args.slug}')


# ---------------------------------------------------------------- mg_reel

def rutas_mg(slug):
    trabajo = carpeta(slug)
    mg = trabajo / 'mg'
    return trabajo, mg / 'plan.json', mg / 'proyecto'


def mg_reel(argumentos):
    resultado = correr([sys.executable, str(MG_REEL)] + argumentos)
    if resultado.returncode != 0:
        raise Parar(f'mg_reel.py terminó con el código {resultado.returncode}.')


def ventanas_completas(plan, proyecto):
    """The --ocultar ranges for subs.py capturar: the windows of the full-screen overlays (impacto)."""
    meta = proyecto / 'meta.json'
    if not meta.exists():
        return []
    ventanas = json.loads(meta.read_text(encoding='utf-8')).get('ventanas') or []
    completas = [o.get('nombre') or o['tipo'] for o in plan.get('overlays', []) if o.get('tipo') == 'impacto']
    salida = []
    for nombre in completas:
        for t0, t1, n in ventanas:
            if n == nombre and (t0, t1) not in salida:
                salida.append((t0, t1))
                break
    return salida


def rangos_para_ocultar(plan, proyecto):
    """The --ocultar of subs.py capturar: each full-screen window with a tenth of a second on each side, or ''."""
    return ','.join(f'{a - 0.1:.2f}-{b + 0.1:.2f}' for a, b in ventanas_completas(plan, proyecto))


def cmd_armar(args):
    trabajo, plan, proyecto = rutas_mg(args.slug)
    clip = trabajo / f'{args.slug}-encuadrado.mp4'
    palabras = trabajo / 'subs' / 'palabras-corregidas.json'
    for ruta, paso in ((clip, 'reel.py encuadrar'), (palabras, 'subs.py alinear'), (plan, 'escribir el plan')):
        if not ruta.exists():
            raise Parar(f'Falta {rel(ruta)}: {paso}.')
    mg_reel(['armar', rel(clip), rel(palabras), rel(plan), rel(proyecto)])
    texto = rangos_para_ocultar(json.loads(plan.read_text(encoding='utf-8')), proyecto)
    if texto:
        print(f'\nPantallas completas, sin subtítulos: subs.py capturar --slug {args.slug} --formato {FORMATO_SUBS} '
              f'--ocultar {texto}')


def cmd_lint(args):
    mg_reel(['lint', rel(rutas_mg(args.slug)[2])])


def cmd_snapshot(args):
    extra = ['--at', args.at] if args.at else []
    mg_reel(['snapshot', rel(rutas_mg(args.slug)[2])] + extra)


def cmd_render(args):
    trabajo, _, proyecto = rutas_mg(args.slug)
    versiones = [int(m.group(1)) for p in trabajo.glob(f'{args.slug}-mg-v*.mp4')
                 if (m := re.fullmatch(re.escape(args.slug) + r'-mg-v(\d+)\.mp4', p.name))]
    salida = trabajo / f'{args.slug}-mg-v{max(versiones, default=0) + 1}.mp4'
    mg_reel(['render', rel(proyecto), rel(salida)])


# ---------------------------------------------------------------- terminar

def sincronia(referencia, render, duracion):
    """(offset in ms, correlation) of the render's sound against the clip it was drawn on.

    ensamblar.desfase_contra, shared with dopaminica.py (one engine per job)."""
    return asm().desfase_contra(referencia, render, duracion)


def nivelar(video, destino):
    """The sound of `video` levelled to the reel's loudness, the image copied. Returns (I, TP) measured before.

    ensamblar.nivelar_archivo, shared with dopaminica.py (one engine per job).
    It levels to the engine's LUFS_OBJETIVO, which is LUFS here: this module
    sets EDITAR_LUFS before the engine loads."""
    return asm().nivelar_archivo(video, destino)


def cmd_terminar(args):
    trabajo = carpeta(args.slug)
    video = Path(args.video)
    if not video.is_absolute():
        video = (RAIZ / video) if (RAIZ / video).exists() else trabajo / video
    if not video.exists():
        raise Parar(f'No existe {video}.')
    clip = trabajo / f'{args.slug}-encuadrado.mp4'
    meta = leer_json(trabajo / 'subs' / 'png' / 'meta.json', f'correr subs.py capturar --formato {FORMATO_SUBS}')
    if meta.get('formato') != FORMATO_SUBS:
        raise Parar(f'Los subtítulos se capturaron en formato {meta.get("formato")}: un reel va con '
                    f'--formato {FORMATO_SUBS}.')
    nivelado = video.with_name(video.stem + '-nivelado.mp4')
    if nivelado.exists() and not args.forzar:
        raise Parar(f'{rel(nivelado)} ya existe. --forzar lo reemplaza (es una salida de esta herramienta).')
    a = asm()
    hecho, original = a.probar(video), a.probar(clip)
    print('== el render ==')
    # mg_reel writes the duration with three decimals (32.667 s for 980
    # frames at 30 fps) and HyperFrames renders the frame that starts
    # inside it: one more frame of the frozen tail. nivelar() pads the sound
    # to it, so image and sound end together. Measured on 2026-11-06.
    de_mas = hecho['cuadros'] - original['cuadros']
    chequeos = [(de_mas in (0, 1),
                 f'cuadros: {hecho["cuadros"]} (el clip encuadrado tiene {original["cuadros"]}'
                 + ('; uno más de la cola, por el redondeo de la duración' if de_mas == 1 else '') + ')'),
                ((hecho['ancho'], hecho['alto']) == (W, H), f'formato: {hecho["ancho"]}x{hecho["alto"]}')]
    desfase, confianza = sincronia(clip, video, original['duracion_video'])
    medio_cuadro = 500 * original['fps_den'] / original['fps_num']
    chequeos.append((confianza >= a.CORRELACION_MINIMA and abs(desfase) <= medio_cuadro,
                     f'sincronía del sonido contra el clip: {desfase:+.1f} ms (correlación {confianza:.2f}; '
                     f'tope ±{medio_cuadro:.1f} ms y {a.CORRELACION_MINIMA} de correlación)'))
    for paso, linea in chequeos:
        print(f'  {"ok   " if paso else "FALLA"} {linea}')
    if not all(paso for paso, _ in chequeos):
        raise Parar('El render no pasó la verificación: no se termina.')
    print(f'\nNivelando el sonido a {LUFS:g} LUFS -> {rel(nivelado)}')
    # With the codec margin, as `musica` levels: the burn re-encodes the sound, and on 2026-11-12 1C·T of lote 2 came
    # out of it at -0.8 dBTP against the -1 of its check, from a render measured at -1.9.
    i, tp = nivelar_con_margen(video, nivelado)
    print(f'  el render venía en {i:.1f} LUFS, pico {tp:.1f} dBTP (se nivela con el techo en '
          f'{TRUE_PEAK - MARGEN_DEL_CODEC:g} dBTP, por el AAC)')
    print('\nQuemando los subtítulos (subs.py quemar)...', flush=True)
    comando = [sys.executable, str(SUBS), 'quemar', '--slug', args.slug, '--video', str(nivelado)]
    if args.forzar:
        comando.append('--forzar')
    resultado = correr(comando)
    if resultado.returncode != 0:
        raise Parar(f'subs.py quemar terminó con el código {resultado.returncode}: no se entrega.')
    final = nivelado.with_name(nivelado.stem + '-subs.mp4')
    print(f'\nEl reel terminado: {rel(final)}. Siguiente: musica (con un tema, o sin él) y entregar.')


# ---------------------------------------------------------------- nivelar

CUADROS_DE_MAS = 3
"""Frames a HyperFrames render may carry past the clip it was drawn on: it lasts as long as the longer of the
image and the clip's sound, rounded up (clips/edicion.py, CUADROS_DE_MAS)."""


def cmd_nivelar(args):
    """`terminar` without the subtitles: a render's sound levelled to the reel's loudness, the image copied.

    The clips' dopamine edit uses it (clips/edicion.py, aplicar_dopaminica): montar.py already burned the
    subtitles, and mg_reel's render with sound effects moves the level. With --referencia, the render is first
    checked against the clip it was drawn on (frames, format and sync of the sound), as terminar does.
    """
    trabajo = carpeta(args.slug)
    video = resolver_video(trabajo, args.video)
    salida = trabajo / f'{video.stem}-nivelado.mp4'
    if salida.exists() and not args.forzar:
        raise Parar(f'{rel(salida)} ya existe. --forzar lo reemplaza (es una salida de esta herramienta).')
    a = asm()
    hecho = a.probar(video)
    if args.referencia:
        referencia = resolver_video(trabajo, args.referencia)
        original = a.probar(referencia)
        print('== el render ==')
        de_mas = hecho['cuadros'] - original['cuadros']
        chequeos = [(0 <= de_mas <= CUADROS_DE_MAS,
                     f'cuadros: {hecho["cuadros"]} (el clip tiene {original["cuadros"]}; hasta {CUADROS_DE_MAS} de más)'),
                    ((hecho['ancho'], hecho['alto']) == (W, H), f'formato: {hecho["ancho"]}x{hecho["alto"]}')]
        desfase, confianza = sincronia(referencia, video, original['duracion_video'])
        medio_cuadro = 500 * original['fps_den'] / original['fps_num']
        chequeos.append((confianza >= a.CORRELACION_MINIMA and abs(desfase) <= medio_cuadro,
                         f'sincronía del sonido contra el clip: {desfase:+.1f} ms (correlación {confianza:.2f}; '
                         f'tope ±{medio_cuadro:.1f} ms y {a.CORRELACION_MINIMA} de correlación)'))
        for paso, linea in chequeos:
            print(f'  {"ok   " if paso else "FALLA"} {linea}')
        if not all(paso for paso, _ in chequeos):
            raise Parar('El render no pasó la verificación: no se nivela.')
    print(f'\nNivelando el sonido a {LUFS:g} LUFS -> {rel(salida)}', flush=True)
    i, tp = nivelar(video, salida)
    print(f'  venía en {i:.1f} LUFS, pico {tp:.1f} dBTP')
    final = a.probar(salida)
    integrada, pico = a.sonoridad(salida)
    chequeos = [(final['cuadros'] == hecho['cuadros'], f'cuadros: {final["cuadros"]} (el render tiene {hecho["cuadros"]})'),
                (abs(integrada - LUFS) <= a.config.TOLERANCIA_LUFS,
                 f'sonoridad: {integrada:.1f} LUFS (objetivo {LUFS:g}, ±{a.config.TOLERANCIA_LUFS:g})'),
                (pico <= TRUE_PEAK, f'pico real: {pico:.1f} dBTP (techo {TRUE_PEAK:g})')]
    for paso, linea in chequeos:
        print(f'  {"ok   " if paso else "FALLA"} {linea}')
    if not all(paso for paso, _ in chequeos):
        raise Parar(f'El nivelado no pasó la verificación. Quedó en {rel(salida)}.')
    print(f'\nNivelado: {rel(salida)}. Siguiente: musica (con un tema, o sin él).')


# ---------------------------------------------------------------- musica

MEZCLA = 'mezcla.json'
"""What `musica` mixed, in the work folder: the track, its licence, the measures and
the hash of the reel it left. `entregar --variante` reads it (sello.musica_no_aplicada)."""

MARGEN_DEL_CODEC = 0.5
"""dB under TRUE_PEAK the mix is levelled to, so the AAC encode does not push the true
peak over the ceiling. Without it, on 2026-11-11, 2B·T of lote-01 with Piano
Reflections came out of nivelar at -1.5 dBTP against a -1.5 ceiling: the bed adds a
little to the voice's peaks and the codec a little more. With it the engine's own
limiter (ensamblar.filtro_limitador) takes those peaks down before the linear gain."""


def nivelar_con_margen(video, destino):
    """nivelar() with the engine's true-peak ceiling MARGEN_DEL_CODEC lower, for this call only.

    The engine reads config.TRUE_PEAK_MAXIMO when it levels (filtro_limitador,
    pegar.lineal_posible, pegar.filtro_loudnorm); the check after the mix still holds
    the reel to TRUE_PEAK."""
    c = asm().config
    techo = c.TRUE_PEAK_MAXIMO
    c.TRUE_PEAK_MAXIMO = techo - MARGEN_DEL_CODEC
    try:
        return nivelar(video, destino)
    finally:
        c.TRUE_PEAK_MAXIMO = techo


def carpeta_de_musica(requerida):
    """MUSICA_DIR as a folder, None when it is not set and not required. Fails with instructions."""
    valor, _origen = config.configured_value('MUSICA_DIR')
    if not valor:
        if requerida:
            raise Parar('MUSICA_DIR no está configurada en esta máquina: es la carpeta con los temas que trae la '
                        'persona, de una biblioteca con licencia para los canales del negocio (config.json, "folders").')
        return None
    carpeta = Path(valor)
    if not carpeta.is_dir():
        raise Parar(f'MUSICA_DIR apunta a {carpeta}, que no existe (README.md).')
    return carpeta


def resolver_video(trabajo, texto):
    video = Path(texto)
    if not video.is_absolute():
        video = (RAIZ / video) if (RAIZ / video).exists() else trabajo / video
    if not video.exists():
        raise Parar(f'No existe {video}.')
    return video


def tema_pedido(args):
    """(track or None, why): the variant's with --variante, the --tema of the chat, or none with --sin-musica.

    The track is {'tema', 'biblioteca', 'licencia', 'url', 'inicio'} (sello.MUSICA_CLAVES)."""
    if args.variante:
        if args.tema or args.sin_musica or args.inicio is not None or args.lu_bajo_la_voz is not None:
            raise Parar('Con --variante, el tema sale de su variante.json: sobran --tema, --sin-musica, --inicio y '
                        '--lu-bajo-la-voz.')
        _, variante = variante_de(args)
        try:
            pedido = sello.validar_musica((variante.get('ajustes') or {}).get('musica'))
        except ValueError as error:
            raise Parar(f'variante.json: {error}') from error
        if pedido is None:
            return None, f'la variante {variante.get("id")} no tiene tema elegido (sin MUSICA_DIR al mandar el lote)'
        if pedido is False:
            return None, f'la persona apagó la música de la variante {variante.get("id")}'
        return pedido, f'el tema de la variante {variante.get("id")}'
    if args.sin_musica:
        if args.tema:
            raise Parar('--tema y --sin-musica no van juntos.')
        return None, 'se pidió sin música'
    if not args.tema:
        raise Parar('Falta --tema (un archivo de MUSICA_DIR: reel.py temas los lista), --variante en modo panel o '
                    '--sin-musica.')
    temas, _avisos = musica.catalogo(carpeta_de_musica(requerida=True))
    elegido = next((t for t in temas if t['tema'] == args.tema), None)
    if elegido is None:
        raise Parar(f'"{args.tema}" no es un tema de MUSICA_DIR (reel.py temas los lista).')
    datos = {clave: elegido.get(clave) for clave in sello.MUSICA_CLAVES}
    if args.inicio is not None:
        datos['inicio'] = args.inicio
    try:
        return sello.validar_musica(datos), 'el tema pedido'
    except ValueError as error:
        raise Parar(str(error)) from error


def cola_de(trabajo, slug, duracion):
    """The frozen tail at the end of the reel, in seconds: from encuadre.json, or the reel against its base."""
    encuadre = _json_opcional(trabajo / 'encuadre.json') or {}
    if encuadre.get('cola') is not None:
        return float(encuadre['cola'])
    base = trabajo / f'{slug}-base-animar.mp4'
    if base.exists():
        resto = duracion - asm().probar(base)['duracion_video']
        return resto if resto > 0.5 / FPS else 0.0
    return 0.0


def completas_de(trabajo):
    """The full-screen moments of the edit, (start, end) in seconds: the "impacto" of mg/plan.json (mid, full)."""
    plan = _json_opcional(trabajo / 'mg' / 'plan.json')
    if not plan:
        return []
    return ventanas_completas(plan, trabajo / 'mg' / 'proyecto')


def _ventana(momentaneas, a, b):
    """The momentary loudness values (one every 100 ms, 400 ms windows) centred inside [a, b] seconds."""
    centros = (np.arange(len(momentaneas)) + 1) * 0.1 - 0.2
    return momentaneas[(centros >= a) & (centros <= b)]


def _mediana(valores, piso):
    valores = valores[valores > piso]
    return round(float(np.median(valores)), 1) if len(valores) else None


def medir_cama(voz, cama, plan, temporal):
    """How far under the voice the bed sits, as mixed: over the whole reel and in each full-screen moment.

    Both are measured with the same EBU R128 momentary meter as musica.bus, on the same
    timeline; the voice is the finished reel's sound (in mid and full, with its sound
    effects). The bed is measured where the voice speaks (above -45 LUFS), outside the
    fades. Levelling after the mix is one linear gain for both, so the distance holds."""
    m_voz, m_cama = musica.momentanea(voz, temporal), musica.momentanea(cama, temporal)
    largo = min(len(m_voz), len(m_cama))
    m_voz, m_cama = m_voz[:largo], m_cama[:largo]
    centros = (np.arange(largo) + 1) * 0.1 - 0.2
    cuerpo = (m_voz > -45) & (centros >= plan['fundido_entrada'][1] + 0.4) & (centros <= plan['fundido_salida'][0] - 0.4)
    for a, b in plan['caidas']:
        cuerpo &= ~((centros >= a - musica.RAMPA_CAIDA) & (centros <= b + musica.RAMPA_CAIDA))
    voz_lufs = _mediana(m_voz, -45)
    cama_lufs = _mediana(m_cama[cuerpo], -70)
    momentos = []
    for a, b in plan['caidas']:
        en_voz, en_cama = _ventana(m_voz, a + 0.2, b), _ventana(m_cama, a + 0.2, b)
        momentos.append({'desde': a, 'hasta': b, 'voz': _mediana(en_voz, -45), 'cama': _mediana(en_cama, -70),
                         'cama_maxima': round(float(en_cama.max()), 1) if len(en_cama) else None})
    return {'voz_lufs': voz_lufs, 'cama_lufs': cama_lufs,
            'distancia': round(voz_lufs - cama_lufs, 1) if voz_lufs is not None and cama_lufs is not None else None,
            'pantallas_completas': momentos}


def cmd_temas(_args):
    carpeta = carpeta_de_musica(requerida=False)
    if carpeta is None:
        print('MUSICA_DIR no está configurada en esta máquina: los reels salen sin música (config.json, "folders").')
        return
    temas, avisos = musica.catalogo(carpeta)
    if not temas:
        print(f'MUSICA_DIR ({carpeta}) no tiene temas ({", ".join(musica.EXTENSIONES)}): los reels salen sin música.')
    for t in temas:
        sondeo = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0',
                                 str(carpeta / t['tema'])], capture_output=True, text=True)
        try:
            partes = [f'{float(sondeo.stdout.strip()):.0f} s']
        except ValueError:
            partes = ['ffprobe no lo pudo leer']
        if t['etiquetas']:
            partes.append(', '.join(t['etiquetas']))
        partes.append(t['biblioteca'] or 'sin biblioteca anotada')
        if t['licencia']:
            partes.append(t['licencia'])
        if t['inicio'] is not None:
            partes.append(f'arranca en {t["inicio"]:g} s')
        print(f'{t["tema"]}  ·  ' + '  ·  '.join(partes))
    for aviso in avisos:
        print(f'AVISO: {aviso}.')
    sin = [t['tema'] for t in temas if not t['biblioteca']]
    if sin:
        print(f'AVISO: {len(sin)} tema(s) sin biblioteca ni licencia en {musica.CATALOGO}: la licencia de cada tema '
              'publicado queda anotada en la variante, y así quedaría vacía.')


def cmd_musica(args):
    trabajo = carpeta(args.slug)
    video = resolver_video(trabajo, args.video)
    a = asm()
    hecho = a.probar(video)
    if (hecho['ancho'], hecho['alto']) != (W, H):
        raise Parar(f'{video.name} es {hecho["ancho"]}x{hecho["alto"]}: la música va sobre un reel terminado.')
    tema, porque = tema_pedido(args)
    if tema is None:
        print(f'Sin música: {porque}. El reel queda como está.')
        print(f'Siguiente: entregar --video {rel(video)}')
        return
    carpeta_musica = carpeta_de_musica(requerida=True)
    ruta_tema = musica.archivo_de(carpeta_musica, tema['tema'])
    salida = trabajo / f'{video.stem}-musica.mp4'
    if salida.exists() and not args.forzar:
        raise Parar(f'{rel(salida)} ya existe. --forzar lo reemplaza (es una salida de esta herramienta).')
    distancia = musica.LU_BAJO_LA_VOZ if args.lu_bajo_la_voz is None else args.lu_bajo_la_voz
    if not 12 <= distancia <= 26:
        raise Parar(f'--lu-bajo-la-voz {distancia:g}: va entre 12 y 26 (lo medido va de 14 a 22).')

    duracion = hecho['cuadros'] * hecho['fps_den'] / hecho['fps_num']
    cola = cola_de(trabajo, args.slug, duracion)
    plan = musica.plan_de_cama(duracion, completas_de(trabajo), cola)
    print(f'== la música: {tema["tema"]} ({porque}) ==')
    print(f'  {tema["biblioteca"] or "sin biblioteca anotada"}' + (f' · {tema["licencia"]}' if tema['licencia'] else ''))
    print(f'  entra en {plan["fundido_entrada"][1]:g} s; se apaga de {plan["fundido_salida"][0]:.2f} a '
          f'{plan["fundido_salida"][1]:.2f} s' + (' (bajo la placa final)' if plan['placa'] else
                                                  f' (cola de {cola:.2f} s)' if cola else ''))
    for desde, hasta in plan['caidas']:
        print(f'  pantalla completa de {desde:.2f} a {hasta:.2f} s: baja {plan["caida_db"]:g} dB')

    temporal = trabajo / '_medir.wav'
    voz = musica.decodificar(video)
    voz_lufs = musica.nivel_de_voz(voz, temporal)
    tramo = {'desde': 0.0, 'hasta': len(voz) / musica.SR, 'tema': tema['tema'], 'inicio': tema['inicio'],
             'lu_bajo_la_voz': distancia, 'acompanar': True}
    cama, lineas = musica.bus([tramo], len(voz), voz_lufs, carpeta_musica, temporal)
    if not lineas or 'se omite' in lineas[0]:
        raise Parar('El reel dura menos de un segundo: no lleva música.')
    print(f'  la voz: {voz_lufs:.1f} LUFS momentánea (mediana)')
    print('\n'.join(lineas))
    cama *= musica.envolvente(len(cama), plan)[:, None]
    medido = medir_cama(voz, cama, plan, temporal)
    musica.escribir_wav_flotante(trabajo / 'musica-cama.wav', cama)
    mezclado = trabajo / 'musica-mezcla.wav'
    musica.escribir_wav_flotante(mezclado, voz + cama)
    con_musica = trabajo / f'{video.stem}-con-musica.mkv'
    resultado = subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(video), '-i', str(mezclado), '-map', '0:v',
                                '-map', '1:a', '-c:v', 'copy', '-c:a', 'pcm_f32le', str(con_musica)],
                               capture_output=True, text=True, encoding='utf-8', errors='replace')
    if resultado.returncode != 0:
        raise Parar(f'No pude unir la mezcla con la imagen:\n{resultado.stderr[-800:]}')
    print(f'\nNivelando a {LUFS:g} LUFS -> {rel(salida)}', flush=True)
    i, tp = nivelar_con_margen(con_musica, salida)
    print(f'  la mezcla venía en {i:.1f} LUFS, pico {tp:.1f} dBTP (se nivela con el techo en '
          f'{TRUE_PEAK - MARGEN_DEL_CODEC:g} dBTP, por el AAC)')
    con_musica.unlink()
    mezclado.unlink()

    print('\n== el reel con música ==')
    final = a.probar(salida)
    medio_cuadro = 500 * hecho['fps_den'] / hecho['fps_num']
    integrada, pico = a.sonoridad(salida)
    desfase, confianza = sincronia(video, salida, duracion)
    diferencia = abs(final['duracion_video'] - final['duracion_audio']) * 1000
    chequeos = [
        (final['cuadros'] == hecho['cuadros'], f'cuadros: {final["cuadros"]} (el reel sin música tiene {hecho["cuadros"]})'),
        ((final['ancho'], final['alto']) == (W, H), f'formato: {final["ancho"]}x{final["alto"]}'),
        (diferencia <= medio_cuadro, f'duraciones: video {final["duracion_video"]:.3f} s, audio '
                                     f'{final["duracion_audio"]:.3f} s (diferencia {diferencia:.1f} ms)'),
        (confianza >= a.CORRELACION_MINIMA and abs(desfase) <= medio_cuadro,
         f'sincronía contra el reel sin música: {desfase:+.1f} ms (correlación {confianza:.2f})'),
        (abs(integrada - LUFS) <= a.config.TOLERANCIA_LUFS,
         f'sonoridad: {integrada:.1f} LUFS (objetivo {LUFS:g}, ±{a.config.TOLERANCIA_LUFS:g})'),
        (pico <= TRUE_PEAK, f'pico real: {pico:.1f} dBTP (techo {TRUE_PEAK:g})'),
        (medido['distancia'] is not None and abs(medido['distancia'] - distancia) <= 3,
         f'la música bajo la voz: {medido["distancia"]} LU (objetivo {distancia:g}; voz {medido["voz_lufs"]}, '
         f'música {medido["cama_lufs"]} LUFS momentánea)'),
    ]
    for momento in medido['pantallas_completas']:
        voz_ahi, cama_ahi = momento['voz'], momento['cama_maxima']
        bien = cama_ahi is None or (voz_ahi is not None and cama_ahi < voz_ahi) or (voz_ahi is None and cama_ahi < -35)
        chequeos.append((bien, f'pantalla completa {momento["desde"]:.2f}-{momento["hasta"]:.2f} s: música hasta '
                               f'{cama_ahi} LUFS, el reel sin música {voz_ahi if voz_ahi is not None else "callado"}'))
    for paso, linea in chequeos:
        print(f'  {"ok   " if paso else "FALLA"} {linea}')
    if not all(paso for paso, _ in chequeos):
        raise Parar(f'El reel con música no pasó la verificación: no se entrega. Quedó en {rel(salida)}, sin {MEZCLA}.')

    escribir_json(trabajo / MEZCLA, {
        **tema,
        'archivo': ruta_tema.resolve().as_posix(),
        'lu_bajo_la_voz': distancia,
        'plan': plan,
        'medido': medido,
        'lufs': round(integrada, 1),
        'true_peak': round(pico, 1),
        'entrada': variantes.ruta_para_json(video),
        'entrada_sha256': variantes.huella_de(video),
        'salida': variantes.ruta_para_json(salida),
        'salida_sha256': variantes.huella_de(salida),
        'hecho_en': variantes.ahora(),
    })
    print(f'\nEl reel con música: {rel(salida)} ({rel(trabajo / MEZCLA)} anota el tema, su licencia y las medidas; '
          f'{rel(trabajo / "musica-cama.wav")} es la música sola). Siguiente: entregar --video {rel(salida)}')


def resumen_de_mezcla(mezcla):
    """What variante.json keeps of the bed a delivered reel carries: the track, its licence and how it sits."""
    medido = mezcla.get('medido') or {}
    return {**{clave: mezcla.get(clave) for clave in sello.MUSICA_CLAVES},
            'lu_bajo_la_voz': mezcla.get('lu_bajo_la_voz'), 'distancia_medida': medido.get('distancia'),
            'fundido_salida': (mezcla.get('plan') or {}).get('fundido_salida'),
            'pantallas_completas': len((mezcla.get('plan') or {}).get('caidas') or []),
            'lufs': mezcla.get('lufs'), 'true_peak': mezcla.get('true_peak'), 'hecho_en': mezcla.get('hecho_en')}


# ---------------------------------------------------------------- entregar

def cmd_entregar(args):
    trabajo = carpeta(args.slug)
    video = Path(args.video)
    if not video.is_absolute():
        video = (RAIZ / video) if (RAIZ / video).exists() else trabajo / video
    if not video.exists():
        raise Parar(f'No existe {video}.')
    hecho = asm().probar(video)
    if (hecho['ancho'], hecho['alto']) != (W, H):
        raise Parar(f'{video.name} es {hecho["ancho"]}x{hecho["alto"]}: no es un reel terminado.')
    if args.variante:
        entregar_variante(args, video, hecho)
        return
    if not args.reel:
        print(f'Sin carpeta de reel: el archivo queda en {rel(video)}. Nada se copió ni se publicó.')
        return
    destino = Path(args.reel)
    if not destino.is_absolute():
        destino = RAIZ / destino
    destino = destino.resolve()
    if destino.parent != INSTAGRAM.resolve() or not destino.is_dir():
        raise Parar(f'{args.reel} no es la carpeta de un reel: va una de {rel(INSTAGRAM)}/<AAAA-MM-DD>-<slug>/, '
                    'la que dejó generar-ig-reel.')
    versiones = [int(m.group(1)) for p in destino.glob(f'reel-{args.nivel}-v*.mp4')
                 if (m := re.fullmatch(rf'reel-{args.nivel}-v(\d+)\.mp4', p.name))]
    final = destino / f'reel-{args.nivel}-v{max(versiones, default=0) + 1}.mp4'
    asm().copiar_sin_pisar(video, final)
    minutos, segundos = divmod(hecho['duracion_video'], 60)
    print(f'Entregado: {rel(final)} ({int(minutos)}:{segundos:05.2f}, {final.stat().st_size / 1e6:.1f} MB). '
          'Nada se publicó.')


# ---------------------------------------------------------------- panel mode

def _json_opcional(ruta):
    if not ruta.exists():
        return None
    try:
        return json.loads(ruta.read_text(encoding='utf-8'))
    except json.JSONDecodeError as error:
        raise Parar(f'{rel(ruta)} no es un JSON válido: {error}') from error


def resumen_del_trabajo(trabajo, con_decisiones=True):
    """What the edit decided, read from its work folder, for the variant's state.

    The cuts that take words out (the "sacar" of cortes.json, and the list with
    the text that went, cortes-aplicados.txt), the framing (encuadre.json), the
    graphics (mg/plan.json) and what Claude wrote in decisiones.json: its
    decisions, its warnings and, in a redo, the person's note. It is what the
    Revision screen shows next to the reel, so the person can approve it or ask
    for a redo. A render from a recipe (con_decisiones False) has no
    decisiones.json: what was decided is in the recipe, and the caller fills it.
    """
    resumen = {}
    cortes = _json_opcional(trabajo / 'cortes.json')
    if cortes:
        archivos = cortes.get('archivos') or [cortes]
        sacar = [a.get('sacar') or [] for a in archivos]
        lista = trabajo / 'cortes-aplicados.txt'
        resumen['cortes'] = {'sacar': sacar[0] if len(sacar) == 1 else sacar,
                             'lista': lista.read_text(encoding='utf-8') if lista.exists() else None}
    encuadre = _json_opcional(trabajo / 'encuadre.json')
    if encuadre:
        resumen['encuadre'] = {clave: encuadre.get(clave) for clave in
                               ('escena', 'imagen', 'recorte', 'cara_x', 'menton_y', 'velocidad', 'zooms', 'sello')}
    plan = _json_opcional(trabajo / 'mg' / 'plan.json')
    if plan:
        resumen['graficos'] = [{'tipo': o.get('tipo'), 'nombre': o.get('nombre')} for o in plan.get('overlays') or []]
    decisiones = _json_opcional(trabajo / 'decisiones.json')
    if decisiones is not None and not isinstance(decisiones, dict):
        raise Parar(f'{rel(trabajo / "decisiones.json")} es un objeto con "decisiones", "avisos" y "nota".')
    decisiones = decisiones or {}
    resumen['decisiones'] = list(decisiones.get('decisiones') or [])
    resumen['avisos'] = list(decisiones.get('avisos') or [])
    resumen['nota'] = decisiones.get('nota')
    resumen['reglas'] = list(decisiones.get('reglas') or [])
    if con_decisiones and not (trabajo / 'decisiones.json').exists():
        resumen['avisos'].append('no hay decisiones.json: lo que decidió Claude no quedó anotado')
    return resumen


def exigir_decisiones(trabajo, variante):
    """Panel mode: what the edit decided has to be written before it is delivered.

    The card of Para decidir shows `decisiones.json` («Lo que decidió la edición»). A
    delivery without it reached the panel with the notice that nothing was recorded:
    every variant of lote 2, delivered by a hand-written script. So `entregar
    --variante` refuses a work folder without decisiones.json, one with no decision in
    it, and one written before the variant's previous edit ended (a redo that left the
    decisions of the run before). `fallo` keeps working without it.
    """
    ruta = trabajo / 'decisiones.json'
    if not ruta.exists():
        raise Parar(f'Falta {rel(ruta)}: en modo panel, lo que decidió la edición queda anotado antes de entregar (la toma '
                    'que quedó, los cortes de contenido, el título, los gráficos, y lo que la persona tiene que mirar), con la '
                    'forma de "Modo panel" en editar-reel-low. Se escribe y se vuelve a correr entregar: no hace falta '
                    'renderizar de nuevo.')
    decisiones = _json_opcional(ruta)
    if not isinstance(decisiones, dict) or not [d for d in decisiones.get('decisiones') or [] if isinstance(d, dict) and d]:
        raise Parar(f'{rel(ruta)} no tiene decisiones: cada edición decide algo (qué toma quedó, qué se cortó, qué dice cada '
                    'gráfico) y la tarjeta de Para decidir lo muestra. Se anota y se vuelve a correr entregar.')
    previa = (variante.get('edicion') or {}).get('terminado_en')
    if previa:
        escrito = datetime.fromtimestamp(ruta.stat().st_mtime, tz=timezone.utc)
        if escrito <= datetime.fromisoformat(previa):
            raise Parar(f'{rel(ruta)} es de la edición anterior (terminó {previa}): se escribe de nuevo con lo que decidió '
                        'esta, y se vuelve a correr entregar.')


def variante_de(args):
    """(path, state) of the variant named by --variante, checked against --slug."""
    ruta = variantes.ruta_de_variante(args.variante)
    variante = variantes.leer_variante(ruta)
    if variante.get('slug_edicion') != args.slug:
        raise Parar(f'La carpeta de trabajo de la variante {variante.get("id")} es {variante.get("slug_edicion")}, '
                    f'no {args.slug}.')
    return ruta, variante


def entregar_variante(args, video, hecho):
    """Panel mode: the reel into the variant's folder, and the result of the edit into its variante.json.

    From `reel.py variante --entregar`, `args.receta` carries the closed recipe version the reel was rendered
    with: what was decided is the recipe's (its decisions, warnings and note, and its cuts with their words),
    `edicion.receta` says which version and whether it was the body's or the variant's own, the delivery keeps
    the fingerprint of what it was made from (`entrega.huella_entrada`, issue #99), and no decisiones.json is
    asked for. A delivery from the body's recipe also takes away an earlier «no salió sola» (`receta_fallo`); one
    from the variant's own recipe keeps it: it says why that variant was edited on its own."""
    receta = getattr(args, 'receta', None)
    ruta, variante = variante_de(args)
    if variante.get('nivel') != args.nivel:
        raise Parar(f'La variante {variante.get("id")} se edita con editar-reel-{variante.get("nivel")}, '
                    f'no con el nivel {args.nivel}.')
    fuente = variante.get('fuente') or {}
    if fuente.get('estado') != 'lista':
        raise Parar(f'La variante {variante.get("id")} no tiene su fuente armada (variantes.py armar).')
    trabajo = carpeta(args.slug)
    encuadre = _json_opcional(trabajo / 'encuadre.json') or {}
    esperada = variantes.ruta_desde_json(fuente['archivo']).resolve().as_posix()
    if encuadre.get('fuente') != esperada:
        raise Parar(f'La edición de {rel(trabajo)} no salió de la fuente de la variante ({fuente["archivo"]}): '
                    f'encuadre.json dice {encuadre.get("fuente")}.')
    faltan = sello.no_aplicado(variante.get('ajustes'), encuadre)
    if faltan:
        raise Parar(f'La edición de {rel(trabajo)} no lleva la velocidad y el sello de la variante {variante.get("id")}: '
                    + '; '.join(faltan) + f'. Se rehace con reel.py fuente --slug {args.slug} --variante '
                    f'{variantes.ruta_para_json(ruta)} --rehacer y todo lo que sigue.')
    if receta is None:
        exigir_decisiones(trabajo, variante)
    mezcla = _json_opcional(trabajo / MEZCLA)
    huella = variantes.huella_de(video)
    faltan = sello.musica_no_aplicada(variante.get('ajustes'), mezcla, huella)
    if faltan:
        con_tema = isinstance((variante.get('ajustes') or {}).get('musica'), dict)
        raise Parar(f'{video.name} no es el reel que pide la variante {variante.get("id")}: ' + '; '.join(faltan)
                    + (f'. Se corre reel.py musica --slug {args.slug} --video <el reel terminado> --variante '
                       f'{variantes.ruta_para_json(ruta)} y se entrega lo que deja.' if con_tema else
                       '. Se entrega el reel terminado, sin la música.'))
    destino = ruta.parent
    versiones = [int(m.group(1)) for p in destino.glob(f'reel-{args.nivel}-v*.mp4')
                 if (m := re.fullmatch(rf'reel-{args.nivel}-v(\d+)\.mp4', p.name))]
    version = max(versiones, default=0) + 1
    final = destino / f'reel-{args.nivel}-v{version}.mp4'
    asm().copiar_sin_pisar(video, final)
    resumen = resumen_del_trabajo(trabajo, con_decisiones=receta is None)
    if receta is not None:
        datos = receta['datos']
        de_la_herramienta = [(datos.get('estimacion') or {}).get('aviso'), receta.get('aviso_de_titulo')]
        # The recipe's answers to the person's rules were checked when it closed (issue #104).
        resumen.update(decisiones=list(datos.get('decisiones') or []),
                       avisos=list(datos.get('avisos') or []) + [aviso for aviso in de_la_herramienta if aviso],
                       nota=datos.get('nota'), reglas=list(datos.get('reglas') or []))
        resumen['cortes'] = dict(resumen.get('cortes') or {}, lista=lista_de_cortes_de_receta(datos, receta['mapa']))
    else:
        # What the edit did with each rule the worker sent it, and a warning for each one it did not answer (issue #104).
        resumen = recetas.con_reglas_respondidas(resumen, recetas.reglas_enviadas(os.environ.get(recetas.ENV_REGLAS)))
    edicion = {
        'estado': 'lista',
        'capacidad': f'editar-reel-{args.nivel}',
        'nivel': args.nivel,
        'slug': args.slug,
        'terminado_en': variantes.ahora(),
        'entrega': {'archivo': variantes.ruta_para_json(final), 'sha256': variantes.huella_de(final),
                    'bytes': final.stat().st_size, 'duracion': round(hecho['duracion_video'], 3),
                    'cuadros': hecho['cuadros'], 'version': version, 'fuente_sha256': fuente.get('sha256')},
        'ajustes': variante.get('ajustes'),
        # The bed the delivered reel carries, with its licence, or None: decision 53.
        'musica': resumen_de_mezcla(mezcla) if mezcla and mezcla.get('salida_sha256') == huella else None,
        **resumen,
    }
    propia = receta is not None and recetas.es_propia(receta['datos'])
    if receta is not None:
        # Which version of the body's recipe made this reel (or of the variant's own copy of it): the card tells an
        # older body from the current one, and a variant edited on its own from its sisters.
        edicion['receta'] = {'huella': receta['datos']['huella'], 'archivo': variantes.ruta_para_json(receta['ruta']),
                             'modo': 'propia' if propia else 'cuerpo'}
        # Everything the reel was made from: delivering again with the same fingerprint is «sin cambios».
        edicion['entrega']['huella_entrada'] = receta.get('huella_entrada')
    variantes.registrar_edicion(ruta, edicion)
    if receta is not None and not propia:
        variantes.limpiar_fallo_receta(ruta)
    minutos, segundos = divmod(hecho['duracion_video'], 60)
    print(f'Entregado: {variantes.ruta_para_json(final)} ({int(minutos)}:{segundos:05.2f}, '
          f'{final.stat().st_size / 1e6:.1f} MB, sha256 {edicion["entrega"]["sha256"][:16]}...).')
    print(f'El estado de la variante {variante.get("id")} quedó en {variantes.ruta_para_json(ruta)} con '
          f'{len(edicion["decisiones"])} decisiones y {len(edicion["avisos"])} avisos, para la pantalla Revisión. '
          'Nada se publicó.')


def cmd_fallo(args):
    """Panel mode: the variant marked as failed, with the reason. Nothing is delivered."""
    ruta, variante = variante_de(args)
    trabajo = carpeta(args.slug)
    edicion = {
        'estado': 'error',
        'motivo': args.motivo,
        'capacidad': variante.get('capacidad'),
        'nivel': variante.get('nivel'),
        'slug': args.slug,
        'terminado_en': variantes.ahora(),
        'ajustes': variante.get('ajustes'),
        'decisiones': [],
        'avisos': [],
        'nota': None,
    }
    if trabajo.is_dir():
        edicion.update(resumen_del_trabajo(trabajo))
    variantes.registrar_edicion(ruta, edicion)
    print(f'La variante {variante.get("id")} quedó con error en {variantes.ruta_para_json(ruta)}: {args.motivo}. '
          'Nada se entregó ni se publicó.')


# ---------------------------------------------------------------- the recipe of a body (issue #98)
#
# One Claude session per body and level writes the recipe on the pilot (editar-reel-mid, «La piloto y la
# receta»); every variant of the body is rendered from it by `variante`, the pilot included. The recipe's
# logic is receta.py; here are the commands that read the disk and run the engine. Decision 80 of
# docs/ARQUITECTURA.md says why.

EDITAR = TOOLS / 'editar' / 'editar.py'
RECETA_ETAPAS = 'receta-etapas.json'
"""In a variant's work folder: the fingerprint and the outputs of each render stage, the stage cache."""
RECETA_RESULTADO = 'receta-resultado.json'
"""In a variant's work folder: how its last render from a recipe ended."""
RECETA_CAJAS = 'receta-cajas.json'
"""In a variant's work folder: the boxes of its chest graphics, measured on its last render of the graphics."""
COMPARTIDOS = ('encuadre.json',)
"""Outputs that more than one stage rewrites (fuente measures the face, encuadre writes the zooms, encuadrar the
tail): only their existence is checked, not whether they changed since the stage ran."""


def firma_de_archivo(ruta):
    estado = Path(ruta).stat()
    return [estado.st_size, estado.st_mtime_ns]


def etapa_alterada(hecha):
    """Whether a stage's outputs are gone, or changed since it ran: a hand edit or another edit of the work folder
    then reruns it instead of rendering on top of what it no longer left."""
    for salida in (hecha or {}).get('salidas') or []:
        ruta = variantes.ruta_desde_json(salida)
        if not ruta.exists():
            return True
        firma = ((hecha or {}).get('archivos') or {}).get(salida)
        if firma is not None and firma != firma_de_archivo(ruta):
            return True
    return False


def correr_herramienta(comando, que):
    """A tool of the engine run from the root, its output passed through. Parar when it fails."""
    sys.stdout.flush()
    resultado = correr([sys.executable, *[str(parte) for parte in comando]])
    if resultado.returncode != 0:
        raise Parar(f'{que} terminó con el código {resultado.returncode}: no se sigue.')


def variante_por_ruta(texto):
    ruta = variantes.ruta_de_variante(texto)
    return ruta, variantes.leer_variante(ruta)


def receta_de(texto):
    """(path, recipe) of --receta: the open receta.json or a closed version in historial/."""
    ruta = Path(texto)
    if not ruta.is_absolute():
        ruta = RAIZ / ruta
    try:
        return ruta.resolve(), recetas.leer_receta(ruta)
    except ValueError as error:
        raise Parar(str(error)) from error


def carpeta_de_la_receta(ruta):
    """recetas/<idea>-<nivel>/, from receta.json, from one of its historial/ versions or from a variant's own recipe
    in variantes/."""
    return ruta.parent.parent if ruta.parent.name in ('historial', 'variantes') else ruta.parent


def variantes_del_cuerpo(lote_dir, lote, idea, nivel):
    """([(path, state)] of a body's variants of one level with their source built, by code; ids without it)."""
    listas, sin_fuente = [], []
    for ruta in sorted((Path(lote_dir) / 'variantes').glob('*/variante.json')):
        try:
            datos = variantes.leer_variante(ruta)
        except (variantes.Parar, json.JSONDecodeError):
            continue
        if datos.get('lote') != lote or str(datos.get('idea')) != str(idea) or datos.get('nivel') != nivel:
            continue
        fuente = datos.get('fuente') or {}
        if fuente.get('estado') == 'lista' and datos.get('gancho') and fuente.get('union'):
            listas.append((ruta, datos))
        else:
            sin_fuente.append(datos.get('id'))
    return sorted(listas, key=lambda par: str(par[1].get('id'))), sin_fuente


def zoom_sello_maximo(lote_dir):
    """The highest sello zoom among the batch's variants on disk: the recipe's graphics must hold with it."""
    zooms = [1.0]
    for ruta in (Path(lote_dir) / 'variantes').glob('*/variante.json'):
        try:
            pedido = ((variantes.leer_variante(ruta).get('ajustes') or {}).get('sello') or {}).get('zoom')
        except (variantes.Parar, json.JSONDecodeError):
            continue
        if recetas.es_numero(pedido):
            zooms.append(float(pedido))
    return max(zooms)


def comprobar_variante_de_receta(variante, receta):
    """The variant's hook letter, after checking that the recipe is of its body and has its hook. Parar if not."""
    if (variante.get('lote') != receta.get('lote') or str(variante.get('idea')) != str(receta.get('idea'))
            or variante.get('nivel') != receta.get('nivel')):
        raise Parar(f'La variante {variante.get("id")} no es del cuerpo {receta.get("idea")} de {receta.get("lote")} '
                    f'en {receta.get("nivel")}.')
    if recetas.es_propia(receta) and receta['variante'] != variante.get('id'):
        raise Parar(f'Esa es la receta propia de {receta["variante"]}: {variante.get("id")} sale de la receta del cuerpo o '
                    'de la suya.')
    if recetas.firma_del_cuerpo(variante) != (receta.get('cuerpo') or {}).get('firma'):
        raise Parar('La receta es de otra toma del cuerpo: hay que editar el cuerpo de nuevo (reel.py receta preparar).')
    letra = variante.get('gancho')
    gancho = (receta.get('ganchos') or {}).get(letra)
    if not gancho:
        raise Parar(f'La receta no tiene el gancho {letra} de {variante.get("id")}: reel.py receta preparar lo suma.')
    archivo, corte = recetas.gancho_de(variante)
    if gancho.get('archivo') != archivo or [round(float(x), 3) for x in gancho.get('corte') or []] != corte:
        raise Parar(f'El gancho {letra} de la receta es de otra toma: reel.py receta preparar lo vuelve a transcribir.')
    return letra


def sincronizar_ganchos(receta, analisis):
    """The recipe with each hook's words on its text. A hook whose text was corrected gets its words aligned again
    to what Whisper heard in it (analisis/gancho-<L>.json), with subs.py's own alignment, so the time of each word
    is still the take's."""
    copia = copy.deepcopy(receta)
    for letra, gancho in (copia.get('ganchos') or {}).items():
        texto = ' '.join(str(gancho.get('texto') or '').split())
        actual = ' '.join(p['texto'] for p in gancho.get('palabras') or [])
        if not texto or texto == actual:
            continue
        if copia.get('estado') == 'cerrada':
            raise Parar(f'En la versión cerrada, el texto del gancho {letra} no coincide con sus palabras.')
        ruta = Path(analisis) / f'gancho-{letra}.json'
        oidas = leer_json(ruta, 'correr reel.py receta preparar').get('palabras') or []
        if not oidas:
            raise Parar(f'El gancho {letra} no tiene palabras transcriptas ({rel(ruta)}).')
        try:
            segmentos, _cambios = subs.align([dict(p, tramo=0) for p in oidas], [texto])
        except subs.Stop as error:
            raise Parar(str(error)) from error
        gancho['palabras'] = [{'texto': p['texto'], 'inicio': round(float(p['inicio']), 3), 'fin': round(float(p['fin']), 3)}
                              for p in segmentos[0]['palabras']]
    return copia


def lista_de_cortes_de_receta(receta, mapa):
    """cortes-aplicados.txt for a render from a recipe: each cut of the recipe with the words it takes out, in
    seconds of this variant's source and without the silences. Its own analysis is not transcribed, so the list the
    engine writes has no words."""
    huella = (receta.get('huella') or '')[:16]
    lineas = [f'Cortes de la receta del cuerpo {receta.get("idea")} (versión {huella or "abierta"}), en segundos de la '
              'fuente de esta variante, sin contar los silencios.', '']
    gancho = (receta.get('ganchos') or {}).get(mapa['letra']) or {}
    for rol, cortes in (('gancho', gancho.get('cortes') or []), ('cuerpo', receta.get('cortes') or [])):
        for c in cortes:
            a, b = recetas.a_fuente(c['desde'], mapa, rol), recetas.a_fuente(c['hasta'], mapa, rol)
            lineas.append(f'[{a:.2f} - {b:.2f}] {b - a:.1f} s  {c.get("origen")}' + (' (gancho)' if rol == 'gancho' else ''))
            lineas.append(f'  se va: «{c.get("texto") or "(sin palabras)"}»')
    return '\n'.join(lineas) + '\n'


# ---------------------------------------------------------------- receta preparar

def analisis_vigente(trabajo, fuente):
    """Whether the body's analysis at 1.0x is the one of this source, transcribed, with noises and marks."""
    datos = _json_opcional(trabajo / 'trabajo.json')
    if not datos or not datos.get('archivos') or not datos.get('marcas'):
        return False
    archivo, estado = datos['archivos'][0], fuente.stat()
    transcripcion = archivo.get('transcripcion')
    return (Path(archivo['ruta']).resolve() == fuente.resolve() and archivo.get('tamano') == estado.st_size
            and archivo.get('modificado') == int(estado.st_mtime) and archivo.get('ruidos') is not None
            and bool(transcripcion) and Path(transcripcion).exists())


def transcripcion_del_cuerpo(trabajo, mapa_1x):
    """The body's segments at 1.0x with their words, in seconds of the body take; the pilot's hook left out."""
    datos = leer_json(trabajo / 'trabajo.json', 'el análisis del cuerpo')
    ruta = Path(datos['archivos'][0]['transcripcion'])
    adaptada = asm().editar.adaptar_transcripcion(json.loads(ruta.read_text(encoding='utf-8')), '[cuerpo]')
    segmentos = []
    for segmento in adaptada['segmentos']:
        palabras = [{'texto': p['texto'], 'inicio': round(recetas.a_toma_en(p['inicio'], mapa_1x, 'cuerpo'), 3),
                     'fin': round(recetas.a_toma_en(p['fin'], mapa_1x, 'cuerpo'), 3)}
                    for p in segmento['palabras'] if (p['inicio'] + p['fin']) / 2 >= mapa_1x['union']]
        if palabras:
            segmentos.append({'inicio': palabras[0]['inicio'], 'fin': palabras[-1]['fin'],
                              'texto': ' '.join(p['texto'] for p in palabras), 'palabras': palabras})
    return segmentos


def transcribir_gancho(modelo, variante):
    """A variant's hook, transcribed alone ([0, union] of its joined source at 1.0x), in seconds of the hook take."""
    mapa = recetas.mapa_de_variante(variante)
    fuente = variantes.ruta_desde_json(variante['fuente']['archivo'])
    if not fuente.is_file():
        raise Parar(f'No existe la fuente de {variante.get("id")}: {fuente}')
    palabras = subs.transcribir_tramos(modelo, subs.decode_audio(fuente), [(0.0, mapa['union'])])[0]
    g0 = mapa['gancho'][0]
    return [{'texto': p['texto'], 'inicio': round(g0 + p['inicio'], 3), 'fin': round(g0 + p['fin'], 3)} for p in palabras]


def estimar_cuerpo(trabajo, slug, receta, mapa_1x, nueva):
    """(automatic cuts of the body in take seconds, seconds left at 1.0x), from a build of the pilot's source at 1.0x:
    with the recipe's cuts, and, for a new recipe, the engine's automatic noise and mark cuts on top."""
    def en_la_fuente(cortes):
        return [[round(recetas.a_fuente(c['desde'], mapa_1x), 3), round(recetas.a_fuente(c['hasta'], mapa_1x), 3)]
                for c in cortes]

    cortes = receta.get('cortes') or []
    decision = {'sacar': en_la_fuente([c for c in cortes if c.get('origen') != 'ruido']), 'refinar': True}
    ruidos = en_la_fuente([c for c in cortes if c.get('origen') == 'ruido'])
    if ruidos:
        decision['ruidos_decididos'] = ruidos
    if not nueva:
        decision.update(ruidos=False, marcas=False)
    escribir_json(trabajo / 'cortes.json', decision)
    correr_herramienta([EDITAR, 'build', '--slug', slug], 'editar.py build')
    hecho = leer_json(trabajo / 'cortes.json', 'el corte del cuerpo')
    tramos = hecho.get('tramos') or (hecho.get('tramos_por_archivo') or {}).get('0') or []
    queda = sum(float(b) - float(a) for a, b in tramos)
    c0, c1 = receta['cuerpo']['corte']
    automaticos = []
    for corte in (hecho.get('automaticos') or {}).get('0') or []:
        if float(corte['fin']) <= mapa_1x['union']:
            continue
        desde = recetas.a_toma_en(max(float(corte['inicio']), mapa_1x['union']), mapa_1x, 'cuerpo')
        hasta = recetas.a_toma_en(float(corte['fin']), mapa_1x, 'cuerpo')
        automaticos.append([max(c0, desde), min(c1, hasta), corte['origen']])
    unidos = []
    for desde, hasta, origen in sorted(automaticos):
        if unidos and desde <= unidos[-1]['hasta']:
            unidos[-1]['hasta'] = round(max(unidos[-1]['hasta'], hasta), 3)
        else:
            unidos.append({'desde': round(desde, 3), 'hasta': round(hasta, 3), 'origen': origen, 'texto': None})
    return unidos, queda


def cmd_receta_preparar(args):
    ruta_v, variante = variante_por_ruta(args.variante)
    lote, idea, nivel = variante.get('lote'), variante.get('idea'), variante.get('nivel')
    if not idea or not variante.get('gancho'):
        raise Parar(f'{variante.get("id")} no es una variante de gancho y cuerpo de un lote: la receta es de un cuerpo.')
    if nivel not in recetas.NIVELES:
        raise Parar(f'La receta empieza por Tarjetas: {variante.get("id")} es {nivel}, y ese nivel se edita variante por '
                    'variante.')
    tope = float(args.tope_s)
    lote_dir = ruta_v.parents[2]
    del_cuerpo, sin_fuente = variantes_del_cuerpo(lote_dir, lote, idea, nivel)
    if not del_cuerpo:
        raise Parar(f'El cuerpo {idea} de {lote} no tiene variantes de {nivel} con la fuente armada (variantes.py armar).')
    firmas = {recetas.firma_del_cuerpo(v) for _, v in del_cuerpo}
    if len(firmas) != 1:
        raise Parar(f'Las variantes del cuerpo {idea} no salieron de la misma toma del cuerpo, o del mismo tramo: una '
                    'receta vale para una sola. Se vuelven a armar con variantes.py armar.')
    firma = firmas.pop()
    piloto, motivo = recetas.elegir_piloto([v for _, v in del_cuerpo])
    mapa_p = recetas.mapa_de_variante(piloto)
    mapa_1x = dict(mapa_p, vel=1.0)
    carpeta_r = recetas.carpeta_de_recetas(lote_dir, idea, nivel)
    ruta_r = carpeta_r / 'receta.json'
    analisis = carpeta_r / 'analisis'
    analisis.mkdir(parents=True, exist_ok=True)
    toma = recetas.tomas_de(piloto)['cuerpo']
    cuerpo = {'archivo': toma['archivo'], 'corte': [round(float(x), 3) for x in toma['corte']], 'firma': firma}
    cambios = []
    nueva = not ruta_r.exists()
    if not nueva:
        try:
            receta = recetas.leer_receta(ruta_r)
        except ValueError as error:
            raise Parar(str(error)) from error
        if (receta.get('cuerpo') or {}).get('firma') != firma:
            anterior = receta.get('huella') or receta.get('base')
            cambios.append('la toma del cuerpo cambió: la receta arranca de cero'
                           + (f' (la anterior queda en historial/{anterior[:16]}.json)' if anterior else ''))
            nueva = True
        else:
            receta = recetas.reabrir(receta)
    if nueva:
        receta = recetas.receta_nueva(lote, idea, nivel, cuerpo)
    receta['cuerpo'] = cuerpo
    receta['piloto'] = {'id': piloto['id'], 'slug': piloto.get('slug'), 'velocidad': mapa_p['vel'], 'motivo': motivo}
    if args.nota is not None:
        # A fix of the body (#102): what it was asked for stays in the recipe and in the version it closes, so the card of
        # a variant left with the body before can say what changed.
        receta['nota'] = args.nota.strip() or None

    slug_a = f'{lote}-receta-{idea}-{nivel}'
    fuente_p = variantes.ruta_desde_json(piloto['fuente']['archivo'])
    if not fuente_p.is_file():
        raise Parar(f'No existe la fuente de la piloto {piloto["id"]}: {fuente_p}')
    trabajo_a = carpeta(slug_a, crear=True)
    if analisis_vigente(trabajo_a, fuente_p):
        print(f'El cuerpo a 1,0×: el análisis de {rel(trabajo_a)} es de esta piloto, no se repite.', flush=True)
    else:
        print(f'== El cuerpo a 1,0×: editar.py analyze sobre la fuente de la piloto ({piloto["id"]}) ==', flush=True)
        correr_herramienta([EDITAR, 'analyze', '--slug', slug_a, fuente_p, '--transcribe', 'all', '--ruidos', '--marcas'],
                           'editar.py analyze')
    segmentos = transcripcion_del_cuerpo(trabajo_a, mapa_1x)
    escribir_json(analisis / 'cuerpo.json', {'toma': cuerpo['archivo'], 'corte': cuerpo['corte'], 'segmentos': segmentos})
    (analisis / 'cuerpo.txt').write_text(''.join(f'[{s["inicio"]:.2f} -> {s["fin"]:.2f}] {s["texto"]}\n' for s in segmentos),
                                         encoding='utf-8')

    por_letra = {}
    for _ruta, v in del_cuerpo:
        por_letra.setdefault(v['gancho'], v)
    modelo = None
    for letra, v in sorted(por_letra.items()):
        archivo, corte = recetas.gancho_de(v)
        previo = receta['ganchos'].get(letra)
        mismo = bool(previo) and previo.get('archivo') == archivo and \
            [round(float(x), 3) for x in previo.get('corte') or []] == corte
        ruta_g = analisis / f'gancho-{letra}.json'
        if mismo and ruta_g.exists():
            continue
        if modelo is None:
            print('== Cada gancho, transcripto solo ==', flush=True)
            modelo = subs.whisper_model()[0]
        palabras = transcribir_gancho(modelo, v)
        texto = ' '.join(p['texto'] for p in palabras)
        escribir_json(ruta_g, {'letra': letra, 'variante': v['id'], 'archivo': archivo, 'corte': corte, 'texto': texto,
                               'palabras': palabras})
        if mismo:
            continue
        campo = (v.get('ajustes') or {}).get('texto_gancho')
        titulo = (previo or {}).get('titulo') or {'texto': None, 'de': campo, 'origen': 'campo' if campo else 'propuesto'}
        receta['ganchos'][letra] = {'archivo': archivo, 'corte': corte, 'texto': texto, 'palabras': palabras,
                                    'titulo': titulo, 'cortes': []}
        if previo:
            cambios.append(f'el gancho {letra} cambió de toma: su texto vuelve a ser el de Whisper')

    automaticos, queda = estimar_cuerpo(trabajo_a, slug_a, receta, mapa_1x, nueva)
    if nueva:
        receta['cortes'] = automaticos
    llamado = (piloto.get('ajustes') or {}).get('llamado') or 'ninguno'
    cola = trailer.COLA if llamado != 'ninguno' else 0.0
    estimada = round(queda / mapa_p['vel'] + cola, 1)
    con_que = 'los cortes automáticos' if nueva else 'los cortes de la receta'
    aviso = None
    if estimada > tope:
        aviso = (f'La piloto ({piloto["id"]}) daría ≈ {recetas.segundos(estimada)} s con {con_que}: pasa los '
                 f'{recetas.numero(tope)} s del reel. La edición del cuerpo corta contenido para entrar.')
    z_max = zoom_sello_maximo(lote_dir)
    receta['geometria'] = {'zoom_sello_maximo': z_max, 'cajas': {}, 'medida_en': None}
    receta['estimacion'] = {'piloto_s': estimada, 'tope_s': tope, 'medida_s': None, 'hermanas_s': {}, 'aviso': aviso}
    problemas = recetas.validar_forma(receta)
    if problemas:
        raise Parar('La receta que quedaría no es válida:\n  ' + '\n  '.join(problemas))
    recetas.escribir_receta(ruta_r, receta)

    print(f'\nReceta del cuerpo {idea} de {lote} ({nivel}): {rel(ruta_r)}')
    if receta.get('base'):
        print(f'Reabierta desde la versión {receta["base"][:16]}: sus decisiones quedan.')
    print(f'La piloto es {piloto["id"]}: {motivo}.')
    print(f'El cuerpo va en {len(del_cuerpo)} variantes:')
    for _ruta, v in del_cuerpo:
        ajustes = v.get('ajustes') or {}
        zoom = ((ajustes.get('sello') or {}).get('zoom')) or 1.0
        print(f'  {v["id"]} · gancho {v["gancho"]} · {recetas.numero(float(ajustes.get("velocidad") or 1.0))}× · zoom del '
              f'sello {recetas.numero(float(zoom))}' + (' (la piloto)' if v is piloto else ''))
    for vid in sin_fuente:
        print(f'AVISO: {vid} no tiene la fuente armada: queda afuera de la receta.')
    for cambio in cambios:
        print(f'AVISO: {cambio}.')
    print(f'El zoom de sello más alto del lote es {recetas.numero(z_max)}: con ese zoom ninguna tarjeta tapa la cara ni pisa '
          'el subtítulo (reel.py receta validar lo mide).')
    print(f'La piloto daría ≈ {recetas.segundos(estimada)} s con {con_que}; el reel no pasa de {recetas.numero(tope)} s.')
    if aviso:
        print(f'AVISO: {aviso}')
    if receta['cortes']:
        print('Cortes de la receta, en segundos de la toma del cuerpo:')
        for c in receta['cortes']:
            print(f'  {c["origen"]:9s} {c["desde"]:8.3f} - {c["hasta"]:8.3f}' + (f'  «{c["texto"]}»' if c.get('texto') else ''))
    print(f'La transcripción del cuerpo a 1,0×, en segundos de su toma: {rel(analisis / "cuerpo.txt")}')
    for letra in sorted(receta['ganchos']):
        print(f'El gancho {letra}: {rel(analisis / f"gancho-{letra}.json")} («{receta["ganchos"][letra]["texto"]}»)')
    print(f'RECETA_PREPARADA {rel(ruta_r)}')


# ---------------------------------------------------------------- receta palabras, ubicar, texto

def cmd_receta_palabras(args):
    ruta_r, receta = receta_de(args.receta)
    if args.gancho:
        gancho = (receta.get('ganchos') or {}).get(args.gancho)
        if not gancho:
            raise Parar(f'La receta no tiene el gancho {args.gancho}.')
        print(f'--- gancho {args.gancho}, en segundos de su toma ({Path(gancho["archivo"]).name}) ---')
        for p in gancho.get('palabras') or []:
            if p['fin'] >= args.desde and p['inicio'] <= args.hasta:
                print(f'  {p["inicio"]:8.2f} - {p["fin"]:8.2f}  {p["texto"]}')
        return
    datos = leer_json(carpeta_de_la_receta(ruta_r) / 'analisis' / 'cuerpo.json', 'correr reel.py receta preparar')
    mostrados = 0
    for segmento in datos.get('segmentos') or []:
        if segmento['fin'] < args.desde or segmento['inicio'] > args.hasta:
            continue
        print(f'--- segmento [{segmento["inicio"]:.2f} - {segmento["fin"]:.2f}] ---')
        for p in segmento['palabras']:
            print(f'  {p["inicio"]:8.2f} - {p["fin"]:8.2f}  {p["texto"]}')
        mostrados += 1
    if not mostrados:
        print(f'Ningún segmento del cuerpo entre {args.desde:g} y {args.hasta:g} s de la toma.')


def cmd_receta_ubicar(args):
    _ruta, variante = variante_por_ruta(args.variante)
    mapa = recetas.mapa_de_variante(variante)
    trabajo = carpeta(variante['slug_edicion'])
    palabras_json = leer_json(trabajo / 'subs' / 'palabras.json', 'la edición de la variante')
    segundo = recetas.segundo_de_la_fuente(args.segundo, palabras_json['tramos'])
    if segundo is None:
        raise Parar(f'El segundo {args.segundo:g} cae después del corte de {variante["id"]} (la cola congelada de la '
                    'placa): no es un momento de ninguna toma.')
    rol, en_toma = recetas.a_toma(segundo, mapa)
    toma = recetas.tomas_de(variante)[rol]
    corregidas = trabajo / 'subs' / 'palabras-corregidas.json'
    if corregidas.exists():
        palabras = [p for s in leer_json(corregidas, 'subs.py alinear').get('segmentos') or [] for p in s.get('palabras') or []]
    else:
        palabras = palabras_json.get('palabras') or []
    cerca = [p['texto'] for p in palabras if args.segundo - 1.5 <= float(p['inicio']) <= args.segundo + 1.5]
    print(f'{recetas.segundos(args.segundo, 2)} s del reel de {variante["id"]} → {"el gancho" if rol == "gancho" else "el cuerpo"}, '
          f'segundo {en_toma:.3f} de su toma ({Path(toma["archivo"]).name}).')
    print(f'Se dice ahí: «{" ".join(cerca)}»')


def cmd_receta_texto(args):
    _ruta_v, variante = variante_por_ruta(args.variante)
    ruta_r, receta = receta_de(args.receta)
    if receta.get('estado') != 'abierta' or ruta_r.parent.name == 'historial':
        raise Parar('La receta está cerrada: el texto se importa durante la edición del cuerpo, en su receta.json abierta '
                    '(reel.py receta preparar la reabre).')
    letra = comprobar_variante_de_receta(variante, receta)
    slug = variante['slug_edicion']
    trabajo = carpeta(slug)
    print(f'subs.py alinear sobre {variante["id"]}:', flush=True)
    correr_herramienta([SUBS, 'alinear', '--slug', slug], 'subs.py alinear')
    corregidas = leer_json(trabajo / 'subs' / 'palabras-corregidas.json', 'subs.py alinear')
    palabras_json = leer_json(trabajo / 'subs' / 'palabras.json', 'subs.py palabras')
    try:
        del_gancho, del_cuerpo = recetas.importar_texto(corregidas, palabras_json, recetas.mapa_de_variante(variante))
    except ValueError as error:
        raise Parar(str(error)) from error
    if not del_cuerpo:
        raise Parar('La corrección no trae palabras del cuerpo: se corrige subs/texto-corregido.json de la vista previa.')
    receta['texto'] = {'palabras': del_cuerpo}
    if del_gancho:
        receta['ganchos'][letra]['palabras'] = del_gancho
        receta['ganchos'][letra]['texto'] = ' '.join(p['texto'] for p in del_gancho)
    problemas = recetas.validar_forma(receta)
    if problemas:
        raise Parar('La receta con este texto no es válida:\n  ' + '\n  '.join(problemas))
    recetas.escribir_receta(ruta_r, receta)
    print(f'Texto de {variante["id"]} en la receta: {len(del_cuerpo)} palabras del cuerpo y {len(del_gancho)} del gancho '
          f'{letra}, en segundos de sus tomas ({rel(ruta_r)}). Los demás ganchos se corrigen en su "texto".')


# ---------------------------------------------------------------- receta validar, cerrar

def revisar_receta(ruta_r, receta):
    """(problems, warnings, what `cerrar` writes) of a recipe, against its body's variants and the pilot's last preview.

    The checks of the body edit: the shape; every hook of the body with its words and its title; every anchor said
    in every variant; the titles' size; the chest graphics, measured on the pilot's render, against the chin with the
    batch's highest sello zoom and against the subtitle line; and the pilot's length against the reel's cap, which
    is a warning, not a stop.

    A variant's own recipe (issue #99) renders that variant only: the same checks run on it alone, on its own last
    preview, with its own sello zoom and its own chin."""
    problemas = recetas.validar_forma(receta)
    if problemas:
        return problemas, [], None
    carpeta_r = carpeta_de_la_receta(ruta_r)
    lote_dir = carpeta_r.parent.parent
    del_cuerpo, sin_fuente = variantes_del_cuerpo(lote_dir, receta['lote'], receta['idea'], receta['nivel'])
    propia = receta['variante'] if recetas.es_propia(receta) else None
    if propia is not None:
        del_cuerpo, sin_fuente = [par for par in del_cuerpo if par[1].get('id') == propia], []
    avisos = [f'{vid} no tiene la fuente armada: queda afuera de la receta' for vid in sin_fuente]
    try:
        receta = sincronizar_ganchos(receta, carpeta_r / 'analisis')
    except Parar as error:
        return [str(error)], avisos, None
    if not del_cuerpo:
        return [f'{propia} no tiene la fuente armada' if propia else 'el cuerpo no tiene variantes con la fuente armada'], \
            avisos, None
    for _ruta, v in del_cuerpo:
        try:
            comprobar_variante_de_receta(v, receta)
        except Parar as error:
            problemas.append(f'{v["id"]}: {error}')
    if not receta['texto']['palabras']:
        problemas.append('la receta no tiene el texto del cuerpo: se corrige el de la piloto y se corre reel.py receta texto')
    if not [d for d in receta['decisiones'] if d]:
        problemas.append('la receta no tiene decisiones: la edición del cuerpo anota qué cortó, qué dice cada tarjeta y por '
                         'qué, y la tarjeta de Para decidir lo muestra')
    if not any(o.get('tipo') in recetas.TIPOS_PECHO for o in receta['plan']['overlays']):
        problemas.append('el plan no tiene tarjetas: son lo que define el nivel Tarjetas')
    ganchos = receta['ganchos']
    for letra in sorted({v['gancho'] for _ruta, v in del_cuerpo} & set(ganchos)):
        problemas += recetas.problemas_de_titulo(ganchos[letra]['titulo']['texto'], letra)
        if not ganchos[letra]['palabras']:
            problemas.append(f'el gancho {letra} no tiene palabras')
    for _ruta, v in del_cuerpo:
        if v['gancho'] not in ganchos:
            continue
        tokens, inicio = recetas.secuencia_de_variante(receta, v['gancho'])
        for quien, ancla in recetas.anclas_de_la_receta(receta):
            if recetas.ocurrencia_absoluta(ancla, tokens, inicio) is None:
                problemas.append(f'{v["id"]}: {quien} se ancla en {recetas.describir_ancla(ancla)}, que en esa variante no '
                                 'se dice')
    if problemas:
        return problemas, avisos, None

    par = next(((r, v) for r, v in del_cuerpo if v['id'] == (propia or (receta.get('piloto') or {}).get('id'))), None)
    if par is None:
        return ['la piloto de la receta ya no es una variante del cuerpo: reel.py receta preparar la vuelve a elegir'], \
            avisos, None
    ruta_p, piloto = par
    de_quien = f'la variante {propia}' if propia else 'la piloto'
    trabajo_p = carpeta(piloto['slug_edicion'])
    guardadas = _json_opcional(trabajo_p / RECETA_ETAPAS) or {}
    nuevas = recetas.huellas_de_etapas(receta, piloto, piloto['gancho'])
    viejas = [e for e in recetas.ETAPAS
              if (guardadas.get(e) or {}).get('huella') != nuevas[e] or etapa_alterada(guardadas.get(e))]
    if viejas:
        return [f'la última vista previa de {de_quien} no es de esta receta (cambió desde la etapa {viejas[0]}): falta '
                f'reel.py variante --variante {variantes.ruta_para_json(ruta_p)} --receta {rel(ruta_r)}'], avisos, None
    medicion = _json_opcional(trabajo_p / RECETA_CAJAS) or {}
    encuadre = _json_opcional(trabajo_p / 'encuadre.json') or {}
    # A body's recipe must hold with the batch's highest sello zoom; a variant's own, with that variant's.
    z_max = float((encuadre.get('sello') or {}).get('zoom') or 1.0) if propia else zoom_sello_maximo(lote_dir)
    menton = recetas.menton_con_sello(encuadre, z_max)
    linea = linea_de_subtitulos()
    cajas, ventanas = medicion.get('cajas') or {}, medicion.get('ventanas') or {}
    print(f'Geometría con el zoom de sello {"de " + propia if propia else "más alto del lote"} ({recetas.numero(z_max)}): el '
          f'mentón de {de_quien} está en y={encuadre.get("menton_y")} con su zoom de '
          f'{recetas.numero(float((encuadre.get("sello") or {}).get("zoom") or 1.0))} y quedaría en y={menton}; el subtítulo '
          f'arranca en y={linea:.0f} y los gráficos del pecho van hasta y={recetas.TOPE_PECHO}.')
    for nombre, caja in cajas.items():
        z = recetas.zoom_en(ventanas.get(nombre) or (0, 1e9), encuadre.get('zooms'))
        baja = round(menton * z) if menton is not None else None
        print(f'  «{nombre}»: y {caja[1]}–{caja[3]} (x {caja[0]}–{caja[2]}), reencuadre {recetas.numero(z)}'
              + (f': {caja[1] - baja} px debajo del mentón' if baja is not None else '')
              + f' y {recetas.TOPE_PECHO - caja[3]} px arriba del límite del subtítulo')
    for ins in receta['insertos']:
        x, y, w, h = ins['caja']
        print(f'  inserto «{ins["nombre"]}»: y {y}–{y + h}: {recetas.TOPE_PECHO - (y + h)} px arriba del límite del subtítulo')
    problemas += [motivo for _codigo, motivo in recetas.problemas_de_geometria(
        cajas=cajas, ventanas=ventanas, menton=menton, zooms=encuadre.get('zooms'), insertos=receta['insertos'],
        linea=linea, zoom_sello=z_max, zoom_maximo=trailer.ZOOM_MAXIMO)]
    pecho = [o for o in receta['plan']['overlays'] if o.get('tipo') in recetas.TIPOS_PECHO]
    sin_medir = [recetas.nombre_de_ventana(o) for o in pecho if recetas.nombre_de_ventana(o) not in cajas]
    if sin_medir:
        problemas.append(f'no se pudo medir dónde cae {", ".join(f"«{n}»" for n in sin_medir)} en el render de {de_quien}: '
                         'sin su caja no se sabe si tapa la cara o el subtítulo')

    final = variantes.ruta_desde_json(guardadas['musica']['salidas'][-1])
    duracion = asm().probar(final)['duracion_video']
    cola = float(encuadre.get('cola') or 0.0)
    hermanas = recetas.prediccion_de_duraciones(duracion, recetas.mapa_de_variante(piloto),
                                                [recetas.mapa_de_variante(v) for _r, v in del_cuerpo], cola)
    tope = float((receta.get('estimacion') or {}).get('tope_s') or recetas.TOPE_S)
    demas = ', '.join(f'{vid} ≈ {recetas.segundos(s)} s' for vid, s in hermanas.items() if vid != piloto['id'])
    print(f'{de_quien[0].upper()}{de_quien[1:]} ({piloto["id"]}) dura {recetas.segundos(duracion)} s; el reel no pasa de '
          f'{recetas.numero(tope)} s.' + (f' Las demás durarían {demas}.' if demas else ''))
    aviso = None
    if duracion > tope:
        aviso = (f'{"La variante" if propia else "La piloto"} dura {recetas.segundos(duracion)} s: pasa los '
                 f'{recetas.numero(tope)} s del reel.' + (f' Las demás durarían {demas}.' if demas else ''))
        avisos.append(aviso)
    calculado = {
        'ganchos': receta['ganchos'],
        'geometria': {'zoom_sello_maximo': z_max, 'cajas': cajas, 'medida_en': medicion.get('render_sha256')},
        'estimacion': dict(receta.get('estimacion') or {}, medida_s=round(duracion, 3), hermanas_s=hermanas, aviso=aviso),
    }
    return problemas, avisos, calculado


def cmd_receta_validar(args):
    ruta_r, receta = receta_de(args.receta)
    problemas, avisos, _calculado = revisar_receta(ruta_r, receta)
    for aviso in avisos:
        print(f'AVISO: {aviso}')
    if problemas:
        raise Parar('La receta todavía no cierra:\n  - ' + '\n  - '.join(problemas))
    print(f'La receta pasa la validación: {rel(ruta_r)}. Se cierra con reel.py receta cerrar.')


def cmd_receta_copiar(args):
    """A variant's own recipe (issue #99): a copy of a closed version of its body's recipe that renders only that
    variant, for the edit of a variant that did not come out alone (and, later, a fix for «solo esta», #102).

    The version copied is --receta, or the one its «no salió sola» names (`receta_fallo.huella`), or the body's current
    closed one. A copy that already exists from that same version is kept, and reopened if it was closed, so a retried
    edit goes on from it; one from another version is replaced only with --rehacer."""
    ruta_v, variante = variante_por_ruta(args.variante)
    carpeta_r = recetas.carpeta_de_recetas(ruta_v.parents[2], variante.get('idea'), variante.get('nivel'))
    if args.receta:
        ruta_r, receta = receta_de(args.receta)
    else:
        huella = (variante.get('receta_fallo') or {}).get('huella')
        if not huella:
            try:
                huella = recetas.leer_receta(carpeta_r / 'receta.json').get('huella')
            except ValueError as error:
                raise Parar(str(error)) from error
        if not huella:
            raise Parar(f'El cuerpo de {variante.get("id")} no tiene una versión cerrada de su receta para copiar.')
        ruta_r, receta = receta_de(str(recetas.ruta_de_version(carpeta_r, huella)))
    if receta.get('estado') != 'cerrada' or recetas.huella_receta(receta) != receta.get('huella'):
        raise Parar(f'{rel(ruta_r)} no es una versión cerrada de la receta: se copia una de historial/.')
    if recetas.es_propia(receta):
        raise Parar(f'{rel(ruta_r)} es la receta propia de {receta["variante"]}: se copia la del cuerpo.')
    comprobar_variante_de_receta(variante, receta)
    destino = recetas.ruta_propia(carpeta_de_la_receta(ruta_r), variante['slug'])
    if destino.exists() and not args.rehacer:
        try:
            actual = recetas.leer_receta(destino)
        except ValueError as error:
            raise Parar(str(error)) from error
        if actual.get('variante') != variante.get('id'):
            raise Parar(f'{rel(destino)} es la receta propia de {actual.get("variante")}, no de {variante.get("id")}.')
        if actual.get('base') != receta['huella']:
            raise Parar(f'La receta propia de {variante["id"]} ({rel(destino)}) es una copia de otra versión del cuerpo '
                        f'({(actual.get("base") or "?")[:16]}, no {receta["huella"][:16]}): --rehacer la reemplaza por una '
                        'copia de esta, y se pierde lo que se le cambió.')
        if actual.get('estado') == 'cerrada':
            recetas.escribir_receta(destino, recetas.reabrir(actual))
        print(f'La receta propia de {variante["id"]} ya es una copia de la versión {receta["huella"][:16]}: se sigue sobre '
              f'ella, abierta.')
        print(f'RECETA_PROPIA {variantes.ruta_para_json(destino)}')
        return
    recetas.escribir_receta(destino, recetas.copia_propia(receta, variante['id']))
    print(f'La receta propia de {variante["id"]}: una copia abierta de la versión {receta["huella"][:16]} del cuerpo '
          f'{receta["idea"]}, que sirve solo para esta variante. Se arregla ahí lo que no la dejó salir sola, se mira con '
          f'reel.py variante --variante {variantes.ruta_para_json(ruta_v)} --receta {variantes.ruta_para_json(destino)}, '
          'se cierra con reel.py receta cerrar y se entrega desde la versión que imprime.')
    print(f'RECETA_PROPIA {variantes.ruta_para_json(destino)}')


def cmd_receta_cerrar(args):
    ruta_r, receta = receta_de(args.receta)
    if ruta_r.parent.name == 'historial':
        raise Parar('Se cierra la receta.json del cuerpo, no una versión del historial.')
    problemas, avisos, calculado = revisar_receta(ruta_r, receta)
    for aviso in avisos:
        print(f'AVISO: {aviso}')
    if problemas:
        raise Parar('La receta todavía no cierra:\n  - ' + '\n  - '.join(problemas))
    enviadas = recetas.reglas_enviadas(os.environ.get(recetas.ENV_REGLAS))
    if enviadas is not None:
        # What the session did with each rule the worker sent it; one without an answer is a warning (issue #104).
        receta = recetas.con_reglas_respondidas(receta, enviadas)
        for aviso in receta['avisos']:
            if aviso.startswith(recetas.AVISO_SIN_RESPUESTA):
                print(f'AVISO: {aviso}')
    cerrada = recetas.cerrada(dict(receta, **calculado))
    recetas.escribir_receta(ruta_r, cerrada)
    version = recetas.ruta_de_version(carpeta_de_la_receta(ruta_r), cerrada['huella'])
    if version.exists():
        print(f'La versión {cerrada["huella"][:16]} ya estaba en el historial: no se reescribe.')
    else:
        recetas.escribir_receta(version, cerrada)
    print(f'RECETA {cerrada["huella"]} {variantes.ruta_para_json(version)}')


# ---------------------------------------------------------------- variante

class Render:
    """What the stages of one variant's render from a recipe share."""

    def __init__(self, args, ruta_v, variante, ruta_r, receta, letra):
        self.args, self.ruta_v, self.variante, self.ruta_r, self.receta, self.letra = \
            args, ruta_v, variante, ruta_r, receta, letra
        self.mapa = recetas.mapa_de_variante(variante)
        self.slug = variante['slug_edicion']
        self.trabajo = carpeta(self.slug, crear=True)
        self.ajustes = variante.get('ajustes') or {}
        self.previa = not args.entregar
        self.etapas = {}
        # The title this variant draws: the recipe's, or its hook field's when the person changed it after the body
        # edit (§6.3 of the design), with the warning that says so.
        self.titulo, self.aviso_de_titulo = recetas.titulo_de_variante(receta, letra, self.ajustes.get('texto_gancho'))

    def ruta(self, nombre):
        return self.trabajo / nombre

    def salida(self, etapa, k):
        return variantes.ruta_desde_json(self.etapas[etapa]['salidas'][k])

    def palabras(self):
        """(words as mg_reel's anchors see them, index of the body's first word, subs/palabras.json) of this cut."""
        palabras_json = leer_json(self.ruta('subs/palabras.json'), 'correr subs.py palabras')
        lista = recetas.cargar_palabras(self.ruta('subs/palabras-corregidas.json'))
        return lista, recetas.inicio_del_cuerpo(lista, palabras_json['tramos'], self.mapa), palabras_json


def etapa_fuente(r):
    cmd_fuente(argparse.Namespace(slug=r.slug, video=None, desde=None, hasta=None, velocidad=None, saturacion=None,
                                  temperatura=None, zoom=None, variante=str(r.ruta_v), imagen=None, rehacer=True))
    return [r.ruta(f'{r.slug}-fuente.mp4'), r.ruta('encuadre.json')]


def etapa_corte(r):
    fuente = r.ruta(f'{r.slug}-fuente.mp4')
    correr_herramienta([EDITAR, 'analyze', '--slug', r.slug, fuente], 'editar.py analyze')
    duracion = float(leer_json(r.ruta('trabajo.json'), 'el análisis del corte')['archivos'][0]['duracion'])
    sacar = recetas.cortes_de_variante(r.receta, r.mapa, duracion)
    ruidos = recetas.ruidos_de_variante(r.receta, r.mapa, duracion)
    # The noise cuts go as noise, not as content: the refine adjusts their edges, as when the engine finds them.
    escribir_json(r.ruta('cortes.json'), {'archivos': [{'sacar': sacar, **({'ruidos_decididos': ruidos} if ruidos else {})}],
                                          'refinar': True})
    print(f'  {len(sacar)} cortes de la receta en esta variante, con los {recetas.numero(recetas.COLA_DE_AIRE)} s de aire del '
          f'final' + (f', y {len(ruidos)} de ruido' if ruidos else ''), flush=True)
    correr_herramienta([EDITAR, 'build', '--slug', r.slug], 'editar.py build')
    correr_herramienta([SUBS, 'palabras', '--slug', r.slug], 'subs.py palabras')
    correr_herramienta([EDITAR, 'render', '--slug', r.slug, '--verify'], 'editar.py render')
    cmd_ensamblar(argparse.Namespace(slug=r.slug, subtitulos=False, base_animar=True))
    return [r.ruta('trabajo.json'), r.ruta('cortes.json'), r.ruta(f'{r.slug}.mp4'), r.ruta('subs/palabras.json'),
            r.ruta('subs/texto.json'), r.ruta(f'{r.slug}-base-animar.mp4')]


def etapa_texto(r):
    palabras_json = leer_json(r.ruta('subs/palabras.json'), 'correr subs.py palabras')
    if not (r.receta.get('texto') or {}).get('palabras'):
        raise Parar('La receta todavía no tiene el texto del cuerpo. La primera vista previa de la piloto va con --hasta '
                    'corte; después se copia su subs/texto.json a subs/texto-corregido.json, se corrige y se corre reel.py '
                    'receta texto.')
    textos, problema, parecido = recetas.trasplantar(r.receta, r.mapa, palabras_json, subs.normalize)
    oidos = max((int(w['tramo']) for w in palabras_json.get('palabras') or []), default=-1) + 1
    if any(t.strip() for t in textos[oidos:]):
        problema = problema or 'la receta pone palabras después de lo último que se oye en esta variante'
    escribir_json(r.ruta('subs/texto-corregido.json'), textos[:max(oidos, 1)])
    print(f'  el texto de la receta, puesto en {len(textos)} tramos; el parecido más bajo con lo que oyó Whisper: '
          f'{recetas.numero(parecido)}', flush=True)
    if problema:
        raise recetas.NoSaleSola('texto_no_coincide', problema, 'texto')
    correr_herramienta([SUBS, 'alinear', '--slug', r.slug], 'subs.py alinear')
    return [r.ruta('subs/texto-corregido.json'), r.ruta('subs/palabras-corregidas.json')]


def etapa_encuadre(r):
    lista, inicio, palabras_json = r.palabras()
    zooms = recetas.resolver_zooms(r.receta.get('zooms'), lista, inicio, palabras_json['tramos'])
    encuadre = leer_json(r.ruta('encuadre.json'), 'correr reel.py fuente')
    zoom_sello = float((encuadre.get('sello') or {}).get('zoom') or 1.0)
    menton, tope = encuadre.get('menton_y'), linea_de_subtitulos()
    for segundo, zoom in zooms:
        if zoom * zoom_sello > trailer.ZOOM_MAXIMO + 1e-9:
            raise recetas.NoSaleSola('encuadre_rechazado', f'el zoom {recetas.numero(zoom)} sobre el '
                                                           f'{recetas.numero(zoom_sello)} del sello pasa '
                                                           f'{recetas.numero(trailer.ZOOM_MAXIMO)} sobre la persona', 'encuadre')
        if menton is not None and trailer.menton_con_zoom(menton, zoom) >= tope:
            raise recetas.NoSaleSola('encuadre_rechazado', f'con el zoom {recetas.numero(zoom)} desde '
                                                           f'{recetas.segundos(segundo, 2)} s el mentón baja a '
                                                           f'y={trailer.menton_con_zoom(menton, zoom)} y el subtítulo arranca '
                                                           f'en y={tope:.0f}', 'encuadre')
    escribir_json(r.ruta('encuadre.json'), dict(encuadre, zooms=zooms))
    cola = trailer.COLA if (r.ajustes.get('llamado') or 'ninguno') != 'ninguno' else 0.0
    cmd_encuadrar(argparse.Namespace(slug=r.slug, cola=cola, forzar=True))
    shutil.copyfile(r.ruta(f'{r.slug}-encuadrado.mp4'), r.ruta(f'{r.slug}-encuadrado-limpio.mp4'))
    return [r.ruta(f'{r.slug}-encuadrado-limpio.mp4'), r.ruta('encuadre.json')]


def etapa_insertos(r):
    lista, inicio, _palabras_json = r.palabras()
    resueltos = recetas.resolver_insertos(r.receta.get('insertos'), lista, inicio)
    try:
        lineas = insertos.hornear(r.ruta(f'{r.slug}-encuadrado-limpio.mp4'), r.ruta(f'{r.slug}-encuadrado.mp4'), resueltos,
                                  r.ruta('insertos'))
    except insertos.ErrorDeInserto as error:
        raise Parar(str(error)) from error
    print('\n'.join(lineas) if lineas else '  sin insertos: el clip queda como está', flush=True)
    return [r.ruta(f'{r.slug}-encuadrado.mp4')]


def cuadro_rgb(video, segundo):
    """One frame of a video, as an H x W x 3 RGB array."""
    resultado = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{segundo:.3f}', '-i', str(video), '-frames:v', '1',
                                '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True)
    if resultado.returncode != 0 or len(resultado.stdout) != W * H * 3:
        raise Parar(f'No pude leer el cuadro de {segundo:.2f} s de {Path(video).name}.')
    return np.frombuffer(resultado.stdout, dtype=np.uint8).reshape(H, W, 3)


def medir_cajas(r, render, plan):
    """Where each chest graphic falls on a render of the graphics: at the middle of its window, the frame of the
    render against the same frame of the clip it was drawn on (receta.caja_de_diferencia)."""
    meta = leer_json(r.ruta('mg/proyecto/meta.json'), 'correr reel.py armar')
    ventanas = {nombre: [float(t0), float(t1)] for t0, t1, nombre in meta.get('ventanas') or []}
    clip = r.ruta(f'{r.slug}-encuadrado.mp4')
    cajas = {}
    for overlay in plan.get('overlays') or []:
        if overlay.get('tipo') not in recetas.TIPOS_PECHO:
            continue
        nombre = recetas.nombre_de_ventana(overlay)
        if nombre not in ventanas:
            continue
        t0, t1 = ventanas[nombre]
        medio = (t0 + t1) / 2
        caja = recetas.caja_de_diferencia(cuadro_rgb(clip, medio), cuadro_rgb(render, medio))
        if caja is not None:
            cajas[nombre] = caja
    return {'render': variantes.ruta_para_json(render), 'render_sha256': variantes.huella_de(render), 'cajas': cajas,
            'ventanas': {nombre: ventanas[nombre] for nombre in cajas}, 'hecha_en': variantes.ahora()}


def etapa_graficos(r):
    titulo = r.titulo
    problemas = recetas.problemas_de_titulo(titulo, r.letra)
    if problemas:
        raise recetas.NoSaleSola('titulo_no_entra', problemas[0], 'graficos')
    if r.aviso_de_titulo:
        print(f'  AVISO: {r.aviso_de_titulo}', flush=True)
    lista, inicio, _palabras_json = r.palabras()
    plan = recetas.resolver_plan(r.receta['plan'], lista, inicio, titulo=titulo, palabra=r.ajustes.get('palabra'),
                                 llamado=r.ajustes.get('llamado') or 'ninguno')
    r.ruta('mg').mkdir(exist_ok=True)
    escribir_json(r.ruta('mg/plan.json'), plan)
    cmd_armar(argparse.Namespace(slug=r.slug))
    cmd_lint(argparse.Namespace(slug=r.slug))
    if r.previa:
        cmd_snapshot(argparse.Namespace(slug=r.slug, at=None))
    patron = re.compile(re.escape(r.slug) + r'-mg-v(\d+)\.mp4')
    antes = {p.name for p in r.trabajo.glob(f'{r.slug}-mg-v*.mp4') if patron.fullmatch(p.name)}
    cmd_render(argparse.Namespace(slug=r.slug))
    nuevos = [p for p in r.trabajo.glob(f'{r.slug}-mg-v*.mp4') if patron.fullmatch(p.name) and p.name not in antes]
    if len(nuevos) != 1:
        raise Parar('No encontré el render nuevo de los gráficos.')
    render = nuevos[0]
    medicion = medir_cajas(r, render, plan)
    escribir_json(r.ruta(RECETA_CAJAS), medicion)
    encuadre = leer_json(r.ruta('encuadre.json'), 'correr reel.py fuente')
    resueltos = recetas.resolver_insertos(r.receta.get('insertos'), lista, inicio)
    print(f'  el mentón de esta variante está en y={encuadre.get("menton_y")}; los gráficos del pecho, medidos en el render:')
    for nombre, caja in medicion['cajas'].items():
        print(f'    «{nombre}»: y {caja[1]}–{caja[3]}, x {caja[0]}–{caja[2]}')
    problemas = recetas.problemas_de_geometria(cajas=medicion['cajas'], ventanas=medicion['ventanas'],
                                               menton=encuadre.get('menton_y'), zooms=encuadre.get('zooms'),
                                               insertos=resueltos, linea=linea_de_subtitulos(),
                                               zoom_maximo=trailer.ZOOM_MAXIMO)
    if problemas:
        raise recetas.NoSaleSola(problemas[0][0], problemas[0][1], 'graficos')
    ocultar = rangos_para_ocultar(plan, r.ruta('mg/proyecto'))
    correr_herramienta([SUBS, 'capturar', '--slug', r.slug, '--formato', FORMATO_SUBS]
                       + (['--ocultar', ocultar] if ocultar else []), 'subs.py capturar')
    cmd_terminar(argparse.Namespace(slug=r.slug, video=str(render), forzar=True))
    final = render.with_name(render.stem + '-nivelado-subs.mp4')
    return [r.ruta('mg/plan.json'), render, final, r.ruta(RECETA_CAJAS)]


def etapa_musica(r):
    terminado = r.salida('graficos', 2)
    cmd_musica(argparse.Namespace(slug=r.slug, video=str(terminado), tema=None, inicio=None, lu_bajo_la_voz=None,
                                  sin_musica=False, variante=str(r.ruta_v), forzar=True))
    if isinstance(r.ajustes.get('musica'), dict):
        con_musica = terminado.with_name(terminado.stem + '-musica.mp4')
        if not con_musica.exists():
            raise Parar(f'reel.py musica no dejó {rel(con_musica)}.')
        return [con_musica]
    return [terminado]


ETAPA = {'fuente': etapa_fuente, 'corte': etapa_corte, 'texto': etapa_texto, 'encuadre': etapa_encuadre,
         'insertos': etapa_insertos, 'graficos': etapa_graficos, 'musica': etapa_musica}


def escribir_resultado(r, resultado, **datos):
    escribir_json(r.ruta(RECETA_RESULTADO), {
        'resultado': resultado, 'codigo': datos.get('codigo'), 'motivo': datos.get('motivo'), 'etapa': datos.get('etapa'),
        'duracion_s': datos.get('duracion_s'), 'archivo': datos.get('archivo'),
        'receta': {'huella': r.receta.get('huella'), 'archivo': variantes.ruta_para_json(r.ruta_r)},
        'hecho_en': variantes.ahora()})


def fallo_de_receta(caso, receta):
    """`receta_fallo` of a variant: why the recipe could not render it alone, when, and which version tried."""
    return {'codigo': caso.codigo, 'motivo': caso.motivo, 'etapa': caso.etapa, 'cuando': variantes.ahora(),
            'huella': receta.get('huella')}


def cmd_variante(args):
    """One variant rendered from its body's recipe: the preview of the body edit (the open receta.json), or the
    delivery from a closed version (--entregar). Exit 4 when the recipe cannot render it alone (receta.NoSaleSola):
    with --entregar it writes why in the variant's state (`receta_fallo`) and leaves its edit and files as they were.
    Exit 3 with --entregar when there is nothing new to deliver (receta.SinCambios): nothing is rendered or written."""
    if args.entregar and args.hasta:
        raise Parar('--entregar entrega el reel terminado: no va con --hasta.')
    ruta_v, variante = variante_por_ruta(args.variante)
    ruta_r, receta = receta_de(args.receta)
    problemas = recetas.validar_forma(receta)
    if problemas:
        raise Parar('La receta no es válida:\n  ' + '\n  '.join(problemas))
    if receta.get('estado') == 'cerrada' and recetas.huella_receta(receta) != receta.get('huella'):
        raise Parar(f'{rel(ruta_r)} no coincide con su huella: una versión cerrada no se edita (reel.py receta preparar '
                    'reabre la receta del cuerpo).')
    if args.entregar and receta.get('estado') != 'cerrada':
        raise Parar('Una variante se entrega desde una versión cerrada de la receta (historial/<huella>.json): la receta '
                    'abierta es para la vista previa de la edición del cuerpo.')
    letra = comprobar_variante_de_receta(variante, receta)
    receta = sincronizar_ganchos(receta, carpeta_de_la_receta(ruta_r) / 'analisis')
    r = Render(args, ruta_v, variante, ruta_r, receta, letra)
    huella_entrada = recetas.huella_de_entrada(receta, variante, r.titulo) if args.entregar else None
    if args.entregar:
        edicion = variante.get('edicion') or {}
        entrega = edicion.get('entrega') or {}
        archivo = variantes.ruta_desde_json(entrega['archivo']) if entrega.get('archivo') else None
        actual = variantes.huella_de(archivo) if archivo is not None and archivo.is_file() else None
        if recetas.sin_cambios(edicion, huella_entrada, actual):
            raise recetas.SinCambios(f'la versión v{entrega.get("version")} de {variante["id"]} ya salió de esta receta '
                                     f'({(receta.get("huella") or "")[:16]}), con esta fuente y estos ajustes, y su archivo '
                                     f'sigue igual ({entrega["archivo"]}). No se renderiza ni se escribe nada.')
    nuevas = recetas.huellas_de_etapas(receta, variante, letra)
    ruta_etapas = r.ruta(RECETA_ETAPAS)
    r.etapas = _json_opcional(ruta_etapas) or {}
    faltan = {etapa for etapa, hecha in r.etapas.items() if etapa_alterada(hecha)}
    a_correr = recetas.etapas_a_correr(nuevas, r.etapas, faltan, args.forzar, args.hasta)
    version = f'versión {receta["huella"][:16]}' if receta.get('huella') else 'abierta'
    print(f'== {variante["id"]} desde la receta del cuerpo {receta["idea"]} ({version}) ==', flush=True)
    ultima = recetas.ETAPAS.index(args.hasta) if args.hasta else len(recetas.ETAPAS) - 1
    actual = None
    try:
        for etapa in recetas.ETAPAS[:ultima + 1]:
            if etapa not in a_correr:
                print(f'-- {etapa}: lo que lee no cambió, no corre', flush=True)
                continue
            actual = etapa
            for despues in recetas.ETAPAS[recetas.ETAPAS.index(etapa):]:
                r.etapas.pop(despues, None)
            escribir_json(ruta_etapas, r.etapas)
            print(f'\n-- {etapa} --', flush=True)
            salidas = ETAPA[etapa](r)
            r.etapas[etapa] = {'huella': nuevas[etapa], 'salidas': [variantes.ruta_para_json(s) for s in salidas],
                               'archivos': {variantes.ruta_para_json(s): firma_de_archivo(s) for s in salidas
                                            if Path(s).name not in COMPARTIDOS},
                               'hecha_en': variantes.ahora()}
            escribir_json(ruta_etapas, r.etapas)
        actual = None
        if args.hasta and args.hasta != recetas.ETAPAS[-1]:
            escribir_resultado(r, 'previa', etapa=args.hasta)
            print(f'\nVista previa de {variante["id"]} hasta la etapa {args.hasta}, en {rel(r.trabajo)}.')
            if args.hasta == 'corte':
                print(f'Se miran hoja-fuente.jpg, cortes-aplicados.txt (los cortes con sonido en el borde los dijo build) y '
                      'subs/repeticiones.txt. Siguiente: copiar subs/texto.json a subs/texto-corregido.json, corregirlo y '
                      f'correr reel.py receta texto --variante {variantes.ruta_para_json(ruta_v)} --receta {rel(ruta_r)}.')
            return
        final = r.salida('musica', -1)
        hecho = asm().probar(final)
        duracion = round(hecho['duracion_video'], 3)
        if args.entregar:
            actual = 'entrega'
            entregar_variante(argparse.Namespace(slug=r.slug, video=str(final), nivel=variante['nivel'], variante=str(ruta_v),
                                                 receta={'ruta': ruta_r, 'datos': receta, 'mapa': r.mapa,
                                                         'huella_entrada': huella_entrada,
                                                         'aviso_de_titulo': r.aviso_de_titulo}), final, hecho)
            escribir_resultado(r, 'entregada', duracion_s=duracion, archivo=variantes.ruta_para_json(final))
            return
        escribir_resultado(r, 'previa', duracion_s=duracion, archivo=variantes.ruta_para_json(final))
        tope = float((receta.get('estimacion') or {}).get('tope_s') or recetas.TOPE_S)
        print(f'\nVista previa de {variante["id"]}: {rel(final)} ({recetas.segundos(duracion)} s; el reel no pasa de '
              f'{recetas.numero(tope)} s). No se entregó.')
        print(f'Se mira la hoja de contacto, {rel(r.ruta("mg/proyecto/snaps/contact-sheet.jpg"))}, y cuatro cuadros del reel.')
    except recetas.NoSaleSola as caso:
        escribir_resultado(r, 'no_sale_sola', codigo=caso.codigo, motivo=caso.motivo, etapa=caso.etapa)
        if args.entregar:
            # Why, in the variant's state, for the worker (which hands it to a Claude edit) and for the card. Its edit,
            # its delivered reels and its verdict are not touched.
            variantes.registrar_fallo_receta(ruta_v, fallo_de_receta(caso, receta))
        raise
    except (Parar, config.ConfigError, RuntimeError, ValueError, SystemExit) as problema:
        escribir_resultado(r, 'error', motivo=str(problema), etapa=actual)
        raise


# ---------------------------------------------------------------- CLI

def main():
    parser = argparse.ArgumentParser(description='El reel vertical de editar-reel-low, mid y full.')
    sub = parser.add_subparsers(dest='comando', required=True)

    def con_slug(nombre, ayuda):
        c = sub.add_parser(nombre, help=ayuda)
        c.add_argument('--slug', required=True, help='la carpeta de trabajo en workspace/editar/')
        return c

    c = con_slug('fuente', 'la grabación vertical como fuente del corte: 1080x1920, 30 fps, la cámara a cuadro lleno')
    c.add_argument('--video', default=None, help='la grabación vertical de OBS (con --variante, su fuente.archivo)')
    c.add_argument('--desde', type=float, default=None, help='segundo de la grabación donde empieza el reel')
    c.add_argument('--hasta', type=float, default=None, help='segundo de la grabación donde termina el reel')
    c.add_argument('--velocidad', type=float, default=None, help='1.1 en editar-reel-full (default: 1.0)')
    c.add_argument('--saturacion', type=float, default=None,
                   help=f'saturación del sello, de {sello.SATURACION[0]:g} a {sello.SATURACION[1]:g} (default: 1)')
    c.add_argument('--temperatura', type=float, default=None,
                   help=f'temperatura del sello en Kelvin, de {sello.TEMPERATURA[0]} a {sello.TEMPERATURA[1]} '
                        f'(default: {sello.TEMPERATURA_NEUTRA}, neutra)')
    c.add_argument('--zoom', type=float, default=None,
                   help=f'zoom base del sello hacia la cara, de {sello.ZOOM[0]:g} a {sello.ZOOM[1]:g} (default: 1)')
    c.add_argument('--variante', default=None,
                   help='modo panel: el variante.json de la variante; la grabación, la velocidad y el sello salen de ahí')
    c.add_argument('--imagen', default=None, help='x,y,ancho,alto de la imagen de la cámara, si cropdetect falla')
    c.add_argument('--rehacer', action='store_true', help='reemplaza la fuente (obliga a volver a analizar)')
    c.set_defaults(func=cmd_fuente)

    c = con_slug('ensamblar', 'ensamblar.py con el formato del reel (1080x1920, -14 LUFS)')
    modo = c.add_mutually_exclusive_group(required=True)
    modo.add_argument('--subtitulos', action='store_true', help='editar-reel-low: el reel con subtítulos')
    modo.add_argument('--base-animar', action='store_true', help='mid y full: la base para los gráficos')
    c.set_defaults(func=cmd_ensamblar)

    c = con_slug('encuadrar', 'los zooms de encuadre.json y la cola congelada de la placa final')
    c.add_argument('--cola', type=float, default=trailer.COLA,
                   help=f'segundos de cuadro congelado al final (default: {trailer.COLA}, la del tráiler)')
    c.add_argument('--forzar', action='store_true', help='reemplaza un encuadrado anterior')
    c.set_defaults(func=cmd_encuadrar)

    for nombre, funcion, ayuda in (('armar', cmd_armar, 'mg_reel.py armar con mg/plan.json'),
                                   ('lint', cmd_lint, 'mg_reel.py lint'),
                                   ('render', cmd_render, 'mg_reel.py render, a <slug>-mg-vN.mp4')):
        c = con_slug(nombre, ayuda)
        c.set_defaults(func=funcion)
    c = con_slug('snapshot', 'mg_reel.py snapshot: la hoja de contacto')
    c.add_argument('--at', default=None, help='segundos separados por comas')
    c.set_defaults(func=cmd_snapshot)

    c = con_slug('terminar', 'verifica el render, nivela el sonido y quema los subtítulos')
    c.add_argument('--video', required=True, help='el render de mg_reel (<slug>-mg-vN.mp4)')
    c.add_argument('--forzar', action='store_true', help='reemplaza las salidas anteriores de este paso')
    c.set_defaults(func=cmd_terminar)

    c = con_slug('nivelar', 'terminar sin los subtítulos: verifica el render contra su clip y nivela el sonido')
    c.add_argument('--video', required=True, help='el render (de mg_reel, con los efectos de sonido)')
    c.add_argument('--referencia', default=None,
                   help='el clip sobre el que se dibujó el render: se comparan cuadros, formato y sincronía')
    c.add_argument('--forzar', action='store_true', help='reemplaza un nivelado anterior')
    c.set_defaults(func=cmd_nivelar)

    c = sub.add_parser('temas', help='los temas de MUSICA_DIR, con lo que dice su musica.json de cada uno')
    c.set_defaults(func=cmd_temas)

    c = con_slug('musica', 'el reel terminado con un tema de MUSICA_DIR bajo la voz, nivelado y verificado')
    c.add_argument('--video', required=True, help='el reel terminado (de ensamblar en low, de terminar en mid y full)')
    c.add_argument('--tema', default=None, help='el archivo de MUSICA_DIR (reel.py temas los lista)')
    c.add_argument('--inicio', type=float, default=None,
                   help='segundo del tema donde arranca la música (default: el de musica.json, o su primer sonido)')
    c.add_argument('--lu-bajo-la-voz', type=float, default=None,
                   help=f'cuánto por debajo de la voz va la música (default: {musica.LU_BAJO_LA_VOZ:g} LU)')
    c.add_argument('--sin-musica', action='store_true', help='el reel sale sin música: no se toca')
    c.add_argument('--variante', default=None,
                   help='modo panel: el variante.json de la variante; el tema sale de su ajustes.musica')
    c.add_argument('--forzar', action='store_true', help='reemplaza un reel con música anterior')
    c.set_defaults(func=cmd_musica)

    c = con_slug('entregar', 'copia el reel terminado a su carpeta de instagram/, sin pisar nada')
    c.add_argument('--video', required=True, help='el reel terminado')
    c.add_argument('--nivel', required=True, choices=('low', 'mid', 'full'))
    destino = c.add_mutually_exclusive_group()
    destino.add_argument('--reel', default=None, help='workspace/instagram/<AAAA-MM-DD>-<slug>/')
    destino.add_argument('--variante', default=None,
                         help='modo panel: el variante.json de la variante; el reel va a su carpeta y el '
                              'resultado de la edición queda en su estado')
    c.set_defaults(func=cmd_entregar)

    c = con_slug('fallo', 'modo panel: deja la variante con error y el motivo, sin entregar nada')
    c.add_argument('--variante', required=True, help='el variante.json de la variante')
    c.add_argument('--motivo', required=True, help='por qué no se entregó')
    c.set_defaults(func=cmd_fallo)

    c = sub.add_parser('receta', help='la receta del cuerpo de un lote: la edición de un cuerpo, una vez para todas sus '
                                      'variantes')
    acciones = c.add_subparsers(dest='accion', required=True)
    a = acciones.add_parser('preparar', help='elige la piloto, analiza el cuerpo a 1,0× y deja la receta abierta')
    a.add_argument('--variante', required=True, help='el variante.json de cualquier variante del cuerpo')
    a.add_argument('--tope-s', type=float, default=recetas.TOPE_S,
                   help=f'lo más que dura un reel, en segundos (default: {recetas.TOPE_S}, el REEL_CAP_S del panel)')
    a.add_argument('--nota', default=None,
                   help='lo que pide un arreglo del cuerpo: queda como la nota de la receta y de la versión que cierre')
    a.set_defaults(func=cmd_receta_preparar)
    a = acciones.add_parser('palabras', help='las palabras del cuerpo (o de un gancho) entre dos segundos de su toma')
    a.add_argument('--receta', required=True, help='la receta.json del cuerpo')
    a.add_argument('--desde', type=float, default=0.0, help='segundo de la toma')
    a.add_argument('--hasta', type=float, default=1e9, help='segundo de la toma')
    a.add_argument('--gancho', default=None, help='la letra de un gancho, en vez del cuerpo')
    a.set_defaults(func=cmd_receta_palabras)
    a = acciones.add_parser('ubicar', help='un segundo del reel de una variante, en segundos de su toma')
    a.add_argument('--variante', required=True, help='el variante.json de la variante')
    a.add_argument('--segundo', type=float, required=True, help='segundo del reel entregado')
    a.set_defaults(func=cmd_receta_ubicar)
    a = acciones.add_parser('texto', help='el texto corregido de una vista previa, a la receta')
    a.add_argument('--variante', required=True, help='el variante.json de la variante que se previsualizó (la piloto)')
    a.add_argument('--receta', required=True, help='la receta.json abierta del cuerpo')
    a.set_defaults(func=cmd_receta_texto)
    for nombre, funcion, ayuda in (('validar', cmd_receta_validar, 'revisa la receta contra sus variantes y la piloto'),
                                   ('cerrar', cmd_receta_cerrar, 'valida, toma la huella y deja la versión en historial/')):
        a = acciones.add_parser(nombre, help=ayuda)
        a.add_argument('--receta', required=True, help='la receta.json del cuerpo, o la propia de una variante')
        a.set_defaults(func=funcion)
    a = acciones.add_parser('copiar', help='la receta propia de una variante: una copia de la del cuerpo que sirve solo '
                                           'para ella')
    a.add_argument('--variante', required=True, help='el variante.json de la variante')
    a.add_argument('--receta', default=None,
                   help='la versión cerrada del cuerpo que se copia (default: la que nombra su receta_fallo, o la actual)')
    a.add_argument('--rehacer', action='store_true', help='reemplaza una receta propia copiada de otra versión')
    a.set_defaults(func=cmd_receta_copiar)

    c = sub.add_parser('variante', help='una variante desde la receta de su cuerpo: la vista previa o la entrega')
    c.add_argument('--variante', required=True, help='el variante.json de la variante')
    c.add_argument('--receta', required=True,
                   help='la receta.json abierta (vista previa) o una versión cerrada de su historial/ (entrega); también '
                        'la receta propia de la variante')
    c.add_argument('--entregar', action='store_true', help='entrega el reel en la carpeta de la variante')
    c.add_argument('--hasta', default=None, choices=recetas.ETAPAS, help='corre hasta esa etapa y para')
    c.add_argument('--forzar', action='store_true', help='corre todas las etapas aunque no haya cambiado nada')
    c.set_defaults(func=cmd_variante)

    args = parser.parse_args()
    try:
        args.func(args)
    except recetas.NoSaleSola as caso:
        print(f'NO SALE SOLA ({caso.codigo}, etapa {caso.etapa}): {caso.motivo}', file=sys.stderr)
        return 4
    except recetas.SinCambios as caso:
        print(f'SIN CAMBIOS: {caso}')
        return 3
    except (Parar, config.ConfigError, RuntimeError, ValueError) as problema:
        print(problema, file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print('\nCortado a mano.', file=sys.stderr)
        return 130
    return 0


if __name__ == '__main__':
    sys.exit(main())
