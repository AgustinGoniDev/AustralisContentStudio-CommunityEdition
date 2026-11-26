"""Pruebas de la música de un reel: el catálogo de MUSICA_DIR y la mezcla (cuándo entra, baja y se apaga).

Correr:  python tools/reel/test_musica.py
Necesita numpy. No necesita ffmpeg ni ningún video ni tema de verdad.
"""

import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'dopaminica'))
import musica  # noqa: E402


class Catalogo(unittest.TestCase):
    def carpeta(self, archivos, catalogo=None):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        raiz = Path(tmp.name)
        for nombre in archivos:
            (raiz / nombre).write_bytes(b'')
        if catalogo is not None:
            (raiz / musica.CATALOGO).write_text(json.dumps(catalogo), encoding='utf-8')
        return raiz

    def test_sin_musica_json_cada_audio_es_un_tema_sin_datos(self):
        raiz = self.carpeta(['b.mp3', 'a.WAV', 'notas.txt', '.oculto.mp3'])
        temas, avisos = musica.catalogo(raiz)
        self.assertEqual([t['tema'] for t in temas], ['a.WAV', 'b.mp3'])
        self.assertEqual(temas[0], {'tema': 'a.WAV', 'etiquetas': [], 'biblioteca': None, 'licencia': None,
                                    'url': None, 'inicio': None})
        self.assertEqual(avisos, [])

    def test_la_entrada_de_un_tema_gana_sobre_por_defecto(self):
        raiz = self.carpeta(['a.mp3', 'b.mp3'], {
            'por_defecto': {'biblioteca': 'Epidemic Sound Pro', 'licencia': 'Pro'},
            'temas': {'b.mp3': {'biblioteca': 'Artlist Music Pro', 'etiquetas': ['calma'], 'inicio': 12}}})
        temas, _ = musica.catalogo(raiz)
        self.assertEqual(temas[0]['biblioteca'], 'Epidemic Sound Pro')
        self.assertEqual((temas[1]['biblioteca'], temas[1]['licencia'], temas[1]['etiquetas'], temas[1]['inicio']),
                         ('Artlist Music Pro', 'Pro', ['calma'], 12.0))

    def test_una_entrada_sin_archivo_es_un_aviso(self):
        raiz = self.carpeta(['a.mp3'], {'temas': {'borrado.mp3': {}}})
        temas, avisos = musica.catalogo(raiz)
        self.assertEqual(len(temas), 1)
        self.assertRegex(avisos[0], 'borrado.mp3')

    def test_un_catalogo_mal_escrito_frena(self):
        for malo in ({'temas': {'a.mp3': {'licensia': 'x'}}}, {'temas': {'a.mp3': {'inicio': -2}}},
                     {'temas': {'a.mp3': {'etiquetas': 'calma'}}}, {'otra': 1}):
            with self.subTest(malo=malo), self.assertRaises(RuntimeError):
                musica.catalogo(self.carpeta(['a.mp3'], malo))
        raiz = self.carpeta(['a.mp3'])
        (raiz / musica.CATALOGO).write_text('{roto', encoding='utf-8')
        with self.assertRaisesRegex(RuntimeError, 'JSON'):
            musica.catalogo(raiz)


class PlanDeCama(unittest.TestCase):
    def test_con_placa_se_apaga_bajo_la_placa_y_baja_en_cada_pantalla_completa(self):
        # lote-01-2a-t-reel-mid: 43.0 s, una pantalla completa intermedia y la PLACA hasta 42.8 s.
        plan = musica.plan_de_cama(43.0, [(20.0, 22.5), (36.79, 42.8)], cola=1.6)
        self.assertEqual(plan['fundido_entrada'], [0.0, musica.FUNDIDO_PRIMERO])
        self.assertEqual(plan['placa'], [36.79, 42.8])
        self.assertEqual(plan['fundido_salida'], [43.0 - musica.FUNDIDO_SALIDA_MAXIMO, 43.0])
        self.assertEqual(plan['caidas'], [[20.0, 22.5], [36.79, 42.8]])
        self.assertEqual(plan['caida_db'], musica.CAIDA_PANTALLA_COMPLETA)

    def test_una_placa_corta_se_apaga_desde_que_entra(self):
        plan = musica.plan_de_cama(30.0, [(28.0, 29.9)])
        self.assertEqual(plan['fundido_salida'], [28.0, 30.0])

    def test_sin_placa_se_apaga_en_la_cola_o_en_el_ultimo_segundo_y_medio(self):
        self.assertEqual(musica.plan_de_cama(30.0, [], cola=1.6)['fundido_salida'], [28.4, 30.0])
        self.assertEqual(musica.plan_de_cama(30.0)['fundido_salida'], [30.0 - musica.FUNDIDO_SALIDA_SIN_PLACA, 30.0])
        # A tail shorter than a second still fades over FUNDIDO_SALIDA_MINIMO.
        self.assertEqual(musica.plan_de_cama(30.0, [], cola=0.2)['fundido_salida'], [29.0, 30.0])

    def test_una_pantalla_completa_lejos_del_final_no_es_la_placa(self):
        plan = musica.plan_de_cama(30.0, [(10.0, 12.0)])
        self.assertIsNone(plan['placa'])
        self.assertEqual(plan['caidas'], [[10.0, 12.0]])


class Envolvente(unittest.TestCase):
    SR = 1000

    def env(self, plan, duracion):
        return musica.envolvente(int(duracion * self.SR), plan, sr=self.SR)

    def test_arranca_y_termina_en_silencio(self):
        e = self.env(musica.plan_de_cama(10.0), 10.0)
        self.assertEqual(e[0], 0.0)
        self.assertAlmostEqual(e[-1], 0.0, places=4)
        self.assertAlmostEqual(e[int(5 * self.SR)], 1.0)
        self.assertTrue(np.all(np.diff(e[:int(0.3 * self.SR)]) >= 0))
        self.assertTrue(np.all(np.diff(e[int(8.5 * self.SR):]) <= 1e-12))

    def test_en_una_pantalla_completa_baja_lo_que_dice_el_plan_y_vuelve(self):
        plan = musica.plan_de_cama(20.0, [(8.0, 10.0)])
        e = self.env(plan, 20.0)
        self.assertAlmostEqual(20 * np.log10(e[int(9 * self.SR)]), -musica.CAIDA_PANTALLA_COMPLETA, places=6)
        self.assertAlmostEqual(20 * np.log10(e[int(8 * self.SR)]), -musica.CAIDA_PANTALLA_COMPLETA, places=6)
        self.assertAlmostEqual(e[int((8 - musica.RAMPA_CAIDA - 0.01) * self.SR)], 1.0)
        self.assertAlmostEqual(e[int((10 + musica.RAMPA_CAIDA + 0.01) * self.SR)], 1.0)

    def test_dos_pantallas_que_se_pisan_no_suman_la_caida(self):
        plan = musica.plan_de_cama(20.0, [(8.0, 10.0), (9.9, 11.0)])
        e = self.env(plan, 20.0)
        self.assertGreaterEqual(20 * np.log10(e[int(9.95 * self.SR)]), -musica.CAIDA_PANTALLA_COMPLETA - 1e-9)


if __name__ == '__main__':
    unittest.main()
