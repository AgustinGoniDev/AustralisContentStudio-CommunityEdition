"""Pruebas de la entrega de una variante en modo panel que no necesitan ffmpeg ni videos: lo que decidió la edición
tiene que quedar anotado en decisiones.json antes de entregar (issue #95).

Correr:  python tools/reel/test_entrega.py
"""

import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import reel  # noqa: E402


class LoQueDecidioLaEdicion(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.trabajo = Path(tmp.name)

    def escribir(self, datos):
        ruta = self.trabajo / 'decisiones.json'
        ruta.write_text(json.dumps(datos), encoding='utf-8')
        return ruta

    def test_sin_decisiones_json_no_se_entrega(self):
        with self.assertRaisesRegex(reel.Parar, 'Falta .*decisiones.json'):
            reel.exigir_decisiones(self.trabajo, {})

    def test_un_decisiones_json_sin_decisiones_no_alcanza(self):
        for datos in ({'decisiones': [], 'avisos': ['mirar el corte']}, {'nota': None}, ['no es un objeto']):
            self.escribir(datos)
            with self.assertRaisesRegex(reel.Parar, 'no tiene decisiones'):
                reel.exigir_decisiones(self.trabajo, {})

    def test_las_decisiones_de_la_edicion_anterior_no_valen_para_esta(self):
        ruta = self.escribir({'decisiones': [{'que': 'toma', 'decision': 'la segunda', 'motivo': 'la última buena'}]})
        hace_una_hora = time.time() - 3600
        os.utime(ruta, (hace_una_hora, hace_una_hora))
        anterior = {'edicion': {'estado': 'lista', 'terminado_en': reel.variantes.ahora()}}
        with self.assertRaisesRegex(reel.Parar, 'es de la edición anterior'):
            reel.exigir_decisiones(self.trabajo, anterior)

    def test_las_de_esta_edicion_se_entregan(self):
        anterior = {'edicion': {'estado': 'error', 'terminado_en': '2026-11-18T21:00:00-03:00'}}
        self.escribir({'decisiones': [{'que': 'corte', 'decision': 'saqué la cola', 'motivo': 'después del llamado'}]})
        reel.exigir_decisiones(self.trabajo, anterior)
        reel.exigir_decisiones(self.trabajo, {})


if __name__ == '__main__':
    unittest.main()
