#!/usr/bin/env python3
"""
El chequeo del entorno: prueba de verdad, en esta máquina, lo que el estudio
necesita para correr. Lo corre la capacidad `chequeo`.

Ninguna línea del informe sale de leer un documento: cada una sale de correr
algo. Las dependencias de Python se importan; ffmpeg pasa audio y video por los
filtros que usan los motores, con el modelo de RNNoise del repositorio, y
quema un subtítulo con la tipografía que viaja en tools/clips/assets/; el
encoder por GPU se prueba con un encode real; Chromium se abre y se cierra.

Cada resultado tiene un nivel:
  ok       anda
  info     conviene saberlo; no cambia nada
  aviso    corre, pero algo no va a andar o va a andar peor
  falta    falta algo imprescindible

y, cuando hay algo que arreglar, dice si se arregla con un comando o si
necesita a la persona: una cuenta, una decisión, mover una carpeta.

El estado es BLOQUEADO si algo falta, CON AVISOS si hay un aviso, y LISTO si
no hay ninguno de los dos.

Uso, desde la raíz del repositorio:
    python tools/setup/check.py           el informe
    python tools/setup/check.py --json    lo mismo, en JSON

Sale con 0 si el estado es LISTO o CON AVISOS, y con 3 si es BLOQUEADO. Solo
escribe una carpeta temporal en workspace/, que borra al terminar. De .env solo
dice qué claves tienen valor, sin mostrar ninguna.
"""

from __future__ import annotations

import argparse
import importlib
import importlib.metadata
import importlib.util
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
MARKER = '.studio-root'
MIN_PYTHON = (3, 10)
MIN_NODE = 22

OK, INFO, WARN, BLOCK = 'ok', 'info', 'aviso', 'falta'
COMMAND, PERSON = 'comando', 'persona'

SYSTEM = 'macos' if sys.platform == 'darwin' else 'windows' if os.name == 'nt' else 'linux'

# Todo se instala sin contraseña con tools/setup/install.py (binarios con versión fija y sha256 en
# .tools/), o con bootstrap.sh cuando todavía no hay uv ni Python. Ver tools/setup/downloads.json.
BOOTSTRAP = 'sh tools/setup/bootstrap.sh'


def install_fix(component: str) -> str:
    return f'python tools/setup/install.py run --only {component}'

DEPENDENCIES = [
    # (módulo, paquete, para qué)
    ('numpy', 'numpy', 'todos los motores'),
    ('cv2', 'opencv-python', 'el encuadre y la detección de la cara'),
    ('faster_whisper', 'faster-whisper', 'la transcripción'),
    ('av', 'av', 'leer el audio que se transcribe'),
    ('PIL', 'pillow', 'la marca de agua, la caja del llamado y los títulos'),
    ('playwright', 'playwright', 'los subtítulos de los videos y los reels'),
]

FILTERS = {
    # filtro: (qué se apaga sin él, si lo usa esta versión)
    'arnndn': ('la limpieza de ruido del audio', True),
    'loudnorm': ('la nivelación del audio', True),
    'alimiter': ('el limitador del audio', True),
    'overlay': ('la marca de agua, la caja del llamado y los parches', True),
    'gblur': ('los parches con blur de la edición de YouTube', True),
    'boxblur': ('el fondo desenfocado y los parches opacos', True),
    'ass': ('los subtítulos y el título quemados en los clips (pide ffmpeg con libass)', True),
    'xfade': ('los encadenados entre los tramos de un clip', True),
    'acrossfade': ('los encadenados del audio', True),
    'atempo': ('la velocidad de los clips', True),
    'perspective': ('los movimientos de cámara de la edición con tarjetas (editar-yt-mid)', False),
    'sendcmd': ('los movimientos de cámara de la edición con tarjetas (editar-yt-mid)', False),
}

SYNCED_MARKERS = (
    ('onedrive', 'OneDrive'),
    ('dropbox', 'Dropbox'),
    ('mobile documents', 'iCloud Drive'),
    ('com~apple~clouddocs', 'iCloud Drive'),
    ('google drive', 'Google Drive'),
    ('googledrive', 'Google Drive'),
    ('my drive', 'Google Drive'),
    ('mi unidad', 'Google Drive'),
    ('box sync', 'Box'),
    ('cloudstorage', 'una carpeta sincronizada de macOS'),
)


def _find_root() -> Path:
    for folder in (HERE, *HERE.parents):
        if (folder / MARKER).is_file():
            return folder
    raise SystemExit(f'No encontré la raíz del estudio (el archivo {MARKER}) subiendo desde {HERE}.')


ROOT = _find_root()
WORKSPACE = ROOT / 'workspace'
sys.path.insert(0, str(TOOLS))
LOCAL_BIN = ROOT / '.tools' / 'bin'
INHERITED_PATH = os.environ.get('PATH', '')
try:
    import studio_config as _studio_config  # noqa: E402,F401  pone .tools/ al principio del PATH del proceso
except Exception:  # noqa: BLE001  una configuración rota la informa check_configuration
    _studio_config = None
GIT_OK = False


# ------------------------------------------------------------------------ informe

class Report:
    def __init__(self) -> None:
        self.items: list[dict[str, Any]] = []

    def add(self, group: str, name: str, level: str, detail: str, fix: str | None = None,
            fix_kind: str | None = None) -> None:
        self.items.append({'group': group, 'name': name, 'level': level, 'detail': detail,
                           'fix': fix, 'fix_kind': fix_kind})

    @property
    def status(self) -> str:
        levels = {item['level'] for item in self.items}
        if BLOCK in levels:
            return 'BLOQUEADO'
        if WARN in levels:
            return 'CON AVISOS'
        return 'LISTO'


