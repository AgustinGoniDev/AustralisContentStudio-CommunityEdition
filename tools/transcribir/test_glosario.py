"""Tests of the transcription's glossary (glosario.py): how an entry is applied, and where it is read from.

Run:  python tools/transcribir/test_glosario.py
Standard library only: no Whisper, no ffmpeg, no network (the glossary file is written in a temporary folder).
"""

import json
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import glosario  # noqa: E402

sys.path.insert(0, str(HERE.parent / 'clips'))


def words(*texts):
    return [{'inicio': float(i), 'fin': float(i) + 0.5, 'texto': text} for i, text in enumerate(texts)]


def texts(items):
    return [item['texto'] for item in items]


class Apply(unittest.TestCase):
    def test_a_phrase_goes_before_a_word(self):
        entries = {'por mid': 'por Meet', 'mid': 'medio'}
        self.assertEqual(texts(glosario.apply(words('se', 'habla', 'por', 'mid', 'o', 'mid'), entries)),
                         ['se', 'habla', 'por', 'Meet', 'o', 'medio'])

    def test_the_longest_phrase_goes_first(self):
        entries = {'claude code': 'Claude Code', 'cloud claude code': 'Claude Code'}
        self.assertEqual(texts(glosario.apply(words('el', 'cloud', 'claude', 'code'), entries)), ['el', 'Claude', 'Code'])

    def test_case_is_ignored_and_a_word_keeps_its_capital(self):
        entries = {'clod': 'Claude', 'tienes': 'tenés'}
        self.assertEqual(texts(glosario.apply(words('CLOD', 'Tienes', 'tienes'), entries)), ['Claude', 'Tenés', 'tenés'])

    def test_punctuation_stays_where_it_was(self):
        entries = {'por sumo': 'por Zoom', 'yutub': 'YouTube'}
        self.assertEqual(texts(glosario.apply(words('¿yutub,', 'por', 'sumo.'), entries)), ['¿YouTube,', 'por', 'Zoom.'])

    def test_a_phrase_matches_with_punctuation_inside_its_tokens(self):
        self.assertEqual(texts(glosario.apply(words('el', 'anti', '-gravity'), {'anti -gravity': 'Antigravity'})),
                         ['el', 'Antigravity'])

    def test_a_phrase_shares_the_time_of_what_it_replaces_and_keeps_other_keys(self):
        heard = [{'inicio': 10.0, 'fin': 10.4, 'texto': 'Higgs', 'tramo': 3},
                 {'inicio': 10.4, 'fin': 11.0, 'texto': 'Field,', 'tramo': 3}]
        self.assertEqual(glosario.apply(heard, {'higgs field': 'Higgsfield'}),
                         [{'inicio': 10.0, 'fin': 11.0, 'texto': 'Higgsfield,', 'tramo': 3}])

    def test_unknown_text_is_left_alone(self):
        original = words('nada', 'que', 'ver')
        self.assertEqual(glosario.apply([dict(w) for w in original], {'por mid': 'por Meet'}), original)
        self.assertEqual(glosario.apply([dict(w) for w in original], {}), original)

    def test_text_and_segment(self):
        entries = {'por mid': 'por Meet', 'por sumo': 'por Zoom'}
        self.assertEqual(glosario.apply_to_text('se habla por mid o por sumo o por la aplicación', entries),
                         'se habla por Meet o por Zoom o por la aplicación')
        segment = {'inicio': 1.0, 'fin': 3.0, 'texto': 'por mid o', 'palabras': words('por', 'mid', 'o')}
        glosario.correct_segment(segment, entries)
        self.assertEqual(segment['texto'], 'por Meet o')
        self.assertEqual(texts(segment['palabras']), ['por', 'Meet', 'o'])

    def test_montar_corrects_with_the_same_function(self):
        import montar  # noqa: PLC0415

        self.assertEqual(texts(montar.aplicar_correcciones(words('Cloud', 'Code', 'y', 'yutub'), {'cloud code': 'Claude Code', 'Yutub': 'YouTube'})),
                         ['Claude', 'Code', 'y', 'YouTube'])


class Load(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.root = Path(self.folder.name)
        self.said = []

    def tearDown(self):
        self.folder.cleanup()

    def load(self):
        return glosario.load(root=self.root, say=self.said.append)

    def write(self, entries):
        folder = self.root / 'brand'
        folder.mkdir(parents=True, exist_ok=True)
        data = {'entradas': [{'dice': wrong, 'va': correct} for wrong, correct in entries.items()]}
        (folder / 'glosario.json').write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')

    def test_the_file_is_read(self):
        self.write({'por mid': 'por Meet'})
        loaded = self.load()
        self.assertEqual((loaded.source, loaded.entries), ('archivo', {'por mid': 'por Meet'}))
        self.assertEqual(loaded.summary()['entradas'], 1)
        self.assertIn('1 correcciones', self.said[-1])

    def test_without_the_file_nothing_is_corrected(self):
        loaded = self.load()
        self.assertEqual((loaded.source, loaded.entries), ('ninguno', {}))
        self.assertIn('Sin glosario', self.said[-1])
        self.assertEqual(texts(glosario.apply(words('por', 'mid'), loaded.entries)), ['por', 'mid'])

    def test_an_empty_file_corrects_nothing(self):
        self.write({})
        loaded = self.load()
        self.assertEqual((loaded.source, loaded.entries), ('ninguno', {}))


if __name__ == '__main__':
    unittest.main()
