#!/usr/bin/env python3
"""
Corta los clips descritos en un momentos.json.

Paso 3 de sacar-clips, y deliberadamente tonto: no elige nada, no puntua nada,
no interpreta nada. Lee las decisiones que ya se tomaron y las ejecuta. Si el
recorte quedo mal, se arregla el JSON y se vuelve a correr; no hay criterio
escondido aca que haya que adivinar.

Uso:
    python cortar.py <ruta/momentos.json> [--dry-run]
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

# Windows consoles default to a legacy codepage that cannot encode most of what
# a transcript contains. Force UTF-8 so output is identical on every platform.
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, 'reconfigure'):
        _stream.reconfigure(encoding='utf-8')


def slugify(text, fallback):
    """Un nombre de archivo seguro a partir del titulo del momento."""
    keep = [c.lower() if c.isalnum() else '-' for c in text.strip()]
    slug = ''.join(keep)
    while '--' in slug:
        slug = slug.replace('--', '-')
    slug = slug.strip('-')[:60]
    return slug or fallback


def validar(momento, indice):
    """Devuelve una lista de problemas. Vacia significa que se puede cortar."""
    problemas = []

    inicio = momento.get('inicio')
    fin = momento.get('fin')

    if not isinstance(inicio, (int, float)):
        problemas.append("falta 'inicio' o no es un numero")
    if not isinstance(fin, (int, float)):
        problemas.append("falta 'fin' o no es un numero")

    if isinstance(inicio, (int, float)) and isinstance(fin, (int, float)):
        if fin <= inicio:
            problemas.append(f"'fin' ({fin}) no es posterior a 'inicio' ({inicio})")
        elif fin - inicio < 3:
            problemas.append(f"dura {fin - inicio:.1f}s: es demasiado corto para ser un clip")
        elif fin - inicio > 180:
            problemas.append(f"dura {(fin - inicio) / 60:.1f} min: eso ya no es un clip")

    if not momento.get('titulo'):
        problemas.append("falta 'titulo', que es de donde sale el nombre del archivo")

    if problemas:
        return [f"momento {indice + 1}: {p}" for p in problemas]
    return []


def cortar(fuente, destino, inicio, fin, filtro=None):
    """
    Un corte con ffmpeg, opcionalmente reencuadrado.

    -ss va DESPUES de -i a proposito: antes del input hace un seek rapido pero
    impreciso, que en un clip corto se nota como medio segundo de mas o de menos
    en el arranque. Se paga el tiempo de decodificar y se gana el corte exacto.

    `filtro` es lo que devuelve reencuadre.py. Se recibe ya calculado en vez de
    calcularlo aca: este script sigue sin decidir nada, solo ejecuta.
    """
    cmd = [
        'ffmpeg', '-y',
        '-i', str(fuente),
        '-ss', f'{inicio:.3f}',
        '-to', f'{fin:.3f}',
    ]
    if filtro:
        cmd += ['-vf', filtro]
    cmd += [
        '-c:v', 'libx264', '-preset', 'medium', '-crf', '18',
        '-c:a', 'aac', '-b:a', '192k',
        '-movflags', '+faststart',
        str(destino),
    ]
    resultado = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='replace')
    if resultado.returncode != 0:
        cola = (resultado.stderr or '').strip().splitlines()[-4:]
        return False, '\n'.join(cola)
    return True, ''


def calcular_filtro(fuente, modo):
    """
    Pide el encuadre a reencuadre.py y devuelve el filtro de ffmpeg.

    Se invoca como proceso aparte en vez de importarlo para que los dos scripts
    sigan sirviendo solos: el encuadre se puede revisar a mano antes de
    renderizar, que es la misma razon por la que los momentos viven en un JSON.

    Si algo sale mal, devuelve None y el clip se corta sin reencuadrar. Un clip
    horizontal es un resultado peor; un clip que no existe es un problema.
    """
    script = Path(__file__).parent / 'reencuadre.py'
    resultado = subprocess.run(
        [sys.executable, str(script), str(fuente), '--modo', modo],
        capture_output=True,
        text=True,
        encoding='utf-8',
        errors='replace',
    )
    if resultado.returncode != 0:
        print(f'No pude calcular el reencuadre, corto sin el: {resultado.stderr.strip()}', file=sys.stderr)
        return None
    try:
        return json.loads(resultado.stdout)['filtro']
    except (json.JSONDecodeError, KeyError) as error:
        print(f'El reencuadre devolvio algo raro, corto sin el: {error}', file=sys.stderr)
        return None


def main():
    parser = argparse.ArgumentParser(description='Corta los clips de un momentos.json.')
    parser.add_argument('momentos', help='Ruta al momentos.json')
    parser.add_argument(
        '--dry-run',
        action='store_true',
        help='Valida y muestra que cortaria, sin tocar ffmpeg ni escribir nada.',
    )
    parser.add_argument(
        '--vertical',
        choices=['centro', 'cara'],
        help=(
            'Reencuadra a 9:16. `centro` no necesita nada; `cara` usa OpenCV si esta '
            'instalado y cae a centro si no. Sin este flag, el clip conserva el encuadre original.'
        ),
    )
    args = parser.parse_args()

    ruta = Path(args.momentos)
    if not ruta.exists():
        print(f'No existe el archivo: {ruta}', file=sys.stderr)
        return 1

    try:
        plan = json.loads(ruta.read_text(encoding='utf-8'))
    except json.JSONDecodeError as e:
        print(f'El momentos.json no es JSON valido: {e}', file=sys.stderr)
        return 1

    momentos = plan.get('momentos')
    if not isinstance(momentos, list) or not momentos:
        print("El archivo no tiene una lista 'momentos' con al menos un momento.", file=sys.stderr)
        return 1

    # Validar TODO antes de cortar NADA: un plan a medias deja una carpeta con
    # clips sueltos y sin forma de saber cuales faltan.
    problemas = []
    for i, momento in enumerate(momentos):
        problemas.extend(validar(momento, i))
    if problemas:
        print('El plan tiene problemas, asi que no corte nada:\n', file=sys.stderr)
        for problema in problemas:
            print(f'  - {problema}', file=sys.stderr)
        print('\nHay que corregirlos en el JSON y volver a correr.', file=sys.stderr)
        return 1

    fuente = plan.get('video')
    if not fuente:
        print("Falta 'video' en el JSON: no se de que archivo cortar.", file=sys.stderr)
        return 1

    fuente_path = Path(fuente)
    if not fuente_path.exists():
        print(
            f'No encuentro el video en: {fuente}\n'
            "El campo 'video' tiene que ser la ruta a un archivo en esta maquina. "
            'Si es una URL, primero hay que descargarlo.',
            file=sys.stderr,
        )
        return 1

    if not args.dry_run and shutil.which('ffmpeg') is None:
        print(
            'Falta ffmpeg, que es lo que corta el video.\n'
            'Se instala con:  winget install Gyan.FFmpeg   (o: brew install ffmpeg)\n'
            'Mientras tanto se puede correr con --dry-run para ver el plan.',
            file=sys.stderr,
        )
        return 1

    salida = ruta.parent
    salida.mkdir(parents=True, exist_ok=True)

    # El encuadre se calcula UNA vez para todo el video, no por clip. El sujeto
    # no se muda entre un momento y otro, y calcularlo por clip multiplicaria el
    # muestreo sin cambiar el resultado.
    filtro = None
    if args.vertical:
        filtro = calcular_filtro(fuente_path, args.vertical)
        if filtro:
            print(f'Reencuadre vertical: {filtro}')

    fallados = 0
    for i, momento in enumerate(momentos):
        inicio = float(momento['inicio'])
        fin = float(momento['fin'])
        nombre = f"{i + 1:02d}-{slugify(momento['titulo'], f'clip-{i + 1}')}.mp4"
        destino = salida / nombre
        duracion = fin - inicio

        if args.dry_run:
            print(f'{nombre}  ({inicio:.1f}s -> {fin:.1f}s, {duracion:.1f}s)')
            print(f"   {momento['titulo']}")
            if momento.get('razon'):
                print(f"   por que: {momento['razon']}")
            continue

        print(f'[{i + 1}/{len(momentos)}] {nombre}  ({duracion:.1f}s)')
        ok, error = cortar(fuente_path, destino, inicio, fin, filtro)
        if not ok:
            fallados += 1
            print(f'   fallo: {error}', file=sys.stderr)

    if args.dry_run:
        print(f'\n{len(momentos)} clips planeados. No se escribio nada.')
        return 0

    hechos = len(momentos) - fallados
    print(f'\n{hechos} de {len(momentos)} clips en {salida}')
    return 1 if fallados else 0


if __name__ == '__main__':
    sys.exit(main())
