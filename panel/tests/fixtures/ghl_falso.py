#!/usr/bin/env python3
"""
Un ghl.py de mentira para las pruebas del panel. Nunca sale a la red.

El panel lo corre en lugar de tools/ghl/ghl.py cuando PANEL_GHL_SCRIPT apunta
aca. Imita el contrato de salida del real (`social publicar` y `social
listar`), y lo que contesta se elige por variables de entorno:

    GHL_FALSO_ENSAYO      codigo del ensayo (sin --confirmar). Por omision, 2.
    GHL_FALSO_CONFIRMAR   codigo con --confirmar. Por omision, 0.
    GHL_FALSO_DORMIR      segundos que espera antes de contestar una confirmacion.
    GHL_FALSO_LISTAR      un JSON con la respuesta de `social listar`.
    GHL_FALSO_REGISTRO    un archivo donde anota cada llamada (una linea JSON por argv).
"""

import json
import os
import sys
import time


def main(argv):
    registro = os.environ.get('GHL_FALSO_REGISTRO')
    if registro:
        with open(registro, 'a', encoding='utf-8') as archivo:
            archivo.write(json.dumps(argv, ensure_ascii=False) + '\n')

    if argv[:2] == ['social', 'listar']:
        ruta = os.environ.get('GHL_FALSO_LISTAR')
        datos = json.load(open(ruta, encoding='utf-8')) if ruta else {'total': 0, 'posts': []}
        print(json.dumps(datos))
        return 0

    if argv[:2] != ['social', 'publicar']:
        print(f'ghl falso: no conozco {argv[:2]}', file=sys.stderr)
        return 1

    confirmar = '--confirmar' in argv
    if not confirmar:
        codigo = int(os.environ.get('GHL_FALSO_ENSAYO', '2'))
        if codigo == 2:
            print(json.dumps({'accion': 'crear una publicacion', 'confirmado': False, 'cuerpo': {'argv': argv}}))
        else:
            print(f'ghl falso: el ensayo sale con {codigo}', file=sys.stderr)
        return codigo

    time.sleep(float(os.environ.get('GHL_FALSO_DORMIR', '0')))
    codigo = int(os.environ.get('GHL_FALSO_CONFIRMAR', '0'))
    if codigo == 0:
        estado = argv[argv.index('--estado') + 1] if '--estado' in argv else 'draft'
        cuentas = argv[argv.index('--cuentas') + 1]
        print(json.dumps({'id': f'post-{cuentas}', 'estado': estado, 'media': 'https://cdn.ejemplo.com/x.mp4', 'rescatado': False}))
        return 0
    mensajes = {
        1: 'GoHighLevel fallo del lado del servidor (HTTP 502)',
        2: 'ENSAYO: no se mando nada',
        3: 'Falta GHL_USER_ID: el id del usuario que queda como autor de la publicacion.',
        4: '[ghl] GoHighLevel rechazo la publicacion y no se creo nada: (HTTP 422)',
    }
    print(mensajes.get(codigo, f'ghl falso: codigo {codigo}'), file=sys.stderr)
    return codigo


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
