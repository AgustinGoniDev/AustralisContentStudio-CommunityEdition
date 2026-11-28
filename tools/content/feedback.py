#!/usr/bin/env python3
"""
El feedback de la persona sobre lo que produce el estudio: para aplicarlo a la
pieza, para ver cuándo se repite y para `mejorar-capacidad`.

Dos fuentes:

- **Lo que dice en el chat** sobre una pieza (una edición de YouTube, un reel,
  un guion, un email, un carrusel): «el subtítulo es muy grande», «cortaste muy
  seco». Se registra al lado de la pieza, en `feedback.jsonl` de su carpeta de
  `workspace/`, un comentario por línea. El formato está en `docs/workspace.md`,
  «El feedback de cada pieza».
- **Los veredictos del panel** sobre los clips (`workspace/panel.db`, colección
  `clips.decisiones`: `aprobado` o `rechazado`, con la nota que dejó la persona
  y el historial de los veredictos anteriores del mismo clip), y los momentos que
  sacó del plan antes de montarlos (`incluido: false` en cada
  `workspace/clips/<slug>/momentos.json`).

Uso, desde la raíz del repositorio:
    python tools/content/feedback.py anotar <carpeta o archivo> --capacidad <slug> --dice "<sus palabras>"
    python tools/content/feedback.py actualizar <carpeta> <id> [--estado aplicado|descartado|pendiente]
        [--cambio "<qué se cambió>"] [--regla "<en qué regla o cambio quedó>"]
    python tools/content/feedback.py piezas [--capacidad <slug>] [--estado <estado>] [--json]
    python tools/content/feedback.py clips [--slug <slug>] [--json]

`anotar` imprime el id del comentario y lo que ya se dijo antes sobre la misma
capacidad, para ver si se repite. `piezas` y `clips` solo leen; la base del
panel se abre en modo lectura, así que pueden correr con el panel prendido.

Códigos de salida: 0 bien (aunque no haya nada); 1 un archivo no se puede leer
o escribir; 2 un dato inválido (una carpeta fuera de workspace/, una capacidad
que no existe, un id que no está).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sqlite3
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import studio_config  # noqa: E402  la raíz y workspace/

EXIT_OK, EXIT_FAILED, EXIT_INVALID = 0, 1, 2

FEEDBACK_FILE = 'feedback.jsonl'
STATES = ('pendiente', 'aplicado', 'descartado')
CLIP_CAPABILITIES = ('sacar-clips', 'armar-clips')
MAX_SAYS, MAX_CHANGE, MAX_RULE = 2000, 1000, 500
# Las carpetas de las piezas están a uno, dos o tres niveles de workspace/
# (clips/<slug>/, instagram/<fecha>-<slug>/, editar/<slug>/...). No se baja más:
# workspace/ tiene renders y transcripciones que no hace falta recorrer.
SEARCH_DEPTH = 3


class FeedbackError(ValueError):
    """Un dato inválido: se informa con su motivo y sale con 2."""


# ------------------------------------------------------------ feedback de piezas

def _now() -> str:
    return datetime.now().astimezone().isoformat(timespec='seconds')


def known_capabilities(root: Path | None = None) -> set[str]:
    """Las capacidades del estudio y de la persona (skills y agents), por su nombre de carpeta o archivo."""
    base = root or studio_config.ROOT
    skills = {p.parent.name for p in (base / '.claude' / 'skills').glob('*/SKILL.md')}
    agents = {p.stem for p in (base / '.claude' / 'agents').glob('*.md')}
    return skills | agents


def piece_folder(target: Path, workspace: Path | None = None) -> tuple[Path, str | None]:
    """La carpeta de la pieza y, si se nombró un archivo, su nombre. Tiene que estar dentro de workspace/."""
    base = (workspace or studio_config.WORKSPACE).resolve()
    path = target if target.is_absolute() else studio_config.ROOT / target
    path = path.resolve()
    if not path.exists():
        raise FeedbackError(f'No existe: {path}')
    folder, file_name = (path.parent, path.name) if path.is_file() else (path, None)
    if folder == base or base not in folder.parents:
        raise FeedbackError(
            f'{folder} no es la carpeta de una pieza dentro de workspace/. El feedback va en la carpeta de '
            'trabajo de la pieza (por ejemplo workspace/editar/<slug>/ o workspace/instagram/<fecha>-<slug>/), '
            'no al lado del video entregado.')
    return folder, file_name


def read_entries(folder: Path) -> list[dict[str, Any]]:
    """Los comentarios de una pieza, en el orden en que se dijeron. Sin archivo, ninguno."""
    path = folder / FEEDBACK_FILE
    if not path.is_file():
        return []
    entries = []
    for number, line in enumerate(path.read_text(encoding='utf-8').splitlines(), start=1):
        if not line.strip():
            continue
        try:
            entry = json.loads(line)
        except json.JSONDecodeError as error:
            raise FeedbackError(f'{path}, línea {number}: no es JSON ({error}).') from error
        if not isinstance(entry, dict):
            raise FeedbackError(f'{path}, línea {number}: tiene que ser un objeto JSON.')
        entries.append(entry)
    return entries


def _next_id(entries: list[dict[str, Any]]) -> str:
    numbers = [int(m.group(1)) for e in entries if (m := re.fullmatch(r'fb-(\d+)', str(e.get('id', ''))))]
    return f'fb-{max(numbers, default=0) + 1}'


def _text(value: str, what: str, limit: int, required: bool = False) -> str:
    text = (value or '').strip()
    if required and not text:
        raise FeedbackError(f'Falta {what}.')
    if len(text) > limit:
        raise FeedbackError(f'{what} pasa de {limit} caracteres.')
    return text


def record(target: Path, capability: str, says: str, *, workspace: Path | None = None,
           root: Path | None = None, now: str | None = None) -> dict[str, Any]:
    """Suma un comentario a `feedback.jsonl` de la pieza, en estado `pendiente`, y lo devuelve."""
    folder, file_name = piece_folder(target, workspace)
    capability = capability.strip()
    known = known_capabilities(root)
    if capability not in known:
        raise FeedbackError(f'No hay ninguna capacidad «{capability}» en .claude/skills/ ni en .claude/agents/. '
                            'Usá el nombre de la que hizo la pieza (editar-yt-low, generar-ig-reel, escribir-email...).')
    entries = read_entries(folder)
    entry: dict[str, Any] = {'id': _next_id(entries), 'fecha': now or _now(), 'capacidad': capability}
    if file_name:
        entry['archivo'] = file_name
    entry.update({'dice': _text(says, 'lo que dijo la persona (--dice)', MAX_SAYS, required=True),
                  'estado': 'pendiente', 'cambio': '', 'regla': ''})
    path = folder / FEEDBACK_FILE
    with path.open('a', encoding='utf-8', newline='\n') as handle:
        handle.write(json.dumps(entry, ensure_ascii=False) + '\n')
    return entry


def update(target: Path, entry_id: str, *, state: str | None = None, change: str | None = None,
           rule: str | None = None, workspace: Path | None = None) -> dict[str, Any]:
    """Cambia el estado, lo que se cambió o la regla de un comentario. Reescribe el archivo de una vez."""
    folder, _ = piece_folder(target, workspace)
    entries = read_entries(folder)
    found = next((e for e in entries if e.get('id') == entry_id), None)
    if found is None:
        raise FeedbackError(f'No hay ningún comentario {entry_id} en {folder / FEEDBACK_FILE}.')
    if state is not None:
        if state not in STATES:
            raise FeedbackError(f'El estado tiene que ser uno de: {", ".join(STATES)}.')
        found['estado'] = state
    if change is not None:
        found['cambio'] = _text(change, 'lo que se cambió (--cambio)', MAX_CHANGE)
        if state is None and found['cambio'] and found.get('estado') == 'pendiente':
            found['estado'] = 'aplicado'
    if rule is not None:
        found['regla'] = _text(rule, 'la regla (--regla)', MAX_RULE)
    path = folder / FEEDBACK_FILE
    temporary = path.with_name(path.name + '.tmp')
    temporary.write_text(''.join(json.dumps(e, ensure_ascii=False) + '\n' for e in entries), encoding='utf-8',
                         newline='\n')
    os.replace(temporary, path)
    return found


def _feedback_files(workspace: Path) -> list[Path]:
    found: list[Path] = []
    for depth in range(1, SEARCH_DEPTH + 1):
        found += workspace.glob('/'.join(['*'] * depth) + '/' + FEEDBACK_FILE)
    return sorted(found)


def all_entries(capability: str | None = None, state: str | None = None,
                workspace: Path | None = None) -> list[dict[str, Any]]:
    """Todos los comentarios de todas las piezas, del más viejo al más nuevo, con la carpeta de cada uno."""
    base = workspace or studio_config.WORKSPACE
    if not base.is_dir():
        return []
    result = []
    for path in _feedback_files(base):
        folder = path.parent
        try:
            relative = folder.resolve().relative_to(studio_config.ROOT.resolve()).as_posix()
        except ValueError:
            relative = folder.as_posix()
        for entry in read_entries(folder):
            if capability and entry.get('capacidad') != capability:
                continue
            if state and entry.get('estado') != state:
                continue
            result.append({**entry, 'carpeta': relative})
    return sorted(result, key=lambda e: str(e.get('fecha', '')))


# ------------------------------------------------------------- veredictos del panel

def _db_path() -> Path:
    forced = os.environ.get('PANEL_DB', '').strip()
    return Path(forced) if forced else studio_config.WORKSPACE / 'panel.db'


def decisions(slug: str | None = None, db: Path | None = None) -> list[dict[str, Any]]:
    """Los veredictos del panel, del más viejo al más nuevo, con su `historial`. Sin base, ninguno."""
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


def panel_notes(slug: str | None = None, db: Path | None = None) -> list[dict[str, Any]]:
    """Cada nota escrita en el panel, la vigente y las de los veredictos anteriores, sin las vacías."""
    notes = []
    for decision in decisions(slug, db):
        for earlier in decision.get('historial') or []:
            if earlier.get('nota'):
                notes.append({'slug': decision.get('slug'), 'archivo': decision.get('archivo'),
                              'veredicto': earlier.get('veredicto'), 'nota': earlier['nota'],
                              'decididoEn': earlier.get('decididoEn', ''), 'vigente': False})
        if decision.get('nota'):
            notes.append({'slug': decision.get('slug'), 'archivo': decision.get('archivo'),
                          'veredicto': decision.get('veredicto'), 'nota': decision['nota'],
                          'decididoEn': decision.get('decididoEn', ''), 'vigente': True})
    return notes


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


# --------------------------------------------------------------------------- salida

def _summary(entry: dict[str, Any]) -> str:
    line = f"  {str(entry.get('fecha', ''))[:10]}  {entry.get('carpeta', '')}"
    if entry.get('archivo'):
        line += f"/{entry['archivo']}"
    line += f"  {entry.get('id')}  «{entry.get('dice', '')}»  [{entry.get('estado', '')}]"
    if entry.get('cambio'):
        line += f"  cambio: {entry['cambio']}"
    if entry.get('regla'):
        line += f"  → regla: {entry['regla']}"
    return line


def _print_record(entry: dict[str, Any], folder: Path, earlier: list[dict[str, Any]], notes: int | None) -> None:
    print(f"Anotado {entry['id']} en {folder / FEEDBACK_FILE} ({entry['capacidad']}).")
    if earlier:
        print(f"Antes, sobre {entry['capacidad']}: {len(earlier)} comentario{'s' if len(earlier) != 1 else ''}.")
        for item in earlier[-5:]:
            print(_summary(item))
        print('Si alguno dice lo mismo, o la persona pide que sea siempre así, ofrecé convertirlo en una regla de '
              'brand/reglas.md o en un cambio de la capacidad (mejorar-capacidad), con su sí.')
    else:
        print(f"Es el primer comentario sobre {entry['capacidad']}.")
    if notes:
        print(f"Además, el panel tiene {notes} nota{'s' if notes != 1 else ''} sobre clips: "
              'python tools/content/feedback.py clips')


def _print_pieces(entries: list[dict[str, Any]]) -> None:
    print(f'Feedback sobre las piezas: {len(entries)} comentario{"s" if len(entries) != 1 else ""}.')
    by_capability: dict[str, int] = {}
    for entry in entries:
        by_capability[str(entry.get('capacidad'))] = by_capability.get(str(entry.get('capacidad')), 0) + 1
    if len(by_capability) > 1:
        print('  ' + ', '.join(f'{name} {count}' for name, count in sorted(by_capability.items())))
    for entry in entries:
        print(_summary(entry))


def _print_clips(data: dict[str, Any]) -> None:
    approved = sum(1 for d in data['decisiones'] if d.get('veredicto') == 'aprobado')
    rejected = sum(1 for d in data['decisiones'] if d.get('veredicto') == 'rechazado')
    print(f"Veredictos del panel: {approved} aprobados, {rejected} rechazados.")
    for d in data['decisiones']:
        if d.get('veredicto') != 'pendiente':
            note = f" — {d['nota']}" if d.get('nota') else ''
            print(f"  {d.get('decididoEn', '')[:10]}  {d.get('veredicto'):9}  {d.get('slug')}/{d.get('archivo')}{note}")
        for earlier in d.get('historial') or []:
            note = f" — {earlier['nota']}" if earlier.get('nota') else ''
            print(f"      antes: {earlier.get('decididoEn', '')[:10]}  {earlier.get('veredicto')}{note}")
    print(f"Momentos sacados del plan antes de montar: {len(data['sacados'])}.")
    for m in data['sacados']:
        print(f"  {m['slug']} #{m['numero']} ({m['inicio']}-{m['fin']} s) {m['titulo']} — elegido porque: {m['razon']}")


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser(description='El feedback de la persona sobre las piezas y los clips.')
    sub = parser.add_subparsers(dest='command', required=True)

    note = sub.add_parser('anotar', help='Registra un comentario sobre una pieza, al lado de la pieza')
    note.add_argument('pieza', help='La carpeta de la pieza en workspace/, o un archivo de esa carpeta')
    note.add_argument('--capacidad', required=True, help='La capacidad que hizo la pieza (editar-yt-low...)')
    note.add_argument('--dice', required=True, help='Lo que dijo la persona, con sus palabras')
    note.add_argument('--json', action='store_true')

    change = sub.add_parser('actualizar', help='Anota qué se cambió, el estado o la regla de un comentario')
    change.add_argument('pieza', help='La carpeta de la pieza en workspace/')
    change.add_argument('id', help='El id del comentario (fb-1, fb-2...)')
    change.add_argument('--estado', choices=STATES)
    change.add_argument('--cambio', help='Qué se cambió al rehacer la pieza (pasa el estado a aplicado)')
    change.add_argument('--regla', help='La regla de brand/reglas.md o el cambio de la capacidad en que quedó')

    pieces = sub.add_parser('piezas', help='El feedback de todas las piezas')
    pieces.add_argument('--capacidad')
    pieces.add_argument('--estado', choices=STATES)
    pieces.add_argument('--json', action='store_true')

    clips = sub.add_parser('clips', help='Veredictos y notas del panel, y momentos sacados del plan')
    clips.add_argument('--slug', help='Un solo video (la carpeta de workspace/clips/)')
    clips.add_argument('--json', action='store_true')
    args = parser.parse_args(argv)

    try:
        if args.command == 'anotar':
            entry = record(Path(args.pieza), args.capacidad, args.dice)
            folder, _ = piece_folder(Path(args.pieza))
            relative = folder.resolve().relative_to(studio_config.ROOT.resolve()).as_posix()
            earlier = [e for e in all_entries(entry['capacidad'])
                       if not (e['carpeta'] == relative and e.get('id') == entry['id'])]
            notes = len(panel_notes()) if entry['capacidad'] in CLIP_CAPABILITIES else None
            if args.json:
                print(json.dumps({'anotado': {**entry, 'carpeta': relative}, 'antes': earlier,
                                  'notas_del_panel': notes}, ensure_ascii=False, indent=2))
            else:
                _print_record(entry, folder, earlier, notes)
        elif args.command == 'actualizar':
            entry = update(Path(args.pieza), args.id, state=args.estado, change=args.cambio, rule=args.regla)
            print(f"{entry['id']}: {entry.get('estado')}"
                  + (f", cambio: {entry['cambio']}" if entry.get('cambio') else '')
                  + (f", regla: {entry['regla']}" if entry.get('regla') else ''))
        elif args.command == 'piezas':
            entries = all_entries(args.capacidad, args.estado)
            if args.json:
                print(json.dumps(entries, ensure_ascii=False, indent=2))
            else:
                _print_pieces(entries)
        else:
            data = {'decisiones': decisions(args.slug), 'sacados': excluded_moments(args.slug)}
            if args.json:
                print(json.dumps(data, ensure_ascii=False, indent=2))
            else:
                _print_clips(data)
    except FeedbackError as error:
        print(str(error), file=sys.stderr)
        return EXIT_INVALID
    except (sqlite3.Error, json.JSONDecodeError, OSError) as error:
        print(f'No pude leer o escribir el registro: {error}', file=sys.stderr)
        return EXIT_FAILED
    return EXIT_OK


if __name__ == '__main__':
    sys.exit(main())
