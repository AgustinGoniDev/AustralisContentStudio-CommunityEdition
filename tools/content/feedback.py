#!/usr/bin/env python3
"""
Lo que pasó cuando se usaron los clips, para `mejorar-capacidad`: los
veredictos del panel y los momentos que la persona sacó del plan.

Solo lee. Los veredictos están en la base del panel (`workspace/panel.db`,
colección `clips.decisiones`: `aprobado` o `rechazado`, con la nota que dejó la
persona); los momentos sacados, en cada `workspace/clips/<slug>/momentos.json`
con `incluido: false`. La base se abre en modo lectura, así que puede correr con
el panel prendido.

Uso, desde la raíz del repositorio:
    python tools/content/feedback.py clips [--slug <slug>] [--json]

Códigos de salida: 0 bien (aunque no haya nada); 1 la base o un plan no se
pueden leer.
"""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import studio_config  # noqa: E402  la raíz y workspace/

EXIT_OK, EXIT_FAILED = 0, 1


def _db_path() -> Path:
    forced = os.environ.get('PANEL_DB', '').strip()
    return Path(forced) if forced else studio_config.WORKSPACE / 'panel.db'


def decisions(slug: str | None = None, db: Path | None = None) -> list[dict[str, Any]]:
    """Los veredictos del panel, del más viejo al más nuevo. Sin base, ninguno."""
    path = db or _db_path()
    if not path.is_file():
        return []
    connection = sqlite3.connect(f'{path.resolve().as_uri()}?mode=ro', uri=True)
    try:
        rows = connection.execute(
            "SELECT data FROM entidades WHERE coleccion = 'clips.decisiones' ORDER BY actualizado").fetchall()
    except sqlite3.OperationalError as error:
        # A database the panel never initialised has no table yet: nothing decided.
        if 'no such table' in str(error):
            return []
        raise
    finally:
        connection.close()
    found = [json.loads(data) for (data,) in rows]
    return [d for d in found if slug is None or d.get('slug') == slug]


def excluded_moments(slug: str | None = None, clips_dir: Path | None = None) -> list[dict[str, Any]]:
    """Los momentos con `incluido: false`: los que la persona sacó del plan antes de montarlos."""
    base = clips_dir or (studio_config.WORKSPACE / 'clips')
    if not base.is_dir():
        return []
    folders = [base / slug] if slug else sorted(p for p in base.iterdir() if p.is_dir())
    result = []
    for folder in folders:
        plan = folder / 'momentos.json'
        if not plan.is_file():
            continue
        data = json.loads(plan.read_text(encoding='utf-8'))
        for number, moment in enumerate(data.get('momentos', []), start=1):
            if moment.get('incluido') is False:
                result.append({'slug': folder.name, 'numero': number, 'titulo': moment.get('titulo', ''),
                               'inicio': moment.get('inicio'), 'fin': moment.get('fin'),
                               'razon': moment.get('razon', '')})
    return result


def _print(data: dict[str, Any]) -> None:
    approved = sum(1 for d in data['decisiones'] if d.get('veredicto') == 'aprobado')
    rejected = sum(1 for d in data['decisiones'] if d.get('veredicto') == 'rechazado')
    print(f"Veredictos del panel: {approved} aprobados, {rejected} rechazados.")
    for d in data['decisiones']:
        if d.get('veredicto') == 'pendiente':
            continue
        note = f" — {d['nota']}" if d.get('nota') else ''
        print(f"  {d.get('decididoEn', '')[:10]}  {d.get('veredicto'):9}  {d.get('slug')}/{d.get('archivo')}{note}")
    print(f"Momentos sacados del plan antes de montar: {len(data['sacados'])}.")
    for m in data['sacados']:
        print(f"  {m['slug']} #{m['numero']} ({m['inicio']}-{m['fin']} s) {m['titulo']} — elegido porque: {m['razon']}")


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser(description='Lo que pasó cuando se usaron los clips.')
    sub = parser.add_subparsers(dest='command', required=True)
    clips = sub.add_parser('clips', help='Veredictos del panel y momentos sacados del plan')
    clips.add_argument('--slug', help='Un solo video (la carpeta de workspace/clips/)')
    clips.add_argument('--json', action='store_true')
    args = parser.parse_args(argv)

    try:
        data = {'decisiones': decisions(args.slug), 'sacados': excluded_moments(args.slug)}
    except (sqlite3.Error, json.JSONDecodeError, OSError) as error:
        print(f'No pude leer el registro: {error}', file=sys.stderr)
        return EXIT_FAILED
    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
    else:
        _print(data)
    return EXIT_OK


if __name__ == '__main__':
    sys.exit(main())
