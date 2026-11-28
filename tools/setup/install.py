#!/usr/bin/env python3
"""
Instala lo que le falta a esta máquina para correr el estudio, sin contraseña
ni permisos de administrador. Lo corre la capacidad `chequeo` después de un sí
de la persona, casi siempre a través de tools/setup/bootstrap.sh, que antes
deja uv, Python y las dependencias de Python.

Qué instala y de dónde (las versiones y los sha256 están en
tools/setup/downloads.json):

  ffmpeg    ffmpeg y ffprobe estáticos, con libass, en .tools/bin/
  node      Node.js oficial en .tools/node/ (el panel, YouTube, las tarjetas)
  gh        GitHub CLI oficial en .tools/bin/ (solo para crear tu repositorio)
  chromium  el Chromium de Playwright (python -m playwright install chromium)
  git       macOS: abre el instalador de Apple (Command Line Tools), que pide
            un clic de la persona. Windows: Git for Windows con winget, en el
            usuario, sin administrador. Linux: lo instala la persona.
  claude    Claude Code en la terminal, que usa el botón «Hacer los clips» del
            panel. Con el instalador oficial de Anthropic, que verifica el
            binario contra el manifiesto de la versión.
  gpu       las librerías de CUDA para transcribir con una placa NVIDIA
            (uv sync --inexact --extra gpu).

Cada descarga se compara con el sha256 de downloads.json antes de usarse: si no
coincide, se borra y no se instala nada. Nada se escribe fuera de .tools/,
salvo lo que dejan en las carpetas del usuario el Chromium de Playwright, Git
for Windows y Claude Code.

Uso, desde la raíz del repositorio:
    python tools/setup/install.py plan [--json]
    python tools/setup/install.py run [--only ffmpeg,node] [--dry-run] [--json]

Sin --only, `run` instala lo que falte de git, ffmpeg, node, chromium y gpu (esta última solo hace algo
con una placa NVIDIA sin sus librerías).

Sale con 0 si todo quedó instalado, con 2 si algo espera a la persona (el
instalador de Apple, reabrir la app) y con 1 si algo falló.
"""

from __future__ import annotations

import argparse
import fnmatch
import hashlib
import importlib.util
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tarfile
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath
from typing import Any, Callable

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import studio_config  # noqa: E402  la raíz, y .tools/ al principio del PATH

ROOT = studio_config.ROOT
TOOLS_DIR = studio_config.LOCAL_TOOLS
DOWNLOADS_DIR = TOOLS_DIR / 'downloads'
MANIFEST = HERE / 'downloads.json'
USER_AGENT = 'content-studio-setup/0.2'
MIN_NODE = (22, 13)

EXIT_OK, EXIT_FAILED, EXIT_PERSON = 0, 1, 2

SYSTEM = 'macos' if sys.platform == 'darwin' else 'windows' if os.name == 'nt' else 'linux'
EXE = '.exe' if SYSTEM == 'windows' else ''

COMPONENTS = ('git', 'ffmpeg', 'node', 'gh', 'chromium', 'gpu', 'claude')
DEFAULT = ('git', 'ffmpeg', 'node', 'chromium', 'gpu')
LABELS = {
    'git': 'git',
    'ffmpeg': 'ffmpeg y ffprobe',
    'node': 'Node.js',
    'gh': 'GitHub CLI (gh)',
    'chromium': 'Chromium de Playwright',
    'gpu': 'Transcripción por GPU (CUDA)',
    'claude': 'Claude Code en la terminal',
}

CLAUDE_INSTALLERS = {
    # El instalador oficial de Anthropic (https://code.claude.com/docs/en/setup). Baja el binario de
    # la versión y lo compara con el sha256 del manifiesto de esa versión antes de instalarlo en
    # ~/.local/bin. Se guarda en .tools/downloads/ y se corre desde ahí, nunca con un pipe.
    'posix': 'https://claude.ai/install.sh',
    'windows': 'https://claude.ai/install.ps1',
}


