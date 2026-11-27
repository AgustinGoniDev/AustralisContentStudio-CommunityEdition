#!/usr/bin/env python3
"""
Las claves y la configuracion del paquete ghl, en un solo lugar.

Todo sale de la capa de configuracion del estudio (`tools/studio_config.py`):
la raiz por el marcador `.studio-root`, las claves del entorno o de `.env`, y
la zona horaria de `config.json`. Ninguna clave se imprime, ni siquiera dentro
de un mensaje de error: el error dice que variable falta y donde se define.

Las variables:

    GHL_API_KEY          la clave de la integracion privada de la subcuenta
    GHL_LOCATION_ID      el id de la subcuenta
    GHL_USER_ID          el usuario que firma las publicaciones (solo al confirmar)
    GHL_SOCIAL_ACCOUNTS  las cuentas sociales, "nombre=id,nombre=id"
"""

from __future__ import annotations

import sys
from datetime import datetime, timezone, tzinfo
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import studio_config  # noqa: E402  la raiz, las claves y config.json

RAIZ = studio_config.ROOT
ARCHIVO_ENV = studio_config.ENV_FILE


class ConfigError(Exception):
    """Falta configuracion, o la que hay no se puede interpretar.

    El CLI la distingue de un error de red o de la API: esto no se reintenta,
    lo resuelve una persona con /conectar. Sale con codigo 3.
    """


def leer_env(nombre: str, defecto: str | None = None) -> str | None:
    """Una variable: primero el entorno, despues el .env de la raiz. Vacia cuenta como ausente."""
    return studio_config.secret(nombre) or defecto


def _falta(nombre: str, que_es: str) -> str:
    return (
        f'Falta {nombre}: {que_es}.\n'
        f'  Se define en {ARCHIVO_ENV} como {nombre}=<valor>, o como variable de entorno.\n'
        f'  /conectar, en Claude Code, guia el bloque GoHighLevel.'
    )


def credenciales(api_key: str | None = None) -> tuple[str, str]:
    """La clave y el id de la subcuenta, en ese orden. El argumento gana sobre el entorno y el .env."""
    clave = (api_key or '').strip() or leer_env('GHL_API_KEY')
    if not clave:
        raise ConfigError(_falta('GHL_API_KEY', 'la clave de la integracion privada de GoHighLevel'))
    location_id = leer_env('GHL_LOCATION_ID')
    if not location_id:
        raise ConfigError(_falta('GHL_LOCATION_ID', 'el id de la subcuenta de GoHighLevel'))
    return clave, location_id


def mapa_env(nombre: str) -> dict[str, str]:
    """Una variable con formato "clave=valor,clave=valor", como GHL_SOCIAL_ACCOUNTS.

    Devuelve {} si la variable no esta. Levanta ConfigError si un item no tiene
    "=" o si una clave se repite; el mensaje dice la posicion o la clave, nunca
    el valor.
    """
    crudo = leer_env(nombre)
    if not crudo:
        return {}
    mapa: dict[str, str] = {}
    for posicion, item in enumerate(crudo.split(','), start=1):
        limpio = item.strip()
        if not limpio:
            continue
        corte = limpio.find('=')
        if corte < 0:
            raise ConfigError(f'El item {posicion} de {nombre} no tiene "=". El formato es clave=valor,clave=valor.')
        clave = limpio[:corte].strip()
        if not clave:
            raise ConfigError(f'El item {posicion} de {nombre} no tiene clave antes del "=".')
        if clave in mapa:
            raise ConfigError(f'La clave "{clave}" aparece dos veces en {nombre}: tiene que quedar una sola.')
        valor = limpio[corte + 1:].strip()
        if len(valor) >= 2 and valor[0] == valor[-1] and valor[0] in '"\'':
            valor = valor[1:-1]
        mapa[clave] = valor
    return mapa


_zona_cache: tzinfo | None = None


def zona() -> tzinfo:
    """La zona horaria de trabajo: `timezone` de config.json.

    Es en la que se lee una fecha escrita a mano sin zona y en la que se decide
    a que dia pertenece una publicacion. Si el sistema no tiene la base de
    zonas (Windows sin el paquete tzdata), se usa la zona de esta maquina y se
    avisa: es la mejor aproximacion, y el aviso dice como arreglarlo.
    """
    global _zona_cache
    if _zona_cache is not None:
        return _zona_cache
    nombre = studio_config.timezone()
    try:
        _zona_cache = ZoneInfo(nombre)
    except (ZoneInfoNotFoundError, ValueError):
        print(f'[ghl] no encontre la zona "{nombre}" de config.json; uso la de esta maquina. '
              f'En Windows, `pip install tzdata` la agrega.', file=sys.stderr)
        _zona_cache = datetime.now().astimezone().tzinfo or timezone.utc
    return _zona_cache
