"""Pruebas del instalador sin contraseña: el manifiesto, las descargas verificadas y la extracción."""

import io
import json
import os
import re
import sys
import tarfile
import zipfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import install  # noqa: E402

PLATFORMS = {'macos-arm64', 'macos-x64', 'windows-x64', 'windows-arm64', 'linux-x64', 'linux-arm64'}


def test_manifest_covers_every_platform_with_pinned_https_and_sha256():
    data = install.manifest()
    for component in ('uv', 'ffmpeg', 'node', 'gh'):
        assert re.match(r'^\d+\.\d+', data[component]['version'])
        assert set(data[component]['platforms']) == PLATFORMS, component
        for key, items in data[component]['platforms'].items():
            for item in items:
                assert item['url'].startswith('https://'), (component, key)
                assert data[component]['version'] in item['url'], (component, key, 'la url fija la versión')
                assert re.fullmatch(r'[0-9a-f]{64}', item['sha256']), (component, key)
                assert ('files' in item) != ('tree' in item), (component, key)


def test_bootstrap_pins_the_same_uv_as_the_manifest():
    text = (Path(install.HERE) / 'bootstrap.sh').read_text(encoding='utf-8')
    version = re.search(r'^UV_VERSION=(\S+)$', text, re.M).group(1)
    uv = install.manifest()['uv']
    assert version == uv['version']
    found = re.findall(r'^\s+(\w+-\w+)\) asset=(\S+?); sha=([0-9a-f]{64})', text, re.M)
    pinned = {key: (asset, sha) for key, asset, sha in found}
    assert set(pinned) == PLATFORMS
    for key, (asset, sha) in pinned.items():
        item = uv['platforms'][key][0]
        assert item['url'].endswith('/' + asset), key
        assert item['sha256'] == sha, key


def test_platform_key(monkeypatch):
    monkeypatch.setattr(install, 'SYSTEM', 'macos')
    monkeypatch.setattr(install.platform, 'machine', lambda: 'arm64')
    assert install.platform_key() == 'macos-arm64'
    monkeypatch.setattr(install, 'SYSTEM', 'windows')
    monkeypatch.setenv('PROCESSOR_ARCHITECTURE', 'AMD64')
    monkeypatch.delenv('PROCESSOR_ARCHITEW6432', raising=False)
    assert install.platform_key() == 'windows-x64'
    monkeypatch.setattr(install, 'SYSTEM', 'linux')
    monkeypatch.setattr(install.platform, 'machine', lambda: 'aarch64')
    assert install.platform_key() == 'linux-arm64'


def test_download_rejects_a_file_whose_sha256_does_not_match(tmp_path):
    source = tmp_path / 'origen' / 'herramienta.zip'
    source.parent.mkdir()
    source.write_bytes(b'contenido de prueba')
    good = install.sha256_of(source)
    downloads = tmp_path / 'bajadas'
    with pytest.raises(install.InstallError, match='sha256 no coincide'):
        install.download(source.as_uri(), '0' * 64, downloads)
    assert not any(downloads.iterdir()), 'una descarga rechazada no deja nada'
    path = install.download(source.as_uri(), good, downloads)
    assert path.read_bytes() == b'contenido de prueba'


def _zip(path, members):
    with zipfile.ZipFile(path, 'w') as zf:
        for name, data in members.items():
            zf.writestr(name, data)
    return path


def test_extract_files_by_name_and_reject_ambiguous_or_unsafe(tmp_path):
    archive = _zip(tmp_path / 'a.zip', {'ffmpeg-9/bin/ffmpeg.exe': b'ff', 'ffmpeg-9/bin/ffprobe.exe': b'fp',
                                        'ffmpeg-9/doc/readme.txt': b'r'})
    target = tmp_path / 'tools'
    placed = install.extract_files(archive, {'ffmpeg.exe': 'bin/ffmpeg.exe', 'ffprobe.exe': 'bin/ffprobe.exe'}, target)
    assert [p.read_bytes() for p in placed] == [b'ff', b'fp']
    if os.name != 'nt':
        assert os.access(placed[0], os.X_OK)
    twice = _zip(tmp_path / 'b.zip', {'x/uv': b'1', 'y/uv': b'2'})
    with pytest.raises(install.InstallError, match='un solo'):
        install.extract_files(twice, {'uv': 'bin/uv'}, target)
    with pytest.raises(install.InstallError, match='insegura'):
        install.extract_files(archive, {'ffmpeg.exe': '../afuera.exe'}, target)


def test_extract_tree_strips_the_top_folder_and_replaces_the_old_one(tmp_path):
    archive = tmp_path / 'node.tar.gz'
    with tarfile.open(archive, 'w:gz') as tf:
        for name, data in (('node-v1/bin/node', b'#!node'), ('node-v1/lib/node_modules/npm/bin/npm-cli.js', b'js')):
            info = tarfile.TarInfo(name)
            info.size = len(data)
            info.mode = 0o755
            tf.addfile(info, io.BytesIO(data))
        if os.name != 'nt':
            link = tarfile.TarInfo('node-v1/bin/npm')
            link.type = tarfile.SYMTYPE
            link.linkname = '../lib/node_modules/npm/bin/npm-cli.js'
            tf.addfile(link)
    dest = tmp_path / 'tools' / 'node'
    dest.mkdir(parents=True)
    (dest / 'viejo.txt').write_text('de antes', encoding='utf-8')
    install.extract_tree(archive, dest)
    assert (dest / 'bin' / 'node').read_bytes() == b'#!node'
    assert not (dest / 'viejo.txt').exists()
    if os.name != 'nt':
        assert (dest / 'bin' / 'npm').resolve().read_bytes() == b'js'


def test_missing_filters_are_the_ones_check_requires(monkeypatch):
    required = install.required_filters()
    assert 'ass' in required and 'loudnorm' in required
    monkeypatch.setattr(install, 'ffmpeg_filters', lambda _ffmpeg: set(required) - {'ass'})
    assert install.missing_filters('ffmpeg') == ['ass']


def test_status_ffmpeg_without_ffmpeg_is_missing(monkeypatch):
    monkeypatch.setattr(install, 'which', lambda _name: None)
    item = install.status_ffmpeg()
    assert item['state'] == 'missing' and item['how'] == 'local'


def test_dry_run_downloads_nothing(monkeypatch):
    monkeypatch.setitem(install.STATUS, 'ffmpeg',
                        lambda: install._state('ffmpeg', 'missing', 'No está ffmpeg.', 'local'))

    def boom(*_args, **_kwargs):
        raise AssertionError('el ensayo no baja nada')

    monkeypatch.setattr(install, 'download', boom)
    code, results = install.run(('ffmpeg',), dry_run=True)
    assert code == install.EXIT_OK
    assert results[0]['result'] == 'simulado'
    assert 'sha256' in results[0]['action']


def test_plan_json_lists_the_platform(capsys, monkeypatch):
    monkeypatch.setitem(install.STATUS, 'node', lambda: install._state('node', 'ok', 'Node v24', 'none'))
    assert install.main(['plan', '--only', 'node', '--json']) == 0
    data = json.loads(capsys.readouterr().out)
    assert data['platform'] == install.platform_key()
    assert data['items'][0]['state'] == 'ok'
