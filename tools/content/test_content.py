"""Pruebas de records.py, semana.py, duracion.py y feedback.py. Corren con `python -m unittest tools/content/test_content.py` o pytest."""

import datetime as dt
import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import duracion  # noqa: E402
import feedback  # noqa: E402
import records  # noqa: E402
import semana  # noqa: E402

CONFIG = {'reading_days': {'outlier': 7, 'servicio': 14, 'instagram': 3}}


def outlier_piece(**extra):
    piece = {'id': 'yt-2026-12-03-outlier', 'canal': 'youtube', 'slot': 'outlier', 'fecha': '2026-12-03',
             'titulo': 'Título provisorio', 'idea': 2, 'fase': 'atraccion',
             'hipotesis': 'Si replico el packaging de la referencia, entonces supera la mediana del canal.',
             'senal': 'views a 7 días', 'umbral': 'el doble de la mediana', 'insumos': ['outlier-AbC123xyz_-']}
    piece.update(extra)
    return piece


class PiecesTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.path = Path(self.folder.name) / 'piezas.json'

    def tearDown(self):
        self.folder.cleanup()

    def test_create_computes_the_reading_date_and_refuses_duplicates(self):
        created = records.create_pieces([outlier_piece()], self.path, CONFIG)
        self.assertEqual(created[0]['fechaLectura'], '2026-12-10')
        self.assertEqual(created[0]['estado'], 'planificada')
        with self.assertRaises(records.RecordError) as caught:
            records.create_pieces([outlier_piece()], self.path, CONFIG)
        self.assertIn('ya existe', str(caught.exception))
        other_id = outlier_piece(id='yt-2026-12-03-outlier-2')
        with self.assertRaises(records.RecordError) as caught:
            records.create_pieces([other_id], self.path, CONFIG)
        self.assertIn('ya tiene la pieza', str(caught.exception))

    def test_a_bad_row_saves_nothing(self):
        bad = outlier_piece(id='yt-2026-12-07-outlier', fecha='2026-12-07', hipotesis='sin condición')
        with self.assertRaises(records.RecordError) as caught:
            records.create_pieces([outlier_piece(), bad], self.path, CONFIG)
        self.assertIn('si…, entonces…', str(caught.exception))
        self.assertFalse(self.path.exists())

    def test_service_reads_at_fourteen_days_and_needs_its_block(self):
        service = outlier_piece(id='yt-2026-12-08-servicio', slot='servicio', fecha='2026-12-08')
        with self.assertRaises(records.RecordError):
            records.create_pieces([service], self.path, CONFIG)
        service['servicio'] = {'formato': 'sistema', 'cubre': '«Lo que ya probó» · …', 'nombre': 'anonimizado'}
        created = records.create_pieces([service], self.path, CONFIG)
        self.assertEqual(created[0]['fechaLectura'], '2026-12-22')

    def test_update_merges_with_what_is_saved(self):
        records.create_pieces([outlier_piece()], self.path, CONFIG)
        records.update_pieces([{'id': 'yt-2026-12-03-outlier', 'estado': 'producida', 'titulo': 'Cerrado'}], self.path)
        saved = records.load(self.path, 'piezas')[0]
        self.assertEqual((saved['estado'], saved['titulo'], saved['idea']), ('producida', 'Cerrado', 2))
        with self.assertRaises(records.RecordError):
            records.update_pieces([{'id': 'no-existe', 'estado': 'producida'}], self.path)
        with self.assertRaises(records.RecordError):
            records.update_pieces([{'id': 'yt-2026-12-03-outlier', 'decision': 'quizás'}], self.path)

    def test_reading_state(self):
        today = dt.date(2026, 12, 20)
        base = outlier_piece(estado='publicada', fechaLectura='2026-12-10')
        self.assertEqual(records.reading_state(outlier_piece(), today), 'sin_publicar')
        self.assertEqual(records.reading_state(base, today), 'para_leer')
        self.assertEqual(records.reading_state(dict(base, fechaLectura='2026-12-30'), today), 'en_curso')
        self.assertEqual(records.reading_state(dict(base, resultado='800 views'), today), 'sin_decision')
        self.assertEqual(records.reading_state(dict(base, resultado='800 views', decision='repetir'), today), 'leida')


class InventoryTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.path = Path(self.folder.name) / 'inventario.json'

    def tearDown(self):
        self.folder.cleanup()

    def outlier(self, **extra):
        item = {'tipo': 'outlier', 'para': 'youtube', 'idea': 2, 'texto': 'Título traducido\nReferencia: …',
                'fuente': 'https://www.youtube.com/watch?v=AbC123xyz_-',
                'referencia': {'videoId': 'AbC123xyz_-', 'url': 'https://www.youtube.com/watch?v=AbC123xyz_-',
                               'titulo': 'Original title', 'idioma': 'en', 'views': 90000, 'senal': 4.2,
                               'mediana': 12000, 'sobreRinde': 'tema', 'duracionSeg': 900, 'ladoB': '…'}}
        item.update(extra)
        return item

    def test_outlier_gets_its_id_and_an_update_keeps_what_is_saved(self):
        created, updated = records.save_items([self.outlier()], self.path)
        self.assertEqual((created, updated), (['outlier-AbC123xyz_-'], []))
        records.save_items([{'id': 'outlier-AbC123xyz_-', 'referencia': {'views': 120000, 'senal': 5.1}}], self.path)
        item = records.load(self.path, 'insumos')[0]
        self.assertEqual(item['referencia']['views'], 120000)
        self.assertEqual(item['referencia']['titulo'], 'Original title')
        self.assertEqual(item['estado'], 'disponible')
        self.assertEqual(records.find_items(['AbC123xyz_-'], self.path)[0]['id'], 'outlier-AbC123xyz_-')
        self.assertEqual(records.find_items(['abc123xyz_-'], self.path), [])

    def test_quotes_get_a_dated_id_and_bad_rows_save_nothing(self):
        quote = {'tipo': 'cita', 'para': 'instagram', 'texto': '«Lo hago todo a mano»', 'idea': 1}
        created, _ = records.save_items([quote, dict(quote)], self.path)
        self.assertEqual(len(set(created)), 2)
        self.assertTrue(all(i.startswith('cita-') for i in created))
        with self.assertRaises(records.RecordError) as caught:
            records.save_items([self.outlier(referencia=None), {'tipo': 'cita', 'para': 'x', 'texto': 'a'}], self.path)
        self.assertIn('referencia', str(caught.exception))
        self.assertEqual(len(records.load(self.path, 'insumos')), 2)

    def test_used_needs_the_piece(self):
        records.save_items([self.outlier()], self.path)
        with self.assertRaises(records.RecordError):
            records.save_items([{'id': 'outlier-AbC123xyz_-', 'estado': 'usado'}], self.path)
        records.save_items([{'id': 'outlier-AbC123xyz_-', 'estado': 'usado', 'usadoEn': 'yt-2026-12-03-outlier'}],
                           self.path)


class WeekTest(unittest.TestCase):
    def test_next_monday_and_next_week_marker(self):
        today = dt.date(2026, 11, 26)  # jueves
        monday = semana.monday_of(None, today)
        self.assertEqual(monday, dt.date(2026, 11, 30))
        lines = semana.plan(semana.parse_slots('outlier:jueves,outlier:domingo,servicio:martes+'),
                            semana.parse_slots('outlier:martes,servicio:jueves'), monday, today)
        self.assertIn('publica outlier jueves 2026-12-03', lines)
        self.assertIn('publica servicio martes 2026-12-08', lines)
        self.assertIn('se graba outlier martes 2026-12-01', lines)

    def test_a_given_date_and_days_already_gone(self):
        today = dt.date(2026, 11, 26)
        monday = semana.monday_of(dt.date(2026, 11, 25), today)
        self.assertEqual(monday, dt.date(2026, 11, 23))
        lines = semana.plan(semana.parse_slots('outlier:martes,outlier:sábado'), [], monday, today)
        self.assertIn('publica outlier martes 2026-11-24 (ya pasó)', lines)
        self.assertIn('publica outlier sábado 2026-11-28', lines)
        with self.assertRaises(semana.WeekError):
            semana.parse_slots('outlier:juernes')


