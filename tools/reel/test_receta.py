"""Pruebas de la receta del cuerpo (receta.py, issue #98) que no necesitan videos: las cuentas que no se ven usando
la herramienta y que, si se equivocan, mueven un corte, una tarjeta o un subtítulo en todas las variantes de un cuerpo.

Correr:  python tools/reel/test_receta.py
La receta de verdad, con un cuerpo y su piloto, se prueba a mano en una copia del lote 2 (el «Esto anda» del issue).
"""

import argparse
import contextlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path as _Path

if not (_Path(__file__).resolve().parents[1] / 'motion' / 'mg_reel.py').exists():
    raise unittest.SkipTest('la receta usa motion/mg_reel.py, que no esta en esta version')
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import receta  # noqa: E402

RAIZ = HERE.parents[3]

# Lote 2, variante 1A·T: el gancho A cortado en 3.317-7.067 s de su toma, el cuerpo 1 en 10.917-130.9 s de v1.mkv,
# unidos en 3.75 s, a 1,10×.
MAPA_1A = {'id': '1A·T', 'slug': '1a-t', 'letra': 'A', 'union': 3.75, 'vel': 1.10, 'gancho': [3.317, 7.067],
           'cuerpo': [10.917, 130.9], 'duracion': 123.733}


def variante(vid, letra, duracion, velocidad, union=3.75, zoom=1.0):
    return {'id': vid, 'slug': vid.replace('·', '-').lower(), 'gancho': letra, 'idea': '1', 'nivel': 'mid',
            'ajustes': {'velocidad': velocidad, 'llamado': 'palabra', 'palabra': 'LANDING', 'musica': None,
                        'sello': {'numero': 1, 'saturacion': 1.0, 'temperatura': 6500, 'zoom': zoom}},
            'fuente': {'estado': 'lista', 'duracion': duracion, 'sha256': 'f' * 64, 'union': {'segundo': union},
                       'tomas': [{'rol': 'gancho', 'archivo': 'D:/g.mkv', 'corte': [3.317, 3.317 + union]},
                                 {'rol': 'cuerpo', 'archivo': 'D:/v1.mkv', 'bytes': 1, 'modificado': 'x',
                                  'corte': [10.917, 130.9]}]}}


def palabras(texto, desde, paso=0.4):
    return [{'texto': t, 'inicio': round(desde + i * paso, 3), 'fin': round(desde + i * paso + 0.3, 3)}
            for i, t in enumerate(texto.split())]


def receta_de_prueba():
    r = receta.receta_nueva('lote-02', '1', 'mid', {'archivo': 'D:/v1.mkv', 'corte': [10.917, 130.9], 'firma': 'abc'})
    r['ganchos'] = {'A': {'archivo': 'D:/g.mkv', 'corte': [3.317, 7.067], 'texto': 'Con Opus te sobra',
                          'palabras': palabras('Con Opus te sobra', 3.4),
                          'titulo': {'texto': '¿Tu web|del *2010*?', 'de': 'Tu web del 2010', 'origen': 'campo'},
                          'cortes': []}}
    r['texto'] = {'palabras': palabras('Armé la misma página con Opus y después Opus otra vez', 11.0)}
    r['cortes'] = [{'desde': 16.32, 'hasta': 17.74, 'origen': 'contenido', 'texto': 'y te hago un'}]
    r['plan'] = {'overlays': [
        {'tipo': 'titulo', 'nombre': 'gancho', 'paralelo': True, 'desde': 0,
         'hasta': {'frase': 'arme la misma', 'ocurrencia': 1}, 'top': 180, 'texto': '{titulo}'},
        {'tipo': 'tarjeta', 'nombre': 'Opus', 'top': 1270, 'desde': {'palabra': 'opus', 'ocurrencia': 1},
         'hasta': {'palabra': 'otra', 'ocurrencia': 1},
         'pasos': [{'icono': 'zap', 'texto': 'Opus|*te sobra*', 'en': {'palabra': 'opus', 'ocurrencia': 2}}]},
        {'tipo': 'impacto', 'nombre': 'PLACA', 'con_llamado': True, 'desde': {'palabra': 'vez', 'ocurrencia': 1},
         'pasos': [{'icono': 'message', 'en': {'palabra': 'vez', 'ocurrencia': 1},
                    'lineas': [{'texto': '*{palabra}*', 'en': {'palabra': 'vez', 'ocurrencia': 1}}]}]},
    ]}
    r['decisiones'] = [{'que': 'corte', 'decision': 'saqué el spoiler', 'motivo': 'repite'}]
    return r


