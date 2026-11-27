#!/usr/bin/env python3
"""
Burned-in subtitles with the approved look of the brand, on top of our own cut.

The look is a CSS mould (the brand font, Montserrat ExtraBold in the starting theme, white, a soft three-layer
text-shadow and no hard outline), drawn by Chrome through Playwright, one transparent PNG
per subtitle, and ffmpeg overlays them. An ASS file cannot draw that shadow: the
closest it gets is an outline, and it looks hard. These subtitles were approved
on the welcome video of the resources folder on 2026-11-02 («los subs están
bien») and kept them on the animated intro of "construís con IA" on 2026-11-03.
A "cine" colour grade and a vignette were rejected: this tool only draws
subtitles, it never touches the colours of the video.

THE WORDS. Whisper over the whole file merges repeated takes and misplaces
their words around the splices (it has been seen writing "Tienes más" eight
times in a row). So each kept segment of the cut is transcribed alone, padded with
0.3 s of silence, and moved to the edited timeline with the render's own frame
rounding (editar.cuantizar: round(t * fps)), so every word lands on the frames
the render kept. The glossary (Reglas → Palabras in the panel, glosario.py) is
applied to each segment's words as they are transcribed, once, and palabras.json
says which one (`glosario`). A person then corrects the text (subs/texto-corregido.json,
one string per segment) and `alinear` puts it back on the timed words: only
spelling, names and voseo, never a word the audio does not say. What only this
video needs goes in its subs/terminos.json, which `capturar` applies on top.

THE LAYOUT, for 16:9 at 2560x1440 (FORMATOS): the mould's CSS at 60 px in a
1920x1080 design, captured at 4/3; the centre of the line at y=1290, lower than
the mould's, so it clears the last item of a list; the strip from y=1160 to the
bottom; up to 4 words or 30 characters per subtitle. Under the name lower third
(--derecha) the subtitles go to the right and shorter, 3 words or 18
characters; inside a full-screen window (--ocultar) there are none; a
subtitle shorter than MIN_CUE joins the one before it. A vertical reel uses the
9:16 entry of FORMATOS, with its own design size, font size, centre and strip:
nothing else assumes 16:9.

A screen recording with the camera in a column ("16:9-columna", the split scene
of OBS) keeps the subtitles inside the camera column, over the chest, so they
never cover the screen; a stretch at full camera inside it (--centro) goes back
to the full-width line.

    palabras  transcribe each kept segment alone, on the edited timeline; flag repeats
    alinear   the hand-corrected text on top of the timed words
    capturar  one PNG per subtitle, the ffconcat list and cues.json
    quemar    overlay the strip on a video (NVENC CQ 17, audio copied), verify; --entregar delivers

editar-yt-mid burns them with `quemar`, over the animated video, and so do
editar-reel-mid and editar-reel-full, over the reel with its motion graphics,
and editar-yt-full, in its own layout (16:9-pildora, the dopamínica's).
editar-yt-low and editar-reel-low do not use `quemar`: ensamblar.py
--subtitulos overlays the same PNGs on the body inside the delivery encode, so
they cost no extra generation.

The overlay goes with format=yuv420, in `quemar` as in ensamblar.py. With
format=auto, ffmpeg 9.0.1 negotiates RGBA for the whole frame and takes it from
YUV to RGB and back, subtitle or not (ensamblar.py, SUBTITULOS). Measured on
2026-11-06 over the animated intro of "construís con IA" (301 s), outside the
subtitle strip, against the input: see CALIDAD_NVENC.

Everything lands in workspace/editar/<slug>/subs/, next to the cut. The
only write outside the repository is `quemar --entregar`, the copy to
EDITADOS_DIR, which never replaces a file.

Usage (from the repository root):
    python tools/subs/subs.py palabras --slug <slug>
    python tools/subs/subs.py alinear --slug <slug>
    python tools/subs/subs.py capturar --slug <slug> --derecha 154.1-163.5 --ocultar 32.1-39.2,206.3-213.1
    python tools/subs/subs.py capturar --slug <slug> --formato 16:9-columna --centro 1063.2-1127
    python tools/subs/subs.py capturar --slug <slug> --formato 9:16 --ocultar 2.35-3.88
    python tools/subs/subs.py quemar --slug <slug> --video <video-animado.mp4>
"""

import argparse
import base64
import difflib
import hashlib
import html
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import unicodedata
from datetime import datetime
from pathlib import Path

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, 'reconfigure'):
        _stream.reconfigure(encoding='utf-8')

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
sys.path.insert(0, str(TOOLS / 'presentacion'))
sys.path.insert(1, str(TOOLS / 'transcribir'))
sys.path.insert(2, str(TOOLS))
import studio_config  # noqa: E402  the brand colours and the layout of the recording

import config  # noqa: E402  presentacion/config.py: machine folders and the editing engine, loaded by path
import glosario  # noqa: E402  transcribir/glosario.py: what Whisper writes wrong, from brand/glosario.json
import medir  # noqa: E402  presentacion/medir.py: loudness and the delivery tolerances, for every video quemar delivers

_FONT_NAME, FONT = studio_config.display_font()
"""The brand font (`fonts.display_file` of brand/brand.json; with the starting theme,
Montserrat ExtraBold, which armar-clips ships under the SIL OFL 1.1, clips/assets/OFL.txt).
It is embedded in the page as base64: Chrome refuses a file:/// font from
set_content and falls back to Arial without a word (seen on 2026-11-02)."""

FONT_FAMILY = 'Montserrat' if studio_config.display_font_is_default() else 'StudioDisplay'
"""The CSS family the page gives that file. It is a name inside the page only: the
file is what decides the letter, at weight 800."""

TRANSCRIBE = TOOLS / 'transcribir' / 'transcribir.py'

SAMPLE_RATE = 16000
PAD = 0.3
"""Seconds of silence around each segment before transcribing it alone, so
Whisper does not clip its first and last words (palabras_cuerpo.py, 2026-11-02)."""

MIN_CUE = 0.3
"""A subtitle left shorter than this (in seconds) is a flash: it joins the one
before it when they touch on the same side ("founder de Acme" + "AI,"),
or goes. Set on the approved intro of 2026-11-03."""

DESIGN_FONT = 86
"""The font size of the mould. Padding, text width and shadow scale with
size / 86."""

