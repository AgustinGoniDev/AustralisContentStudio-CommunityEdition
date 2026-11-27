"""Pruebas de tools/ghl sin red: los codigos de salida del CLI, el cuerpo que arma y como reintenta.

Corren con `python tools/ghl/test_ghl.py` o con pytest. Ninguna sale a la red:
al importar este modulo, requests.Session.request se reemplaza por una funcion
que falla, y cada prueba le da a su cliente una sesion con respuestas armadas.
"""

import contextlib
import io
import json
import sys
import tempfile
import unittest
from datetime import timezone
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))

import requests  # noqa: E402


def _sin_red(*_args, **_kwargs):
    raise AssertionError('una prueba intento salir a la red')


requests.Session.request = _sin_red

import _config  # noqa: E402
import ghl  # noqa: E402
import ghl_client  # noqa: E402
import ghl_negocio  # noqa: E402
from ghl_client import GhlClient  # noqa: E402

LOCATION = 'LOC123'
CUENTAS = [
    {'id': f'{LOCATION}_tt_1', 'platform': 'tiktok', 'name': 'Mi TikTok', 'type': 'profile', 'isExpired': False},
    {'id': f'{LOCATION}_yt_1', 'platform': 'youtube', 'name': 'Mi canal', 'type': 'profile', 'isExpired': False},
    {'id': f'{LOCATION}_ig_1', 'platform': 'instagram', 'name': 'Mi IG', 'type': 'profile', 'isExpired': True},
    {'id': f'{LOCATION}_ig_2', 'platform': 'instagram', 'name': 'Mi IG empresa', 'type': 'business', 'isExpired': False},
]
ENV = {
    'GHL_API_KEY': 'clave-falsa',
    'GHL_LOCATION_ID': LOCATION,
    'GHL_USER_ID': 'u1',
    'GHL_SOCIAL_ACCOUNTS': f'tiktok={LOCATION}_tt_1,youtube={LOCATION}_yt_1,instagram={LOCATION}_ig_1',
}


class RespuestaFalsa:
    """Lo minimo de requests.Response que usa GhlClient._pedir."""

    def __init__(self, status, cuerpo=None, headers=None):
        self.status_code = status
        self._cuerpo = cuerpo
        self.text = '' if cuerpo is None else json.dumps(cuerpo)
        self.headers = headers or {}

    def json(self):
        return self._cuerpo


class ConSesionFalsa(unittest.TestCase):
    """Un GhlClient real con la sesion reemplazada, y el CLI apuntando a el."""

    def setUp(self):
        self.env = dict(ENV)
        self.respuestas = []
        self.pedidos = []
        self.cli = GhlClient('clave-falsa', LOCATION)

        def request(metodo, url, **kwargs):
            self.pedidos.append({'metodo': metodo, 'url': url, **kwargs})
            if not self.respuestas:
                raise AssertionError(f'pedido sin respuesta armada: {metodo} {url}')
            return self.respuestas.pop(0)

        self.cli.sesion.request = request
        for parche in (
            mock.patch.object(ghl, 'cliente', self._cliente),
            mock.patch.object(_config, 'leer_env', lambda nombre, defecto=None: self.env.get(nombre) or defecto),
            mock.patch.object(_config, 'zona', lambda: timezone.utc),
            mock.patch.object(ghl_client.time, 'sleep'),
            mock.patch.object(ghl_client, '_avisar'),
        ):
            parche.start()
            self.addCleanup(parche.stop)

    def _cliente(self, args):
        # La misma regla que el real: sin claves, ConfigError (codigo 3).
        _config.credenciales(getattr(args, 'api_key', None))
        return self.cli

    def correr(self, *argv):
        salida, errores = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(salida), contextlib.redirect_stderr(errores):
            try:
                codigo = ghl.main([str(a) for a in argv])
            except SystemExit as salida_de_argparse:
                codigo = salida_de_argparse.code
        return codigo, salida.getvalue(), errores.getvalue()

    def correr_json(self, *argv):
        codigo, salida, errores = self.correr(*argv, '--format', 'json')
        return codigo, (json.loads(salida) if salida.strip() else None), errores