def run(command: list[str], timeout: int = 60, cwd: Path | None = None) -> tuple[int | None, str, str]:
    """(código, stdout, stderr) de un comando; código None si no se pudo lanzar o no terminó."""
    try:
        result = subprocess.run(command, capture_output=True, text=True, encoding='utf-8', errors='replace',
                                timeout=timeout, cwd=str(cwd) if cwd else None)
    except FileNotFoundError:
        return None, '', 'no está instalado o no está en el PATH'
    except subprocess.TimeoutExpired:
        return None, '', f'no terminó en {timeout} s'
    except OSError as error:
        return None, '', str(error)
    return result.returncode, result.stdout, result.stderr


def _tail(text: str, lines: int = 3) -> str:
    rows = [row.strip() for row in text.strip().splitlines() if row.strip()]
    return ' / '.join(rows[-lines:]) if rows else '(sin mensaje)'


def _load(name: str, path: Path) -> Any:
    """Un módulo de tools/ por su ruta, sin depender del directorio actual."""
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f'no se pudo cargar {path}')
    module = importlib.util.module_from_spec(spec)
    # Registrado antes de correrlo: dataclasses busca el módulo de cada clase en sys.modules.
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _uv_available() -> bool:
    return shutil.which('uv') is not None


def _deps_fix() -> str:
    if _uv_available():
        return 'uv sync --inexact'
    if sys.prefix != getattr(sys, 'base_prefix', sys.prefix):
        return 'python -m pip install -e .'
    return BOOTSTRAP


def _is_local(path: str | None) -> bool:
    return bool(path) and Path(str(path)).resolve().parent == LOCAL_BIN.resolve()


def _in_studio_python(argv: list[str]) -> int | None:
    """Vuelve a correr el chequeo con el Python del estudio (.venv) si existe y este es otro.

    Sin el hook de inicio de Claude Code (en Codex, o en una terminal propia),
    `python` puede ser el del sistema, sin las dependencias que están en .venv:
    el chequeo las daría por faltantes. Devuelve el código del chequeo hecho con
    .venv, o None para seguir con este Python (ya es el del estudio, no hay
    .venv, o no arranca).
    """
    if os.environ.get('STUDIO_CHECK_SAME_PYTHON') or _studio_config is None:
        return None
    studio = _studio_config.studio_python()
    venv = ROOT / '.venv'
    if studio is None:
        return None
    try:
        if Path(sys.prefix).resolve() == venv.resolve():
            return None
    except OSError:
        return None
    # El PATH heredado, no el que ya tocó studio_config: el chequeo de .tools/ mira el de la sesión.
    env = {**os.environ, 'PATH': INHERITED_PATH, 'STUDIO_CHECK_SAME_PYTHON': '1'}
    try:
        return subprocess.run([str(studio), str(Path(__file__).resolve()), *argv], env=env, cwd=os.getcwd()).returncode
    except OSError:
        return None


# ---------------------------------------------------------------------- requerido

def check_python(report: Report) -> bool:
    group = 'Requerido'
    version = '.'.join(str(n) for n in sys.version_info[:3])
    if sys.version_info[:2] < MIN_PYTHON:
        report.add(group, 'Python', BLOCK,
                   f'Python {version} ({sys.executable}): hace falta {MIN_PYTHON[0]}.{MIN_PYTHON[1]} o superior.',
                   BOOTSTRAP, COMMAND)
        return False
    report.add(group, 'Python', OK, f'Python {version} ({sys.executable})')

    venv = ROOT / '.venv'
    in_venv = sys.prefix != getattr(sys, 'base_prefix', sys.prefix)
    from_root_venv = in_venv and venv.exists() and Path(sys.prefix).resolve() == venv.resolve()
    if venv.exists() and not from_root_venv:
        report.add(group, 'Entorno de Python', INFO,
                   f'Hay un entorno en .venv, pero este chequeo corre con otro Python ({sys.executable}). '
                   'Las capacidades usan el mismo Python que este comando: si abajo faltan dependencias, es por eso.',
                   'uv run python tools/setup/check.py  (en una sesión nueva de Claude, el estudio pone .venv '
                   'primero en el PATH)', COMMAND if _uv_available() else PERSON)
    return True


def check_dependencies(report: Report) -> None:
    group = 'Requerido'
    missing, versions = [], []
    for module, package, purpose in DEPENDENCIES:
        try:
            importlib.import_module(module)
        except Exception as error:  # noqa: BLE001  una instalación rota también es un hallazgo
            missing.append(f'{package} ({purpose}: {type(error).__name__})')
            continue
        try:
            versions.append(f'{package} {importlib.metadata.version(package)}')
        except importlib.metadata.PackageNotFoundError:
            versions.append(package)
    if missing:
        report.add(group, 'Dependencias de Python', BLOCK, 'Faltan: ' + '; '.join(missing) + '.',
                   _deps_fix(), COMMAND)
    else:
        report.add(group, 'Dependencias de Python', OK, ', '.join(versions))
    try:
        av_major = int(importlib.metadata.version('av').split('.')[0])
    except (importlib.metadata.PackageNotFoundError, ValueError):
        av_major = None
    if av_major is not None and av_major >= 19:
        report.add(group, 'PyAV', BLOCK,
                   f'PyAV {av_major} rompe la transcripción de faster-whisper (toda transcripción falla). '
                   'pyproject.toml pide una versión menor a 19.', _deps_fix(), COMMAND)
    if importlib.util.find_spec('yt_dlp') is None:
        extra = 'uv sync --extra full' if _uv_available() else 'python -m pip install -e ".[full]"'
        report.add('Recomendado', 'yt-dlp', INFO,
                   'No está: no se puede bajar un video de YouTube ni su miniatura. Con el archivo en disco, '
                   'los clips no lo necesitan.', extra, COMMAND)
    if importlib.util.find_spec('requests') is None:
        report.add('Recomendado', 'requests', INFO,
                   'No está: la herramienta de GoHighLevel (tools/ghl/ghl.py) no arranca, y el panel no puede '
                   'publicar ni leer el calendario. Los clips no la necesitan.', _deps_fix(), COMMAND)
    if importlib.util.find_spec('youtube_transcript_api') is None:
        report.add('Recomendado', 'youtube-transcript-api', INFO,
                   'No está: no se baja la transcripción de un video público de YouTube (la investigación de '
                   'outliers y el anti-copia del guion). Los clips y la edición no la necesitan.', _deps_fix(), COMMAND)