FORMATOS = {
    '16:9': {
        'design': (1920, 1080),
        'font_size': 60,
        'centre': 1290 * 1080 / 1440,
        'strip': (870, 1080),
        'group': (4, 30),
        'group_right': (3, 18),
        'right_padding': 112,
    },
    '16:9-columna': {
        'design': (1920, 1080),
        'font_size': 60,
        'centre': 1290 * 1080 / 1440,
        'strip': (870, 1080),
        'group': (3, 18),
        'group_full': (4, 30),
        'group_right': (3, 18),
        'right_padding': 112,
        'column': studio_config.camera_column(1920),
        'column_padding': 30,
    },
    '9:16': {
        'design': (1080, 1920),
        'font_size': 53,
        'centre': 1541,
        'strip': (1440, 1920),
        'group': (3, 18),
        'max_width': 840,
    },
    '16:9-pildora': {
        'design': (1920, 1080),
        'font_size': 86,
        'centre': 851,
        'strip': (780, 1080),
        'group': (4, 28),
        'pildora': True,
    },
}
"""Layouts, in CSS pixels of the design; the capture scales them to the video
width (2560 / 1920 = 4/3 at 1440p).

16:9, approved on 2026-11-02 and 2026-11-03: 60 px; the centre of
the line at 1290 of 1440 (the mould had 851 of 1080, 79 %, which collided with
the last item of the lists); the captured strip from 870 to 1080 (1160 to 1440
at 1440p, whole pixels at 4/3); 4 words or 30 characters per subtitle, the
mould's grouping; 3 or 18 under the lower third, right-aligned 112 px from the
edge (150 at 1440p, rounded as in the approved capture).

16:9-columna, for the split scene of OBS (the screen on the left, the camera in
a column on the right from x=1410 of 2560 to the edge; measured on the bodies
of 21/10/2026 and 02/11/2026, the same scene): the same letter, shadow, centre
and strip, but the line is centred in the camera column, over the chest, with
30 px of air on each side, and shorter, 3 words or 18 characters, the grouping
the narrow lower-third side already uses. The full-width line of 16:9 crosses
the edge between screen and camera and covers the bottom of the screen
(checked on frames of the body of 02/11/2026). `group_full` is the grouping of
the stretches at full camera (--centro), which go back to the full-width line.

9:16, for a vertical reel at 1080x1920 (editar-reel-*): the mould's letter and
shadow at the size and place of the vertical subtitles already in production,
the ones montar.py burns in the clips of armar-clips and in the trailer approved
on 2026-10-29 (ASS size 78, 340 px from the bottom). Measured on 2026-11-06 on
that trailer: "lo edité," spans x 437-644 and y 1520-1556 in white; the mould's
CSS covers x 438-644 and y 1518-1558 at 53 px with the centre at 1541. So the
line sits under the chin and above the strip Instagram covers with its own
interface (montar.py, MARGEN_ABAJO). 3 words or 18 characters per subtitle,
the vertical grouping of montar.py (clips/subtitular.py: what is read at a
glance in vertical). The line is at most 840 px wide, centred, so it stays
inside x 120-960: Instagram's buttons start at x 980 (armar-trailer-yt,
references/estilo.md, the right rail). The strip runs from 1440 to the
bottom, as in 16:9 (ensamblar.py and `quemar` compare it down to the last
row): it holds the shadow and a second line if a long word forces one. No
lower third and no column: --derecha and --centro are 16:9 things.

16:9-pildora, for the dopamínica (editar-yt-full): the subtitles of the
dopamínica, the large line with the key word in a white pill with dark
letters. Their size and place are the mould's: 86 px, the line's top at 806 of
1080 (centre 851), the full width up to 1560 px. The letter is the brand's
Montserrat ExtraBold, where the mould has Sora 700. The strip runs from 780
(1040 at 1440p) to cover the shadow and a second line. 4 words or 28
characters, the mould's grouping with two characters less, because Montserrat
is wider than Sora. The key word of each subtitle
is the first word listed in subs/enfasis.json (numbers, tool names, the
concept of the video: the method's rule, one per subtitle) or, failing that,
the first number; the punctuation stays outside the pill. The pieces of the
dopamínica stay above y=760, and the subtitles stay on over them. Nobody has
reviewed this layout yet; the approved alternative is 16:9.

Another scene is another entry with its own design size, font size, centre,
strip and, if it has one, column."""

PUNTUACION_PILDORA = re.compile(r'^([¿¡"«(]*)(.*?)([?!.,;:"»)…]*)$')

COLA_LISTA = 3.0
"""Seconds of the empty image after the last subtitle in the ffconcat list."""

CALIDAD_NVENC = 17
PRESET_NVENC = 'p5'

LANGUAGE = os.environ.get('EDITAR_IDIOMA') or studio_config.language()
"""The language Whisper is told: `language` of config.json, or EDITAR_IDIOMA for one run (as editar/config.py)."""


def video_encode_args():
    """The video encoder of `quemar`: NVENC p5 CQ 17, VideoToolbox with the same quality, or libx264 without a GPU.

    The encoder is the one the editing engine probes for this platform (editar/config.py, encoder_de_video).
    """
    engine = config.load_editor().config
    encoder = engine.encoder_de_video()
    if encoder == 'h264_nvenc':
        return ['-c:v', 'h264_nvenc', '-preset', PRESET_NVENC, '-tune', 'hq', '-rc', 'vbr', '-cq', str(CALIDAD_NVENC),
                '-b:v', '0', '-profile:v', 'high']
    if encoder == engine.VIDEOTOOLBOX:
        return engine.argumentos_videotoolbox(CALIDAD_NVENC)
    return ['-c:v', 'libx264', '-preset', engine.PRESET_X264, '-crf', str(engine.CALIDAD_X264), '-profile:v', 'high']
"""The burn is one more encode over the animated video: NVENC p5 CQ 17, the
quality of the YouTube delivery (editar/config.py, CALIDAD_ENTREGA_PEGAR and
PRESET_NVENC_ENTREGA, which ensamblar.py uses). It is how the approved intro
and welcome video were burned.

The overlay under it changed from format=auto to format=yuv420 on 2026-11-06.
Over the animated intro of "construís con IA" (301 s, 2560x1440), the frame
above the strip (y < 1160) against the input: 46.0 dB of luma PSNR with
format=auto (the delivered intro) and 52.9 dB with yuv420, the same encode. The
subtitles look the same (frames at 7 s, centred, and 157.5 s, right-aligned,
compared side by side) and the verification of `quemar` passes the same."""

STRIP_SAMPLES = 5
"""Subtitles whose middle frame is checked after burning, spread over the video."""


class Stop(RuntimeError):
    """A problem that ends the command with a message for the person."""


# ---------------------------------------------------------------------------
# Folders and the cut
# ---------------------------------------------------------------------------

def work_folder(slug):
    folder = config.work_folder(slug)
    return folder, folder / 'subs'


def read_json(path, what):
    if not path.exists():
        raise Stop(f'Falta {path} ({what}).')
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except json.JSONDecodeError as error:
        raise Stop(f'{path} no es JSON válido: {error}') from error


def probe(path):
    """Size, frame rate, frames (counted from packets) and the audio stream of a video."""
    result = subprocess.run(
        ['ffprobe', '-v', 'error', '-count_packets', '-show_entries',
         'stream=codec_type,width,height,r_frame_rate,nb_read_packets,duration,sample_rate,channels',
         '-of', 'json', str(path)],
        capture_output=True, text=True, encoding='utf-8', errors='replace',
    )
    if result.returncode != 0:
        raise Stop(f'ffprobe no pudo leer {path}: {result.stderr.strip()[-300:]}')
    streams = json.loads(result.stdout or '{}').get('streams') or []
    video = next((s for s in streams if s.get('codec_type') == 'video'), None)
    audio = next((s for s in streams if s.get('codec_type') == 'audio'), None)
    if video is None:
        raise Stop(f'{path} no tiene video.')
    num, den = (int(x) for x in video['r_frame_rate'].split('/'))
    info = {'width': int(video['width']), 'height': int(video['height']), 'fps_num': num, 'fps_den': den,
            'frames': int(video['nb_read_packets']), 'video_s': float(video.get('duration') or 0)}
    if audio is not None:
        info['audio'] = {'packets': int(audio['nb_read_packets']), 'seconds': float(audio.get('duration') or 0),
                         'rate': int(audio.get('sample_rate') or 0), 'channels': int(audio.get('channels') or 0)}
    return info