class Coordenadas(unittest.TestCase):
    def test_el_corte_de_ruido_de_1a_vuelve_al_segundo_de_la_toma(self):
        rol, segundo = receta.a_toma(36.129, MAPA_1A)
        self.assertEqual(rol, 'cuerpo')
        self.assertAlmostEqual(segundo, 46.909, places=3)

    def test_ida_y_vuelta_con_union_y_velocidad(self):
        for t in (10.917, 46.913, 129.5):
            s = receta.a_fuente(t, MAPA_1A)
            self.assertAlmostEqual(receta.a_toma(s, MAPA_1A)[1], t, places=9)
        s = receta.a_fuente(5.0, MAPA_1A, 'gancho')
        self.assertEqual(receta.a_toma(s, MAPA_1A), ('gancho', receta.a_toma_en(s, MAPA_1A, 'gancho')))
        self.assertAlmostEqual(receta.a_toma(s, MAPA_1A)[1], 5.0, places=9)

    def test_antes_de_la_union_es_el_gancho(self):
        self.assertEqual(receta.a_toma(3.74 / 1.10, MAPA_1A)[0], 'gancho')
        self.assertEqual(receta.a_toma(3.75 / 1.10, MAPA_1A)[0], 'cuerpo')


class Piloto(unittest.TestCase):
    def test_la_del_lote_2_es_1b(self):
        piloto, motivo = receta.elegir_piloto([variante('1A·T', 'A', 123.733, 1.10),
                                               variante('1B·T', 'B', 129.133, 1.12, union=9.15),
                                               variante('1C·T', 'C', 124.417, 1.08, union=4.433)])
        self.assertEqual(piloto['id'], '1B·T')
        self.assertIn('115,3 s', motivo)

    def test_empate_gana_la_velocidad_mas_baja_y_despues_el_codigo(self):
        piloto, _ = receta.elegir_piloto([variante('2A·T', 'A', 110.0, 1.10), variante('2B·T', 'B', 108.0, 1.08)])
        self.assertEqual(piloto['id'], '2B·T')
        piloto, _ = receta.elegir_piloto([variante('2C·T', 'C', 110.0, 1.10), variante('2A·T', 'A', 110.0, 1.10)])
        self.assertEqual(piloto['id'], '2A·T')


class Huella(unittest.TestCase):
    def test_estable_ante_el_orden_de_las_claves_y_el_ruido_de_los_decimales(self):
        r = receta_de_prueba()
        otra = json.loads(json.dumps(r, sort_keys=True))
        otra['cortes'][0]['desde'] = 16.3200000001
        otra['ganchos']['A']['palabras'][0]['inicio'] = 3
        r['ganchos']['A']['palabras'][0]['inicio'] = 3.0
        self.assertEqual(receta.huella_receta(r), receta.huella_receta(otra))

    def test_no_ve_lo_que_no_renderiza(self):
        r = receta_de_prueba()
        base = receta.huella_receta(r)
        cambios = dict(r, piloto={'id': '1B·T', 'slug': '1b-t', 'velocidad': 1.12, 'motivo': 'x'},
                       avisos=['mirar'], decisiones=[], nota='una nota', estado='cerrada', huella='h', base='b',
                       estimacion={'piloto_s': 70}, geometria={'zoom_sello_maximo': 1.08})
        cambios['cortes'] = [dict(r['cortes'][0], texto='otro texto')]
        self.assertEqual(receta.huella_receta(cambios), base)

    def test_un_corte_o_una_palabra_distintos_son_otra_version(self):
        r = receta_de_prueba()
        base = receta.huella_receta(r)
        r['cortes'][0]['hasta'] = 17.75
        self.assertNotEqual(receta.huella_receta(r), base)
        r = receta_de_prueba()
        r['texto']['palabras'][0]['texto'] = 'Armé,'
        self.assertNotEqual(receta.huella_receta(r), base)