class TestProbar(ConSesionFalsa):

    def test_sin_clave_sale_con_3_y_dice_cual_falta(self):
        del self.env['GHL_API_KEY']
        codigo, dato, _ = self.correr_json('probar')
        self.assertEqual(codigo, 3)
        self.assertEqual(dato['estado'], 'falta_configurar')
        self.assertIn('GHL_API_KEY', dato['detalle'])
        self.assertEqual(self.pedidos, [])

    def test_con_la_api_respondiendo_sale_con_0(self):
        self.respuestas = [RespuestaFalsa(200, {'results': {'accounts': CUENTAS}})]
        codigo, dato, _ = self.correr_json('probar')
        self.assertEqual(codigo, 0)
        self.assertEqual(dato['estado'], 'conectada')
        self.assertIn('4 cuentas', dato['detalle'])
        self.assertIn('token vencido', dato['detalle'])

    def test_una_clave_rechazada_sale_con_1(self):
        self.respuestas = [RespuestaFalsa(401, {'message': 'Invalid JWT'})]
        codigo, salida, errores = self.correr('probar')
        self.assertEqual(codigo, 1)
        self.assertEqual(salida, '')
        self.assertIn('401', errores)
        self.assertNotIn(LOCATION, errores)

    def test_el_user_agent_es_generico(self):
        self.respuestas = [RespuestaFalsa(200, {'results': {'accounts': []}})]
        self.correr('probar')
        agente = self.pedidos[0]['headers']['User-Agent']
        self.assertTrue(agente.startswith('Mozilla/5.0'))
        self.assertIn('content-studio', agente)


class TestCuentas(ConSesionFalsa):

    def test_formato_plano_es_alias_igual_id(self):
        self.respuestas = [RespuestaFalsa(200, {'results': {'accounts': CUENTAS}})]
        codigo, salida, _ = self.correr('social', 'cuentas', '--format', 'plain')
        self.assertEqual(codigo, 0)
        self.assertEqual(salida.strip().splitlines(), [
            f'tiktok={LOCATION}_tt_1',
            f'youtube={LOCATION}_yt_1',
            f'instagram={LOCATION}_ig_1',
            f'instagram-business={LOCATION}_ig_2',
        ])


