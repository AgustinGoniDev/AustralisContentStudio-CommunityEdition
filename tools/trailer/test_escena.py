"""Pruebas de la escena de una grabación vertical (trailer.escena_de) y de que reel.py fuente no cambió.

Correr:  python tools/trailer/test_escena.py
Necesita numpy y OpenCV (las dependencias de las herramientas de video). No necesita ffmpeg ni ningún video:
lo que lee video se reemplaza por dobles.

`reel.py fuente` prepara la fuente de un reel. Su escena salió de cmd_fuente a trailer.escena_de; la clase
ReelFuenteIgual corre cmd_fuente con la lectura de video, la codificación y el ajuste del sonido simulados, y
compara encuadre.json y el filtro de ffmpeg con lo que daba el código anterior a ese cambio, corrido con los
mismos dobles.
"""

import argparse
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import trailer  # noqa: E402
import persona  # noqa: E402  tools/animar, on the path through trailer

sys.path.insert(0, str(HERE.parent / 'reel'))
import reel  # noqa: E402

VERTICAL = {'ancho': 1080, 'alto': 1920, 'fps': 60.0, 'duracion': 112.5, 'audio': True}


def zonas(cajas):
    """What persona.detectar_caras returns for these median face boxes, one block each."""
    return [{'desde': i * 2.0, 'hasta': i * 2.0 + 2, 'zona': c, 'cara': c} for i, c in enumerate(cajas)]


def con_caras(cajas):
    """Patches the face model: None means the model is not there."""
    if cajas is None:
        return mock.patch.object(persona, 'MODELO_CARA', Path(tempfile.gettempdir()) / 'no-existe-yunet.onnx')
    return mock.patch.object(persona, 'detectar_caras', lambda *a, **k: zonas(cajas))


class EnRangos(unittest.TestCase):
    def test_cuenta_solo_dentro_de_los_tramos(self):
        rangos = [(10.0, 20.0), (50.0, 60.0)]
        self.assertEqual(trailer.en_rangos(rangos, 0.0), 10.0)
        self.assertEqual(trailer.en_rangos(rangos, 0.25), 15.0)
        self.assertEqual(trailer.en_rangos(rangos, 0.5), 20.0)
        self.assertEqual(trailer.en_rangos(rangos, 0.75), 55.0)
        self.assertEqual(trailer.en_rangos(rangos, 1.0), 60.0)


class DetectarImagen(unittest.TestCase):
    def segundos(self, rangos):
        pedidos = []

        def correr(comando, **_):
            pedidos.append(float(comando[comando.index('-ss') + 1]))
            return subprocess.CompletedProcess(comando, 0, '', '[Parsed_cropdetect] crop=1080:1344:0:270\n')

        with mock.patch.object(trailer.subprocess, 'run', correr):
            caja = trailer.detectar_imagen('v.mkv', VERTICAL, rangos)
        self.assertEqual(caja, {'x': 0, 'y': 270, 'ancho': 1080, 'alto': 1344})
        return pedidos

    def test_sin_rangos_mira_el_video_entero_como_antes(self):
        self.assertEqual(self.segundos(None), [float(f'{112.5 * k / 7:.2f}') for k in range(1, 7)])

    def test_con_rangos_mira_dentro_de_los_tramos_del_clip(self):
        pedidos = self.segundos([(260.4, 278.0), (300.0, 310.0)])
        self.assertEqual(len(pedidos), 6)
        for t in pedidos:
            self.assertTrue(260.4 <= t <= 278.0 or 300.0 <= t <= 310.0, t)