def check_ffmpeg(report: Report) -> bool:
    group = 'Requerido'
    missing = [name for name in ('ffmpeg', 'ffprobe') if shutil.which(name) is None]
    if missing:
        report.add(group, 'ffmpeg', BLOCK,
                   f'No está {" ni ".join(missing)}: sin ffmpeg no se corta ni se renderiza nada. Se instala sin '
                   'contraseña en .tools/bin, con libass.', install_fix('ffmpeg'), COMMAND)
        return False
    code, out, err = run(['ffmpeg', '-hide_banner', '-version'], timeout=20)
    first = (out or err).splitlines()[0] if (out or err) else ''
    match = re.search(r'ffmpeg version (\S+)', first)
    where = ' (.tools/bin)' if _is_local(shutil.which('ffmpeg')) else ''
    report.add(group, 'ffmpeg', OK, f'ffmpeg {match.group(1) if match else "(versión desconocida)"} y ffprobe{where}')
    return True


def _full_ffmpeg_hint() -> str:
    """Un ffmpeg completo (con libass) en .tools/bin, que gana en el PATH sobre el del sistema."""
    return install_fix('ffmpeg')


def check_filters(report: Report) -> None:
    group = 'Requerido'
    code, out, err = run(['ffmpeg', '-hide_banner', '-filters'], timeout=20)
    available = set()
    for line in out.splitlines():
        match = re.match(r'^\s*[A-Z.|]{2,3}\s+([a-z0-9_]+)\s+\S*->\S*', line)
        if match:
            available.add(match.group(1))
    if not available:
        report.add(group, 'Filtros de ffmpeg', BLOCK, f'No se pudo leer la lista de filtros: {_tail(err)}',
                   _full_ffmpeg_hint(), COMMAND)
        return
    now_missing = [name for name, (_, used) in FILTERS.items() if used and name not in available]
    later_missing = [name for name, (_, used) in FILTERS.items() if not used and name not in available]
    if now_missing:
        detail = '; '.join(f'{name} ({FILTERS[name][0]})' for name in now_missing)
        report.add(group, 'Filtros de ffmpeg', BLOCK,
                   f'A este ffmpeg le faltan: {detail}. Se instala uno completo en .tools/bin, que le gana en el PATH.',
                   _full_ffmpeg_hint(), COMMAND)
    else:
        report.add(group, 'Filtros de ffmpeg', OK,
                   ', '.join(name for name, (_, used) in FILTERS.items() if used and name in available))
    if later_missing:
        detail = ', '.join(later_missing)
        report.add('Recomendado', 'Filtros de ffmpeg', WARN,
                   f'Faltan {detail}: {FILTERS[later_missing[0]][0]}.', _full_ffmpeg_hint(), COMMAND)

    _check_audio_chain(report, group)
    _check_video_chain(report, group)
    if 'ass' in available:
        _check_subtitle_burn(report, group)


def _check_audio_chain(report: Report, group: str) -> None:
    """La cadena de limpieza de la edición (pasa-altos, RNNoise con su modelo) más el nivelado y el limitador."""
    try:
        config = _load('editar_config', TOOLS / 'editar' / 'config.py')
        highpass = config.FILTRO_PASA_ALTOS.strip()
        noise = config.REDUCCION_RUIDO.strip()
        model = Path(config.MODELO_RUIDO) if config.MODELO_RUIDO else None
    except Exception as error:  # noqa: BLE001
        report.add(group, 'Audio por ffmpeg', BLOCK, f'No se pudo leer tools/editar/config.py: {error}')
        return
    parts = [highpass] if highpass else []
    if noise:
        if '{modelo}' in noise:
            if model is None or not model.is_file():
                report.add(group, 'Audio por ffmpeg', BLOCK,
                           f'Falta el modelo de RNNoise ({model}): la limpieza de ruido no corre.',
                           'git checkout -- tools/editar/modelos/', COMMAND)
                return
            # Como lo escribe ensamblar.cadena_de_limpieza: entre comillas y con
            # los dos puntos de la unidad escapados, que es lo que pide Windows.
            written = str(model.resolve()).replace('\\', '/').replace(':', '\\:')
            noise = noise.replace('{modelo}', f"'{written}'")
        parts.append(noise)
    parts += ['loudnorm=I=-16:TP=-1.5:LRA=11', 'alimiter=limit=0.9']
    code, _, err = run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'sine=frequency=440:sample_rate=48000:duration=1',
                        '-af', ','.join(parts), '-f', 'null', '-'], timeout=60, cwd=ROOT)
    if code == 0:
        report.add(group, 'Audio por ffmpeg', OK, 'pasa-altos, RNNoise con el modelo del repositorio, loudnorm y alimiter')
    else:
        report.add(group, 'Audio por ffmpeg', BLOCK, f'La cadena de audio de la edición no corre: {_tail(err)}',
                   _full_ffmpeg_hint(), COMMAND)


