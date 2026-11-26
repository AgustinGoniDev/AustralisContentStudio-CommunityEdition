#!/usr/bin/env python3
"""
The transcription's glossary: what Whisper writes wrong, and how it goes.

The entries live in `brand/glosario.json`, which belongs to the person: they add a line when a subtitle shows a word
written wrong, and every later transcript comes out corrected. They are applied once, when a transcript is written:
`transcribir.py` (and everything that runs it: afinar.py for the clips, the step that chooses the moments of a
recording, editar.py) and `subs.py palabras` (the reels). So every later reader sees the same words: the burned
subtitles, the choice of moments, the checks. They are never applied back to a transcript already written: the words
of a clip already rendered change only when it is rendered again.

The file:

    {"entradas": [{"dice": "clod", "va": "Claude"}, {"dice": "por mid", "va": "por Meet"}]}

An entry whose `dice` has a space is a phrase, matched as a sequence of words; one without is a single word. Both
ignore case and keep the punctuation stuck to the word; a single word also keeps the case of its first letter.

Without the file, or with it empty, nothing is corrected and stderr says so: a transcription does not die for it.

    python tools/transcribir/glosario.py      # the glossary in force and where it came from
"""

from __future__ import annotations

import json
import re
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, 'reconfigure'):
        _stream.reconfigure(encoding='utf-8')

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import studio_config  # noqa: E402  the root, config.json and brand/

FILE = Path('brand') / 'glosario.json'
"""The person's glossary, under the repository root."""

PARTS = re.compile(r'^(\W*)(.*?)(\W*)$')
"""A word as (leading punctuation, nucleus, trailing punctuation): the nucleus is corrected, the comma stays."""

JOIN_PAIRS: tuple[tuple[str, str], ...] = (('claude', 'code'),)
"""Two words a subtitle never splits (subs.py capturar). A layout rule, not a correction: it is not in the file."""


@dataclass(frozen=True)
class Glossary:
    entries: dict[str, str]
    """What is heard → how it goes, as brand/glosario.json has it."""
    source: str
    """`archivo` (brand/glosario.json) or `ninguno` (no file, or an empty one)."""
    read_at: str | None
    """When the file was last changed (ISO, local time), or None without entries."""

    def summary(self) -> dict[str, Any]:
        """What a transcript records about the glossary it was corrected with."""
        return {'entradas': len(self.entries), 'leido_en': self.read_at, 'fuente': self.source}


# ---------------------------------------------------------------------------
# Applying it
# ---------------------------------------------------------------------------


def _nucleus(text: str) -> str:
    match = PARTS.match(text)
    return match.group(2).lower() if match else text.lower()


def _replace_phrases(words: list[dict[str, Any]], phrases: Sequence[tuple[list[str], str]]) -> list[dict[str, Any]]:
    """Replace sequences of words, sharing the time of the original stretch among the new ones.

    It is needed when the model gets a construction wrong rather than a word: «1500 y vender auditoria» where it says
    «1500 ni vender la auditoria». A word-by-word map cannot do it: changing «y» for «ni» would break every other «y».
    The trailing punctuation of the stretch's last word goes to the last new word.
    """
    out: list[dict[str, Any]] = []
    index = 0
    while index < len(words):
        for target, value in phrases:
            size = len(target)
            if index + size > len(words):
                continue
            if [_nucleus(w['texto']) for w in words[index:index + size]] != target:
                continue
            stretch = words[index:index + size]
            start, end = stretch[0]['inicio'], stretch[-1]['fin']
            match = PARTS.match(stretch[-1]['texto'])
            tail = match.group(3) if match else ''
            new = value.split()
            step = (end - start) / len(new)
            for position, text in enumerate(new):
                out.append({
                    **{key: val for key, val in stretch[min(position, size - 1)].items() if key not in ('inicio', 'fin', 'texto')},
                    'inicio': round(start + position * step, 2),
                    'fin': round(start + (position + 1) * step, 2),
                    'texto': text + (tail if position == len(new) - 1 else ''),
                })
            index += size
            break
        else:
            out.append(words[index])
            index += 1
    return out


