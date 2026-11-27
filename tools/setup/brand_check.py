#!/usr/bin/env python3
"""
La marca de la persona, revisada: que brand/brand.json sirva para un render y
en qué estado están los archivos de texto de brand/ que escribe el arranque.

- Cada color de `colors` y de `subtitles` tiene que leerse como #RRGGBB (o
  #RGB). Se lee con la misma función que usan los motores
  (studio_config.color): si acá pasa, en el render también.
- Una clave que no es de la plantilla se avisa: ningún motor la lee, y casi
  siempre es un error de tipeo.
- Las rutas (logo, isotipo, archivo e ícono de la marca de agua, tipografías)
  tienen que existir. Las de la marca de agua son las únicas que frenan un render.
- Cada familia de `fonts` (titles, body, emphasis, mono) tiene que ser una del
  tema de partida o tener su archivo en `fonts.files`; si no, las piezas en HTML
  la dibujan con otra letra.
- Los archivos de texto (perfil, avatar, voz, temas, canales) dicen en su
  encabezado `status: template | draft | complete`: sin completar, a medias o
  completo.

`paleta` arma los dos grupos de colores enteros a partir de tres o cuatro
colores base, mezclándolos en proporciones fijas. Es una propuesta: se le
muestra a la persona antes de escribirla, y `--escribir` la guarda en
brand.json sin tocar el resto del archivo.

Uso, desde la raíz del repositorio:
    python tools/setup/brand_check.py             revisa la marca (sale con 1 si algo frena un render)
    python tools/setup/brand_check.py --json
    python tools/setup/brand_check.py paleta --fondo "#101418" --acento "#FF5A36"
        [--texto "#FFFFFF"] [--resaltado "#FFD60A"] [--claro "#FAF4D3"] [--peligro "#FF6B6B"] [--escribir]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import studio_config  # noqa: E402  la raíz, brand/brand.json y el tema de partida

TEXT_FILES = ('perfil.md', 'avatar.md', 'voz.md', 'temas.md', 'canales.md')
"""Los archivos de texto que escribe el arranque, en el orden de la entrevista."""

STATUS_LABELS = {
    'template': 'sin completar',
    'draft': 'a medias',
    'complete': 'completo',
    'missing': 'no está',
    'unknown': 'sin encabezado de estado',
}

ERROR, WARNING, INFO = 'error', 'aviso', 'info'

PATH_KEYS = (('logo', 'logo'), ('isotype', 'isotipo'))


# --------------------------------------------------------------- archivos de texto

def text_file_status(path: Path) -> str:
    """El `status` del encabezado de un archivo de brand/: template, draft, complete, missing o unknown."""
    if not path.is_file():
        return 'missing'
    text = path.read_text(encoding='utf-8')
    match = re.match(r'^---\s*\n(.*?)\n---\s*(\n|$)', text, re.S)
    if not match:
        return 'unknown'
    for line in match.group(1).splitlines():
        key, _, value = line.partition(':')
        if key.strip() == 'status':
            value = value.strip()
            return value if value in ('template', 'draft', 'complete') else 'unknown'
    return 'unknown'


def text_files() -> dict[str, str]:
    """{archivo: status} de los cinco archivos de texto de brand/."""
    return {name: text_file_status(studio_config.BRAND_DIR / name) for name in TEXT_FILES}


# ------------------------------------------------------------------------ colores

def _rgb(hex_color: str) -> tuple[int, int, int]:
    value = studio_config._hex(hex_color, 'color')[1:]
    return int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16)


def _luminance(hex_color: str) -> float:
    """Luminancia relativa (WCAG 2), de 0 (negro) a 1 (blanco)."""
    def channel(c: int) -> float:
        c = c / 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = _rgb(hex_color)
    return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b)


def contrast(a: str, b: str) -> float:
    """El contraste WCAG entre dos colores: 1 (iguales) a 21 (negro sobre blanco)."""
    la, lb = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def mix(a: str, b: str, t: float) -> str:
    """El color que queda a `t` del camino de `a` hacia `b` (0 es `a`, 1 es `b`)."""
    return '#' + ''.join(f'{round(x + (y - x) * t):02X}' for x, y in zip(_rgb(a), _rgb(b)))


def palette(background: str, accent: str, text: str = '#FFFFFF', highlight: str | None = None,
            light: str | None = None, danger: str | None = None) -> dict[str, dict[str, str]]:
    """Los grupos `colors` y `subtitles` enteros, a partir de los colores base.

    Las proporciones son fijas, así la misma entrada da siempre la misma
    paleta. La tinta (la letra sobre una caja clara) es el más oscuro entre el
    fondo y el texto, para que funcione con una marca de fondo claro.
    """
    background = studio_config._hex(background, '--fondo')
    accent = studio_config._hex(accent, '--acento')
    text = studio_config._hex(text, '--texto')
    ink = background if _luminance(background) <= _luminance(text) else text
    colors = {
        'deep': background,
        'elevated': mix(background, text, 0.04),
        'cream': studio_config._hex(light, '--claro') if light else mix('#FFFFFF', accent, 0.10),
        'accent': accent,
        'accent_deep': mix(accent, '#000000', 0.14),
        'accent_dim': mix(accent, background, 0.70),
        'danger': studio_config._hex(danger, '--peligro') if danger else studio_config.BRAND_DEFAULTS['colors']['danger'],
        'text': text,
        'text_soft': mix(text, background, 0.45),
        'text_subtle': mix(text, background, 0.55),
        'ink': ink,
        'ink_soft': mix(ink, '#FFFFFF', 0.30),
        'overlay_text_soft': mix(text, background, 0.20),
    }
    subtitles = {
        'text': '#FFFFFF',
        'outline': '#000000',
        'highlight': studio_config._hex(highlight, '--resaltado') if highlight else accent,
        'title_text': ink,
        'title_box': '#FFFFFF',
        'pill_text': ink,
        'pill_background': mix('#FFFFFF', ink, 0.04),
    }
    return {'colors': colors, 'subtitles': subtitles}


def write_palette(groups: dict[str, dict[str, str]]) -> None:
    """Guarda los dos grupos en brand.json, sin tocar las demás claves ni su orden."""
    path = studio_config.BRAND_FILE
    data: dict[str, Any] = {}
    if path.exists():
        data = json.loads(path.read_text(encoding='utf-8'))
    for group, values in groups.items():
        data[group] = values
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    studio_config._brand_cache = None


# --------------------------------------------------------------------- validación

def validate() -> list[tuple[str, str]]:
    """La lista de hallazgos (nivel, texto). Un `error` frena un render; un `aviso`, no."""
    findings: list[tuple[str, str]] = []
    path = studio_config.BRAND_FILE
    if not path.exists():
        findings.append((INFO, 'No hay brand/brand.json: los motores usan el tema de partida.'))
        raw: dict[str, Any] = {}
    else:
        try:
            raw = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, json.JSONDecodeError) as error:
            return [(ERROR, f'brand/brand.json no se puede leer como JSON: {error}')]
        if not isinstance(raw, dict):
            return [(ERROR, 'brand/brand.json tiene que ser un objeto JSON.')]

    defaults = studio_config.BRAND_DEFAULTS
    for key in raw:
        if key not in defaults:
            findings.append((WARNING, f'La clave «{key}» no es de la plantilla: ningún motor la lee.'))

    studio_config._brand_cache = None
    for group in ('colors', 'subtitles'):
        values = raw.get(group, {})
        if not isinstance(values, dict):
            findings.append((ERROR, f'«{group}» tiene que ser un objeto con un color por clave.'))
            continue
        for key in values:
            if key not in defaults[group]:
                findings.append((WARNING, f'«{group}.{key}» no es de la plantilla: ningún motor la lee.'))
        bad = 0
        for key in defaults[group]:
            try:
                studio_config.color(key, group)
            except studio_config.ConfigError as error:
                bad += 1
                findings.append((ERROR, str(error).replace('brand/brand.json: ', '')))
        if not bad:
            findings.append((INFO, f'«{group}»: los {len(defaults[group])} colores se leen bien.'))

    if not any(level == ERROR for level, _ in findings):
        title = contrast(studio_config.color('title_text', 'subtitles'), studio_config.color('title_box', 'subtitles'))
        if title < 4.5:
            findings.append((WARNING, f'El título de los clips tiene poco contraste con su caja ({title:.1f}:1; '
                                      'conviene 4,5 o más): revisá subtitles.title_text y subtitles.title_box.'))
        callout = contrast(studio_config.color('text'), studio_config.color('deep'))
        if callout < 4.5:
            findings.append((WARNING, f'La frase de la caja del llamado tiene poco contraste con su fondo ({callout:.1f}:1; '
                                      'conviene 4,5 o más): revisá colors.text y colors.deep.'))

    brand = studio_config.brand()
    fonts = studio_config.fonts()
    for key in (raw.get('fonts') or {}):
        if key not in defaults['fonts']:
            findings.append((WARNING, f'«fonts.{key}» no es de la plantilla: ningún motor la lee.'))
    font_file = studio_config.brand_path(fonts.get('display_file'))
    if font_file is not None and not font_file.is_file():
        findings.append((WARNING, f'fonts.display_file apunta a {font_file}, que no existe: los subtítulos y los clips '
                                  'usan Montserrat ExtraBold, la del tema de partida.'))
    elif font_file is not None:
        try:
            from PIL import ImageFont
            face = ImageFont.truetype(str(font_file), 20)
            family, style = face.getname()
            declared = str(fonts.get('display') or '').strip().lower()
            known = {family.lower(), f'{family} {style}'.lower()}
            if declared and declared not in known:
                findings.append((WARNING, f'fonts.display dice «{fonts.get("display")}», pero el archivo se llama '
                                          f'«{family} {style}»: libass busca por ese nombre y, si no coincide, quema '
                                          f'los subtítulos de los clips con otra letra.'))
        except ImportError:
            pass
        except OSError as error:
            findings.append((WARNING, f'fonts.display_file no se pudo abrir como tipografía: {error}'))
    for problem in studio_config.font_problems():
        findings.append((WARNING, problem))

    for key, label in PATH_KEYS:
        target = studio_config.brand_path(brand.get(key))
        if target is not None and not target.is_file():
            findings.append((WARNING, f'El {label} ({key}) apunta a {target}, que no existe.'))
    if studio_config.brand_image('logo') is None and studio_config.brand_image('isotype') is None:
        findings.append((INFO, 'Sin logo ni isotipo: las presentaciones, el tablero y el carrusel salen sin ellos.'))

    mark = studio_config.watermark()
    mark_file = studio_config.brand_path(mark.get('file'))
    if mark_file is not None and not mark_file.is_file():
        findings.append((ERROR, f'watermark.file apunta a {mark_file}, que no existe: los clips no se montan '
                                'hasta corregirlo o vaciarlo.'))
    elif mark_file is None and not str(mark.get('text') or '').strip():
        findings.append((INFO, 'Sin marca de agua (watermark.text y watermark.file vacíos): los clips salen sin ella.'))
    icon = str(mark.get('icon') or 'youtube').strip()
    if mark_file is None and icon.lower() not in ('youtube', 'none', ''):
        if icon.lower() == 'isotype':
            if studio_config.brand_image('isotype') is None:
                findings.append((ERROR, 'watermark.icon dice «isotype», pero no hay isotipo: los clips con marca de '
                                        'agua no se montan hasta cargarlo o cambiar el ícono.'))
        else:
            icon_file = studio_config.brand_path(icon)
            if icon_file is None or not icon_file.is_file():
                findings.append((ERROR, f'watermark.icon apunta a {icon_file}, que no existe (vale «youtube», '
                                        '«isotype», «none» o la ruta de una imagen PNG).'))
            elif icon_file.suffix.lower() == '.svg':
                findings.append((ERROR, 'watermark.icon tiene que ser una imagen PNG o WEBP con transparencia, no un SVG.'))
    try:
        width = int(mark.get('width'))
        if width <= 0:
            raise ValueError
    except (TypeError, ValueError):
        findings.append((ERROR, f'watermark.width tiene que ser un número entero de píxeles. Dice: {mark.get("width")!r}'))
    try:
        opacity = float(mark.get('opacity'))
        if not 0.2 <= opacity <= 1:
            findings.append((WARNING, f'watermark.opacity ({opacity}) se lleva a un valor entre 0,2 y 1 al montar.'))
    except (TypeError, ValueError):
        findings.append((ERROR, f'watermark.opacity tiene que ser un número entre 0,2 y 1. Dice: {mark.get("opacity")!r}'))

    if not str(brand.get('name') or '').strip():
        findings.append((INFO, 'Sin nombre de marca («name» vacío): lo completa el arranque.'))
    if brand.get('theme') == defaults['theme']:
        findings.append((INFO, 'Los colores son los del tema de partida.'))
    return findings


# ---------------------------------------------------------------------- informe

def report() -> dict[str, Any]:
    findings = validate()
    return {
        'brand_json': 'no sirve' if any(level == ERROR for level, _ in findings) else 'sirve',
        'findings': [{'level': level, 'text': text} for level, text in findings],
        'text_files': text_files(),
    }


def _print_report(data: dict[str, Any]) -> None:
    print('brand/brand.json')
    for item in data['findings']:
        print(f'  [{item["level"]}] {item["text"]}')
    print('\nArchivos de texto de brand/')
    for name, status in data['text_files'].items():
        print(f'  {name}: {STATUS_LABELS.get(status, status)}')
    print(f'\nbrand.json: {data["brand_json"]}')


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8')

    parser = argparse.ArgumentParser(description='Revisa la marca de brand/ y arma una paleta.')
    parser.add_argument('--json', action='store_true', help='El informe en JSON')
    sub = parser.add_subparsers(dest='command')
    pal = sub.add_parser('paleta', help='Los grupos de colores enteros a partir de los colores base')
    pal.add_argument('--fondo', required=True, help='El color de fondo de la marca')
    pal.add_argument('--acento', required=True, help='El color de acento')
    pal.add_argument('--texto', default='#FFFFFF', help='El color del texto sobre el fondo (por defecto, blanco)')
    pal.add_argument('--resaltado', default=None, help='El resaltado de los subtítulos (por defecto, el acento)')
    pal.add_argument('--claro', default=None, help='Un tono claro de la marca (por defecto, sale del acento)')
    pal.add_argument('--peligro', default=None, help='El color de error o advertencia (por defecto, el de partida)')
    pal.add_argument('--escribir', action='store_true', help='Guarda la paleta en brand/brand.json y revisa')
    args = parser.parse_args(argv)

    if args.command == 'paleta':
        try:
            groups = palette(args.fondo, args.acento, args.texto, args.resaltado, args.claro, args.peligro)
        except studio_config.ConfigError as error:
            print(str(error).replace('brand/brand.json: ', ''), file=sys.stderr)
            return 1
        print(json.dumps(groups, ensure_ascii=False, indent=2))
        if not args.escribir:
            print('\nEs una propuesta: no se escribió nada. Con --escribir se guarda en brand/brand.json.',
                  file=sys.stderr)
            return 0
        write_palette(groups)
        print('\nGuardada en brand/brand.json.\n')

    data = report()
    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
    else:
        _print_report(data)
    return 1 if data['brand_json'] == 'no sirve' else 0


if __name__ == '__main__':
    sys.exit(main())