class PersonaPorTramo(unittest.TestCase):
    """persona.detectar_caras: el video entero como siempre; con `desde`, un tramo, con los tiempos del video."""

    def correr(self, desde=None, duracion=4.0):
        comandos = []
        cuadro = 640 * 1138 * 3

        def correr(comando, **_):
            comandos.append(comando)
            return subprocess.CompletedProcess(comando, 0, b'\0' * cuadro * 8, b'')

        detector = mock.Mock()
        detector.detect.return_value = (1, np.array([[100.0, 200.0, 50.0, 60.0, 0.9]]))
        with mock.patch.object(persona.subprocess, 'run', correr), \
                mock.patch('cv2.FaceDetectorYN.create', return_value=detector):
            if desde is None:
                resultado = persona.detectar_caras('v.mkv', 1080, 1920, duracion)
            else:
                resultado = persona.detectar_caras('v.mkv', 1080, 1920, duracion, desde=desde)
        return comandos[0], resultado

    def test_sin_desde_el_comando_y_los_tiempos_no_cambian(self):
        comando, resultado = self.correr(duracion=4)
        self.assertEqual(comando[:6], ['ffmpeg', '-v', 'error', '-i', 'v.mkv', '-an'])
        self.assertEqual([(z['desde'], z['hasta']) for z in resultado], [(0.0, 2.0), (2.0, 4)])
        self.assertIs(type(resultado[-1]['hasta']), int)

    def test_con_desde_lee_el_tramo_y_corre_los_tiempos(self):
        comando, resultado = self.correr(desde=260.4)
        self.assertEqual(comando[3:9], ['-ss', '260.400', '-t', '4.000', '-i', 'v.mkv'])
        self.assertEqual([(z['desde'], z['hasta']) for z in resultado], [(260.4, 262.4), (262.4, 264.4)])
        self.assertEqual(resultado[0]['cara'], resultado[1]['cara'])


class DetectarCara(unittest.TestCase):
    """detectar_cara da lo mismo que antes del cambio: la mediana de las caras de cada bloque."""

    @staticmethod
    def antes(cajas):
        # The body of trailer.detectar_cara before escena_de, after persona.detectar_caras.
        caras = [z['cara'] for z in zonas(cajas) if z.get('cara')]
        if not caras:
            return None
        centro = float(np.median([c[0] + c[2] / 2 for c in caras]))
        menton = float(np.median([c[1] + c[3] * (1 - trailer.MENTON) for c in caras]))
        return round(centro), round(menton)

    def test_igual_que_antes(self):
        for cajas in ([[400, 560, 300, 470]], [[400, 560, 300, 470], [420, 580, 296, 466], [410, 570, 310, 480]],
                      [[0, 1400, 200, 300], [880, 1500, 200, 310]], []):
            with self.subTest(cajas=cajas), con_caras(cajas):
                self.assertEqual(trailer.detectar_cara('v.mkv', VERTICAL), self.antes(cajas))

    def test_sin_el_modelo_no_hay_cara(self):
        with con_caras(None):
            self.assertIsNone(trailer.detectar_cara('v.mkv', VERTICAL))
            self.assertIsNone(trailer.caras_de('v.mkv', VERTICAL, [(1.0, 5.0)]))

    def test_con_rangos_pide_cada_tramo(self):
        pedidos = []

        def detectar(video, ancho, alto, duracion, desde=None):
            pedidos.append((duracion, desde))
            return zonas([[400, 560, 300, 470]])

        with mock.patch.object(persona, 'detectar_caras', detectar):
            caras = trailer.caras_de('v.mkv', VERTICAL, [(10.0, 20.0), (50.0, 55.5)])
        self.assertEqual(pedidos, [(10.0, 10.0), (5.5, 50.0)])
        self.assertEqual(len(caras), 2)


