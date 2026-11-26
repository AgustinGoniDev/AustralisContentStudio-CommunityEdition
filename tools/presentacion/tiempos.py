#!/usr/bin/env python3
"""
Word times on the cut timeline, and plan anchors resolved to seconds.

The transcript (transcripcion.json) is timed against the raw recording. The
overlays play over the cut video, so every word is moved to the cut timeline
using the segments that remain (the "tramos" that editar.py build/render wrote
into cortes.json).

The segments are quantized to the frame grid with the editor's own function
(editar.cuantizar), the same one the render uses. Mapping with the raw
decimal segments would drift a little at every splice, and a presentation has
dozens of them.

A word counts as heard when at least 0.1 s of it (or half of it, if shorter)
falls inside a kept segment. Whisper's word edges can be off by a couple of
tenths, so a pure midpoint rule would drop words that are clearly in the video
(the first "Buenas" of 2026-10-07 starts, per Whisper, before the silence the
detector measured). Words fully inside a removed part are not heard and cannot
be used as anchors.
"""

import difflib
import json
import re
import unicodedata
from pathlib import Path

MIN_OVERLAP = 0.1
SLIVER = 0.02
MAX_OFFSET = 2.0
"""Largest "desfase" accepted on an anchor. It is a fine adjustment around a
word, not a way to place an overlay by absolute second."""


class PlanError(RuntimeError):
    """A plan problem, already worded for the person who wrote the plan."""


def normalize(text):
    """Case-, accent- and punctuation-insensitive form of a token."""
    decomposed = unicodedata.normalize('NFKD', str(text))
    stripped = ''.join(ch for ch in decomposed if not unicodedata.combining(ch))
    return re.sub(r'[^0-9a-z]+', '', stripped.lower())


def tokens(text):
    return [token for token in (normalize(part) for part in str(text).split()) if token]


def _read_json(path, what):
    if not path.exists():
        raise PlanError(f'Falta {path} ({what}).')
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except json.JSONDecodeError as error:
        raise PlanError(f'{path} no es JSON válido: {error}') from error


def load_words(folder):
    """Every transcribed word with its time on the raw recording."""
    transcript = _read_json(Path(folder) / 'transcripcion.json', 'la transcripción con palabras')
    words = []
    for segment in transcript.get('segmentos') or []:
        for word in segment.get('palabras') or []:
            text = str(word.get('texto', '')).strip()
            if not text:
                continue
            words.append({
                'texto': text,
                'norm': normalize(text),
                'src_start': float(word['inicio']),
                'src_end': float(word['fin']),
            })
    if not words:
        raise PlanError(
            'La transcripción no trae tiempos por palabra. Volver a analizar con '
            '--transcribe 0 (editar.py analyze).'
        )
    return words


def read_work(folder):
    """trabajo.json of a single-recording analysis: (work, the one source file)."""
    work = _read_json(Path(folder) / 'trabajo.json', 'el análisis de editar.py')
    files = work.get('archivos') or []
    if len(files) != 1:
        raise PlanError(
            f'El análisis tiene {len(files)} archivos. El borrador de editar-yt-mid trabaja con '
            'una sola grabación por video.'
        )
    return work, files[0]


def read_cuts(folder):
    """cortes.json with its resolved "tramos", refusing a stale or multi-part one."""
    path = Path(folder) / 'cortes.json'
    cuts = _read_json(path, 'la decisión de corte')
    if 'tramos_por_archivo' in cuts:
        raise PlanError(f'{path} es de varias partes; acá se espera una sola grabación.')
    if not cuts.get('tramos'):
        raise PlanError(
            f'{path} no tiene "tramos". Los escribe editar.py build (y render): '
            'correr build antes de seguir.'
        )
    return cuts


