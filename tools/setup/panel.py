#!/usr/bin/env python3
"""
Levanta el panel local y lo abre en el navegador, para que la persona no
escriba ningún comando. Lo usa Claude cuando hace falta revisar los clips.

`start` instala las dependencias del panel si faltan (npm ci), lo compila si
cambió desde la última vez (npm run build), lo arranca en segundo plano en
127.0.0.1 y abre el navegador. Si ya estaba corriendo, solo abre el navegador.

Uso, desde la raíz del repositorio:
    python tools/setup/panel.py start [--port 3000] [--no-browser]
    python tools/setup/panel.py estado
    python tools/setup/panel.py stop

La salida del servidor queda en workspace/.panel/server.log. Sale con 0 si el
panel responde, con 3 si falta Node, con 1 si no arrancó.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import studio_config  # noqa: E402  la raíz, y .tools/ al principio del PATH
from background import alive, read_pid, spawn_detached, terminate  # noqa: E402
from opener import open_target  # noqa: E402

ROOT = studio_config.ROOT
PANEL = ROOT / 'panel'
STATE = ROOT / 'workspace' / '.panel'
PID_FILE = STATE / 'server.pid'
PORT_FILE = STATE / 'server.port'
LOG_FILE = STATE / 'server.log'
SOURCES = ('app', 'components', 'lib', 'package.json', 'next.config.ts', 'tsconfig.json')
MIN_NODE = (22, 13)

EXIT_OK, EXIT_FAILED, EXIT_MISSING = 0, 1, 3


def node() -> str:
    found = shutil.which('node')
    if not found:
        raise SystemExit(_missing('No está Node.js: `python tools/setup/install.py run --only node` lo deja en '
                                  '.tools/node.'))
    out = subprocess.run([found, '--version'], capture_output=True, text=True).stdout.strip()
    parts = out.lstrip('v').split('.')
    if len(parts) >= 2 and (int(parts[0]), int(parts[1])) < MIN_NODE:
        raise SystemExit(_missing(f'Node {out}: el panel necesita 22.13 o superior. '
                                  '`python tools/setup/install.py run --only node` instala uno en .tools/node.'))
    return found


def _missing(message: str) -> int:
    print(message)
    return EXIT_MISSING


def npm_command(node_path: str) -> list[str]:
    """npm a través de node y su npm-cli.js: sin pasar por un .cmd en Windows."""
    base = Path(node_path).resolve().parent
    for candidate in (base / 'node_modules' / 'npm' / 'bin' / 'npm-cli.js',
                      base.parent / 'lib' / 'node_modules' / 'npm' / 'bin' / 'npm-cli.js'):
        if candidate.is_file():
            return [node_path, str(candidate)]
    found = shutil.which('npm')
    if not found:
        raise SystemExit(_missing('Encontré node pero no npm.'))
    return [found]


def run_npm(node_path: str, *args: str, timeout: int = 900) -> None:
    command = [*npm_command(node_path), '--prefix', str(PANEL), *args]
    print(f'npm {" ".join(args)}…', flush=True)
    result = subprocess.run(command, cwd=str(ROOT), capture_output=True, text=True, encoding='utf-8',
                            errors='replace', timeout=timeout, stdin=subprocess.DEVNULL)
    if result.returncode != 0:
        lines = ((result.stdout or '') + (result.stderr or '')).strip().splitlines()
        errors = [line.strip() for line in lines if 'error' in line.lower() or 'failed' in line.lower()]
        tail = ' / '.join((errors or lines)[-8:])
        raise SystemExit(_fail(f'npm {" ".join(args)} falló: {tail}'))


def _fail(message: str) -> int:
    print(message)
    return EXIT_FAILED


def _newest(paths: list[Path]) -> float:
    newest = 0.0
    for path in paths:
        if path.is_file():
            newest = max(newest, path.stat().st_mtime)
        elif path.is_dir():
            for item in path.rglob('*'):
                if item.is_file():
                    newest = max(newest, item.stat().st_mtime)
    return newest


def needs_build() -> bool:
    build_id = PANEL / '.next' / 'BUILD_ID'
    if not build_id.is_file():
        return True
    return _newest([PANEL / name for name in SOURCES]) > build_id.stat().st_mtime


def responds(port: int) -> bool:
    try:
        with urllib.request.urlopen(f'http://127.0.0.1:{port}/', timeout=3) as response:
            return response.status < 500
    except urllib.error.HTTPError as error:
        return error.code < 500
    except (urllib.error.URLError, OSError):
        return False


def running() -> tuple[int | None, int | None]:
    pid, port = read_pid(PID_FILE), read_pid(PORT_FILE)
    if pid is not None and alive(pid):
        return pid, port
    return None, port


def start(port: int, open_browser: bool) -> int:
    pid, previous_port = running()
    if pid is not None and previous_port and responds(previous_port):
        url = f'http://127.0.0.1:{previous_port}'
        print(f'El panel ya estaba corriendo en {url}.')
        if open_browser:
            open_target(url)
        return EXIT_OK
    node_path = node()
    if not (PANEL / 'node_modules' / 'next').is_dir():
        run_npm(node_path, 'ci')
    if needs_build():
        run_npm(node_path, 'run', 'build', timeout=1800)
    next_bin = PANEL / 'node_modules' / 'next' / 'dist' / 'bin' / 'next'
    env = {**os.environ, 'PORT': str(port)}
    pid = spawn_detached([node_path, str(next_bin), 'start', '--hostname', '127.0.0.1', '--port', str(port)],
                         LOG_FILE, PANEL, env)
    PID_FILE.write_text(str(pid), encoding='utf-8')
    PORT_FILE.write_text(str(port), encoding='utf-8')
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        if responds(port):
            url = f'http://127.0.0.1:{port}'
            print(f'El panel está corriendo en {url}.')
            if open_browser:
                open_target(url)
            return EXIT_OK
        if not alive(pid):
            break
        time.sleep(1)
    tail = LOG_FILE.read_text(encoding='utf-8', errors='replace').strip().splitlines()[-5:] if LOG_FILE.is_file() else []
    terminate(pid)
    print('El panel no arrancó. ' + (' / '.join(tail) if tail else ''))
    if any('EADDRINUSE' in line for line in tail):
        print(f'El puerto {port} está ocupado: probá con --port 3100.')
    return EXIT_FAILED


def stop() -> int:
    pid, _ = running()
    if pid is None:
        print('El panel no estaba corriendo.')
        PID_FILE.unlink(missing_ok=True)
        return EXIT_OK
    terminate(pid)
    for _ in range(20):
        if not alive(pid):
            break
        time.sleep(0.25)
    PID_FILE.unlink(missing_ok=True)
    print('Panel detenido.')
    return EXIT_OK


def status() -> int:
    pid, port = running()
    if pid is not None and port and responds(port):
        print(f'El panel está corriendo en http://127.0.0.1:{port} (proceso {pid}).')
    else:
        print('El panel no está corriendo.')
    return EXIT_OK


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser(description='Levanta el panel local y lo abre en el navegador.')
    sub = parser.add_subparsers(dest='command', required=True)
    st = sub.add_parser('start')
    st.add_argument('--port', type=int, default=int(os.environ.get('PORT') or 3000))
    st.add_argument('--no-browser', action='store_true')
    sub.add_parser('stop')
    sub.add_parser('estado')
    args = parser.parse_args(argv)
    STATE.mkdir(parents=True, exist_ok=True)
    if args.command == 'start':
        return start(args.port, not args.no_browser)
    if args.command == 'stop':
        return stop()
    return status()


if __name__ == '__main__':
    sys.exit(main())