def kept_segments(folder):
    """The kept segments of the cut, in timeline order: [(file index, source path, start, end, info)].

    They are the resolved "tramos" that `editar.py build` writes back to
    cortes.json, so they are the refined ones when the cut asked for "refinar".
    """
    work = read_json(folder / 'trabajo.json', 'el análisis de editar.py')
    cuts = read_json(folder / 'cortes.json', 'la decisión de corte')
    files = work.get('archivos') or []
    if 'tramos_por_archivo' in cuts:
        per_file = {int(k): v for k, v in cuts['tramos_por_archivo'].items()}
    elif cuts.get('tramos') and len(files) == 1:
        per_file = {0: cuts['tramos']}
    else:
        raise Stop(f'{folder / "cortes.json"} no tiene los tramos resueltos: correr editar.py build antes.')
    order = cuts.get('orden') if isinstance(cuts.get('orden'), list) else sorted(per_file)
    segments = []
    for index in order:
        info = files[index]['info']
        for start, end in per_file.get(index) or []:
            segments.append((index, files[index]['ruta'], float(start), float(end), info))
    return segments


# ---------------------------------------------------------------------------
# palabras
# ---------------------------------------------------------------------------

def load_transcriber():
    """transcribir.py loaded by path: it puts the CUDA libraries of pip on the DLL path when imported."""
    spec = importlib.util.spec_from_file_location('hub_transcribir', TRANSCRIBE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def decode_audio(path):
    import numpy as np  # noqa: PLC0415
    result = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(path), '-vn', '-ac', '1', '-ar', str(SAMPLE_RATE),
                             '-f', 'f32le', '-'], capture_output=True)
    if result.returncode != 0:
        raise Stop(f'ffmpeg no pudo leer el audio de {path}:\n{result.stderr.decode("utf-8", "replace")[-500:]}')
    return np.frombuffer(result.stdout, dtype=np.float32)


def normalize(word):
    word = unicodedata.normalize('NFD', word.lower())
    word = ''.join(ch for ch in word if unicodedata.category(ch) != 'Mn')
    return re.sub(r'[^\w]', '', word)


FUNCTION_WORDS = {'a', 'y', 'que', 'de', 'la', 'el', 'en', 'o'}


def repeats(words):
    """Phrases said twice that survived the cut: lines for a person to look at.

    A word or two repeated right after itself, or the same phrase of three to
    six words again within the next fifteen. Whole-file Whisper tends to
    swallow these; segment by segment it writes them (check_repes.py,
    2026-11-02). Nothing is cut from here: it is a list to check.
    """
    norm = [normalize(w['texto']) for w in words]
    found, seen = [], set()
    for size in range(6, 0, -1):
        for i in range(len(norm) - size):
            phrase = norm[i:i + size]
            if not all(phrase):
                continue
            window = 1 if size < 3 else 15
            for j in range(i + size, min(i + size + window, len(norm) - size + 1)):
                if norm[j:j + size] == phrase and (i, size) not in seen:
                    if size == 1 and phrase[0] in FUNCTION_WORDS and j != i + 1:
                        continue
                    seen.add((i, size))
                    context = ' '.join(w['texto'] for w in words[max(0, i - 3):j + size + 3])
                    found.append(f'x{size} en {words[i]["inicio"]:.2f} s (tramo {words[i]["tramo"]}) y '
                                 f'{words[j]["inicio"]:.2f} s (tramo {words[j]["tramo"]}): {context}')
    return found


def whisper_model():
    """(model, name, device) of the transcriber the burned subtitles use."""
    transcriber = load_transcriber()
    from faster_whisper import WhisperModel  # noqa: PLC0415
    device, precision = transcriber.detectar_dispositivo()
    # Burned subtitles need the large model even without a GPU: transcribir.py
    # says why ("small" writes "clod" for Claude and drops the punctuation).
    model_name = os.environ.get('WHISPER_MODELO', '').strip() or transcriber.MODELO_GPU
    return WhisperModel(model_name, device=device, compute_type=precision), model_name, device


def transcribir_tramos(model, audio, tramos):
    """Each (start, end) of `audio` (16 kHz mono samples) transcribed alone, padded with PAD of silence.

    Returns one list per tramo of {'inicio', 'fin', 'texto'}, in seconds from the tramo's start and
    inside it, with the glossary applied: this is where a reel's transcript is written. `palabras`
    transcribes the kept segments of a cut this way, and the recipe of a body (reel.py receta
    preparar) each hook of a batch, alone."""
    import numpy as np  # noqa: PLC0415
    silence = np.zeros(int(PAD * SAMPLE_RATE), dtype=np.float32)
    out = []
    for t0, t1 in tramos:
        piece = audio[int(t0 * SAMPLE_RATE):int(t1 * SAMPLE_RATE)]
        result, _info = model.transcribe(np.concatenate([silence, piece, silence]), language=LANGUAGE, word_timestamps=True,
                                         vad_filter=False, condition_on_previous_text=False, beam_size=5, temperature=0)
        length = t1 - t0
        words = []
        for segment in result:
            for w in segment.words:
                text = w.word.strip()
                if not text:
                    continue
                ws = min(max(w.start - PAD, 0.0), length)
                we = min(max(w.end - PAD, ws), length)
                words.append({'inicio': ws, 'fin': we, 'texto': text})
        out.append(glosario.apply(words, glosario.load().entries))
    return out


def cmd_palabras(args):
    folder, out = work_folder(args.slug)
    if args.video:
        video = Path(args.video).resolve()
        info = probe(video)
        duration = info['frames'] * info['fps_den'] / info['fps_num']
        fps_info = {'fps_num': info['fps_num'], 'fps_den': info['fps_den'], 'ancho': info['width'], 'alto': info['height']}
        segments = [(0, str(video), 0.0, duration, fps_info)]
        source = {'video': str(video)}
    else:
        segments = kept_segments(folder)
        source = {'corte': str(folder / 'cortes.json')}
    if not segments:
        raise Stop('No hay tramos que transcribir.')
    model, model_name, device = whisper_model()
    print(f'Transcribiendo {len(segments)} tramos, cada uno solo, con {model_name} en {device}...', flush=True)
    audio_by_file = {}
    words, segments_out = [], []
    offset = 0.0
    for number, (index, path, start, end, info) in enumerate(segments):
        if index not in audio_by_file:
            audio_by_file[index] = decode_audio(path)
        samples = audio_by_file[index]
        num, den = info['fps_num'], info['fps_den']
        frame_start, frame_end = int(round(start * num / den)), int(round(end * num / den))
        if frame_end <= frame_start:
            continue
        t0, t1 = frame_start * den / num, frame_end * den / num
        for w in transcribir_tramos(model, samples, [(t0, t1)])[0]:
            ws, we = w['inicio'], w['fin']
            words.append({'tramo': number, 'inicio': round(offset + ws, 3), 'fin': round(offset + we, 3),
                          'orig': round(t0 + ws, 3), 'texto': w['texto']})
        segments_out.append({'archivo': index, 'desde_original': t0, 'hasta_original': t1, 'desde': offset,
                             'duracion': (frame_end - frame_start) * den / num, 'cuadros': frame_end - frame_start})
        offset += (frame_end - frame_start) * den / num
    first = segments[0][4]
    data = {'generado': datetime.now().isoformat(timespec='seconds'), 'fuente': source, 'modelo': model_name,
            'glosario': glosario.load().summary(), 'fps_num': first['fps_num'], 'fps_den': first['fps_den'],
            'ancho': first.get('ancho'), 'alto': first.get('alto'), 'tramos': segments_out, 'palabras': words}
    out.mkdir(parents=True, exist_ok=True)
    (out / 'palabras.json').write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding='utf-8')
    texts = [' '.join(w['texto'] for w in words if w['tramo'] == k) for k in range(len(segments_out))]
    (out / 'texto.json').write_text(json.dumps(texts, ensure_ascii=False, indent=1), encoding='utf-8')
    for k, text in enumerate(texts):
        print(f'[t{k:02d} {segments_out[k]["desde"]:7.2f}] {text}')
    found = repeats(words)
    (out / 'repeticiones.txt').write_text('\n'.join(found) + ('\n' if found else ''), encoding='utf-8')
    print(f'\n{len(words)} palabras en {len(segments_out)} tramos, {offset:.3f} s -> {out / "palabras.json"}')
    print(f'Posibles repeticiones: {len(found)} (repeticiones.txt). Se miran antes de renderizar el corte.')
    for line in found[:40]:
        print(f'  {line}')
    print(f'Siguiente: copiar texto.json a texto-corregido.json, corregir lo que Whisper escribió mal (sin agregar '
          f'nada que no se diga) y correr alinear.')