def _check_video_chain(report: Report, group: str) -> None:
    code, _, err = run(['ffmpeg', '-v', 'error',
                        '-f', 'lavfi', '-i', 'color=c=black:s=320x240:r=30:d=0.3',
                        '-f', 'lavfi', '-i', 'color=c=white:s=32x32:r=30:d=0.3',
                        '-filter_complex', '[0:v][1:v]overlay=10:10,gblur=sigma=3,boxblur=2:1,format=yuv420p',
                        '-f', 'null', '-'], timeout=60)
    if code == 0:
        report.add(group, 'Video por ffmpeg', OK, 'overlay, gblur y boxblur')
    else:
        report.add(group, 'Video por ffmpeg', BLOCK, f'La cadena de video no corre: {_tail(err)}',
                   _full_ffmpeg_hint(), COMMAND)


ASS_TEST = """[Script Info]
ScriptType: v4.00+
PlayResX: 320
PlayResY: 240

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{font},24,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,1,0,2,10,10,10,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 0,0:00:00.00,0:00:01.00,Default,,0,0,0,,Prueba
"""


def _check_subtitle_burn(report: Report, group: str) -> None:
    """Quema un subtítulo como montar.py: libass, el .ass relativo y la tipografía de la marca por fontsdir.

    libass no avisa cuando no encuentra la tipografía: cae a otra. Por eso se
    lee qué tipografía eligió (`fontselect` en el registro detallado).
    """
    try:
        import studio_config
        font_name, font_file = studio_config.display_font()
    except Exception as error:  # noqa: BLE001  una marca rota se informa y el chequeo sigue
        report.add(group, 'Subtítulos quemados', WARN, str(error))
        return
    assets = font_file.parent
    try:
        WORKSPACE.mkdir(exist_ok=True)
        folder = Path(tempfile.mkdtemp(prefix='.chequeo-', dir=str(WORKSPACE)))
    except OSError as error:
        report.add(group, 'Subtítulos quemados', WARN, f'No se pudo crear una carpeta temporal en workspace/: {error}')
        return
    try:
        (folder / 'prueba.ass').write_text(ASS_TEST.replace('{font}', font_name), encoding='utf-8')
        fonts = Path(os.path.relpath(str(assets), str(folder))).as_posix()
        code, out, err = run(['ffmpeg', '-hide_banner', '-v', 'verbose', '-f', 'lavfi', '-i',
                              'color=c=black:s=320x240:d=0.2', '-vf', f"ass='prueba.ass':fontsdir={fonts}",
                              '-f', 'null', '-'], timeout=60, cwd=folder)
    finally:
        shutil.rmtree(folder, ignore_errors=True)
    if code != 0:
        report.add(group, 'Subtítulos quemados', BLOCK, f'libass no pudo quemar un subtítulo: {_tail(err)}',
                   _full_ffmpeg_hint(), COMMAND)
        return
    chosen = re.findall(r'fontselect: \([^)]*\) -> ([^,\n]+)', err + out)
    first_word = font_name.split()[0].lower()
    if chosen and not any(first_word in name.lower() for name in chosen):
        if studio_config.display_font_is_default():
            report.add(group, 'Subtítulos quemados', WARN,
                       f'libass quemó el subtítulo con otra tipografía ({chosen[-1].strip()}): los clips no van a '
                       'salir con Montserrat. Revisá que tools/clips/assets/Montserrat-ExtraBold.ttf esté entera.',
                       'git checkout -- tools/clips/assets/', COMMAND)
        else:
            report.add(group, 'Subtítulos quemados', WARN,
                       f'libass quemó el subtítulo con otra tipografía ({chosen[-1].strip()}): los clips no van a '
                       f'salir con {font_name}. fonts.display de brand/brand.json tiene que ser el nombre de la '
                       f'tipografía de {font_file.name} (la familia o el nombre completo).', None, PERSON)
    else:
        report.add(group, 'Subtítulos quemados', OK, f'libass con {font_name} ({font_file.name})')


def check_chromium(report: Report) -> None:
    group = 'Requerido'
    if importlib.util.find_spec('playwright') is None:
        return  # ya lo reporta check_dependencies
    install = install_fix('chromium')
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            version = browser.version
            browser.close()
    except Exception as error:  # noqa: BLE001
        message = str(error).strip().splitlines()[0] if str(error).strip() else type(error).__name__
        report.add(group, 'Playwright con Chromium', BLOCK,
                   f'Chromium no abrió ({message[:160]}): sin él no se dibujan los subtítulos de la edición.',
                   install, COMMAND)
        return
    report.add(group, 'Playwright con Chromium', OK, f'Chromium {version} abrió y cerró')


def check_git(report: Report) -> None:
    global GIT_OK
    if SYSTEM == 'macos' and shutil.which('git') in (None, '/usr/bin/git'):
        # /usr/bin/git es un atajo de Apple: sin las Command Line Tools, correrlo abre su
        # instalador. Se pregunta a xcode-select, que no abre nada.
        code, _, _ = run(['xcode-select', '-p'], timeout=20)
        if code != 0:
            report.add('Requerido', 'git', BLOCK,
                       'Faltan las herramientas de desarrollo de Apple, que traen git: hace falta para guardar tu '
                       'marca y traer actualizaciones. El instalador abre una ventana de Apple donde tocás «Instalar».',
                       install_fix('git'), COMMAND)
            return
    code, out, err = run(['git', '--version'], timeout=20)
    if code != 0:
        report.add('Requerido', 'git', BLOCK, 'No está: hace falta para traer actualizaciones y guardar tu marca.',
                   install_fix('git'), COMMAND)
        return
    GIT_OK = True
    report.add('Requerido', 'git', OK, out.strip().replace('git version ', 'git '))


