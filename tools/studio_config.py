#!/usr/bin/env python3
"""
La capa de configuración del estudio: el único lugar donde las herramientas
encuentran la raíz del repositorio y leen lo que es de la persona o de esta
máquina.

- La raíz es la primera carpeta, subiendo desde este archivo, que tiene el
  marcador `.studio-root`. No depende del directorio actual: el mismo motor lo
  puede lanzar una terminal parada en otro lado o el panel como subproceso.
- `config.json` guarda lo que no es secreto: el idioma, la zona horaria, las
  carpetas de esta máquina, la disposición de la grabación, los UTM, la vara de
  los outliers, el largo de los reels y a cuántos días se lee cada pieza.
- `.env` guarda las claves. Se lee solo cuando una herramienta pide una clave
  por su nombre, y nunca se imprime su valor.
- `brand/brand.json` guarda la marca: nombre, colores, fuentes, logo, isotipo
  y marca de agua. Lo que falte en el archivo se completa con el tema de
  partida (BRAND_DEFAULTS), así una marca a medio cargar no rompe un render.

Las carpetas conservan el nombre de variable que usan los motores (OBS_DIR,
EDITADOS_DIR, MUSICA_DIR...): cada una sale de una clave de `folders` en
config.json (FOLDER_KEYS). Una variable de entorno con ese nombre gana sobre el
archivo, para pisar un valor en una sola corrida.

`python tools/studio_config.py` imprime la configuración efectiva de esta
máquina, sin mostrar ninguna clave.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

MARKER = '.studio-root'


def _find_root() -> Path:
    here = Path(__file__).resolve().parent
    for folder in (here, *here.parents):
        if (folder / MARKER).is_file():
            return folder
    raise RuntimeError(
        f'No encontré la raíz del estudio (el archivo {MARKER}) subiendo desde {here}.'
    )


ROOT = _find_root()
TOOLS = ROOT / 'tools'
WORKSPACE = ROOT / 'workspace'
BRAND_DIR = ROOT / 'brand'
CONFIG_FILE = ROOT / 'config.json'
ENV_FILE = ROOT / '.env'
BRAND_FILE = BRAND_DIR / 'brand.json'
CALLOUTS_FILE = BRAND_DIR / 'llamados.json'
GLOSSARY_FILE = BRAND_DIR / 'glosario.json'
RULES_FILE = BRAND_DIR / 'reglas.md'


class ConfigError(RuntimeError):
    """Un valor de configuración falta, no se puede leer o apunta a algo que no existe."""


# --------------------------------------------------------------------- config.json

CONFIG_DEFAULTS: dict[str, Any] = {
    'language': 'es',
    'timezone': 'America/Argentina/Buenos_Aires',
    'folders': {
        'recordings': 'workspace/recordings',
        'clips_source': '',
        'edited': 'workspace/edited',
        'music': '',
        'hyperframes_tmp': '',
        'clips_work': '',
    },
    'layout': {
        'camera_column': [1410, 2560],
    },
    'utm': {
        'source': 'youtube',
        'medium': 'video',
        'own_domains': [],
        'destinations': [],
    },
    # La vara de un outlier (method/producir-video-youtube.md, paso 2).
    'outliers': {
        'min_views': 20000,
        'min_minutes': 8,
        'min_channel_median': 3000,
        'multiple_min': 3,
        'multiple_max': 60,
    },
    # El largo de un reel nativo (method/producir-reels.md, pasos 5 y 6).
    'reels': {
        'words_per_second': 2.5,
        'hook_max_words': 12,
        'min_seconds': 30,
        'max_seconds': 60,
    },
    # A cuántos días de publicada se lee cada pieza.
    'reading_days': {
        'outlier': 7,
        'servicio': 14,
        'instagram': 3,
    },
}

FOLDER_KEYS = {
    'OBS_DIR': 'recordings',
    'CLIPS_FUENTE_DIR': 'clips_source',
    'EDITADOS_DIR': 'edited',
    'MUSICA_DIR': 'music',
    'HYPERFRAMES_TMP_DIR': 'hyperframes_tmp',
    'CLIPS_TRABAJO_DIR': 'clips_work',
}
"""El nombre de variable que usan los motores -> su clave en `folders` de config.json."""

_config_cache: dict[str, Any] | None = None


def _merge(defaults: dict[str, Any], values: dict[str, Any]) -> dict[str, Any]:
    merged = dict(defaults)
    for key, value in values.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def _read_json(path: Path, what: str) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except FileNotFoundError:
        return {}
    except (OSError, json.JSONDecodeError) as error:
        raise ConfigError(f'No pude leer {what} ({path}): {error}') from error
    if not isinstance(data, dict):
        raise ConfigError(f'{path} tiene que ser un objeto JSON.')
    return data


def config() -> dict[str, Any]:
    """config.json completo, con los valores por defecto donde falte una clave."""
    global _config_cache
    if _config_cache is None:
        _config_cache = _merge(CONFIG_DEFAULTS, _read_json(CONFIG_FILE, 'config.json'))
    return _config_cache


def language() -> str:
    """El idioma del contenido (código ISO 639-1, como lo pide Whisper). Por defecto, es."""
    value = os.environ.get('STUDIO_LANGUAGE') or config().get('language') or 'es'
    return str(value).strip().lower()


def timezone() -> str:
    return str(config().get('timezone') or CONFIG_DEFAULTS['timezone'])


def camera_column(width: float) -> tuple[float, float]:
    """La columna de la cámara de la escena dividida, llevada a un cuadro de `width` de ancho."""
    start, reference = config()['layout'].get('camera_column') or CONFIG_DEFAULTS['layout']['camera_column']
    return float(start) * width / float(reference), float(width)


# ------------------------------------------------------------------------ carpetas

def _resolve(value: str) -> Path:
    path = Path(os.path.expanduser(value))
    return path if path.is_absolute() else ROOT / path


def folder_value(name: str) -> tuple[str | None, str | None]:
    """(valor, origen) de una carpeta por su nombre de variable, o (None, None) si no está.

    El entorno gana sobre config.json. Una ruta relativa se resuelve desde la raíz.
    """
    from_env = os.environ.get(name)
    if from_env is not None and from_env.strip():
        return str(_resolve(from_env.strip())), 'entorno'
    key = FOLDER_KEYS.get(name)
    if key is None:
        return None, None
    value = config()['folders'].get(key)
    if isinstance(value, str) and value.strip():
        return str(_resolve(value.strip())), 'config.json'
    return None, None


def folder(name: str, what: str | None = None, required: bool = True) -> Path | None:
    """La carpeta de una variable. Una carpeta de workspace/ se crea si falta; otra tiene que existir."""
    value, _source = folder_value(name)
    key = FOLDER_KEYS.get(name, name)
    if not value:
        if not required:
            return None
        raise ConfigError(
            f'Falta {name}{f": {what}" if what else ""}.\n'
            f'Se configura en config.json, en "folders": {{"{key}": "<ruta>"}}.\n'
            f'También sirve como variable de entorno {name}, para una sola corrida.'
        )
    path = Path(value)
    if not path.is_dir():
        if WORKSPACE in path.resolve().parents:
            path.mkdir(parents=True, exist_ok=True)
        else:
            raise ConfigError(
                f'{name} apunta a {path}, que no existe o no es una carpeta.\n'
                f'Corregí "folders.{key}" en config.json o creá la carpeta.'
            )
    return path


# ---------------------------------------------------------------------------- .env

def _parse_env_file() -> dict[str, str]:
    values: dict[str, str] = {}
    try:
        lines = ENV_FILE.read_text(encoding='utf-8').splitlines()
    except FileNotFoundError:
        return values
    for line in lines:
        line = line.strip()
        if not line or line.startswith('#') or '=' not in line:
            continue
        key, _, value = line.partition('=')
        key = key.strip().removeprefix('export ').strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in '"\'':
            value = value[1:-1]
        values[key] = value
    return values


def secret(name: str) -> str | None:
    """Una clave por su nombre: del entorno o de .env. Nunca se imprime."""
    value = os.environ.get(name)
    if value is not None and value.strip():
        return value.strip()
    value = _parse_env_file().get(name, '')
    return value or None


# --------------------------------------------------------------------------- marca

BRAND_DEFAULTS: dict[str, Any] = {
    'theme': 'Australis (tema de partida)',
    'name': '',
    'colors': {
        'deep': '#0C1618',
        'elevated': '#0F1D1F',
        'cream': '#FAF4D3',
        'accent': '#00C4A0',
        'accent_deep': '#00A886',
        'accent_dim': '#004643',
        'danger': '#FF6B6B',
        'text': '#FFFFFF',
        'text_soft': '#8693AB',
        'text_subtle': '#767B91',
        'ink': '#0C1618',
        'ink_soft': '#4A5A55',
        'overlay_text_soft': '#C9D2E0',
    },
    'subtitles': {
        'text': '#FFFFFF',
        'outline': '#000000',
        'highlight': '#FFD60A',
        'title_text': '#0C1618',
        'title_box': '#FFFFFF',
        'pill_text': '#0E0E10',
        'pill_background': '#F4F4F5',
    },
    'fonts': {
        'display': 'Montserrat ExtraBold',
        'display_file': 'tools/clips/assets/Montserrat-ExtraBold.ttf',
    },
    'logo': None,
    'isotype': None,
    'watermark': {
        'text': '',
        'icon': 'youtube',
        'file': None,
        'width': 330,
        'opacity': 0.9,
    },
    'vocabulary': '',
}

_brand_cache: dict[str, Any] | None = None


def brand() -> dict[str, Any]:
    """brand/brand.json, completado con el tema de partida donde falte una clave."""
    global _brand_cache
    if _brand_cache is None:
        _brand_cache = _merge(BRAND_DEFAULTS, _read_json(BRAND_FILE, 'brand/brand.json'))
    return _brand_cache


def _hex(value: Any, where: str) -> str:
    text = str(value or '').strip()
    if text.startswith('#'):
        text = text[1:]
    if len(text) == 3:
        text = ''.join(c * 2 for c in text)
    try:
        int(text, 16)
    except ValueError:
        text = ''
    if len(text) != 6:
        raise ConfigError(f'brand/brand.json: {where} tiene que ser un color hexadecimal (#RRGGBB). Dice: {value!r}')
    return '#' + text.upper()


def color(key: str, group: str = 'colors') -> str:
    """Un color de la marca como #RRGGBB, del grupo `colors` o `subtitles`."""
    values = brand().get(group) or {}
    if key not in values:
        values = BRAND_DEFAULTS[group]
    return _hex(values.get(key), f'{group}.{key}')