class DurationTest(unittest.TestCase):
    CFG = {'words_per_second': 2.5, 'hook_max_words': 12, 'min_seconds': 30, 'max_seconds': 60}

    def test_hooks_and_reel(self):
        body = ' '.join(['palabra'] * 90)
        result = duracion.measure(['Uno dos tres cuatro cinco', ' '.join(['x'] * 13)], body, self.CFG)
        first, second = result['ganchos']
        self.assertEqual((first['palabras'], first['segundos'], first['pasa_del_tope']), (5, 2.0, False))
        self.assertTrue(second['pasa_del_tope'])
        self.assertEqual(first['reel_s'], 38.0)
        self.assertEqual(first['reel_rango'], 'dentro del rango')

    def test_bullets_are_a_floor(self):
        result = duracion.measure(['Gancho corto'], '- una idea\n- otra idea', self.CFG)
        self.assertTrue(result['cuerpo']['viñetas'])
        self.assertTrue(result['ganchos'][0]['reel_es_piso'])
        self.assertIn('piso', result['ganchos'][0]['reel_rango'])
        self.assertIn('es un piso', duracion.describe(result))


class FeedbackTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.root = Path(self.folder.name)

    def tearDown(self):
        self.folder.cleanup()

    def test_decisions_from_the_panel_database(self):
        db = self.root / 'panel.db'
        self.assertEqual(feedback.decisions(db=db), [])
        connection = sqlite3.connect(db)
        connection.execute('CREATE TABLE entidades (coleccion TEXT, id TEXT, data TEXT, creado TEXT, actualizado TEXT)')
        rows = [('clips.decisiones', 'a', {'slug': 'v1', 'archivo': '01.mp4', 'veredicto': 'rechazado', 'nota': 'arranca tarde'}, '2'),
                ('clips.decisiones', 'b', {'slug': 'v2', 'archivo': '01.mp4', 'veredicto': 'aprobado', 'nota': ''}, '1'),
                ('publicar.salidas', 'c', {'slug': 'v1'}, '3')]
        connection.executemany('INSERT INTO entidades VALUES (?, ?, ?, ?, ?)',
                               [(c, i, json.dumps(d), t, t) for c, i, d, t in rows])
        connection.commit()
        connection.close()
        found = feedback.decisions(db=db)
        self.assertEqual([d['slug'] for d in found], ['v2', 'v1'])
        self.assertEqual(feedback.decisions('v1', db=db)[0]['nota'], 'arranca tarde')

    def test_excluded_moments_from_the_plans(self):
        folder = self.root / 'clips' / 'v1'
        folder.mkdir(parents=True)
        plan = {'momentos': [{'inicio': 0, 'fin': 30, 'titulo': 'Va'},
                             {'inicio': 40, 'fin': 70, 'titulo': 'No va', 'razon': 'escena', 'incluido': False}]}
        (folder / 'momentos.json').write_text(json.dumps(plan), encoding='utf-8')
        found = feedback.excluded_moments(clips_dir=self.root / 'clips')
        self.assertEqual([(m['numero'], m['titulo']) for m in found], [(2, 'No va')])
        self.assertEqual(feedback.excluded_moments('otro', clips_dir=self.root / 'clips'), [])

    def test_panel_notes_keep_the_history_of_a_clip(self):
        db = self.root / 'panel.db'
        connection = sqlite3.connect(db)
        connection.execute('CREATE TABLE entidades (coleccion TEXT, id TEXT, data TEXT, creado TEXT, actualizado TEXT)')
        data = {'slug': 'v1', 'archivo': '01.mp4', 'veredicto': 'aprobado', 'nota': '',
                'historial': [{'veredicto': 'rechazado', 'nota': 'el título es largo', 'decididoEn': '2026-11-20'}]}
        connection.execute('INSERT INTO entidades VALUES (?, ?, ?, ?, ?)',
                           ('clips.decisiones', 'v1/01.mp4', json.dumps(data), '1', '1'))
        connection.commit()
        connection.close()
        notes = feedback.panel_notes(db=db)
        self.assertEqual([(n['nota'], n['vigente']) for n in notes], [('el título es largo', False)])


