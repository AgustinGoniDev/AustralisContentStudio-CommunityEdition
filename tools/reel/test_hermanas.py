"""Pruebas de las hermanas sin Claude (issue #99) que no necesitan videos: lo que no se ve usando la herramienta y que,
si se equivoca, pierde una entrega, renderiza de más o tapa por qué una variante no salió sola.

Correr:  python tools/reel/test_hermanas.py
Las seis variantes del lote 2 rehechas con la receta se prueban a mano, en una copia (el «Esto anda» del issue).
"""

import argparse
import contextlib
import copy
import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path as _Path

if not (_Path(__file__).resolve().parents[1] / 'motion' / 'mg_reel.py').exists():
    raise unittest.SkipTest('la receta usa motion/mg_reel.py, que no esta en esta version')
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import receta  # noqa: E402
import reel  # noqa: E402
import variantes  # noqa: E402


def palabras(texto, desde, paso=0.4):
    return [{'texto': t, 'inicio': round(desde + i * paso, 3), 'fin': round(desde + i * paso + 0.3, 3)}
            for i, t in enumerate(texto.split())]


def una_receta():
    r = receta.receta_nueva('lote-02', '1', 'mid', {'archivo': 'D:/v1.mkv', 'corte': [10.917, 130.9], 'firma': 'abc'})
    r['ganchos'] = {'A': {'archivo': 'D:/g.mkv', 'corte': [3.317, 7.067], 'texto': 'Con Opus te sobra',
                          'palabras': palabras('Con Opus te sobra', 3.4),
                          'titulo': {'texto': '¿Tu web parece|del *2010*?', 'de': 'Tu web parece del 2010',
                                     'origen': 'campo'},
                          'cortes': []}}
    r['texto'] = {'palabras': palabras('Armé la misma página con Opus y después Opus otra vez', 11.0)}
    r['cortes'] = [{'desde': 16.32, 'hasta': 17.74, 'origen': 'contenido', 'texto': 'y te hago un'}]
    r['plan'] = {'overlays': [
        {'tipo': 'titulo', 'nombre': 'gancho', 'paralelo': True, 'desde': 0,
         'hasta': {'frase': 'arme la misma', 'ocurrencia': 1}, 'top': 180, 'texto': '{titulo}'},
        {'tipo': 'tarjeta', 'nombre': 'Opus', 'top': 1270, 'desde': {'palabra': 'opus', 'ocurrencia': 1},
         'hasta': {'palabra': 'otra', 'ocurrencia': 1},
         'pasos': [{'icono': 'zap', 'texto': 'Opus|*te sobra*', 'en': {'palabra': 'opus', 'ocurrencia': 2}}]},
    ]}
    r['decisiones'] = [{'que': 'corte', 'decision': 'saqué el spoiler', 'motivo': 'repite'}]
    return receta.cerrada(r)


def una_variante(**ajustes):
    base = {'velocidad': 1.10, 'llamado': 'palabra', 'palabra': 'LANDING', 'texto_gancho': 'Tu web parece del 2010',
            'musica': {'tema': 'mixkit-find-me-outside-258.mp3'},
            'sello': {'numero': 1, 'saturacion': 1.0, 'temperatura': 6500, 'zoom': 1.0}}
    base.update(ajustes)
    return {'tipo': 'variante-reel', 'lote': 'lote-02', 'id': '1A·T', 'slug': '1a-t', 'idea': '1', 'gancho': 'A',
            'nivel': 'mid', 'slug_edicion': 'lote-02-1a-t-reel-mid', 'ajustes': base,
            'fuente': {'estado': 'lista', 'duracion': 123.733, 'sha256': 'f' * 64, 'union': {'segundo': 3.75},
                       'archivo': 'workspace/editar/lote-02/variantes/1a-t/fuente.mp4',
                       'tomas': [{'rol': 'gancho', 'archivo': 'D:/g.mkv', 'corte': [3.317, 7.067]},
                                 {'rol': 'cuerpo', 'archivo': 'D:/v1.mkv', 'bytes': 1, 'modificado': 'x',
                                  'corte': [10.917, 130.9]}]}}


def entrada(r, v):
    return receta.huella_de_entrada(r, v, receta.titulo_de_variante(r, v['gancho'], v['ajustes'].get('texto_gancho'))[0])