def rgb(key: str, group: str = 'colors') -> tuple[int, int, int]:
    value = color(key, group)[1:]
    return int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16)


def ass_color(hex_color: str, alpha: int = 0) -> str:
    """Un color #RRGGBB en el formato de ASS, &HAABBGGRR (alfa invertido: 00 es opaco)."""
    value = _hex(hex_color, 'color')[1:]
    return f'&H{alpha:02X}{value[4:6]}{value[2:4]}{value[0:2]}'


def watermark() -> dict[str, Any]:
    """La marca de agua de los clips: texto, ícono, archivo, ancho y opacidad."""
    data = dict(BRAND_DEFAULTS['watermark'])
    data.update(brand().get('watermark') or {})
    return data


def brand_path(value: str | None) -> Path | None:
    """Una ruta de brand.json (logo, archivo de la marca de agua): relativa a la raíz o absoluta."""
    if not value:
        return None
    return _resolve(str(value))


# ------------------------------------------------------------------ encoder de video

def encoder_candidates() -> list[str]:
    """El encoder por GPU que se prueba según el sistema, antes de caer a libx264.

    En macOS, VideoToolbox (Apple Silicon e Intel con el bloque de video de
    Apple). En Windows y Linux, NVENC, que solo responde con una placa NVIDIA y
    su driver. La prueba real la hace editar/config.encoder_de_video.
    """
    if sys.platform == 'darwin':
        return ['h264_videotoolbox']
    return ['h264_nvenc']


