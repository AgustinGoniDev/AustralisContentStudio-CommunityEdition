"""Pruebas de variantes.py que no necesitan ffmpeg ni videos: la entrada de una sola toma (un reel
suelto), la carpeta `sueltos` como un lote más y el texto del gancho que propone Claude.

Correr:  python tools/reel/test_variantes.py
El armado de verdad, con una grabación, se prueba a mano (decisión 54 de docs/ARQUITECTURA.md).
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import variantes  # noqa: E402

TOMA = {'archivo': '/no-existe/Vertical/no-existe.mkv'}


def contexto():
    return {'lote': 'sueltos', 'lote_dir': Path('no-existe'), 'plan': Path('plan.json'),
            'carpeta_tomas': None, 'carpeta_cache': Path('no-existe'), 'cache': {}, 'rehacer': False}


class EntradaDeUnaToma(unittest.TestCase):
    def test_toma_y_las_dos_tomas_del_lote_no_van_juntas(self):
        entrada = {'id': 'x', 'edicion': 'mid', 'toma': TOMA, 'toma_cuerpo': TOMA}
        with self.assertRaisesRegex(variantes.Parar, 'no las dos cosas'):
            variantes.armar_variante(entrada, contexto())

    def test_una_toma_no_pide_idea_ni_gancho_pero_si_la_edicion(self):
        with self.assertRaisesRegex(variantes.Parar, '"edicion"'):
            variantes.armar_variante({'id': 'x', 'toma': TOMA}, contexto())

    def test_una_variante_de_lote_sigue_pidiendo_sus_dos_tomas(self):
        entrada = {'id': '1A·T', 'idea': '1', 'gancho': 'A', 'edicion': 'mid', 'toma_gancho': TOMA}
        with self.assertRaisesRegex(variantes.Parar, '"toma_cuerpo"'):
            variantes.armar_variante(entrada, contexto())

    def test_el_id_de_un_suelto_es_su_propia_carpeta(self):
        self.assertEqual(variantes.slug_de('2026-11-12-charla-ab12'), '2026-11-12-charla-ab12')


class CarpetaSueltos(unittest.TestCase):
    def test_sueltos_es_un_lote_mas_para_el_modo_panel(self):
        raiz = Path(variantes.asm().config.RAIZ_TRABAJO)
        ruta = raiz / 'sueltos' / 'variantes' / '2026-11-12-charla-ab12' / 'variante.json'
        self.assertEqual(variantes.ruta_de_variante(str(ruta)), ruta.resolve())

    def test_fuera_de_la_forma_lote_variantes_id_no_pasa(self):
        raiz = Path(variantes.asm().config.RAIZ_TRABAJO)
        for ruta in (raiz / 'sueltos' / 'variante.json', raiz / 'sueltos' / 'otra' / 'x' / 'variante.json'):
            with self.subTest(ruta=ruta), self.assertRaises(variantes.Parar):
                variantes.ruta_de_variante(str(ruta))


def estado(nivel='mid', **ajustes):
    return {'tipo': 'variante-reel', 'nivel': nivel, 'ajustes': dict({'texto_gancho': None}, **ajustes)}


class TituloPropuesto(unittest.TestCase):
    def test_queda_en_los_ajustes_y_anotado_como_propuesto(self):
        datos = variantes.proponer_titulo(estado(), '  Claude  edita |  tus reels ')
        self.assertEqual(datos['ajustes']['texto_gancho'], 'Claude edita|tus reels')
        self.assertEqual(datos['texto_gancho_propuesto']['texto'], 'Claude edita|tus reels')

    def test_el_nivel_simple_no_dibuja_titulo(self):
        with self.assertRaisesRegex(variantes.Parar, 'no dibuja'):
            variantes.proponer_titulo(estado('low'), 'Hola')

    def test_no_reemplaza_el_que_escribio_la_persona(self):
        with self.assertRaisesRegex(variantes.Parar, 'escrito por la persona'):
            variantes.proponer_titulo(estado(texto_gancho='El de la persona'), 'Otro')

    def test_reemplaza_el_que_propuso_antes_claude(self):
        previo = variantes.proponer_titulo(estado('full'), 'Primero')
        datos = variantes.proponer_titulo(previo, 'Segundo')
        self.assertEqual(datos['ajustes']['texto_gancho'], 'Segundo')
        self.assertEqual(datos['texto_gancho_propuesto']['texto'], 'Segundo')

    def test_vacio_o_largo_no_pasa(self):
        for texto in ('  |  ', 'x' * (variantes.TITULO_MAXIMO + 1)):
            with self.subTest(texto=texto[:10]), self.assertRaises(variantes.Parar):
                variantes.proponer_titulo(estado(), texto)


if __name__ == '__main__':
    unittest.main()