class EscenaDe(unittest.TestCase):
    def escena(self, imagen, cajas, rangos=None):
        with mock.patch.object(trailer, 'detectar_imagen', lambda *a, **k: dict(imagen)), con_caras(cajas):
            return trailer.escena_de('v.mkv', VERTICAL, rangos)

    def test_camara_entre_franjas(self):
        e = self.escena({'x': 0, 'y': 270, 'ancho': 1080, 'alto': 1344}, [[400, 560, 300, 470]])
        self.assertEqual((e['escena'], e['toma']), ('camara', 'camara'))
        self.assertEqual(e['recorte'], [756, 1344, 172, 270])
        self.assertEqual(e['cara'], (550, 974))

    def test_camara_entre_franjas_sin_el_modelo_sigue_siendo_camara(self):
        e = self.escena({'x': 0, 'y': 568, 'ancho': 1080, 'alto': 816}, None)
        self.assertEqual((e['escena'], e['toma'], e['cara']), ('camara', 'camara', None))
        self.assertEqual(e['recorte'], [460, 816, 310, 568])

    def test_camara_a_cuadro_lleno_con_la_cara_arriba(self):
        # The REA trailer source: the camera fills the frame, the face starts at y=399.
        e = self.escena({'x': 0, 'y': 0, 'ancho': 1080, 'alto': 1920}, [[330, 399, 440, 878]] * 3)
        self.assertEqual((e['escena'], e['toma'], e['recorte']), ('completa', 'camara', None))

    def test_pantalla_arriba_y_camara_abajo(self):
        # The 13-10 20-52 recording: the face starts at about y=1180, under the screen panel (row 813).
        e = self.escena({'x': 0, 'y': 0, 'ancho': 1080, 'alto': 1872}, [[420, 1183, 240, 550], [430, 1160, 236, 540]])
        self.assertEqual((e['escena'], e['toma'], e['recorte']), ('completa', 'pantalla', None))

    def test_el_borde_es_donde_termina_el_panel_de_la_pantalla(self):
        borde = round(1920 * trailer.DEBAJO_DE_LA_PANTALLA)
        self.assertEqual(borde, 813)
        lleno = {'x': 0, 'y': 0, 'ancho': 1080, 'alto': 1920}
        self.assertEqual(self.escena(lleno, [[400, borde, 300, 400]])['toma'], 'pantalla')
        self.assertEqual(self.escena(lleno, [[400, borde - 1, 300, 400]])['toma'], 'camara')

    def test_cuadro_lleno_sin_cara_no_se_sabe(self):
        lleno = {'x': 0, 'y': 0, 'ancho': 1080, 'alto': 1920}
        self.assertIsNone(self.escena(lleno, None)['toma'])
        self.assertIsNone(self.escena(lleno, [])['toma'])

    def test_una_imagen_a_mano_no_se_mide(self):
        with mock.patch.object(trailer, 'detectar_imagen', side_effect=AssertionError('no se mide')), con_caras([]):
            e = trailer.escena_de('v.mkv', VERTICAL, imagen={'x': 0, 'y': 280, 'ancho': 1080, 'alto': 1340})
        self.assertEqual((e['escena'], e['recorte']), ('camara', [754, 1340, 163, 280]))


# What reel.py fuente gave before the scene moved to trailer.escena_de, with the same doubles as ReelFuenteIgual.correr:
# (escena, recorte, cara_x, menton_y, sello.zoom, the -filter_complex of ffmpeg).
ESCALA = 'scale=1080:1920:flags=lanczos:in_range=tv:out_range=limited,setsar=1'
ANTES = {
    'a_mano': ('camara', [754, 1340, 173, 280], 540, 994, 1.0,
               f'[0:v:0]setpts=PTS+0.008333/TB,fps=30,crop=754:1340:173:280,{ESCALA}[v];[0:a:0]aresample=48000[a]'),
    'alta_angosta': ('completa', None, 400, 764, 1.0,
                     f'[0:v:0]setpts=PTS+0.008333/TB,fps=30,{ESCALA}[v];[0:a:0]aresample=48000[a]'),
    'camara_cara_al_borde': ('camara', [732, 1300, 40, 300], 89, 685, 1.0,
                             f'[0:v:0]setpts=PTS+0.008333/TB,fps=30,crop=732:1300:40:300,{ESCALA}[v];'
                             '[0:a:0]aresample=48000[a]'),
    'camara_cara_zoom': ('camara', [726, 1292, 202, 298], 540, 1028, 1.0402,
                         f'[0:v:0]setpts=PTS/1.1+0.008333/TB,fps=30,crop=726:1292:202:298,{ESCALA},eq=saturation=1.05[v];'
                         '[0:a:0]aresample=48000,atempo=1.1[a]'),
    'camara_sin_caras': ('camara', [460, 816, 310, 568], 540, None, 1.0,
                         f'[0:v:0]setpts=PTS+0.008333/TB,fps=30,crop=460:816:310:568,{ESCALA}[v];[0:a:0]aresample=48000[a]'),
    'camara_sin_modelo': ('camara', [460, 816, 310, 568], 540, None, 1.0,
                          f'[0:v:0]setpts=PTS+0.008333/TB,fps=30,crop=460:816:310:568,{ESCALA}[v];[0:a:0]aresample=48000[a]'),
    'completa_cara_zoom': ('completa', [1038, 1846, 23, 53], 602, 1369, 1.0401,
                           f'[0:v:0]setpts=PTS+0.008333/TB,fps=30,crop=1038:1846:23:53,{ESCALA}[v];[0:a:0]aresample=48000[a]'),
    'completa_menton_bajo': ('completa', None, 600, 1778, 1.0,
                             f'[0:v:0]setpts=PTS+0.008333/TB,fps=30,{ESCALA}[v];[0:a:0]aresample=48000[a]'),
}