class InstallError(RuntimeError):
    """Una instalación que no se pudo completar; el mensaje dice por qué."""


# -------------------------------------------------------------------- plataforma

def platform_key() -> str:
    """macos-arm64, windows-x64, linux-x64…: la clave de downloads.json para esta máquina."""
    machine = platform.machine().lower()
    if SYSTEM == 'windows':
        machine = (os.environ.get('PROCESSOR_ARCHITEW6432') or os.environ.get('PROCESSOR_ARCHITECTURE')
                   or machine).lower()
    if machine in ('arm64', 'aarch64', 'armv8', 'arm64e'):
        arch = 'arm64'
    elif machine in ('x86_64', 'amd64', 'x64'):
        arch = 'x64'
    else:
        arch = machine
    return f'{SYSTEM}-{arch}'


def manifest() -> dict[str, Any]:
    return json.loads(MANIFEST.read_text(encoding='utf-8'))


def downloads_for(component: str, key: str | None = None) -> list[dict[str, Any]]:
    data = manifest().get(component)
    if not data:
        raise InstallError(f'downloads.json no tiene «{component}».')
    key = key or platform_key()
    items = data['platforms'].get(key)
    if not items:
        raise InstallError(f'No hay una descarga de {LABELS.get(component, component)} para esta máquina ({key}).')
    return items


# ---------------------------------------------------------------------- comandos

def run_command(command: list[str], timeout: int = 60, cwd: Path | None = None) -> tuple[int | None, str]:
    """(código, salida combinada); código None si no se pudo lanzar o no terminó."""
    try:
        result = subprocess.run(command, capture_output=True, text=True, encoding='utf-8', errors='replace',
                                timeout=timeout, cwd=str(cwd) if cwd else None, stdin=subprocess.DEVNULL)
    except FileNotFoundError:
        return None, 'no está instalado o no está en el PATH'
    except subprocess.TimeoutExpired:
        return None, f'no terminó en {timeout} s'
    except OSError as error:
        return None, str(error)
    return result.returncode, (result.stdout or '') + (result.stderr or '')


def _tail(text: str, lines: int = 3) -> str:
    rows = [row.strip() for row in text.strip().splitlines() if row.strip()]
    return ' / '.join(rows[-lines:]) if rows else '(sin mensaje)'


def which(name: str) -> str | None:
    """Un programa en el PATH, con .tools/ adelante (studio_config ya lo sumó al importarse)."""
    studio_config.use_local_tools()
    return shutil.which(name)


def is_local(path: str | None) -> bool:
    if not path:
        return False
    try:
        return Path(path).resolve().is_relative_to(TOOLS_DIR.resolve())
    except (AttributeError, OSError, ValueError):
        return str(Path(path).resolve()).startswith(str(TOOLS_DIR.resolve()))


# ------------------------------------------------------------------ verificación

def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def required_filters() -> list[str]:
    """Los filtros de ffmpeg que el chequeo exige (FILTERS de check.py que usa esta versión)."""
    spec = importlib.util.spec_from_file_location('check_for_install', HERE / 'check.py')
    if spec is None or spec.loader is None:
        raise InstallError('No pude leer tools/setup/check.py.')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return [name for name, (_, used) in module.FILTERS.items() if used]


def ffmpeg_filters(ffmpeg: str) -> set[str]:
    code, out = run_command([ffmpeg, '-hide_banner', '-filters'], timeout=30)
    available = set()
    for line in out.splitlines():
        match = re.match(r'^\s*[A-Z.|]{2,3}\s+([a-z0-9_]+)\s+\S*->\S*', line)
        if match:
            available.add(match.group(1))
    return available


def missing_filters(ffmpeg: str) -> list[str]:
    available = ffmpeg_filters(ffmpeg)
    return [name for name in required_filters() if name not in available]


def version_tuple(text: str) -> tuple[int, ...]:
    match = re.search(r'(\d+)\.(\d+)(?:\.(\d+))?', text)
    if not match:
        return ()
    return tuple(int(part) for part in match.groups() if part is not None)


