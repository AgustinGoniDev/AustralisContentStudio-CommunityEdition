"""Pruebas del sello de una variante: el chequeo, el filtro de color, el recorte del zoom, la música y la entrega.

Correr:  python tools/reel/test_sello.py
No necesita ffmpeg ni ningun video.
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sello  # noqa: E402
import variantes  # noqa: E402

SELLO = {'numero': 2, 'saturacion': 1.05, 'temperatura': 6100, 'zoom': 1.04}


class Validar(unittest.TestCase):
    def test_un_sello_completo_pasa_y_sin_sello_es_none(self):
        self.assertEqual(sello.validar(SELLO), SELLO)
        self.assertIsNone(sello.validar(None))

    def test_una_clave_de_mas_o_de_menos_es_un_error(self):
        with self.assertRaisesRegex(ValueError, 'sobran'):
            sello.validar(dict(SELLO, velocidad=1.1))
        with self.assertRaisesRegex(ValueError, 'faltan'):
            sello.validar({'numero': 1, 'saturacion': 1.0, 'temperatura': 6500})

    def test_fuera_de_rango_no_pasa_porque_dejaria_de_parecer_la_misma_camara(self):
        for clave, valor in (('saturacion', 1.4), ('temperatura', 4000), ('zoom', 1.2), ('zoom', 0.9)):
            with self.subTest(clave=clave), self.assertRaisesRegex(ValueError, clave):
                sello.validar(dict(SELLO, **{clave: valor}))

    def test_el_numero_es_un_entero_desde_uno(self):
        for numero in (0, 1.5, True, '2'):
            with self.subTest(numero=numero), self.assertRaisesRegex(ValueError, 'numero'):
                sello.validar(dict(SELLO, numero=numero))


class FiltroColor(unittest.TestCase):
    def test_neutro_no_escribe_ningun_filtro(self):
        self.assertIsNone(sello.filtro_color(1.0, 6500))
        self.assertIsNone(sello.filtro_color())

    def test_la_saturacion_va_con_eq_como_en_el_remix(self):
        self.assertEqual(sello.filtro_color(1.15), 'eq=saturation=1.15')

    def test_la_temperatura_conserva_la_luminosidad(self):
        self.assertEqual(sello.filtro_color(1.05, 6100), 'eq=saturation=1.05,colortemperature=temperature=6100:pl=1')
        self.assertEqual(sello.filtro_color(1.0, 6900), 'colortemperature=temperature=6900:pl=1')

    def test_el_tono_en_palabras(self):
        self.assertEqual([sello.tono(t) for t in (6100, 6500, 6900)], ['cálido', 'neutro', 'frío'])


class RecorteConZoom(unittest.TestCase):
    CAJA = (1080, 1920, 0, 0)

    def test_sin_zoom_queda_la_caja(self):
        self.assertEqual(sello.recorte_con_zoom(self.CAJA, 540, 1000, 1.0), self.CAJA)

    def test_el_menton_y_el_centro_de_la_cara_quedan_en_su_lugar(self):
        ancho, alto, x, y = sello.recorte_con_zoom(self.CAJA, 600, 1000, 1.08)
        self.assertEqual((ancho % 2, alto % 2), (0, 0))
        self.assertAlmostEqual(ancho / alto, 1080 / 1920, places=2)
        self.assertAlmostEqual((1000 - y) * 1920 / alto, 1000, delta=2)
        self.assertAlmostEqual((600 - x) * 1080 / ancho, 600, delta=2)

    def test_no_se_sale_de_la_caja(self):
        ancho, alto, x, y = sello.recorte_con_zoom(self.CAJA, 1075, 1915, 1.08)
        self.assertGreaterEqual(x, 0)
        self.assertGreaterEqual(y, 0)
        self.assertLessEqual(x + ancho, 1080)
        self.assertLessEqual(y + alto, 1920)

    def test_dentro_de_la_camara_entre_franjas(self):
        caja = (864, 1536, 108, 192)
        ancho, alto, x, y = sello.recorte_con_zoom(caja, 540, 1200, 1.04)
        self.assertTrue(108 <= x and x + ancho <= 108 + 864)
        self.assertTrue(192 <= y and y + alto <= 192 + 1536)


class NoAplicado(unittest.TestCase):
    ENCUADRE = {'velocidad': 1.12, 'sello': {'numero': 2, 'saturacion': 1.05, 'temperatura': 6100,
                                              'zoom_pedido': 1.04, 'zoom': 1.0401}}

    def test_la_fuente_que_lleva_el_sello_pasa(self):
        self.assertEqual(sello.no_aplicado({'velocidad': 1.12, 'sello': SELLO}, self.ENCUADRE), [])

    def test_otra_velocidad_o_un_sello_que_no_se_aplico_frenan_la_entrega(self):
        self.assertEqual(len(sello.no_aplicado({'velocidad': 1.1, 'sello': SELLO}, self.ENCUADRE)), 1)
        sin_sello = {'velocidad': 1.12}
        self.assertEqual(len(sello.no_aplicado({'velocidad': 1.12, 'sello': SELLO}, sin_sello)), 3)

    def test_un_zoom_pedido_que_fuente_no_pudo_aplicar_cuenta_como_aplicado(self):
        encuadre = {'velocidad': 1.12, 'sello': dict(self.ENCUADRE['sello'], zoom=1.0)}
        self.assertEqual(sello.no_aplicado({'velocidad': 1.12, 'sello': SELLO}, encuadre), [])

    def test_una_variante_sin_sello_solo_mira_la_velocidad(self):
        self.assertEqual(sello.no_aplicado({'velocidad': 1.1, 'sello': None}, {'velocidad': 1.1}), [])


class AjustesDeLaVariante(unittest.TestCase):
    def test_el_plan_trae_el_sello_y_se_valida(self):
        ajustes, por_defecto = variantes.ajustes_de({'velocidad': 1.12, 'sello': SELLO}, 'mid')
        self.assertEqual(ajustes['sello'], SELLO)
        self.assertNotIn('sello', por_defecto)
        with self.assertRaises(variantes.Parar):
            variantes.ajustes_de({'sello': dict(SELLO, zoom=1.5)}, 'mid')

    def test_una_clave_desconocida_sigue_siendo_un_error(self):
        with self.assertRaises(variantes.Parar):
            variantes.ajustes_de({'color': 'calido'}, 'mid')

    def test_una_variante_armada_conserva_su_sello_si_el_plan_no_trae(self):
        ajustes, por_defecto = variantes.ajustes_de({'velocidad': 1.12}, 'mid')
        ajustes, por_defecto = variantes.conservar_sello(ajustes, por_defecto, {'ajustes': {'sello': SELLO}})
        self.assertEqual(ajustes['sello'], SELLO)
        self.assertNotIn('sello', por_defecto)

    def test_un_sello_nuevo_del_plan_reemplaza_al_anterior(self):
        otro = dict(SELLO, numero=5, zoom=1.06)
        ajustes, por_defecto = variantes.ajustes_de({'sello': otro}, 'mid')
        ajustes, _ = variantes.conservar_sello(ajustes, por_defecto, {'ajustes': {'sello': SELLO}})
        self.assertEqual(ajustes['sello'], otro)


TEMA = {'tema': 'calma-01.mp3', 'biblioteca': 'Epidemic Sound Pro', 'licencia': 'Suscripción Pro',
        'url': None, 'inicio': 4.5}


class ValidarMusica(unittest.TestCase):
    def test_sin_elegir_apagada_o_un_tema(self):
        self.assertIsNone(sello.validar_musica(None))
        self.assertIs(sello.validar_musica(False), False)
        self.assertEqual(sello.validar_musica(TEMA), TEMA)

    def test_solo_el_tema_es_obligatorio_y_lo_demas_queda_en_none(self):
        self.assertEqual(sello.validar_musica({'tema': ' calma-01.mp3 '}),
                         {'tema': 'calma-01.mp3', 'biblioteca': None, 'licencia': None, 'url': None, 'inicio': None})

    def test_un_tema_es_un_nombre_de_archivo_sin_carpetas(self):
        for tema in ('', '../fuera.mp3', 'sub/calma.mp3', 'sub\\calma.mp3', None, 3):
            with self.subTest(tema=tema), self.assertRaisesRegex(ValueError, 'tema'):
                sello.validar_musica({'tema': tema})

    def test_una_clave_de_mas_o_un_inicio_negativo_no_pasan(self):
        with self.assertRaisesRegex(ValueError, 'sobran'):
            sello.validar_musica(dict(TEMA, volumen=3))
        with self.assertRaisesRegex(ValueError, 'inicio'):
            sello.validar_musica(dict(TEMA, inicio=-1))
        with self.assertRaises(ValueError):
            sello.validar_musica(True)


class MusicaNoAplicada(unittest.TestCase):
    MEZCLA = {'tema': 'calma-01.mp3', 'salida_sha256': 'abc'}

    def test_la_salida_de_la_mezcla_con_el_tema_de_la_variante_pasa(self):
        self.assertEqual(sello.musica_no_aplicada({'musica': TEMA}, self.MEZCLA, 'abc'), [])

    def test_con_tema_no_se_entrega_el_reel_sin_mezclar_ni_otro_tema(self):
        self.assertEqual(len(sello.musica_no_aplicada({'musica': TEMA}, None, 'abc')), 1)
        self.assertEqual(len(sello.musica_no_aplicada({'musica': TEMA}, self.MEZCLA, 'otro')), 1)
        otra = dict(self.MEZCLA, tema='beat-02.mp3')
        self.assertRegex(sello.musica_no_aplicada({'musica': TEMA}, otra, 'abc')[0], 'beat-02')

    def test_sin_musica_no_se_entrega_un_reel_mezclado(self):
        for pedido in (None, False):
            with self.subTest(pedido=pedido):
                self.assertEqual(len(sello.musica_no_aplicada({'musica': pedido}, self.MEZCLA, 'abc')), 1)
                self.assertEqual(sello.musica_no_aplicada({'musica': pedido}, self.MEZCLA, 'el-reel-sin-musica'), [])
                self.assertEqual(sello.musica_no_aplicada({'musica': pedido}, None, 'abc'), [])


class MusicaDeLaVariante(unittest.TestCase):
    def test_el_plan_trae_el_tema_o_la_musica_apagada(self):
        ajustes, por_defecto = variantes.ajustes_de({'musica': TEMA}, 'mid')
        self.assertEqual(ajustes['musica'], TEMA)
        self.assertNotIn('musica', por_defecto)
        ajustes, por_defecto = variantes.ajustes_de({'musica': False}, 'mid')
        self.assertIs(ajustes['musica'], False)
        self.assertNotIn('musica', por_defecto)
        ajustes, por_defecto = variantes.ajustes_de({}, 'mid')
        self.assertIsNone(ajustes['musica'])
        self.assertIn('musica', por_defecto)
        with self.assertRaises(variantes.Parar):
            variantes.ajustes_de({'musica': {'tema': '../x.mp3'}}, 'mid')

    def test_un_rehacer_conserva_el_tema_o_la_musica_apagada(self):
        for guardada in (TEMA, False):
            with self.subTest(guardada=guardada):
                ajustes, por_defecto = variantes.ajustes_de({'velocidad': 1.12}, 'mid')
                ajustes, por_defecto = variantes.conservar_sello(ajustes, por_defecto, {'ajustes': {'musica': guardada}})
                self.assertEqual(ajustes['musica'], guardada)
                self.assertNotIn('musica', por_defecto)

    def test_el_plan_que_apaga_la_musica_reemplaza_al_tema(self):
        ajustes, por_defecto = variantes.ajustes_de({'musica': False}, 'mid')
        ajustes, _ = variantes.conservar_sello(ajustes, por_defecto, {'ajustes': {'musica': TEMA, 'sello': SELLO}})
        self.assertIs(ajustes['musica'], False)
        self.assertEqual(ajustes['sello'], SELLO)


if __name__ == '__main__':
    unittest.main()