# ---------------------------------------------------------------------------
# alinear
# ---------------------------------------------------------------------------

def align(words, texts):
    """The corrected text of each segment on top of its timed words. Returns (segments, changes).

    Matching tokens keep their own timing. A replaced span ("Chat GPT" ->
    "ChatGPT", "Cloud" -> "Claude") takes the time of the words it replaces,
    split by length.
    """
    count = max((w['tramo'] for w in words), default=-1) + 1
    if len(texts) != count:
        raise Stop(f'texto-corregido.json trae {len(texts)} textos y hay {count} tramos: uno por tramo, en orden.')
    segments, changes = [], []
    for t in range(count):
        original = [w for w in words if w['tramo'] == t]
        new = texts[t].split()
        matcher = difflib.SequenceMatcher(a=[normalize(w['texto']) for w in original], b=[normalize(w) for w in new],
                                          autojunk=False)
        out = []
        for op, i1, i2, j1, j2 in matcher.get_opcodes():
            if op == 'equal':
                for k in range(i2 - i1):
                    w = original[i1 + k]
                    out.append({'inicio': w['inicio'], 'fin': w['fin'], 'texto': new[j1 + k]})
            elif op in ('replace', 'insert'):
                if i2 > i1:
                    a, b = original[i1]['inicio'], original[i2 - 1]['fin']
                else:
                    a = out[-1]['fin'] if out else (original[0]['inicio'] if original else 0.0)
                    b = original[i1]['inicio'] if i1 < len(original) else a + 0.2
                weights = [max(1, len(w)) for w in new[j1:j2]]
                total, cursor = sum(weights), a
                for w, weight in zip(new[j1:j2], weights):
                    end = cursor + (b - a) * weight / total
                    out.append({'inicio': round(cursor, 3), 'fin': round(end, 3), 'texto': w})
                    cursor = end
                changes.append(f't{t:02d} {op}: «{" ".join(w["texto"] for w in original[i1:i2])}» -> «{" ".join(new[j1:j2])}»')
            elif op == 'delete':
                changes.append(f't{t:02d} delete: «{" ".join(w["texto"] for w in original[i1:i2])}»')
        segments.append({'palabras': out})
    return segments, changes


def cmd_alinear(args):
    _folder, out = work_folder(args.slug)
    base = read_json(out / 'palabras.json', 'correr palabras')
    texts = read_json(out / 'texto-corregido.json', 'una lista con el texto corregido de cada tramo; '
                                                  'se arranca copiando texto.json')
    if not isinstance(texts, list) or not all(isinstance(t, str) for t in texts):
        raise Stop('texto-corregido.json es una lista de textos, uno por tramo.')
    segments, changes = align(base['palabras'], texts)
    (out / 'palabras-corregidas.json').write_text(json.dumps({'segmentos': segments}, ensure_ascii=False, indent=1),
                                                  encoding='utf-8')
    print(f'{sum(len(s["palabras"]) for s in segments)} palabras -> {out / "palabras-corregidas.json"}')
    print(f'{len(changes)} cambios contra lo que escribió Whisper:')
    for line in changes:
        print(f'  {line}')


# ---------------------------------------------------------------------------
# capturar
# ---------------------------------------------------------------------------

def load_terms(out):
    """The video's own corrections (subs/terminos.json), if any, and the pairs a subtitle never splits.

    The corrections of every video are the glossary's, already in the words since
    they were transcribed (glosario.py); a transcript of before the glossary gets it
    when it is captured (`glossary_on_old_transcript`).
    """
    own = read_json(out / 'terminos.json', 'las correcciones de este video') if (out / 'terminos.json').exists() else {}
    return {'frase': [tuple(x) for x in own.get('frase') or []],
            'palabra': dict(own.get('palabra') or {}),
            'juntar': [*glosario.JOIN_PAIRS, *(tuple(x) for x in own.get('juntar') or [])]}


def glossary_on_old_transcript(words, transcript):
    """The glossary over the timeline words of a palabras.json written before it (without `glosario`).

    Applied once either way: a transcript written with the glossary already has it in
    its words, and one written before used to get the old base terms at this point.
    """
    if 'glosario' in transcript:
        return words
    entries = glosario.load().entries
    if not entries:
        return words
    print('Aviso: palabras.json es de antes del glosario: se aplica al capturar.')
    timed = [{'texto': w['t'], 'inicio': w['a'], 'fin': w['b']} for w in words]
    return [{'t': w['texto'], 'a': w['inicio'], 'b': w['fin']} for w in glosario.apply(timed, entries)]


def join_terms(words, pairs):
    """Two words that a subtitle must not split ("Claude" "Code") become one piece, punctuation kept."""
    words = [dict(w) for w in words]
    k = 0
    while k + 1 < len(words):
        a, b = words[k]['texto'].strip().lower(), words[k + 1]['texto'].strip().lower()
        if any(a == first and b.startswith(second) for first, second in pairs):
            words[k] = {'inicio': words[k]['inicio'], 'fin': words[k + 1]['fin'],
                        'texto': f'{words[k]["texto"].strip()} {words[k + 1]["texto"].strip()}'}
            del words[k + 1]
        k += 1
    return words