class Anclas(unittest.TestCase):
    def test_un_gancho_que_dice_una_palabra_del_cuerpo_no_corre_las_tarjetas(self):
        r = receta_de_prueba()
        tokens, inicio = receta.secuencia_de_variante(r, 'A')
        self.assertEqual(inicio, 4)
        self.assertEqual(receta.ocurrencia_absoluta({'palabra': 'Opus', 'ocurrencia': 1}, tokens, inicio), (2, 9))
        self.assertEqual(receta.ocurrencia_absoluta({'palabra': 'opus', 'ocurrencia': 2}, tokens, inicio)[0], 3)
        self.assertIsNone(receta.ocurrencia_absoluta({'palabra': 'opus', 'ocurrencia': 3}, tokens, inicio))

    def test_lo_que_corta_la_receta_no_cuenta(self):
        r = receta_de_prueba()
        r['cortes'] = [{'desde': 12.95, 'hasta': 13.35, 'origen': 'contenido', 'texto': 'Opus'}]
        tokens, inicio = receta.secuencia_de_variante(r, 'A')
        self.assertEqual(tokens.count('opus'), 2)

    def test_el_plan_resuelto_cuenta_desde_el_arranque_del_reel(self):
        r = receta_de_prueba()
        tokens, inicio = receta.secuencia_de_variante(r, 'A')
        lista = [{'t': t, 'inicio': float(i), 'fin': i + 0.3} for i, t in enumerate(tokens)]
        plan = receta.resolver_plan(r['plan'], lista, inicio, titulo='¿Tu web|del *2010*?', palabra='LANDING',
                                    llamado='palabra')
        tarjeta = plan['overlays'][1]
        self.assertEqual(tarjeta['desde']['ocurrencia'], 2)
        self.assertEqual(tarjeta['pasos'][0]['en']['ocurrencia'], 3)
        self.assertEqual(plan['overlays'][0]['texto'], '¿Tu web|del *2010*?')
        self.assertEqual(plan['overlays'][2]['pasos'][0]['lineas'][0]['texto'], '*LANDING*')
        self.assertNotIn('con_llamado', plan['overlays'][2])
        self.assertEqual(r['plan']['overlays'][1]['desde']['ocurrencia'], 1, 'la receta no se toca')

    def test_sin_llamado_la_placa_no_va(self):
        r = receta_de_prueba()
        tokens, inicio = receta.secuencia_de_variante(r, 'A')
        lista = [{'t': t, 'inicio': float(i), 'fin': i + 0.3} for i, t in enumerate(tokens)]
        plan = receta.resolver_plan(r['plan'], lista, inicio, titulo='x', palabra=None, llamado='ninguno')
        self.assertEqual([o['tipo'] for o in plan['overlays']], ['titulo', 'tarjeta'])

    def test_un_ancla_que_la_variante_no_dice_no_sale_sola(self):
        r = receta_de_prueba()
        lista = [{'t': t, 'inicio': float(i), 'fin': i + 0.3} for i, t in enumerate(['con', 'opus', 'arme', 'la'])]
        with self.assertRaises(receta.NoSaleSola) as caso:
            receta.resolver_plan(r['plan'], lista, 2, titulo='x', palabra='LANDING', llamado='palabra')
        self.assertEqual(caso.exception.codigo, 'ancla_no_encontrada')
        self.assertIn('«arme la misma»', caso.exception.motivo)

    def test_el_zoom_cae_en_la_ultima_costura_antes_de_su_palabra(self):
        lista = [{'t': t, 'inicio': s, 'fin': s + 0.3} for t, s in (('hola', 0.5), ('pero', 9.0), ('ahi', 9.4))]
        zooms = [{'costura_antes_de': {'frase': 'pero ahi', 'ocurrencia': 1}, 'zoom': 1.06}]
        tramos = [{'desde': 0.0, 'duracion': 4.0}, {'desde': 4.0, 'duracion': 4.2}, {'desde': 8.2, 'duracion': 5.0}]
        self.assertEqual(receta.resolver_zooms(zooms, lista, 0, tramos), [[0, 1.0], [8.2, 1.06]])
        with self.assertRaises(receta.NoSaleSola):
            receta.resolver_zooms(zooms, lista, 0, [{'desde': 0.0, 'duracion': 4.0}, {'desde': 4.0, 'duracion': 9.0}])

    def test_una_palabra_que_abre_su_tramo_tiene_su_costura(self):
        # 1B·T del lote 2: el tramo arranca en 19.93333 s y «Pero», redondeada al milésimo, en 19.933.
        lista = [{'t': 'pero', 'inicio': 19.933, 'fin': 20.2}, {'t': 'ahi', 'inicio': 20.2, 'fin': 20.5}]
        tramos = [{'desde': 0.0, 'duracion': 19.933333333333334}, {'desde': 19.933333333333334, 'duracion': 1.2}]
        zooms = [{'costura_antes_de': {'frase': 'pero ahi', 'ocurrencia': 1}, 'zoom': 1.06}]
        self.assertEqual(receta.resolver_zooms(zooms, lista, 0, tramos), [[0, 1.0], [19.9333, 1.06]])

    def test_el_segundo_del_union_en_el_corte(self):
        tramos = [{'desde_original': 0.0, 'hasta_original': 5.0, 'desde': 0.0, 'duracion': 5.0},
                  {'desde_original': 6.0, 'hasta_original': 9.0, 'desde': 5.0, 'duracion': 3.0}]
        self.assertEqual(receta.segundo_del_corte(2.5, tramos), 2.5)
        self.assertEqual(receta.segundo_del_corte(5.5, tramos), 5.0)
        self.assertEqual(receta.segundo_del_corte(7.0, tramos), 6.0)
        self.assertEqual(receta.segundo_de_la_fuente(6.0, tramos), 7.0)
        self.assertIsNone(receta.segundo_de_la_fuente(8.5, tramos))


