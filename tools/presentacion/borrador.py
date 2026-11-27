#!/usr/bin/env python3
"""
A quick, low-quality render of the proposed cut, to watch it before approving.

It is not the deliverable: the cut that the animations use is rendered by
editar.py render --verify after the approval. This one exists because a
person approves a cut that removes words much better by watching the splice
than by reading it.

It cuts with the editor's own frame-exact filtergraph (editar.cuantizar and
armar_filtergraph), so what is watched is what the real render will keep;
only the encode is faster (libx264 veryfast, CRF 23).

Usage:
    python tools/presentacion/borrador.py --slug <slug>
"""

import argparse
import subprocess
import sys
from datetime import datetime
from pathlib import Path

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, 'reconfigure'):
        _stream.reconfigure(encoding='utf-8')

sys.path.insert(0, str(Path(__file__).resolve().parent))

import config  # noqa: E402
import tiempos  # noqa: E402

STALE_AFTER = 2.0
"""Seconds between build writing cortes.json and a later edit of the file that
mean the "tramos" no longer match "sacar"."""


def check_fresh(path, cuts):
    resolved = cuts.get('resuelto')
    if not resolved:
        return
    written = datetime.fromisoformat(resolved).timestamp()
    if path.stat().st_mtime - written > STALE_AFTER:
        raise RuntimeError(
            f'{path} cambió después del último build, así que sus "tramos" no reflejan "sacar". '
            'Volver a correr editar.py build.'
        )


def main():
    parser = argparse.ArgumentParser(description='Borrador rápido del corte propuesto.')
    parser.add_argument('--slug', required=True)
    args = parser.parse_args()
    try:
        config.require_ffmpeg()
        editor = config.load_editor()
        folder = config.work_folder(args.slug)
        _work, source = tiempos.read_work(folder)
        cuts = tiempos.read_cuts(folder)
        check_fresh(folder / 'cortes.json', cuts)
        info = source['info']
        audio = source.get('audio') or {}
        frequency = int(audio.get('frecuencia') or 48000)
        segments = editor.cuantizar(
            [(float(a), float(b)) for a, b in cuts['tramos']], info['fps_num'], info['fps_den'], frequency,
        )
        graph, count = editor.armar_filtergraph([segments])
        graph_path = folder / 'filtergraph-borrador.txt'
        graph_path.write_text(graph, encoding='utf-8')
        destination = folder / f'{args.slug}-borrador.mp4'
        if destination.resolve() == Path(source['ruta']).resolve():
            raise RuntimeError('El borrador coincide con el original: no se escribe.')
        command = [
            'ffmpeg', '-y', '-hide_banner', '-loglevel', 'error',
            '-i', str(source['ruta']),
            editor.bandera_de_filtergraph(), str(graph_path),
            '-map', '[vout]', '-map', '[aout]',
            '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '23', '-pix_fmt', 'yuv420p',
            '-fps_mode', 'cfr', '-r', f'{info["fps_num"]}/{info["fps_den"]}',
            '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', str(destination),
        ]
        result = subprocess.run(command, capture_output=True, text=True, encoding='utf-8', errors='replace')
        if result.returncode != 0:
            raise RuntimeError(f'ffmpeg falló armando el borrador:\n{result.stderr[-1500:]}')
    except (RuntimeError, tiempos.PlanError, config.ConfigError) as problem:
        print(problem, file=sys.stderr)
        return 1
    kept = sum(b - a for a, b in cuts['tramos'])
    print(f'Borrador: {destination} ({count} tramos, {kept:.1f} s). No es la entrega: es para aprobar el corte.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