if __name__ == '__main__':
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8')
    print(f'raíz: {ROOT}')
    print(f'config.json: {"está" if CONFIG_FILE.exists() else "no está (valores por defecto)"}')
    print(f'idioma: {language()}   zona horaria: {timezone()}')
    for variable, key in FOLDER_KEYS.items():
        value, source = folder_value(variable)
        if value:
            state = 'existe' if Path(value).is_dir() else 'no existe'
            print(f'folders.{key} ({variable}) = {value}  ({source}, {state})')
        else:
            print(f'folders.{key} ({variable}): sin configurar')
    print(f'marca: {BRAND_FILE if BRAND_FILE.exists() else "sin brand.json (tema de partida)"}; tema: {brand().get("theme")}')
    print(f'.env: {"está" if ENV_FILE.exists() else "no está"} (las claves no se muestran)')
    print(f'ffmpeg: {shutil.which("ffmpeg") or "no está en el PATH"}')
    print(f'encoder por GPU a probar en esta plataforma ({sys.platform}): {", ".join(encoder_candidates())}')
    try:
        result = subprocess.run([sys.executable, str(TOOLS / 'editar' / 'config.py')], capture_output=True, text=True,
                                encoding='utf-8', timeout=120)
        encoder_line = next((line for line in result.stdout.splitlines() if line.startswith('encoder del render')), None)
        if encoder_line:
            print(encoder_line)
    except (OSError, subprocess.SubprocessError):
        pass
