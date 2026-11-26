"""Pruebas de las respuestas a las reglas de la persona (issue #104): qué hizo una edición con cada regla que le mandó el
worker, y el aviso de una regla sin respuesta. Es lo que la tarjeta de Para decidir muestra, y no se ve corriendo la
herramienta.

Correr:  python tools/reel/test_reglas.py
"""

import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import receta  # noqa: E402

ENVIADAS = [{'id': 12, 'texto': 'El subtítulo nunca tapa el mentón.'}, {'id': 31, 'texto': 'Sin música en los primeros 3 s.'}]


class RespuestasALasReglas(unittest.TestCase):
    def test_todas_respondidas_quedan_en_el_orden_enviado_con_su_texto(self):
        respuestas = [{'id': '31', 'aplicada': 'si', 'que': 'la música entra en 3,2 s'},
                      {'id': '[12]', 'texto': 'otro texto', 'aplicada': 'no_aplica', 'que': 'no hay subtítulos abajo'}]
        reglas, avisos = receta.reglas_respondidas(ENVIADAS, respuestas)
        self.assertEqual(avisos, [])
        self.assertEqual([r['id'] for r in reglas], [12, 31])
        self.assertEqual(reglas[0]['texto'], 'El subtítulo nunca tapa el mentón.')
        self.assertEqual(reglas[0]['aplicada'], 'no_aplica')

    def test_una_sin_respuesta_es_un_aviso(self):
        reglas, avisos = receta.reglas_respondidas(ENVIADAS, [{'id': 12, 'aplicada': 'si', 'que': 'subí el subtítulo'}])
        self.assertEqual([r['id'] for r in reglas], [12])
        self.assertEqual(avisos, ['La edición no dijo qué hizo con la regla «Sin música en los primeros 3 s.».'])

    def test_una_respuesta_a_una_regla_no_enviada_no_cuenta(self):
        reglas, avisos = receta.reglas_respondidas(ENVIADAS[:1], [{'id': 99, 'aplicada': 'si', 'que': 'algo'}])
        self.assertEqual(reglas, [])
        self.assertEqual(avisos, ['La edición no dijo qué hizo con la regla «El subtítulo nunca tapa el mentón.».'])

    def test_sin_lista_enviada_quedan_como_las_escribio(self):
        respuestas = [{'id': 5, 'que': 'x'}, 'no es un objeto']
        self.assertEqual(receta.reglas_respondidas(None, respuestas), ([{'id': 5, 'que': 'x'}], []))

    def test_sin_reglas_para_el_tipo_no_queda_nada(self):
        self.assertEqual(receta.reglas_respondidas([], [{'id': 5, 'que': 'x'}]), ([], []))

    def test_el_aviso_no_se_repite_y_el_de_antes_se_va(self):
        datos = {'avisos': ['mirar el corte', 'La edición no dijo qué hizo con la regla «Sin música en los primeros 3 s.».'],
                 'reglas': []}
        self.assertEqual(len(receta.con_reglas_respondidas(datos, ENVIADAS[1:])['avisos']), 2)
        respondida = dict(datos, reglas=[{'id': 31, 'aplicada': 'si', 'que': 'entra en 3,2 s'}])
        self.assertEqual(receta.con_reglas_respondidas(respondida, ENVIADAS[1:])['avisos'], ['mirar el corte'])

    def test_la_lista_del_entorno(self):
        self.assertEqual(receta.reglas_enviadas('[{"id": 12, "texto": "Una."}]'), [{'id': 12, 'texto': 'Una.'}])
        self.assertIsNone(receta.reglas_enviadas(None))
        self.assertIsNone(receta.reglas_enviadas(''))
        self.assertIsNone(receta.reglas_enviadas('no es json'))
        self.assertIsNone(receta.reglas_enviadas('[{"texto": "sin id"}]'))


if __name__ == '__main__':
    unittest.main()
