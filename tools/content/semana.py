#!/usr/bin/env python3
"""
Las fechas de una semana de publicación: qué pieza sale qué día y cuándo se graba.

La cadencia y los días son de la persona y están en brand/canales.md; la
capacidad los lee y los pasa acá. Este script solo hace la cuenta de fechas, que
no se hace de cabeza.

    python tools/content/semana.py --publica outlier:jueves,outlier:domingo,servicio:martes+ \
        [--graba outlier:martes,servicio:jueves] [--fecha AAAA-MM-DD]

- La semana empieza el lunes. Sin --fecha, es la que empieza el lunes que viene,
  o esta si hoy es lunes. Con --fecha, la semana de esa fecha.
- Cada día es `slot:dia`. El `+` al final del día lo pasa a la semana siguiente
  (un video que se graba esta semana y sale el martes que viene).
- Avisa los días de publicación que ya pasaron.
"""

from __future__ import annotations

import argparse
import datetime as dt
import sys
import unicodedata

DAYS = {'lunes': 0, 'martes': 1, 'miercoles': 2, 'jueves': 3, 'viernes': 4, 'sabado': 5, 'domingo': 6}
NAMES = ['lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábado', 'domingo']


class WeekError(ValueError):
    pass


def _plain(text: str) -> str:
    text = unicodedata.normalize('NFKD', text.strip().lower())
    return ''.join(ch for ch in text if not unicodedata.combining(ch))


def monday_of(reference: dt.date | None, today: dt.date) -> dt.date:
    if reference is not None:
        return reference - dt.timedelta(days=reference.weekday())
    return today + dt.timedelta(days=(7 - today.weekday()) % 7)


def parse_slots(value: str) -> list[tuple[str, int]]:
    """'outlier:jueves,servicio:martes+' -> [('outlier', 3), ('servicio', 8)]: días desde el lunes."""
    out = []
    for part in [p for p in (value or '').split(',') if p.strip()]:
        if ':' not in part:
            raise WeekError(f'"{part}" no tiene la forma slot:dia (por ejemplo outlier:jueves)')
        slot, day = (x.strip() for x in part.split(':', 1))
        next_week = day.endswith('+')
        key = _plain(day.rstrip('+'))
        if not slot or key not in DAYS:
            raise WeekError(f'"{part}": el día es uno de {", ".join(NAMES)}')
        out.append((slot, DAYS[key] + (7 if next_week else 0)))
    return out


def plan(publishes: list[tuple[str, int]], records: list[tuple[str, int]], monday: dt.date,
         today: dt.date) -> list[str]:
    lines = ['semana %d-W%02d, lunes %s' % (*monday.isocalendar()[:2], monday)]
    for slot, offset in publishes:
        day = monday + dt.timedelta(days=offset)
        late = ' (ya pasó)' if day < today else ''
        lines.append(f'publica {slot} {NAMES[day.weekday()]} {day}{late}')
    for slot, offset in records:
        day = monday + dt.timedelta(days=offset)
        lines.append(f'se graba {slot} {NAMES[day.weekday()]} {day}')
    return lines


def main(argv: list[str] | None = None, today: dt.date | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser(description='Las fechas de una semana de publicación.')
    parser.add_argument('--publica', required=True, help='slot:dia separados por coma; dia+ es la semana siguiente')
    parser.add_argument('--graba', default='', help='slot:dia separados por coma (opcional)')
    parser.add_argument('--fecha', help='AAAA-MM-DD: la semana de esa fecha')
    args = parser.parse_args(argv)
    today = today or dt.date.today()
    try:
        reference = dt.date.fromisoformat(args.fecha) if args.fecha else None
        lines = plan(parse_slots(args.publica), parse_slots(args.graba), monday_of(reference, today), today)
    except (WeekError, ValueError) as error:
        print(error, file=sys.stderr)
        return 1
    print('\n'.join(lines))
    return 0


if __name__ == '__main__':
    sys.exit(main())