def timeline_words(out, terms):
    """[{'t', 'a', 'b'}] on the edited timeline, over our segments.

    The corrected words if `alinear` ran, the raw ones otherwise. A word whose
    middle falls outside its segment is dropped and the rest are clamped to it;
    then they are sorted and a word that overlaps the next one ends where the
    next one starts.
    """
    base = read_json(out / 'palabras.json', 'correr palabras')
    corrected = out / 'palabras-corregidas.json'
    if corrected.exists():
        per_segment = [s['palabras'] for s in read_json(corrected, 'alinear')['segmentos']]
        if len(per_segment) != len(base['tramos']):
            raise Stop('palabras-corregidas.json no tiene los mismos tramos que palabras.json: volver a correr alinear.')
    else:
        print('Aviso: no hay palabras-corregidas.json; los subtítulos salen con lo que escribió Whisper.')
        per_segment = [[w for w in base['palabras'] if w['tramo'] == k] for k in range(len(base['tramos']))]
    words = []
    for segment, own in zip(base['tramos'], per_segment):
        offset, length = segment['desde'], segment['duracion']
        for w in join_terms(own, terms['juntar']):
            middle = (w['inicio'] + w['fin']) / 2
            text = w['texto'].strip()
            if text and offset <= middle <= offset + length:
                words.append({'t': text, 'a': offset + max(0.0, w['inicio'] - offset),
                              'b': offset + min(length, w['fin'] - offset)})
    words.sort(key=lambda w: w['a'])
    for i in range(1, len(words)):
        if words[i]['a'] < words[i - 1]['b']:
            words[i - 1]['b'] = words[i]['a']
    return words, base


def strip_punctuation(word):
    return re.sub(r"^[¿¡\"'(]+|[.,:;!?\")']+$", '', word).strip()


def correct(words, terms):
    """The video's own terms (subs/terminos.json), before they are burned in."""
    for old, new in terms['frase']:
        olds = old.split()
        i = 0
        while i <= len(words) - len(olds):
            if all(strip_punctuation(words[i + k]['t']).lower() == strip_punctuation(olds[k]).lower()
                   for k in range(len(olds))):
                a, b = words[i]['a'], words[i + len(olds) - 1]['b']
                news = new.split()
                tail = re.search(r'[.,:;!?]+$', words[i + len(olds) - 1]['t'])
                if tail and not re.search(r'[.,:;!?]+$', news[-1]):
                    news[-1] += tail.group()
                step = (b - a) / len(news)
                words[i:i + len(olds)] = [{'t': news[j], 'a': a + j * step, 'b': a + (j + 1) * step}
                                          for j in range(len(news))]
                i += len(news)
            else:
                i += 1
    for w in words:
        match = re.match(r"^([¿¡\"'(]*)(.*?)([.,:;!?\")']*)$", w['t'])
        before, body, after = match.groups()
        if body in terms['palabra']:
            new = terms['palabra'][body]
            if body[:1].isupper() and new[:1].islower():
                new = new.capitalize()
            w['t'] = before + new + after
    return words


def cues(words, max_words, max_chars):
    """Subtitles from words: split numbers glued back, grouped, stretched to the next."""
    i = 1
    while i < len(words):
        if re.match(r'^[.,]\d', words[i]['t']) and re.search(r'\d$', words[i - 1]['t']):
            words[i - 1] = {'t': words[i - 1]['t'] + words[i]['t'], 'a': words[i - 1]['a'], 'b': words[i]['b']}
            del words[i]
        else:
            i += 1
    out, current = [], []
    for w in words:
        current.append(w)
        text = ' '.join(x['t'] for x in current)
        if len(current) >= max_words or len(text) >= max_chars or w['t'].endswith(('.', ',', '?', '!', ':')):
            out.append({'txt': text, 'a': current[0]['a'], 'b': current[-1]['b']})
            current = []
    if current:
        out.append({'txt': ' '.join(x['t'] for x in current), 'a': current[0]['a'], 'b': current[-1]['b']})
    # A subtitle runs until 1 ms before the next one; without this it flickers.
    for i, cue in enumerate(out):
        if i + 1 < len(out):
            gap = out[i + 1]['a'] - cue['b']
            cue['b'] = out[i + 1]['a'] - 0.001 if gap <= 0.8 else cue['b'] + 0.4
        else:
            cue['b'] += 0.4
    return out


def ranges(text):
    found = []
    for item in (text or '').split(','):
        item = item.strip()
        if not item:
            continue
        try:
            a, b = (float(x) for x in item.split('-'))
        except ValueError as error:
            raise Stop(f'No entiendo el rango "{item}": se escribe desde-hasta en segundos, separados por comas.') from error
        if b <= a:
            raise Stop(f'El rango "{item}" termina antes de empezar.')
        found.append((a, b))
    return found


def default_side(layout):
    """Where a subtitle goes when no range says otherwise: in the column, if the layout has one."""
    return 'columna' if layout.get('column') else 'centro'


def grouping(layout, side):
    """(words, characters) per subtitle on each side."""
    if side == 'derecha':
        return layout['group_right']
    if side == 'centro' and layout.get('column'):
        return layout['group_full']
    return layout['group']


def build_cues(words, layout, right, hidden, centre=()):
    """The subtitles of the approved intro: right-aligned under the lower third, none in full-screen windows.

    In a layout with a column, every subtitle goes in the column except inside
    the `centre` ranges, which take the full-width line. A cue keeps its side
    in "lado" ("derecha" or "columna"); a full-width one carries no "lado", as
    in the approved intro.
    """
    default = default_side(layout)

    def side_of(t):
        if any(x <= t < y for x, y in right):
            return 'derecha'
        if any(x <= t < y for x, y in centre):
            return 'centro'
        return default

    groups = []
    for w in words:
        side = side_of(w['a'])
        if groups and groups[-1][0] == side:
            groups[-1][1].append(w)
        else:
            groups.append((side, [w]))
    out = []
    for side, members in groups:
        group = cues(members, *grouping(layout, side))
        if side != 'centro':
            for cue in group:
                cue['lado'] = side
        out += group
    for i in range(len(out) - 1):  # the groups were stretched separately
        out[i]['b'] = min(out[i]['b'], out[i + 1]['a'] - 0.001)
    kept = []
    for cue in out:
        if any(x <= cue['a'] < y for x, y in hidden):
            continue
        for x, _y in hidden:  # a subtitle running into a full-screen window stops at its start
            if cue['a'] < x < cue['b']:
                cue['b'] = x - 0.001
        kept.append(cue)
    final = []
    for cue in kept:
        if cue['b'] - cue['a'] >= MIN_CUE:
            final.append(cue)
        elif final and cue['a'] - final[-1]['b'] < 0.05 and final[-1].get('lado') == cue.get('lado'):
            final[-1]['txt'] = f'{final[-1]["txt"]} {cue["txt"]}'
            final[-1]['b'] = cue['b']
    return final