# -------------------------------------------------------------------- recomendado

def check_installers(report: Report) -> None:
    group = 'Recomendado'
    code, out, _ = run(['uv', '--version'], timeout=20)
    if code == 0:
        report.add(group, 'uv', OK, out.strip())
        return
    code, out, _ = run([sys.executable, '-m', 'pip', '--version'], timeout=30)
    if code == 0:
        report.add(group, 'uv', INFO, f'No está; pip sirve igual ({out.split(" from ")[0].strip()}). Con uv, los '
                                      'comandos no necesitan activar ningún entorno.', BOOTSTRAP, COMMAND)
    else:
        report.add(group, 'uv o pip', WARN, 'No están ni uv ni pip: no se pueden instalar ni actualizar las '
                                            'dependencias de Python.', BOOTSTRAP, COMMAND)


def check_node(report: Report) -> None:
    group = 'Recomendado'
    off = 'la conexión con YouTube, el panel, las ediciones con tarjetas y el tablero'
    code, out, _ = run(['node', '--version'], timeout=20)
    if code != 0:
        report.add(group, 'Node', WARN, f'No está: sin Node {MIN_NODE} o superior quedan apagados {off}. Los clips '
                                        'y la edición no lo necesitan.', install_fix('node'), COMMAND)
        return
    version = out.strip()
    match = re.match(r'v?(\d+)\.(\d+)', version)
    if match and int(match.group(1)) < MIN_NODE:
        report.add(group, 'Node', WARN, f'Node {version}: hace falta {MIN_NODE} o superior para {off}.',
                   install_fix('node'), COMMAND)
    elif match and int(match.group(1)) == MIN_NODE and int(match.group(2)) < 13:
        # El panel guarda sus datos con node:sqlite, que viene sin bandera desde Node 22.13.
        report.add(group, 'Node', WARN, f'Node {version}: el panel necesita 22.13 o superior (la base SQLite que trae '
                                        'Node). La conexión con YouTube anda igual.', install_fix('node'), COMMAND)
    else:
        report.add(group, 'Node', OK, f'Node {version}')
    check_hyperframes_browser(report)


def _assistant() -> str:
    """El asistente de config.json; uno que no se puede leer cuenta como claude (check_configuration lo informa)."""
    try:
        import studio_config
        return studio_config.assistant()
    except Exception:  # noqa: BLE001
        return 'claude'


def check_assistant_cli(report: Report) -> None:
    """El CLI del asistente, que usa el panel para elegir los momentos de los clips (panel/lib/asistente.ts)."""
    if _assistant() == 'codex':
        found = shutil.which('codex')
        if found:
            report.add('Recomendado', 'Codex en la terminal', OK, found)
        else:
            report.add('Recomendado', 'Codex en la terminal', INFO,
                       'No está el comando codex: config.json dice "assistant": "codex", y el botón «Hacer los clips» '
                       'del panel lo usa para elegir los momentos. En la app de Codex, los clips se piden en el chat y '
                       'no lo necesitan.')
        return
    found = shutil.which('claude') or next(
        (str(p) for p in (Path.home() / '.local' / 'bin' / ('claude.exe' if SYSTEM == 'windows' else 'claude'),)
         if p.is_file()), None)
    if found:
        report.add('Recomendado', 'Claude Code en la terminal', OK, found)
    else:
        report.add('Recomendado', 'Claude Code en la terminal', INFO,
                   'No está el comando claude: el botón «Hacer los clips» del panel lo usa para elegir los momentos. '
                   'En la app de Claude, los clips se piden en el chat y no lo necesitan.', install_fix('claude'),
                   COMMAND)


def check_local_tools(report: Report) -> None:
    """Si los programas de .tools/ están en el PATH de la sesión (el hook de inicio de .claude/settings.json)."""
    if not LOCAL_BIN.is_dir():
        return
    inherited = {os.path.normcase(os.path.normpath(p)) for p in INHERITED_PATH.split(os.pathsep) if p}
    if os.path.normcase(os.path.normpath(str(LOCAL_BIN))) in inherited:
        report.add('Riesgos del entorno', 'Herramientas locales', OK, '.tools/ está en el PATH de esta sesión')
    elif _assistant() == 'codex':
        report.add('Riesgos del entorno', 'Herramientas locales', INFO,
                   'Los programas instalados en .tools/ no están en el PATH: Codex no tiene el hook de inicio que los '
                   'suma. Los motores y el panel los encuentran solos; para un comando suelto, por su ruta '
                   '(python tools/setup/codex.py --check dice cuáles hay).')
    else:
        report.add('Riesgos del entorno', 'Herramientas locales', INFO,
                   'Los programas instalados en .tools/ no están en el PATH de esta sesión. Los motores los encuentran '
                   'igual; para un comando suelto, llamalos por su ruta (.tools/bin/ffmpeg) o abrí una sesión nueva '
                   'de Claude, que los suma al empezar.')


