"""Pruebas del generador de UTM. Corren con `python -m unittest tools/utm/test_utm.py` o con pytest."""

import datetime as dt
import json
import sys
import tempfile
import unittest
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
import utm  # noqa: E402

VIDEO = 'AbC123xyz_-'
CFG = {
    'source': 'youtube',
    'medium': 'video',
    'own_domains': ['www.ejemplo.com'],
    'destinations': [
        {'key': 'uno-a-uno', 'name': 'Trabajar juntos', 'url': 'https://ejemplo.com/agenda',
         'call_to_action': 'Trabajemos juntos:', 'position': 2},
        {'key': 'recursos', 'name': 'Recursos', 'url': 'https://recursos.ejemplo.com/?ref=yt#arriba',
         'call_to_action': 'Los recursos del video:', 'position': 1},
    ],
}


def query(url):
    return {k: v[0] for k, v in parse_qs(urlsplit(url).query).items()}


class BuildLinkTest(unittest.TestCase):
    def test_adds_the_four_utm_fields(self):
        link = utm.build_link('https://ejemplo.com/agenda', source='youtube', medium='video', campaign=VIDEO,
                              content='uno-a-uno')
        self.assertEqual(link, f'https://ejemplo.com/agenda?utm_source=youtube&utm_medium=video'
                               f'&utm_campaign={VIDEO}&utm_content=uno-a-uno')

    def test_keeps_other_params_and_fragment_and_replaces_old_utm(self):
        link = utm.build_link('https://ejemplo.com/x?ref=yt&utm_source=viejo&UTM_Campaign=otra#arriba',
                              source='linkedin', medium='social', campaign='mi-post')
        parts = urlsplit(link)
        self.assertEqual(parts.fragment, 'arriba')
        self.assertEqual(query(link), {'ref': 'yt', 'utm_source': 'linkedin', 'utm_medium': 'social',
                                       'utm_campaign': 'mi-post'})

    def test_keeps_the_case_of_the_video_id(self):
        link = utm.build_link('https://ejemplo.com', source='youtube', medium='video', campaign=VIDEO)
        self.assertEqual(query(link)['utm_campaign'], VIDEO)
        self.assertTrue(link.startswith('https://ejemplo.com/?'))

    def test_rejects_incomplete_input(self):
        with self.assertRaises(utm.UtmError):
            utm.build_link('ejemplo.com', source='youtube', medium='video', campaign=VIDEO)
        with self.assertRaises(utm.UtmError):
            utm.build_link('https://ejemplo.com', source='youtube', medium='', campaign=VIDEO)
        with self.assertRaises(utm.UtmError):
            utm.build_link('https://ejemplo.com', source='youtube', medium='video', campaign='con espacio')


class VideoIdTest(unittest.TestCase):
    def test_accepts_ids_and_youtube_links(self):
        for value in (VIDEO, f'https://www.youtube.com/watch?v={VIDEO}&t=10', f'https://youtu.be/{VIDEO}?si=x',
                      f'https://youtube.com/shorts/{VIDEO}', f'https://studio.youtube.com/video/{VIDEO}/edit'):
            self.assertEqual(utm.parse_video_id(value), VIDEO, value)
        for value in ('corto', '', f'https://ejemplo.com/watch?v={VIDEO}'):
            self.assertIsNone(utm.parse_video_id(value), value)


class VideoLinksTest(unittest.TestCase):
    def test_one_link_per_destination_ordered_by_position(self):
        now = dt.datetime(2026, 11, 26, 10, 0, tzinfo=dt.timezone.utc)
        data = utm.video_links(VIDEO, CFG, now=now)
        self.assertEqual(data['video']['video_id'], VIDEO)
        self.assertEqual([link['destination'] for link in data['links']], ['recursos', 'uno-a-uno'])
        first = data['links'][0]
        self.assertEqual(query(first['url']), {'ref': 'yt', 'utm_source': 'youtube', 'utm_medium': 'video',
                                               'utm_campaign': VIDEO, 'utm_content': 'recursos'})
        self.assertTrue(first['url'].endswith('#arriba'))
        self.assertEqual(data['own_domains'], ['ejemplo.com', 'recursos.ejemplo.com'])
        self.assertEqual(data['generado_en'], '2026-11-26T10:00:00+00:00')

    def test_description_lines_put_the_call_and_the_link_together(self):
        data = utm.video_links(VIDEO, CFG)
        lines = utm.description_lines(data['links']).split('\n\n')
        self.assertEqual(len(lines), 2)
        self.assertTrue(lines[0].startswith('Los recursos del video: https://recursos.ejemplo.com/'))
        self.assertTrue(lines[1].startswith('Trabajemos juntos: https://ejemplo.com/agenda?'))

    def test_invalid_destinations_are_reported_together(self):
        bad = dict(CFG, destinations=[{'key': 'Con Mayus', 'url': 'ejemplo.com'}, {'key': 'x', 'url': 'https://a.com',
                                                                                  'call_to_action': 'Ir:'},
                                      {'key': 'x', 'url': 'https://b.com', 'call_to_action': 'Ir:'}])
        with self.assertRaises(utm.UtmError) as caught:
            utm.destinations(bad)
        message = str(caught.exception)
        self.assertIn('minúsculas', message)
        self.assertIn('http(s)', message)
        self.assertIn('call_to_action', message)
        self.assertIn('repetida', message)

    def test_rejects_a_bad_video_id(self):
        with self.assertRaises(utm.UtmError):
            utm.video_links('corto', CFG)


class CliTest(unittest.TestCase):
    def test_video_without_destinations_is_not_configured(self):
        original = utm.utm_config
        utm.utm_config = lambda config=None: dict(CFG, destinations=[])
        try:
            self.assertEqual(utm.main(['video', VIDEO]), utm.EXIT_NOT_CONFIGURED)
        finally:
            utm.utm_config = original

    def test_video_writes_the_json(self):
        original = utm.utm_config
        utm.utm_config = lambda config=None: CFG
        try:
            with tempfile.TemporaryDirectory() as folder:
                target = Path(folder) / 'enlaces.json'
                self.assertEqual(utm.main(['video', f'https://youtu.be/{VIDEO}', '--salida', str(target)]), 0)
                data = json.loads(target.read_text(encoding='utf-8'))
                self.assertEqual(len(data['links']), 2)
        finally:
            utm.utm_config = original


if __name__ == '__main__':
    unittest.main()
