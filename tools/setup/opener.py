#!/usr/bin/env python3
"""
Abre una carpeta, un archivo o un link con la aplicación del sistema: el Finder
o la app que corresponda en macOS, el Explorador de archivos en Windows, el
navegador para un link. Así la persona nunca tipea una ruta.

Uso, desde la raíz del repositorio:
    python tools/setup/opener.py brand/sources            abre la carpeta
    python tools/setup/opener.py --create workspace/recordings
    python tools/setup/opener.py https://github.com/login/device

Una ruta relativa se cuenta desde la raíz. --create crea la carpeta si falta.
Sale con 0 si se pidió al sistema que la abra, con 1 si no existe o falló.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import studio_config  # noqa: E402  la raíz del estudio


def is_url(target: str) -> bool:
    return target.startswith(('http://', 'https://'))


def resolve(target: str) -> Path:
    path = Path(os.path.expanduser(target))
    return path if path.is_absolute() else studio_config.ROOT / path


def command_for(target: str) -> list[str] | None:
    """El comando que abre `target` en este sistema, o None si se abre con os.startfile (Windows)."""
    if sys.platform == 'darwin':
        return ['open', target]
    if os.name == 'nt':
        return None
    return ['xdg-open', target]


def open_target(target: str) -> None:
    command = command_for(target)
    if command is None:
        os.startfile(target)  # type: ignore[attr-defined]  # Windows: Explorador o navegador, sin shell
        return
    kwargs: dict[str, Any] = {'stdin': subprocess.DEVNULL, 'stdout': subprocess.DEVNULL,
                              'stderr': subprocess.DEVNULL, 'start_new_session': True}
    subprocess.Popen(command, **kwargs)


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser(description='Abre una carpeta, un archivo o un link con la app del sistema.')
    parser.add_argument('target', help='Ruta (relativa a la raíz) o link http(s)')
    parser.add_argument('--create', action='store_true', help='Crea la carpeta si falta')
    args = parser.parse_args(argv)

    if is_url(args.target):
        target = args.target
    else:
        path = resolve(args.target)
        if args.create:
            path.mkdir(parents=True, exist_ok=True)
        if not path.exists():
            print(f'No existe: {path}')
            return 1
        target = str(path)
    try:
        open_target(target)
    except OSError as error:
        print(f'No pude abrirlo ({error}). Ruta: {target}')
        return 1
    print(f'Abrí {target}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