def check_codex(report: Report) -> None:
    """Las skills de Codex (.agents/skills/, de tools/setup/codex.py), si el estudio se usa con Codex."""
    group = 'Configuración'
    assistant = _assistant()
    try:
        codex = _load('codex_setup', HERE / 'codex.py')
        state = codex.status(ROOT)
    except Exception as error:  # noqa: BLE001  una conversión rota se informa y el chequeo sigue
        if assistant == 'codex':
            report.add(group, 'Codex', WARN, f'No se pudo revisar la conversión: {error}')
        return
    if os.environ.get('CLAUDECODE') and assistant == 'codex':
        report.add(group, 'Asistente', WARN,
                   'config.json dice "assistant": "codex", pero esta sesión es de Claude Code: el panel elige los '
                   'momentos de los clips con Codex.',
                   'Si ahora usás Claude: python tools/setup/codex.py --assistant claude', PERSON)
    if not state['converted'] and assistant != 'codex':
        return  # el estudio se usa con Claude Code: no hay nada que revisar
    if not state['converted']:
        report.add(group, 'Codex', WARN, 'config.json dice "assistant": "codex", pero las skills no están en '
                                         '.agents/skills/: Codex no las ve.', 'python tools/setup/codex.py', COMMAND)
    elif state['conflicts']:
        report.add(group, 'Codex', WARN,
                   'Hay copias de .agents/skills/ cambiadas a mano: ' + '; '.join(state['conflicts'][:3]),
                   'Pasá el cambio al original de .claude/ y corré python tools/setup/codex.py --force', PERSON)
    elif not state['up_to_date']:
        report.add(group, 'Codex', WARN,
                   f'{len(state["pending"])} skills de .agents/skills/ no están al día con .claude/ '
                   f'({", ".join(state["pending"][:6])}): Codex corre la versión vieja.',
                   'python tools/setup/codex.py', COMMAND)
    else:
        report.add(group, 'Codex', OK, f'{state["skills"]} skills al día en .agents/skills/ '
                                       f'(config.json: "assistant": "{state["assistant"]}")')
    for problem in state['problems']:
        report.add(group, 'Codex', INFO, problem)
    if state['user_collisions']:
        report.add('Riesgos del entorno', 'Skills personales de Codex', WARN,
                   f'En ~/.agents/skills/ hay {", ".join(state["user_collisions"])} con el mismo nombre que las del '
                   'estudio: Codex muestra las dos y puede elegir la tuya.',
                   'Renombrá o mové las tuyas de ~/.agents/skills/ (el estudio no las toca)', PERSON)


def check_hyperframes_browser(report: Report) -> None:
    """El Chrome con el que HyperFrames dibuja las tarjetas (presentacion/config.browser_path)."""
    group = 'Recomendado'
    try:
        presentation_config = _load('presentacion_config', TOOLS / 'presentacion' / 'config.py')
        browser = presentation_config.browser_path()
    except Exception as error:  # noqa: BLE001  una ruta rota se informa y el chequeo sigue
        report.add(group, 'Chrome para las tarjetas', WARN, f'{error}', 'Corregí o borrá HYPERFRAMES_BROWSER_PATH', PERSON)
        return
    if browser is not None:
        report.add(group, 'Chrome para las tarjetas', OK, f'HyperFrames dibuja con {browser}')
    else:
        report.add(group, 'Chrome para las tarjetas', INFO,
                   'No encontré Google Chrome instalado. Las ediciones con tarjetas lo usan si está; si no, '
                   'HyperFrames baja su propio navegador la primera vez (con red).',
                   'npx --yes hyperframes@0.8.140 browser ensure', COMMAND)


# ----------------------------------------------------------------------- velocidad

def check_encoder(report: Report) -> None:
    group = 'Velocidad'
    try:
        config = _load('editar_config_encoder', TOOLS / 'editar' / 'config.py')
        encoder = config.encoder_de_video()
    except Exception as error:  # noqa: BLE001
        report.add(group, 'Encoder de video', WARN, f'No se pudo probar: {error}')
        return
    if encoder == 'libx264':
        if SYSTEM == 'macos':
            report.add(group, 'Encoder de video', WARN,
                       'VideoToolbox no respondió a un encode de prueba: todo se codifica por CPU (libx264), '
                       'con el mismo resultado y bastante más lento. En una Mac con Intel es esperable.')
        else:
            report.add(group, 'Encoder de video', INFO,
                       'Sin placa NVIDIA que responda: todo se codifica por CPU (libx264), con el mismo resultado '
                       'y bastante más lento.')
    else:
        report.add(group, 'Encoder de video', OK, f'{encoder} (probado con un encode real)')


def check_gpu(report: Report) -> None:
    group = 'Velocidad'
    if SYSTEM == 'macos':
        machine = platform.machine()
        if machine == 'arm64':
            report.add(group, 'Transcripción', OK, 'Apple Silicon: la transcripción corre por CPU con int8 '
                                                   '(modelo small para elegir, el fino solo para los tramos elegidos).')
        else:
            report.add(group, 'Transcripción', INFO, f'Mac con {machine}: la transcripción corre por CPU y tarda más '
                                                     'que en una Mac con Apple Silicon.')
        return
    code, out, _ = run(['nvidia-smi', '--query-gpu=name,driver_version', '--format=csv,noheader'], timeout=20)
    gpu = out.strip().splitlines()[0] if code == 0 and out.strip() else None
    device = None
    try:
        transcribe = _load('transcribir_check', TOOLS / 'transcribir' / 'transcribir.py')
        device, _precision = transcribe.detectar_dispositivo()
    except Exception:  # noqa: BLE001  sin faster-whisper ya lo dice el chequeo de dependencias
        pass
    if gpu is None:
        report.add(group, 'Transcripción', INFO, 'Sin placa NVIDIA: la transcripción corre por CPU (modelo small '
                                                 'para elegir), que tarda más y alcanza.')
    elif device == 'cuda':
        report.add(group, 'Transcripción', OK, f'{gpu.split(",")[0].strip()}: la transcripción corre por CUDA '
                                               '(large-v3-turbo).')
    else:
        extra = install_fix('gpu') if _uv_available() else 'python -m pip install -e ".[gpu]"'
        report.add(group, 'Transcripción', WARN,
                   f'Hay una placa NVIDIA ({gpu.split(",")[0].strip()}) pero la transcripción no la puede usar: '
                   'faltan las librerías de CUDA. Corre por CPU, más lenta y con un modelo menor.', extra, COMMAND)


