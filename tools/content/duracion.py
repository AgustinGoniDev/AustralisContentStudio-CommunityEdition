#!/usr/bin/env python3
"""
Cuánto tarda en decirse un gancho y un reel, contando palabras al ritmo de
config.json. Es la cuenta del método (method/producir-reels.md, pasos 5 y 6),
hecha por un script para que nadie la estime de cabeza.

    python tools/content/duracion.py --gancho "<A>" --gancho "<B>" --gancho "<C>" \
        [--cuerpo "<texto>" | --cuerpo-archivo <ruta>] [--json]

config.json, "reels":
- `words_per_second`: el ritmo. El de partida es el del método; si medís el tuyo
  (las palabras de un reel editado divididas por sus segundos), cambialo ahí.
- `hook_max_words`: el tope del gancho, en palabras.
- `min_seconds` y `max_seconds`: el rango del reel a cámara.

Un cuerpo en viñetas se improvisa, y lo dicho suele salir más largo que lo
escrito: con viñetas, los segundos son un piso y la salida lo dice.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import studio_config  # noqa: E402  config.json

WORD_RE = re.compile(r"[\w'’-]+", re.UNICODE)
BULLET_RE = re.compile(r'^\s*(?:[-*•]|\d+[.)])\s+', re.M)


def words(text: str) -> int:
    return len(WORD_RE.findall(text or ''))


def settings(config: dict[str, Any] | None = None) -> dict[str, float]:
    reels = (config if config is not None else studio_config.config()).get('reels') or {}
    return {
        'words_per_second': float(reels.get('words_per_second') or 2.5),
        'hook_max_words': int(reels.get('hook_max_words') or 12),
        'min_seconds': float(reels.get('min_seconds') or 30),
        'max_seconds': float(reels.get('max_seconds') or 60),
    }


def measure(hooks: list[str], body: str | None, cfg: dict[str, float]) -> dict[str, Any]:
    rate = cfg['words_per_second']
    out: dict[str, Any] = {'ritmo': rate, 'tope_gancho_palabras': cfg['hook_max_words'],
                           'rango_reel_s': [cfg['min_seconds'], cfg['max_seconds']], 'ganchos': []}
    body_words = words(body) if body else None
    bullets = bool(body and BULLET_RE.search(body))
    if body is not None:
        out['cuerpo'] = {'palabras': body_words, 'segundos': round(body_words / rate, 1), 'viñetas': bullets}
    for letter, hook in zip('ABCDEFGHIJ', hooks):
        n = words(hook)
        item: dict[str, Any] = {'letra': letter, 'palabras': n, 'segundos': round(n / rate, 1),
                                'pasa_del_tope': n > cfg['hook_max_words']}
        if body is not None:
            seconds = round((n + body_words) / rate, 1)
            item['reel_s'] = seconds
            item['reel_es_piso'] = bullets
            if seconds > cfg['max_seconds']:
                item['reel_rango'] = 'pasa del máximo'
            elif seconds < cfg['min_seconds']:
                item['reel_rango'] = 'debajo del mínimo' + (' (piso: con viñetas puede alcanzar)' if bullets else '')
            else:
                item['reel_rango'] = 'dentro del rango'
        out['ganchos'].append(item)
    return out


def describe(result: dict[str, Any]) -> str:
    lines = [f'Ritmo: {result["ritmo"]} palabras por segundo (config.json, "reels"). Tope del gancho: '
             f'{result["tope_gancho_palabras"]} palabras. Reel a cámara: de {result["rango_reel_s"][0]:g} a '
             f'{result["rango_reel_s"][1]:g} s.']
    body = result.get('cuerpo')
    if body:
        lines.append(f'Cuerpo: {body["palabras"]} palabras, {body["segundos"]} s'
                     + (' (en viñetas: es un piso, lo dicho suele salir más largo)' if body['viñetas'] else '') + '.')
    for hook in result['ganchos']:
        text = f'Gancho {hook["letra"]}: {hook["palabras"]} palabras, {hook["segundos"]} s'
        if hook['pasa_del_tope']:
            text += ', PASA DEL TOPE'
        if 'reel_s' in hook:
            text += f'; el reel con este gancho, {hook["reel_s"]} s{" o más" if hook["reel_es_piso"] else ""}: ' \
                    f'{hook["reel_rango"]}'
        lines.append(text + '.')
    return '\n'.join(lines)


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser(description='Cuánto tarda en decirse un gancho y un reel.')
    parser.add_argument('--gancho', action='append', default=[], help='Repetible: un gancho por vez, en orden A, B, C')
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--cuerpo', help='El cuerpo, del problema al cierre, sin el gancho')
    group.add_argument('--cuerpo-archivo', help='Un archivo con el cuerpo')
    parser.add_argument('--json', action='store_true')
    args = parser.parse_args(argv)
    if not args.gancho:
        parser.error('hace falta al menos un --gancho')
    body = Path(args.cuerpo_archivo).read_text(encoding='utf-8') if args.cuerpo_archivo else args.cuerpo
    result = measure(args.gancho, body, settings())
    print(json.dumps(result, ensure_ascii=False, indent=1) if args.json else describe(result))
    return 0


if __name__ == '__main__':
    sys.exit(main())
