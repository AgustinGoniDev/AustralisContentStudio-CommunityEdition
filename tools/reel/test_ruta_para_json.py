"""ruta_para_json through a link of a workspace folder.

workspace/editar may be a link to another drive (a directory junction on Windows, made here only for the test). A path given by its repository letters, or
already resolved through the junction, is stored repo-relative: never the other drive's absolute path.
reel.py's rel() is the same function.
"""

import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import variantes  # noqa: E402


def enlazar(destino, enlace):
    """A directory junction on Windows (no admin rights needed), a symlink elsewhere."""
    if os.name == 'nt':
        import _winapi
        _winapi.CreateJunction(str(destino), str(enlace))
    else:
        os.symlink(destino, enlace, target_is_directory=True)


class RutaParaJsonPorJunction(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        base = Path(self._tmp.name).resolve()
        self.repo = base / 'repo'
        self.real = base / 'fuera' / 'editar'
        (self.repo / 'workspace').mkdir(parents=True)
        (self.real / 'lote-01' / 'variantes' / '1a').mkdir(parents=True)
        (self.real / 'lote-01' / 'variantes' / '1a' / 'variante.json').write_text('{}', encoding='utf-8')
        enlazar(self.real, self.repo / 'workspace' / 'editar')
        self._raiz = variantes.RAIZ
        variantes.RAIZ = self.repo

    def tearDown(self):
        variantes.RAIZ = self._raiz
        enlace = self.repo / 'workspace' / 'editar'
        # The link goes first, on its own: the cleanup must never walk through it.
        if os.name == 'nt':
            os.rmdir(enlace)
        else:
            enlace.unlink()
        self._tmp.cleanup()

    def test_por_las_letras_del_repositorio(self):
        ruta = self.repo / 'workspace' / 'editar' / 'lote-01' / 'variantes' / '1a' / 'variante.json'
        self.assertEqual(variantes.ruta_para_json(ruta), 'workspace/editar/lote-01/variantes/1a/variante.json')

    def test_ya_resuelta_a_traves_de_la_junction(self):
        ruta = (self.repo / 'workspace' / 'editar' / 'lote-01' / 'variantes' / '1a' / 'variante.json').resolve()
        self.assertTrue(ruta.is_relative_to(self.real))
        self.assertEqual(variantes.ruta_para_json(ruta), 'workspace/editar/lote-01/variantes/1a/variante.json')

    def test_fuera_del_repositorio_queda_absoluta(self):
        ruta = self.real.parent / 'otra.mp4'
        self.assertEqual(variantes.ruta_para_json(ruta), ruta.resolve().as_posix())


if __name__ == '__main__':
    unittest.main()