class Corte(unittest.TestCase):
    def test_los_cortes_de_la_variante_llevan_el_aire_del_final(self):
        r = receta_de_prueba()
        sacar = receta.cortes_de_variante(r, MAPA_1A, 112.484)
        self.assertEqual(sacar[-1], [round(112.484 - receta.COLA_DE_AIRE, 3), 112.484])
        a = (16.32 - 10.917 + 3.75) / 1.10
        self.assertEqual(sacar[0], [round(a, 3), round((17.74 - 10.917 + 3.75) / 1.10, 3)])

    def test_los_cortes_que_se_pisan_se_unen_y_no_salen_de_la_fuente(self):
        r = receta_de_prueba()
        r['cortes'] = [{'desde': 128.0, 'hasta': 130.9, 'origen': 'contenido', 'texto': None}]
        duracion = (130.9 - 10.917 + 3.75) / 1.10
        self.assertEqual(receta.cortes_de_variante(r, MAPA_1A, duracion),
                         [[round((128.0 - 10.917 + 3.75) / 1.10, 3), round(duracion, 3)]])


class Forma(unittest.TestCase):
    def test_la_receta_de_prueba_es_valida(self):
        self.assertEqual(receta.validar_forma(receta_de_prueba()), [])

    def test_lo_que_se_rechaza(self):
        casos = {
            'clave desconocida': (lambda r: r.update(ajustes_de={}), 'no es una clave'),
            'corte fuera del cuerpo': (lambda r: r['cortes'].append(
                {'desde': 140.0, 'hasta': 141.0, 'origen': 'contenido', 'texto': None}), 'fuera de la toma'),
            'cortes que se pisan': (lambda r: r['cortes'].append(
                {'desde': 17.0, 'hasta': 18.0, 'origen': 'contenido', 'texto': None}), 'sin pisarse'),
            'ancla suelta': (lambda r: r['plan']['overlays'][1].update(desde='opus'), 'va como'),
            'segundo fijo': (lambda r: r['plan']['overlays'][1].update(hasta=12.5), 'segundo fijo'),
            'otro marcador': (lambda r: r['plan']['overlays'][0].update(texto='{gancho}'), 'marcadores'),
            'palabra sin llamado': (lambda r: r['plan']['overlays'][2].pop('con_llamado'), 'con_llamado'),
            'palabra con espacio': (lambda r: r['plan']['overlays'][1].update(desde={'palabra': 'la misma'}), 'frase'),
            'dos tarjetas con el mismo nombre': (lambda r: r['plan']['overlays'].append(dict(r['plan']['overlays'][1])),
                                                 'se llaman'),
            'nivel sin receta': (lambda r: r.update(nivel='full'), 'Tarjetas'),
            'zoom de más': (lambda r: r['zooms'].append(
                {'costura_antes_de': {'palabra': 'opus', 'ocurrencia': 1}, 'zoom': 1.4}), '1,3'),
        }
        for nombre, (cambiar, texto) in casos.items():
            with self.subTest(nombre):
                r = receta_de_prueba()
                cambiar(r)
                problemas = receta.validar_forma(r)
                self.assertTrue(any(texto in p for p in problemas), problemas)

    def test_el_titulo_entra_en_dos_lineas_de_24(self):
        self.assertEqual(receta.problemas_de_titulo('¿Tu web parece|del *2010*?', 'A'), [])
        self.assertEqual(receta.problemas_de_titulo('W' * 24, 'A'), [])
        self.assertTrue(receta.problemas_de_titulo('W' * 25, 'A'))
        self.assertTrue(receta.problemas_de_titulo('uno|dos|tres', 'A'))
        self.assertTrue(receta.problemas_de_titulo('', 'A'))
        self.assertTrue(receta.problemas_de_titulo('hola||chau', 'A'))