# ---------------------------------------------------------------------- estado

def _state(name: str, state: str, detail: str, how: str) -> dict[str, Any]:
    return {'name': name, 'label': LABELS[name], 'state': state, 'detail': detail, 'how': how}


def status_git() -> dict[str, Any]:
    path = which('git')
    if SYSTEM == 'macos' and path in (None, '/usr/bin/git'):
        # /usr/bin/git es un atajo de Apple: sin las Command Line Tools, correrlo abre su
        # instalador. Se pregunta a xcode-select, que no abre nada.
        code, _ = run_command(['xcode-select', '-p'], timeout=20)
        if code != 0:
            return _state('git', 'missing', 'Faltan las Command Line Tools de Apple, que traen git.', 'apple')
    code, out = run_command(['git', '--version'], timeout=20) if path else (None, '')
    if code == 0:
        return _state('git', 'ok', out.strip(), 'none')
    how = 'winget' if SYSTEM == 'windows' and which('winget') else 'person'
    return _state('git', 'missing', 'No está git: hace falta para guardar tu marca y traer actualizaciones.', how)


def status_ffmpeg() -> dict[str, Any]:
    ffmpeg, ffprobe = which('ffmpeg'), which('ffprobe')
    if not ffmpeg or not ffprobe:
        lacking = ' ni '.join(n for n, p in (('ffmpeg', ffmpeg), ('ffprobe', ffprobe)) if not p)
        return _state('ffmpeg', 'missing', f'No está {lacking}.', 'local')
    lacking = missing_filters(ffmpeg)
    where = 'el de .tools/bin' if is_local(ffmpeg) else ffmpeg
    if lacking:
        return _state('ffmpeg', 'broken', f'A {where} le faltan filtros: {", ".join(lacking)}. Se instala uno '
                                          'completo en .tools/bin, que gana en el PATH.', 'local')
    return _state('ffmpeg', 'ok', f'{where}, con los filtros que usan los motores', 'none')


def status_node() -> dict[str, Any]:
    node = which('node')
    if not node:
        return _state('node', 'missing', 'No está Node.js.', 'local')
    code, out = run_command([node, '--version'], timeout=20)
    version = version_tuple(out)
    if code != 0 or not version:
        return _state('node', 'broken', f'{node} no respondió: {_tail(out)}', 'local')
    if version[:2] < MIN_NODE:
        return _state('node', 'outdated', f'Node {out.strip()}: hace falta {MIN_NODE[0]}.{MIN_NODE[1]} o superior. '
                                          'Se instala uno en .tools/node, que gana en el PATH.', 'local')
    return _state('node', 'ok', f'Node {out.strip()}' + (' (.tools/node)' if is_local(node) else ''), 'none')


def status_gh() -> dict[str, Any]:
    gh = which('gh')
    if not gh:
        return _state('gh', 'missing', 'No está la GitHub CLI: solo hace falta para crear tu repositorio.', 'local')
    code, out = run_command([gh, '--version'], timeout=20)
    first = out.strip().splitlines()[0] if out.strip() else gh
    return _state('gh', 'ok' if code == 0 else 'broken', first, 'none' if code == 0 else 'local')


CHROMIUM_PROBE = (
    'from playwright.sync_api import sync_playwright\n'
    'with sync_playwright() as pw:\n'
    '    browser = pw.chromium.launch()\n'
    '    print(browser.version)\n'
    '    browser.close()\n'
)


def status_chromium() -> dict[str, Any]:
    if importlib.util.find_spec('playwright') is None:
        return _state('chromium', 'missing', 'Faltan las dependencias de Python (playwright): las instala '
                                             'tools/setup/bootstrap.sh con uv.', 'uv')
    code, out = run_command([sys.executable, '-c', CHROMIUM_PROBE], timeout=90)
    if code == 0:
        return _state('chromium', 'ok', f'Chromium {out.strip().splitlines()[-1]}', 'none')
    return _state('chromium', 'missing', 'Chromium de Playwright no abre.', 'playwright')


