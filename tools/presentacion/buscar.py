#!/usr/bin/env python3
"""
Lists the most recent recordings in the recordings folder (folders.recordings
of config.json, OBS_DIR in the environment), newest first.

Only the top level of the folder is read: subfolders (vertical recordings,
delivered videos) are left out on purpose, because none of them is a raw
horizontal take.

Read-only: it never moves, renames or writes anything in that folder.

Usage:
    python tools/presentacion/buscar.py
    python tools/presentacion/buscar.py --cantidad 10
    python tools/presentacion/buscar.py --json
"""

import argparse
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import config  # noqa: E402


def probe_duration(path):
    """Container duration in seconds, or None when ffprobe cannot read it."""
    result = subprocess.run(
        ['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
         '-of', 'default=noprint_wrappers=1:nokey=1', str(path)],
        capture_output=True, text=True, encoding='utf-8', errors='replace',
    )
    if result.returncode != 0:
        return None
    try:
        return float(result.stdout.strip())
    except ValueError:
        return None


def human_size(size):
    for unit, factor in (('GB', 1024 ** 3), ('MB', 1024 ** 2), ('KB', 1024)):
        if size >= factor:
            return f'{size / factor:.1f} {unit}'
    return f'{size} B'


def human_duration(seconds):
    if seconds is None:
        return 'sin dato'
    seconds = int(round(seconds))
    hours, rest = divmod(seconds, 3600)
    minutes, secs = divmod(rest, 60)
    return f'{hours}:{minutes:02d}:{secs:02d}' if hours else f'{minutes}:{secs:02d}'


def recordings(folder, limit):
    files = [
        entry for entry in folder.iterdir()
        if entry.is_file() and entry.suffix.lower() in config.RECORDING_EXTENSIONS
    ]
    files.sort(key=lambda entry: entry.stat().st_mtime, reverse=True)
    found = []
    for entry in files[:limit]:
        stat = entry.stat()
        found.append({
            'ruta': str(entry),
            'nombre': entry.name,
            'fecha': datetime.fromtimestamp(stat.st_mtime).strftime('%Y-%m-%d %H:%M'),
            'duracion': probe_duration(entry),
            'tamano': stat.st_size,
        })
    return found


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser(description='Grabaciones más recientes de la carpeta de grabaciones.')
    parser.add_argument('--cantidad', type=int, default=5, help='cuántas mostrar (default: 5)')
    parser.add_argument('--json', action='store_true', help='salida en JSON')
    args = parser.parse_args()

    try:
        folder = config.obs_dir()
    except config.ConfigError as error:
        print(error, file=sys.stderr)
        return 2

    found = recordings(folder, max(1, args.cantidad))
    if args.json:
        print(json.dumps(found, ensure_ascii=False, indent=2))
        return 0
    if not found:
        print(f'No hay grabaciones ({", ".join(config.RECORDING_EXTENSIONS)}) en {folder}.')
        return 1

    print(f'Grabaciones en {folder} (la más reciente primero; sin subcarpetas):')
    for index, item in enumerate(found, 1):
        print(
            f'  {index}. {item["nombre"]}  |  {item["fecha"]}  |  '
            f'{human_duration(item["duracion"])}  |  {human_size(item["tamano"])}'
        )
    print(f'\nMás reciente: {found[0]["ruta"]}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
