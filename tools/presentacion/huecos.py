#!/usr/bin/env python3
"""
Finds the stretches without voice that the silence cut alone leaves dirty.

The silence detector of editar.py removes every quiet stretch with a margin on
each side. A long gap with a noise inside (a knock on the desk, a click, a
breath) is not one silence but several, and each noise survives as a fraction
of a second of nothing. On 2026-10-07 two such gaps (9.7 s and 31.4 s) had to
be added to "sacar" by hand.

A gap counts when there is no word in it for at least --minimo seconds and the
detector does not cover it with a single silence. The proposed cut keeps
MARGIN seconds next to each word. The tail after the last word is always
proposed. None of these cuts removes anything said, so they go into "sacar"
without asking; cuts that remove words still need a person's approval.

The first seconds are not special here: a gap without voice removes nothing
of the hook. The rule about the first seconds is about cutting words.

Usage:
    python tools/presentacion/huecos.py --slug <slug>
    python tools/presentacion/huecos.py --slug <slug> --escribir
"""

import argparse
import json
import sys
from pathlib import Path

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, 'reconfigure'):
        _stream.reconfigure(encoding='utf-8')

sys.path.insert(0, str(Path(__file__).resolve().parent))

import config  # noqa: E402
import tiempos  # noqa: E402

MIN_GAP = 1.0
MARGIN = 0.05
"""Seconds kept next to the word on each side. The 2026-10-07 hand cuts sat
between 0.03 and 0.09 s from Whisper's word edges and were approved after
watching the draft. One video: re-measure as more come in."""

TAIL_MARGIN = 0.4
"""Seconds kept after the last word before cutting the tail (the 2026-10-07
cut was 0.41 s after it)."""

SINGLE_SILENCE_SLACK = 0.05


def find_gaps(words, silences, duration, minimum):
    proposed, skipped = [], []
    for before, after in zip(words, words[1:]):
        gap = after['src_start'] - before['src_end']
        if gap < minimum:
            continue
        start = round(before['src_end'] + MARGIN, 3)
        end = round(after['src_start'] - MARGIN, 3)
        touching = [s for s in silences if s['fin'] > start and s['inicio'] < end]
        covered = (
            len(touching) == 1
            and touching[0]['inicio'] <= start + SINGLE_SILENCE_SLACK
            and touching[0]['fin'] >= end - SINGLE_SILENCE_SLACK
        )
        entry = {
            'inicio': start, 'fin': end, 'duracion': round(end - start, 2),
            'entre': [before['texto'], after['texto']], 'silencios': len(touching),
        }
        (skipped if covered else proposed).append(entry)
    last = words[-1]
    tail_start = round(last['src_end'] + TAIL_MARGIN, 3)
    if duration - tail_start > 0.1:
        proposed.append({
            'inicio': tail_start, 'fin': 'fin', 'duracion': round(duration - tail_start, 2),
            'entre': [last['texto'], '(final del archivo)'], 'silencios': None,
        })
    return proposed, skipped


def overlaps(a, b, duration):
    a_end = duration if a[1] == 'fin' else float(a[1])
    b_end = duration if b[1] == 'fin' else float(b[1])
    return float(a[0]) < b_end and float(b[0]) < a_end


def main():
    parser = argparse.ArgumentParser(description='Tramos sin voz para sumar a "sacar".')
    parser.add_argument('--slug', required=True)
    parser.add_argument('--minimo', type=float, default=MIN_GAP,
                        help=f'segundos sin palabras para considerar un hueco (default: {MIN_GAP})')
    parser.add_argument('--escribir', action='store_true', help='los suma a "sacar" en cortes.json')
    args = parser.parse_args()
    try:
        folder = config.work_folder(args.slug)
        _work, source = tiempos.read_work(folder)
        words = tiempos.load_words(folder)
    except (RuntimeError, tiempos.PlanError) as problem:
        print(problem, file=sys.stderr)
        return 1
    duration = float(source['duracion'])
    proposed, skipped = find_gaps(words, source.get('silencios') or [], duration, args.minimo)

    for item in proposed:
        print(f'  sacar [{item["inicio"]}, {json.dumps(item["fin"])}]  {item["duracion"]} s sin voz, '
              f'entre "{item["entre"][0]}" y "{item["entre"][1]}"')
    for item in skipped:
        print(f'  sin tocar {item["inicio"]}-{item["fin"]} ({item["duracion"]} s): lo cubre un solo silencio, '
              'el detector lo saca solo')
    if not proposed:
        print('No hay tramos sin voz que el detector de silencios deje sucios.')
        return 0
    print(json.dumps([[item['inicio'], item['fin']] for item in proposed]))

    if not args.escribir:
        return 0
    path = folder / 'cortes.json'
    data = json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}
    if 'archivos' in data:
        print(f'{path} es de varias partes; acá se espera una sola grabación.', file=sys.stderr)
        return 1
    current = list(data.get('sacar') or [])
    added = []
    for item in proposed:
        candidate = [item['inicio'], item['fin']]
        if any(overlaps(candidate, existing, duration) for existing in current):
            print(f'  ya cubierto en "sacar": {candidate}')
            continue
        current.append(candidate)
        added.append(candidate)
    current.sort(key=lambda r: float(r[0]))
    data['sacar'] = current
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f'Sumados {len(added)} tramo(s) a "sacar" en {path}. Volver a correr editar.py build.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
