#!/usr/bin/env python3
"""
Las conexiones opcionales del estudio —YouTube, GoHighLevel y OpenAI—: qué
claves tienen valor, sin mostrar ninguna, y la prueba de OpenAI.

Claude no lee .env. Para saber si una conexión está configurada corre este
script, que dice el nombre de cada clave y si tiene valor, nunca el valor. Las
claves las pega la persona en el editor: `abrir` crea .env copiando
.env.example si falta (nunca pisa uno que existe) y lo abre.

Cada bloque es opcional. Sin ninguno, los clips y la edición andan igual.

Uso, desde la raíz del repositorio:
    python tools/setup/connections.py estado [--json]   qué bloque está configurado
    python tools/setup/connections.py abrir             crea .env si falta y lo abre en el editor
    python tools/setup/connections.py probar openai     una llamada real a la API de OpenAI, sin costo

Las pruebas de YouTube y de GoHighLevel las hacen sus propias herramientas:
    node tools/youtube-channel-admin/setup-auth.js                      autoriza el canal
    node tools/youtube-channel-admin/fetch-metrics.js --dias 7 --videos 1
    python tools/ghl/ghl.py probar

Códigos de salida de `probar`: 0 la clave sirve; 1 la API la rechazó o no
respondió; 3 falta configurar.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import ssl
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import studio_config  # noqa: E402  la raíz y la lectura de una clave por su nombre

EXAMPLE_FILE = studio_config.ROOT / '.env.example'
USER_AGENT = 'content-studio-setup/0.1'

EXIT_OK, EXIT_FAILED, EXIT_NOT_CONFIGURED = 0, 1, 3

BLOCKS: dict[str, dict[str, Any]] = {
    'youtube': {
        'name': 'YouTube',
        # Cada clave requerida acepta nombres alternativos: el cliente OAuth de
        # Google es uno solo y la herramienta acepta el nombre general.
        'required': [('YOUTUBE_CLIENT_ID', 'GOOGLE_CLIENT_ID'), ('YOUTUBE_CLIENT_SECRET', 'GOOGLE_CLIENT_SECRET')],
        'optional': ['YOUTUBE_REDIRECT_PORT'],
        'tool': 'tools/youtube-channel-admin/setup-auth.js',
        'tokens': 'tools/youtube-channel-admin/.tokens.json',
        'enables': 'publicar y medir los videos del canal propio, y transcribir sus videos no públicos',
    },
    'ghl': {
        'name': 'GoHighLevel',
        'required': [('GHL_API_KEY',), ('GHL_LOCATION_ID',)],
        'optional': ['GHL_USER_ID', 'GHL_SOCIAL_ACCOUNTS'],
        'tool': 'tools/ghl/ghl.py',
        'tokens': None,
        'enables': 'programar las publicaciones desde el panel, con el Social Planner de GoHighLevel',
    },
    'openai': {
        'name': 'OpenAI',
        'required': [('OPENAI_API_KEY',)],
        'optional': [],
        'tool': None,
        'tokens': None,
        'enables': 'generar imágenes (miniaturas, ilustraciones), con costo por uso',
    },
}


# ------------------------------------------------------------------------- estado

def _has_value(name: str) -> bool:
    return bool(studio_config.secret(name))


def block_state(key: str) -> dict[str, Any]:
    """El estado de un bloque: qué claves tienen valor, si está la herramienta y si está autorizado."""
    block = BLOCKS[key]
    required = []
    for names in block['required']:
        present = next((name for name in names if _has_value(name)), None)
        required.append({'name': names[0], 'aliases': list(names[1:]), 'value': present is not None,
                         'defined_as': present})
    optional = [{'name': name, 'value': _has_value(name)} for name in block['optional']]
    filled = sum(1 for item in required if item['value'])
    if filled == 0:
        state = 'apagado'
    elif filled < len(required):
        state = 'a medias'
    else:
        state = 'configurado'
    tool = block['tool']
    tool_present = (studio_config.ROOT / tool).is_file() if tool else None
    tokens = block['tokens']
    authorized = (studio_config.ROOT / tokens).is_file() if tokens else None
    if state == 'configurado' and authorized:
        state = 'autorizado'
    return {
        'block': key, 'name': block['name'], 'state': state, 'required': required, 'optional': optional,
        'tool': tool, 'tool_present': tool_present, 'tokens': tokens, 'authorized': authorized,
        'enables': block['enables'],
    }


def state() -> dict[str, Any]:
    return {
        'env_file': studio_config.ENV_FILE.is_file(),
        'blocks': [block_state(key) for key in BLOCKS],
    }


def _print_state(data: dict[str, Any]) -> None:
    for block in data['blocks']:
        print(f'{block["name"]}: {block["state"]}')
        for item in block['required']:
            alias = f' (o {", ".join(item["aliases"])})' if item['aliases'] else ''
            print(f'  {item["name"]}{alias}: {"con valor" if item["value"] else "sin valor"}')
        for item in block['optional']:
            print(f'  {item["name"]} (opcional): {"con valor" if item["value"] else "sin valor"}')
        if block['tokens']:
            print(f'  autorización ({block["tokens"]}): {"está" if block["authorized"] else "no está"}')
        if block['tool']:
            print(f'  herramienta ({block["tool"]}): '
                  f'{"está" if block["tool_present"] else "no está en esta versión"}')
        if block['state'] in ('apagado', 'a medias'):
            print(f'  Sin este bloque queda apagado: {block["enables"]}.')
        print()
    if data['env_file']:
        print('.env: está (los valores no se muestran)')
    else:
        print('.env: no está. `python tools/setup/connections.py abrir` lo crea desde .env.example y lo abre.')


# -------------------------------------------------------------------------- abrir

def ensure_env() -> bool:
    """Crea .env copiando .env.example si falta. Devuelve True si lo creó. Nunca pisa uno que existe."""
    if studio_config.ENV_FILE.exists():
        return False
    if not EXAMPLE_FILE.is_file():
        studio_config.ENV_FILE.write_text('', encoding='utf-8')
    else:
        shutil.copyfile(EXAMPLE_FILE, studio_config.ENV_FILE)
    return True


def _editor_command(path: Path) -> list[str]:
    """El editor de texto con que se abre .env: VS Code si está, si no el del sistema.

    Nunca un editor de terminal: quedaría esperando dentro de un comando que no
    tiene terminal propia.
    """
    code = shutil.which('code')
    if code:
        return [code, str(path)]
    if sys.platform == 'darwin':
        return ['open', '-t', str(path)]
    if os.name == 'nt':
        return ['notepad.exe', str(path)]
    return ['xdg-open', str(path)]


def open_env() -> int:
    created = ensure_env()
    path = studio_config.ENV_FILE
    if created:
        print(f'Creé {path} copiando .env.example.')
    command = _editor_command(path)
    try:
        kwargs: dict[str, Any] = {'stdin': subprocess.DEVNULL, 'stdout': subprocess.DEVNULL,
                                  'stderr': subprocess.DEVNULL}
        if os.name == 'nt':
            kwargs['creationflags'] = getattr(subprocess, 'DETACHED_PROCESS', 0)
        else:
            kwargs['start_new_session'] = True
        subprocess.Popen(command, **kwargs)
    except OSError as error:
        print(f'No pude abrir el editor ({error}). Abrí a mano este archivo: {path}')
        return EXIT_FAILED
    print(f'Abrí {path} en el editor.')
    print('Pegá cada valor después del signo =, sin comillas ni espacios, guardá el archivo y avisá.')
    return EXIT_OK


# ------------------------------------------------------------------------- probar

def probe_openai() -> int:
    """Una llamada real a la API de OpenAI: el listado de modelos, que no tiene costo."""
    key = studio_config.secret('OPENAI_API_KEY')
    if not key:
        print('OPENAI_API_KEY no tiene valor en .env. Se pega con `python tools/setup/connections.py abrir`.')
        return EXIT_NOT_CONFIGURED
    request = urllib.request.Request('https://api.openai.com/v1/models',
                                     headers={'Authorization': f'Bearer {key}', 'User-Agent': USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            data = json.loads(response.read().decode('utf-8'))
    except urllib.error.HTTPError as error:
        reasons = {
            401: 'la clave no es válida o se revocó',
            403: 'la clave no tiene permiso para esta API, o la cuenta no está habilitada en esta región',
            429: 'la cuenta llegó a su límite o no tiene crédito cargado',
        }
        print(f'OpenAI rechazó la llamada (HTTP {error.code}): {reasons.get(error.code, "error de la API")}.')
        return EXIT_FAILED
    except urllib.error.URLError as error:
        reason = error.reason
        if isinstance(reason, ssl.SSLCertVerificationError) or 'CERTIFICATE_VERIFY_FAILED' in str(reason):
            print('No se pudo verificar el certificado de la API. En una Mac con el Python de python.org, '
                  'se arregla corriendo «Install Certificates.command» desde la carpeta de Python en Aplicaciones.')
        else:
            print(f'No hubo respuesta de la API de OpenAI ({reason}). Revisá la conexión a internet.')
        return EXIT_FAILED
    except (TimeoutError, OSError) as error:
        print(f'No hubo respuesta de la API de OpenAI ({error}). Revisá la conexión a internet.')
        return EXIT_FAILED
    models = [str(item.get('id', '')) for item in data.get('data', [])]
    image_models = [m for m in models if 'image' in m or m.startswith('dall-e')]
    print(f'OpenAI respondió: la clave sirve. La cuenta ve {len(models)} modelos, '
          f'{len(image_models)} de imagen.')
    if not image_models:
        print('Ningún modelo de imagen a la vista: puede faltar verificar la organización en la '
              'configuración de la cuenta de OpenAI.')
    return EXIT_OK


# ------------------------------------------------------------------------- main

def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8')

    parser = argparse.ArgumentParser(description='Las conexiones opcionales del estudio.')
    sub = parser.add_subparsers(dest='command', required=True)
    st = sub.add_parser('estado', help='Qué bloque está configurado, sin mostrar valores')
    st.add_argument('--json', action='store_true')
    sub.add_parser('abrir', help='Crea .env desde .env.example si falta y lo abre en el editor')
    pr = sub.add_parser('probar', help='La prueba real de un bloque')
    pr.add_argument('bloque', choices=['openai'],
                    help='YouTube y GoHighLevel se prueban con sus herramientas (ver la ayuda del script)')
    args = parser.parse_args(argv)

    if args.command == 'estado':
        data = state()
        if args.json:
            print(json.dumps(data, ensure_ascii=False, indent=2))
        else:
            _print_state(data)
        return EXIT_OK
    if args.command == 'abrir':
        return open_env()
    return probe_openai()


if __name__ == '__main__':
    sys.exit(main())
