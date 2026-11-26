#!/usr/bin/env python3
"""
Arma una hoja para comparar tipografias sobre un fotograma real del video.

Existe porque la tipografia de un clip no se elige leyendo nombres. Se elige
mirando el mismo titulo y el mismo subtitulo, sobre la misma imagen, uno al
lado del otro. Esto renderiza exactamente eso y no toca nada mas.

Usa el mismo `subtitular.py` que usa el render de verdad, asi que lo que se ve
en la hoja es lo que va a salir en el clip: mismo cuerpo, mismo contorno, misma
banda, mismos margenes.

Uso:
    python probar-tipografia.py <video> --segundo 480 \\
        --titulo "El que haces ya lo tenes" --subtitulo "prompt o en" \\
        --salida hoja.png

    # con una tipografia que no esta instalada en el sistema
    python probar-tipografia.py <video> --segundo 480 --fontsdir /tmp/fuentes \\
        --fuentes "Arial Black,Impact,Montserrat ExtraBold"
"""

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import subtitular  # noqa: E402

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, 'reconfigure'):
        _stream.reconfigure(encoding='utf-8')

# Las que hay en cualquier Windows, mas la del sistema visual del area. La
# ultima no esta instalada: se pasa con --fontsdir.
CANDIDATAS = 'Arial Black,Impact,Bahnschrift,Segoe UI Black'

# Ancho de cada panel en la hoja. Cinco paneles de 360 entran en una pantalla
# sin achicar tanto como para no poder juzgar el contorno.
ANCHO_PANEL = 360

# Cuanto se avanza dentro del ASS antes de sacar el fotograma, para que el
# titulo ya haya terminado de aparecer.
ESPERA = 1.0

# Tipografia de las etiquetas. No es una candidata: es la que dice cual es cual.
FUENTE_ETIQUETA_ESC = r'C\:/Windows/Fonts/arial.ttf'


def ruta_de_filtro(ruta, desde):
    """Una ruta como la lee libavfilter: relativa a `desde`, sin dos puntos.

    Verificado: el `fontsdir` del filtro `ass` NO acepta una ruta absoluta de
    Windows con ningun escapado — ni `C\\:/`, ni `C\\\\:/`, ni entre comillas.
    Los dos puntos son el separador de opciones del filtro y el parseo muere
    con un error que ni menciona la ruta. Relativa no tiene dos puntos y anda.
    """
    return Path(os.path.relpath(str(ruta), str(desde))).as_posix()


def correr(comando, cwd=None):
    return subprocess.run(comando, cwd=cwd, capture_output=True, text=True, encoding='utf-8', errors='replace')


def panel(video, segundo, titulo, subtitulo, fuente, carpeta, fontsdir, cuerpo, margen_abajo):
    """Renderiza un fotograma con el titulo y el subtitulo en una tipografia."""
    nombre = subtitular._escapar(fuente).replace(' ', '_')
    ass = carpeta / f'{nombre}.ass'
    # Una sola palabra falsa, con tiempo suficiente para que este en pantalla
    # cuando se saca el fotograma.
    palabras = [{'inicio': 0.0, 'fin': 30.0, 'texto': subtitulo}]
    ass.write_text(
        subtitular.construir(
            palabras,
            titulo=titulo,
            duracion=30.0,
            fuente=fuente,
            cuerpo=cuerpo,
            margen_abajo=margen_abajo,
            titulo_segundos=30.0,
        ),
        encoding='utf-8',
    )

    salida = carpeta / f'{nombre}.png'
    opciones = f':fontsdir={ruta_de_filtro(fontsdir, carpeta)}' if fontsdir else ''
    etiqueta = fuente.replace(':', '')
    filtro = (
        f'scale=1080:1920:in_range=full:out_range=limited,format=yuv420p,'
        f"ass='{ass.name}'{opciones},"
        f'scale={ANCHO_PANEL}:-2,'
        # La etiqueta va sobre una barra abajo, fuera de la imagen util.
        f'drawbox=x=0:y=ih-46:w=iw:h=46:color=black@0.85:t=fill,'
        f"drawtext=fontfile='{FUENTE_ETIQUETA_ESC}':text='{etiqueta}':"
        f'fontcolor=white:fontsize=22:x=(w-text_w)/2:y=h-34'
    )
    # El fotograma se toma un segundo DESPUES del arranque del ASS. En t=0 el
    # titulo esta a mitad del fundido de entrada y sale invisible: la hoja
    # quedaria comparando cinco subtitulos y ningun titulo.
    resultado = correr(
        [
            'ffmpeg', '-hide_banner', '-v', 'error', '-y',
            '-ss', f'{segundo - ESPERA:.2f}', '-i', str(Path(video).resolve()),
            '-vf', filtro, '-ss', f'{ESPERA}', '-frames:v', '1', salida.name,
        ],
        cwd=str(carpeta),
    )
    if resultado.returncode != 0:
        print(f'  {fuente}: fallo\n{resultado.stderr[-500:]}', file=sys.stderr)
        return None
    print(f'  {fuente}: ok', file=sys.stderr)
    return salida


def main():
    parser = argparse.ArgumentParser(description='Hoja de comparacion de tipografias sobre un fotograma real.')
    parser.add_argument('video', help='Video del que sacar el fotograma')
    parser.add_argument('--segundo', type=float, required=True, help='En que segundo del video')
    parser.add_argument('--titulo', default='El que haces ya lo tenes. Falta el como')
    parser.add_argument('--subtitulo', default='no tienen procesos')
    parser.add_argument('--salida', required=True, help='PNG de la hoja')
    parser.add_argument('--fuentes', default=CANDIDATAS, help='Nombres separados por coma')
    parser.add_argument('--fontsdir', default=None, help='Carpeta con tipografias no instaladas')
    parser.add_argument('--cuerpo', type=int, default=78)
    parser.add_argument('--margen-abajo', type=int, default=818)
    args = parser.parse_args()

    if shutil.which('ffmpeg') is None:
        print('No encontre `ffmpeg`. En Windows: winget install Gyan.FFmpeg', file=sys.stderr)
        return 1
    if not Path(args.video).exists():
        print(f'No existe: {args.video}', file=sys.stderr)
        return 1

    fontsdir = str(Path(args.fontsdir).resolve()) if args.fontsdir else None
    fuentes = [f.strip() for f in args.fuentes.split(',') if f.strip()]

    with tempfile.TemporaryDirectory() as tmp:
        carpeta = Path(tmp)
        paneles = []
        for fuente in fuentes:
            hecho = panel(
                args.video, args.segundo, args.titulo, args.subtitulo, fuente,
                carpeta, fontsdir, args.cuerpo, args.margen_abajo,
            )
            if hecho:
                paneles.append(hecho)

        if not paneles:
            print('No salio ningun panel.', file=sys.stderr)
            return 1

        entradas = []
        for hecho in paneles:
            entradas += ['-i', hecho.name]
        destino = Path(args.salida).resolve()
        destino.parent.mkdir(parents=True, exist_ok=True)
        resultado = correr(
            [
                'ffmpeg', '-hide_banner', '-v', 'error', '-y', *entradas,
                '-filter_complex', f'hstack=inputs={len(paneles)}',
                str(destino),
            ],
            cwd=str(carpeta),
        )
        if resultado.returncode != 0:
            print(f'No pude armar la hoja:\n{resultado.stderr[-800:]}', file=sys.stderr)
            return 1

    print(f'{destino}', file=sys.stderr)
    return 0


if __name__ == '__main__':
    sys.exit(main())
