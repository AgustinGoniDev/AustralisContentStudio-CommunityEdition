"""Pruebas de codex.py: la lectura del frontmatter, la conversión a .agents/skills/ y el asistente de config.json.

Corren con `python -m unittest tools/setup/test_codex.py` o con pytest. Ninguna llama a Codex.
"""

import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import codex  # noqa: E402

ROOT = codex.studio_config.ROOT

try:
    import yaml  # noqa: F401  solo para comparar con un lector de YAML completo, si está
except ImportError:  # pragma: no cover
    yaml = None


def write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8', newline='\n')
    return path


SKILL = '---\nname: alfa\ndescription: "Trigger: hacé alfa, «alfa» con comillas \\"dobles\\". NO es beta."\nlicense: MIT\nmetadata:\n  author: alguien\n  version: "1.0"\n---\n\n# Alfa\n\nSeguí `references/pasos.md`.\n'
AGENT = '---\nname: rol\ndescription: >\n  Un rol largo que se corre en el hilo\n  principal (`claude --agent rol`).\nmodel: sonnet\ntools: Read, Bash\n---\n\nSos el rol.\n'


class FrontmatterTest(unittest.TestCase):
    def test_scalars_quoted_folded_literal_and_nested(self):
        meta, body = codex.parse_frontmatter(SKILL)
        self.assertEqual(meta['name'], 'alfa')
        self.assertEqual(meta['description'], 'Trigger: hacé alfa, «alfa» con comillas "dobles". NO es beta.')
        self.assertEqual(meta['metadata'], '')
        self.assertTrue(body.startswith('# Alfa'))
        meta, _ = codex.parse_frontmatter(AGENT)
        self.assertEqual(meta['description'], 'Un rol largo que se corre en el hilo principal (`claude --agent rol`).')
        meta, _ = codex.parse_frontmatter("---\nname: x\ndescription: |\n  uno\n  dos\nother: 'it''s'\nplain: a\n  b\n---\n")
        self.assertEqual((meta['description'], meta['other'], meta['plain']), ('uno\ndos', "it's", 'a b'))
        with self.assertRaises(codex.ConversionError):
            codex.parse_frontmatter('# sin frontmatter\n')

    @unittest.skipIf(yaml is None, 'sin PyYAML para comparar')
    def test_every_capability_of_the_studio_reads_as_yaml_does(self):
        files = sorted((ROOT / '.claude' / 'skills').glob('*/SKILL.md')) + sorted((ROOT / '.claude' / 'agents').glob('*.md'))
        self.assertGreater(len(files), 20)
        for path in files:
            text = path.read_text(encoding='utf-8')
            expected = yaml.safe_load(re.match(r'^---\n(.*?)\n---\n', text, re.S).group(1))
            meta, _ = codex.parse_frontmatter(text)
            self.assertEqual((meta['name'], meta['description']), (expected['name'], expected['description'].strip()), path)


class StudioConversionTest(unittest.TestCase):
    def test_every_capability_and_role_of_the_studio_converts(self):
        generated, problems = codex.collect(ROOT)
        self.assertEqual(problems, [])
        self.assertIn('sacar-clips', generated)
        self.assertEqual(generated['investigar-yt-tema'].kind, 'agent')
        self.assertEqual(generated['generar-yt-video'].kind, 'agent')
        for name, item in generated.items():
            meta, body = codex.parse_frontmatter(item.files['SKILL.md'].decode('utf-8'))
            self.assertEqual(set(meta), {'name', 'description'}, name)
            self.assertEqual(meta['name'], name)
            self.assertLessEqual(len(meta['description']), codex.MAX_DESCRIPTION)
            self.assertIn('tools/setup/codex.py', body)
            if yaml is not None:
                parsed = yaml.safe_load(item.files['SKILL.md'].decode('utf-8').split('---\n')[1])
                self.assertEqual(parsed, {'name': name, 'description': meta['description']})
        self.assertIn('references/repositorio.md', generated['arranque'].files)
        self.assertIn('En Codex este rol es una skill', generated['generar-yt-video'].files['SKILL.md'].decode('utf-8'))


class ConversionTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.root = Path(self.folder.name)
        write(self.root / '.claude' / 'skills' / 'alfa' / 'SKILL.md', SKILL)
        write(self.root / '.claude' / 'skills' / 'alfa' / 'references' / 'pasos.md', '1. Uno.\n')
        write(self.root / '.claude' / 'skills' / 'alfa' / 'assets' / '__pycache__' / 'x.cpython-313.pyc', 'basura')
        (self.root / '.claude' / 'skills' / 'alfa' / 'assets' / 'logo.bin').write_bytes(b'\x00\x01\xff')
        write(self.root / '.claude' / 'agents' / 'rol.md', AGENT)
        self.target = self.root / '.agents' / 'skills'

    def tearDown(self):
        self.folder.cleanup()

    def run_conversion(self, force=False):
        plan = codex.make_plan(self.root, force=force)
        if not plan.conflicts:
            codex.apply_plan(self.root, plan)
        return plan

    def test_converts_copies_and_is_idempotent(self):
        plan = self.run_conversion()
        self.assertEqual(sorted(plan.new_skills), ['alfa', 'rol'])
        skill = (self.target / 'alfa' / 'SKILL.md').read_text(encoding='utf-8')
        self.assertTrue(skill.startswith('---\nname: alfa\ndescription: "Trigger: hacé alfa'))
        self.assertNotIn('license', skill.split('---')[1])
        self.assertEqual((self.target / 'alfa' / 'references' / 'pasos.md').read_text(encoding='utf-8'), '1. Uno.\n')
        self.assertEqual((self.target / 'alfa' / 'assets' / 'logo.bin').read_bytes(), b'\x00\x01\xff')
        self.assertFalse((self.target / 'alfa' / 'assets' / '__pycache__').exists())
        role = (self.target / 'rol' / 'SKILL.md').read_text(encoding='utf-8')
        self.assertIn('`$rol`', role)
        self.assertIn('Sos el rol.', role)
        manifest = json.loads((self.root / '.agents' / 'studio-codex.json').read_text(encoding='utf-8'))
        self.assertEqual(sorted(manifest['skills']), ['alfa', 'rol'])
        before = {p: p.stat().st_mtime_ns for p in self.root.joinpath('.agents').rglob('*') if p.is_file()}
        again = codex.make_plan(self.root)
        self.assertTrue(again.up_to_date)
        codex.apply_plan(self.root, again)
        after = {p: p.stat().st_mtime_ns for p in self.root.joinpath('.agents').rglob('*') if p.is_file()}
        self.assertEqual(before, after)

    def test_a_rerun_follows_the_originals(self):
        self.run_conversion()
        write(self.root / '.claude' / 'skills' / 'alfa' / 'SKILL.md', SKILL.replace('# Alfa', '# Alfa nueva'))
        (self.root / '.claude' / 'skills' / 'alfa' / 'references' / 'pasos.md').unlink()
        (self.root / '.claude' / 'agents' / 'rol.md').unlink()
        plan = self.run_conversion()
        self.assertEqual((plan.updated_skills, plan.removed_skills), (['alfa'], ['rol']))
        self.assertIn('# Alfa nueva', (self.target / 'alfa' / 'SKILL.md').read_text(encoding='utf-8'))
        self.assertFalse((self.target / 'alfa' / 'references').exists())
        self.assertFalse((self.target / 'rol').exists())
        self.assertTrue(codex.make_plan(self.root).up_to_date)

    def test_hand_edits_stop_the_conversion_unless_forced(self):
        self.run_conversion()
        write(self.target / 'alfa' / 'SKILL.md', 'editado a mano\n')
        write(self.root / '.claude' / 'skills' / 'alfa' / 'references' / 'pasos.md', '1. Otro.\n')
        plan = self.run_conversion()
        self.assertEqual(len(plan.conflicts), 1)
        self.assertEqual((self.target / 'alfa' / 'references' / 'pasos.md').read_text(encoding='utf-8'), '1. Uno.\n',
                         'con un conflicto no se escribe nada')
        forced = self.run_conversion(force=True)
        self.assertEqual(forced.conflicts, [])
        self.assertTrue((self.target / 'alfa' / 'SKILL.md').read_text(encoding='utf-8').startswith('---\nname: alfa'))

    def test_skills_it_did_not_generate_are_never_touched(self):
        write(self.target / 'propia' / 'SKILL.md', '---\nname: propia\ndescription: mía\n---\n')
        write(self.target / 'alfa' / 'SKILL.md', '---\nname: alfa\ndescription: mía también\n---\n')
        plan = self.run_conversion()
        self.assertTrue(any('.agents/skills/alfa/ ya existe' in p for p in plan.problems))
        self.assertEqual(sorted(plan.manifest), ['rol'])
        self.assertIn('mía también', (self.target / 'alfa' / 'SKILL.md').read_text(encoding='utf-8'))
        self.assertIn('mía', (self.target / 'propia' / 'SKILL.md').read_text(encoding='utf-8'))
        (self.root / '.claude' / 'agents' / 'rol.md').unlink()
        self.run_conversion()
        self.assertTrue((self.target / 'propia' / 'SKILL.md').is_file())

    def test_a_capability_codex_cannot_load_is_skipped_with_its_reason(self):
        write(self.root / '.claude' / 'skills' / 'Mal-Nombre' / 'SKILL.md', '---\nname: Mal-Nombre\ndescription: x\n---\n')
        write(self.root / '.claude' / 'skills' / 'otra' / 'SKILL.md', '---\nname: distinta\ndescription: x\n---\n')
        write(self.root / '.claude' / 'skills' / 'larga' / 'SKILL.md', f'---\nname: larga\ndescription: "{"x" * 1100}"\n---\n')
        write(self.root / '.claude' / 'skills' / 'sin' / 'SKILL.md', '---\nname: sin\n---\n')
        plan = self.run_conversion()
        self.assertEqual(sorted(plan.manifest), ['alfa', 'rol'])
        self.assertEqual(len(plan.problems), 4)

    def test_machine_commands_name_only_what_exists(self):
        self.assertEqual(set(codex.machine_commands(self.root).values()), {None})
        windows = codex.os.name == 'nt'
        python = self.root / '.venv' / ('Scripts/python.exe' if windows else 'bin/python')
        write(python, '')
        self.assertEqual(codex.machine_commands(self.root)['python'], python.relative_to(self.root).as_posix())