class LaHuellaDeEntrada(unittest.TestCase):
    def test_es_estable(self):
        r, v = una_receta(), una_variante()
        self.assertEqual(entrada(r, v), entrada(copy.deepcopy(r), copy.deepcopy(v)))

    def test_cambia_con_cada_cosa_que_cambia_el_reel(self):
        r, v = una_receta(), una_variante()
        base = entrada(r, v)
        for clave, valor in (('velocidad', 1.12), ('musica', False), ('llamado', 'ninguno'), ('palabra', 'YOUTUBE'),
                             ('texto_gancho', 'Otro título'),
                             ('sello', {'numero': 2, 'saturacion': 1.05, 'temperatura': 6100, 'zoom': 1.04})):
            self.assertNotEqual(entrada(r, una_variante(**{clave: valor})), base, clave)
        otra_fuente = una_variante()
        otra_fuente['fuente']['sha256'] = 'e' * 64
        self.assertNotEqual(entrada(r, otra_fuente), base)
        otra = copy.deepcopy(r)
        otra['cortes'][0]['hasta'] = 17.9
        self.assertNotEqual(entrada(receta.cerrada(otra), v), base)

    def test_lo_escrito_para_la_persona_no_vuelve_a_renderizar(self):
        r, v = una_receta(), una_variante()
        otra = receta.cerrada(dict(copy.deepcopy(r), decisiones=[{'que': 'x', 'decision': 'y', 'motivo': 'z'}],
                                   avisos=['mirar el corte'], nota='una nota'))
        self.assertEqual(entrada(otra, v), entrada(r, v))


class SinCambios(unittest.TestCase):
    def entregada(self, huella, sha='a' * 64, estado='lista'):
        return {'estado': estado, 'entrega': {'archivo': 'x.mp4', 'sha256': sha, 'version': 2, 'huella_entrada': huella}}

    def test_la_misma_entrada_con_el_archivo_intacto_no_renderiza(self):
        self.assertTrue(receta.sin_cambios(self.entregada('h1'), 'h1', 'a' * 64))

    def test_cualquier_diferencia_renderiza(self):
        self.assertFalse(receta.sin_cambios(self.entregada('h1'), 'h2', 'a' * 64))
        self.assertFalse(receta.sin_cambios(self.entregada('h1'), 'h1', 'b' * 64), 'el archivo cambió en el disco')
        self.assertFalse(receta.sin_cambios(self.entregada('h1'), 'h1', None), 'el archivo no está')
        self.assertFalse(receta.sin_cambios(self.entregada('h1', estado='error'), 'h1', 'a' * 64))
        self.assertFalse(receta.sin_cambios(self.entregada(None), None, 'a' * 64), 'una entrega sin huella de entrada')
        self.assertFalse(receta.sin_cambios(None, 'h1', 'a' * 64))


class ElTitulo(unittest.TestCase):
    def test_el_de_la_receta_mientras_el_campo_dice_lo_mismo(self):
        r = una_receta()
        for campo in ('Tu web parece del 2010', 'tu web parece del 2010', '', None, '¿Tu web parece del 2010?'):
            self.assertEqual(receta.titulo_de_variante(r, 'A', campo), ('¿Tu web parece|del *2010*?', None), campo)

    def test_un_campo_que_cambio_despues_sale_como_esta_escrito_y_lo_dice(self):
        texto, aviso = receta.titulo_de_variante(una_receta(), 'A', 'Tu web es del 2010')
        self.assertEqual(texto, 'Tu web es del 2010')
        self.assertIn('cambió en su campo', aviso)

    def test_uno_largo_se_parte_cerca_de_la_mitad_sin_acento(self):
        texto, _aviso = receta.titulo_de_variante(una_receta(), 'A', 'Tu página web sigue en el *2010*')
        self.assertEqual(texto, 'Tu página web|sigue en el 2010')
        self.assertEqual(receta.problemas_de_titulo(texto, 'A'), [])

    def test_uno_que_ni_partido_entra_no_sale_solo(self):
        texto, _aviso = receta.titulo_de_variante(
            una_receta(), 'A', 'Así se mejora tu página web sin tocar una sola línea de código')
        self.assertEqual(len(texto.split('|')), 2)
        self.assertTrue(receta.problemas_de_titulo(texto, 'A'))

    def test_el_corte_de_linea_de_la_persona_se_respeta(self):
        self.assertEqual(receta.partir_titulo('Tu web|es *horrible*'), 'Tu web|es horrible')

    def test_la_etapa_de_los_graficos_vuelve_a_correr_si_cambia_el_titulo(self):
        r = una_receta()
        base = receta.huellas_de_etapas(r, una_variante(), 'A')
        igual = receta.huellas_de_etapas(r, una_variante(texto_gancho='tu web parece del 2010'), 'A')
        otro = receta.huellas_de_etapas(r, una_variante(texto_gancho='Tu web es del 2010'), 'A')
        self.assertEqual(igual, base)
        self.assertEqual([e for e in receta.ETAPAS if otro[e] != base[e]], ['graficos', 'musica'])


