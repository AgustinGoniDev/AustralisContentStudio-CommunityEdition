#!/usr/bin/env python3
"""
Los registros del estudio, como archivos de workspace/: las piezas
(`workspace/piezas.json`) y el inventario (`workspace/inventario.json`). El formato
está en docs/workspace.md.

Las capacidades no editan esos archivos a mano: pasan por acá, que valida cada
fila, combina con lo guardado (una actualización trae solo los campos que
cambian), escribe todo el lote o nada y nunca duplica un id.

Uso, desde la raíz del repositorio:
    python tools/content/records.py piezas listar [--canal youtube|instagram] [--estado E] [--json]
    python tools/content/records.py piezas ver <id>
    python tools/content/records.py piezas crear <archivo.json | ->       piezas nuevas; frena si un id existe
    python tools/content/records.py piezas actualizar <archivo.json | -> combina con lo guardado; frena si falta un id
    python tools/content/records.py inventario listar [--tipo outlier|cita] [--estado E] [--para P] [--json]
    python tools/content/records.py inventario ver <id>
    python tools/content/records.py inventario buscar <videoId> [<videoId> ...]
    python tools/content/records.py inventario guardar <archivo.json | ->  crea o combina por id

El archivo de entrada es un objeto o una lista de objetos. Con `-`, se lee de la
entrada estándar. Un videoId que empieza con guion va después de `--`.

Códigos de salida: 0 bien; 1 un dato no valida (no se escribió nada); 2 no existe
lo pedido.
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

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import studio_config  # noqa: E402  la raíz, workspace/ y config.json

EXIT_OK, EXIT_INVALID, EXIT_MISSING = 0, 1, 2

PIECES_FILE = studio_config.WORKSPACE / 'piezas.json'
INVENTORY_FILE = studio_config.WORKSPACE / 'inventario.json'

ID_RE = re.compile(r'^[a-z0-9][a-z0-9-]{0,59}$')
# Un insumo de outlier lleva el videoId tal cual, que distingue mayúsculas y usa _ y -.
ITEM_ID_RE = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_-]{0,69}$')
DATE_RE = re.compile(r'^\d{4}-\d{2}-\d{2}$')

CHANNELS = ('youtube', 'instagram')
PIECE_STATES = ('planificada', 'producida', 'publicada', 'descartada')
SLOTS = ('outlier', 'servicio')
PHASES = ('atraccion', 'nutricion', 'conversion', 'conexion')
DECISIONS = ('repetir', 'variar', 'cortar')
SERVICE_FORMATS = ('caso', 'sistema', 'entrevista', 'sesion')
NAME_MODES = ('anonimizado', 'con_consentimiento')

ITEM_TYPES = ('outlier', 'cita')
ITEM_FOR = ('youtube', 'instagram', 'ambos')
ITEM_STATES = ('disponible', 'usado', 'descartado')
LANGUAGES = ('es', 'pt', 'en', 'hi', 'ru', 'zh-Hans', 'ja', 'ko', 'de', 'fr', 'tr', 'id', 'ar', 'it', 'vi')

LIMITS = {'texto': 5000, 'notas': 2000, 'fuente': 300, 'titulo': 200, 'hipotesis': 600}
REF_LIMITS = {'ladoB': 1000, 'patronTitulo': 200, 'titulo': 200, 'transcript': 300}


class RecordError(ValueError):
    """Una fila que no valida. El mensaje dice cuál y qué campo."""


# ------------------------------------------------------------------------ archivos

def _now() -> str:
    return dt.datetime.now().astimezone().isoformat(timespec='seconds')


def _today() -> dt.date:
    return dt.date.today()


def load(path: Path, key: str) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError) as error:
        raise RecordError(f'No pude leer {path}: {error}') from error
    rows = data.get(key) if isinstance(data, dict) else None
    if not isinstance(rows, list):
        raise RecordError(f'{path} no tiene la forma {{"version": 1, "{key}": [...]}}.')
    return rows


def save(path: Path, key: str, rows: list[dict[str, Any]]) -> None:
    """Escribe todo el archivo de una vez: primero a un temporal, después lo reemplaza."""
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, temp = tempfile.mkstemp(prefix=path.name + '.', suffix='.tmp', dir=path.parent)
    try:
        with os.fdopen(handle, 'w', encoding='utf-8') as file:
            json.dump({'version': 1, key: rows}, file, ensure_ascii=False, indent=2)
            file.write('\n')
        os.replace(temp, path)
    except BaseException:
        Path(temp).unlink(missing_ok=True)
        raise


def read_input(source: str) -> list[dict[str, Any]]:
    text = sys.stdin.read() if source == '-' else Path(source).read_text(encoding='utf-8')
    try:
        data = json.loads(text.lstrip('﻿'))
    except json.JSONDecodeError as error:
        raise RecordError(f'La entrada no es JSON válido: {error}') from error
    rows = data if isinstance(data, list) else [data]
    if not all(isinstance(row, dict) for row in rows):
        raise RecordError('La entrada tiene que ser un objeto o una lista de objetos.')
    return rows


def merge(saved: dict[str, Any], changes: dict[str, Any]) -> dict[str, Any]:
    """Lo guardado con los cambios encima. Los objetos anidados (referencia, servicio) se combinan un nivel."""
    out = dict(saved)
    for key, value in changes.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = {**out[key], **value}
        else:
            out[key] = value
    return out


# ---------------------------------------------------------------------- validación

def _check_text(row: dict[str, Any], field: str, limit: int, where: str, errors: list[str]) -> None:
    value = row.get(field)
    if value is None:
        return
    if not isinstance(value, str):
        errors.append(f'{where}: "{field}" tiene que ser texto')
    elif len(value) > limit:
        errors.append(f'{where}: "{field}" tiene {len(value)} caracteres; el máximo es {limit}')


def _check_date(row: dict[str, Any], field: str, where: str, errors: list[str], required: bool = False) -> None:
    value = row.get(field)
    if value in (None, ''):
        if required:
            errors.append(f'{where}: falta "{field}" (AAAA-MM-DD)')
        return
    try:
        if not DATE_RE.match(str(value)):
            raise ValueError
        dt.date.fromisoformat(str(value))
    except ValueError:
        errors.append(f'{where}: "{field}" tiene que ser una fecha AAAA-MM-DD; dice {value!r}')


def _check_choice(row: dict[str, Any], field: str, options: tuple[str, ...], where: str, errors: list[str],
                  required: bool = False) -> None:
    value = row.get(field)
    if value in (None, ''):
        if required:
            errors.append(f'{where}: falta "{field}" ({" | ".join(options)})')
        return
    if value not in options:
        errors.append(f'{where}: "{field}" es uno de {" | ".join(options)}; dice {value!r}')


def _check_idea(row: dict[str, Any], where: str, errors: list[str]) -> None:
    value = row.get('idea')
    if value is None:
        return
    if not isinstance(value, int) or isinstance(value, bool) or not 1 <= value <= 20:
        errors.append(f'{where}: "idea" es el número de una idea de brand/perfil.md («Lo que repetís siempre»)')


def validate_piece(row: dict[str, Any], where: str) -> list[str]:
    errors: list[str] = []
    piece_id = row.get('id')
    if not isinstance(piece_id, str) or not ID_RE.match(piece_id):
        errors.append(f'{where}: "id" va en minúsculas, con letras, números y guiones, de 60 caracteres como máximo')
    _check_choice(row, 'canal', CHANNELS, where, errors, required=True)
    _check_choice(row, 'estado', PIECE_STATES, where, errors, required=True)
    _check_date(row, 'fecha', where, errors, required=True)
    _check_date(row, 'fechaLectura', where, errors)
    if not str(row.get('titulo') or '').strip():
        errors.append(f'{where}: falta "titulo"')
    for field in ('titulo', 'hipotesis', 'notas'):
        _check_text(row, field, LIMITS[field], where, errors)
    _check_choice(row, 'fase', PHASES, where, errors)
    _check_choice(row, 'decision', DECISIONS, where, errors)
    _check_idea(row, where, errors)
    if row.get('canal') == 'youtube':
        _check_choice(row, 'slot', SLOTS, where, errors, required=True)
    service = row.get('servicio')
    if row.get('slot') == 'servicio':
        if not isinstance(service, dict):
            errors.append(f'{where}: una pieza de servicio lleva "servicio" con "formato" y "cubre"')
        else:
            _check_choice(service, 'formato', SERVICE_FORMATS, where + ', servicio', errors, required=True)
            _check_choice(service, 'nombre', NAME_MODES, where + ', servicio', errors)
            if not str(service.get('cubre') or '').strip():
                errors.append(f'{where}, servicio: falta "cubre" (la línea de brand/avatar.md que responde)')
    elif service not in (None, {}):
        errors.append(f'{where}: "servicio" va solo en una pieza de YouTube con slot servicio')
    insumos = row.get('insumos', [])
    if not isinstance(insumos, list) or not all(isinstance(x, str) for x in insumos):
        errors.append(f'{where}: "insumos" es una lista de ids del inventario')
    return errors


def validate_new_piece(row: dict[str, Any], where: str) -> list[str]:
    errors = validate_piece(row, where)
    hypothesis = str(row.get('hipotesis') or '')
    if not re.match(r'(?is)\s*si\b.*\bentonces\b', hypothesis):
        errors.append(f'{where}: "hipotesis" es una frase «si…, entonces…»')
    for field in ('senal', 'umbral'):
        if not str(row.get(field) or '').strip():
            errors.append(f'{where}: falta "{field}": una pieza sin hipótesis, señal y umbral no se registra')
    return errors


def validate_item(row: dict[str, Any], where: str) -> list[str]:
    errors: list[str] = []
    item_id = row.get('id')
    if not isinstance(item_id, str) or not ITEM_ID_RE.match(item_id):
        errors.append(f'{where}: "id" va con letras, números, guiones y guiones bajos (outlier-<videoId>, cita-…)')
    _check_choice(row, 'tipo', ITEM_TYPES, where, errors, required=True)
    _check_choice(row, 'para', ITEM_FOR, where, errors, required=True)
    _check_choice(row, 'estado', ITEM_STATES, where, errors, required=True)
    _check_date(row, 'fecha', where, errors, required=True)
    if not str(row.get('texto') or '').strip():
        errors.append(f'{where}: falta "texto"')
    for field in ('texto', 'notas', 'fuente'):
        _check_text(row, field, LIMITS[field], where, errors)
    _check_idea(row, where, errors)
    if row.get('estado') == 'usado' and not row.get('usadoEn'):
        errors.append(f'{where}: un insumo usado lleva "usadoEn" con el id de la pieza')
    ref = row.get('referencia')
    if ref is not None:
        if not isinstance(ref, dict):
            errors.append(f'{where}: "referencia" tiene que ser un objeto')
        else:
            here = where + ', referencia'
            for field in ('videoId', 'url', 'titulo'):
                if not str(ref.get(field) or '').strip():
                    errors.append(f'{here}: falta "{field}"')
            _check_choice(ref, 'idioma', LANGUAGES, here, errors)
            _check_choice(ref, 'sobreRinde', ('tema', 'packaging', 'ambos'), here, errors)
            _check_date(ref, 'publicado', here, errors)
            for field, limit in REF_LIMITS.items():
                _check_text(ref, field, limit, here, errors)
            duration = ref.get('duracionSeg')
            if duration is not None and (not isinstance(duration, int) or duration <= 0):
                errors.append(f'{here}: "duracionSeg" es un entero positivo')
            for field in ('views', 'mediana'):
                value = ref.get(field)
                if value is not None and (not isinstance(value, int) or value < 0):
                    errors.append(f'{here}: "{field}" es un entero')
            signal = ref.get('senal')
            if signal is not None and not isinstance(signal, (int, float)):
                errors.append(f'{here}: "senal" es el múltiplo, un número')
    elif row.get('tipo') == 'outlier':
        errors.append(f'{where}: una ficha de outlier lleva "referencia"')
    return errors


# ------------------------------------------------------------------------- piezas

def reading_days(piece: dict[str, Any], config: dict[str, Any] | None = None) -> int:
    days = (config if config is not None else studio_config.config()).get('reading_days') or {}
    if piece.get('canal') == 'instagram':
        return int(days.get('instagram', 3))
    return int(days.get(piece.get('slot') or 'outlier', 14 if piece.get('slot') == 'servicio' else 7))


def reading_state(piece: dict[str, Any], today: dt.date | None = None) -> str:
    """Dónde está la lectura de una pieza: sin_publicar, en_curso, para_leer, sin_decision o leida."""
    if piece.get('estado') != 'publicada':
        return 'sin_publicar'
    if piece.get('decision'):
        return 'leida'
    if piece.get('resultado'):
        return 'sin_decision'
    due = piece.get('fechaLectura')
    if due and dt.date.fromisoformat(due) <= (today or _today()):
        return 'para_leer'
    return 'en_curso'


def create_pieces(rows: list[dict[str, Any]], path: Path = PIECES_FILE,
                  config: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    saved = load(path, 'piezas')
    ids = {p.get('id') for p in saved}
    taken = {p['fecha']: p['id'] for p in saved
             if p.get('canal') == 'youtube' and p.get('slot') and p.get('estado') != 'descartada'}
    errors: list[str] = []
    batch_ids: set[str] = set()
    stamp = _now()
    out = []
    for index, row in enumerate(rows):
        where = f'la pieza {index} ({row.get("id", "sin id")})'
        piece = {'estado': 'planificada', 'insumos': [], **row}
        if piece.get('fecha') and not piece.get('fechaLectura') and DATE_RE.match(str(piece['fecha'])):
            due = dt.date.fromisoformat(piece['fecha']) + dt.timedelta(days=reading_days(piece, config))
            piece['fechaLectura'] = due.isoformat()
        errors += validate_new_piece(piece, where)
        if piece.get('id') in ids or piece.get('id') in batch_ids:
            errors.append(f'{where}: el id ya existe; se usa el sufijo siguiente (-2, -3…)')
        batch_ids.add(piece.get('id'))
        if piece.get('canal') == 'youtube' and piece.get('fecha') in taken:
            errors.append(f'{where}: el {piece["fecha"]} ya tiene la pieza {taken[piece["fecha"]]}')
        piece.setdefault('creado', stamp)
        piece['actualizado'] = stamp
        out.append(piece)
    if errors:
        raise RecordError('No se guardó nada.\n' + '\n'.join(errors))
    save(path, 'piezas', saved + out)
    return out


def update_pieces(rows: list[dict[str, Any]], path: Path = PIECES_FILE) -> list[dict[str, Any]]:
    saved = load(path, 'piezas')
    by_id = {p.get('id'): i for i, p in enumerate(saved)}
    errors: list[str] = []
    stamp = _now()
    out = []
    for index, row in enumerate(rows):
        where = f'el cambio {index} ({row.get("id", "sin id")})'
        if row.get('id') not in by_id:
            errors.append(f'{where}: no existe esa pieza')
            continue
        combined = merge(saved[by_id[row['id']]], row)
        combined['actualizado'] = stamp
        errors += validate_piece(combined, where)
        saved[by_id[row['id']]] = combined
        out.append(combined)
    if errors:
        raise RecordError('No se guardó nada.\n' + '\n'.join(errors))
    save(path, 'piezas', saved)
    return out


# --------------------------------------------------------------------- inventario

def find_items(video_ids: list[str], path: Path = INVENTORY_FILE) -> list[dict[str, Any]]:
    """Las filas que ya existen para esos videos: por id, por referencia o por la fuente."""
    found = []
    for item in load(path, 'insumos'):
        ref = item.get('referencia') or {}
        source = str(item.get('fuente') or '')
        if any(item.get('id') == f'outlier-{v}' or ref.get('videoId') == v or v in source for v in video_ids):
            found.append(item)
    return found


def _next_quote_id(existing: set[str], today: dt.date) -> str:
    base = f'cita-{today.strftime("%Y%m%d")}'
    n = 1
    while f'{base}-{n}' in existing:
        n += 1
    return f'{base}-{n}'


def save_items(rows: list[dict[str, Any]], path: Path = INVENTORY_FILE) -> tuple[list[str], list[str]]:
    """Crea o combina por id. Devuelve (creados, actualizados). Todo el lote o nada."""
    saved = load(path, 'insumos')
    by_id = {item.get('id'): i for i, item in enumerate(saved)}
    existing = set(by_id)
    errors: list[str] = []
    created, updated = [], []
    stamp = _now()
    today = _today()
    for index, row in enumerate(rows):
        row = dict(row)
        if not row.get('id'):
            if row.get('tipo') == 'outlier' and isinstance(row.get('referencia'), dict) \
                    and row['referencia'].get('videoId'):
                row['id'] = f'outlier-{row["referencia"]["videoId"]}'
            elif row.get('tipo') == 'cita':
                row['id'] = _next_quote_id(existing, today)
        where = f'la fila {index} ({row.get("id", "sin id")})'
        if row.get('id') in by_id:
            item = merge(saved[by_id[row['id']]], row)
            item['actualizado'] = stamp
            errors += validate_item(item, where)
            saved[by_id[row['id']]] = item
            updated.append(item['id'])
        else:
            item = {'estado': 'disponible', 'fecha': today.isoformat(), **row, 'creado': stamp, 'actualizado': stamp}
            errors += validate_item(item, where)
            by_id[item.get('id')] = len(saved)
            existing.add(item.get('id'))
            saved.append(item)
            created.append(item.get('id'))
    if errors:
        raise RecordError('No se guardó nada.\n' + '\n'.join(errors))
    save(path, 'insumos', saved)
    return created, updated


# --------------------------------------------------------------------------- CLI

def _print_json(data: Any) -> None:
    print(json.dumps(data, ensure_ascii=False, indent=2))


def _cmd_pieces(args: argparse.Namespace) -> int:
    if args.action == 'listar':
        rows = load(PIECES_FILE, 'piezas')
        if args.canal:
            rows = [p for p in rows if p.get('canal') == args.canal]
        if args.estado:
            rows = [p for p in rows if p.get('estado') == args.estado]
        rows = sorted(rows, key=lambda p: (p.get('fecha') or '', p.get('id') or ''))
        if args.json:
            _print_json([dict(p, lectura=reading_state(p)) for p in rows])
            return EXIT_OK
        if not rows:
            print(f'Sin piezas{f" de {args.canal}" if args.canal else ""} en {PIECES_FILE.relative_to(studio_config.ROOT).as_posix()}.')
        for p in rows:
            print(' | '.join([p['id'], p.get('fecha', ''), p.get('canal', ''), p.get('slot') or p.get('formato') or '-',
                              p.get('estado', ''), reading_state(p), 'lectura ' + str(p.get('fechaLectura') or '-'),
                              p.get('decision') or '-', p.get('titulo', '')]))
        return EXIT_OK
    if args.action == 'ver':
        piece = next((p for p in load(PIECES_FILE, 'piezas') if p.get('id') == args.id), None)
        if piece is None:
            print(f'No existe la pieza {args.id}.', file=sys.stderr)
            return EXIT_MISSING
        _print_json(dict(piece, lectura=reading_state(piece)))
        return EXIT_OK
    rows = read_input(args.archivo)
    done = create_pieces(rows) if args.action == 'crear' else update_pieces(rows)
    for p in done:
        print(f'{"registrada" if args.action == "crear" else "actualizada"} {p["id"]} · {p["fecha"]} · '
              f'{p.get("slot") or p.get("formato") or p["canal"]} · {p["estado"]} · lectura {p.get("fechaLectura") or "-"}')
    return EXIT_OK


def _cmd_inventory(args: argparse.Namespace) -> int:
    if args.action == 'listar':
        rows = load(INVENTORY_FILE, 'insumos')
        for field in ('tipo', 'estado', 'para'):
            value = getattr(args, field)
            if value:
                rows = [i for i in rows if i.get(field) == value or (field == 'para' and i.get('para') == 'ambos')]
        if args.json:
            _print_json(rows)
            return EXIT_OK
        if not rows:
            print(f'Sin insumos en {INVENTORY_FILE.relative_to(studio_config.ROOT).as_posix()} con ese filtro.')
        for i in rows:
            ref = i.get('referencia') or {}
            parts = [f'{ref["senal"]}x' if ref.get('senal') is not None else '', ref.get('idioma') or '']
            extra = ''.join(f'{x} · ' for x in parts if x)
            print(' | '.join([i['id'], i.get('tipo', ''), i.get('estado', ''), i.get('para', ''),
                              f'idea {i.get("idea", "-")}', extra + str(i.get('texto', '')).split('\n')[0][:90]]))
        return EXIT_OK
    if args.action == 'ver':
        item = next((i for i in load(INVENTORY_FILE, 'insumos') if i.get('id') == args.id), None)
        if item is None:
            print(f'No existe el insumo {args.id}.', file=sys.stderr)
            return EXIT_MISSING
        _print_json(item)
        return EXIT_OK
    if args.action == 'buscar':
        _print_json(find_items(args.videos))
        return EXIT_OK
    created, updated = save_items(read_input(args.archivo))
    print(f'creados ({len(created)}): {", ".join(created) or "-"}')
    print(f'actualizados ({len(updated)}): {", ".join(updated) or "-"}')
    return EXIT_OK


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser(description='Las piezas y el inventario de workspace/.')
    kinds = parser.add_subparsers(dest='kind', required=True)

    pieces = kinds.add_parser('piezas').add_subparsers(dest='action', required=True)
    listing = pieces.add_parser('listar')
    listing.add_argument('--canal', choices=CHANNELS)
    listing.add_argument('--estado', choices=PIECE_STATES)
    listing.add_argument('--json', action='store_true')
    pieces.add_parser('ver').add_argument('id')
    pieces.add_parser('crear').add_argument('archivo')
    pieces.add_parser('actualizar').add_argument('archivo')

    inventory = kinds.add_parser('inventario').add_subparsers(dest='action', required=True)
    listing = inventory.add_parser('listar')
    listing.add_argument('--tipo', choices=ITEM_TYPES)
    listing.add_argument('--estado', choices=ITEM_STATES)
    listing.add_argument('--para', choices=('youtube', 'instagram'))
    listing.add_argument('--json', action='store_true')
    inventory.add_parser('ver').add_argument('id')
    inventory.add_parser('buscar').add_argument('videos', nargs='+')
    inventory.add_parser('guardar').add_argument('archivo')

    args = parser.parse_args(argv)
    try:
        return _cmd_pieces(args) if args.kind == 'piezas' else _cmd_inventory(args)
    except (RecordError, studio_config.ConfigError, OSError) as error:
        print(error, file=sys.stderr)
        return EXIT_INVALID


if __name__ == '__main__':
    sys.exit(main())
