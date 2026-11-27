"""Pruebas del tema visual: el tema de partida sale exacto y otra paleta cambia los tonos."""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import studio_config  # noqa: E402


def _with_brand(data):
    studio_config._brand_cache = studio_config._merge(studio_config.BRAND_DEFAULTS, data)


def teardown_function(_function=None):
    studio_config._brand_cache = None


def test_starting_theme_keeps_every_literal():
    _with_brand({})
    tokens = studio_config.theme_tokens()
    for name, (literal, *_rest) in studio_config.DERIVED_COLORS.items():
        assert tokens[f'--{name}'] == literal
    assert tokens['--accent'] == '#00C4A0'
    assert tokens['--accent-rgb'] == '0, 196, 160'
    assert tokens['--f-titles'] == '"Montserrat"'
    assert studio_config.font_links() and 'Montserrat' in studio_config.font_links()[0]
    assert studio_config.font_faces_css() == ''


def test_another_accent_moves_its_tones_only():
    _with_brand({'colors': {'accent': '#FF5A36'}})
    tokens = studio_config.theme_tokens()
    assert tokens['--accent'] == '#FF5A36'
    assert tokens['--accent-light'] != '#7CF5DC'
    assert tokens['--deep-tint'] != '#12302C'
    assert tokens['--danger-light'] == '#FFD9D9'
    assert tokens['--deep'] == '#0C1618'


def test_font_file_is_embedded_and_drops_the_link(tmp_path=None):
    font = studio_config.ROOT / 'tools' / 'clips' / 'assets' / 'Montserrat-ExtraBold.ttf'
    _with_brand({'fonts': {'titles': 'Marca', 'files': {'Marca': str(font)}}})
    css = studio_config.font_faces_css()
    assert 'font-family:"Marca"' in css and 'base64,' in css
    assert studio_config.theme_tokens()['--f-titles'] == '"Marca"'
    assert studio_config.font_problems() == []


def test_unknown_family_without_file_is_a_problem():
    _with_brand({'fonts': {'body': 'Fuente Inventada'}})
    assert any('Fuente Inventada' in p for p in studio_config.font_problems())


def test_head_has_the_markers():
    _with_brand({})
    head = studio_config.theme_head()
    assert head.startswith(studio_config.THEME_START) and head.endswith(studio_config.THEME_END)


if __name__ == '__main__':
    failures = 0
    for name, fn in list(globals().items()):
        if name.startswith('test_') and callable(fn):
            try:
                fn()
                print(f'ok   {name}')
            except AssertionError as error:
                failures += 1
                print(f'FALLA {name}: {error!r}')
            finally:
                teardown_function()
    sys.exit(1 if failures else 0)