MAPA_1B = {'id': '1B·T', 'slug': '1b-t', 'letra': 'B', 'union': 9.15, 'vel': 1.12, 'gancho': [22.533, 31.683],
           'cuerpo': [10.917, 130.9], 'duracion': 129.133}


class ElCorteDeRuido(unittest.TestCase):
    """El corte de ruido de la receta llega al motor como ruido, no como corte de contenido (el lote 2, 1B·T)."""

    def receta_con_ruido(self, origen='ruido'):
        r = una_receta()
        r['cortes'] = [{'desde': 16.32, 'hasta': 17.74, 'origen': 'contenido', 'texto': 'y te hago un'},
                       {'desde': 46.913, 'hasta': 56.813, 'origen': origen, 'texto': None}]
        return r

    def test_va_aparte_del_sacar_en_los_segundos_de_la_variante(self):
        r = self.receta_con_ruido()
        sacar = receta.cortes_de_variante(r, MAPA_1B, 115.304)
        self.assertEqual(receta.ruidos_de_variante(r, MAPA_1B, 115.304), [[40.309, 49.148]])
        self.assertEqual(sacar, [[12.994, 14.262], [115.244, 115.304]], 'el contenido y el aire del final, sin el ruido')

    def test_ruido_o_contenido_es_otra_version_y_otro_corte(self):
        ruido, contenido = self.receta_con_ruido(), self.receta_con_ruido('contenido')
        self.assertNotEqual(receta.huella_receta(ruido), receta.huella_receta(contenido))
        self.assertNotEqual(receta.huellas_de_etapas(ruido, una_variante(), 'A')['corte'],
                            receta.huellas_de_etapas(contenido, una_variante(), 'A')['corte'])
        self.assertEqual(receta.huella_receta(contenido), receta.huella_receta(self.receta_con_ruido('marca')),
                         'una marca saca palabras como un corte de contenido')

    def test_el_motor_lo_toma_como_un_ruido_que_encontro_el(self):
        motor = reel.asm().editar
        trabajo = {'archivos': [{'duracion': 115.304, 'silencios': [], 'ruidos': None}], 'marcas': False}
        automaticos, _avisos = motor.cortes_automaticos(
            trabajo, {}, [{'sacar': [], 'ruidos_decididos': [[40.309, 49.148]], 'refinar': True}])
        self.assertEqual([(a['inicio'], a['fin'], a['origen']) for a in automaticos[0]], [(40.309, 49.148, 'ruido')])
        literal, _avisos = motor.cortes_automaticos(trabajo, {}, [{'tramos': [[0, 50]], 'ruidos_decididos': [[40.3, 49.1]]}])
        self.assertEqual(literal[0], [], 'una decisión literal no recibe nada')


