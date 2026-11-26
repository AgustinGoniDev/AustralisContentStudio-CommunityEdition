#!/usr/bin/env python3
"""
Measurements and checks shared by `animar.py preparar` and `entregar.py`.

The loudness is measured with pegar.py's own two-pass loudnorm measurement
(medir_loudnorm), not a second implementation: the presentation is the intro
that ensamblar.py joins, which levels with those same pegar.py functions, and
both have to agree on what -17 LUFS means.

The checks compare a file with the cut it comes from (the output of
editar.py render --verify), never with numbers written by hand.
"""

import json
import re
import subprocess

import config

FRAME_TOLERANCE = 2
"""Frames a sped-up file may differ from cut frames / speed. setpts and the fps
filter round the first and the last frame to the grid, one frame each at most.
The composition then renders the prepared body's frames exactly, which is
checked separately."""

AV_TOLERANCE = 0.05
"""Seconds of allowed difference between the audio and video streams. The
1080p render of 2026-10-07 measured 0.007 s; atempo works in windows and the
AAC frames are 1024 samples, so a little more is normal."""

LOUDNESS_TOLERANCE = 1.0
"""LU around config.LUFS_OBJETIVO (editar/config.py) for the integrated
loudness of a delivered presentation."""

TRUE_PEAK_SLACK = 0.5
"""dB over config.TRUE_PEAK_MAXIMO allowed in the delivered file: every AAC
encode after the leveling can move the true peak a few tenths."""

SILENT_MAX = -60.0
"""A max_volume at or under this is an empty track (ffmpeg reports -91 dB for
digital silence)."""


def probe(path):
    """(video, audio) streams with frames counted from packets, sizes and durations."""
    result = subprocess.run(
        ['ffprobe', '-v', 'error', '-count_packets',
         '-show_entries', 'stream=codec_type,nb_read_packets,duration,r_frame_rate,width,height',
         '-of', 'json', str(path)],
        capture_output=True, text=True, encoding='utf-8', errors='replace',
    )
    if result.returncode != 0:
        raise RuntimeError(f'ffprobe no pudo leer {path}: {result.stderr.strip()[-300:]}')
    streams = json.loads(result.stdout or '{}').get('streams') or []
    video = next((s for s in streams if s.get('codec_type') == 'video'), None)
    audio = next((s for s in streams if s.get('codec_type') == 'audio'), None)
    if video is None:
        raise RuntimeError(f'{path} no tiene video.')
    return video, audio


def video_info(path):
    video, _audio = probe(path)
    num, den = (int(x) for x in video['r_frame_rate'].split('/'))
    return {
        'frames': int(video['nb_read_packets']),
        'fps_num': num, 'fps_den': den,
        'width': int(video['width']), 'height': int(video['height']),
    }


def peak_volume(path):
    result = subprocess.run(
        ['ffmpeg', '-hide_banner', '-nostats', '-i', str(path), '-vn', '-af', 'volumedetect', '-f', 'null', '-'],
        capture_output=True, text=True, encoding='utf-8', errors='replace',
    )
    match = re.search(r'max_volume:\s*(-?[\d.]+|-inf) dB', result.stderr)
    if not match:
        raise RuntimeError(f'volumedetect no devolvió el pico de {path}.')
    return float('-inf') if 'inf' in match.group(1) else float(match.group(1))


def loudness(path):
    """{'I': integrated LUFS, 'TP': true peak dBTP, 'LRA': LU}, or None for a mute track."""
    engine = config.load_editor().config
    measured = config.load_joiner().medir_loudnorm(path, engine.LUFS_OBJETIVO)
    if measured is None:
        return None
    return {
        'I': float(measured['input_i']),
        'TP': float(measured['input_tp']),
        'LRA': float(measured['input_lra']),
    }


def presentation_checks(path, cut_frames, speed, fps):
    """Every check of a sped-up, leveled 2K presentation, as (passed, line).

    Does not stop at the first failure, so one run shows everything that is off.
    Returns (checks, measured) where measured has the numbers for the report.
    """
    engine = config.load_editor().config
    checks = []
    video, audio = probe(path)
    width, height = int(video['width']), int(video['height'])
    checks.append(((width, height) == (config.OUTPUT_WIDTH, config.OUTPUT_HEIGHT),
                   f'tamaño: {width}x{height} (se espera {config.OUTPUT_WIDTH}x{config.OUTPUT_HEIGHT})'))
    checks.append((video['r_frame_rate'] == fps, f'fps: {video["r_frame_rate"]} (el corte: {fps})'))
    frames = int(video['nb_read_packets'])
    expected = cut_frames / speed
    checks.append((abs(frames - expected) <= FRAME_TOLERANCE,
                   f'fotogramas: {frames} (corte {cut_frames} / {speed} = {expected:.1f}, '
                   f'tolerancia ±{FRAME_TOLERANCE})'))
    measured = {'frames': frames, 'video_s': float(video['duration'])}
    if audio is None:
        checks.append((False, 'audio: no hay pista de audio'))
        return checks, measured
    video_length, audio_length = float(video['duration']), float(audio['duration'])
    gap = abs(video_length - audio_length)
    checks.append((gap <= AV_TOLERANCE, f'audio y video: {audio_length:.3f} s y {video_length:.3f} s '
                                        f'(diferencia {gap * 1000:.0f} ms, tope {AV_TOLERANCE * 1000:.0f} ms)'))
    peak = peak_volume(path)
    checks.append((peak > SILENT_MAX, f'no está mudo: pico de muestra {peak} dB'))
    level = loudness(path)
    measured.update(audio_s=audio_length, loudness=level)
    if level is None:
        checks.append((False, 'sonoridad: sin nivel medible'))
        return checks, measured
    target, peak_max = engine.LUFS_OBJETIVO, engine.TRUE_PEAK_MAXIMO
    checks.append((abs(level['I'] - target) <= LOUDNESS_TOLERANCE,
                   f'sonoridad integrada: {level["I"]:.1f} LUFS (objetivo {target:.0f} ±{LOUDNESS_TOLERANCE:.0f} LU)'))
    checks.append((level['TP'] <= peak_max + TRUE_PEAK_SLACK,
                   f'pico real: {level["TP"]:.1f} dBTP (tope {peak_max + TRUE_PEAK_SLACK:.1f})'))
    return checks, measured
