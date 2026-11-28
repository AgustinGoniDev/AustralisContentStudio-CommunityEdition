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
- `.tools/` guarda los programas que instaló `tools/setup/install.py` sin
  contraseña (ffmpeg, Node, uv, gh). Al importar este módulo, sus carpetas
  pasan al principio del PATH del proceso: los motores los encuentran antes que
  los del sistema.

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
LOCAL_TOOLS = ROOT / '.tools'


class ConfigError(RuntimeError):
    """Un valor de configuración falta, no se puede leer o apunta a algo que no existe."""


# ------------------------------------------------------------- herramientas locales

def local_tool_dirs() -> list[Path]:
    """Las carpetas de .tools/ donde tools/setup/install.py deja ffmpeg, Node, uv y gh.

    Es la instalación sin contraseña: binarios con versión fija dentro del
    repositorio, ignorados por git. Van antes que los del sistema en el PATH,
    así un ffmpeg del sistema sin libass no le gana al que se instaló.
    """
    node = LOCAL_TOOLS / 'node'
    return [LOCAL_TOOLS / 'bin', node if os.name == 'nt' else node / 'bin']


def use_local_tools() -> list[str]:
    """Pone las carpetas de .tools/ que existen al principio del PATH de este proceso.

    Lo que este proceso lance después (ffmpeg, ffprobe, node, gh) las encuentra
    primero. Devuelve las que sumó. Se llama al importar este módulo.
    """
    current = os.environ.get('PATH', '')
    parts = current.split(os.pathsep) if current else []
    known = {os.path.normcase(os.path.normpath(p)) for p in parts if p}
    added = []
    for folder in reversed(local_tool_dirs()):
        if folder.is_dir() and os.path.normcase(os.path.normpath(str(folder))) not in known:
            parts.insert(0, str(folder))
            added.insert(0, str(folder))
    if added:
        os.environ['PATH'] = os.pathsep.join(parts)
    return added


use_local_tools()


# --------------------------------------------------------------------- config.json