class LaRecetaPropia(unittest.TestCase):
    def test_es_una_copia_abierta_que_recuerda_de_que_version_salio(self):
        r = una_receta()
        propia = receta.copia_propia(r, '1A·T')
        self.assertEqual((propia['estado'], propia['base'], propia['huella'], propia['variante']),
                         ('abierta', r['huella'], None, '1A·T'))
        self.assertEqual(propia['decisiones'], r['decisiones'])
        self.assertEqual(receta.validar_forma(propia), [])
        self.assertEqual(receta.huella_receta(propia), r['huella'], 'sin cambios, renderiza lo mismo que el cuerpo')

    def test_reabrirla_conserva_la_version_del_cuerpo(self):
        r = una_receta()
        cerrada = receta.cerrada(receta.copia_propia(r, '1A·T'))
        self.assertEqual(receta.reabrir(cerrada)['base'], r['huella'])
        self.assertEqual(receta.reabrir(r)['base'], r['huella'], 'la del cuerpo arranca de la versión que reabre')

    def test_se_copia_solo_una_version_cerrada_del_cuerpo(self):
        r = una_receta()
        with self.assertRaises(ValueError):
            receta.copia_propia(receta.reabrir(r), '1A·T')
        with self.assertRaises(ValueError):
            receta.copia_propia(receta.cerrada(receta.copia_propia(r, '1A·T')), '1A·T')

    def test_vive_al_lado_de_la_receta_del_cuerpo(self):
        carpeta = Path('workspace/editar/lote-02/recetas/1-mid')
        for ruta in (carpeta / 'receta.json', carpeta / 'historial' / 'abcd.json', carpeta / 'variantes' / '1a-t.json'):
            self.assertEqual(reel.carpeta_de_la_receta(ruta), carpeta)

    def test_no_sirve_para_otra_variante(self):
        propia = receta.copia_propia(una_receta(), '1C·T')
        with self.assertRaisesRegex(reel.Parar, 'receta propia de 1C·T'):
            reel.comprobar_variante_de_receta(una_variante(), propia)