# ------------------------------------------------------------- riesgos del entorno

def _synced(path: Path) -> str | None:
    """El servicio que sincroniza esa carpeta, o None. Mira la ruta, y en macOS el iCloud de Documentos."""
    text = str(path).lower().replace('\\', '/')
    for marker, service in SYNCED_MARKERS:
        if marker in text:
            return service
    if SYSTEM == 'macos':
        home = Path.home()
        icloud = home / 'Library' / 'Mobile Documents' / 'com~apple~CloudDocs'
        for name in ('Documents', 'Desktop'):
            try:
                inside = path.resolve().is_relative_to((home / name).resolve())
            except (AttributeError, OSError):
                inside = str(path.resolve()).startswith(str((home / name).resolve()))
            if inside and (icloud / name).exists():
                return 'iCloud Drive (Escritorio y Documentos, probablemente)'
    return None


def check_working_directory(report: Report) -> None:
    group = 'Riesgos del entorno'
    try:
        here = Path.cwd().resolve()
    except OSError:
        return
    if here != ROOT.resolve():
        report.add(group, 'Carpeta de trabajo', WARN,
                   f'La sesión está parada en {here}, no en la raíz ({ROOT}): quedan afuera los permisos y las '
                   'reglas del repositorio.', f'Cerrá la app y abrí la carpeta {ROOT}', PERSON)
    else:
        report.add(group, 'Carpeta de trabajo', OK, f'la raíz del repositorio ({ROOT})')


def check_remotes(report: Report) -> None:
    group = 'Riesgos del entorno'
    if not GIT_OK:
        return
    try:
        github = _load('github_setup', HERE / 'github.py')
    except Exception as error:  # noqa: BLE001
        report.add(group, 'Remotos de git', INFO, f'No se pudo revisar: {error}')
        return
    if not github.is_repo(ROOT):
        report.add(group, 'Remotos de git', INFO,
                   'La carpeta no es un repositorio de git (se bajó como ZIP): tu marca no guarda versiones.',
                   'python tools/setup/github.py upstream', COMMAND)
        return
    found = github.remotes(ROOT)
    if not found:
        report.add(group, 'Remotos de git', OK, 'sin remotos: un push no va a ningún lado')
        return
    listing = ', '.join(f'{name} → {url}' for name, url in found.items())
    if github.origin_kind(ROOT) == 'template':
        report.add(group, 'Remotos de git', WARN,
                   f'{listing}. «origin» es el repositorio del que se copió el estudio: un push mandaría tu marca y '
                   'tu trabajo ahí. El arreglo lo renombra a «upstream» (de ahí se traen las actualizaciones) y le '
                   'apaga el push.', 'python tools/setup/github.py upstream', COMMAND)
    else:
        report.add(group, 'Remotos de git', OK, listing)


def check_personal_overrides(report: Report) -> None:
    group = 'Riesgos del entorno'
    home = Path.home() / '.claude'
    collisions = []
    for kind, project, personal, pattern in (
        ('skill', ROOT / '.claude' / 'skills', home / 'skills', '*'),
        ('agent', ROOT / '.claude' / 'agents', home / 'agents', '*.md'),
    ):
        if not project.is_dir() or not personal.is_dir():
            continue
        ours = {p.stem if p.is_file() else p.name for p in project.glob(pattern) if not p.name.startswith('.')}
        theirs = {p.stem if p.is_file() else p.name for p in personal.glob(pattern) if not p.name.startswith('.')}
        collisions += [f'{kind} {name}' for name in sorted(ours & theirs)]
    if collisions:
        report.add(group, 'Skills personales', WARN,
                   f'En ~/.claude/ hay {", ".join(collisions)} con el mismo nombre que las de este repositorio. '
                   'La personal gana en silencio: el estudio no va a correr la versión que creés.',
                   'Renombrá o mové las tuyas de ~/.claude/ (el estudio no las toca)', PERSON)
    else:
        report.add(group, 'Skills personales', OK, 'ninguna con el mismo nombre que las del estudio')
    if (home / 'CLAUDE.md').is_file():
        report.add(group, 'Instrucciones globales', INFO,
                   'Existe ~/.claude/CLAUDE.md: se suma a las reglas de este repositorio. Si alguna choca, el '
                   'resultado se vuelve impredecible.')


def check_synced(report: Report) -> None:
    group = 'Riesgos del entorno'
    service = _synced(ROOT)
    if service:
        report.add(group, 'Carpeta sincronizada', WARN,
                   f'El repositorio está dentro de {service}. Los videos y los renders de workspace/ pesan gigas: '
                   'la sincronización los sube, puede bloquearlos a mitad de un render y llena la cuenta.',
                   'Mové el repositorio a una carpeta que no se sincronice (por ejemplo, una carpeta «estudio» en tu '
                   'usuario) y volvé a abrir Claude Code ahí', PERSON)
    else:
        report.add(group, 'Carpeta sincronizada', OK, 'el repositorio no está en una carpeta sincronizada')


# -------------------------------------------------------------------- configuración