class TestPublicar(ConSesionFalsa):

    def setUp(self):
        super().setUp()
        carpeta = tempfile.TemporaryDirectory()
        self.addCleanup(carpeta.cleanup)
        self.clip = Path(carpeta.name) / '01-clip.mp4'
        self.clip.write_bytes(b'\x00' * 64)

    def publicar(self, *extra):
        return self.correr_json('social', 'publicar', '--cuentas', 'youtube', '--archivo', self.clip,
                                '--texto=- empieza con guion', '--tipo', 'reel', '--titulo-yt=Un titulo', *extra)

    def test_el_ensayo_sale_con_2_y_no_toca_la_red(self):
        codigo, dato, _ = self.publicar('--estado', 'published')
        self.assertEqual(codigo, 2)
        self.assertFalse(dato['confirmado'])
        self.assertEqual(dato['cuerpo']['youtubePostDetails'], {'title': 'Un titulo', 'type': 'short'})
        self.assertEqual(dato['cuerpo']['summary'], '- empieza con guion')
        self.assertEqual(dato['cuerpo']['userId'], '{GHL_USER_ID}')
        # El accountId entero no se imprime en el ensayo: lleva el id de la subcuenta.
        self.assertNotIn(LOCATION, json.dumps(dato['cuerpo']['accountIds']))
        self.assertEqual(self.pedidos, [])

    def test_programado_con_hora_local_va_en_utc(self):
        self.env['GHL_USER_ID'] = ''
        codigo, dato, _ = self.publicar('--estado', 'scheduled', '--fecha', '2026-12-05T18:30:00-03:00')
        self.assertEqual(codigo, 2)
        self.assertEqual(dato['cuerpo']['scheduleDate'], '2026-12-05T21:30:00.000Z')
        self.assertEqual(dato['cuerpo']['userId'], '(falta GHL_USER_ID)')

    def test_confirmado_sin_autor_sale_con_3(self):
        self.env['GHL_USER_ID'] = ''
        codigo, _, errores = self.publicar('--estado', 'published', '--confirmar')
        self.assertEqual(codigo, 3)
        self.assertIn('GHL_USER_ID', errores)
        self.assertEqual(self.pedidos, [])

    def test_confirmado_sube_el_archivo_y_crea_el_post(self):
        self.respuestas = [
            RespuestaFalsa(201, {'url': 'https://cdn.ejemplo.com/clip.mp4'}),
            RespuestaFalsa(201, {'results': {'post': {'_id': 'post-1'}}}),
        ]
        codigo, dato, _ = self.publicar('--estado', 'published', '--confirmar')
        self.assertEqual(codigo, 0)
        self.assertEqual(dato['id'], 'post-1')
        self.assertTrue(self.pedidos[0]['url'].endswith('/medias/upload-file'))
        cuerpo = self.pedidos[1]['json']
        self.assertEqual(cuerpo['accountIds'], [f'{LOCATION}_yt_1'])
        self.assertEqual(cuerpo['type'], 'reel')
        self.assertEqual(cuerpo['media'], [{'url': 'https://cdn.ejemplo.com/clip.mp4', 'type': 'video/mp4'}])

    def test_un_rechazo_de_la_api_sale_con_4(self):
        self.respuestas = [
            RespuestaFalsa(201, {'url': 'https://cdn.ejemplo.com/clip.mp4'}),
            RespuestaFalsa(422, {'message': 'youtubePostDetails.type must be : video, short'}),
        ]
        codigo, dato, errores = self.publicar('--estado', 'published', '--confirmar')
        self.assertEqual(codigo, 4)
        self.assertIsNone(dato)
        self.assertIn('no se creo nada', errores)

    def test_una_falla_del_servidor_sale_con_1_y_no_se_reintenta(self):
        self.respuestas = [
            RespuestaFalsa(201, {'url': 'https://cdn.ejemplo.com/clip.mp4'}),
            RespuestaFalsa(502, {'message': 'bad gateway'}),
            RespuestaFalsa(201, {'results': {'post': {'_id': 'post-duplicado'}}}),
        ]
        codigo, _, errores = self.publicar('--estado', 'published', '--confirmar')
        self.assertEqual(codigo, 1)
        self.assertNotIn('no se creo nada', errores)
        self.assertEqual(len(self.pedidos), 2)

    def test_sin_id_se_rescata_del_listado(self):
        self.respuestas = [
            RespuestaFalsa(201, {'url': 'https://cdn.ejemplo.com/clip.mp4'}),
            RespuestaFalsa(201, {}),
            RespuestaFalsa(200, {'results': {'accounts': CUENTAS}}),
            RespuestaFalsa(200, {'results': {'posts': [
                {'_id': 'post-rescatado', 'summary': '- empieza con guion', 'platform': 'youtube', 'createdAt': '2026-12-01'},
            ]}}),
        ]
        codigo, dato, _ = self.publicar('--estado', 'published', '--confirmar')
        self.assertEqual(codigo, 0)
        self.assertEqual(dato['id'], 'post-rescatado')
        self.assertTrue(dato['rescatado'])

    def test_una_cuenta_que_no_esta_en_el_mapa_es_un_error_de_uso(self):
        codigo, _, errores = self.correr('social', 'publicar', '--cuentas', 'linkedin', '--texto=x')
        self.assertEqual(codigo, 1)
        self.assertIn('no figura en GHL_SOCIAL_ACCOUNTS', errores)

    def test_un_comando_mal_escrito_sale_con_1_y_no_con_2(self):
        codigo, _, _ = self.correr('social', 'publicar', '--estado', 'otro')
        self.assertEqual(codigo, 1)

    def test_programado_sin_fecha_es_un_error_de_uso(self):
        codigo, _, errores = self.publicar('--estado', 'scheduled')
        self.assertEqual(codigo, 1)
        self.assertIn('--fecha', errores)


