#!/usr/bin/env python3
"""
El generador local de links con UTM. Reemplaza a cualquier servicio externo: los
links salen de `utm` en config.json y de nada más, así ningún link se escribe a
mano.

config.json:

    "utm": {
      "source": "youtube",                      utm_source de los links de un video
      "medium": "video",                        utm_medium de los links de un video
      "own_domains": ["midominio.com"],         dominios propios (además de los de los destinos)
      "destinations": [
        {"key": "recursos", "name": "Los recursos", "url": "https://midominio.com/recursos",
         "call_to_action": "Los recursos del video:", "position": 1}
      ]
    }

Cada destino es un lugar al que la persona lleva a quien la ve (su web, su lista,
una agenda). `key` va en utm_content; `call_to_action` es el llamado que va antes
del link en la descripción y en el comentario fijado; `position` ordena las líneas.

Uso, desde la raíz del repositorio:
    python tools/utm/utm.py estado
        qué hay configurado y qué falta
    python tools/utm/utm.py video <videoId|URL> [--salida <carpeta>/enlaces.json]
        un link por destino, con utm_campaign=<videoId> y utm_content=<key>; imprime
        las líneas de la descripción (el llamado y el link en la misma línea) y, con
        --salida, deja el JSON que valida aplicar-publicacion.js
    python tools/utm/utm.py link <url> --campaign <c> [--source s] [--medium m] [--content x]
        un link suelto (un post, un mensaje), con los UTM que se le pasen

Códigos de salida: 0 bien; 1 un dato no sirve; 3 falta configurar (sin destinos).
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import studio_config  # noqa: E402  la raíz y config.json

EXIT_OK, EXIT_INVALID, EXIT_NOT_CONFIGURED = 0, 1, 3

UTM_FIELDS = ('utm_source', 'utm_medium', 'utm_campaign', 'utm_content', 'utm_term')
KEY_RE = re.compile(r'^[a-z0-9][a-z0-9-]{0,39}$')
VIDEO_ID_RE = re.compile(r'^[A-Za-z0-9_-]{11}$')


class UtmError(ValueError):
    """Un dato de entrada o de config.json que no sirve para armar un link."""


# ------------------------------------------------------------------------- links

def build_link(url: str, *, source: str, medium: str, campaign: str, content: str | None = None) -> str:
    """El link con sus UTM. Conserva los parámetros que ya tenía y el fragmento; pisa los utm_* viejos."""
    parts = urlsplit(str(url or '').strip())
    if parts.scheme not in ('http', 'https') or not parts.netloc:
        raise UtmError(f'No es un link http(s) completo: {url!r}')
    for name, value in (('source', source), ('medium', medium), ('campaign', campaign)):
        if not str(value or '').strip():
            raise UtmError(f'Falta utm_{name}.')
        if re.search(r'\s', str(value).strip()):
            raise UtmError(f'utm_{name} no puede tener espacios: {value!r}')
    kept = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True) if k.lower() not in UTM_FIELDS]
    utm = [('utm_source', source.strip()), ('utm_medium', medium.strip()), ('utm_campaign', campaign.strip())]
    if content:
        utm.append(('utm_content', content.strip()))
    query = urlencode(kept + utm)
    path = parts.path or '/'
    return urlunsplit((parts.scheme, parts.netloc, path, query, parts.fragment))


def parse_video_id(value: str) -> str | None:
    """El id de 11 caracteres, de un id suelto o de cualquier link de YouTube."""
    text = str(value or '').strip()
    if VIDEO_ID_RE.match(text):
        return text
    parts = urlsplit(text if '://' in text else 'https://' + text)
    host = parts.netloc.lower().split(':')[0]
    if host.startswith('www.') or host.startswith('m.'):
        host = host.split('.', 1)[1]
    candidate = ''
    if host == 'youtu.be':
        candidate = parts.path.strip('/').split('/')[0]
    elif host == 'youtube.com' or host.endswith('.youtube.com'):
        candidate = dict(parse_qsl(parts.query)).get('v', '')
        if not candidate:
            match = re.match(r'/(?:shorts|embed|live|video)/([^/?#]+)', parts.path)
            candidate = match.group(1) if match else ''
    return candidate if VIDEO_ID_RE.match(candidate) else None


# ------------------------------------------------------------------- config.json

def utm_config(config: dict[str, Any] | None = None) -> dict[str, Any]:
    cfg = (config if config is not None else studio_config.config()).get('utm') or {}
    return {
        'source': str(cfg.get('source') or 'youtube'),
        'medium': str(cfg.get('medium') or 'video'),
        'own_domains': list(cfg.get('own_domains') or []),
        'destinations': list(cfg.get('destinations') or []),
    }


def destinations(cfg: dict[str, Any]) -> list[dict[str, Any]]:
    """Los destinos de config.json, validados y ordenados por posición."""
    out, seen, errors = [], set(), []
    for index, item in enumerate(cfg.get('destinations') or [], start=1):
        if not isinstance(item, dict):
            errors.append(f'el destino {index} no es un objeto')
            continue
        key = str(item.get('key') or '').strip()
        where = f'el destino {index}' + (f' ({key})' if key else '')
        if not KEY_RE.match(key):
            errors.append(f'{where}: "key" va en minúsculas, con letras, números y guiones (es el utm_content)')
        elif key in seen:
            errors.append(f'{where}: la clave está repetida')
        seen.add(key)
        url = str(item.get('url') or '').strip()
        parts = urlsplit(url)
        if parts.scheme not in ('http', 'https') or not parts.netloc:
            errors.append(f'{where}: "url" tiene que ser un link http(s) completo')
        call = str(item.get('call_to_action') or '').strip()
        if not call:
            errors.append(f'{where}: falta "call_to_action", el llamado que va antes del link')
        position = item.get('position', index)
        if not isinstance(position, int):
            errors.append(f'{where}: "position" tiene que ser un número entero')
            position = index
        out.append({'key': key, 'name': str(item.get('name') or key), 'url': url,
                    'call_to_action': call, 'position': position})
    if errors:
        raise UtmError('config.json, "utm.destinations": ' + '; '.join(errors) + '.')
    return sorted(out, key=lambda d: d['position'])


def own_domains(cfg: dict[str, Any]) -> list[str]:
    """Los dominios propios: los de `own_domains` y los de los destinos, sin www."""
    found: list[str] = []
    candidates = [str(d) for d in cfg.get('own_domains') or []]
    candidates += [str(d.get('url') or '') for d in cfg.get('destinations') or [] if isinstance(d, dict)]
    for value in candidates:
        value = value.strip().lower()
        host = urlsplit(value).netloc if '://' in value else value.split('/')[0]
        host = host.split(':')[0]
        if host.startswith('www.'):
            host = host[4:]
        if host and host not in found:
            found.append(host)
    return found


def video_links(video_id: str, cfg: dict[str, Any], now: dt.datetime | None = None) -> dict[str, Any]:
    """Un link por destino para un video: la forma que valida aplicar-publicacion.js."""
    if not VIDEO_ID_RE.match(video_id or ''):
        raise UtmError(f'No es un videoId de YouTube (11 caracteres): {video_id!r}')
    dests = destinations(cfg)
    links = [{
        'destination': d['key'],
        'name': d['name'],
        'call_to_action': d['call_to_action'],
        'url': build_link(d['url'], source=cfg['source'], medium=cfg['medium'], campaign=video_id,
                          content=d['key']),
        'position': d['position'],
    } for d in dests]
    stamp = (now or dt.datetime.now().astimezone()).isoformat(timespec='seconds')
    return {
        'video': {'video_id': video_id, 'url': f'https://www.youtube.com/watch?v={video_id}'},
        'utm': {'utm_source': cfg['source'], 'utm_medium': cfg['medium'], 'utm_campaign': video_id},
        'own_domains': own_domains(cfg),
        'links': links,
        'generado_en': stamp,
    }


def description_lines(links: list[dict[str, Any]]) -> str:
    """Las líneas de la descripción y del comentario: el llamado y el link en la misma línea."""
    ordered = sorted(links, key=lambda link: link.get('position', 0))
    return '\n\n'.join(f"{link['call_to_action']} {link['url']}".strip() for link in ordered)


def write_json_atomic(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, temp = tempfile.mkstemp(prefix=path.name + '.', suffix='.tmp', dir=path.parent)
    try:
        with os.fdopen(handle, 'w', encoding='utf-8') as file:
            json.dump(data, file, ensure_ascii=False, indent=2)
            file.write('\n')
        os.replace(temp, path)
    except BaseException:
        Path(temp).unlink(missing_ok=True)
        raise


# --------------------------------------------------------------------------- CLI

def _print_state(cfg: dict[str, Any]) -> int:
    print(f'utm_source: {cfg["source"]}   utm_medium: {cfg["medium"]}   utm_campaign: el videoId')
    try:
        dests = destinations(cfg)
    except UtmError as error:
        print(f'Los destinos tienen errores: {error}')
        return EXIT_INVALID
    if not dests:
        print('Destinos: ninguno (falta configurar). Se cargan en config.json, en "utm.destinations": '
              'un objeto por lugar al que llevás a la gente, con "key", "url" y "call_to_action".')
        return EXIT_NOT_CONFIGURED
    print(f'Destinos ({len(dests)}):')
    for d in dests:
        print(f'  {d["position"]}. {d["key"]}: {d["url"]}  · llamado: «{d["call_to_action"]}»')
    print(f'Dominios propios: {", ".join(own_domains(cfg)) or "ninguno"}')
    return EXIT_OK


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser(description='Links con UTM, desde config.json.')
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('estado', help='Qué hay configurado')
    video = sub.add_parser('video', help='Un link por destino para un video')
    video.add_argument('video', help='El videoId o un link de YouTube')
    video.add_argument('--salida', help='Dónde dejar el JSON (por ejemplo <carpeta>/enlaces.json)')
    link = sub.add_parser('link', help='Un link suelto')
    link.add_argument('url')
    link.add_argument('--campaign', required=True)
    link.add_argument('--source')
    link.add_argument('--medium')
    link.add_argument('--content')
    args = parser.parse_args(argv)

    try:
        cfg = utm_config()
    except studio_config.ConfigError as error:
        print(error, file=sys.stderr)
        return EXIT_INVALID

    if args.command == 'estado':
        return _print_state(cfg)

    try:
        if args.command == 'link':
            print(build_link(args.url, source=args.source or cfg['source'], medium=args.medium or cfg['medium'],
                             campaign=args.campaign, content=args.content))
            return EXIT_OK
        video_id = parse_video_id(args.video)
        if not video_id:
            raise UtmError(f'No encontré un videoId en {args.video!r}: un id de 11 caracteres o un link de YouTube.')
        if not destinations(cfg):
            print('Falta configurar los destinos: config.json, "utm.destinations". Sin ellos no hay links que '
                  'armar (python tools/utm/utm.py estado dice qué va).', file=sys.stderr)
            return EXIT_NOT_CONFIGURED
        data = video_links(video_id, cfg)
    except UtmError as error:
        print(error, file=sys.stderr)
        return EXIT_INVALID
    if args.salida:
        write_json_atomic(Path(args.salida), data)
        print(f'{len(data["links"])} links para {video_id} en {args.salida}', file=sys.stderr)
    print(description_lines(data['links']))
    return EXIT_OK


if __name__ == '__main__':
    sys.exit(main())
