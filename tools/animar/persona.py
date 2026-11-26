#!/usr/bin/env python3
"""
Where the person is, over time, so a camera move never cuts the face.

With the YuNet model in modelos/ (OpenCV Zoo, MIT; see THIRD_PARTY.md) the
face is detected: two samples per second, the biggest face of each, grouped in
blocks of BLOQUE_CARA seconds. Each block gives two boxes: "cara", the median
face (where a punch zooms to), and "zona", the head with room for hair and chin
around every face of the block (what a move must never cut).

Without the model, motion is the fallback.

Motion fits the channel's screen recordings. A recording
is a screen share with the webcam in a box (the Opus 5.5 body has it top left
for the first eight minutes and top right after that), or the person filling
the frame. Either way the region that keeps moving while the person talks is
the person: slides and editors sit still for seconds at a time. So the person
zone is the bounding box of the pixels whose frame-to-frame change stays high
over a stretch of time, measured on a small grayscale copy of the video.

The median over time is what makes it robust: a slide change moves every pixel
once, the webcam moves them all the time.

A zone declared in the plan ("persona") always wins over the detection.
"""

import json
import subprocess
from pathlib import Path

import numpy as np

ANCHO = 256
"""Width of the analysis copy. The zone only needs to be right within a few
percent of the frame."""

MUESTRAS_POR_SEGUNDO = 2
TRAMO = 20.0
"""Seconds per measured stretch. A layout change (the webcam moving to the
other corner) shows up as a new stretch with another box."""

UMBRAL = 6.0
"""Median absolute difference, in 8-bit levels of the small copy, above which a
pixel counts as moving. Measured on 2026-10-28 on the Opus 5.5 body, over 20 s
at 150 s and at 600 s: in the webcam box the 25th, 50th and 75th percentiles
were 1, 3-4 and 14-15 (the person moves, the wall behind does not); on the
slides the 99th percentile was 0. With 6 the box that comes out is the person,
not the whole webcam frame, which is what a move must not cut."""


MODELO_CARA = Path(__file__).resolve().parent / 'modelos' / 'face_detection_yunet_2026may.onnx'
BLOQUE_CARA = 2.0
"""Seconds per face block: short enough to follow a person who leans, long enough
to smooth a missed detection."""

CONFIANZA_CARA = 0.8
CABEZA = (0.15, 0.25, 0.12)
"""Room around a detected face, as a fraction of its width (each side) and of its
height (top, bottom). YuNet's box goes roughly from the eyebrows to the chin;
the zone adds the forehead and a little under the chin, not the hair. On the
REA intro (2026-10-29) the face is 45% of the frame height and the hair touches
the top edge: protecting the hair would forbid any zoom above 1.04, and a
close-up that trims the top of the hair is normal framing. What is never cut is
forehead to chin."""


def detectar(video, ancho, alto, duracion, fps_texto):
    """[{'desde', 'hasta', 'zona': [x, y, w, h], 'cara'?: [x, y, w, h], 'metodo'}] in seconds and source pixels."""
    if MODELO_CARA.exists():
        return detectar_caras(video, ancho, alto, duracion)
    return detectar_movimiento(video, ancho, alto, duracion)