class Texto(unittest.TestCase):
    MAPA = {'id': 'x', 'letra': 'A', 'union': 2.0, 'vel': 1.1, 'gancho': [10.0, 12.2], 'cuerpo': [20.0, 40.0]}
    TRAMOS = [{'desde_original': 0.0, 'hasta_original': 5.0, 'desde': 0.0, 'duracion': 5.0},
              {'desde_original': 6.0, 'hasta_original': 9.0, 'desde': 5.0, 'duracion': 3.0}]

    def test_el_texto_corregido_vuelve_a_segundos_de_cada_toma(self):
        corregidas = {'segmentos': [{'palabras': [{'texto': 'Hola', 'inicio': 0.5, 'fin': 0.8},
                                                  {'texto': 'Armé', 'inicio': 3.0, 'fin': 3.3}]},
                                    {'palabras': [{'texto': 'web.', 'inicio': 5.5, 'fin': 5.8}]}]}
        gancho, cuerpo = receta.importar_texto(corregidas, {'tramos': self.TRAMOS}, self.MAPA)
        self.assertEqual(gancho, [{'texto': 'Hola', 'inicio': 10.55, 'fin': 10.88}])
        self.assertEqual(cuerpo, [{'texto': 'Armé', 'inicio': 21.3, 'fin': 21.63},
                                  {'texto': 'web.', 'inicio': 25.15, 'fin': 25.48}])

    def receta_texto(self):
        r = receta_de_prueba()
        r['ganchos']['A'].update(corte=[10.0, 12.2], palabras=[{'texto': 'Hola', 'inicio': 10.55, 'fin': 10.88},
                                                               {'texto': 'gente', 'inicio': 10.9, 'fin': 11.2}])
        r['texto'] = {'palabras': [{'texto': 'Armé', 'inicio': 21.3, 'fin': 21.63},
                                   {'texto': 'una', 'inicio': 21.7, 'fin': 21.9},
                                   {'texto': 'web', 'inicio': 22.0, 'fin': 22.3},
                                   {'texto': 'spoiler', 'inicio': 23.0, 'fin': 23.4},
                                   {'texto': 'linda', 'inicio': 25.15, 'fin': 25.48},
                                   {'texto': 'y', 'inicio': 25.5, 'fin': 25.6},
                                   {'texto': 'rápida.', 'inicio': 25.7, 'fin': 26.0}]}
        r['cortes'] = [{'desde': 22.9, 'hasta': 23.5, 'origen': 'contenido', 'texto': 'spoiler'}]
        return r

    def oidas(self, *textos):
        # The variant's cut: the recipe's cut (take 22.9-23.5, source 4.45-5.0) is not in any tramo.
        tramos = [{'desde_original': 0.0, 'hasta_original': 4.4, 'desde': 0.0, 'duracion': 4.4},
                  {'desde_original': 5.0, 'hasta_original': 9.0, 'desde': 4.4, 'duracion': 4.0}]
        return {'tramos': tramos,
                'palabras': [{'tramo': k, 'texto': t} for k, texto in enumerate(textos) for t in texto.split()]}

    def test_el_trasplante_pone_gancho_y_cuerpo_en_su_tramo_y_saca_lo_cortado(self):
        textos, problema, parecido = receta.trasplantar(self.receta_texto(), self.MAPA,
                                                        self.oidas('Hola gente arme una web', 'linda y rapida'),
                                                        receta._mg().norm)
        self.assertEqual(textos, ['Hola gente Armé una web', 'linda y rápida.'])
        self.assertIsNone(problema)
        self.assertEqual(parecido, 1.0)

    def test_un_tramo_que_dice_otra_cosa_no_sale_solo(self):
        _, problema, _ = receta.trasplantar(self.receta_texto(), self.MAPA,
                                            self.oidas('Hola gente arme una web', 'otra cosa muy distinta acá'),
                                            receta._mg().norm)
        self.assertIn('entre 4,4 y 8,4 s', problema)

    def test_un_tramo_que_se_oye_sin_texto_de_la_receta_no_sale_solo(self):
        r = self.receta_texto()
        r['texto']['palabras'] = r['texto']['palabras'][:4]
        _, problema, _ = receta.trasplantar(r, self.MAPA, self.oidas('Hola gente arme una web', 'linda y rapida'),
                                            receta._mg().norm)
        self.assertIn('no coincide', problema)


