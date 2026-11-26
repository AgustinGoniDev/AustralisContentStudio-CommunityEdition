"""Pruebas de brand_check: la paleta y el estado de los archivos de texto de brand/."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import brand_check  # noqa: E402
import studio_config  # noqa: E402


def test_palette_is_complete_and_deterministic():
    first = brand_check.palette('#101418', '#ff5a36')
    second = brand_check.palette('#101418', '#FF5A36')
    assert first == second
    assert set(first['colors']) == set(studio_config.BRAND_DEFAULTS['colors'])
    assert set(first['subtitles']) == set(studio_config.BRAND_DEFAULTS['subtitles'])
    assert first['colors']['accent'] == '#FF5A36'
    assert first['subtitles']['highlight'] == '#FF5A36'


def test_palette_ink_is_the_darker_color_on_a_light_brand():
    groups = brand_check.palette('#F7F3EA', '#E4572E', text='#1B1B1B')
    assert groups['colors']['ink'] == '#1B1B1B'
    assert groups['subtitles']['title_text'] == '#1B1B1B'
    assert brand_check.contrast(groups['subtitles']['title_text'], groups['subtitles']['title_box']) >= 4.5


def test_palette_rejects_a_color_that_is_not_hex():
    try:
        brand_check.palette('verde', '#00C4A0')
    except studio_config.ConfigError as error:
        assert '--fondo' in str(error)
    else:
        raise AssertionError('un color que no es hexadecimal tiene que frenar')


def test_text_file_status(tmp_path):
    cases = {
        'template.md': '---\nstatus: template\nupdated:\n---\n\n# Perfil\n',
        'complete.md': '---\nstatus: complete\nupdated: 2026-11-26\n---\n# Perfil\n',
        'other.md': '---\nstatus: listo\n---\n',
        'bare.md': '# Perfil sin encabezado\n',
    }
    for name, text in cases.items():
        (tmp_path / name).write_text(text, encoding='utf-8')
    assert brand_check.text_file_status(tmp_path / 'template.md') == 'template'
    assert brand_check.text_file_status(tmp_path / 'complete.md') == 'complete'
    assert brand_check.text_file_status(tmp_path / 'other.md') == 'unknown'
    assert brand_check.text_file_status(tmp_path / 'bare.md') == 'unknown'
    assert brand_check.text_file_status(tmp_path / 'missing.md') == 'missing'


def test_shipped_brand_files_are_templates():
    assert set(brand_check.text_files().values()) <= {'template', 'draft', 'complete'}