class Timeline:
    """The timeline of one presentation: segments, duration and words.

    With speed 1 it is the cut as editar.py renders it. With the prepared body
    (animar.py preparar), the cut is sped up by `speed` and every word time is
    divided by it, so each overlay lands on the sped-up voice while its own
    animation keeps its design speed. `frames` is then the frame count of the
    prepared body, which is what the composition has to last.
    """

    def __init__(self, folder, editor, speed=1.0, frames=None):
        self.folder = Path(folder)
        self.speed = float(speed)
        if self.speed <= 0:
            raise PlanError(f'Velocidad inválida: {speed}.')
        if self.speed != 1.0 and frames is None:
            raise PlanError('Con el cuerpo acelerado hace falta su cantidad de fotogramas.')
        _work, source = read_work(self.folder)
        info = source['info']
        self.source_path = Path(source['ruta'])
        self.source_duration = float(source['duracion'])
        self.fps_num = int(info['fps_num'])
        self.fps_den = int(info['fps_den'])
        self.fps = self.fps_num / self.fps_den
        self.silences = source.get('silencios') or []

        raw = read_cuts(self.folder)['tramos']
        frequency = int((source.get('audio') or {}).get('frecuencia') or 48000)
        quantized = editor.cuantizar(
            [(float(a), float(b)) for a, b in raw], self.fps_num, self.fps_den, frequency,
        )
        self.segments = []
        offset_frames = 0
        for frame_start, frame_end, _s0, _s1 in quantized:
            self.segments.append({
                'src_start': frame_start * self.fps_den / self.fps_num,
                'src_end': frame_end * self.fps_den / self.fps_num,
                'cut_start': offset_frames * self.fps_den / self.fps_num,
            })
            offset_frames += frame_end - frame_start
        self.cut_frames = offset_frames
        self.cut_duration = offset_frames * self.fps_den / self.fps_num
        self.frames = offset_frames if frames is None else int(frames)
        self.duration = self.frames * self.fps_den / self.fps_num

        self.all_words = load_words(self.folder)
        self.words = []
        for word in self.all_words:
            mapped = self._map_word(word)
            if mapped:
                self.words.append(mapped)

    def _map_word(self, word):
        """The word on the cut timeline, or None if it is not heard.

        Whisper stretches some words over a pause, and the silence cut then
        splits them across two segments. The word starts where its first kept
        part starts and ends where its last kept part ends. Slivers under
        SLIVER seconds do not count as a kept part: they are rounding at a
        splice, not sound.
        """
        length = max(word['src_end'] - word['src_start'], 1e-6)
        parts = []
        for segment in self.segments:
            overlap = min(word['src_end'], segment['src_end']) - max(word['src_start'], segment['src_start'])
            if overlap > SLIVER:
                parts.append(segment)
        heard = sum(
            min(word['src_end'], s['src_end']) - max(word['src_start'], s['src_start']) for s in parts
        )
        if not parts or heard < min(MIN_OVERLAP, length / 2):
            return None
        first, last = parts[0], parts[-1]
        start = first['cut_start'] + max(0.0, word['src_start'] - first['src_start'])
        end = last['cut_start'] + min(last['src_end'] - last['src_start'], word['src_end'] - last['src_start'])
        return dict(word, start=round(start / self.speed, 3), end=round(end / self.speed, 3))

    # ------------------------------------------------------------------
    # Anchors
    # ------------------------------------------------------------------

    def _matches(self, wanted, words):
        size = len(wanted)
        return [
            index for index in range(len(words) - size + 1)
            if all(words[index + k]['norm'] == wanted[k] for k in range(size))
        ]

    def _context(self, index, size=1):
        before = ' '.join(w['texto'] for w in self.words[max(0, index - 3):index])
        found = ' '.join(w['texto'] for w in self.words[index:index + size])
        after = ' '.join(w['texto'] for w in self.words[index + size:index + size + 3])
        return f'...{before} [{found}] {after}...'.strip()

    def resolve(self, anchor, where):
        """Seconds on the cut timeline for an anchor. Raises PlanError."""
        if isinstance(anchor, str):
            anchor = {'frase' if len(anchor.split()) > 1 else 'palabra': anchor}
        if not isinstance(anchor, dict):
            raise PlanError(
                f'{where}: se espera una palabra, una frase o un objeto como '
                '{"palabra": "capas", "ocurrencia": 1}.'
            )
        unknown = set(anchor) - {'palabra', 'frase', 'ocurrencia', 'desfase'}
        if unknown:
            raise PlanError(f'{where}: no entiendo {sorted(unknown)} en el momento.')
        if ('palabra' in anchor) == ('frase' in anchor):
            raise PlanError(f'{where}: el momento lleva "palabra" o "frase", una de las dos.')
        text = anchor.get('palabra') or anchor.get('frase')
        wanted = tokens(text)
        if not wanted:
            raise PlanError(f'{where}: el momento está vacío.')
        if 'palabra' in anchor and len(wanted) > 1:
            raise PlanError(f'{where}: "{text}" son varias palabras; usar "frase".')

        offset = anchor.get('desfase', 0)
        if not isinstance(offset, (int, float)) or isinstance(offset, bool) or abs(offset) > MAX_OFFSET:
            raise PlanError(
                f'{where}: "desfase" tiene que ser un número entre -{MAX_OFFSET} y {MAX_OFFSET} segundos.'
            )

        found = self._matches(wanted, self.words)
        if not found:
            in_cut = self._matches(wanted, self.all_words)
            if in_cut:
                times = ', '.join(f'{self.all_words[i]["src_start"]:.1f} s' for i in in_cut[:5])
                raise PlanError(
                    f'{where}: "{text}" solo aparece en partes que se cortaron '
                    f'(en la grabación original: {times}). No se escucha en el video.'
                )
            vocabulary = sorted({w['norm'] for w in self.words})
            close = difflib.get_close_matches(wanted[0], vocabulary, n=4, cutoff=0.6)
            hint = f' Parecidas en la transcripción: {", ".join(close)}.' if close else ''
            raise PlanError(f'{where}: "{text}" no aparece en la transcripción.{hint}')

        occurrence = anchor.get('ocurrencia')
        if occurrence is None:
            if len(found) > 1:
                options = '\n'.join(
                    f'      {n}) {self.words[i]["start"]:.2f} s  {self._context(i, len(wanted))}'
                    for n, i in enumerate(found, 1)
                )
                raise PlanError(
                    f'{where}: "{text}" aparece {len(found)} veces. Agregar "ocurrencia" '
                    f'(1 a {len(found)}) o usar una frase más larga:\n{options}'
                )
            occurrence = 1
        if not isinstance(occurrence, int) or isinstance(occurrence, bool) or occurrence < 1:
            raise PlanError(f'{where}: "ocurrencia" tiene que ser un entero desde 1.')
        if occurrence > len(found):
            raise PlanError(
                f'{where}: "{text}" aparece {len(found)} vez/veces y se pidió la ocurrencia {occurrence}.'
            )
        start = self.words[found[occurrence - 1]]['start'] + float(offset)
        return round(min(max(start, 0.0), self.duration), 3)

    # ------------------------------------------------------------------
    # Output
    # ------------------------------------------------------------------

    def as_dict(self):
        return {
            'duracion': round(self.duration, 4),
            'fotogramas': self.frames,
            'velocidad': self.speed,
            'fotogramas_del_corte': self.cut_frames,
            'fps': f'{self.fps_num}/{self.fps_den}',
            'tramos': [[round(s['src_start'], 4), round(s['src_end'], 4)] for s in self.segments],
            'palabras': [[w['texto'], w['start'], w['end']] for w in self.words],
        }

    def readable(self, per_line=12):
        """The heard words with their cut time, a few per line."""
        lines = []
        for index in range(0, len(self.words), per_line):
            chunk = self.words[index:index + per_line]
            lines.append(f'[{chunk[0]["start"]:7.2f}] ' + ' '.join(w['texto'] for w in chunk))
        return '\n'.join(lines)
