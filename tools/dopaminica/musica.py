#!/usr/bin/env python3
"""
The music bed of the dopamínica: real tracks that change at every turn of the story.

The rules, measured on a reference video:

- the track changes at every turn of the story (the reference video uses five
  in its first four minutes); two consecutive stretches never use the same track;
- each stretch sits a fixed distance under the voice, in momentary loudness
  (EBU R128, 400 ms windows): 14 to 22 LU depending on the track, 18 by default;
- no ducking and no EQ: a slow curve (3 s windows, at most 4 dB either way)
  keeps the track at its own average so it does not swell under the voice;
- the first stretch fades in over 0.3 s; the others come in at once (0.05 s);
  each one fades out over 0.5 s, and about 0.6 s of air separates two tracks.

There are no jumps inside a track: a track plays from "inicio" and loops if it
is shorter than its stretch.

The tracks are files the person brings from a library they hold a licence for
(Epidemic Sound, for example). They live in the
machine folder MUSICA_DIR (README.md): this module never downloads anything.
Every measurement goes through ffmpeg; the files are only read.

THE FOLDER'S CATALOGUE (catalogo). MUSICA_DIR may carry a musica.json that says,
per track, its mood tags, the library and the licence it comes from, where it
came from and the second the bed starts at. It is optional: a track without an
entry is used with what "por_defecto" says, or with nothing. The panel reads the
same file to choose each variant's track (panel/lib/reels/musica.ts, which
mirrors the format and EXTENSIONES).

THE BED OF A REEL (plan_de_cama, envolvente): a track of the person's licensed library, never a commercial song.
A reel carries one track under the whole voice, with the same `bus` (the fixed
distance under the voice, the slow curve, the loop) and three moves of its own,
which `reel.py musica` decides from the edit:
- it fades in over FUNDIDO_PRIMERO from the first frame;
- in each full-screen moment (an "impacto" of mg_reel) it drops
  CAIDA_PANTALLA_COMPLETA dB, with RAMPA_CAIDA ramps, so the music never takes
  the frame while the voice pauses or the impact lands;
- it fades out to silence under the closing card: from the card's start, or
  from FUNDIDO_SALIDA_MAXIMO before the end if the card is longer; without a
  card, over the frozen tail, or over FUNDIDO_SALIDA_SIN_PLACA.
The mix is a sum of samples here (voice + bed, in 32-bit float), never ffmpeg's
amix: amix divides by the number of inputs unless normalize=0, and the voice
would drop 6 dB (tools/trial-reels/variaciones.py documents that trap).
"""

import json
import re
import subprocess
import wave
from pathlib import Path

import numpy as np

SR = 48000
LU_BAJO_LA_VOZ = 18.0
"""Default distance under the voice. The reference video measures 14 (DOX Pt. II)
to 22 LU (Estimations), and 18 is the base of a whole video."""
AIRE_ENTRE_TEMAS = 0.6
FUNDIDO_PRIMERO = 0.3
FUNDIDO_ENTRADA = 0.05
FUNDIDO_SALIDA = 0.5
ACOMPANAR_TOPE = 4.0
EXTENSIONES = ('.wav', '.flac', '.mp3', '.m4a', '.aac', '.ogg')
CATALOGO = 'musica.json'
"""The optional catalogue of MUSICA_DIR (see catalogo)."""
CLAVES_DEL_TEMA = ('etiquetas', 'biblioteca', 'licencia', 'url', 'inicio')

CAIDA_PANTALLA_COMPLETA = 8.0
"""dB the reel's bed drops in a full-screen moment. At the default 18 LU under the
voice the bed is already in the background; the drop takes it to about 26 LU, so a
full-screen card (where the voice may pause and an impact sound lands) is never
carried by the music. A choice, not a measurement: nobody has approved it by ear yet."""
RAMPA_CAIDA = 0.2
"""Seconds of each ramp of that drop: it is complete when the moment lands."""
FUNDIDO_SALIDA_MAXIMO = 3.0
FUNDIDO_SALIDA_MINIMO = 1.0
FUNDIDO_SALIDA_SIN_PLACA = 1.5
FIN_DE_PLACA = 0.3
"""A full-screen moment that ends this close to the end of the reel is its closing
card: mg_reel ends overlays 0.2 s before the end of the clip (meta.json of
lote-01-2a-t-reel-mid: PLACA from 36.79 to 42.80 s in a 43.00 s reel)."""


def decodificar(ruta, desde=0.0, largo=None):
    """Stereo float64 at SR of a file (its first audio track)."""
    comando = ['ffmpeg', '-hide_banner', '-loglevel', 'error', '-ss', f'{desde:.4f}', '-i', str(ruta)]
    if largo:
        comando += ['-t', f'{largo:.4f}']
    comando += ['-map', '0:a:0', '-ac', '2', '-ar', str(SR), '-f', 'f32le', '-']
    salida = subprocess.run(comando, capture_output=True)
    if salida.returncode != 0:
        raise RuntimeError(f'ffmpeg no pudo leer {ruta}: {salida.stderr.decode("utf-8", "replace")[-300:]}')
    return np.frombuffer(salida.stdout, np.float32).reshape(-1, 2).astype(np.float64)