def stylesheet(layout, side):
    """The mould's CSS, at the layout's size and centre. Everything scales with size / 86."""
    size = layout['font_size']
    k = size / DESIGN_FONT
    width, height = layout['design']
    top = round(layout['centre'] - size * 1.05 / 2)
    left, right = 0, 0
    max_width = layout.get('max_width') or round(1560 * k)
    if side == 'derecha':
        justify, padding = 'flex-end', layout['right_padding']
    elif side == 'columna':
        x0, x1 = layout['column']
        left, right, padding = x0, width - x1, layout['column_padding']
        justify = 'center'
        max_width = min(max_width, x1 - x0 - 2 * padding)
    else:
        justify, padding = 'center', round(90 * k)
    font = base64.b64encode(FONT.read_bytes()).decode()
    font_mime, font_format = ('font/otf', 'opentype') if FONT.suffix.lower() == '.otf' else ('font/ttf', 'truetype')
    pill = ''
    if layout.get('pildora'):
        # The pill (.sub em), scaled with size / 86.
        pill = (f".sub em {{ font-style:normal; color:{studio_config.color('pill_text', 'subtitles')}; "
                f"background:{studio_config.color('pill_background', 'subtitles')}; border-radius:99px; "
                f"padding:0 .26em .05em; margin:0 -.06em 0 .03em; text-shadow:none; "
                f"box-shadow:0 {14 * k:.1f}px {36 * k:.1f}px rgba(0,0,0,.45), 0 {3 * k:.1f}px {10 * k:.1f}px rgba(0,0,0,.35); "
                f"-webkit-box-decoration-break:clone; box-decoration-break:clone; }}\n")
    return f"""
html,body {{ margin:0; padding:0; background:transparent; width:{width}px; height:{height}px; overflow:hidden; }}
@font-face {{ font-family:'{FONT_FAMILY}'; src:url(data:{font_mime};base64,{font}) format('{font_format}'); font-weight:800; font-display:block; }}
.sub {{ position:absolute; left:{left:g}px; right:{right:g}px; top:{top}px; display:flex;
       justify-content:{justify}; padding:0 {padding}px; }}
.sub span {{
  display:inline-block; max-width:{max_width:g}px; text-align:center;
  font-family:'{FONT_FAMILY}',sans-serif; font-weight:800; font-size:{size}px; line-height:1.05;
  letter-spacing:-.035em; color:{studio_config.color('text', 'subtitles')};
  text-shadow:0 {6 * k:.1f}px {30 * k:.1f}px rgba(0,0,0,.85), 0 {2 * k:.1f}px {9 * k:.1f}px rgba(0,0,0,.75), 0 0 {3 * k:.1f}px rgba(0,0,0,.9);
}}
{pill}"""


def emphasis(text, keys):
    """(HTML, key word) of a subtitle for the pill layout: one word in <em>, the punctuation outside it.

    The word is the first one whose normalized form is in `keys`
    (subs/enfasis.json) or, if none is, the first one with a digit. A subtitle
    without either goes without a pill.
    """
    tokens = text.split(' ')
    pick = next((i for i, tok in enumerate(tokens) if normalize(tok) and normalize(tok) in keys), None)
    if pick is None:
        pick = next((i for i, tok in enumerate(tokens) if re.search(r'\d', tok)), None)
    parts = []
    for i, tok in enumerate(tokens):
        if i == pick:
            before, core, after = PUNTUACION_PILDORA.match(tok).groups()
            parts.append(f'{html.escape(before, quote=False)}<em>{html.escape(core, quote=False)}</em>'
                         f'{html.escape(after, quote=False)}')
        else:
            parts.append(html.escape(tok, quote=False))
    return ' '.join(parts), (PUNTUACION_PILDORA.match(tokens[pick]).group(2) if pick is not None else None)


def concat_list(items, tail=COLA_LISTA):
    """The ffconcat list of the subtitles: [(png, start, end)] in seconds from 0.

    The concat demuxer starts each image at the SUM of the durations before
    it, so the times go as whole milliseconds and each duration is the
    difference of two of them; with loose durations the millisecond between
    two subtitles was lost and they drifted (up to 1 s at 20 minutes). The guard at the end recomputes the sum and stops if a subtitle
    would start more than 2 ms away from its time.
    """
    lines, t, starts = ['ffconcat version 1.0'], 0, []
    for png, a, b in items:
        a, b = max(round(a * 1000), t), round(b * 1000)
        if b <= a:
            continue
        if a > t:
            lines += ["file 'vacio.png'", f'duration {(a - t) / 1000:.3f}']
        lines += [f"file '{png}'", f'duration {(b - a) / 1000:.3f}']
        starts.append(a)
        t = b
    lines += ["file 'vacio.png'", f'duration {tail}', "file 'vacio.png'"]
    total, k = 0, 0
    for line in lines:
        if line.startswith("file '") and not line.startswith("file 'vacio"):
            if abs(total - starts[k]) > 2:
                raise Stop(f'La lista de subtítulos corre {line} {total - starts[k]} ms.')
            k += 1
        elif line.startswith('duration '):
            total += round(float(line[9:]) * 1000)
    return '\n'.join(lines)


def fingerprint(path):
    """sha1 of a file, or None if it does not exist: ties the capture to the words it was made from."""
    return hashlib.sha1(path.read_bytes()).hexdigest() if path.exists() else None


def cmd_capturar(args):
    folder, out = work_folder(args.slug)
    layout = FORMATOS[args.formato]
    terms = load_terms(out)
    words, base = timeline_words(out, terms)
    words = glossary_on_old_transcript(correct(words, terms), base)
    right, hidden, centre = ranges(args.derecha), ranges(args.ocultar), ranges(args.centro)
    if centre and not layout.get('column'):
        raise Stop(f'--centro vuelve a la línea a lo ancho dentro de un formato con columna, y {args.formato} no tiene.')
    if right and 'group_right' not in layout:
        raise Stop(f'--derecha deja los subtítulos debajo del zócalo con el nombre, y {args.formato} no tiene zócalo.')
    subtitles = build_cues(words, layout, right, hidden, centre)
    width = args.ancho or base.get('ancho')
    if not width:
        raise Stop('No sé el ancho del video: pasar --ancho.')
    design_width, design_height = layout['design']
    scale = width / design_width
    y0, y1 = layout['strip']
    height = round(design_height * scale)
    top_px, bottom_px = y0 * scale, y1 * scale
    if abs(top_px - round(top_px)) > 1e-6 or abs(bottom_px - round(bottom_px)) > 1e-6:
        raise Stop(f'A {width} de ancho la franja cae en {top_px:.2f}-{bottom_px:.2f}: no son píxeles enteros.')
    keys = set()
    if layout.get('pildora'):
        listed = out / 'enfasis.json'
        if listed.exists():
            keys = {normalize(w) for w in read_json(listed, 'una lista de palabras') if normalize(str(w))}
        else:
            print(f'Sin {listed.name}: la píldora va solo en los números. La lista de palabras clave del video '
                  '(herramientas, el concepto) va en subs/enfasis.json.')
        for cue in subtitles:
            cue['html'], cue['enfasis'] = emphasis(cue['txt'], keys)
    pngs = out / 'png'
    if pngs.exists():
        shutil.rmtree(pngs)
    pngs.mkdir(parents=True)
    from playwright.sync_api import sync_playwright  # noqa: PLC0415
    clip = {'x': 0, 'y': y0, 'width': design_width, 'height': y1 - y0}
    line_height = layout['font_size'] * 1.05
    two_lines = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={'width': design_width, 'height': design_height}, device_scale_factor=scale)
        current = None
        for i, cue in enumerate(subtitles):
            side = cue.get('lado', 'centro')
            if side != current:
                page.set_content(f"<style>{stylesheet(layout, side)}</style><div class='sub'><span id='t'></span></div>")
                page.evaluate(f'document.fonts.load("800 60px {FONT_FAMILY}")')
                if not page.evaluate(f'document.fonts.check("800 60px {FONT_FAMILY}")'):
                    raise Stop(f'La tipografía {_FONT_NAME} ({FONT.name}) no cargó: los subtítulos saldrían en otra letra.')
                current = side
            page.eval_on_selector('#t', '(e, v) => e.innerHTML = v', cue.get('html') or html.escape(cue['txt'], quote=False))
            if page.eval_on_selector('#t', 'e => e.getBoundingClientRect().height') > line_height * 1.5:
                two_lines.append(cue)
            page.screenshot(path=str(pngs / f'{i:04d}.png'), omit_background=True, clip=clip)
        page.eval_on_selector('#t', "(e) => e.innerHTML = ''")
        page.screenshot(path=str(pngs / 'vacio.png'), omit_background=True, clip=clip)
        browser.close()
    listing = concat_list([(f'{i:04d}.png', c['a'], c['b']) for i, c in enumerate(subtitles)])
    (pngs / 'lista.txt').write_text(listing, encoding='utf-8')
    (pngs / 'cues.json').write_text(json.dumps(subtitles, ensure_ascii=False, indent=1), encoding='utf-8')
    meta = {'formato': args.formato, 'ancho': width, 'alto': height, 'y': round(top_px),
            'derecha': right, 'ocultar': hidden, 'centro': centre, 'subtitulos': len(subtitles),
            'corregidas': (out / 'palabras-corregidas.json').exists(),
            'palabras_sha1': fingerprint(out / 'palabras.json'),
            'corregidas_sha1': fingerprint(out / 'palabras-corregidas.json')}
    (pngs / 'meta.json').write_text(json.dumps(meta, indent=1), encoding='utf-8')
    sides = {side: sum(1 for c in subtitles if c.get('lado', 'centro') == side)
             for side in ('centro', 'columna', 'derecha')}
    detail = ', '.join(f'{n} {name}' for name, n in (('a lo ancho', sides['centro']), ('en la columna', sides['columna']),
                                                     ('a la derecha', sides['derecha'])) if n)
    print(f'{len(subtitles)} subtítulos ({detail}), formato {args.formato}, franja en y={round(top_px)} de {height} '
          f'-> {pngs}')
    if two_lines:
        print(f'{len(two_lines)} no entran en una línea y salen en dos:')
        for cue in two_lines[:10]:
            print(f'  {cue["a"]:7.2f}  {cue["txt"]}')
    for cue in subtitles[:args.mostrar]:
        print(f'  {cue["a"]:7.2f}-{cue["b"]:7.2f}{" (" + cue["lado"] + ")" if cue.get("lado") else ""}  {cue["txt"]}')
    print(f'El texto completo está en {pngs / "cues.json"}: se lee entero antes de quemar.')