def status_gpu() -> dict[str, Any]:
    if SYSTEM == 'macos':
        return _state('gpu', 'ok', 'En Mac la transcripción corre por CPU: no hay nada que instalar.', 'none')
    code, out = run_command(['nvidia-smi', '--query-gpu=name', '--format=csv,noheader'], timeout=20)
    if code != 0 or not out.strip():
        return _state('gpu', 'ok', 'Sin placa NVIDIA: no hay nada que instalar.', 'none')
    card = out.strip().splitlines()[0]
    # La misma prueba que el chequeo: si la transcripción ya puede usar la placa, no falta nada.
    try:
        engine = ROOT / 'tools' / 'transcribir' / 'transcribir.py'
        spec = importlib.util.spec_from_file_location('transcribir_install', engine)
        if spec is None or spec.loader is None:
            raise ImportError('transcribir.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        device, _precision = module.detectar_dispositivo()
    except Exception:  # noqa: BLE001  sin faster-whisper, faltan las dependencias: las instala bootstrap.sh
        return _state('gpu', 'missing', f'{card}: faltan las dependencias de Python para probarla.', 'uv')
    if device == 'cuda':
        return _state('gpu', 'ok', f'{card}: la transcripción ya corre por CUDA.', 'none')
    return _state('gpu', 'missing', f'{card}: faltan las librerías de CUDA (más de 1 GB).', 'uv')


def _claude_path() -> str | None:
    found = which('claude')
    if found:
        return found
    candidate = Path.home() / '.local' / 'bin' / f'claude{EXE}'
    return str(candidate) if candidate.is_file() else None


def status_claude() -> dict[str, Any]:
    path = _claude_path()
    if path:
        return _state('claude', 'ok', path, 'none')
    return _state('claude', 'missing', 'No está el comando claude: el panel lo usa para elegir los momentos de '
                                       'los clips. La app de escritorio no lo necesita.', 'official')


STATUS: dict[str, Callable[[], dict[str, Any]]] = {
    'git': status_git, 'ffmpeg': status_ffmpeg, 'node': status_node, 'gh': status_gh,
    'chromium': status_chromium, 'gpu': status_gpu, 'claude': status_claude,
}


# -------------------------------------------------------------------- descargas

def download(url: str, sha256: str, dest_dir: Path = DOWNLOADS_DIR) -> Path:
    """Baja `url` a .tools/downloads/ y la compara con `sha256`. Si no coincide, la borra y frena."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    name = PurePosixPath(url.split('?')[0]).name
    dest = dest_dir / name
    if dest.is_file() and sha256_of(dest) == sha256:
        return dest
    part = dest.with_name(dest.name + '.part')
    part.unlink(missing_ok=True)
    curl = shutil.which('curl')
    if curl:
        # curl usa los certificados del sistema y el proxy de la máquina.
        code, out = run_command([curl, '-fL', '--retry', '2', '-sS', '-A', USER_AGENT, '-o', str(part), url],
                                timeout=1800)
        if code != 0:
            part.unlink(missing_ok=True)
            raise InstallError(f'No se pudo bajar {url}: {_tail(out)}')
    else:
        request = urllib.request.Request(url, headers={'User-Agent': USER_AGENT})
        try:
            with urllib.request.urlopen(request, timeout=60) as response, part.open('wb') as handle:
                shutil.copyfileobj(response, handle, 1024 * 1024)
        except OSError as error:
            part.unlink(missing_ok=True)
            raise InstallError(f'No se pudo bajar {url}: {error}') from error
    actual = sha256_of(part)
    if actual != sha256.lower():
        part.unlink(missing_ok=True)
        raise InstallError(f'{name}: el sha256 no coincide con el publicado (se esperaba {sha256}, llegó {actual}). '
                           'Se borró sin instalar nada.')
    part.replace(dest)
    return dest


def _members(archive: Path) -> list[tuple[str, Any]]:
    if zipfile.is_zipfile(archive):
        with zipfile.ZipFile(archive) as zf:
            return [(info.filename, info) for info in zf.infolist() if not info.is_dir()]
    with tarfile.open(archive, 'r:*') as tf:
        return [(member.name, member) for member in tf.getmembers() if member.isfile()]


def _matches(name: str, pattern: str) -> bool:
    if '/' in pattern:
        return fnmatch.fnmatch(name, pattern)
    return PurePosixPath(name).name == pattern


def _safe_relative(name: str) -> PurePosixPath:
    path = PurePosixPath(name.replace('\\', '/'))
    if path.is_absolute() or '..' in path.parts:
        raise InstallError(f'El archivo trae una ruta insegura: {name}')
    return path


def extract_files(archive: Path, files: dict[str, str], target_root: Path) -> list[Path]:
    """Saca de `archive` cada archivo de `files` (nombre o patrón → destino relativo a target_root)."""
    members = [name for name, _ in _members(archive)]
    placed = []
    for pattern, dest in files.items():
        found = [name for name in members if _matches(name, pattern)]
        if len(found) != 1:
            raise InstallError(f'{archive.name}: esperaba un solo «{pattern}» adentro y encontré {len(found)}.')
        target = target_root / _safe_relative(dest)
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp = target.with_name(target.name + '.new')
        if zipfile.is_zipfile(archive):
            with zipfile.ZipFile(archive) as zf, zf.open(found[0]) as src, tmp.open('wb') as out:
                shutil.copyfileobj(src, out)
        else:
            with tarfile.open(archive, 'r:*') as tf:
                src = tf.extractfile(found[0])
                if src is None:
                    raise InstallError(f'{archive.name}: no pude leer {found[0]}.')
                with src, tmp.open('wb') as out:
                    shutil.copyfileobj(src, out)
        if os.name != 'nt':
            tmp.chmod(0o755)
        tmp.replace(target)
        placed.append(target)
    return placed


def extract_tree(archive: Path, dest: Path) -> Path:
    """Saca todo `archive` en `dest`, sin su carpeta de primer nivel. Reemplaza lo que hubiera en `dest`."""
    staging = dest.with_name(dest.name + '.new')
    shutil.rmtree(staging, ignore_errors=True)
    staging.mkdir(parents=True)
    if zipfile.is_zipfile(archive):
        with zipfile.ZipFile(archive) as zf:
            for info in zf.infolist():
                parts = _safe_relative(info.filename).parts[1:]
                if not parts:
                    continue
                target = staging.joinpath(*parts)
                if info.is_dir():
                    target.mkdir(parents=True, exist_ok=True)
                    continue
                target.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(info) as src, target.open('wb') as out:
                    shutil.copyfileobj(src, out)
                mode = (info.external_attr >> 16) & 0o777
                if mode and os.name != 'nt':
                    target.chmod(mode)
    else:
        with tarfile.open(archive, 'r:*') as tf:
            members = []
            for member in tf.getmembers():
                parts = _safe_relative(member.name).parts[1:]
                if not parts:
                    continue
                member.name = '/'.join(parts)
                if member.islnk():
                    member.linkname = '/'.join(_safe_relative(member.linkname).parts[1:])
                members.append(member)
            if hasattr(tarfile, 'data_filter'):
                tf.extractall(staging, members=members, filter='data')
            else:
                for member in members:
                    if member.issym() and (member.linkname.startswith('/') or
                                           not (staging / member.name).parent.joinpath(member.linkname).resolve()
                                           .is_relative_to(staging.resolve())):
                        raise InstallError(f'{archive.name}: un enlace sale de la carpeta ({member.name}).')
                tf.extractall(staging, members=members)  # noqa: S202  validado arriba
    shutil.rmtree(dest, ignore_errors=True)
    staging.replace(dest)
    return dest


def install_download(component: str) -> list[Path]:
    """Baja, verifica y deja en .tools/ lo que downloads.json dice para esta máquina."""
    placed: list[Path] = []
    archives = []
    for item in downloads_for(component):
        archive = download(item['url'], item['sha256'])
        archives.append(archive)
        if 'files' in item:
            placed += extract_files(archive, item['files'], TOOLS_DIR)
        elif 'tree' in item:
            placed.append(extract_tree(archive, TOOLS_DIR / item['tree']))
        else:
            raise InstallError(f'downloads.json: «{component}» no dice qué sacar del archivo.')
    for archive in archives:
        archive.unlink(missing_ok=True)
    studio_config.use_local_tools()
    return placed


# -------------------------------------------------------------------- instaladores

def install_ffmpeg() -> str:
    install_download('ffmpeg')
    ffmpeg = TOOLS_DIR / 'bin' / f'ffmpeg{EXE}'
    ffprobe = TOOLS_DIR / 'bin' / f'ffprobe{EXE}'
    for binary in (ffmpeg, ffprobe):
        code, out = run_command([str(binary), '-hide_banner', '-version'], timeout=30)
        if code != 0:
            raise InstallError(f'{binary.name} quedó en .tools/bin pero no arranca: {_tail(out)}')
    lacking = missing_filters(str(ffmpeg))
    if lacking:
        raise InstallError(f'El ffmpeg instalado no trae {", ".join(lacking)}: no sirve para los motores.')
    version = manifest()['ffmpeg']['version']
    return f'ffmpeg {version} en .tools/bin, con libass y los filtros que usan los motores'


def install_node() -> str:
    install_download('node')
    node = TOOLS_DIR / 'node' / (f'node{EXE}' if SYSTEM == 'windows' else 'bin/node')
    code, out = run_command([str(node), '--version'], timeout=30)
    if code != 0:
        raise InstallError(f'Node quedó en .tools/node pero no arranca: {_tail(out)}')
    return f'Node {out.strip()} en .tools/node'


def install_gh() -> str:
    install_download('gh')
    gh = TOOLS_DIR / 'bin' / f'gh{EXE}'
    code, out = run_command([str(gh), '--version'], timeout=30)
    if code != 0:
        raise InstallError(f'gh quedó en .tools/bin pero no arranca: {_tail(out)}')
    return out.strip().splitlines()[0] + ' en .tools/bin'


def install_chromium() -> str:
    if importlib.util.find_spec('playwright') is None:
        raise InstallError('Faltan las dependencias de Python: corré primero tools/setup/bootstrap.sh.')
    command = [sys.executable, '-m', 'playwright', 'install', 'chromium']
    code, out = run_command(command, timeout=1800)
    if code != 0:
        raise InstallError(f'Playwright no pudo bajar Chromium: {_tail(out)}')
    return 'Chromium de Playwright, en la carpeta de usuario de Playwright'


def install_gpu() -> str:
    uv = which('uv')
    if not uv:
        raise InstallError('Hace falta uv: corré primero tools/setup/bootstrap.sh.')
    code, out = run_command([uv, 'sync', '--inexact', '--extra', 'gpu'], timeout=3600, cwd=ROOT)
    if code != 0:
        raise InstallError(f'uv no pudo instalar las librerías de CUDA: {_tail(out)}')
    return 'las librerías de CUDA, en .venv'


class NeedsPerson(Exception):
    """Lo que sigue lo tiene que hacer la persona; el mensaje dice qué, en una línea."""


def install_git() -> str:
    if SYSTEM == 'macos':
        run_command(['xcode-select', '--install'], timeout=60)
        raise NeedsPerson('Se abrió una ventana de Apple para instalar las herramientas de desarrollo (traen git): '
                          'tocá «Instalar» y esperá a que termine, unos minutos. Después avisame.')
    if SYSTEM == 'windows' and which('winget'):
        code, out = run_command(['winget', 'install', '--id', 'Git.Git', '-e', '--source', 'winget', '--scope', 'user',
                                 '--silent', '--accept-package-agreements', '--accept-source-agreements',
                                 '--disable-interactivity'], timeout=1800)
        if code != 0:
            raise InstallError(f'winget no pudo instalar Git for Windows: {_tail(out)}')
        raise NeedsPerson('Git quedó instalado. Cerrá la app de Claude del todo y volvé a abrirla en esta carpeta: '
                          'así toma git y la terminal Bash. Después decime «sigamos».')
    raise NeedsPerson('Falta git y en esta máquina lo instalás vos: en Linux, con el gestor de paquetes '
                      '(por ejemplo, sudo apt install git); en Windows sin winget, desde https://git-scm.com.')


def install_claude() -> str:
    if SYSTEM == 'windows':
        script = fetch_official_installer(CLAUDE_INSTALLERS['windows'], 'claude-install.ps1')
        command = ['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(script)]
    else:
        script = fetch_official_installer(CLAUDE_INSTALLERS['posix'], 'claude-install.sh')
        command = ['bash', str(script)]
    code, out = run_command(command, timeout=1800)
    script.unlink(missing_ok=True)
    if code != 0:
        raise InstallError(f'El instalador de Claude Code falló: {_tail(out)}')
    path = _claude_path()
    if not path:
        raise InstallError('El instalador terminó, pero no encuentro el comando claude en ~/.local/bin.')
    return f'Claude Code en {path}'


def fetch_official_installer(url: str, name: str) -> Path:
    """Baja el script del instalador oficial de Anthropic a .tools/downloads/. El script verifica el binario
    contra el sha256 del manifiesto de la versión (ver CLAUDE_INSTALLERS); no se corre con un pipe."""
    DOWNLOADS_DIR.mkdir(parents=True, exist_ok=True)
    dest = DOWNLOADS_DIR / name
    curl = shutil.which('curl')
    if curl:
        code, out = run_command([curl, '-fsSL', '-A', USER_AGENT, '-o', str(dest), url], timeout=120)
        if code != 0:
            raise InstallError(f'No se pudo bajar {url}: {_tail(out)}')
    else:
        request = urllib.request.Request(url, headers={'User-Agent': USER_AGENT})
        with urllib.request.urlopen(request, timeout=60) as response:
            dest.write_bytes(response.read())
    return dest


INSTALLERS: dict[str, Callable[[], str]] = {
    'git': install_git, 'ffmpeg': install_ffmpeg, 'node': install_node, 'gh': install_gh,
    'chromium': install_chromium, 'gpu': install_gpu, 'claude': install_claude,
}


def describe_install(name: str) -> str:
    """Qué haría `run` con un componente, en una línea (para --dry-run y plan)."""
    if name in ('ffmpeg', 'node', 'gh'):
        data = manifest()[name]
        try:
            urls = ', '.join(item['url'] for item in downloads_for(name))
        except InstallError as error:
            return str(error)
        place = '.tools/node' if name == 'node' else '.tools/bin'
        return f'bajar {LABELS[name]} {data["version"]} a {place} desde {urls}, verificando el sha256'
    if name == 'chromium':
        return f'{Path(sys.executable).name} -m playwright install chromium'
    if name == 'gpu':
        return 'uv sync --inexact --extra gpu'
    if name == 'claude':
        url = CLAUDE_INSTALLERS['windows' if SYSTEM == 'windows' else 'posix']
        return f'correr el instalador oficial de Claude Code ({url}), que verifica el binario'
    if name == 'git':
        if SYSTEM == 'macos':
            return 'xcode-select --install (abre la ventana de Apple; la persona toca «Instalar»)'
        if SYSTEM == 'windows':
            return 'winget install --id Git.Git -e --source winget --scope user (sin administrador)'
        return 'lo instala la persona con el gestor de paquetes'
    return name


# ------------------------------------------------------------------------- main

def plan(names: tuple[str, ...]) -> list[dict[str, Any]]:
    items = []
    for name in COMPONENTS:
        if name in names:
            item = STATUS[name]()
            if item['state'] != 'ok':
                item['action'] = describe_install(name)
            items.append(item)
    return items


def run(names: tuple[str, ...], dry_run: bool) -> tuple[int, list[dict[str, Any]]]:
    results = []
    worst = EXIT_OK
    for name in COMPONENTS:
        if name not in names:
            continue
        before = STATUS[name]()
        if before['state'] == 'ok':
            results.append({**before, 'result': 'ya estaba'})
            continue
        if dry_run:
            results.append({**before, 'result': 'simulado', 'action': describe_install(name)})
            continue
        if before['how'] == 'uv' and name == 'chromium':
            results.append({**before, 'result': 'falló', 'detail': before['detail']})
            worst = EXIT_FAILED
            continue
        print(f'Instalando {LABELS[name]}…', flush=True)
        try:
            done = INSTALLERS[name]()
        except NeedsPerson as person:
            results.append({**before, 'result': 'espera a la persona', 'detail': str(person)})
            worst = max(worst, EXIT_PERSON) if worst != EXIT_FAILED else worst
            continue
        except InstallError as error:
            results.append({**before, 'result': 'falló', 'detail': str(error)})
            worst = EXIT_FAILED
            continue
        results.append({**before, 'state': 'ok', 'result': 'instalado', 'detail': done})
    return worst, results


def _parse_only(value: str | None) -> tuple[str, ...]:
    if not value:
        return DEFAULT
    names = tuple(part.strip() for part in value.split(',') if part.strip())
    unknown = [name for name in names if name not in COMPONENTS]
    if unknown:
        raise SystemExit(f'No conozco {", ".join(unknown)}. Se puede pedir: {", ".join(COMPONENTS)}.')
    return names


def _print_plan(items: list[dict[str, Any]]) -> None:
    pending = [item for item in items if item['state'] != 'ok']
    ready = [item for item in items if item['state'] == 'ok']
    if pending:
        print('Falta, y se instala así:')
        for item in pending:
            print(f'  - {item["label"]}: {item["detail"]}')
            print(f'      {item["action"]}')
    else:
        print('No falta nada de lo pedido.')
    if ready:
        print('Ya está: ' + ', '.join(item['label'] for item in ready) + '.')


def _print_results(results: list[dict[str, Any]], code: int) -> None:
    for item in results:
        print(f'[{item["result"]}] {item["label"]}: {item.get("action") or item["detail"]}')
    summary = {EXIT_OK: 'LISTO', EXIT_PERSON: 'ESPERA A LA PERSONA', EXIT_FAILED: 'FALLÓ ALGO'}[code]
    print(f'INSTALACIÓN: {summary}')


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser(description='Instala lo que le falta al estudio, sin contraseña.')
    sub = parser.add_subparsers(dest='command', required=True)
    for name, text in (('plan', 'Qué falta y cómo se instalaría, sin cambiar nada'),
                       ('run', 'Instala lo que falta')):
        command = sub.add_parser(name, help=text)
        command.add_argument('--only', help=f'Componentes separados por coma: {", ".join(COMPONENTS)}')
        command.add_argument('--json', action='store_true')
        if name == 'run':
            command.add_argument('--dry-run', action='store_true', help='Dice qué haría, sin bajar ni instalar nada')
    args = parser.parse_args(argv)
    names = _parse_only(args.only)

    if args.command == 'plan':
        items = plan(names)
        if args.json:
            print(json.dumps({'platform': platform_key(), 'items': items}, ensure_ascii=False, indent=2))
        else:
            _print_plan(items)
        return EXIT_OK

    code, results = run(names, args.dry_run)
    if args.json:
        print(json.dumps({'platform': platform_key(), 'code': code, 'results': results}, ensure_ascii=False,
                         indent=2))
    else:
        _print_results(results, code)
    return code


if __name__ == '__main__':
    sys.exit(main())