def escribir_wav_flotante(ruta, x):
    """A 32-bit float WAV through ffmpeg (no clipping: the sum of voice and music can pass 1.0)."""
    salida = subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', '2', '-i', '-',
                             '-c:a', 'pcm_f32le', str(ruta)], input=x.astype(np.float32).tobytes(), capture_output=True)
    if salida.returncode != 0:
        raise RuntimeError(f'No pude escribir {ruta}: {salida.stderr.decode("utf-8", "replace")[-300:]}')


def momentanea(x, temporal):
    """Momentary loudness (LUFS, 400 ms windows every 100 ms) with ffmpeg's EBU R128 meter."""
    with wave.open(str(temporal), 'wb') as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype('<i2').tobytes())
    err = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-v', 'verbose', '-i', str(temporal), '-af',
                          'ebur128=framelog=verbose', '-f', 'null', '-'], capture_output=True, text=True,
                         errors='replace').stderr
    Path(temporal).unlink(missing_ok=True)
    return np.array([float(v) for v in re.findall(r'TARGET:\S+ LUFS\s+M:\s*(-?[\d.]+)', err)])


def nivel_de_voz(voz, temporal):
    """The voice's median momentary loudness over the windows where it speaks."""
    m = momentanea(voz, temporal)
    m = m[m > -45]
    if not len(m):
        raise RuntimeError('No encontré voz en el audio de entrada para medir su nivel.')
    return float(np.median(m))


def tema(ruta, largo, inicio=None):
    """`largo` samples of a track, from `inicio` seconds (default: its first sound), looped if short."""
    y = decodificar(ruta)
    if not len(y):
        raise RuntimeError(f'{ruta} no tiene audio.')
    if inicio is None:
        hop = int(0.02 * SR)
        n = len(y) // hop
        rms = 20 * np.log10(np.sqrt((y.mean(1)[:n * hop].reshape(n, hop) ** 2).mean(1)) + 1e-9)
        k = int(np.argmax(rms > -45))
        ini = max(0, (k - 1) * hop)
    else:
        ini = min(len(y) - 1, round(float(inicio) * SR))
    y = y[ini:]
    f = int(0.01 * SR)
    while len(y) < largo:
        cola = y.copy()
        if len(cola) > f:
            cola[:f] *= np.linspace(0, 1, f)[:, None]
        y = np.concatenate([y, cola])
    return y[:largo].copy()


