"""Pruebas de la escena de cada clip en pantalla.json y de que no cambia la huella de ningún render.

Correr:  python tools/clips/test_pantalla_escena.py
Necesita numpy y OpenCV. No necesita ffmpeg ni ningún video: la medida de la escena (trailer.escena_de),
el par y las ventanas se reemplazan por dobles, y montar.py corre en --dry-run con ffprobe simulado.
"""

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import montar  # noqa: E402
import pantalla  # noqa: E402

sys.path.insert(0, str(HERE.parent / 'trailer'))
import trailer  # noqa: E402

INFO = {'ancho': 1080, 'alto': 1920, 'duracion': 900.0}
CAMARA = {'escena': 'completa', 'toma': 'camara', 'imagen': {'x': 0, 'y': 0, 'ancho': 1080, 'alto': 1920},
          'cara': (552, 1174), 'recorte': None}
PANTALLA = {'escena': 'completa', 'toma': 'pantalla', 'imagen': {'x': 0, 'y': 0, 'ancho': 1080, 'alto': 1872},
            'cara': (540, 1664), 'recorte': None}
SIN_CARA = {'escena': 'completa', 'toma': None, 'imagen': {'x': 0, 'y': 0, 'ancho': 1080, 'alto': 1920},
            'cara': None, 'recorte': None}

PAR = {'vertical': 'v', 'horizontal': 'h', 'huella_vertical': 'hv', 'huella_horizontal': 'hh',
       'horizontal_medidas': [2560, 1440], 'panel_alto': 812,
       'ventana_nativa': {'x': 752, 'y': 0, 'ancho': 1742, 'alto': 1310, 'escala': 0.62, 'correlacion': 0.9,
                          'coincidencias': 3},
       'desfase': 0.112, 'desfase_detalle': {}, 'version': pantalla.VERSION}


def ventana(rangos):
    return {'huella_rangos': pantalla.huella_de_rangos(rangos), 'pedido': None, 'cuadros': 20,
            'ventana': {'x': 100, 'y': 0, 'ancho': 1080, 'alto': 812}, 'recuadros': [], 'barra_de_tareas': None,
            'nueva': {'cubierto': 0.9, 'corte': 0.0, 'tapado': 0.0},
            'vertical': {'cubierto': 0.6, 'corte': 0.2, 'tapado': 0.0},
            'parches': [], 'tapas': [], 'modo': 'pantalla', 'motivo': 'la vertical corta la pantalla'}


