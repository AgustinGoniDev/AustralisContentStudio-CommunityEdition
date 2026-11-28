#!/usr/bin/env python3
"""
Tu repositorio propio: que tu marca y tu trabajo vayan a un repositorio tuyo y
nunca al del estudio, del que se siguen trayendo las actualizaciones.

Los pasos, en orden (los corre la capacidad `arranque`, con el sí de la persona):

    upstream     Si «origin» apunta al repositorio del estudio, lo renombra a
                 «upstream» y le apaga el push. Si la carpeta no es un
                 repositorio (se bajó como ZIP), lo crea y suma «upstream».
    login start  Empieza el login de GitHub por el navegador (gh auth login
                 --web) en segundo plano, imprime el código de un solo uso y
                 abre https://github.com/login/device.
    login wait   Espera a que la persona confirme el código en el navegador.
    crear NOMBRE Crea el repositorio PRIVADO en la cuenta de la persona, lo deja
                 como «origin» y empuja la rama actual.
    push         Empuja la rama actual a «origin». Se niega si «origin» es el
                 repositorio del estudio.

Sin GitHub todo funciona igual, local: solo el paso `upstream` importa.

Uso, desde la raíz del repositorio:
    python tools/setup/github.py estado [--json]
    python tools/setup/github.py upstream [--dry-run]
    python tools/setup/github.py identidad --nombre "Nombre" [--email correo]
    python tools/setup/github.py login start [--no-browser]
    python tools/setup/github.py login wait [--timeout 540]
    python tools/setup/github.py login cancel
    python tools/setup/github.py crear NOMBRE [--dry-run]
    python tools/setup/github.py push [--dry-run]

Códigos de salida: 0 listo; 1 falló; 3 falta algo (git, gh, el login, la
identidad); 4 el login sigue esperando a la persona.

Para las pruebas, STUDIO_GH apunta a otro gh (un .py se corre con este Python).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import studio_config  # noqa: E402  la raíz, y .tools/ al principio del PATH
from background import alive, read_pid, spawn_detached, terminate  # noqa: E402
from opener import open_target  # noqa: E402

ROOT = studio_config.ROOT
TEMPLATE_REPO = 'AgustinGoniDev/AustralisContentStudio-CommunityEdition'
TEMPLATE_URL = f'https://github.com/{TEMPLATE_REPO}.git'
NO_PUSH = 'no-push-al-repositorio-del-estudio'
HOST = 'github.com'
DEVICE_URL = 'https://github.com/login/device'

EXIT_OK, EXIT_FAILED, EXIT_MISSING, EXIT_WAITING = 0, 1, 3, 4

# «! First copy your one-time code: XXXX-XXXX» (gh 2.100) o «! One-time code (XXXX-XXXX) copied to
# clipboard» (gh 2.106, que además lo copia al portapapeles).
CODE_RE = re.compile(r'one-time code\W+([A-Z0-9]{4}-[A-Z0-9]{4})', re.I)
URL_RE = re.compile(r'(https://\S+/login/device)')
NAME_RE = re.compile(r'^[A-Za-z0-9._-]{1,100}$')


class Problem(RuntimeError):
    """Algo que frena el paso; `code` es el código de salida."""

    def __init__(self, message: str, code: int = EXIT_FAILED) -> None:
        super().__init__(message)
        self.code = code


# ---------------------------------------------------------------------- git

def git(root: Path, *args: str, timeout: int = 120, check: bool = True) -> tuple[int, str]:
    env = {**os.environ, 'GIT_TERMINAL_PROMPT': '0'}
    try:
        result = subprocess.run(['git', *args], capture_output=True, text=True, encoding='utf-8', errors='replace',
                                cwd=str(root), timeout=timeout, env=env, stdin=subprocess.DEVNULL)
    except FileNotFoundError as error:
        raise Problem('No está git en esta máquina: /chequeo lo instala.', EXIT_MISSING) from error
    except subprocess.TimeoutExpired as error:
        raise Problem(f'git {" ".join(args)} no terminó en {timeout} s.') from error
    output = ((result.stdout or '') + (result.stderr or '')).strip()
    if check and result.returncode != 0:
        raise Problem(f'git {" ".join(args)} falló: {output.splitlines()[-1] if output else result.returncode}')
    return result.returncode, output


def is_repo(root: Path) -> bool:
    if shutil.which('git') is None:
        return False
    code, out = git(root, 'rev-parse', '--show-toplevel', check=False)
    if code != 0:
        return False
    return Path(out.splitlines()[-1]).resolve() == root.resolve()


def remotes(root: Path) -> dict[str, str]:
    code, out = git(root, 'remote', '-v', check=False)
    found: dict[str, str] = {}
    if code != 0:
        return found
    for line in out.splitlines():
        parts = line.split()
        if len(parts) >= 3 and parts[2] == '(fetch)':
            found[parts[0]] = parts[1]
    return found


def normalize(url: str) -> str:
    """Una URL de git sin protocolo, usuario ni .git, en minúsculas: github.com/dueño/nombre."""
    text = url.strip().lower().replace('\\', '/')
    text = re.sub(r'^git@([^:/]+):', r'\1/', text)
    text = re.sub(r'^[a-z][a-z0-9+.-]*://', '', text)
    text = re.sub(r'^[^@/]+@', '', text)
    text = text.rstrip('/')
    return text[:-4] if text.endswith('.git') else text


def product_name(root: Path = ROOT) -> str | None:
    try:
        text = (root / 'pyproject.toml').read_text(encoding='utf-8')
    except OSError:
        return None
    match = re.search(r'^name\s*=\s*"([^"]+)"', text, re.M)
    return re.sub(r'[^a-z0-9]', '', match.group(1).lower()) if match else None


def is_template(url: str, root: Path = ROOT) -> bool:
    """Si la URL es la del repositorio del estudio: su nombre, o el nombre del proyecto adentro."""
    text = normalize(url)
    if TEMPLATE_REPO.lower() in text:
        return True
    product = product_name(root)
    return bool(product) and product in re.sub(r'[^a-z0-9]', '', text)


def origin_kind(root: Path) -> str:
    """template, own (un repositorio propio), none (sin origin) o norepo."""
    if not is_repo(root):
        return 'norepo'
    found = remotes(root)
    origin = found.get('origin')
    if not origin:
        return 'none'
    upstream = found.get('upstream')
    if upstream and normalize(upstream) != normalize(origin):
        return 'own'  # el estudio ya es upstream: origin es otro, el propio
    return 'template' if is_template(origin, root) else 'own'


def identity(root: Path) -> tuple[str, str]:
    _, name = git(root, 'config', 'user.name', check=False)
    _, email = git(root, 'config', 'user.email', check=False)
    return name.strip(), email.strip()


# ----------------------------------------------------------------------- gh

def gh_command() -> list[str] | None:
    forced = os.environ.get('STUDIO_GH')
    if forced:
        return [sys.executable, forced] if forced.endswith('.py') else [forced]
    found = shutil.which('gh')
    return [found] if found else None


def gh(*args: str, timeout: int = 60, root: Path = ROOT) -> tuple[int, str]:
    command = gh_command()
    if command is None:
        raise Problem('No está la GitHub CLI: `python tools/setup/install.py run --only gh` la deja en .tools/bin.',
                      EXIT_MISSING)
    env = {**os.environ, 'GH_PROMPT_DISABLED': '1', 'GH_NO_UPDATE_NOTIFIER': '1', 'GIT_TERMINAL_PROMPT': '0'}
    try:
        result = subprocess.run([*command, *args], capture_output=True, text=True, encoding='utf-8',
                                errors='replace', cwd=str(root), timeout=timeout, env=env, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired as error:
        raise Problem(f'gh {" ".join(args)} no terminó en {timeout} s.') from error
    return result.returncode, ((result.stdout or '') + (result.stderr or '')).strip()


def logged_in(root: Path = ROOT) -> bool:
    if gh_command() is None:
        return False
    code, _ = gh('auth', 'status', '--hostname', HOST, root=root)
    return code == 0


def github_user(root: Path = ROOT) -> dict[str, Any]:
    code, out = gh('api', 'user', root=root)
    if code != 0:
        raise Problem(f'No pude leer tu usuario de GitHub: {out.splitlines()[-1] if out else code}', EXIT_MISSING)
    start = out.find('{')
    if start < 0:
        return {}
    data, _ = json.JSONDecoder().raw_decode(out[start:])
    return data if isinstance(data, dict) else {}


# -------------------------------------------------------------------- estado

def state(root: Path = ROOT) -> dict[str, Any]:
    has_git = shutil.which('git') is not None
    data: dict[str, Any] = {'git': has_git, 'repo': False, 'remotes': {}, 'origin': 'norepo',
                            'gh': gh_command() is not None, 'logged_in': False, 'identity': ['', '']}
    if has_git and is_repo(root):
        data['repo'] = True
        data['remotes'] = remotes(root)
        data['origin'] = origin_kind(root)
        data['identity'] = list(identity(root))
        _, branch = git(root, 'rev-parse', '--abbrev-ref', 'HEAD', check=False)
        data['branch'] = branch.strip()
        _, dirty = git(root, 'status', '--porcelain', check=False)
        data['pending_changes'] = len([line for line in dirty.splitlines() if line.strip()])
    if data['gh']:
        data['logged_in'] = logged_in(root)
    return data


def print_state(data: dict[str, Any]) -> None:
    if not data['git']:
        print('git: no está. Sin git, el estudio anda igual, pero no guarda versiones de tu marca ni trae '
              'actualizaciones (/chequeo lo instala).')
        return
    if not data['repo']:
        print('repositorio: esta carpeta todavía no es un repositorio de git (se bajó como ZIP). '
              '`github.py upstream` lo crea.')
    else:
        listing = ', '.join(f'{name} → {url}' for name, url in data['remotes'].items()) or 'sin remotos'
        print(f'remotos: {listing}')
        labels = {
            'template': 'origin es el repositorio del estudio: un push mandaría tu trabajo ahí. `github.py upstream` '
                        'lo renombra.',
            'own': 'origin es tu repositorio.',
            'none': 'sin origin: tu trabajo queda en esta computadora hasta que crees tu repositorio.',
        }
        print(f'origin: {labels.get(data["origin"], data["origin"])}')
        name, email = data['identity']
        print(f'firma de los cambios: {name} <{email}>' if name and email else
              'firma de los cambios: sin configurar (`github.py identidad`, o se toma de GitHub al crear el repositorio)')
        print(f'rama: {data.get("branch", "")}; cambios sin guardar: {data.get("pending_changes", 0)}')
    if not data['gh']:
        print('GitHub CLI: no está (solo hace falta para crear tu repositorio).')
    else:
        print(f'GitHub: {"conectado" if data["logged_in"] else "sin conectar"}')


# ------------------------------------------------------------------ upstream

def has_commits(root: Path) -> bool:
    return git(root, 'rev-parse', '--verify', '--quiet', 'HEAD', check=False)[0] == 0


def ensure_upstream(root: Path = ROOT, dry_run: bool = False) -> list[str]:
    """Deja el repositorio del estudio como «upstream», sin push. Devuelve lo que hizo (o haría)."""
    if shutil.which('git') is None:
        raise Problem('No está git en esta máquina: /chequeo lo instala.', EXIT_MISSING)
    done: list[str] = []
    if not is_repo(root):
        done += init_from_copy(root, dry_run)
        if dry_run:
            return done
    if not has_commits(root):
        return done + finish_copy(root)
    found = remotes(root)
    origin, upstream = found.get('origin'), found.get('upstream')
    if origin and is_template(origin, root) and (not upstream or normalize(upstream) == normalize(origin)):
        if upstream:
            done.append('git remote remove origin  (upstream ya apunta al mismo repositorio)')
            if not dry_run:
                git(root, 'remote', 'remove', 'origin')
        else:
            done.append('git remote rename origin upstream')
            if not dry_run:
                git(root, 'remote', 'rename', 'origin', 'upstream')
        upstream = upstream or origin
    if upstream and is_template(upstream, root):
        code, pushurl = git(root, 'config', '--get', 'remote.upstream.pushurl', check=False)
        if pushurl.strip() != NO_PUSH:
            done.append(f'git config remote.upstream.pushurl {NO_PUSH}  (un push a upstream falla)')
            if not dry_run:
                git(root, 'config', 'remote.upstream.pushurl', NO_PUSH)
    return done


def init_from_copy(root: Path, dry_run: bool) -> list[str]:
    """Una copia bajada como ZIP: crea el repositorio con el del estudio como «upstream», sin push."""
    steps = ['git init', f'git remote add upstream {TEMPLATE_URL}', f'git config remote.upstream.pushurl {NO_PUSH}']
    if dry_run:
        version = (root / 'VERSION').read_text(encoding='utf-8').strip() if (root / 'VERSION').is_file() else ''
        return steps + [f'git fetch upstream --tags y, si la copia es igual a v{version}, git reset v{version}; '
                        'si no, un primer commit con todo']
    git(root, 'init', '--quiet')
    git(root, 'symbolic-ref', 'HEAD', 'refs/heads/main')
    git(root, 'remote', 'add', 'upstream', TEMPLATE_URL)
    git(root, 'config', 'remote.upstream.pushurl', NO_PUSH)
    return steps


def finish_copy(root: Path) -> list[str]:
    """Un repositorio recién creado de una copia, sin commits: lo engancha con la historia del estudio
    si la copia es igual a su versión (VERSION) y, si no, hace un primer commit con todo."""
    steps: list[str] = []
    version = (root / 'VERSION').read_text(encoding='utf-8').strip() if (root / 'VERSION').is_file() else ''
    if version and 'upstream' in remotes(root):
        code, _ = git(root, 'fetch', 'upstream', '--tags', timeout=300, check=False)
        tag = f'v{version}'
        if code == 0 and git(root, 'rev-parse', '--verify', '--quiet', f'refs/tags/{tag}', check=False)[0] == 0:
            # La rama pasa a la versión de la copia sin tocar los archivos; si algo fuera de lo de la
            # persona (brand/, config.json) difiere, la copia es de otra versión y se deshace.
            git(root, 'reset', '--quiet', tag)
            same, _ = git(root, 'diff', '--quiet', '--', '.', ':(exclude)brand', ':(exclude)config.json', check=False)
            if same == 0:
                steps.append(f'git reset {tag}  (la copia es igual a esa versión: comparte la historia del estudio)')
                return steps
            git(root, 'update-ref', '-d', 'HEAD')
            git(root, 'read-tree', '--empty')
    name, email = identity(root)
    if not name or not email:
        raise Problem('El repositorio quedó creado, pero falta con qué nombre firmar el primer commit: '
                      '`github.py identidad --nombre "..."` y volvé a correr `github.py upstream`.', EXIT_MISSING)
    git(root, 'add', '-A')
    git(root, 'commit', '--quiet', '-m', 'chore: start from the content studio template')
    steps.append('primer commit con la copia entera (no se pudo enganchar con la historia del estudio: la primera '
                 'actualización pide git merge --allow-unrelated-histories)')
    return steps


# -------------------------------------------------------------------- login

def _login_dir(root: Path) -> Path:
    folder = root / 'workspace' / '.github'
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def login_start(root: Path = ROOT, open_browser: bool = True, wait_for_code: float = 30.0) -> dict[str, Any]:
    """Lanza `gh auth login --web` desprendido y devuelve el código de un solo uso y la página."""
    command = gh_command()
    if command is None:
        raise Problem('No está la GitHub CLI: `python tools/setup/install.py run --only gh` la deja en .tools/bin.',
                      EXIT_MISSING)
    if logged_in(root):
        user = github_user(root).get('login', '')
        return {'already': True, 'user': user}
    folder = _login_dir(root)
    log = folder / 'login.log'
    pid_file = folder / 'login.pid'
    old = read_pid(pid_file)
    if old is not None and alive(old):
        terminate(old)
    # Sin terminal, gh no espera un Enter: imprime el código y la página, y consulta a GitHub
    # hasta que la persona confirma en el navegador (o vence el código, a los quince minutos).
    args = [*command, 'auth', 'login', '--web', '--hostname', HOST, '--git-protocol', 'https', '--skip-ssh-key']
    env = {**os.environ, 'GH_PROMPT_DISABLED': '1', 'GH_NO_UPDATE_NOTIFIER': '1'}
    pid = spawn_detached(args, log, root, env)
    pid_file.write_text(str(pid), encoding='utf-8')
    deadline = time.monotonic() + wait_for_code
    code = page = None
    while time.monotonic() < deadline:
        text = log.read_text(encoding='utf-8', errors='replace')
        code_match, url_match = CODE_RE.search(text), URL_RE.search(text)
        if code_match:
            code = code_match.group(1)
            page = url_match.group(1) if url_match else DEVICE_URL
            break
        if not alive(pid):
            raise Problem(f'gh terminó sin dar un código: {text.strip()[-300:] or "sin mensaje"}')
        time.sleep(0.3)
    if not code:
        terminate(pid)
        raise Problem('gh no mostró el código en 30 segundos. Revisá la conexión a internet y volvé a empezar.')
    if open_browser and page:
        _open(page)
    copied = 'copied to clipboard' in text.lower()
    return {'already': False, 'code': code, 'url': page, 'pid': pid, 'copied': copied}


def _open(url: str) -> None:
    try:
        open_target(url)
    except OSError:
        pass


def login_wait(root: Path = ROOT, timeout: float = 540.0, interval: float = 3.0) -> dict[str, Any]:
    folder = _login_dir(root)
    pid_file, log = folder / 'login.pid', folder / 'login.log'
    pid = read_pid(pid_file)
    deadline = time.monotonic() + timeout
    while True:
        if logged_in(root):
            pid_file.unlink(missing_ok=True)
            user = github_user(root)
            return {'user': user.get('login', ''), 'name': user.get('name') or ''}
        if pid is not None and not alive(pid):
            # gh terminó: si no quedó el login, el código venció o la persona lo canceló.
            if logged_in(root):
                continue
            text = log.read_text(encoding='utf-8', errors='replace').strip() if log.is_file() else ''
            pid_file.unlink(missing_ok=True)
            raise Problem('El login de GitHub terminó sin conectarse (el código vence a los quince minutos, o se '
                          f'canceló en el navegador). Hay que empezar de nuevo. {text[-200:]}')
        if time.monotonic() >= deadline:
            raise Problem('Todavía esperando a que confirmes el código en el navegador.', EXIT_WAITING)
        time.sleep(interval)


def login_cancel(root: Path = ROOT) -> bool:
    pid_file = _login_dir(root) / 'login.pid'
    if not pid_file.is_file():
        return False
    pid = read_pid(pid_file)
    if pid is not None and alive(pid):
        terminate(pid)
    pid_file.unlink(missing_ok=True)
    return True


# ----------------------------------------------------------------- identidad

def set_identity(root: Path, name: str, email: str | None) -> tuple[str, str]:
    if not email:
        email = 'estudio@localhost'
    git(root, 'config', 'user.name', name)
    git(root, 'config', 'user.email', email)
    return name, email


def identity_from_github(root: Path) -> tuple[str, str]:
    """El nombre de la cuenta y su correo privado de GitHub (id+usuario@users.noreply.github.com)."""
    user = github_user(root)
    login = str(user.get('login') or '')
    if not login:
        raise Problem('GitHub no devolvió el usuario.', EXIT_MISSING)
    name = str(user.get('name') or login)
    email = f'{user.get("id")}+{login}@users.noreply.github.com' if user.get('id') else f'{login}@users.noreply.github.com'
    return name, email


# -------------------------------------------------------------- crear y push

def credential_helper(root: Path) -> str:
    """Hace que git pida la clave de GitHub a gh, solo en este repositorio (no toca la configuración global)."""
    command = gh_command()
    if command is None:
        raise Problem('No está la GitHub CLI.', EXIT_MISSING)
    quoted = ' '.join(f'"{Path(part).as_posix()}"' for part in command)
    helper = f'!{quoted} auth git-credential'
    key = f'credential.https://{HOST}.helper'
    git(root, 'config', '--local', '--replace-all', key, '')
    git(root, 'config', '--local', '--add', key, helper)
    return helper


def create_repository(root: Path, name: str, dry_run: bool = False) -> list[str]:
    if not NAME_RE.match(name):
        raise Problem('El nombre solo puede tener letras sin tilde, números, guiones, puntos y guiones bajos.')
    if shutil.which('git') is None:
        raise Problem('No está git en esta máquina: /chequeo lo instala.', EXIT_MISSING)
    steps = ensure_upstream(root, dry_run)
    kind = origin_kind(root) if not dry_run else 'none'
    if kind == 'own':
        raise Problem(f'Ya tenés un origin propio ({remotes(root).get("origin")}): no creo otro. Para subir lo '
                      'último, `github.py push`.')
    plan = [
        f'gh repo create {name} --private --source . --remote origin',
        f'git config --local credential.https://{HOST}.helper "!gh auth git-credential"',
        'git config user.name / user.email desde tu cuenta de GitHub, si no hay firma',
        'git push -u origin HEAD',
    ]
    if dry_run:
        return steps + plan
    if not logged_in(root):
        raise Problem('GitHub no está conectado: primero `github.py login start` y `login wait`.', EXIT_MISSING)
    login = github_user(root).get('login', '')
    exists, _ = gh('repo', 'view', f'{login}/{name}', '--json', 'name', root=root)
    if exists == 0:
        raise Problem(f'Ya existe {login}/{name} en tu cuenta. Elegí otro nombre.')
    code, out = gh('repo', 'create', name, '--private', '--source', '.', '--remote', 'origin',
                   '--description', 'Mi estudio de contenido', timeout=120, root=root)
    if code != 0:
        raise Problem(f'GitHub no creó el repositorio: {out.splitlines()[-1] if out else code}')
    steps.append(f'gh repo create {name} --private  →  {out.splitlines()[-1] if out else ""}')
    steps.append('credenciales de git: ' + credential_helper(root))
    if not all(identity(root)):
        steps.append('firma: ' + ' '.join(set_identity(root, *identity_from_github(root))))
    steps += push(root)
    return steps


def push(root: Path = ROOT, dry_run: bool = False) -> list[str]:
    found = remotes(root)
    origin = found.get('origin')
    if not origin:
        raise Problem('No hay origin: tu trabajo queda en esta computadora. Para subirlo, primero `github.py crear`.',
                      EXIT_MISSING)
    upstream = found.get('upstream')
    if is_template(origin, root) and not (upstream and normalize(upstream) != normalize(origin)):
        raise Problem('origin es el repositorio del estudio: no empujo ahí. Corré `github.py upstream`.')
    if dry_run:
        return [f'git push -u origin HEAD  ({origin})']
    git(root, 'push', '-u', 'origin', 'HEAD', timeout=900)
    return [f'git push -u origin HEAD  →  {origin}']


# --------------------------------------------------------------------- main

def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser(description='Tu repositorio propio en GitHub, y el del estudio como upstream.')
    sub = parser.add_subparsers(dest='command', required=True)
    st = sub.add_parser('estado', help='Remotos, firma y conexión con GitHub')
    st.add_argument('--json', action='store_true')
    up = sub.add_parser('upstream', help='origin del estudio → upstream (o crea el repositorio de una copia ZIP)')
    up.add_argument('--dry-run', action='store_true')
    ident = sub.add_parser('identidad', help='Con qué nombre se firman los cambios, en este repositorio')
    ident.add_argument('--nombre', required=True)
    ident.add_argument('--email')
    lg = sub.add_parser('login', help='El login de GitHub por el navegador')
    lg.add_argument('accion', choices=['start', 'wait', 'cancel'])
    lg.add_argument('--no-browser', action='store_true', help='No abre el navegador (solo imprime la página)')
    lg.add_argument('--timeout', type=float, default=540.0, help='Segundos de espera de `wait` (por defecto 540)')
    cr = sub.add_parser('crear', help='Crea tu repositorio privado, lo deja como origin y empuja')
    cr.add_argument('nombre')
    cr.add_argument('--dry-run', action='store_true')
    ps = sub.add_parser('push', help='Empuja la rama actual a tu origin')
    ps.add_argument('--dry-run', action='store_true')
    args = parser.parse_args(argv)

    try:
        if args.command == 'estado':
            data = state()
            if args.json:
                print(json.dumps(data, ensure_ascii=False, indent=2))
            else:
                print_state(data)
            return EXIT_OK
        if args.command == 'upstream':
            done = ensure_upstream(ROOT, args.dry_run)
            prefix = '[simulado] ' if args.dry_run else ''
            for line in done:
                print(prefix + line)
            if not done:
                print('Nada que cambiar: origin no es el repositorio del estudio.')
            return EXIT_OK
        if args.command == 'identidad':
            name, email = set_identity(ROOT, args.nombre, args.email)
            print(f'Los cambios de este repositorio se firman como {name} <{email}>.')
            return EXIT_OK
        if args.command == 'login':
            if args.accion == 'start':
                result = login_start(ROOT, open_browser=not args.no_browser)
                if result['already']:
                    print(f'GitHub ya está conectado como {result["user"]}.')
                else:
                    copied = ' (ya está copiado en el portapapeles)' if result.get('copied') else ''
                    print(f'CÓDIGO: {result["code"]}{copied}')
                    print(f'PÁGINA: {result["url"]}')
                    print('Pegá el código en esa página y autorizá «GitHub CLI». Después: github.py login wait')
                return EXIT_OK
            if args.accion == 'wait':
                result = login_wait(ROOT, timeout=args.timeout)
                print(f'GitHub conectado como {result["user"]}.')
                return EXIT_OK
            print('Login cancelado.' if login_cancel(ROOT) else 'No había un login en curso.')
            return EXIT_OK
        if args.command == 'crear':
            steps = create_repository(ROOT, args.nombre, args.dry_run)
        else:
            steps = push(ROOT, args.dry_run)
        prefix = '[simulado] ' if getattr(args, 'dry_run', False) else ''
        for line in steps:
            print(prefix + line)
        return EXIT_OK
    except Problem as problem:
        print(str(problem))
        return problem.code


if __name__ == '__main__':
    sys.exit(main())
