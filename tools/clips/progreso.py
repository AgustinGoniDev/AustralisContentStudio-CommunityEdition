#!/usr/bin/env python3
"""
El progreso de un motor largo, escrito en disco para que el panel lo siga.

Vive en su propio modulo porque lo usan dos herramientas: montar.py (clips) y
editar.py (video largo). Una capacidad vive en un solo lugar: si cada motor
tuviera su copia, el JSON que lee el panel se desviaria en la primera
correccion que se hiciera en una sola de las dos.

La forma del JSON es un contrato con el panel (`ProgresoSchema` en
panel/lib/modulos/clips.ts). Cambiar un campo aca obliga a cambiarlo alla.
"""

import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

# Reemplazar un archivo que OneDrive esta sincronizando, o que el panel esta
# leyendo, falla un instante con PermissionError. Se reintenta un rato corto
# antes de darlo por perdido.
REINTENTOS = 10
ESPERA_REINTENTO = 0.5


def reemplazar(temporal, destino):
    """`os.replace` con un reintento corto.

    Es la unica forma de que un archivo cambie de golpe: quien lo lea ve el
    viejo o el nuevo, nunca uno a medio escribir. En una carpeta de OneDrive el
    destino puede estar abierto por la sincronizacion justo en ese instante.

    Vive aca y no en montar.py porque el progreso tiene el mismo problema: el
    panel lee progreso.json cada dos segundos, y un reemplazo sin reintento
    tumbaba el montaje entero por un archivo que solo informa.
    """
    for intento in range(REINTENTOS):
        try:
            os.replace(temporal, destino)
            return
        except PermissionError:
            if intento == REINTENTOS - 1:
                raise
            time.sleep(ESPERA_REINTENTO)


def _ahora():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


class Progreso:
    """Deja en disco por donde va el montaje, para que se pueda mirar de afuera.

    El panel no puede saberlo preguntandole al motor: durante los minutos que
    tarda el render, el agente que lo lanzo emite UNA llamada de herramienta y
    despues silencio, porque el subproceso le es opaco. El unico que sabe que va
    por el clip dos de tres es este script.

    Se escribe en la carpeta del slug y no en --salida, que puede estar fuera
    del repositorio: el panel no lee ahi.

    `paso` y `unidad` arrancan en 'montar' y 'clips' porque es lo que escribia
    montar.py cuando la clase vivia ahi. Otro motor los cambia con escribir().
    """

    def __init__(self, carpeta, slug, total, activo=True):
        self.ruta = Path(carpeta) / 'progreso.json'
        self.activo = activo
        self.datos = {
            'paso': 'montar',
            'slug': slug,
            'iniciado': _ahora(),
            'actualizado': _ahora(),
            'estado': 'corriendo',
            'unidad': 'clips',
            'total': total,
            'hechos': 0,
            'salteados': 0,
            'actual': None,
            'detalle': None,
        }
        self.escribir()

    def escribir(self, **cambios):
        if not self.activo:
            return
        self.datos.update(cambios)
        self.datos['actualizado'] = _ahora()
        # Atomico: el panel poletea este archivo cada dos segundos y leer uno a
        # medio escribir le daria un JSON roto justo mientras avanza.
        temporal = self.ruta.with_suffix('.json.tmp')
        temporal.write_text(json.dumps(self.datos, ensure_ascii=False, indent=2), encoding='utf-8')
        try:
            reemplazar(temporal, self.ruta)
        finally:
            # Si el reemplazo se rindio, el .tmp no queda tirado en la carpeta.
            if temporal.exists():
                temporal.unlink()

    def hecho(self):
        self.escribir(hechos=self.datos['hechos'] + 1)

    def salteado(self):
        self.escribir(salteados=self.datos['salteados'] + 1)

    def cerrar(self, estado, detalle=None):
        self.escribir(estado=estado, detalle=detalle, actual=None)
