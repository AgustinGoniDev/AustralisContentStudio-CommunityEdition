"""Pruebas del repositorio propio: upstream, el login por el navegador y crear el repositorio, con un gh falso."""

import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import github  # noqa: E402

FAKE_GH = Path(__file__).resolve().parent / 'testdata' / 'fake_gh.py'
TEMPLATE = f'https://github.com/{github.TEMPLATE_REPO}.git'


@pytest.fixture(autouse=True)
def isolated_git(tmp_path_factory, monkeypatch):
    """Ninguna prueba lee la configuración de git de la máquina (nombre, credenciales)."""
    empty = tmp_path_factory.mktemp('gitconfig') / 'global'
    empty.write_text('', encoding='utf-8')
    monkeypatch.setenv('GIT_CONFIG_GLOBAL', str(empty))
    monkeypatch.setenv('GIT_CONFIG_NOSYSTEM', '1')
    monkeypatch.delenv('GH_TOKEN', raising=False)
    monkeypatch.delenv('GITHUB_TOKEN', raising=False)


def run(root, *args):
    return subprocess.run(['git', *args], cwd=root, check=True, capture_output=True, text=True).stdout.strip()


def make_repo(root: Path, origin: str | None = TEMPLATE) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    (root / 'pyproject.toml').write_text('[project]\nname = "australis-content-studio"\n', encoding='utf-8')
    (root / 'VERSION').write_text('9.9.9\n', encoding='utf-8')
    (root / 'tools').mkdir(exist_ok=True)
    (root / 'tools' / 'motor.py').write_text('print("motor")\n', encoding='utf-8')
    run(root, 'init', '--quiet')
    run(root, 'symbolic-ref', 'HEAD', 'refs/heads/main')
    run(root, 'add', '-A')
    run(root, '-c', 'user.name=Estudio', '-c', 'user.email=estudio@example.com', 'commit', '--quiet', '-m', 'inicio')
    if origin:
        run(root, 'remote', 'add', 'origin', origin)
    return root


def test_normalize_and_template_detection(tmp_path):
    make_repo(tmp_path / 'r', origin=None)
    root = tmp_path / 'r'
    assert github.normalize('git@github.com:Dueño/Repo.git') == 'github.com/dueño/repo'
    assert github.normalize('https://user@github.com/a/b.git/') == 'github.com/a/b'
    assert github.is_template(TEMPLATE, root)
    assert github.is_template('git@github.com:AgustinGoniDev/AustralisContentStudio-CommunityEdition.git', root)
    assert github.is_template('C:\\copias\\AustralisContentStudio-CommunityEdition', root), 'un clon local también'
    assert not github.is_template('https://github.com/maria/mi-estudio.git', root)


def test_upstream_renames_the_template_origin_and_disables_its_push(tmp_path):
    root = make_repo(tmp_path / 'r')
    assert github.origin_kind(root) == 'template'
    done = github.ensure_upstream(root)
    assert any('rename origin upstream' in line for line in done)
    assert github.remotes(root) == {'upstream': TEMPLATE}
    assert run(root, 'config', '--get', 'remote.upstream.pushurl') == github.NO_PUSH
    assert github.origin_kind(root) == 'none'
    assert github.ensure_upstream(root) == [], 'correrlo otra vez no cambia nada'
    with pytest.raises(github.Problem, match='No hay origin'):
        github.push(root)


def test_upstream_dry_run_changes_nothing(tmp_path):
    root = make_repo(tmp_path / 'r')
    done = github.ensure_upstream(root, dry_run=True)
    assert done and github.remotes(root) == {'origin': TEMPLATE}


def test_an_own_origin_is_left_alone(tmp_path):
    root = make_repo(tmp_path / 'r', origin='https://github.com/maria/mi-estudio.git')
    assert github.origin_kind(root) == 'own'
    assert github.ensure_upstream(root) == []
    assert github.remotes(root) == {'origin': 'https://github.com/maria/mi-estudio.git'}


def test_push_refuses_the_template(tmp_path):
    root = make_repo(tmp_path / 'r')
    with pytest.raises(github.Problem, match='repositorio del estudio'):
        github.push(root)


def test_the_one_time_code_is_read_in_both_gh_formats():
    old = '! First copy your one-time code: FB71-1F07\nOpen this URL to continue in your web browser: x'
    new = '! One-time code (EA7E-3948) copied to clipboard\nOpen this URL to continue in your web browser: x'
    assert github.CODE_RE.search(old).group(1) == 'FB71-1F07'
    assert github.CODE_RE.search(new).group(1) == 'EA7E-3948'