class PieceFeedbackTest(unittest.TestCase):
    """El feedback del chat sobre una pieza: feedback.jsonl en su carpeta de workspace/."""

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.root = Path(self.folder.name)
        self.workspace = self.root / 'workspace'
        for skill in ('editar-yt-low', 'escribir-email'):
            (self.root / '.claude' / 'skills' / skill).mkdir(parents=True)
            (self.root / '.claude' / 'skills' / skill / 'SKILL.md').write_text('---\nname: x\n---\n', encoding='utf-8')
        (self.root / '.claude' / 'agents').mkdir(parents=True)
        (self.root / '.claude' / 'agents' / 'generar-yt-video.md').write_text('---\nname: x\n---\n', encoding='utf-8')
        self.piece = self.workspace / 'editar' / 'mi-video'
        self.piece.mkdir(parents=True)
        (self.piece / 'final.mp4').write_bytes(b'')

    def tearDown(self):
        self.folder.cleanup()

    def note(self, target, capability='editar-yt-low', says='el subtítulo es muy grande', now='2026-11-28T10:00:00-03:00'):
        return feedback.record(target, capability, says, workspace=self.workspace, root=self.root, now=now)

    def test_record_appends_next_to_the_piece_with_a_sequential_id(self):
        first = self.note(self.piece / 'final.mp4')
        second = self.note(self.piece, says='cortaste muy seco')
        self.assertEqual((first['id'], first['archivo'], first['estado']), ('fb-1', 'final.mp4', 'pendiente'))
        self.assertEqual(second['id'], 'fb-2')
        self.assertNotIn('archivo', second)
        lines = (self.piece / 'feedback.jsonl').read_text(encoding='utf-8').splitlines()
        self.assertEqual([json.loads(line)['dice'] for line in lines], ['el subtítulo es muy grande', 'cortaste muy seco'])

    def test_record_refuses_what_is_not_a_piece_or_a_capability(self):
        with self.assertRaises(feedback.FeedbackError):
            self.note(self.workspace)
        outside = self.root / 'edited'
        outside.mkdir()
        with self.assertRaises(feedback.FeedbackError):
            self.note(outside)
        with self.assertRaises(feedback.FeedbackError):
            self.note(self.piece, capability='editar-todo')
        with self.assertRaises(feedback.FeedbackError):
            self.note(self.piece, says='   ')
        self.assertEqual(self.note(self.piece, capability='generar-yt-video')['capacidad'], 'generar-yt-video')

    def test_update_marks_what_changed_and_the_rule(self):
        entry = self.note(self.piece)
        changed = feedback.update(self.piece, entry['id'], change='subtítulos de 72 a 60 px', workspace=self.workspace)
        self.assertEqual((changed['estado'], changed['cambio']), ('aplicado', 'subtítulos de 72 a 60 px'))
        ruled = feedback.update(self.piece, entry['id'], rule='- [youtube] Subtítulos de 60 px.', workspace=self.workspace)
        self.assertEqual(ruled['regla'], '- [youtube] Subtítulos de 60 px.')
        self.assertEqual(feedback.read_entries(self.piece)[0]['estado'], 'aplicado')
        with self.assertRaises(feedback.FeedbackError):
            feedback.update(self.piece, 'fb-9', change='x', workspace=self.workspace)
        with self.assertRaises(feedback.FeedbackError):
            feedback.update(self.piece, entry['id'], state='hecho', workspace=self.workspace)

    def test_all_entries_gathers_every_piece_by_capability(self):
        email = self.workspace / 'emails' / '2026-11-28-un-mail'
        email.mkdir(parents=True)
        self.note(self.piece, now='2026-11-28T10:00:00-03:00')
        self.note(email, capability='escribir-email', says='muy largo', now='2026-11-27T10:00:00-03:00')
        everything = feedback.all_entries(workspace=self.workspace)
        self.assertEqual([e['dice'] for e in everything], ['muy largo', 'el subtítulo es muy grande'])
        self.assertTrue(everything[0]['carpeta'].endswith('emails/2026-11-28-un-mail'))
        self.assertEqual(len(feedback.all_entries('editar-yt-low', workspace=self.workspace)), 1)
        self.assertEqual(feedback.all_entries(state='aplicado', workspace=self.workspace), [])

    def test_a_broken_line_is_reported_with_its_number(self):
        (self.piece / 'feedback.jsonl').write_text('{"id": "fb-1"}\nno es json\n', encoding='utf-8')
        with self.assertRaisesRegex(feedback.FeedbackError, 'línea 2'):
            feedback.read_entries(self.piece)


if __name__ == '__main__':
    unittest.main()