def check_configuration(report: Report) -> None:
    group = 'Configuración'
    try:
        import studio_config
        studio_config.config()
    except Exception as error:  # noqa: BLE001
        report.add(group, 'config.json', BLOCK, f'No se puede leer: {error}', 'Corregí el JSON de config.json', PERSON)
        return
    report.add(group, 'config.json', OK, f'idioma {studio_config.language()}, zona horaria {studio_config.timezone()}')

    for variable, key in studio_config.FOLDER_KEYS.items():
        value, source = studio_config.folder_value(variable)
        if not value:
            continue
        path = Path(value)
        inside_workspace = studio_config.WORKSPACE.resolve() in path.resolve().parents
        if not path.is_dir():
            if inside_workspace:
                report.add(group, f'folders.{key}', INFO, f'{path}: no existe todavía; se crea sola al usarla.')
            else:
                report.add(group, f'folders.{key}', WARN, f'{path} ({source}) no existe o no es una carpeta.',
                           f'Corregí "folders.{key}" en config.json o creá la carpeta', PERSON)
            continue
        service = None if inside_workspace else _synced(path)
        if service:
            report.add(group, f'folders.{key}', WARN,
                       f'{path} está dentro de {service}: los videos no van en una carpeta sincronizada.',
                       f'Apuntá "folders.{key}" de config.json a una carpeta local', PERSON)

    try:
        brand_check = _load('brand_check_setup', HERE / 'brand_check.py')
        data = brand_check.report()
    except Exception as error:  # noqa: BLE001
        report.add(group, 'brand.json', BLOCK, f'No se pudo revisar: {error}')
        return
    errors = [item['text'] for item in data['findings'] if item['level'] == 'error']
    warnings = [item['text'] for item in data['findings'] if item['level'] == 'aviso']
    if errors:
        report.add(group, 'brand.json', BLOCK, '; '.join(errors),
                   'Corregí brand/brand.json (python tools/setup/brand_check.py dice qué)', PERSON)
    elif warnings:
        report.add(group, 'brand.json', WARN, '; '.join(warnings),
                   'python tools/setup/brand_check.py dice qué revisar', PERSON)
    else:
        report.add(group, 'brand.json', OK, 'los colores se leen bien')
    pending = [name for name, status in data['text_files'].items() if status != 'complete']
    if pending:
        labels = ', '.join(f'{name} {brand_check.STATUS_LABELS.get(status, status)}'
                           for name, status in data['text_files'].items() if status != 'complete')
        report.add(group, 'brand/', INFO, f'{labels}. Se completa con /arranque.')
    else:
        report.add(group, 'brand/', OK, 'perfil, avatar, voz, temas y canales completos')

    try:
        llamados = _load('llamados_setup', TOOLS / 'clips' / 'llamados.py')
        catalog = llamados.leer()
        words = catalog.get('orden') or []
        report.add(group, 'Llamados de los clips', OK,
                   f'{", ".join(words)}' if words else 'catálogo vacío: los clips cierran sin llamado')
    except Exception as error:  # noqa: BLE001
        report.add(group, 'Llamados de los clips', BLOCK, f'brand/llamados.json no sirve: {error}',
                   'python tools/clips/llamados.py dice qué corregir', PERSON)

    try:
        connections = _load('connections_setup', HERE / 'connections.py')
        blocks = connections.state()['blocks']
        summary = ', '.join(f'{b["name"]} {b["state"]}' for b in blocks)
        report.add(group, 'Conexiones (opcionales)', INFO, f'{summary}. Se configuran con /conectar.')
    except Exception as error:  # noqa: BLE001
        report.add(group, 'Conexiones (opcionales)', INFO, f'No se pudo leer el estado: {error}')


# ------------------------------------------------------------------------- salida

GROUP_ORDER = ('Requerido', 'Recomendado', 'Velocidad', 'Riesgos del entorno', 'Configuración')


def render(report: Report) -> str:
    lines = [f'Chequeo del estudio — {datetime.now():%Y-%m-%d %H:%M} — {platform.system()} {platform.machine()}', '']
    for group in GROUP_ORDER:
        items = [item for item in report.items if item['group'] == group]
        if not items:
            continue
        lines.append(group)
        for item in items:
            lines.append(f'  [{item["level"]}] {item["name"]}: {item["detail"]}')
        lines.append('')
    to_fix = [item for item in report.items if item['fix'] and item['level'] in (BLOCK, WARN)]
    commands = [item for item in to_fix if item['fix_kind'] == COMMAND]
    person = [item for item in to_fix if item['fix_kind'] != COMMAND]
    if commands:
        lines.append('Se arregla con un comando')
        for n, item in enumerate(commands, 1):
            lines.append(f'  {n}. {item["name"]}: {item["fix"]}')
        lines.append('')
    if person:
        lines.append('Necesita a la persona')
        for n, item in enumerate(person, 1):
            lines.append(f'  {n}. {item["name"]}: {item["fix"]}')
        lines.append('')
    lines.append(f'ESTADO: {report.status}')
    return '\n'.join(lines)


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser(description='Prueba que esta máquina pueda correr el estudio.')
    parser.add_argument('--json', action='store_true', help='El informe en JSON')
    args = parser.parse_args(argv)

    moved = _in_studio_python(sys.argv[1:] if argv is None else argv)
    if moved is not None:
        return moved

    report = Report()
    if check_python(report):
        check_dependencies(report)
        if check_ffmpeg(report):
            check_filters(report)
        check_chromium(report)
    check_git(report)
    check_installers(report)
    check_node(report)
    check_assistant_cli(report)
    if shutil.which('ffmpeg'):
        check_encoder(report)
    check_gpu(report)
    check_working_directory(report)
    check_local_tools(report)
    check_remotes(report)
    check_personal_overrides(report)
    check_synced(report)
    check_configuration(report)
    check_codex(report)

    if args.json:
        print(json.dumps({'status': report.status, 'items': report.items}, ensure_ascii=False, indent=2))
    else:
        print(render(report))
    return 3 if report.status == 'BLOQUEADO' else 0


if __name__ == '__main__':
    sys.exit(main())