class AssistantTest(unittest.TestCase):
    CONFIG = '{\n  "language": "es",\n  "layout": {\n    "camera_column": [1410, 2560]\n  }\n}\n'

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.root = Path(self.folder.name)

    def tearDown(self):
        self.folder.cleanup()

    def test_inserts_or_replaces_the_key_and_keeps_the_rest_as_it_was(self):
        path = write(self.root / 'config.json', self.CONFIG)
        self.assertEqual(codex.set_assistant(self.root, 'codex'), ('claude', True))
        self.assertEqual(path.read_text(encoding='utf-8'), self.CONFIG.replace('{\n', '{\n  "assistant": "codex",\n', 1))
        self.assertEqual(codex.set_assistant(self.root, 'codex'), ('codex', False))
        self.assertEqual(codex.set_assistant(self.root, 'claude'), ('codex', True))
        self.assertIn('"camera_column": [1410, 2560]', path.read_text(encoding='utf-8'))
        self.assertEqual(codex.current_assistant(self.root), 'claude')

    def test_a_missing_config_is_created(self):
        codex.set_assistant(self.root, 'codex')
        self.assertEqual(json.loads((self.root / 'config.json').read_text(encoding='utf-8')), {'assistant': 'codex'})

    def test_from_claude_code_it_keeps_the_assistant_unless_asked(self):
        self.assertIsNone(codex.wanted_assistant(None, {'CLAUDECODE': '1'}))
        self.assertEqual(codex.wanted_assistant(None, {}), 'codex')
        self.assertEqual(codex.wanted_assistant('codex', {'CLAUDECODE': '1'}), 'codex')
        self.assertEqual(codex.wanted_assistant('claude', {}), 'claude')
        self.assertIsNone(codex.wanted_assistant('keep', {}))


if __name__ == '__main__':
    unittest.main()