# ---------------------------------------------------------------------------
# quemar
# ---------------------------------------------------------------------------

def frame_rgb(path, seconds, width, height):
    import numpy as np  # noqa: PLC0415
    result = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{seconds:.3f}', '-i', str(path), '-frames:v', '1',
                             '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True)
    if result.returncode != 0 or len(result.stdout) != width * height * 3:
        raise Stop(f'No pude leer el cuadro de {seconds:.2f} s de {path}.')
    return np.frombuffer(result.stdout, dtype=np.uint8).reshape(height, width, 3).astype(np.float32)


def strip_distances(original, burned, seconds, info, y, png):
    """(with, without): how far the burned strip is from the input with `png` on top, and from the input alone.

    Mean absolute difference in 8-bit levels over the strip. No threshold: the
    burned frame has to be closer to the right one of the two, with the
    subtitle where there is one and without it inside a full-screen window.
    """
    import cv2  # noqa: PLC0415
    import numpy as np  # noqa: PLC0415
    plain = frame_rgb(original, seconds, info['width'], info['height'])[y:]
    result = frame_rgb(burned, seconds, info['width'], info['height'])[y:]
    image = cv2.imread(str(png), cv2.IMREAD_UNCHANGED)
    if image is None or image.shape[:2] != plain.shape[:2] or image.shape[2] != 4:
        raise Stop(f'{png} no es un PNG con transparencia del tamaño de la franja.')
    alpha = image[:, :, 3:4].astype(np.float32) / 255
    colour = image[:, :, 2::-1].astype(np.float32)
    composed = plain * (1 - alpha) + colour * alpha
    return float(np.abs(result - composed).mean()), float(np.abs(result - plain).mean())


def delivery_name(name, slug):
    name = (name or '').strip()
    if not name.lower().endswith('.mp4') or re.search(r'[<>:"/\\|?*]', name):
        raise Stop(f'--entregar es un nombre de archivo .mp4 sin < > : " / \\ | ? *: "{name}".')
    assembler = config.load_assembler()
    if '-presentacion-' in slug and not assembler.PATRON_PRESENTACION.match(name):
        raise Stop(f'"{name}" no lo encuentra ensamblar.py --buscar. Una presentación se entrega como '
                   '"<DD-MM> presentacion <tema> - animado.mp4".')
    return name


def cmd_quemar(args):
    folder, out = work_folder(args.slug)
    pngs = out / 'png'
    meta = read_json(pngs / 'meta.json', 'correr capturar')
    video = Path(args.video).resolve()
    if not video.exists():
        raise Stop(f'No existe {video}.')
    info = probe(video)
    if (info['width'], info['height']) != (meta['ancho'], meta['alto']):
        raise Stop(f'El video es {info["width"]}x{info["height"]} y los subtítulos se capturaron para '
                   f'{meta["ancho"]}x{meta["alto"]}: volver a correr capturar con --ancho {info["width"]}.')
    if 'audio' not in info:
        raise Stop(f'{video} no tiene audio.')
    output = folder / f'{video.stem}-subs.mp4'
    if output.resolve() == video:
        raise Stop('La salida sería el mismo archivo que la entrada.')
    if output.exists() and not args.forzar:
        raise Stop(f'{output} ya existe. --forzar lo reemplaza (es una salida de esta herramienta).')
    final = None
    if args.entregar:
        final = config.edited_dir() / delivery_name(args.entregar, args.slug)
        if final.exists():
            raise Stop(f'{final} ya existe y no se reemplaza. Elegir otro nombre.')
    rate = f'{info["fps_num"]}/{info["fps_den"]}'
    partial = output.with_name(output.stem + '.parcial.mp4')
    command = ['ffmpeg', '-hide_banner', '-v', 'error', '-stats', '-y', '-i', str(video),
               '-f', 'concat', '-safe', '0', '-i', str(pngs / 'lista.txt'),
               '-filter_complex', f'[1:v]setpts=PTS-STARTPTS,fps={rate},format=rgba[s];'
                                  f'[0:v][s]overlay=0:{meta["y"]}:eof_action=pass:format=yuv420[v]',
               '-map', '[v]', '-map', '0:a', *video_encode_args(), '-pix_fmt', 'yuv420p',
               '-color_range', 'tv', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709',
               '-fps_mode', 'cfr', '-r', rate, '-c:a', 'copy', '-movflags', '+faststart', str(partial)]
    log = folder / 'subs-quemar.log'
    print(f'Quemando {meta["subtitulos"]} subtítulos sobre {video.name} -> {output.name} (log: {log.name})', flush=True)
    start = datetime.now()
    with open(log, 'w', encoding='utf-8', errors='replace') as handle:
        handle.write(f'# {start.isoformat(timespec="seconds")} {" ".join(command)}\n')
        handle.flush()
        result = subprocess.run(command, stdout=handle, stderr=subprocess.STDOUT)
    if result.returncode != 0:
        partial.unlink(missing_ok=True)
        raise Stop(f'ffmpeg falló quemando los subtítulos (código {result.returncode}). Ver {log}.')
    partial.replace(output)
    print(f'Quemado en {(datetime.now() - start).total_seconds():.0f} s.')
    checks = verify(video, output, info, meta, pngs)
    print('\n== VERIFICACION ==')
    for passed, line in checks:
        print(f'  {"ok   " if passed else "FALLA"} {line}')
    if not all(passed for passed, _ in checks):
        raise Stop(f'La verificación no pasó: no se entrega. El archivo quedó en {output}.')
    if final is None:
        print(f'\nListo: {output}. Nada se copió ni se publicó.')
        return
    config.load_assembler().copiar_sin_pisar(output, final)
    print(f'\nEntregado: {final} ({final.stat().st_size / 1e9:.2f} GB). Nada se publicó.')