class Geometria(unittest.TestCase):
    def test_el_zoom_sobre_el_sello_no_pasa_1_3(self):
        problemas = receta.problemas_de_geometria(cajas={}, ventanas={}, menton=1164, zooms=[[0, 1.0], [5.0, 1.25]],
                                                  insertos=[], linea=1513, zoom_sello=1.08)
        self.assertEqual([c for c, _ in problemas], ['encuadre_rechazado'])

    def test_una_tarjeta_entre_el_menton_y_el_subtitulo_pasa(self):
        self.assertEqual(receta.problemas_de_geometria(cajas={'Opus': [70, 1270, 1010, 1456]},
                                                       ventanas={'Opus': [10.0, 14.0]}, menton=1164,
                                                       zooms=[[0, 1.0]], insertos=[], linea=1513), [])

    def test_lo_que_tapa_la_cara_o_pisa_el_subtitulo(self):
        casos = {'baja de 1490': ({'X': [70, 1270, 1010, 1495]}, [[0, 1.0]], 'baja hasta'),
                 'sube sobre el mentón': ({'X': [70, 1170, 1010, 1400]}, [[0, 1.0]], 'tapa el mentón'),
                 'el zoom baja el mentón': ({'X': [70, 1270, 1010, 1456]}, [[0, 1.0], [11.0, 1.1]], 'tapa el mentón'),
                 'el mentón llega al subtítulo': ({'X': [70, 1500, 1010, 1600]}, [[0, 1.0], [11.0, 1.3]], 'mentón baja')}
        for nombre, (cajas, zooms, texto) in casos.items():
            with self.subTest(nombre):
                problemas = receta.problemas_de_geometria(cajas=cajas, ventanas={'X': [10.0, 14.0]}, menton=1164,
                                                          zooms=zooms, insertos=[], linea=1513)
                self.assertTrue(any(texto in m for _c, m in problemas), problemas)

    def test_un_inserto_puede_tapar_la_cara_pero_no_el_subtitulo(self):
        bien = [{'nombre': 'landing', 'caja': [40, 250, 1000, 844]}]
        mal = [{'nombre': 'landing', 'caja': [40, 700, 1000, 844]}]
        self.assertEqual(receta.problemas_de_geometria(cajas={}, ventanas={}, menton=1164, zooms=[], insertos=bien,
                                                       linea=1513), [])
        self.assertTrue(receta.problemas_de_geometria(cajas={}, ventanas={}, menton=1164, zooms=[], insertos=mal,
                                                      linea=1513))

    def test_el_reencuadre_en_la_ventana(self):
        zooms = [[0, 1.0], [8.2, 1.06], [20.0, 1.0]]
        self.assertEqual(receta.zoom_en((2.0, 7.0), zooms), 1.0)
        self.assertEqual(receta.zoom_en((7.0, 9.0), zooms), 1.06)
        self.assertEqual(receta.zoom_en((21.0, 25.0), zooms), 1.0)

    def test_el_zoom_del_sello_deja_el_menton_donde_estaba(self):
        # encuadre.json de 2B·T del lote 2: sello 1,06 (1,0597 aplicado), mentón en 1164.
        encuadre = {'recorte': [434, 770, 337, 596], 'menton_y': 1164, 'cara_x': 540, 'sello': {'zoom': 1.0597}}
        for zoom in (1.0, 1.04, 1.08, 1.1):
            self.assertLessEqual(abs(receta.menton_con_sello(encuadre, zoom) - 1164), 3)

    def test_la_caja_de_una_tarjeta_no_incluye_su_sombra(self):
        generador = np.random.default_rng(7)
        antes = generador.integers(60, 200, size=(1920, 1080, 3), dtype=np.uint8)
        despues = antes.astype(np.float32)
        despues[1300:1600] *= 0.55
        despues[1270:1456, 70:1010] = (17, 36, 37)
        caja = receta.caja_de_diferencia(antes, despues.astype(np.uint8))
        self.assertEqual(caja, [70, 1270, 1010, 1456])
        sola_sombra = (antes.astype(np.float32) * np.where(np.arange(1920)[:, None, None] > 1300, 0.55, 1.0))
        self.assertIsNone(receta.caja_de_diferencia(antes, sola_sombra.astype(np.uint8)))