class TestListarYMedia(ConSesionFalsa):

    def test_listar_lee_la_fecha_sin_zona_en_la_zona_de_trabajo(self):
        self.respuestas = [RespuestaFalsa(200, {'results': {'posts': [
            {'_id': 'p1', 'platform': 'tiktok', 'status': 'scheduled', 'scheduleDate': '2026-12-02T15:00:00.000Z', 'summary': 'hola'},
        ]}})]
        codigo, dato, _ = self.correr_json('social', 'listar', '--desde', '2026-12-01', '--hasta', '2026-12-07')
        self.assertEqual(codigo, 0)
        self.assertEqual(dato['total'], 1)
        self.assertFalse(dato['parcial'])
        cuerpo = self.pedidos[0]['json']
        self.assertEqual(cuerpo['fromDate'], '2026-12-01T00:00:00.000Z')
        self.assertEqual(cuerpo['limit'], '100')

    def test_media_subir_ensaya_y_despues_sube(self):
        with tempfile.TemporaryDirectory() as carpeta:
            archivo = Path(carpeta) / 'foto.png'
            archivo.write_bytes(b'png')
            codigo, dato, _ = self.correr_json('media', 'subir', archivo)
            self.assertEqual((codigo, dato['cuerpo']['content_type']), (2, 'image/png'))
            self.respuestas = [RespuestaFalsa(200, {'fileUrl': 'https://cdn.ejemplo.com/foto.png'})]
            codigo, dato, _ = self.correr_json('media', 'subir', archivo, '--confirmar')
            self.assertEqual((codigo, dato['url']), (0, 'https://cdn.ejemplo.com/foto.png'))


class TestTransporte(ConSesionFalsa):

    def test_una_lectura_se_reintenta_ante_429_y_500(self):
        self.respuestas = [
            RespuestaFalsa(429, {'error': 'x'}, {'Retry-After': '1'}),
            RespuestaFalsa(500, {'error': 'x'}),
            RespuestaFalsa(200, {'results': {'accounts': CUENTAS}}),
        ]
        self.assertEqual(len(self.cli.social_accounts()), 4)
        self.assertEqual(len(self.pedidos), 3)

    def test_crear_un_post_se_reintenta_ante_429_y_no_ante_500(self):
        self.respuestas = [
            RespuestaFalsa(429, {'error': 'x'}),
            RespuestaFalsa(201, {'results': {'post': {'_id': 'p1'}}}),
        ]
        self.assertEqual(self.cli.social_post_create(['a'], 'texto', estado='draft')['id'], 'p1')
        self.respuestas = [RespuestaFalsa(500, {'error': 'x'}), RespuestaFalsa(201, {'results': {'post': {'_id': 'p2'}}})]
        with self.assertRaises(ghl_client.GhlError) as atrapado:
            self.cli.social_post_create(['a'], 'texto', estado='draft')
        self.assertEqual(atrapado.exception.status, 500)
        self.assertEqual(len(self.respuestas), 1)


class TestNegocio(unittest.TestCase):

    def test_el_dia_se_decide_en_la_zona_de_trabajo(self):
        from datetime import timedelta
        menos_tres = timezone(timedelta(hours=-3))
        posts = [
            {'status': 'published', 'platform': 'TikTok', 'publishedAt': '2026-12-03T01:30:00Z'},
            {'status': 'scheduled', 'platform': 'youtube', 'scheduleDate': '2026-12-02T15:00:00Z'},
            {'status': 'draft', 'platform': 'youtube'},
        ]
        resumen = ghl_negocio.publicaciones_dia(posts, '2026-12-02', tz=menos_tres)
        self.assertEqual(resumen['total'], 2)
        self.assertEqual(resumen['por_plataforma']['tiktok']['horas'], ['22:30'])
        self.assertEqual(resumen['otro_estado'], {'draft': 1})
        self.assertEqual(resumen['piezas'], 1)

    def test_un_dia_mal_escrito_levanta(self):
        with self.assertRaises(ValueError):
            ghl_negocio.publicaciones_dia([], '02/12/2026')


if __name__ == '__main__':
    unittest.main()