def test_login_by_browser_in_the_background(tmp_path, monkeypatch):
    root = make_repo(tmp_path / 'r')
    state = tmp_path / 'gh-state'
    monkeypatch.setenv('STUDIO_GH', str(FAKE_GH))
    monkeypatch.setenv('FAKE_GH_STATE', str(state))
    started = github.login_start(root, open_browser=False)
    assert started['code'] == 'ABCD-1234'
    assert started['url'] == 'https://github.com/login/device'
    with pytest.raises(github.Problem) as waiting:
        github.login_wait(root, timeout=1, interval=0.2)
    assert waiting.value.code == github.EXIT_WAITING
    (state / 'authorize').write_text('sí', encoding='utf-8')
    result = github.login_wait(root, timeout=30, interval=0.2)
    assert result['user'] == 'persona-de-prueba'
    assert github.login_start(root, open_browser=False)['already'] is True


def test_create_the_private_repository_and_push(tmp_path, monkeypatch):
    root = make_repo(tmp_path / 'r')
    state = tmp_path / 'gh-state'
    state.mkdir()
    (state / 'logged').write_text('ok', encoding='utf-8')
    monkeypatch.setenv('STUDIO_GH', str(FAKE_GH))
    monkeypatch.setenv('FAKE_GH_STATE', str(state))

    planned = github.create_repository(root, 'mi-estudio', dry_run=True)
    assert any('--private' in line for line in planned)
    assert github.remotes(root) == {'origin': TEMPLATE}, 'el ensayo no cambia nada'

    steps = github.create_repository(root, 'mi-estudio')
    remotes = github.remotes(root)
    assert remotes['upstream'] == TEMPLATE
    bare = state / 'remotes' / 'mi-estudio.git'
    assert Path(remotes['origin']).resolve() == bare.resolve()
    assert run(bare, 'rev-parse', 'main') == run(root, 'rev-parse', 'HEAD'), 'la rama llegó al repositorio nuevo'
    assert github.identity(root) == ('Persona de Prueba', '4242+persona-de-prueba@users.noreply.github.com')
    helpers = subprocess.run(['git', 'config', '--local', '--get-all', 'credential.https://github.com.helper'],
                             cwd=root, check=True, capture_output=True, text=True).stdout.splitlines()
    assert helpers[0] == '', 'el valor vacío descarta los ayudantes de la máquina para github.com'
    assert helpers[1].startswith('!') and helpers[1].endswith('auth git-credential')
    assert any('git push' in line for line in steps)
    with pytest.raises(github.Problem, match='Ya tenés un origin propio'):
        github.create_repository(root, 'otro')
    assert github.push(root)[0].startswith('git push')


def test_a_zip_copy_becomes_a_repository_with_the_template_history(tmp_path, monkeypatch):
    template = make_repo(tmp_path / 'plantilla', origin=None)
    run(template, 'tag', 'v9.9.9')
    bare = tmp_path / 'plantilla.git'
    subprocess.run(['git', 'clone', '--bare', '--quiet', str(template), str(bare)], check=True)
    monkeypatch.setattr(github, 'TEMPLATE_URL', bare.as_posix())

    copy = tmp_path / 'copia'
    copy.mkdir()
    for name in ('pyproject.toml', 'VERSION'):
        (copy / name).write_bytes((template / name).read_bytes())
    (copy / 'tools').mkdir()
    (copy / 'tools' / 'motor.py').write_bytes((template / 'tools' / 'motor.py').read_bytes())
    (copy / 'brand').mkdir()
    (copy / 'brand' / 'perfil.md').write_text('lo mío\n', encoding='utf-8')
    assert github.origin_kind(copy) == 'norepo'
    steps = github.ensure_upstream(copy)
    assert any('git reset v9.9.9' in line for line in steps)
    assert run(copy, 'rev-parse', 'HEAD') == run(template, 'rev-parse', 'v9.9.9')
    assert github.remotes(copy) == {'upstream': bare.as_posix()}
    assert 'brand/' in run(copy, 'status', '--porcelain'), 'lo de la persona queda como cambio propio'


def test_a_zip_copy_of_another_version_starts_its_own_history(tmp_path, monkeypatch):
    template = make_repo(tmp_path / 'plantilla', origin=None)
    run(template, 'tag', 'v9.9.9')
    monkeypatch.setattr(github, 'TEMPLATE_URL', template.as_posix())
    copy = tmp_path / 'copia'
    copy.mkdir()
    (copy / 'pyproject.toml').write_bytes((template / 'pyproject.toml').read_bytes())
    (copy / 'VERSION').write_text('9.9.9\n', encoding='utf-8')
    (copy / 'tools').mkdir()
    (copy / 'tools' / 'motor.py').write_text('print("otra versión")\n', encoding='utf-8')
    with pytest.raises(github.Problem) as missing:
        github.ensure_upstream(copy)
    assert missing.value.code == github.EXIT_MISSING, 'sin firma no hay primer commit'
    github.set_identity(copy, 'Persona', None)
    steps = github.ensure_upstream(copy)
    assert any('primer commit' in line for line in steps)
    assert run(copy, 'log', '--format=%s') == 'chore: start from the content studio template'
