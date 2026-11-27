#!/usr/bin/env python3
"""
Machine paths and fixed values for the editing tools that animate or burn
subtitles: presentacion/ itself, animar/, subs/, reel/ and dopaminica/, which
serve editar-yt-mid, editar-yt-full and the editar-reel-* levels. It started as
the config of the presentation editor, whose work is now editar-yt-mid.

The two folders these tools need (where the recordings land and where the
finished video is delivered) belong to this machine, not to the system, and so
do the optional ones (OPTIONAL_VARIABLES). They are read through
tools/studio_config.py: from the environment or from "folders" in config.json,
never written in code. The environment wins so a one-off override in a
terminal works.

The editing engine (tools/editar/) is reused, not copied: see load_editor() for
why it is loaded by path.

`python config.py` prints the effective configuration of this machine.
"""

import importlib.util
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import studio_config  # noqa: E402  the root, config.json, .env and brand/

ROOT = studio_config.ROOT
EDITOR_DIR = ROOT / 'tools' / 'editar'
BRAND_ASSETS = studio_config.BRAND_DIR / 'assets'
"""Where the brand's images live: logos.svg (the logo library) and the files brand.json points to."""

HYPERFRAMES_VERSION = '0.8.140'
"""Pinned HyperFrames version. The approved composition of 2026-10-07 was built
and rendered with it; a new version is adopted after a snapshot comparison."""

RECORDING_EXTENSIONS = ('.mkv', '.mp4', '.mov')

VARIABLES = {
    'OBS_DIR': 'la carpeta donde quedan las grabaciones',
    'EDITADOS_DIR': 'la carpeta donde se deja el video editado',
}

OPTIONAL_VARIABLES = {
    'HYPERFRAMES_TMP_DIR': (
        'la carpeta temporal de HyperFrames, en un disco con lugar (opcional)',
        f'sin configurar, se usa la temporal del sistema ({tempfile.gettempdir()}).',
    ),
    'MUSICA_DIR': (
        'la carpeta con la música de la persona, para los reels (editar-reel-*) y editar-yt-full (opcional)',
        'sin configurar: los reels y editar-yt-full salen sin música y lo dicen.',
    ),
    'CLIPS_TRABAJO_DIR': (
        'la carpeta de trabajo pesada de los clips, en un disco con lugar (opcional)',
        'sin configurar, el trabajo de cada clip queda en su carpeta .edicion/.',
    ),
}
"""Machine settings that may be missing: without them the tools use a default.
Each one maps to (what it is, what happens when it is not set).

HYPERFRAMES_TMP_DIR: before capturing a PNG sequence, HyperFrames 0.8.140
estimates the disk it needs (frames x width x height x 4) and refuses to start
when that passes 90 % of the free space of the system's temp folder. When the
system temp is on a nearly full disk, this variable points every HyperFrames
call to another folder (hyperframes_env) and does nothing else; animar_video.py
sizes its render parts with the free space of this folder.

MUSICA_DIR: the folder with the music files the person brings, from a library
whose licence covers a business's own channels: the bed of every reel
(`reel.py musica`) and of the clips that ask for it. An optional musica.json next to the tracks says
the library and the licence of each one (dopaminica/musica.py, catalogo). No
tool downloads or synthesises music; without the folder the reel or the video
is delivered without music and the delivery says so.

CLIPS_TRABAJO_DIR: where the heavy work of a clip goes when its folder is on a
disk without room."""


ConfigError = studio_config.ConfigError
"""A machine setting is missing or points to something that does not exist."""


def configured_value(name):
    """(value, source) for a machine variable, or (None, None) when unset."""
    return studio_config.folder_value(name)


def configured_folder(name):
    """The folder a machine variable points to. Fails with instructions."""
    return studio_config.folder(name, VARIABLES.get(name, name))


def obs_dir():
    return configured_folder('OBS_DIR')


def edited_dir():
    return configured_folder('EDITADOS_DIR')


_engine_modules = {}
_engine_config = None


