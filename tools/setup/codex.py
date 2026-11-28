#!/usr/bin/env python3
"""
Prepara el estudio para Codex.

El estudio está hecho para Claude Code: sus capacidades viven en
.claude/skills/ y sus roles en .claude/agents/. Codex busca las skills de un
repositorio en .agents/skills/<nombre>/SKILL.md, con `name` y `description` en
el frontmatter (https://developers.openai.com/codex/skills), y no tiene agents
de Claude Code. Este script lo traduce, siempre igual:

1. Copia cada .claude/skills/<nombre>/ a .agents/skills/<nombre>/: el SKILL.md
   con el frontmatter que pide Codex (solo `name` y `description`) y los demás
   archivos tal cual, así sus rutas relativas (references/, assets/) valen
   igual. Es una copia y no un enlace: los enlaces simbólicos piden el modo
   desarrollador en Windows.
2. Convierte cada agent de .claude/agents/ en una skill con su nombre: en Codex
   el rol se corre en la misma conversación, con la persona.
3. Anota en config.json que el asistente es Codex ("assistant": "codex"). El
   panel lo lee para elegir los momentos de los clips con `codex exec`.

Las copias son generadas e ignoradas por git: el original sigue siendo
.claude/. Correrlo de nuevo, después de traer una actualización o de cambiar una
capacidad, las pone al día y borra las de capacidades que ya no existen. Lo que
generó queda anotado en .agents/studio-codex.json: nunca toca una skill de
.agents/skills/ que no generó, y no pisa una copia que alguien editó a mano (lo
dice y no escribe nada; --force la pisa).

Corrido desde Claude Code (CLAUDECODE en el entorno) no cambia el asistente,
salvo que se pida con --assistant: las copias no le molestan a Claude Code, que
no lee .agents/.

Uso, desde la raíz del repositorio:
    python tools/setup/codex.py                     convierte, o pone al día
    python tools/setup/codex.py --check             dice si está al día, sin cambiar nada
    python tools/setup/codex.py --assistant claude  vuelve a Claude: el panel usa claude
    python tools/setup/codex.py --force             pisa las copias editadas a mano
    python tools/setup/codex.py --json              lo mismo, en JSON

Solo usa la biblioteca estándar: corre con el Python del sistema antes de que
exista .venv.

Códigos de salida: 0 al día o convertido; 1 --check encontró algo para poner al
día, o una copia editada a mano frenó la conversión (no se escribió nada).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import studio_config  # noqa: E402  la raíz del estudio

EXIT_OK, EXIT_PENDING = 0, 1

MANIFEST_NAME = 'studio-codex.json'
NAME_RE = re.compile(r'^[a-z0-9]+(?:-[a-z0-9]+)*$')
MAX_NAME, MAX_DESCRIPTION = 64, 1024
IGNORED_NAMES = {'__pycache__', '.DS_Store', 'Thumbs.db', 'desktop.ini'}
IGNORED_SUFFIXES = ('.pyc', '.pyo', '.tmp')


class ConversionError(ValueError):
    """Una capacidad o un agent que no se puede convertir: se informa y se saltea."""


# --------------------------------------------------------------------- frontmatter

def _double_quoted(text: str) -> tuple[str, str]:
    """El valor de una cadena YAML entre comillas dobles que empieza en text[0], y lo que sigue."""
    escaped = False
    for index in range(1, len(text)):
        char = text[index]
        if escaped:
            escaped = False
        elif char == '\\':
            escaped = True
        elif char == '"':
            try:
                return json.loads(text[:index + 1]), text[index + 1:]
            except json.JSONDecodeError as error:
                raise ConversionError(f'una cadena entre comillas no se puede leer ({error})') from error
    raise ConversionError('una cadena entre comillas no cierra')


def _single_quoted(text: str) -> tuple[str, str]:
    index = 1
    while index < len(text):
        if text[index] == "'":
            if index + 1 < len(text) and text[index + 1] == "'":
                index += 2
                continue
            return text[1:index].replace("''", "'"), text[index + 1:]
        index += 1
    raise ConversionError('una cadena entre comillas simples no cierra')


def _block(indicator: str, lines: list[str]) -> str:
    """Un escalar de bloque: `|` conserva los saltos de línea; `>` los pliega en espacios."""
    filled = [line for line in lines if line.strip()]
    if not filled:
        return ''
    indent = min(len(line) - len(line.lstrip(' ')) for line in filled)
    rows = [line[indent:] if line.strip() else '' for line in lines]
    if indicator.startswith('|'):
        return '\n'.join(rows).strip('\n')
    folded: list[str] = []
    for row in rows:
        if not row:
            folded.append('\n')
        elif folded and folded[-1] not in ('\n', ''):
            folded.append(' ' + row)
        else:
            folded.append(row)
    return ''.join(folded).strip()


def _scalar(raw: str, continuation: list[str]) -> str:
    if not raw:
        return ''  # un mapa anidado (metadata:) o un valor vacío
    if raw[0] in '|>':
        return _block(raw, continuation)
    joined = ' '.join([raw] + [line.strip() for line in continuation if line.strip()])
    if raw[0] == '"':
        value, _rest = _double_quoted(joined)
        return value
    if raw[0] == "'":
        value, _rest = _single_quoted(joined)
        return value
    return joined.strip()


def parse_frontmatter(text: str) -> tuple[dict[str, str], str]:
    """Las claves de primer nivel del frontmatter de un SKILL.md o de un agent, y el cuerpo.

    Alcanza para lo que usan las capacidades: escalares simples, entre comillas
    o de bloque (`>`, `|`), y mapas anidados, que se ignoran. No depende de
    PyYAML, que no está entre las dependencias del estudio.
    """
    lines = text.lstrip('﻿').split('\n')
    if not lines or lines[0].rstrip('\r') != '---':
        raise ConversionError('no empieza con un frontmatter (---)')
    end = next((i for i in range(1, len(lines)) if lines[i].rstrip('\r') == '---'), None)
    if end is None:
        raise ConversionError('el frontmatter no cierra (---)')
    block = [line.rstrip('\r') for line in lines[1:end]]
    values: dict[str, str] = {}
    index = 0
    while index < len(block):
        match = re.match(r'^([A-Za-z_][\w-]*):(?:[ \t]+(.*))?$', block[index])
        index += 1
        if not match:
            continue
        continuation = []
        while index < len(block) and (block[index][:1] in (' ', '\t') or not block[index].strip()):
            continuation.append(block[index])
            index += 1
        values[match.group(1)] = _scalar((match.group(2) or '').strip(), continuation)
    body = '\n'.join(lines[end + 1:]).lstrip('\r\n')
    return values, body


# ------------------------------------------------------------------ lo que se genera

@dataclass
class Generated:
    name: str
    kind: str  # 'skill' o 'agent'
    origin: str  # la ruta del original, desde la raíz
    files: dict[str, bytes] = field(default_factory=dict)


def _check_metadata(meta: dict[str, str], expected_name: str, origin: str) -> tuple[str, str]:
    name, description = meta.get('name', '').strip(), meta.get('description', '').strip()
    if not name or not description:
        raise ConversionError(f'{origin}: el frontmatter necesita name y description')
    if name != expected_name:
        raise ConversionError(f'{origin}: name es «{name}» y la carpeta o el archivo se llama «{expected_name}»; '
                              'Codex pide que coincidan')
    if len(name) > MAX_NAME or not NAME_RE.match(name):
        raise ConversionError(f'{origin}: «{name}» no es un nombre de skill válido para Codex (minúsculas, números '
                              f'y guiones, hasta {MAX_NAME} caracteres)')
    if len(description) > MAX_DESCRIPTION:
        raise ConversionError(f'{origin}: la description tiene {len(description)} caracteres y el estándar de skills '
                              f'acepta hasta {MAX_DESCRIPTION}')
    return name, description


def _skill_md(name: str, description: str, notice: str, body: str) -> bytes:
    text = (f'---\nname: {name}\ndescription: {json.dumps(description, ensure_ascii=False)}\n---\n\n'
            f'<!-- {notice} -->\n\n{body.rstrip()}\n')
    return text.encode('utf-8')


def _ignored(path: Path) -> bool:
    return any(part in IGNORED_NAMES for part in path.parts) or path.name.endswith(IGNORED_SUFFIXES)


def build_skill(folder: Path, root: Path) -> Generated:
    """Una capacidad de .claude/skills/ como la lee Codex: el SKILL.md traducido y sus archivos tal cual."""
    origin = folder.relative_to(root).as_posix()
    source = folder / 'SKILL.md'
    meta, body = parse_frontmatter(source.read_text(encoding='utf-8'))
    name, description = _check_metadata(meta, folder.name, f'{origin}/SKILL.md')
    generated = Generated(name, 'skill', origin)
    generated.files['SKILL.md'] = _skill_md(
        name, description,
        f'Copia generada por tools/setup/codex.py desde {origin}/SKILL.md. No se edita acá: se cambia el original '
        'y se vuelve a correr la conversión.', body)
    for path in sorted(folder.rglob('*')):
        relative = path.relative_to(folder)
        if path.is_file() and relative.as_posix() != 'SKILL.md' and not _ignored(relative):
            generated.files[relative.as_posix()] = path.read_bytes()
    return generated


def build_agent(path: Path, root: Path) -> Generated:
    """Un agent de .claude/agents/ como una skill de Codex: el mismo rol, corrido en la conversación."""
    origin = path.relative_to(root).as_posix()
    meta, body = parse_frontmatter(path.read_text(encoding='utf-8'))
    name, description = _check_metadata(meta, path.stem, origin)
    preamble = (
        f'> **En Codex este rol es una skill.** En Claude Code es un agent (`{origin}`). Acá lo corrés vos, en esta\n'
        f'> misma conversación y con la persona, sin lanzar subagentes: donde dice `claude --agent {name} "…"`, es\n'
        f'> pedir esta skill (`${name}`) con lo mismo. Las herramientas y el modelo del frontmatter del agent no\n'
        '> aplican en Codex.\n\n')
    generated = Generated(name, 'agent', origin)
    generated.files['SKILL.md'] = _skill_md(
        name, description,
        f'Generada por tools/setup/codex.py desde {origin}. No se edita acá: se cambia el original y se vuelve a '
        'correr la conversión.', preamble + body)
    return generated


def collect(root: Path) -> tuple[dict[str, Generated], list[str]]:
    """Todo lo que la conversión tiene que dejar en .agents/skills/, y lo que no se pudo convertir."""
    found: dict[str, Generated] = {}
    problems: list[str] = []
    skills = root / '.claude' / 'skills'
    folders = sorted(p for p in skills.iterdir() if p.is_dir() and not p.name.startswith('.')) if skills.is_dir() else []
    for folder in folders:
        if not (folder / 'SKILL.md').is_file():
            continue
        try:
            found[folder.name] = build_skill(folder, root)
        except (ConversionError, OSError, UnicodeDecodeError) as error:
            problems.append(f'No se copia {folder.relative_to(root).as_posix()}: {error}')
    agents = root / '.claude' / 'agents'
    for path in (sorted(agents.glob('*.md')) if agents.is_dir() else []):
        if path.stem in found:
            problems.append(f'No se convierte {path.relative_to(root).as_posix()}: ya hay una capacidad con el nombre '
                            f'«{path.stem}»')
            continue
        try:
            found[path.stem] = build_agent(path, root)
        except (ConversionError, OSError, UnicodeDecodeError) as error:
            problems.append(f'No se convierte {path.relative_to(root).as_posix()}: {error}')
    return found, problems


# ----------------------------------------------------------------------- el plan

def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _manifest_path(root: Path) -> Path:
    return root / '.agents' / MANIFEST_NAME


def read_manifest(root: Path) -> tuple[dict[str, Any], str | None]:
    """Lo que generó la conversión anterior, y el problema si no se puede leer."""
    path = _manifest_path(root)
    if not path.is_file():
        return {}, None
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
        skills = data['skills']
        if not isinstance(skills, dict):
            raise TypeError('skills no es un objeto')
        return skills, None
    except (OSError, ValueError, KeyError, TypeError) as error:
        return {}, f'{path.relative_to(root).as_posix()} no se puede leer ({error}): sin él no sé qué generé antes'


@dataclass
class Plan:
    writes: list[tuple[Path, bytes]] = field(default_factory=list)
    deletes: list[Path] = field(default_factory=list)
    conflicts: list[str] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)
    generated: dict[str, Generated] = field(default_factory=dict)
    manifest: dict[str, Any] = field(default_factory=dict)
    manifest_changed: bool = False
    new_skills: list[str] = field(default_factory=list)
    updated_skills: list[str] = field(default_factory=list)
    removed_skills: list[str] = field(default_factory=list)

    @property
    def up_to_date(self) -> bool:
        return not (self.writes or self.deletes or self.conflicts or self.manifest_changed)


def make_plan(root: Path, force: bool = False) -> Plan:
    """Qué hay que escribir y borrar para que .agents/skills/ refleje .claude/, sin tocar nada todavía."""
    target = root / '.agents' / 'skills'
    plan = Plan()
    plan.generated, plan.problems = collect(root)
    recorded, manifest_problem = read_manifest(root)
    if manifest_problem:
        if force:
            plan.problems.append(manifest_problem + '; --force sigue igual')
        else:
            plan.conflicts.append(manifest_problem + '. Con --force se regenera todo.')

    def rel(path: Path) -> str:
        return path.relative_to(root).as_posix()

    for name, item in plan.generated.items():
        folder = target / name
        previous = recorded.get(name)
        if previous is None and folder.exists() and not force:
            plan.problems.append(f'.agents/skills/{name}/ ya existe y no la generó la conversión: no se toca, y '
                                 f'{item.origin} no llega a Codex con ese nombre.')
            continue
        known = (previous or {}).get('files', {}) if isinstance(previous, dict) else {}
        changed = False
        for relative, data in item.files.items():
            path = folder / relative
            if path.is_file():
                current = path.read_bytes()
                if current == data:
                    continue
                if not force and _sha(current) != known.get(relative):
                    plan.conflicts.append(f'{rel(path)} se cambió a mano (o no lo generó la conversión).')
                    continue
            plan.writes.append((path, data))
            changed = True
        for relative, digest in known.items():
            if relative in item.files:
                continue
            path = folder / relative
            if path.is_file():
                if not force and _sha(path.read_bytes()) != digest:
                    plan.conflicts.append(f'{rel(path)} se cambió a mano y ya no está en el original.')
                    continue
                plan.deletes.append(path)
                changed = True
        if previous is None:
            plan.new_skills.append(name)
        elif changed:
            plan.updated_skills.append(name)
        plan.manifest[name] = {'origin': item.origin, 'kind': item.kind,
                               'files': {relative: _sha(data) for relative, data in sorted(item.files.items())}}

    for name, previous in sorted(recorded.items()):
        if name in plan.generated or not isinstance(previous, dict):
            continue
        for relative, digest in previous.get('files', {}).items():
            path = target / name / relative
            if not path.is_file():
                continue
            if not force and _sha(path.read_bytes()) != digest:
                plan.conflicts.append(f'{rel(path)} se cambió a mano, y su capacidad ya no existe.')
                continue
            plan.deletes.append(path)
        plan.removed_skills.append(name)

    plan.manifest_changed = plan.manifest != recorded or manifest_problem is not None
    return plan


def _write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f'.{path.name}.tmp')
    temporary.write_bytes(data)
    os.replace(temporary, path)


def apply_plan(root: Path, plan: Plan) -> None:
    for path, data in plan.writes:
        _write(path, data)
    folders = set()
    for path in plan.deletes:
        path.unlink(missing_ok=True)
        folders.add(path.parent)
    target = root / '.agents' / 'skills'
    for folder in sorted(folders, key=lambda p: len(p.parts), reverse=True):
        current = folder
        while current != target and target in current.parents:
            try:
                current.rmdir()  # solo si quedó vacía
            except OSError:
                break
            current = current.parent
    if plan.manifest_changed:
        content = {'generated_by': 'tools/setup/codex.py', 'version': 1, 'skills': plan.manifest}
        _write(_manifest_path(root), (json.dumps(content, ensure_ascii=False, indent=2, sort_keys=True) + '\n').encode())


# --------------------------------------------------------------------- config.json

def wanted_assistant(requested: str | None, environ: dict[str, str] | None = None) -> str | None:
    """El asistente a anotar: el pedido, o codex; None es dejar el que está (corrido desde Claude Code)."""
    if requested in studio_config.ASSISTANTS:
        return requested
    if requested == 'keep':
        return None
    return None if (environ if environ is not None else os.environ).get('CLAUDECODE') else 'codex'


def current_assistant(root: Path) -> str:
    try:
        data = json.loads((root / 'config.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return 'claude'
    value = data.get('assistant') if isinstance(data, dict) else None
    return str(value).strip().lower() if value else 'claude'


def set_assistant(root: Path, value: str) -> tuple[str, bool]:
    """Anota `"assistant": value` en config.json sin reescribir el resto. Devuelve (el anterior, si cambió)."""
    path = root / 'config.json'
    if not path.is_file():
        path.write_text(json.dumps({'assistant': value}, indent=2) + '\n', encoding='utf-8', newline='\n')
        return 'claude', True
    text = path.read_text(encoding='utf-8')
    data = json.loads(text)
    if not isinstance(data, dict):
        raise ValueError('config.json tiene que ser un objeto JSON')
    previous = str(data.get('assistant') or 'claude')
    if data.get('assistant') == value:
        return previous, False
    if 'assistant' in data:
        candidate = re.sub(r'("assistant"\s*:\s*)"[^"]*"', lambda m: f'{m.group(1)}"{value}"', text, count=1)
    else:
        candidate = re.sub(r'^\{(\r?\n)', lambda m: f'{{{m.group(1)}  "assistant": "{value}",{m.group(1)}', text, count=1)
    try:
        parsed = json.loads(candidate)
    except ValueError:
        parsed = None
    if parsed != {**data, 'assistant': value}:
        # Un config.json con otra forma: se reescribe entero, con las mismas claves.
        candidate = json.dumps({'assistant': value, **{k: v for k, v in data.items() if k != 'assistant'}},
                               ensure_ascii=False, indent=2) + '\n'
    temporary = path.with_name('.config.json.tmp')
    temporary.write_text(candidate, encoding='utf-8', newline='\n')
    os.replace(temporary, path)
    return previous, True


# ------------------------------------------------------------------- estado y rutas

def machine_commands(root: Path) -> dict[str, str | None]:
    """Los programas del estudio en esta máquina, por su ruta desde la raíz. Codex no tiene el hook que los pone en el PATH."""
    windows = os.name == 'nt'
    exe = '.exe' if windows else ''
    candidates = {
        'python': root / '.venv' / ('Scripts/python.exe' if windows else 'bin/python'),
        'ffmpeg': root / '.tools' / 'bin' / f'ffmpeg{exe}',
        'ffprobe': root / '.tools' / 'bin' / f'ffprobe{exe}',
        'node': root / '.tools' / 'node' / ('node.exe' if windows else 'bin/node'),
        'uv': root / '.tools' / 'bin' / f'uv{exe}',
    }
    return {name: (path.relative_to(root).as_posix() if path.is_file() else None) for name, path in candidates.items()}


def user_collisions(names: list[str], home: Path | None = None) -> list[str]:
    """Las skills personales de Codex (~/.agents/skills/) con el nombre de una del estudio: Codex muestra las dos."""
    personal = (home or Path.home()) / '.agents' / 'skills'
    if not personal.is_dir():
        return []
    theirs = {p.name for p in personal.iterdir() if p.is_dir()}
    return sorted(set(names) & theirs)


def status(root: Path | None = None, home: Path | None = None) -> dict[str, Any]:
    """El estado de la conversión, sin cambiar nada. Lo usa tools/setup/check.py."""
    base = root or studio_config.ROOT
    plan = make_plan(base)
    recorded, _problem = read_manifest(base)
    pending = sorted(set(plan.new_skills + plan.updated_skills + plan.removed_skills))
    return {
        'converted': bool(recorded),
        'up_to_date': plan.up_to_date,
        'skills': len(plan.manifest),
        'pending': pending,
        'conflicts': plan.conflicts,
        'problems': plan.problems,
        'assistant': current_assistant(base),
        'user_collisions': user_collisions(sorted(plan.generated), home),
        'commands': machine_commands(base),
    }


# --------------------------------------------------------------------------- salida

def _commands_lines(commands: dict[str, str | None]) -> list[str]:
    lines = ['Programas del estudio en esta máquina (en Codex se llaman por su ruta):']
    for name, path in commands.items():
        if path:
            lines.append(f'  {name}: {path}')
        elif name == 'python':
            lines.append('  python: no está .venv; el del sistema alcanza para tools/setup/check.py y este script, y la '
                         'instalación es sh tools/setup/bootstrap.sh')
        else:
            lines.append(f'  {name}: no está en .tools/ (si está en el PATH del sistema, sirve ese)')
    return lines


def _counts(plan: Plan) -> str:
    skills = sum(1 for g in plan.manifest.values() if g['kind'] == 'skill')
    agents = sum(1 for g in plan.manifest.values() if g['kind'] == 'agent')
    return f'{skills} capacidades y {agents} roles'


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser(description='Prepara el estudio para Codex: skills en .agents/skills/ y el '
                                                 'asistente en config.json.')
    parser.add_argument('--check', action='store_true', help='Dice si está al día, sin cambiar nada')
    parser.add_argument('--assistant', choices=(*studio_config.ASSISTANTS, 'keep'),
                        help='El asistente a anotar en config.json. Por defecto codex, salvo desde Claude Code')
    parser.add_argument('--force', action='store_true', help='Pisa las copias editadas a mano')
    parser.add_argument('--json', action='store_true')
    args = parser.parse_args(argv)
    root = studio_config.ROOT

    plan = make_plan(root, force=args.force)
    wanted = wanted_assistant(args.assistant)
    assistant = current_assistant(root)

    if args.check:
        assistant_ok = wanted is None or wanted == assistant
        ok = plan.up_to_date and assistant_ok
        report = {'up_to_date': plan.up_to_date, 'assistant': assistant, 'assistant_expected': wanted,
                  'skills': len(plan.manifest), 'new': plan.new_skills, 'updated': plan.updated_skills,
                  'removed': plan.removed_skills, 'conflicts': plan.conflicts, 'problems': plan.problems,
                  'commands': machine_commands(root)}
        if args.json:
            print(json.dumps(report, ensure_ascii=False, indent=2))
            return EXIT_OK if ok else EXIT_PENDING
        recorded, _ = read_manifest(root)
        if plan.up_to_date:
            print(f'Codex: al día, {len(plan.manifest)} skills en .agents/skills/ ({_counts(plan)}).')
        elif not recorded and not plan.conflicts:
            print('Codex: sin convertir. python tools/setup/codex.py lo prepara.')
        else:
            pending = sorted(set(plan.new_skills + plan.updated_skills + plan.removed_skills))
            if pending:
                print(f'Codex: {len(pending)} skills para poner al día: {", ".join(pending)}. '
                      'python tools/setup/codex.py lo hace.')
            for conflict in plan.conflicts:
                print(f'  frena: {conflict}')
        print(f'config.json: "assistant": "{assistant}"'
              + ('' if assistant_ok else f' (en Codex tiene que ser "{wanted}": python tools/setup/codex.py)'))
        for problem in plan.problems:
            print(f'Aviso: {problem}')
        print('\n'.join(_commands_lines(machine_commands(root))))
        return EXIT_OK if ok else EXIT_PENDING

    if plan.conflicts:
        message = ['No convertí nada: hay copias de .agents/skills/ que se cambiaron a mano. Los cambios van en el '
                   'original de .claude/ (y después se vuelve a correr esto); con --force se pisan.']
        message += [f'  {conflict}' for conflict in plan.conflicts]
        if args.json:
            print(json.dumps({'ok': False, 'conflicts': plan.conflicts, 'problems': plan.problems}, ensure_ascii=False, indent=2))
        else:
            print('\n'.join(message))
        return EXIT_PENDING

    apply_plan(root, plan)
    previous, changed = (assistant, False)
    assistant_error = None
    if wanted is not None:
        try:
            previous, changed = set_assistant(root, wanted)
        except (OSError, ValueError) as error:
            assistant_error = f'No pude anotar el asistente en config.json: {error}'
    final_assistant = current_assistant(root)

    if args.json:
        print(json.dumps({'ok': assistant_error is None, 'skills': len(plan.manifest), 'new': plan.new_skills,
                          'updated': plan.updated_skills, 'removed': plan.removed_skills, 'problems': plan.problems,
                          'assistant': final_assistant, 'assistant_changed': changed, 'error': assistant_error,
                          'commands': machine_commands(root)}, ensure_ascii=False, indent=2))
    else:
        if plan.up_to_date:
            print(f'Codex: ya estaba al día, {len(plan.manifest)} skills en .agents/skills/ ({_counts(plan)}).')
        else:
            parts = [f'{len(plan.new_skills)} nuevas'] if plan.new_skills else []
            parts += [f'{len(plan.updated_skills)} actualizadas'] if plan.updated_skills else []
            parts += [f'{len(plan.removed_skills)} borradas'] if plan.removed_skills else []
            print(f'Codex: {len(plan.manifest)} skills en .agents/skills/ ({_counts(plan)}); '
                  f'{", ".join(parts) or "sin cambios en las skills"}.')
        if wanted is None:
            print(f'config.json: sigue "assistant": "{final_assistant}" (corrido desde Claude Code; '
                  '--assistant codex lo cambia).')
        elif changed:
            print(f'config.json: "assistant": "{final_assistant}" (antes "{previous}").')
        else:
            print(f'config.json: "assistant": "{final_assistant}".')
        if assistant_error:
            print(assistant_error)
        for problem in plan.problems:
            print(f'Aviso: {problem}')
        collisions = user_collisions(sorted(plan.generated))
        if collisions:
            print(f'Aviso: en ~/.agents/skills/ hay skills personales con el mismo nombre ({", ".join(collisions)}): '
                  'Codex muestra las dos y puede elegir la tuya.')
        print('\n'.join(_commands_lines(machine_commands(root))))
    return EXIT_OK if assistant_error is None else EXIT_PENDING


if __name__ == '__main__':
    sys.exit(main())