def detectar_caras(video, ancho, alto, duracion, desde=None):
    """The face blocks of the whole video, or, with `desde`, of the `duracion` seconds from there.

    The times are always seconds of the video.
    """
    import cv2  # noqa: PLC0415

    ancho_chico = 640
    alto_chico = int(round(ancho_chico * alto / ancho / 2)) * 2
    escala = ancho / ancho_chico
    tramo = [] if desde is None else ['-ss', f'{desde:.3f}', '-t', f'{duracion:.3f}']

    def corrido(t):
        # Seconds of the stretch to seconds of the video.
        return t if desde is None else float(desde) + t

    comando = ['ffmpeg', '-v', 'error', *tramo, '-i', str(video), '-an',
               '-vf', f'fps={MUESTRAS_POR_SEGUNDO},scale={ancho_chico}:{alto_chico}:flags=area,format=bgr24',
               '-f', 'rawvideo', '-']
    salida = subprocess.run(comando, capture_output=True, check=False)
    if salida.returncode != 0:
        raise RuntimeError(f'ffmpeg no pudo leer {video} para buscar la cara: '
                           f'{salida.stderr.decode("utf-8", "replace")[-400:]}')
    tam = ancho_chico * alto_chico * 3
    cuadros = np.frombuffer(salida.stdout, dtype=np.uint8)
    n = len(cuadros) // tam
    detector = cv2.FaceDetectorYN.create(str(MODELO_CARA), '', (ancho_chico, alto_chico), CONFIANZA_CARA, 0.3, 50)
    caras = []
    for i in range(n):
        cuadro = np.ascontiguousarray(cuadros[i * tam:(i + 1) * tam].reshape(alto_chico, ancho_chico, 3))
        _, halladas = detector.detect(cuadro)
        if halladas is None or len(halladas) == 0:
            caras.append(None)
            continue
        x, y, w, h = max(halladas, key=lambda f: f[2] * f[3])[:4]
        caras.append([float(x) * escala, float(y) * escala, float(w) * escala, float(h) * escala])
    por_bloque = max(1, int(BLOQUE_CARA * MUESTRAS_POR_SEGUNDO))
    lados, arriba, abajo = CABEZA
    zonas = []
    for inicio in range(0, n, por_bloque):
        bloque = [c for c in caras[inicio:inicio + por_bloque] if c is not None]
        if not bloque:
            continue
        mediana = [float(np.median([c[k] for c in bloque])) for k in range(4)]
        x0 = max(0.0, min(c[0] - lados * c[2] for c in bloque))
        y0 = max(0.0, min(c[1] - arriba * c[3] for c in bloque))
        x1 = min(float(ancho), max(c[0] + c[2] * (1 + lados) for c in bloque))
        y1 = min(float(alto), max(c[1] + c[3] * (1 + abajo) for c in bloque))
        zonas.append({'desde': corrido(inicio / MUESTRAS_POR_SEGUNDO),
                      'hasta': corrido(min(duracion, (inicio + por_bloque) / MUESTRAS_POR_SEGUNDO)),
                      'zona': [round(x0), round(y0), round(x1 - x0), round(y1 - y0)],
                      'cara': [round(v) for v in mediana], 'metodo': 'yunet',
                      'detecciones': len(bloque), 'muestras': len(caras[inicio:inicio + por_bloque])})
    if zonas:
        zonas[0]['desde'] = corrido(0.0)
        zonas[-1]['hasta'] = corrido(duracion)
    return zonas


