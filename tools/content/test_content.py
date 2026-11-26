"""Pruebas de records.py, semana.py y duracion.py. Corren con `python -m unittest tools/content/test_content.py` o pytest."""

import datetime as dt
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import duracion  # noqa: E402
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


if __name__ == '__main__':
    unittest.main()