def verify(video, output, info, meta, pngs):
    """Every check of the burned file, as (passed, line). Does not stop at the first failure."""
    checks = []
    burned = probe(output)
    checks.append((burned['frames'] == info['frames'], f'cuadros: {burned["frames"]} (entrada {info["frames"]})'))
    checks.append(((burned['width'], burned['height'], burned['fps_num'], burned['fps_den'])
                   == (info['width'], info['height'], info['fps_num'], info['fps_den']),
                   f'formato: {burned["width"]}x{burned["height"]} a {burned["fps_num"]}/{burned["fps_den"]}'))
    audio_in, audio_out = info['audio'], burned.get('audio') or {}
    checks.append((audio_out.get('packets') == audio_in['packets'] and audio_out.get('seconds') == audio_in['seconds'],
                   f'audio copiado: {audio_out.get("packets")} paquetes, {audio_out.get("seconds")} s '
                   f'(entrada {audio_in["packets"]}, {audio_in["seconds"]} s)'))
    gap = abs(burned['video_s'] - audio_out.get('seconds', 0))
    half = 0.5 * info['fps_den'] / info['fps_num']
    checks.append((gap <= half, f'duraciones: video {burned["video_s"]:.3f} s, audio {audio_out.get("seconds", 0):.3f} s'))
    # The strip, against the input: with a subtitle where there is one, without it in a full-screen window.
    subtitles = json.loads((pngs / 'cues.json').read_text(encoding='utf-8'))
    y = meta['y']
    if subtitles:
        step = max(1, len(subtitles) // STRIP_SAMPLES)
        sampled = list(enumerate(subtitles))[::step][:STRIP_SAMPLES]
        distances = [(strip_distances(video, output, (cue['a'] + cue['b']) / 2, info, y, pngs / f'{i:04d}.png'), cue)
                     for i, cue in sampled]
        worst = max(distances, key=lambda d: d[0][0] - d[0][1])
        checks.append((all(w < wo for (w, wo), _ in distances),
                       f'subtítulos en {len(distances)} cuadros: la franja queda a {worst[0][0]:.1f} niveles del '
                       f'subtítulo y a {worst[0][1]:.1f} del video sin él, en el más justo ("{worst[1]["txt"]}")'))
    for a, b in meta.get('ocultar') or []:
        middle = (a + b) / 2
        before = [i for i, cue in enumerate(subtitles) if cue['a'] < a]
        if not before or middle * info['fps_num'] / info['fps_den'] >= info['frames']:
            continue
        with_png, without = strip_distances(video, output, middle, info, y, pngs / f'{before[-1]:04d}.png')
        checks.append((without < with_png,
                       f'sin subtítulo en la pantalla completa {a:g}-{b:g} s: la franja queda a {without:.1f} niveles '
                       f'del video sin subtítulo y a {with_png:.1f} con uno'))
    level = medir.loudness(output)
    engine = config.load_editor().config
    if level is None:
        checks.append((False, 'sonoridad: sin nivel medible'))
    else:
        checks.append((abs(level['I'] - engine.LUFS_OBJETIVO) <= medir.LOUDNESS_TOLERANCE,
                       f'sonoridad: {level["I"]:.1f} LUFS (objetivo {engine.LUFS_OBJETIVO:g} '
                       f'±{medir.LOUDNESS_TOLERANCE:g} LU)'))
        checks.append((level['TP'] <= engine.TRUE_PEAK_MAXIMO + medir.TRUE_PEAK_SLACK,
                       f'pico real: {level["TP"]:.1f} dBTP (tope {engine.TRUE_PEAK_MAXIMO + medir.TRUE_PEAK_SLACK:g})'))
    return checks


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description='Subtítulos quemados con el estilo aprobado de la marca, sobre nuestro corte.')
    sub = parser.add_subparsers(dest='comando', required=True)

    def with_slug(name, text):
        command = sub.add_parser(name, help=text)
        command.add_argument('--slug', required=True, help='la carpeta de trabajo en workspace/editar/')
        return command

    command = with_slug('palabras', 'transcribe cada tramo del corte solo, sobre la línea de tiempo editada, '
                                    'y marca posibles repeticiones')
    command.add_argument('--video', help='sin corte: un video ya editado, entero, como un solo tramo')
    with_slug('alinear', 'pone el texto corregido a mano (subs/texto-corregido.json) sobre las palabras con tiempo')
    command = with_slug('capturar', 'un PNG por subtítulo, la lista de ffconcat y cues.json')
    command.add_argument('--derecha', default='', help='rangos desde-hasta (s) con los subtítulos a la derecha y '
                                                       'más cortos: debajo del zócalo con el nombre')
    command.add_argument('--ocultar', default='', help='rangos desde-hasta (s) sin subtítulos: las pantallas completas')
    command.add_argument('--centro', default='', help='con un formato con columna: rangos desde-hasta (s) con la línea '
                                                      'a lo ancho, los tramos a cámara completa')
    command.add_argument('--formato', default='16:9', choices=sorted(FORMATOS),
                         help='16:9: a cámara completa, la línea centrada abajo. 16:9-columna: la escena dividida '
                              '(pantalla a la izquierda, cámara en la columna derecha), los subtítulos en la columna. '
                              '9:16: un reel vertical, la línea abajo, encima de la interfaz de Instagram. '
                              '16:9-pildora: la dopamínica (editar-yt-full), la línea grande con la palabra clave '
                              'en la píldora blanca (subs/enfasis.json)')
    command.add_argument('--ancho', type=int, help='ancho del video en píxeles (default: el del corte)')
    command.add_argument('--mostrar', type=int, default=0, help='imprime los primeros N subtítulos')
    command = with_slug('quemar', 'pega la franja sobre un video, verifica y, con --entregar, lo copia a EDITADOS_DIR')
    command.add_argument('--video', required=True, help='el video sobre el que van (en editar-yt-mid, el -animado.mp4)')
    command.add_argument('--forzar', action='store_true', help='reemplaza una salida anterior de esta herramienta')
    command.add_argument('--entregar', help='nombre del archivo en EDITADOS_DIR; nunca reemplaza uno que exista')
    args = parser.parse_args()
    commands = {'palabras': cmd_palabras, 'alinear': cmd_alinear, 'capturar': cmd_capturar, 'quemar': cmd_quemar}
    try:
        commands[args.comando](args)
    except (Stop, config.ConfigError, RuntimeError) as problem:
        print(problem, file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print('\nCortado a mano.', file=sys.stderr)
        return 130
    return 0


if __name__ == '__main__':
    sys.exit(main())
