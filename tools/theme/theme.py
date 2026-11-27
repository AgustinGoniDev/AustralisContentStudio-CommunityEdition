#!/usr/bin/env python3
"""
El tema visual de la marca para las piezas en HTML: las tarjetas animadas, las
presentaciones, el tablero y el carrusel.

Todo sale de brand/brand.json por studio_config: los colores como variables CSS
(`--accent`, y su terna `--accent-rgb` para `rgba(var(--accent-rgb), .5)`), los
tonos derivados, las cuatro familias (`--f-titles`, `--f-body`, `--f-emphasis`,
`--f-mono`) y sus tipografías (un link de Google Fonts para las del tema de
partida; las propias, embebidas). Ninguna hoja de estilos de las piezas escribe
un hex de la marca: usa estas variables.

Uso, desde la raíz del repositorio:
    python tools/theme/theme.py head                 el bloque para el <head> de una pieza
    python tools/theme/theme.py css                  solo las variables (:root { ... })
    python tools/theme/theme.py tokens [--json]      las variables, una por línea
    python tools/theme/theme.py apply <pieza.html>…  reemplaza el bloque de una pieza ya hecha
    python tools/theme/theme.py image logo|isotype   el logo o el isotipo como data URI (sale con 3 si no hay)
    python tools/theme/theme.py check                lo que no va a verse como dice brand.json

`apply` busca las marcas `<!-- brand-theme:start -->` y `<!-- brand-theme:end -->`
y cambia solo lo que hay entre ellas: el resto de la pieza no se toca.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import studio_config  # noqa: E402


def apply(path: Path) -> bool:
    """Reemplaza el bloque del tema en una pieza. Devuelve si cambió algo."""
    text = path.read_text(encoding='utf-8')
    start = text.find(studio_config.THEME_START)
    end = text.find(studio_config.THEME_END)
    if start < 0 or end < start:
        raise SystemExit(f'{path} no tiene las marcas del tema ({studio_config.THEME_START} ... '
                         f'{studio_config.THEME_END}): no sé dónde va.')
    new = text[:start] + studio_config.theme_head() + text[end + len(studio_config.THEME_END):]
    if new == text:
        return False
    path.write_text(new, encoding='utf-8')
    return True


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser(description='El tema visual de brand/brand.json para las piezas en HTML.')
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('head', help='El bloque para el <head>: tipografías y variables')
    sub.add_parser('css', help='Solo las variables, como :root { ... }')
    tokens = sub.add_parser('tokens', help='Las variables, una por línea')
    tokens.add_argument('--json', action='store_true')
    ap = sub.add_parser('apply', help='Reemplaza el bloque del tema en piezas ya hechas')
    ap.add_argument('files', nargs='+', type=Path)
    img = sub.add_parser('image', help='El logo o el isotipo como data URI')
    img.add_argument('key', choices=('logo', 'isotype'))
    sub.add_parser('check', help='Lo que no va a verse como dice brand.json')
    args = parser.parse_args(argv)

    try:
        if args.command == 'head':
            print(studio_config.theme_head())
        elif args.command == 'css':
            print(studio_config.theme_css())
        elif args.command == 'tokens':
            data = studio_config.theme_tokens()
            if args.json:
                print(json.dumps(data, ensure_ascii=False, indent=2))
            else:
                for name, value in data.items():
                    print(f'{name}: {value}')
        elif args.command == 'apply':
            for path in args.files:
                print(f'{path}: {"tema actualizado" if apply(path) else "sin cambios"}')
        elif args.command == 'image':
            path = studio_config.brand_image(args.key)
            if path is None:
                print(f'brand/brand.json no tiene {args.key} (o el archivo no existe).', file=sys.stderr)
                return 3
            print(studio_config.image_data_uri(path))
        elif args.command == 'check':
            problems = studio_config.font_problems()
            for line in problems:
                print(line)
            if not problems:
                print('Las tipografías de brand.json se pueden dibujar.')
            return 1 if problems else 0
    except studio_config.ConfigError as error:
        print(str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