def _load_engine_module(name):
    """A module of the editing engine (editar.py, pegar.py), loaded by path.

    It is loaded instead of imported because both tools have a module named
    `config`. The engine's files do `import config` at import time, and if
    this module were registered under that name they would receive the wrong
    one. So while an engine file loads, sys.modules['config'] is the engine's
    own config (the same object for every engine file, so they share its
    caches), and this module is put back afterwards. The engine modules keep
    their own reference, so their functions keep working.
    """
    global _engine_config
    if name in _engine_modules:
        return _engine_modules[name]
    path = EDITOR_DIR / f'{name}.py'
    if not path.exists():
        raise RuntimeError(f'No encontré {path}, del motor de edición.')
    saved = sys.modules.pop('config', None)
    if str(EDITOR_DIR) not in sys.path:
        sys.path.insert(0, str(EDITOR_DIR))
    try:
        if _engine_config is not None:
            sys.modules['config'] = _engine_config
        spec = importlib.util.spec_from_file_location(f'studio_motor_{name}', path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        _engine_config = module.config
    finally:
        sys.modules.pop('config', None)
        if saved is not None:
            sys.modules['config'] = saved
    _engine_modules[name] = module
    return module


def load_editor():
    """editar.py: analysis, frame-exact cuts, filtergraph, encoder choice."""
    return _load_engine_module('editar')


def load_joiner():
    """pegar.py: the two-pass loudnorm that levels the body when it is joined."""
    return _load_engine_module('pegar')


def load_assembler():
    """ensamblar.py: the copy to EDITADOS_DIR that never replaces, and how a presentation is named there."""
    return _load_engine_module('ensamblar')


def speed():
    """How much a presentation is sped up. The single source is editar/config.py (VELOCIDAD_INTRO, 1.1x).

    editar-yt-mid speeds the base for animar up once with it
    (animar_video.py acelerar); the previous path read it in animar.py preparar.
    """
    return float(load_editor().config.VELOCIDAD_INTRO)


OUTPUT_WIDTH, OUTPUT_HEIGHT = 2560, 1440
"""Size of the delivered presentation. OBS records in 2K from 2026-10-08, and
ensamblar.py joins it with the body at that size (RESOLUCION_ENTREGA in
editar/config.py). A smaller source (the 1080p test of 2026-10-07) is scaled
up with lanczos."""

DESIGN_WIDTH, DESIGN_HEIGHT = 1920, 1080
"""The overlays are designed in these coordinates (the composition approved on
2026-10-07) and scaled as a whole to the output size, so the design does not
change and the text is drawn at full resolution."""

MODELS_DIR = EDITOR_DIR / 'modelos'
"""The RNNoise models. The old presentation path cleaned with sh.rnnn, a model
whose source declares no licence, so it does not travel: it cleans with std.rnnn,
the one the delivery uses (the original Xiph model, BSD-3; editar/modelos/LEEME.md)."""

NOISE_CLEANERS = {
    'rnnoise': {
        'model': 'std.rnnn',
        'chain': 'highpass=f=80,asetnsamples=n=480:p=1,arnndn=m={model},afftdn=nr=12:nf=-45',
    },
}
"""Noise cleaners for `animar.py preparar --ruido`. The rnnoise chain was
chosen on the 07-10 recording with a spectrogram: the high-pass takes the low
thump of the desk, RNNoise the noise around the voice, afftdn the residual
floor. DeepFilterNet is the pending improvement: it needs PyTorch, a large
dependency, and is not installed by default.

asetnsamples=n=480:p=1 is not part of the cleaning: it feeds arnndn exact
480-sample blocks. Without it, arnndn in ffmpeg 9.0.1 returns NaN in its last
480 samples, and written to the 24-bit WAV that is a full-scale burst in the
last 20 ms of the presentation (measured on 2026-10-13 on the two cuts of
2026-10-12: peak 1.000 at the end against 0.59 and 0.55 in the rest, and
loudnorm measuring a true peak of +2.19 and +1.07 dBTP). With it the end is
clean and every other sample is the same up to the last 30 ms. The same fix,
with the measurements, is in editar/config.py (REDUCCION_RUIDO)."""

DEFAULT_NOISE_CLEANER = 'rnnoise'
PENDING_NOISE_CLEANERS = {
    'deepfilternet': 'DeepFilterNet necesita PyTorch y no está instalado. Instalarlo es una mejora '
                     'pendiente: es una dependencia grande, y la decide la persona.',
}


def work_folder(slug):
    """workspace/editar/<slug>/, which analyze must have created."""
    editor = load_editor()
    folder = editor.config.carpeta_trabajo(slug, crear=False)
    if not folder.is_dir():
        raise RuntimeError(
            f'No existe la carpeta de trabajo {folder}.\n'
            'Se crea con: python tools/editar/editar.py analyze '
            f'--slug {slug} <grabación> --transcribe 0'
        )
    return folder


def require_ffmpeg():
    load_editor().config.exigir_ffmpeg()


def npx_path():
    """npx, or an error that says what to install."""
    found = shutil.which('npx')
    if not found:
        raise RuntimeError(
            'No encontré npx en el PATH. HyperFrames corre con Node 22 o superior '
            '(ver README.md). Si ya está instalado, abrí una terminal nueva.'
        )
    return found


def browser_candidates():
    """Where Chrome (or Chromium) usually lives on this system, in the order they are tried."""
    home = Path.home()
    if sys.platform == 'darwin':
        names = ('Google Chrome.app/Contents/MacOS/Google Chrome',
                 'Chromium.app/Contents/MacOS/Chromium',
                 'Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing')
        return [base / name for base in (Path('/Applications'), home / 'Applications') for name in names]
    if sys.platform == 'win32':
        bases = [os.environ.get(key) for key in ('PROGRAMFILES', 'PROGRAMFILES(X86)', 'LOCALAPPDATA')]
        return [Path(base) / 'Google' / 'Chrome' / 'Application' / 'chrome.exe' for base in bases if base]
    found = [shutil.which(name) for name in ('google-chrome', 'google-chrome-stable', 'chromium', 'chromium-browser')]
    return [Path(item) for item in found if item]


def browser_path():
    """The Chrome that HyperFrames renders with: HYPERFRAMES_BROWSER_PATH if it is set, else the system's.

    HyperFrames looks for Chrome by itself too; finding it here lets /chequeo
    say whether there is one before a render, and pins the same binary for every
    call. Returns None when there is none: then HyperFrames uses the
    chrome-headless-shell it keeps in its cache (`npx hyperframes browser ensure`
    downloads it once).
    """
    configured = os.environ.get('HYPERFRAMES_BROWSER_PATH')
    if configured:
        path = Path(configured)
        if not path.is_file():
            raise ConfigError(f'HYPERFRAMES_BROWSER_PATH apunta a {path}, que no existe.')
        return path
    return next((path for path in browser_candidates() if path.is_file()), None)


def hyperframes_env():
    """Environment for every HyperFrames call.

    Telemetry off (DO_NOT_TRACK and HYPERFRAMES_NO_TELEMETRY are the switches
    the CLI honors) and the skills notice off: that notice recommends
    `npx hyperframes skills update`, which writes into the global ~/.claude,
    and this system never writes there. The browser is the one browser_path()
    finds, so every render uses the same Chrome.
    """
    env = dict(os.environ)
    env['DO_NOT_TRACK'] = '1'
    env['HYPERFRAMES_NO_TELEMETRY'] = '1'
    env['HYPERFRAMES_SKIP_SKILLS'] = '1'
    browser = browser_path()
    if browser is not None:
        env['HYPERFRAMES_BROWSER_PATH'] = str(browser)
    if configured_value('HYPERFRAMES_TMP_DIR')[0]:
        # Node's os.tmpdir() reads TEMP and TMP on Windows and TMPDIR elsewhere.
        folder = str(hyperframes_tmp())
        env['TMP'] = env['TEMP'] = env['TMPDIR'] = folder
    return env


def hyperframes_tmp():
    """The temp folder HyperFrames captures into: HYPERFRAMES_TMP_DIR, or the system's.

    It is the folder whose free space HyperFrames checks before a render
    (see OPTIONAL_VARIABLES). A configured folder that does not exist is an
    error, not a silent fallback to the system's temp folder.
    """
    value, _source = configured_value('HYPERFRAMES_TMP_DIR')
    if not value:
        return Path(tempfile.gettempdir())
    folder = Path(value)
    if not folder.is_dir():
        raise ConfigError(
            f'HYPERFRAMES_TMP_DIR apunta a {folder}, que no existe o no es una carpeta.\n'
            'Creá la carpeta o corregí "folders.hyperframes_tmp" en config.json.'
        )
    return folder


if __name__ == '__main__':
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8')
    for variable, description in VARIABLES.items():
        value, source = configured_value(variable)
        if value:
            exists = 'existe' if Path(value).is_dir() else 'NO EXISTE'
            print(f'{variable} = {value}  ({source}, {exists})')
        else:
            print(f'{variable}: falta ({description}). Se configura en config.json, "folders".')
    for variable, (_description, when_unset) in OPTIONAL_VARIABLES.items():
        value, source = configured_value(variable)
        if value:
            exists = 'existe' if Path(value).is_dir() else 'NO EXISTE'
            print(f'{variable} = {value}  ({source}, {exists})')
        else:
            print(f'{variable}: {when_unset}')
    print(f'HyperFrames fijado en {HYPERFRAMES_VERSION}')
    print(f'npx: {shutil.which("npx") or "no está en el PATH"}')
    try:
        browser = browser_path()
    except ConfigError as error:
        browser = error
    print(f'Chrome para HyperFrames: {browser or "no encontré uno del sistema (HyperFrames usa el suyo: npx hyperframes browser ensure)"}')
    print(f'ffmpeg: {shutil.which("ffmpeg") or "no está en el PATH"}')
    print(f'marca: {BRAND_ASSETS}')
    print(f'velocidad de una presentación: {speed()}x (editar/config.py, VELOCIDAD_INTRO; '
          'editar-yt-mid la aplica con animar_video.py acelerar)')
    print(f'salida: {OUTPUT_WIDTH}x{OUTPUT_HEIGHT}; diseño de las animaciones en {DESIGN_WIDTH}x{DESIGN_HEIGHT}')
    model = MODELS_DIR / NOISE_CLEANERS[DEFAULT_NOISE_CLEANER]['model']
    print(f'limpieza: {DEFAULT_NOISE_CLEANER} ({model}, {"existe" if model.exists() else "FALTA"})')
    if shutil.which('ffmpeg'):
        print(f'encoder del cuerpo preparado: {load_editor().config.encoder_de_video(gpu=True)}')
