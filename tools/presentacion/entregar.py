#!/usr/bin/env python3
"""
Verifies the animated render and delivers it to the edited folder
(folders.edited of config.json, EDITADOS_DIR in the environment).

It is the delivery of the previous path of the presentation (animar.py,
replaced by editar-yt-mid): editar-yt-mid delivers with subs.py quemar as
"- animado.mp4".

The render is the intro that editar-yt-low joins later with ensamblar.py, which
does not speed it up, cut it or clean it, so it has to arrive ready: sped up
once (VELOCIDAD_INTRO), leveled and in 2K. ensamblar.py only touches its level:
it brings it to the body's and applies one gain to both. It is
compared with the cut it comes from (<slug>.mp4, the output of
editar.py render --verify) and with the prepared body (<salida>/cuerpo.json):

- 2560x1440, at the cut's fps;
- frames: cut frames / speed, within medir.FRAME_TOLERANCE, and exactly the
  prepared body's frames, which is what the composition was built to last;
- audio and video of the same length, within medir.AV_TOLERANCE;
- integrated loudness of the final file at LUFS_OBJETIVO (editar/config.py)
  within medir.LOUDNESS_TOLERANCE, and the true peak under TRUE_PEAK_MAXIMO
  plus medir.TRUE_PEAK_SLACK;
- not mute.

Only when everything passes is the file copied, as
"<DD-MM> presentacion <tema> - editado[ <sufijo>].mp4". That copy is the one
write of the whole flow outside the work folder: the edited folder is
configured by a person for exactly this, and an existing file there is never
replaced.

Usage:
    python tools/presentacion/entregar.py --slug <slug> --tema "sistema operativo IA"
    python tools/presentacion/entregar.py --slug <slug> --salida hf-2k --sufijo "(2K)"
    python tools/presentacion/entregar.py --slug <slug> --solo-verificar
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, 'reconfigure'):
        _stream.reconfigure(encoding='utf-8')

sys.path.insert(0, str(Path(__file__).resolve().parent))

import config  # noqa: E402
import medir  # noqa: E402

FORBIDDEN = re.compile(r'[<>:"/\\|?*]')
FOLDER_NAME = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_-]*$')


def delivery_name(slug, theme, suffix):
    match = re.match(r'^(\d{4})-(\d{2})-(\d{2})-', slug)
    if not match:
        raise RuntimeError('El slug tiene que empezar con la fecha (AAAA-MM-DD-presentacion-<tema>).')
    if not theme:
        theme = re.sub(r'^\d{4}-\d{2}-\d{2}-(presentacion-)?', '', slug).replace('-', ' ')
    theme = ' '.join(theme.split())
    suffix = ' '.join((suffix or '').split())
    for label, value in (('tema', theme), ('sufijo', suffix)):
        if FORBIDDEN.search(value):
            raise RuntimeError(f'El {label} "{value}" no sirve para un nombre de archivo (sin < > : " / \\ | ? *).')
    if not theme:
        raise RuntimeError('Falta el tema para el nombre del archivo.')
    tail = f' {suffix}' if suffix else ''
    return f'{match.group(3)}-{match.group(2)} presentacion {theme} - editado{tail}.mp4'


def open_file(path):
    if sys.platform.startswith('win'):
        os.startfile(str(path))  # noqa: S606 - opens the default player, no shell involved
    elif sys.platform == 'darwin':
        subprocess.Popen(['open', str(path)])
    else:
        subprocess.Popen(['xdg-open', str(path)])


def main():
    parser = argparse.ArgumentParser(description='Verifica el render final y lo entrega en la carpeta de editados.')
    parser.add_argument('--slug', required=True)
    parser.add_argument('--salida', default='hf', help='la carpeta del proyecto (default: hf)')
    parser.add_argument('--video', help='el render a verificar (default: <carpeta>/<slug>-<salida>.mp4)')
    parser.add_argument('--tema', help='el tema para el nombre del archivo (default: el del slug)')
    parser.add_argument('--sufijo', help='texto después de "editado", por ejemplo "(2K)", para no chocar con una entrega anterior')
    parser.add_argument('--solo-verificar', action='store_true', help='verifica y no copia nada')
    parser.add_argument('--no-abrir', action='store_true', help='no abre el reproductor al terminar')
    args = parser.parse_args()
    try:
        config.require_ffmpeg()
        if not FOLDER_NAME.match(args.salida):
            raise RuntimeError(f'--salida es un nombre de carpeta simple, no "{args.salida}".')
        folder = config.work_folder(args.slug)
        project = folder / args.salida
        render = Path(args.video) if args.video else folder / f'{args.slug}-{args.salida}.mp4'
        cut = folder / f'{args.slug}.mp4'
        prepared_path = project / 'cuerpo.json'
        for path, what in ((render, 'el render final'), (cut, 'el corte de editar.py'),
                           (prepared_path, 'el cuerpo preparado (animar.py preparar)')):
            if not path.exists():
                raise RuntimeError(f'Falta {path} ({what}).')
        prepared = json.loads(prepared_path.read_text(encoding='utf-8'))
        cut_info = medir.video_info(cut)
        fps = f'{cut_info["fps_num"]}/{cut_info["fps_den"]}'
        checks, numbers = medir.presentation_checks(render, cut_info['frames'], prepared['velocidad'], fps)
        checks.insert(3, (numbers['frames'] == prepared['fotogramas'],
                          f'fotogramas del cuerpo preparado: {prepared["fotogramas"]} (el render: {numbers["frames"]})'))
        for passed, line in checks:
            print(f'  {"ok   " if passed else "FALLA"} {line}')
        before = prepared.get('sonoridad_corte') or medir.loudness(cut)
        after = numbers.get('loudness')
        if before and after:
            print(f'Sonoridad antes (el corte): {before["I"]:.1f} LUFS, pico real {before["TP"]:.1f} dBTP. '
                  f'Después (el render): {after["I"]:.1f} LUFS, pico real {after["TP"]:.1f} dBTP.')
        if not all(passed for passed, _line in checks):
            print('La verificación no pasó: no se entrega.', file=sys.stderr)
            return 1
        print('Verificación completa.')
        if args.solo_verificar:
            return 0
        name = delivery_name(args.slug, args.tema, args.sufijo)
        destination = config.edited_dir() / name
        if destination.exists():
            raise RuntimeError(f'{destination} ya existe y no se reemplaza. Usar otro --tema o --sufijo, '
                               'o moverlo a mano.')
        partial = destination.with_name(destination.name + '.parcial')
        shutil.copy2(render, partial)
        if partial.stat().st_size != render.stat().st_size:
            partial.unlink()
            raise RuntimeError('La copia quedó incompleta; se borró. Revisar el espacio en disco.')
        partial.replace(destination)
    except (RuntimeError, config.ConfigError, OSError) as problem:
        print(problem, file=sys.stderr)
        return 1
    minutes, seconds = divmod(numbers['video_s'], 60)
    print(f'Entregado: {destination} ({int(minutes)}:{seconds:05.2f}).')
    if not args.no_abrir:
        open_file(destination)
    return 0


if __name__ == '__main__':
    sys.exit(main())