class Etapas(unittest.TestCase):
    def test_cambia_solo_lo_que_lee_cada_etapa(self):
        r, v = receta_de_prueba(), variante('1A·T', 'A', 123.733, 1.10)
        base = receta.huellas_de_etapas(r, v, 'A')
        r['plan']['overlays'][1]['top'] = 1260
        otra = receta.huellas_de_etapas(r, v, 'A')
        self.assertEqual([e for e in receta.ETAPAS if base[e] != otra[e]], ['graficos', 'musica'])
        v['ajustes']['musica'] = False
        otra = receta.huellas_de_etapas(receta_de_prueba(), v, 'A')
        self.assertEqual([e for e in receta.ETAPAS if base[e] != otra[e]], ['musica'])
        v = variante('1A·T', 'A', 123.733, 1.12)
        otra = receta.huellas_de_etapas(receta_de_prueba(), v, 'A')
        self.assertEqual([e for e in receta.ETAPAS if base[e] != otra[e]], list(receta.ETAPAS))

    def test_las_decisiones_escritas_no_vuelven_a_renderizar(self):
        r, v = receta_de_prueba(), variante('1A·T', 'A', 123.733, 1.10)
        base = receta.huellas_de_etapas(r, v, 'A')
        cerrada = receta.cerrada(dict(r, decisiones=[{'que': 'x', 'decision': 'y', 'motivo': 'z'}], avisos=['mirar']))
        self.assertEqual(receta.huellas_de_etapas(cerrada, v, 'A'), base)

    def test_corre_desde_la_primera_que_cambio_hasta_el_final(self):
        nuevas = {e: f'h-{e}' for e in receta.ETAPAS}
        guardadas = {e: {'huella': f'h-{e}'} for e in receta.ETAPAS}
        self.assertEqual(receta.etapas_a_correr(nuevas, guardadas), [])
        guardadas['texto'] = {'huella': 'vieja'}
        self.assertEqual(receta.etapas_a_correr(nuevas, guardadas), list(receta.ETAPAS[2:]))
        guardadas['texto'] = {'huella': 'h-texto'}
        self.assertEqual(receta.etapas_a_correr(nuevas, guardadas, faltan={'insertos'}), list(receta.ETAPAS[4:]))
        self.assertEqual(receta.etapas_a_correr(nuevas, guardadas, forzar=True, hasta='corte'), ['fuente', 'corte'])
        self.assertEqual(receta.etapas_a_correr(nuevas, {}, hasta='corte'), ['fuente', 'corte'])