def apply(words: list[dict[str, Any]], entries: Mapping[str, str]) -> list[dict[str, Any]]:
    """The words ({'inicio', 'fin', 'texto', ...}) with the entries applied: phrases first, longest first, then words.

    The phrases go first and from the longest down, so a phrase of three words is not hidden by one of two. A single
    word keeps its punctuation and, when it opened a sentence, its capital letter: «Anda» does not come back as
    «anda» in the middle of a subtitle. Other keys of a word (its segment, its time in the source) are kept.
    """
    if not entries:
        return words
    phrases = sorted(
        (([_nucleus(token) for token in key.split()], value) for key, value in entries.items() if ' ' in key.strip()),
        key=lambda pair: -len(pair[0]),
    )
    phrases = [(target, value) for target, value in phrases if all(target) and value.strip()]
    if phrases:
        words = _replace_phrases(words, phrases)

    single = {key.strip().lower(): value for key, value in entries.items() if ' ' not in key.strip()}
    for word in words:
        match = PARTS.match(word['texto'])
        if not match:
            continue
        head, nucleus, tail = match.groups()
        replacement = single.get(nucleus.lower())
        if replacement is not None:
            if nucleus[:1].isupper():
                replacement = replacement[:1].upper() + replacement[1:]
            word['texto'] = f'{head}{replacement}{tail}'
    return words


def apply_to_text(text: str, entries: Mapping[str, str]) -> str:
    """A line of text (a segment of a transcript) with the entries applied, as `apply` would leave its words."""
    tokens = text.split()
    if not tokens or not entries:
        return text
    words = [{'inicio': 0.0, 'fin': 0.0, 'texto': token} for token in tokens]
    return ' '.join(word['texto'] for word in apply(words, entries))


def correct_segment(segment: dict[str, Any], entries: Mapping[str, str]) -> dict[str, Any]:
    """A segment of `transcribir.py` ({'texto', 'palabras'?}) with its text and its words corrected the same way."""
    if not entries:
        return segment
    segment['texto'] = apply_to_text(segment['texto'], entries)
    if isinstance(segment.get('palabras'), list):
        segment['palabras'] = apply(segment['palabras'], entries)
    return segment


# ---------------------------------------------------------------------------
# Reading it
# ---------------------------------------------------------------------------


def find_root(start: Path = HERE) -> Path:
    """The repository root, from the studio's configuration layer."""
    return studio_config.ROOT


def _read_file(path: Path) -> dict[str, str] | None:
    """The entries of a glossary file, or None when it is missing. A file that cannot be read is an error."""
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as error:
        raise ValueError(f'No se pudo leer el glosario {path}: {error}') from error
    items = data.get('entradas') if isinstance(data, dict) else None
    if not isinstance(items, list):
        raise ValueError(f'{path} tiene que tener "entradas": [{{"dice": "...", "va": "..."}}].')
    return {
        item['dice']: item['va']
        for item in items
        if isinstance(item, dict) and isinstance(item.get('dice'), str) and isinstance(item.get('va'), str)
        and item['dice'].strip()
    }


_loaded: Glossary | None = None


def load(
    refresh: bool = False,
    *,
    root: Path | None = None,
    say: Callable[[str], None] = lambda text: print(text, file=sys.stderr),
) -> Glossary:
    """The glossary in force, from brand/glosario.json. Read once per process unless `refresh` or `root`.

    One line on stderr says how many corrections it has, or that there are none.
    """
    global _loaded
    if _loaded is not None and not refresh and root is None:
        return _loaded
    base = root or find_root()
    path = base / FILE
    entries = _read_file(path)
    if not entries:
        say(f'Sin glosario: {FILE.as_posix()} {"no está" if entries is None else "no tiene entradas"}. '
            'La transcripción sale sin corregir.')
        glossary = Glossary(entries={}, source='ninguno', read_at=None)
    else:
        read_at = datetime.fromtimestamp(path.stat().st_mtime).isoformat(timespec='seconds')
        say(f'Glosario de {FILE.as_posix()}: {len(entries)} correcciones.')
        glossary = Glossary(entries=entries, source='archivo', read_at=read_at)
    if root is None:
        _loaded = glossary
    return glossary


def main() -> int:
    glossary = load(say=lambda _text: None)
    origin = {
        'archivo': f'de {FILE.as_posix()}',
        'ninguno': f'vacío: {FILE.as_posix()} no está o no tiene entradas',
    }[glossary.source]
    print(f'Glosario {origin}: {len(glossary.entries)} correcciones.')
    for wrong in sorted(glossary.entries, key=str.lower):
        print(f'  {wrong} → {glossary.entries[wrong]}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