class UnaVarianteDeVerdad(unittest.TestCase):
    """`reel.py variante --entregar` sobre una variante en el disco, con las etapas del motor reemplazadas."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.trabajo = self.dir / 'trabajo'
        self.trabajo.mkdir()
        self.reel = self.dir / 'reel-mid-v1.mp4'
        self.reel.write_bytes(b'el reel entregado')
        self.receta = una_receta()
        self.ruta_r = self.dir / 'historial' / f'{self.receta["huella"][:16]}.json'
        self.v = una_variante()
        self.v['edicion'] = {'estado': 'lista', 'terminado_en': '2026-11-19T10:00:00-03:00',
                             'entrega': {'archivo': self.reel.as_posix(), 'version': 1,
                                         'sha256': hashlib.sha256(self.reel.read_bytes()).hexdigest()},
                             'decisiones': [{'que': 'x'}]}
        self.ruta_v = self.dir / 'variante.json'
        self.ruta_v.write_text(json.dumps(self.v), encoding='utf-8')

    def correr(self, etapas):
        args = argparse.Namespace(variante=str(self.ruta_v), receta=str(self.ruta_r), entregar=True, hasta=None,
                                  forzar=False)
        with mock.patch.object(reel, 'variante_por_ruta', return_value=(self.ruta_v, json.loads(self.ruta_v.read_text(encoding='utf-8')))), \
                mock.patch.object(reel, 'receta_de', return_value=(self.ruta_r, self.receta)), \
                mock.patch.object(reel, 'comprobar_variante_de_receta', return_value='A'), \
                mock.patch.object(reel, 'sincronizar_ganchos', side_effect=lambda r, _a: r), \
                mock.patch.object(reel, 'carpeta', return_value=self.trabajo), \
                mock.patch.dict(reel.ETAPA, etapas), \
                contextlib.redirect_stdout(io.StringIO()):
            reel.cmd_variante(args)

    def test_sin_nada_nuevo_no_corre_ninguna_etapa_ni_escribe(self):
        self.v['edicion']['entrega']['huella_entrada'] = entrada(self.receta, self.v)
        self.ruta_v.write_text(json.dumps(self.v), encoding='utf-8')
        antes = self.ruta_v.read_bytes()
        corrio = mock.Mock(side_effect=AssertionError('no tenía que correr'))
        with self.assertRaises(receta.SinCambios):
            self.correr({etapa: corrio for etapa in receta.ETAPAS})
        corrio.assert_not_called()
        self.assertEqual(self.ruta_v.read_bytes(), antes)
        self.assertEqual(list(self.trabajo.iterdir()), [], 'ni el resultado ni el caché de etapas')

    def test_un_archivo_entregado_que_cambio_se_vuelve_a_renderizar(self):
        self.v['edicion']['entrega']['huella_entrada'] = entrada(self.receta, self.v)
        self.ruta_v.write_text(json.dumps(self.v), encoding='utf-8')
        self.reel.write_bytes(b'otro contenido')
        falla = mock.Mock(side_effect=receta.NoSaleSola('ancla_no_encontrada', 'la tarjeta no está', 'fuente'))
        with self.assertRaises(receta.NoSaleSola):
            self.correr({'fuente': falla})
        falla.assert_called_once()

    def test_la_que_no_sale_sola_dice_por_que_y_no_pierde_lo_entregado(self):
        edicion_antes = json.loads(self.ruta_v.read_text(encoding='utf-8'))['edicion']
        reel_antes = self.reel.read_bytes()
        falla = mock.Mock(side_effect=receta.NoSaleSola('titulo_no_entra', 'el título del gancho A tiene 27 letras',
                                                        'graficos'))
        with self.assertRaises(receta.NoSaleSola):
            self.correr({'fuente': falla})
        despues = json.loads(self.ruta_v.read_text(encoding='utf-8'))
        self.assertEqual(despues['edicion'], edicion_antes)
        self.assertEqual(self.reel.read_bytes(), reel_antes)
        fallo = despues['receta_fallo']
        self.assertEqual((fallo['codigo'], fallo['etapa'], fallo['huella']),
                         ('titulo_no_entra', 'graficos', self.receta['huella']))
        self.assertIn('27 letras', fallo['motivo'])
        resultado = json.loads((self.trabajo / reel.RECETA_RESULTADO).read_text(encoding='utf-8'))
        self.assertEqual((resultado['resultado'], resultado['codigo']), ('no_sale_sola', 'titulo_no_entra'))


class LaEntrega(unittest.TestCase):
    """`entregar_variante` desde una receta: la huella de entrada, el modo, y el «no salió sola» de antes."""

    def entregar(self, datos_receta, fallo=True):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        carpeta_v = Path(tmp.name) / 'variantes' / '1a-t'
        carpeta_v.mkdir(parents=True)
        trabajo = Path(tmp.name) / 'trabajo'
        trabajo.mkdir()
        v = una_variante()
        if fallo:
            v['receta_fallo'] = {'codigo': 'titulo_no_entra', 'motivo': 'no entra', 'etapa': 'graficos',
                                 'cuando': '2026-11-19T10:00:00-03:00', 'huella': 'x'}
        ruta_v = carpeta_v / 'variante.json'
        ruta_v.write_text(json.dumps(v), encoding='utf-8')
        (trabajo / 'encuadre.json').write_text(json.dumps({'fuente': variantes.ruta_desde_json(
            v['fuente']['archivo']).resolve().as_posix()}), encoding='utf-8')
        video = trabajo / 'final.mp4'
        video.write_bytes(b'reel')
        motor = mock.Mock(copiar_sin_pisar=lambda origen, destino: destino.write_bytes(Path(origen).read_bytes()))
        receta_arg = {'ruta': Path(tmp.name) / 'historial' / 'x.json', 'datos': datos_receta,
                      'mapa': receta.mapa_de_variante(v), 'huella_entrada': 'h-entrada', 'aviso_de_titulo': None}
        args = argparse.Namespace(slug=v['slug_edicion'], video=str(video), nivel='mid', variante=str(ruta_v),
                                  receta=receta_arg)
        hecho = {'duracion_video': 54.3, 'cuadros': 1629}
        with mock.patch.object(reel, 'variante_de', return_value=(ruta_v, v)), \
                mock.patch.object(reel, 'carpeta', return_value=trabajo), \
                mock.patch.object(reel.sello, 'no_aplicado', return_value=[]), \
                mock.patch.object(reel.sello, 'musica_no_aplicada', return_value=[]), \
                mock.patch.object(reel, 'asm', return_value=motor), \
                contextlib.redirect_stdout(io.StringIO()):
            reel.entregar_variante(args, video, hecho)
        return json.loads(ruta_v.read_text(encoding='utf-8'))

    def test_la_del_cuerpo_anota_su_huella_de_entrada_y_saca_el_fallo_de_antes(self):
        datos = self.entregar(una_receta())
        self.assertEqual(datos['edicion']['entrega']['huella_entrada'], 'h-entrada')
        self.assertEqual(datos['edicion']['receta']['modo'], 'cuerpo')
        self.assertNotIn('receta_fallo', datos)

    def test_la_propia_conserva_por_que_se_edito_sola(self):
        datos = self.entregar(receta.cerrada(receta.copia_propia(una_receta(), '1A·T')))
        self.assertEqual(datos['edicion']['receta']['modo'], 'propia')
        self.assertEqual(datos['receta_fallo']['codigo'], 'titulo_no_entra')


if __name__ == '__main__':
    unittest.main()