CONFIG_DEFAULTS: dict[str, Any] = {
    # Con qué asistente se usa el estudio: claude (Claude Code) o codex. Lo cambia
    # tools/setup/codex.py; el panel corre el CLI de ese asistente para elegir los
    # momentos de los clips.
    'assistant': 'claude',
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


ASSISTANTS = ('claude', 'codex')


def assistant() -> str:
    """El asistente con que se usa el estudio: claude o codex. STUDIO_ASSISTANT lo pisa en una corrida."""
    value = os.environ.get('STUDIO_ASSISTANT') or config().get('assistant') or 'claude'
    text = str(value).strip().lower()
    if text not in ASSISTANTS:
        raise ConfigError(f'"assistant" de config.json tiene que ser "claude" o "codex" (dice {value!r}).')
    return text


def studio_python() -> Path | None:
    """El Python del estudio (.venv, que crea tools/setup/bootstrap.sh), si existe.

    Sin el hook de inicio de Claude Code (en Codex, o en una terminal propia),
    `python` puede ser otro: este es el que tiene las dependencias.
    """
    candidate = ROOT / '.venv' / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
    return candidate if candidate.is_file() else None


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
        'titles': 'Montserrat',
        'body': 'Inter',
        'emphasis': 'Instrument Serif',
        'mono': 'JetBrains Mono',
        'files': {},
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


# ----------------------------------------------------------------------- tipografías

FONT_ROLES = ('titles', 'body', 'emphasis', 'mono')
"""Los papeles de las tipografías de las piezas en HTML (tarjetas, presentaciones, carrusel, tablero)."""

GOOGLE_FONTS: dict[str, str] = {
    'Montserrat': 'Montserrat:wght@700;800;900',
    'Inter': 'Inter:wght@300;400;500;600',
    'Instrument Serif': 'Instrument+Serif:ital@0;1',
    'JetBrains Mono': 'JetBrains+Mono:wght@400;500;700',
}
"""Las familias del tema de partida, con los pesos que usan las piezas. Son de Google Fonts (licencia
SIL OFL) y el navegador las baja al dibujar: hace falta red. Una familia que no está acá necesita su
archivo en `fonts.files`, que viaja embebido en cada pieza y no necesita red."""

_FONT_MIME = {'.ttf': ('font/ttf', 'truetype'), '.otf': ('font/otf', 'opentype'),
              '.woff': ('font/woff', 'woff'), '.woff2': ('font/woff2', 'woff2')}


def fonts() -> dict[str, Any]:
    """El grupo `fonts` de la marca, completo con el tema de partida."""
    data = dict(BRAND_DEFAULTS['fonts'])
    data.update(brand().get('fonts') or {})
    return data


def display_font() -> tuple[str, Path]:
    """(nombre, archivo) de la tipografía de los subtítulos, los títulos de los clips y la caja del llamado.

    Es un solo peso en un archivo (TTF u OTF): libass, Pillow y el navegador lo
    usan tal cual. El nombre es el que ve libass (la familia o el nombre
    completo de la tipografía). Si el archivo de brand.json no existe, se usa el
    del tema de partida, que viaja con el repositorio.
    """
    data = fonts()
    name = str(data.get('display') or BRAND_DEFAULTS['fonts']['display']).strip()
    path = brand_path(data.get('display_file'))
    if path is None or not path.is_file():
        return BRAND_DEFAULTS['fonts']['display'], _resolve(BRAND_DEFAULTS['fonts']['display_file'])
    return name, path


def display_font_is_default() -> bool:
    name, path = display_font()
    default = _resolve(BRAND_DEFAULTS['fonts']['display_file'])
    return name == BRAND_DEFAULTS['fonts']['display'] and path.resolve() == default.resolve()


def font_family(role: str) -> str:
    """La familia de un papel (`titles`, `body`, `emphasis`, `mono`), como se escribe en CSS."""
    value = str(fonts().get(role) or BRAND_DEFAULTS['fonts'][role]).strip()
    return value or BRAND_DEFAULTS['fonts'][role]


def _font_files(family: str) -> list[dict[str, Any]]:
    """Los archivos que `fonts.files` declara para una familia: [{path, weight, style}]."""
    declared = (fonts().get('files') or {}).get(family)
    if not declared:
        return []
    items = declared if isinstance(declared, list) else [declared]
    out = []
    for item in items:
        if isinstance(item, str):
            item = {'file': item}
        if not isinstance(item, dict) or not item.get('file'):
            raise ConfigError(f'brand/brand.json: fonts.files["{family}"] tiene que ser una ruta, o una lista de '
                              f'rutas u objetos {{"file", "weight", "style"}}.')
        path = brand_path(item['file'])
        if path is None or not path.is_file():
            raise ConfigError(f'brand/brand.json: fonts.files["{family}"] apunta a {path}, que no existe.')
        if path.suffix.lower() not in _FONT_MIME:
            raise ConfigError(f'brand/brand.json: {path.name} no es una tipografía que lea el navegador '
                              f'(TTF, OTF, WOFF o WOFF2).')
        out.append({'path': path, 'weight': str(item.get('weight') or '100 900'),
                    'style': str(item.get('style') or 'normal')})
    return out


def font_problems() -> list[str]:
    """Lo que no va a verse como dice brand.json: una familia sin archivo que no es del tema de partida."""
    problems = []
    for role in FONT_ROLES:
        family = font_family(role)
        try:
            files = _font_files(family)
        except ConfigError as error:
            problems.append(str(error).replace('brand/brand.json: ', ''))
            continue
        if not files and family not in GOOGLE_FONTS:
            problems.append(f'fonts.{role} es «{family}», que no tiene archivo en fonts.files: las piezas en HTML '
                            f'la van a dibujar con otra letra. Sumá el archivo (ver brand/fonts/LEEME.md).')
    return problems


def font_links() -> list[str]:
    """Los links de Google Fonts de las familias del tema de partida que no tienen archivo propio."""
    families = []
    for role in FONT_ROLES:
        family = font_family(role)
        try:
            has_file = bool(_font_files(family))
        except ConfigError:
            has_file = False
        if not has_file and family in GOOGLE_FONTS and GOOGLE_FONTS[family] not in families:
            families.append(GOOGLE_FONTS[family])
    if not families:
        return []
    return ['https://fonts.googleapis.com/css2?' + '&'.join(f'family={f}' for f in families) + '&display=swap']


def font_faces_css() -> str:
    """Los @font-face de las familias con archivo propio, embebidos en base64.

    Embebidos y no por ruta: Chrome no carga una tipografía file:/// desde una
    página armada en memoria, y una presentación tiene que abrir sola en
    cualquier máquina.
    """
    import base64

    rules = []
    seen = set()
    for role in FONT_ROLES:
        family = font_family(role)
        if family in seen:
            continue
        seen.add(family)
        for item in _font_files(family):
            mime, fmt = _FONT_MIME[item['path'].suffix.lower()]
            data = base64.b64encode(item['path'].read_bytes()).decode()
            rules.append(f'@font-face {{ font-family:"{family}"; src:url(data:{mime};base64,{data}) format("{fmt}"); '
                         f'font-weight:{item["weight"]}; font-style:{item["style"]}; font-display:block; }}')
    return '\n'.join(rules)


# ----------------------------------------------------------------------- tema visual

DERIVED_COLORS: dict[str, tuple[str, str, str | None, float]] = {
    # nombre: (color con el tema de partida, color de la marca del que sale, hacia qué color, cuánto)
    'accent-light': ('#7CF5DC', 'accent', '#FFFFFF', 0.50),
    'accent-pale': ('#9FFBE6', 'accent', '#FFFFFF', 0.62),
    'accent-mist': ('#C9F7EE', 'accent', '#FFFFFF', 0.80),
    'accent-haze': ('#BEFFF0', 'accent', '#FFFFFF', 0.75),
    'accent-bright': ('#10C9A6', 'accent', '#FFFFFF', 0.06),
    'deep-tint': ('#12302C', 'deep', 'accent', 0.15),
    'deep-shade': ('#080F11', 'deep', '#000000', 0.33),
    'danger-light': ('#FFD9D9', 'danger', '#FFFFFF', 0.75),
    'danger-soft': ('#FFB4B4', 'danger', '#FFFFFF', 0.50),
    # Las tarjetas animadas (tools/motion/mg_reel.py): el vidrio de la tarjeta, los velos y los fondos.
    'elevated-tint': ('#112425', 'elevated', 'accent', 0.04),
    'deep-dim': ('#0A1214', 'deep', '#000000', 0.17),
    'deep-low': ('#080E10', 'deep', '#000000', 0.35),
    'deep-night': ('#060C0E', 'deep', '#000000', 0.47),
    'deep-glow': ('#0C1E1E', 'deep', 'accent', 0.045),
    # Los gráficos de los videos de 16:9 (tools/animar/tipos.py y escenas.py): el acento claro de los
    # brillos y las bajadas, los velos, el vidrio de las tarjetas, la captura y el celular dibujados.
    'accent-soft': ('#8CE4D4', 'accent', '#FFFFFF', 0.55),
    'deep-veil': ('#0C2020', 'deep', 'accent', 0.06),
    'deep-abyss': ('#040A0C', 'deep', '#000000', 0.55),
    'deep-ink': ('#081012', 'deep', '#000000', 0.30),
    'deep-hush': ('#0A1416', 'deep', '#000000', 0.12),
    'deep-fade': ('#0B1416', 'deep', '#000000', 0.10),
    'deep-void': ('#04080A', 'deep', '#000000', 0.62),
    'deep-pit': ('#070C0D', 'deep', '#000000', 0.45),
    'elevated-lift': ('#122224', 'elevated', '#FFFFFF', 0.02),
    'elevated-glass': ('#1D2B2E', 'elevated', '#FFFFFF', 0.06),
    'text-mist': ('#E8EEF5', 'text', 'overlay_text_soft', 0.40),
    # Las presentaciones (armar-presentacion-yt): el fondo de la terminal dibujada.
    'deep-well': ('#060D0E', 'deep', '#000000', 0.42),
}
"""Los tonos que las piezas usan y no son de la paleta, cada uno atado a un color de la marca.

Con el tema de partida cada tono es exactamente el de siempre (así una pieza de
partida sale igual que antes). Con otra paleta, el tono es la mezcla de su color
de la marca hacia el color que dice (otro de la marca o un hex fijo), en esa
proporción. Un motor que necesita un tono nuevo lo suma acá, nunca escribe el
hex en su CSS.
"""


def _mix(a: str, b: str, t: float) -> str:
    ra, ga, ba = (int(a[i:i + 2], 16) for i in (1, 3, 5))
    rb, gb, bb = (int(b[i:i + 2], 16) for i in (1, 3, 5))
    return '#' + ''.join(f'{round(x + (y - x) * t):02X}' for x, y in ((ra, rb), (ga, gb), (ba, bb)))


def derived_color(name: str) -> str:
    """Un tono de DERIVED_COLORS como #RRGGBB, para la marca de brand.json."""
    literal, anchor, toward, amount = DERIVED_COLORS[name]
    keys = [anchor] + ([toward] if toward and not toward.startswith('#') else [])
    if all(color(k) == _hex(BRAND_DEFAULTS['colors'][k], k) for k in keys):
        return literal
    target = toward if toward and toward.startswith('#') else color(toward or anchor)
    return _mix(color(anchor), target, amount)


def _triplet(hex_color: str) -> str:
    return ', '.join(str(int(hex_color[i:i + 2], 16)) for i in (1, 3, 5))


def theme_tokens() -> dict[str, str]:
    """Las variables CSS de la marca: cada color (`--accent`) con su terna (`--accent-rgb`, para
    `rgba(var(--accent-rgb), .5)`), los tonos derivados y las cuatro familias (`--f-titles`...)."""
    tokens: dict[str, str] = {}
    for key in BRAND_DEFAULTS['colors']:
        value = color(key)
        name = key.replace('_', '-')
        tokens[f'--{name}'] = value
        tokens[f'--{name}-rgb'] = _triplet(value)
    for name in DERIVED_COLORS:
        value = derived_color(name)
        tokens[f'--{name}'] = value
        tokens[f'--{name}-rgb'] = _triplet(value)
    for key in BRAND_DEFAULTS['subtitles']:
        tokens[f'--sub-{key.replace("_", "-")}'] = color(key, 'subtitles')
    for role in FONT_ROLES:
        tokens[f'--f-{role}'] = f'"{font_family(role)}"'
    return tokens


def theme_css(selector: str = ':root') -> str:
    """El bloque de variables de la marca, listo para una hoja de estilos."""
    body = '\n'.join(f'  {name}: {value};' for name, value in theme_tokens().items())
    return f'{selector} {{\n{body}\n}}'


THEME_START = '<!-- brand-theme:start -->'
THEME_END = '<!-- brand-theme:end -->'


def theme_head() -> str:
    """Lo que va en el <head> de una pieza en HTML: las tipografías y las variables de la marca.

    Va entre THEME_START y THEME_END, así `python tools/theme/theme.py apply`
    lo reemplaza en una pieza ya hecha cuando cambia la marca.
    """
    parts = [THEME_START]
    parts += [f'<link rel="stylesheet" href="{url}">' for url in font_links()]
    faces = font_faces_css()
    parts.append('<style id="brand-theme">\n' + (faces + '\n' if faces else '') + theme_css() + '\n</style>')
    parts.append(THEME_END)
    return '\n'.join(parts)


def brand_image(key: str) -> Path | None:
    """La ruta del logo (`logo`) o el isotipo (`isotype`) de brand.json, o None si no hay o no existe."""
    path = brand_path(brand().get(key))
    return path if path is not None and path.is_file() else None


def image_data_uri(path: Path) -> str:
    """Una imagen como data URI, para que la pieza la lleve adentro."""
    import base64

    mime = {'.svg': 'image/svg+xml', '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg',
            '.webp': 'image/webp'}.get(path.suffix.lower(), 'application/octet-stream')
    return f'data:{mime};base64,{base64.b64encode(path.read_bytes()).decode()}'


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
    print(f'idioma: {language()}   zona horaria: {timezone()}   asistente: {config().get("assistant")}')
    print(f'Python del estudio: {studio_python() or "no está (.venv no existe)"}')
    for variable, key in FOLDER_KEYS.items():
        value, source = folder_value(variable)
        if value:
            state = 'existe' if Path(value).is_dir() else 'no existe'
            print(f'folders.{key} ({variable}) = {value}  ({source}, {state})')
        else:
            print(f'folders.{key} ({variable}): sin configurar')
    print(f'marca: {BRAND_FILE if BRAND_FILE.exists() else "sin brand.json (tema de partida)"}; tema: {brand().get("theme")}')
    print(f'.env: {"está" if ENV_FILE.exists() else "no está"} (las claves no se muestran)')
    local = [str(p) for p in local_tool_dirs() if p.is_dir()]
    print(f'herramientas locales: {", ".join(local) if local else "ninguna (.tools/ no existe)"}')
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