def acompanar(y, lufs_medio, temporal, tope=ACOMPANAR_TOPE):
    """A slow curve (3 s) that keeps the track at its average, never more than `tope` dB either way."""
    v = momentanea(y, temporal)
    if len(v) < 40:
        return y
    v = np.where(v < -70, lufs_medio, v)
    k = 30
    lento = np.convolve(np.pad(v, (k // 2, k - k // 2 - 1), mode='edge'), np.ones(k) / k, mode='valid')
    corr = np.clip(lufs_medio - lento, -tope, tope)
    corr = np.convolve(np.pad(corr, (10, 9), mode='edge'), np.ones(20) / 20, mode='valid')
    t = (np.arange(len(corr)) + 1) * 0.1 - 0.2
    env = 10 ** (np.interp(np.arange(len(y)) / SR, t, corr) / 20)
    return y * env[:, None]


def archivo_de(carpeta, nombre):
    ruta = Path(carpeta) / str(nombre)
    if ruta.suffix.lower() not in EXTENSIONES:
        raise RuntimeError(f'"{nombre}" no es un archivo de audio ({", ".join(EXTENSIONES)}).')
    if not ruta.exists():
        raise RuntimeError(f'No existe {ruta}: la música va en MUSICA_DIR (README.md).')
    return ruta


def bus(tramos, muestras, voz_lufs, carpeta, temporal):
    """The music bed, `muestras` long: each stretch at its distance under the voice. Returns (bed, report lines)."""
    salida = np.zeros((muestras, 2))
    lineas = []
    for i, tr in enumerate(tramos):
        a = round(tr['desde'] * SR)
        b = min(muestras, round(tr['hasta'] * SR))
        if b - a < SR:
            lineas.append(f'  {tr["desde"]:7.2f} s: el tramo dura menos de un segundo; se omite')
            continue
        y = tema(archivo_de(carpeta, tr['tema']), b - a, tr.get('inicio'))
        medido = momentanea(y, temporal)
        medido = medido[medido > -70]
        lufs = float(np.median(medido)) if len(medido) else -70.0
        if tr.get('acompanar', True):
            y = acompanar(y, lufs, temporal)
        distancia = float(tr.get('lu_bajo_la_voz', LU_BAJO_LA_VOZ))
        ganancia = voz_lufs - distancia - lufs
        y *= 10 ** (ganancia / 20)
        fi = int((FUNDIDO_PRIMERO if i == 0 else FUNDIDO_ENTRADA) * SR)
        fo = int(FUNDIDO_SALIDA * SR)
        y[:fi] *= np.linspace(0, 1, fi)[:, None]
        y[-fo:] *= np.linspace(1, 0, fo)[:, None]
        salida[a:b] += y
        lineas.append(f'  {tr["desde"]:7.2f} a {b / SR:7.2f} s  {tr["tema"]}  ({lufs:.1f} LUFS, {ganancia:+.1f} dB, '
                      f'{distancia:g} LU bajo la voz){"  · " + tr["giro"] if tr.get("giro") else ""}')
    return salida, lineas


def tramos_de(plan_musica, resolver, duracion):
    """[{'desde', 'hasta', 'tema', ...}] from the plan's "musica" entries.

    `resolver(momento)` turns an anchor into seconds (0 stays 0). Each stretch
    lasts until AIRE_ENTRE_TEMAS before the next one; the last, to the end.
    """
    if not isinstance(plan_musica, list) or not plan_musica:
        raise RuntimeError('"musica" es una lista de tramos {"desde", "tema", ...}.')
    tramos = []
    for i, crudo in enumerate(plan_musica, 1):
        if not isinstance(crudo, dict) or not crudo.get('tema'):
            raise RuntimeError(f'musica[{i}]: lleva "tema" (el archivo, en MUSICA_DIR) y "desde".')
        desde = 0.0 if crudo.get('desde', 0) in (0, 0.0) else resolver(crudo['desde'])
        tramos.append(dict(crudo, desde=round(float(desde), 3)))
    tramos.sort(key=lambda t: t['desde'])
    for actual, siguiente in zip(tramos, tramos[1:]):
        if actual['tema'] == siguiente['tema']:
            raise RuntimeError(f'El mismo tema en dos tramos seguidos ({actual["tema"]}): la música cambia en cada giro.')
        actual['hasta'] = round(siguiente['desde'] - AIRE_ENTRE_TEMAS, 3)
    tramos[-1]['hasta'] = round(duracion, 3)
    return tramos


def resumen(tramos):
    return json.dumps([{k: t[k] for k in ('desde', 'hasta', 'tema') if k in t} for t in tramos], ensure_ascii=False)


# ---------------------------------------------------------------- the catalogue of MUSICA_DIR

def _metadatos(dato, donde):
    """One entry of musica.json checked: {'etiquetas', 'biblioteca', 'licencia', 'url', 'inicio'} with what it brings."""
    if not isinstance(dato, dict):
        raise RuntimeError(f'{CATALOGO}: {donde} es un objeto con {", ".join(CLAVES_DEL_TEMA)}.')
    sobran = sorted(set(dato) - set(CLAVES_DEL_TEMA))
    if sobran:
        raise RuntimeError(f'{CATALOGO}: {donde} no lleva {sobran}. Lleva {", ".join(CLAVES_DEL_TEMA)}.')
    salida = {}
    if 'etiquetas' in dato:
        etiquetas = dato['etiquetas']
        if not isinstance(etiquetas, list) or not all(isinstance(e, str) for e in etiquetas):
            raise RuntimeError(f'{CATALOGO}: "etiquetas" de {donde} es una lista de textos.')
        salida['etiquetas'] = [e.strip() for e in etiquetas if e.strip()]
    for clave in ('biblioteca', 'licencia', 'url'):
        if clave in dato:
            valor = dato[clave]
            if valor is not None and not isinstance(valor, str):
                raise RuntimeError(f'{CATALOGO}: "{clave}" de {donde} es un texto.')
            salida[clave] = (valor or '').strip() or None
    if 'inicio' in dato:
        inicio = dato['inicio']
        if inicio is not None and (isinstance(inicio, bool) or not isinstance(inicio, (int, float)) or inicio < 0):
            raise RuntimeError(f'{CATALOGO}: "inicio" de {donde} son segundos desde 0.')
        salida['inicio'] = None if inicio is None else round(float(inicio), 3)
    return salida


def catalogo(carpeta):
    """The tracks of MUSICA_DIR with what musica.json says of each: ([track], warnings).

    A track is an audio file (EXTENSIONES) at the top of the folder, in name order:
    {'tema': file name, 'etiquetas': [...], 'biblioteca', 'licencia', 'url', 'inicio'}.
    musica.json is optional: {"por_defecto": {...}, "temas": {"<file>": {...}}}, both
    parts optional, each with the keys of CLAVES_DEL_TEMA; an entry wins over
    "por_defecto". An entry for a file that is not there is a warning. A catalogue
    that does not parse is an error: it is written by hand, and the licence of each
    track is what it is for.
    """
    carpeta = Path(carpeta)
    archivos = sorted(p.name for p in carpeta.iterdir()
                      if p.is_file() and not p.name.startswith('.') and p.suffix.lower() in EXTENSIONES)
    avisos, defecto, entradas = [], {}, {}
    ruta = carpeta / CATALOGO
    if ruta.exists():
        try:
            dato = json.loads(ruta.read_text(encoding='utf-8-sig'))
        except json.JSONDecodeError as error:
            raise RuntimeError(f'{ruta} no es un JSON válido: {error}') from error
        if not isinstance(dato, dict) or sorted(set(dato) - {'por_defecto', 'temas'}):
            raise RuntimeError(f'{ruta}: lleva "por_defecto" y "temas", nada más.')
        defecto = _metadatos(dato.get('por_defecto') or {}, '"por_defecto"')
        temas = dato.get('temas') or {}
        if not isinstance(temas, dict):
            raise RuntimeError(f'{ruta}: "temas" es un objeto con el nombre de cada archivo.')
        entradas = {nombre: _metadatos(valor, f'el tema "{nombre}"') for nombre, valor in temas.items()}
        avisos += [f'{CATALOGO} describe "{nombre}", que no está en la carpeta' for nombre in entradas
                   if nombre not in archivos]
    salida = []
    for nombre in archivos:
        datos = dict(defecto, **entradas.get(nombre, {}))
        salida.append({'tema': nombre, 'etiquetas': datos.get('etiquetas') or [],
                       'biblioteca': datos.get('biblioteca'), 'licencia': datos.get('licencia'),
                       'url': datos.get('url'), 'inicio': datos.get('inicio')})
    return salida, avisos


# ---------------------------------------------------------------- the bed of a reel

def plan_de_cama(duracion, ventanas=(), cola=0.0):
    """When a reel's bed fades in, drops and fades out: a dict for mezcla.json.

    `duracion` is the reel's length; `ventanas` the (start, end) of its full-screen
    moments, in seconds; `cola` the frozen tail at the end (0 without one). The last
    moment is the closing card when it ends within FIN_DE_PLACA of the end. Returns
    {'fundido_entrada': [0, s], 'caidas': [[start, end], ...], 'caida_db',
    'fundido_salida': [from, to], 'placa': [start, end] or None}.
    """
    duracion = float(duracion)
    limpias = sorted((max(0.0, float(a)), min(duracion, float(b))) for a, b in ventanas if float(b) > float(a))
    placa = limpias[-1] if limpias and limpias[-1][1] >= duracion - FIN_DE_PLACA else None
    if placa is not None:
        largo = duracion - placa[0]
    elif cola and cola > 0:
        largo = float(cola)
    else:
        largo = FUNDIDO_SALIDA_SIN_PLACA
    largo = min(FUNDIDO_SALIDA_MAXIMO, max(FUNDIDO_SALIDA_MINIMO, largo))
    desde = max(FUNDIDO_PRIMERO, duracion - largo)
    return {'fundido_entrada': [0.0, FUNDIDO_PRIMERO],
            'caidas': [[round(a, 3), round(b, 3)] for a, b in limpias],
            'caida_db': CAIDA_PANTALLA_COMPLETA,
            'fundido_salida': [round(desde, 3), round(duracion, 3)],
            'placa': [round(placa[0], 3), round(placa[1], 3)] if placa else None}


def envolvente(muestras, plan, sr=SR):
    """The gain of each sample of the bed (0 to 1) for a plan_de_cama: fade in, drops, fade out.

    The drops are linear in dB, RAMPA_CAIDA before the moment lands and after it ends;
    two drops that overlap do not add up. The fade out is a raised cosine down to 0 at
    the last sample, so the bed ends in silence with the reel.
    """
    t = np.arange(muestras) / sr
    db = np.zeros(muestras)
    for a, b in plan['caidas']:
        bajada = np.clip((t - (a - RAMPA_CAIDA)) / RAMPA_CAIDA, 0, 1)
        subida = np.clip(((b + RAMPA_CAIDA) - t) / RAMPA_CAIDA, 0, 1)
        db = np.minimum(db, -plan['caida_db'] * np.minimum(bajada, subida))
    env = 10 ** (db / 20)
    _, entrada = plan['fundido_entrada']
    if entrada > 0:
        env *= np.clip(t / entrada, 0, 1)
    desde, hasta = plan['fundido_salida']
    if hasta > desde:
        x = np.clip((t - desde) / (hasta - desde), 0, 1)
        env *= 0.5 * (1 + np.cos(np.pi * x))
    return env