def detectar_movimiento(video, ancho, alto, duracion):
    """The person by motion, for when the face model is not there."""
    import cv2  # noqa: PLC0415  OpenCV is already a dependency of the clips tool

    alto_chico = int(round(ANCHO * alto / ancho / 2)) * 2
    comando = ['ffmpeg', '-v', 'error', '-i', str(video), '-an',
               '-vf', f'fps={MUESTRAS_POR_SEGUNDO},scale={ANCHO}:{alto_chico}:flags=area,format=gray',
               '-f', 'rawvideo', '-']
    salida = subprocess.run(comando, capture_output=True, check=False)
    if salida.returncode != 0:
        raise RuntimeError(f'ffmpeg no pudo leer {video} para ubicar a la persona: '
                           f'{salida.stderr.decode("utf-8", "replace")[-400:]}')
    cuadros = np.frombuffer(salida.stdout, dtype=np.uint8)
    tam = ANCHO * alto_chico
    n = len(cuadros) // tam
    if n < 3:
        return []
    cuadros = cuadros[:n * tam].reshape(n, alto_chico, ANCHO).astype(np.int16)
    escala = ancho / ANCHO
    por_tramo = int(TRAMO * MUESTRAS_POR_SEGUNDO)
    zonas = []
    for inicio in range(0, n - 1, por_tramo):
        bloque = cuadros[inicio:min(n, inicio + por_tramo + 1)]
        if len(bloque) < 3:
            continue
        cambio = np.median(np.abs(np.diff(bloque, axis=0)), axis=0)
        mascara = (cambio >= UMBRAL).astype(np.uint8)
        mascara = cv2.morphologyEx(mascara, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
        cantidad, etiquetas, stats, _ = cv2.connectedComponentsWithStats(mascara)
        if cantidad <= 1:
            continue
        mayor = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
        x, y, w, h, area = stats[mayor]
        if area < 0.01 * ANCHO * alto_chico:
            continue
        zona = [int(x * escala), int(y * escala), int(w * escala), int(h * escala)]
        desde = inicio / MUESTRAS_POR_SEGUNDO
        hasta = min(duracion, (inicio + por_tramo) / MUESTRAS_POR_SEGUNDO)
        if zonas and _parecidas(zonas[-1]['zona'], zona, ancho):
            zonas[-1]['hasta'] = hasta
            zonas[-1]['zona'] = _union(zonas[-1]['zona'], zona)
        else:
            zonas.append({'desde': desde, 'hasta': hasta, 'zona': zona, 'metodo': 'movimiento'})
    if zonas:
        zonas[0]['desde'] = 0.0
        zonas[-1]['hasta'] = duracion
    return zonas


def _parecidas(a, b, ancho):
    return all(abs(p - q) < 0.06 * ancho for p, q in zip(_bordes(a), _bordes(b)))


def _bordes(z):
    return z[0], z[1], z[0] + z[2], z[1] + z[3]


def _union(a, b):
    x0, y0 = min(a[0], b[0]), min(a[1], b[1])
    x1, y1 = max(a[0] + a[2], b[0] + b[2]), max(a[1] + a[3], b[1] + b[3])
    return [x0, y0, x1 - x0, y1 - y0]


AIRE_UNION = (0.08, 0.10, 0.16)
"""Room around the median face of a block in union_por_movimiento: 8 % of its
width on each side and 10 % of its height on top, with the box grown 16 % in
both sizes (so 6 % under the chin). Forehead to chin with a little air: the
values of the approved intro of 2026-11-03."""

MARGEN_UNION = {'antes': 0.3, 'despues': 1.0, 'golpe_antes': 0.3, 'golpe_despues': 0.9}
"""Seconds added around each camera move when collecting the blocks it spans:
before the move starts, and after it ends (the way back). A punch spans 0.3 s
before its word and 0.9 s after."""


def union_por_movimiento(bloques, movimientos):
    """Person zones where every camera move frames the union of the faces it spans.

    `bloques` are the detected blocks of persona.json; `movimientos`, the
    [(desde, hasta)] in seconds of each move, margins included. A reencuadre
    frames the zone of the instant it starts and then holds: when the person
    moves during a long hold, the head leaves the view. Measured on the intro of
    "construis con IA" (2026-11-03): at full camera the detected zone was about
    1000 px tall and the holds cut the head. Here each block that a move spans
    gets the union of the padded faces of every block that move spans, so the
    framing at the start already holds every position the head takes. Blocks
    outside any move keep their detected zone. The result has no "cara": it is
    what the plan's "persona" declares, and a punch then aims at the zone.
    """
    ancho_aire, arriba, crece = AIRE_UNION

    def cara_con_aire(bloque):
        x, y, w, h = bloque.get('cara') or bloque['zona']
        return [x - ancho_aire * w, y - arriba * h, w * (1 + crece), h * (1 + crece)]

    salida = []
    for bloque in bloques:
        zona = list(bloque['zona'])
        for a, b in movimientos:
            if bloque['hasta'] > a and bloque['desde'] < b:
                caras = [cara_con_aire(x) for x in bloques if x['hasta'] > a and x['desde'] < b]
                x0 = min(z[0] for z in caras)
                y0 = min(z[1] for z in caras)
                x1 = max(z[0] + z[2] for z in caras)
                y1 = max(z[1] + z[3] for z in caras)
                zona = [x0, y0, x1 - x0, y1 - y0]
                break
        salida.append({'desde': bloque['desde'], 'hasta': bloque['hasta'], 'zona': [round(v) for v in zona]})
    return salida


def zona_en(zonas, t):
    """The person zone at second t, or None."""
    for zona in zonas:
        if zona['desde'] <= t <= zona['hasta']:
            return zona['zona']
    return None


def cara_en(zonas, t):
    """The face box at second t (the median face of its block), or None."""
    for zona in zonas:
        if zona['desde'] <= t <= zona['hasta']:
            return zona.get('cara')
    return None


def leer(ruta):
    return json.loads(ruta.read_text(encoding='utf-8')) if ruta.exists() else []