class LoQueSeComparteConElPanel(unittest.TestCase):
    def test_el_tope_es_el_reel_cap_s_del_panel(self):
        texto = (RAIZ / 'panel' / 'lib' / 'reels' / 'duration.ts').read_text(encoding='utf-8')
        self.assertEqual(int(re.search(r'export const REEL_CAP_S = (\d+);', texto).group(1)), receta.TOPE_S)


class ArreglosDelLote2(unittest.TestCase):
    """Los arreglos que el lote 2 hizo a mano y que #95 pasó a reel.py: que no se pierdan."""

    def importar_reel(self, entorno):
        codigo = ('import os, sys; sys.path.insert(0, sys.argv[1]); import reel; '
                  'print(os.environ["EDITAR_MARGEN_LIMITADOR"])')
        salida = subprocess.run([sys.executable, '-c', codigo, str(HERE)], capture_output=True, text=True, env=entorno,
                                check=True)
        return salida.stdout.strip().splitlines()[-1]

    def test_el_limitador_de_un_reel_deja_1_5_db_salvo_que_el_entorno_diga_otro(self):
        entorno = {k: v for k, v in os.environ.items() if k != 'EDITAR_MARGEN_LIMITADOR'}
        self.assertEqual(self.importar_reel(entorno), '1.5')
        self.assertEqual(self.importar_reel(dict(entorno, EDITAR_MARGEN_LIMITADOR='2')), '2')

    def test_terminar_nivela_con_el_margen_del_codec(self):
        sys.path.insert(0, str(HERE))
        import reel  # noqa: PLC0415
        with tempfile.TemporaryDirectory() as tmp:
            trabajo = Path(tmp)
            (trabajo / 'subs' / 'png').mkdir(parents=True)
            (trabajo / 'subs' / 'png' / 'meta.json').write_text(json.dumps({'formato': '9:16'}), encoding='utf-8')
            video = trabajo / 'x-mg-v1.mp4'
            video.write_bytes(b'0')
            info = {'cuadros': 10, 'ancho': 1080, 'alto': 1920, 'duracion_video': 1.0, 'fps_num': 30, 'fps_den': 1}
            motor = mock.Mock(probar=mock.Mock(return_value=info), CORRELACION_MINIMA=0.5)
            with mock.patch.object(reel, 'carpeta', return_value=trabajo), \
                    mock.patch.object(reel, 'asm', return_value=motor), \
                    mock.patch.object(reel, 'sincronia', return_value=(0.0, 0.99)), \
                    mock.patch.object(reel, 'nivelar_con_margen', return_value=(-14.0, -2.0)) as con_margen, \
                    mock.patch.object(reel, 'nivelar') as sin_margen, \
                    mock.patch.object(reel, 'correr', return_value=mock.Mock(returncode=0)), \
                    contextlib.redirect_stdout(io.StringIO()):
                reel.cmd_terminar(argparse.Namespace(slug='x', video=str(video), forzar=True))
            con_margen.assert_called_once()
            sin_margen.assert_not_called()


if __name__ == '__main__':
    unittest.main()