class Carpeta(unittest.TestCase):
    """Una carpeta de clips con su plan y una grabación vertical vacía."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.vertical = self.dir / '13-10 20-52-vertical.mkv'
        self.vertical.write_bytes(b'')
        self.momentos = [
            {'inicio': 260.4, 'fin': 278.0, 'titulo': 'uno'},
            {'inicio': 397.5, 'fin': 424.6, 'titulo': 'dos', 'tramos': [[397.5, 410.0], [415.0, 424.6]]},
            {'inicio': 500.0, 'fin': 520.0, 'titulo': 'fuera', 'incluido': False},
        ]
        self.escribir_plan()

    def escribir_plan(self):
        plan = {'video': self.vertical.as_posix(), 'slug': 'prueba', 'momentos': self.momentos}
        (self.dir / 'momentos.json').write_text(json.dumps(plan), encoding='utf-8')

    def leer(self):
        return json.loads((self.dir / 'pantalla.json').read_text(encoding='utf-8'))

    def escribir(self, datos):
        (self.dir / 'pantalla.json').write_text(json.dumps(datos), encoding='utf-8')

    def correr(self, *extra, escena=CAMARA, horizontal=None, analizar=None):
        """pantalla.main() con dobles; devuelve (codigo, llamadas a escena_de)."""
        llamadas = []

        def escena_de(video, info, rangos=None, imagen=None):
            llamadas.append([tuple(r) for r in rangos])
            if isinstance(escena, Exception):
                raise escena
            return dict(escena)

        argv = ['pantalla.py', '--plan', str(self.dir / 'momentos.json'), *extra]
        with mock.patch.object(sys, 'argv', argv), \
                mock.patch.object(pantalla, 'sondear', lambda v: dict(INFO)), \
                mock.patch.object(trailer, 'escena_de', escena_de), \
                mock.patch.object(pantalla, 'horizontal_de', lambda v: horizontal), \
                mock.patch.object(pantalla, 'medir_par', lambda v, h: {**PAR, 'horizontal': Path(h).resolve().as_posix()}), \
                mock.patch.object(pantalla, 'analizar_clip', analizar or (lambda par, rangos, pedido=None: ventana(rangos))), \
                mock.patch.object(pantalla, 'huella_de_archivo', lambda ruta: 'hv' if 'vertical' in str(ruta) else 'hh'), \
                mock.patch.object(pantalla, 'tapados_de_edicion', lambda h: []), \
                contextlib.redirect_stderr(io.StringIO()):
            codigo = pantalla.main()
        return codigo, llamadas


class SinGemela(Carpeta):
    def test_mide_la_escena_de_cada_clip_en_sus_tramos(self):
        codigo, llamadas = self.correr()
        self.assertEqual(codigo, 0)
        datos = self.leer()
        self.assertIsNone(datos['par'])
        self.assertEqual(datos['motivo'], 'no hay grabación horizontal gemela de 13-10 20-52-vertical.mkv')
        self.assertEqual(llamadas, [[(260.4, 278.0)], [(397.5, 410.0), (415.0, 424.6)]])
        self.assertEqual(sorted(datos['clips']), ['1', '2'])
        self.assertEqual(datos['clips']['1'], {
            'escena': 'camara',
            'camara': {'imagen': {'x': 0, 'y': 0, 'ancho': 1080, 'alto': 1920}, 'cara_x': 552, 'menton_y': 1174},
            'huella_escena': pantalla.huella_de_escena([(260.4, 278.0)]),
        })

    def test_pantalla_y_camara(self):
        self.correr(escena=PANTALLA)
        self.assertEqual(self.leer()['clips']['1'], {'escena': 'pantalla',
                                                     'huella_escena': pantalla.huella_de_escena([(260.4, 278.0)])})

    def test_sin_cara_a_cuadro_lleno_no_hay_escena_y_lo_dice(self):
        self.correr(escena=SIN_CARA)
        clip = self.leer()['clips']['1']
        self.assertIsNone(clip['escena'])
        self.assertIn('no se midió la cara', clip['escena_motivo'])
        self.assertNotIn('camara', clip)

    def test_una_medida_que_falla_no_frena_el_analisis(self):
        codigo, _ = self.correr(escena=RuntimeError('ffmpeg no pudo leer el video'))
        self.assertEqual(codigo, 0)
        clip = self.leer()['clips']['2']
        self.assertIsNone(clip['escena'])
        self.assertIn('ffmpeg no pudo leer el video', clip['escena_motivo'])

    def test_la_segunda_corrida_no_vuelve_a_medir(self):
        self.correr()
        primera = self.leer()
        _, llamadas = self.correr()
        self.assertEqual(llamadas, [])
        self.assertEqual(self.leer(), primera)

    def test_si_cambian_los_tramos_se_vuelve_a_medir_solo_ese_clip(self):
        self.correr()
        self.momentos[0]['fin'] = 279.0
        self.escribir_plan()
        _, llamadas = self.correr(escena=PANTALLA)
        self.assertEqual(llamadas, [[(260.4, 279.0)]])
        self.assertEqual(self.leer()['clips']['1']['escena'], 'pantalla')
        self.assertEqual(self.leer()['clips']['2']['escena'], 'camara')


class ConGemela(Carpeta):
    def setUp(self):
        super().setUp()
        self.horizontal = self.dir / '13-10 20-52.mkv'
        self.horizontal.write_bytes(b'')

    def test_la_ventana_y_la_escena_van_juntas_y_la_huella_de_la_ventana_no_cambia(self):
        self.correr(horizontal=self.horizontal)
        clip = self.leer()['clips']['1']
        self.assertEqual(clip['modo'], 'pantalla')
        self.assertEqual(clip['escena'], 'camara')
        # The window hash before the scene existed (pantalla.py at 4948ed0), and the same VERSION.
        self.assertEqual(pantalla.VERSION, 4)
        self.assertEqual(clip['huella_rangos'], 'dd39b1c43d9d63f7')
        self.assertEqual(pantalla.huella_de_rangos([(10.0, 22.5), (30.25, 41.0)]), '88a1054140093dc3')

    def test_la_segunda_corrida_no_mide_nada(self):
        self.correr(horizontal=self.horizontal)
        primera = self.leer()

        def no_analizar(*_a, **_k):
            raise AssertionError('la ventana no cambió')

        _, llamadas = self.correr(horizontal=self.horizontal, analizar=no_analizar)
        self.assertEqual(llamadas, [])
        self.assertEqual(self.leer(), primera)

    def test_un_par_nuevo_vuelve_a_medir_las_ventanas_y_conserva_la_escena(self):
        self.correr(horizontal=self.horizontal)
        datos = self.leer()
        datos['par']['version'] = pantalla.VERSION - 1
        self.escribir(datos)
        _, llamadas = self.correr(horizontal=self.horizontal)
        self.assertEqual(llamadas, [])
        self.assertEqual(self.leer()['clips']['1']['escena'], 'camara')
        self.assertEqual(self.leer()['clips']['1']['modo'], 'pantalla')

    def test_solo_escena_no_toca_el_par_ni_las_ventanas(self):
        rangos = [(260.4, 278.0)]
        antes = {'par': dict(PAR), 'motivo': None, 'clips': {'1': {**ventana(rangos), 'tapados': [], 'tapados_vertical': []}}}
        self.escribir(antes)
        codigo, llamadas = self.correr('--solo-escena', horizontal=self.horizontal,
                                       analizar=lambda *a, **k: self.fail('--solo-escena no analiza ventanas'))
        self.assertEqual(codigo, 0)
        # Clip 2 has no window yet: it is left for a full run, not given an entry by the scene.
        self.assertEqual(llamadas, [rangos])
        despues = self.leer()
        self.assertEqual(despues['par'], antes['par'])
        self.assertEqual(sorted(despues['clips']), ['1'])
        sin_escena = {c: v for c, v in despues['clips']['1'].items() if c not in pantalla.CLAVES_ESCENA}
        self.assertEqual(sin_escena, antes['clips']['1'])
        self.assertEqual(despues['clips']['1']['escena'], 'camara')


class SoloEscenaSinArchivo(Carpeta):
    def test_crea_el_archivo_sin_par_y_con_la_escena(self):
        codigo, llamadas = self.correr('--solo-escena', '--momento', '2')
        self.assertEqual(codigo, 0)
        self.assertEqual(llamadas, [[(397.5, 410.0), (415.0, 424.6)]])
        datos = self.leer()
        self.assertEqual((datos['par'], datos['motivo'], sorted(datos['clips'])), (None, None, ['2']))

    def test_un_archivo_que_no_se_lee_no_se_pisa(self):
        (self.dir / 'pantalla.json').write_text('{roto', encoding='utf-8')
        codigo, llamadas = self.correr('--solo-escena')
        self.assertEqual((codigo, llamadas), (1, []))
        self.assertEqual((self.dir / 'pantalla.json').read_text(encoding='utf-8'), '{roto')


class HuellaDeMontar(unittest.TestCase):
    """La huella con la que montar.py decide si rehace un clip es la misma con y sin la escena en pantalla.json."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.video = self.dir / 'grabacion-vertical.mkv'
        self.video.write_bytes(b'')
        self.horizontal = self.dir / 'grabacion.mkv'
        self.horizontal.write_bytes(b'')
        palabras = [{'texto': f'palabra{i}', 'inicio': round(1.0 + i * 0.4, 2), 'fin': round(1.3 + i * 0.4, 2)}
                    for i in range(22)]
        (self.dir / 'palabras.json').write_text(json.dumps({'segmentos': [{'palabras': palabras}]}), encoding='utf-8')
        momento = {'inicio': 1.0, 'fin': 9.5, 'titulo': 'Un clip', 'llamado': False, 'marca_agua': False,
                   'musica': False}
        plan = {'video': self.video.as_posix(), 'slug': 'prueba', 'momentos': [momento]}
        (self.dir / 'momentos.json').write_text(json.dumps(plan), encoding='utf-8')
        self.rangos = [(1.0, 9.5)]

    def huella(self, datos_pantalla):
        if datos_pantalla is None:
            (self.dir / 'pantalla.json').unlink(missing_ok=True)
        else:
            (self.dir / 'pantalla.json').write_text(json.dumps(datos_pantalla), encoding='utf-8')
        huellas = []
        real = montar.huella

        def anotar(*args):
            valor = real(*args)
            huellas.append(valor)
            return valor

        argv = ['montar.py', '--plan', str(self.dir / 'momentos.json'), '--salida', str(self.dir), '--dry-run']
        with mock.patch.object(sys, 'argv', argv), mock.patch.object(montar, 'huella', anotar), \
                mock.patch.object(montar, 'elegir_pista', lambda v: (0, [])), \
                mock.patch.object(montar, 'cuadros_de', lambda v: 60.0), \
                mock.patch.object(montar, 'rango_de', lambda v: ('tv', None)), \
                mock.patch.object(montar, 'encuadre_de', lambda v: (None, None)), \
                contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(montar.main(), 0)
        # The hash of the clip and, for a plan without an explicit call, the one the panel gave it before the catalogue.
        self.assertIn(len(huellas), (1, 2))
        return tuple(huellas)

    def escena(self):
        return {'escena': 'camara', 'huella_escena': pantalla.huella_de_escena(self.rangos),
                'camara': {'imagen': {'x': 0, 'y': 0, 'ancho': 1080, 'alto': 1920}, 'cara_x': 552, 'menton_y': 1174}}

    def test_sin_gemela(self):
        sin = {'par': None, 'motivo': 'no hay grabación horizontal gemela', 'clips': {}}
        con = {**sin, 'clips': {'1': self.escena()}}
        self.assertEqual(self.huella(con), self.huella(sin))
        self.assertEqual(self.huella(con), self.huella(None))

    def test_con_la_ventana_de_la_horizontal(self):
        par = {**PAR, 'horizontal': self.horizontal.as_posix()}
        clip = {**ventana(self.rangos), 'tapados': [], 'tapados_vertical': []}
        sin = {'par': par, 'motivo': None, 'clips': {'1': clip}}
        con = {'par': par, 'motivo': None, 'clips': {'1': {**clip, **self.escena()}}}
        self.assertEqual(self.huella(con), self.huella(sin))
        # The window does enter the hash: the comparison above would see a change.
        self.assertNotEqual(self.huella(sin), self.huella(None))

    def test_la_vertical_tal_cual(self):
        clip = {'huella_rangos': pantalla.huella_de_rangos(self.rangos), 'pedido': None, 'modo': 'vertical',
                'motivo': 'la vertical ya muestra la pantalla', 'tapados': [], 'tapados_vertical': []}
        sin = {'par': dict(PAR), 'motivo': None, 'clips': {'1': clip}}
        con = {'par': dict(PAR), 'motivo': None, 'clips': {'1': {**clip, 'escena': 'pantalla',
                                                                 'huella_escena': 'x'}}}
        self.assertEqual(self.huella(con), self.huella(sin))


if __name__ == '__main__':
    unittest.main()