ESCENARIOS = {
    'camara_cara_zoom': ({'x': 0, 'y': 270, 'ancho': 1080, 'alto': 1344},
                         [[400, 560, 300, 470], [420, 580, 296, 466], [410, 570, 310, 480]],
                         {'zoom': 1.04, 'saturacion': 1.05, 'velocidad': 1.1}),
    'camara_sin_modelo': ({'x': 0, 'y': 568, 'ancho': 1080, 'alto': 816}, None, {}),
    'camara_sin_caras': ({'x': 0, 'y': 568, 'ancho': 1080, 'alto': 816}, [], {'zoom': 1.06}),
    'camara_cara_al_borde': ({'x': 40, 'y': 300, 'ancho': 1001, 'alto': 1301}, [[0, 500, 200, 300]], {}),
    'completa_cara_zoom': ({'x': 0, 'y': 0, 'ancho': 1080, 'alto': 1872},
                           [[460, 990, 280, 430], [470, 1000, 270, 420]], {'zoom': 1.04}),
    'completa_menton_bajo': ({'x': 0, 'y': 0, 'ancho': 1080, 'alto': 1920}, [[460, 1400, 280, 430]], {'zoom': 1.08}),
    'alta_angosta': ({'x': 200, 'y': 100, 'ancho': 600, 'alto': 1700}, [[300, 500, 200, 300]], {}),
    'a_mano': (None, [[400, 560, 300, 470]], {'imagen': '0,280,1080,1340'}),
}


class ReelFuenteIgual(unittest.TestCase):
    """reel.py fuente con la escena de trailer.escena_de: el mismo encuadre.json y el mismo ffmpeg que antes."""

    def correr(self, imagen, cajas, flags):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        carpeta = Path(tmp.name)
        video = carpeta / 'grabacion-vertical.mkv'
        video.write_bytes(b'')
        comandos = []

        def codificar(comando, salida):
            comandos.append([str(c) for c in comando])
            Path(salida).write_bytes(b'')

        def sondear(ruta):
            return VERTICAL if str(ruta).endswith('.mkv') else {**VERTICAL, 'fps': 30.0, 'duracion': 5.0}

        args = argparse.Namespace(slug='prueba', video=str(video), variante=None, desde=5.0, hasta=11.0,
                                  velocidad=flags.get('velocidad'), saturacion=flags.get('saturacion'),
                                  temperatura=None, zoom=flags.get('zoom'), imagen=flags.get('imagen'), rehacer=True)
        medir = mock.patch.object(reel.trailer, 'detectar_imagen', lambda *a, **k: dict(imagen)) if imagen else \
            mock.patch.object(reel.trailer, 'detectar_imagen', side_effect=AssertionError('con --imagen no se mide'))
        with mock.patch.object(reel, 'carpeta', lambda slug, crear=False: carpeta), \
                mock.patch.object(reel.trailer, 'sondear', sondear), medir, \
                mock.patch.object(reel.trailer, 'codificar', codificar), \
                mock.patch.object(reel, 'conformar_sonido', lambda salida: None), \
                mock.patch.object(reel.trailer, 'hoja', lambda *a, **k: None), \
                mock.patch.object(reel.montar, 'rango_de', lambda v: ('tv', None)), \
                con_caras(cajas), mock.patch('builtins.print'):
            reel.cmd_fuente(args)
        encuadre = json.loads((carpeta / 'encuadre.json').read_text(encoding='utf-8'))
        return encuadre, comandos[0][comandos[0].index('-filter_complex') + 1]

    def test_igual_que_antes(self):
        for nombre, (imagen, cajas, flags) in ESCENARIOS.items():
            with self.subTest(nombre):
                encuadre, filtro_ffmpeg = self.correr(imagen, cajas, flags)
                escena, recorte, cara_x, menton_y, zoom, filtro_antes = ANTES[nombre]
                self.assertEqual((encuadre['escena'], encuadre['recorte'], encuadre['cara_x'], encuadre['menton_y'],
                                  encuadre['sello']['zoom']), (escena, recorte, cara_x, menton_y, zoom))
                self.assertEqual(filtro_ffmpeg, filtro_antes)
                self.assertNotIn('toma', encuadre)


if __name__ == '__main__':
    unittest.main()
