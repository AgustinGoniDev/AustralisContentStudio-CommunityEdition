#!/usr/bin/env python3
"""
The four styles of animar_video.py and the scene type, on top of tipos.py.

The rule behind them (references/estilo.md of editar-yt-mid): representation, not
subtitle. An animation shows the idea with an object, a scene or a diagram;
the text on screen is a label of a few words.

- `escena`: a composition of objects (most of them drawn in 3D wireframe) and
  actions anchored to words. The objects are reusable pieces: a browser
  window, a stack of frames, a chip, a grid, a person, a palette, a waveform
  with pins, a contact sheet under a magnifier, a file, a logo, a progress
  bar, a log, a film strip, a number. `wireframe` is the short form for one
  object with its label.
- `cinetica`: kinetic typography for a thesis: words that slam, stack, wipe
  and skew with rhythm, over a gradient mesh, a veil or the blurred video.
- `malla`: a full-screen gradient mesh of the brand, for a title or a
  transition.
- `ascii`: an image that falls and assembles as characters (code by default):
  a shape, an image file, or a stretch of the video itself, all computed here
  in Python, so the video never enters the layer.

Determinism. HyperFrames renders frames in parallel workers and seeks the
timeline for each one, so every motion here is a GSAP tween or a step set on
the timeline (a pure function of time), and every "random" thing (particle
directions, glyph scrambles, column delays, waveform heights) is drawn in
Python with a fixed seed. Nothing uses requestAnimationFrame, CSS animations,
Math.random, a canvas or a network request.
"""

import html
import math
import random
import re
import subprocess

import numpy as np

import tipos
from tipos import ADELANTO, DISENO, studio_config, tipo

# ---------------------------------------------------------------------------
# Gradient mesh
# ---------------------------------------------------------------------------


def malla_html(e, mid, t0, t1, intensidad=1.0, semilla=3):
    """A full-frame gradient mesh of the brand that drifts while it is on screen.

    Six soft blobs of the brand teal (and one of coral, faint) over the deep
    background, each drifting and breathing with sine curves of different
    periods: a slow, organic surface, never a flat gradient.
    """
    rnd = random.Random(semilla)
    colores = ['rgba(var(--accent-rgb), 0.85)', 'rgba(var(--accent-dim-rgb), 1.0)', 'var(--accent-soft)',
               'rgba(var(--accent-rgb), 0.55)', f'rgba(var(--danger-rgb), {0.30 * intensidad})',
               'rgba(var(--accent-dim-rgb), 0.9)']
    piezas = []
    largo = max(0.5, t1 - t0)
    for i, color in enumerate(colores):
        tam = rnd.randint(700, 1300)
        x, y = rnd.randint(-300, 1500), rnd.randint(-300, 700)
        bid = f'{mid}-b{i}'
        piezas.append(f'<i class="mb" id="{bid}" style="left:{x}px;top:{y}px;width:{tam}px;height:{tam}px;'
                      f'background:radial-gradient(circle at 50% 50%, {color} 0%, rgba(0,0,0,0) 66%)"></i>')
        periodo = rnd.uniform(2.6, 4.6)
        vueltas = max(1, int(largo / periodo))
        e.tw('fromTo', f'#{bid}', {'x': 0, 'y': 0, 'scale': 1},
             {'x': rnd.randint(-380, 380), 'y': rnd.randint(-240, 240), 'scale': rnd.uniform(0.8, 1.35),
              'duration': periodo, 'ease': 'sine.inOut', 'yoyo': True, 'repeat': vueltas, 'immediateRender': True}, t=t0)
    e.tw('fromTo', f'#{mid}', {'opacity': 0}, {'opacity': 1, 'duration': 0.45, 'ease': 'entra'}, t=t0)
    e.tw('to', f'#{mid}', {'opacity': 0, 'duration': 0.35, 'ease': 'sale'}, t=t1 - 0.35)
    return f'<div class="malla" id="{mid}">{"".join(piezas)}<i class="malla-luz"></i></div>'


@tipo('malla', 'Un gradient mesh de la marca a pantalla completa, con un título corto: para abrir un bloque o como transición.', {
    'titulo': 'texto corto encima (opcional); *así* en serif y acento.',
    'etiqueta': 'chip arriba del título (opcional).',
    'logo': 'un logo de logos.svg, a color, arriba del título (opcional).',
})
def armar_malla(e, g, t0, t1):
    d = g['datos']
    gid = g['id']
    partes = [malla_html(e, f'{gid}-m', t0, t1)]
    centro = []
    if d.get('logo'):
        centro.append(f'<div class="malla-logo" id="{gid}-l">{e.logo(d["logo"])}</div>')
        e.tw('fromTo', f'#{gid}-l', {'opacity': 0, 'scale': 0.7, 'rotationY': -90},
             {'opacity': 1, 'scale': 1, 'rotationY': 0, 'duration': 0.7, 'ease': 'back.out(1.6)'}, t=t0 + 0.15)
    if d.get('etiqueta'):
        centro.append(f'<div class="chip" id="{gid}-c"><i></i>{html.escape(d["etiqueta"])}</div>')
        e.tw('fromTo', f'#{gid}-c', {'opacity': 0, 'y': 20}, {'opacity': 1, 'y': 0, 'duration': 0.4, 'ease': 'entra'}, t=t0 + 0.2)
    if d.get('titulo'):
        centro.append(f'<div class="malla-tit" id="{gid}-t">{e.acento(d["titulo"])}</div>')
        e.tw('fromTo', f'#{gid}-t', {'opacity': 0, 'scale': 1.25, 'filter': 'blur(14px)'},
             {'opacity': 1, 'scale': 1, 'filter': 'blur(0px)', 'duration': 0.55, 'ease': 'entra'}, t=t0 + 0.25)
    partes.append(f'<div class="malla-centro" id="{gid}-x">{"".join(centro)}</div>')
    e.tw('set', f'#{gid}-x', {'yPercent': -50}, t=t0 - 0.02)
    e.tw('to', f'#{gid}-x', {'opacity': 0, 'scale': 0.92, 'duration': 0.25, 'ease': 'sale'}, t=t1 - 0.3)
    e.sonar('whoosh', t0 - 0.08)
    e.captura(min(t1 - 0.4, t0 + 0.9))
    return ''.join(partes)


# ---------------------------------------------------------------------------
# Kinetic typography
# ---------------------------------------------------------------------------

EFECTOS = ('golpe', 'mascara', 'barrido', 'deforma')


@tipo('cinetica', 'Tipografía cinética para la tesis, a pantalla completa: las palabras golpean, se apilan, se barren y se deforman con ritmo, cada una cuando se dice. Una o dos por video.', {
    'lineas': 'obligatorio. 1 a 4 {"texto", "en"?, "tam"?, "estilo": "serif"?, "efecto": golpe | mascara | barrido | deforma}.',
    'fondo': 'malla (default), velo o desenfoque (el video desenfocado).',
    'enfasis': 'una palabra de las líneas que late y estalla al decirse, con golpe de cámara.',
})
def armar_cinetica(e, g, t0, t1):
    d = g['datos']
    gid = g['id']
    fondo = d.get('fondo', 'malla')
    partes = []
    if fondo == 'malla':
        partes.append(malla_html(e, f'{gid}-m', t0, t1))
    elif fondo in ('velo', 'desenfoque'):
        partes.append(f'<div class="imp-velo" id="{gid}-v"></div>')
        e.tw('fromTo', f'#{gid}-v', {'opacity': 0}, {'opacity': 1, 'duration': 0.3, 'ease': 'entra'}, t=t0)
        e.tw('to', f'#{gid}-v', {'opacity': 0, 'duration': 0.3, 'ease': 'sale'}, t=t1 - 0.3)
        if fondo == 'desenfoque':
            e.desenfoques.append({'desde': t0, 'hasta': t1, 'sigma': 20.0})
    else:
        e.error(f'{e.donde()}: "fondo" vale malla, velo o desenfoque.')
    lineas = d['lineas']
    tamanos = [150, 130, 190, 160]
    filas, todas, tiempos_todos = [], [], []
    enfasis = tipos.norm(d['enfasis']) if d.get('enfasis') else None
    for n, linea in enumerate(lineas):
        linea = linea if isinstance(linea, dict) else {'texto': linea}
        efecto = linea.get('efecto', EFECTOS[n % len(EFECTOS)])
        if efecto not in EFECTOS:
            e.error(f'{e.donde()} -> lineas[{n + 1}]: "efecto" vale {", ".join(EFECTOS)}.')
            efecto = 'golpe'
        palabras = [w for fila in e.tokens(linea['texto']) for w in fila]
        tiempos = e.sincronizar(palabras, linea.get('en', g['desde']), t1, f'{e.donde()} -> lineas[{n + 1}]')
        spans = []
        for k, (w, t) in enumerate(zip(palabras, tiempos)):
            wid = f'{gid}-{n}-{k}'
            clase = 'ck ac' if w['ac'] else 'ck'
            texto = html.escape(w['txt']) + html.escape(w['post'])
            estallido = ''
            if enfasis and tipos.norm(w['txt']) == enfasis:
                estallido = f'<span class="burst" id="{wid}-bu"></span>'
                g['estallidos'][f'{wid}-bu'] = e.estallido(f'{wid}-bu', t + ADELANTO, n=30, radio=(200, 460), semilla=7 + n)
                e.tw('to', f'#{wid}', {'scale': 1.14, 'duration': 0.14, 'ease': 'power3.out', 'yoyo': True, 'repeat': 1},
                     t=t + 0.55)
                e.golpe(t + ADELANTO, 1.06, 0, sonido=True)
            if efecto == 'mascara':
                spans.append(f'<span class="mk"><span class="{clase}" id="{wid}">{texto}</span></span>{estallido}')
                e.tw('fromTo', f'#{wid}', {'yPercent': 120, 'rotation': 7}, {'yPercent': 0, 'rotation': 0, 'duration': 0.5,
                                                                            'ease': 'entra'}, t=t)
            else:
                spans.append(f'<span class="{clase}" id="{wid}">{texto}{estallido}</span>')
                if efecto == 'golpe':
                    e.tw('fromTo', f'#{wid}', {'opacity': 0, 'scale': 1.9, 'filter': 'blur(18px)'},
                         {'opacity': 1, 'scale': 1, 'filter': 'blur(0px)', 'duration': 0.38, 'ease': 'entra'}, t=t)
                elif efecto == 'barrido':
                    e.tw('fromTo', f'#{wid}', {'opacity': 1, 'x': -40, 'clipPath': 'inset(0% 100% 0% 0%)'},
                         {'x': 0, 'clipPath': 'inset(0% 0% 0% 0%)', 'duration': 0.42, 'ease': 'entra'}, t=t)
                else:
                    e.tw('fromTo', f'#{wid}', {'opacity': 0, 'skewX': -28, 'scaleX': 1.5, 'x': 60},
                         {'opacity': 1, 'skewX': 0, 'scaleX': 1, 'x': 0, 'duration': 0.45, 'ease': 'back.out(1.6)'}, t=t)
            todas.append(wid)
            tiempos_todos.append(t)
        clase_fila = 'cl serif' if linea.get('estilo') == 'serif' else 'cl'
        filas.append(f'<div class="{clase_fila}" style="font-size:{linea.get("tam", tamanos[n % len(tamanos)])}px">'
                     f'{" ".join(spans)}</div>')
    partes.append(f'<div class="cin" id="{gid}-k">{"".join(filas)}</div>')
    e.tw('set', f'#{gid}-k', {'yPercent': -50}, t=t0 - 0.02)
    # The block breathes after the last word and leaves word by word, upward.
    ultimo = max(tiempos_todos) if tiempos_todos else t0
    if t1 - 0.4 > ultimo + 0.6:
        e.tw('fromTo', f'#{gid}-k', {'scale': 1}, {'scale': 1.045, 'duration': t1 - 0.4 - ultimo - 0.5, 'ease': 'sine.inOut',
                                                   'immediateRender': False}, t=ultimo + 0.5)
    for n_, wid in enumerate(todas):
        e.tw('to', f'#{wid}', {'opacity': 0, 'y': -70, 'filter': 'blur(10px)', 'duration': 0.26, 'ease': 'sale'},
             t=max(t1 - 0.36 + 0.012 * n_, tiempos_todos[n_] + 0.5))
    e.sonar('whoosh', t0 - 0.1)
    e.captura(min(t1 - 0.45, ultimo + 0.6))
    return ''.join(partes)


# ---------------------------------------------------------------------------
# ASCII art
# ---------------------------------------------------------------------------

CODIGO = ('<div id="root" data-composition-id="main" data-start="0">'
          'tl.fromTo("#g1", {opacity:0, y:40}, {opacity:1, y:0, duration:0.5, ease:"entra"}, 1.25);'
          'tl.set("#plano", {x:-384, y:0, scale:1.15}, 2.6667);'
          'perspective=x0=\'(0-((1280+(if(lt(T,13.28),1,...'
          'window.__timelines["main"] = tl;')
"""The default characters: real lines of what this tool writes (a composition and
a camera filter), so "code, not video" is literally the code."""

DENSIDAD = ' .:-=+*#%@'
NIVELES = (0.16, 0.38, 0.62)
"""Luminance thresholds of the four levels of a cell: empty, dim, mid, bright."""

ESTADOS_POR_SEGUNDO = 20


def _figura(nombre, ancho=640, alto=360):
    """A built-in shape drawn in white on black, the source of an ASCII image."""
    import cv2  # noqa: PLC0415
    lienzo = np.zeros((alto, ancho), dtype=np.uint8)
    if nombre == 'play':
        cv2.rectangle(lienzo, (110, 50), (530, 310), 70, -1)
        cv2.rectangle(lienzo, (110, 50), (530, 310), 255, 14, cv2.LINE_AA)
        puntos = np.array([[270, 120], [270, 240], [380, 180]], np.int32)
        cv2.fillPoly(lienzo, [puntos], 255, cv2.LINE_AA)
    elif nombre == 'documento':
        puntos = np.array([[200, 30], [390, 30], [450, 90], [450, 330], [200, 330]], np.int32)
        cv2.fillPoly(lienzo, [puntos], 70, cv2.LINE_AA)
        cv2.polylines(lienzo, [puntos], True, 255, 12, cv2.LINE_AA)
        cv2.line(lienzo, (390, 30), (390, 90), 200, 6, cv2.LINE_AA)
        cv2.line(lienzo, (390, 90), (450, 90), 200, 6, cv2.LINE_AA)
        for i, largo in enumerate((190, 200, 150, 200, 120, 180)):
            cv2.line(lienzo, (230, 130 + 32 * i), (230 + largo, 130 + 32 * i), 150 + 15 * (i % 3), 10, cv2.LINE_AA)
    elif nombre == 'ventana':
        cv2.rectangle(lienzo, (90, 40), (550, 320), 60, -1)
        cv2.rectangle(lienzo, (90, 40), (550, 320), 255, 12, cv2.LINE_AA)
        cv2.line(lienzo, (90, 85), (550, 85), 255, 6, cv2.LINE_AA)
        for i in range(3):
            cv2.circle(lienzo, (118 + 22 * i, 62), 7, 200, -1, cv2.LINE_AA)
        cv2.rectangle(lienzo, (120, 110), (330, 290), 150, -1)
        for i in range(5):
            cv2.line(lienzo, (360, 125 + 34 * i), (520, 125 + 34 * i), 210, 10, cv2.LINE_AA)
    elif nombre == 'codigo':
        cv2.putText(lienzo, '</>', (120, 260), cv2.FONT_HERSHEY_DUPLEX, 7, 255, 24, cv2.LINE_AA)
    else:
        return None
    filas, cols = np.nonzero(lienzo)
    margen = 12
    return lienzo[max(0, filas.min() - margen):filas.max() + margen, max(0, cols.min() - margen):cols.max() + margen]


def _grilla_de(gris, columnas, aspecto_celda=0.52):
    """Mean luminance per character cell (0..1), with the rows the cell aspect asks for."""
    import cv2  # noqa: PLC0415
    alto, ancho = gris.shape[:2]
    filas = max(4, int(round(columnas * alto / ancho * aspecto_celda)))
    chico = cv2.resize(gris, (columnas, filas), interpolation=cv2.INTER_AREA).astype(np.float32) / 255.0
    return chico


def _nivel(v):
    return 0 if v < NIVELES[0] else 1 if v < NIVELES[1] else 2 if v < NIVELES[2] else 3


def _pre(celdas, pid, visible=False):
    """One state as a <pre>: runs of characters with the same level in one span."""
    filas_html = []
    for fila in celdas:
        partes, actual, buffer = [], None, []
        for ch, nivel in fila:
            if nivel != actual and buffer:
                partes.append(f'<b class="a{actual}">{html.escape("".join(buffer))}</b>' if actual else html.escape(''.join(buffer)))
                buffer = []
            actual = nivel
            buffer.append(ch)
        if buffer:
            partes.append(f'<b class="a{actual}">{html.escape("".join(buffer))}</b>' if actual else html.escape(''.join(buffer)))
        filas_html.append(''.join(partes))
    estilo = '' if visible else ' style="display:none"'
    return f'<pre class="ascii-p" id="{pid}"{estilo}>' + '\n'.join(filas_html) + '</pre>'


def _celdas_finales(grilla, caracteres, codigo):
    flujo = [c for c in codigo if not c.isspace()] or list('01')
    salida, k = [], 0
    for fila in grilla:
        nueva = []
        for v in fila:
            nivel = _nivel(float(v))
            if nivel == 0:
                nueva.append((' ', 0))
                continue
            if caracteres == 'densidad':
                ch = DENSIDAD[min(len(DENSIDAD) - 1, int(float(v) * (len(DENSIDAD) - 1) + 0.5))]
            else:
                ch = flujo[k % len(flujo)]
                k += 1
            nueva.append((ch, nivel))
        salida.append(nueva)
    return salida


FUENTE_TEXTO = studio_config.display_font()[1]
"""The font of the phrase masks: the one-weight display font of the brand
(fonts.display_file of brand/brand.json; with the starting theme, the Montserrat
ExtraBold the clips already version), so the phrase in characters has the
shape of the phrase in the brand type."""


def _textos_gris(textos, alto=220, margen=14):
    """Each phrase in white on black, cropped to its ink, on one shared canvas.

    The first phrase is drawn at `alto` px; the others at the size that gives
    them its width (at most 2,2 times larger), so a short word that replaces a
    long phrase arrives big enough to read. Each one is centered.
    """
    from PIL import Image, ImageDraw, ImageFont  # noqa: PLC0415
    base = ImageFont.truetype(str(FUENTE_TEXTO), alto)
    anchos = [base.getbbox(t)[2] - base.getbbox(t)[0] for t in textos]
    lienzos = []
    for texto, ancho in zip(textos, anchos):
        fuente = ImageFont.truetype(str(FUENTE_TEXTO), max(8, int(round(alto * min(2.2, anchos[0] / max(ancho, 1))))))
        izq, arr, der, ab = fuente.getbbox(texto)
        lienzo = Image.new('L', (der - izq + 2 * margen, ab - arr + 2 * margen), 0)
        ImageDraw.Draw(lienzo).text((margen - izq, margen - arr), texto, font=fuente, fill=255)
        lienzos.append(np.array(lienzo))
    ancho_c = max(m.shape[1] for m in lienzos)
    alto_c = max(m.shape[0] for m in lienzos)
    salida = []
    for m in lienzos:
        comun = np.zeros((alto_c, ancho_c), dtype=np.uint8)
        y, x = (alto_c - m.shape[0]) // 2, (ancho_c - m.shape[1]) // 2
        comun[y:y + m.shape[0], x:x + m.shape[1]] = m
        salida.append(comun)
    return salida


def _armar_ascii_texto(e, g, t0, t1):
    """A phrase in the brand type that breaks into its own letters as characters
    and, at `cambio`, rearms as another phrase made of code.

    Every state is computed here with a fixed seed: the typography swaps for
    its ASCII at `desarmar`, holds, and a wave from left to right rewrites each
    cell (old character, a bright scramble, the new character) over `armado`.
    """
    d = g['datos']
    gid = g['id']
    texto_a = str(d['fuente']).split(':', 1)[1].strip()
    destino = str(d.get('destino', '')).strip()
    if destino and not destino.startswith('texto:'):
        e.error(f'{e.donde()}: "destino" va como "texto:<frase>".')
        return ''
    texto_b = destino.split(':', 1)[1].strip() if destino else ''
    if not texto_a or (destino and not texto_b):
        e.error(f'{e.donde()}: la frase de "fuente" o de "destino" está vacía.')
        return ''
    if not FUENTE_TEXTO.exists():
        e.error(f'{e.donde()}: falta la tipografía {FUENTE_TEXTO}.')
        return ''
    mascaras = _textos_gris([texto_a] + ([texto_b] if texto_b else []))
    columnas = int(d.get('columnas', 120))
    grillas = [_grilla_de(m, columnas) for m in mascaras]
    caracteres = d.get('caracteres', 'codigo')
    codigo = d.get('codigo', CODIGO)
    # The phrase is made of its own letters; what it turns into, of code.
    celdas_a = _celdas_finales(grillas[0] * 0.95, 'codigo', texto_a)
    celdas_b = _celdas_finales(grillas[1] * 0.55, caracteres, codigo) if texto_b else None
    filas, cols = len(celdas_a), len(celdas_a[0])
    rnd = random.Random(len(e.graficos) * 31 + 11)
    glifos_a = [c for c in texto_a if not c.isspace()]
    glifos_b = [c for c in codigo if not c.isspace()] or list('01')

    t_des = e.t(d['desarmar'], f'{e.donde()} -> desarmar') if d.get('desarmar') else None
    t_des = t0 + 0.8 if t_des is None else max(t0 + 0.45, t_des - ADELANTO)
    armado = float(d.get('armado', 1.2))
    t_cam = None
    if texto_b:
        t_cam = e.t(d['cambio'], f'{e.donde()} -> cambio') if d.get('cambio') else None
        t_cam = max(t_des + 0.6, (t_des + t1) / 2 - armado / 2 if t_cam is None else t_cam - ADELANTO)
        if t_cam + armado > t1 - 0.4:
            e.error(f'{e.donde()}: el cambio termina en {t_cam + armado:.2f} s y el gráfico se va en {t1:.2f} s. '
                    'Correr "cambio" o "hasta".')
            return ''

    secuencia = []
    pres = []

    def estado(celdas, t):
        pid = f'{gid}-s{len(pres)}'
        pres.append(_pre(celdas, pid))
        secuencia.append((t, pid))

    # 1. The phrase breaks into characters: every cell of its shape is there at
    # once (so the swap keeps the shape) and settles from a bright scramble.
    resuelve = [[rnd.uniform(0.0, 0.35) for _ in range(cols)] for _ in range(filas)]
    for k in range(int(0.4 * ESTADOS_POR_SEGUNDO) + 1):
        tau = k / ESTADOS_POR_SEGUNDO
        celdas = [[(ch, nivel) if not nivel or tau >= resuelve[r][c] else (rnd.choice(glifos_a), 4)
                   for c, (ch, nivel) in enumerate(fila)] for r, fila in enumerate(celdas_a)]
        estado(celdas, t_des + tau)
    # 2. At `cambio`, a wave rewrites each cell into the destination.
    if texto_b:
        cambia = [[(c / cols) * 0.55 * armado + rnd.uniform(0, 0.45 * armado) for c in range(cols)] for _ in range(filas)]
        revuelo = 0.18
        for k in range(int(armado * ESTADOS_POR_SEGUNDO) + 1):
            tau = k / ESTADOS_POR_SEGUNDO
            celdas = []
            for r in range(filas):
                fila = []
                for c in range(cols):
                    (cha, na), (chb, nb) = celdas_a[r][c], celdas_b[r][c]
                    if tau < cambia[r][c] - revuelo:
                        fila.append((cha, na))
                    elif tau < cambia[r][c]:
                        fila.append((rnd.choice(glifos_b), 4 if nb else 1) if (na or nb) else (' ', 0))
                    else:
                        fila.append((chb, nb))
                celdas.append(fila)
            estado(celdas, t_cam + tau)
    # Each state shows until the next one; the last state of a step (the phrase
    # before `cambio`) simply stays.
    for ti, pid in secuencia:
        e.tw('set', f'#{pid}', {'display': 'block'}, t=ti)
    for (_ti, pid), (tj, _p) in zip(secuencia, secuencia[1:]):
        e.tw('set', f'#{pid}', {'display': 'none'}, t=tj)

    lado = e.lado_de(d, 'centro')
    ancho = 1500 if lado == 'centro' else 900
    tam = min(ancho / (cols * 0.6), 760 / (filas * 1.15))
    ancho = cols * 0.6 * tam
    alto = filas * 1.15 * tam
    x = tipos._x_por_lado(lado, ancho)
    # The phrase in type, on top of the characters and the same size: its ink
    # center where the mask puts it.
    escala = ancho / mascaras[0].shape[1]
    filas_tinta = np.nonzero(mascaras[0].max(axis=1))[0]
    centro_y = (filas_tinta.min() + filas_tinta.max()) / 2 * (alto / mascaras[0].shape[0])
    tam_texto = 220 * escala
    tipo_html = (f'<div class="ascii-txt" id="{gid}-x" style="top:{centro_y - tam_texto / 2:.1f}px;height:{tam_texto:.1f}px;'
                 f'font-size:{tam_texto:.1f}px;line-height:{tam_texto:.1f}px">{html.escape(texto_a)}</div>')
    e.tw('fromTo', f'#{gid}-x', {'opacity': 0, 'scale': 1.25, 'filter': 'blur(14px)'},
         {'opacity': 1, 'scale': 1, 'filter': 'blur(0px)', 'duration': 0.4, 'ease': 'entra'}, t=t0)
    e.tw('to', f'#{gid}-x', {'opacity': 0, 'scale': 1.04, 'filter': 'blur(10px)', 'duration': 0.16, 'ease': 'sale'}, t=t_des)
    etiqueta = f'<div class="ascii-et" id="{gid}-e">{e.acento(d["etiqueta"])}</div>' if d.get('etiqueta') else ''
    clase = tipos.clase_velo(e, d, lado)
    velo = f'<div class="{clase}" id="{gid}-v"></div>' if clase else ''
    if velo:
        e.tw('fromTo', f'#{gid}-v', {'opacity': 0}, {'opacity': 1, 'duration': 0.3, 'ease': 'entra'}, t=t0)
        e.tw('to', f'#{gid}-v', {'opacity': 0, 'duration': 0.3, 'ease': 'sale'}, t=t1 - 0.3)
    final = (t_cam + armado) if texto_b else (t_des + 0.4)
    if etiqueta:
        e.tw('fromTo', f'#{gid}-e', {'opacity': 0, 'y': 20}, {'opacity': 1, 'y': 0, 'duration': 0.4, 'ease': 'entra'},
             t=final + 0.1)
    e.tw('to', f'#{gid}-a', {'opacity': 0, 'filter': 'blur(8px)', 'duration': 0.3, 'ease': 'sale'}, t=t1 - 0.32)
    e.sonar('whoosh_corto', t0, 0.4)
    e.sonar('glitch', t_des, 0.35)
    e.captura(min(t1 - 0.45, t0 + 0.4))
    e.captura(t_des + 0.5)
    if texto_b:
        e.sonar('whoosh_corto', t_cam, 0.35)
        e.sonar('switch', t_cam + armado, 0.4)
        e.captura(t_cam + armado * 0.5)
        e.captura(min(t1 - 0.4, final + 0.3))
    return (f'{velo}<div class="ascii" id="{gid}-a" style="left:{x:.0f}px;width:{ancho}px;font-size:{tam:.2f}px">'
            f'<div class="ascii-caja">{"".join(pres)}{tipo_html}</div>{etiqueta}</div>')


@tipo('ascii', 'ASCII art: una imagen que se arma con caracteres (código, por default) que caen en columnas o se resuelven de a uno, o una frase que se desarma en sus letras y se rearma como código. Para lo técnico.', {
    'fuente': 'obligatorio. "figura:play", "figura:documento", "figura:ventana", "figura:codigo", la ruta de una imagen, "video" (el propio video en ese tramo, en ASCII) o "texto:<frase>" (la frase en la tipografía de la marca, que se desarma en sus letras).',
    'destino': 'con "texto:": "texto:<frase>", en lo que se rearma la frase, hecha de código.',
    'desarmar': 'con "texto:": palabra en que la frase se desarma en caracteres (default: 0,8 s después de entrar).',
    'cambio': 'con "destino": palabra en que se rearma (default: a mitad de camino).',
    'caracteres': 'codigo (default: líneas reales de una composición) o densidad (rampa de " .:-=+*#%@").',
    'codigo': 'el texto de donde salen los caracteres, si no va el default.',
    'modo': 'lluvia (default: columnas que caen) o armar (cada carácter se resuelve en su momento).',
    'columnas': 'ancho en caracteres (default 96; con "texto:", 120).',
    'armado': 'segundos que tarda en armarse (default 1,6; con "destino", lo que tarda el cambio, default 1,2).',
    'etiqueta': 'una etiqueta corta debajo, de pocas palabras.',
    'lado': 'izquierda, derecha o centro (default centro).',
    'velo': tipos.VELO_DOC,
})
def armar_ascii(e, g, t0, t1):
    import cv2  # noqa: PLC0415
    d = g['datos']
    gid = g['id']
    columnas = int(d.get('columnas', 96))
    caracteres = d.get('caracteres', 'codigo')
    codigo = d.get('codigo', CODIGO)
    rnd = random.Random(len(e.graficos) * 31 + 7)
    fuente = str(d['fuente'])
    if fuente.startswith('texto:'):
        return _armar_ascii_texto(e, g, t0, t1)
    for campo in ('destino', 'desarmar', 'cambio'):
        if campo in d:
            e.error(f'{e.donde()}: "{campo}" va solo con "fuente": "texto:<frase>".')
    cuadros_video = []
    if fuente.startswith('figura:'):
        gris = _figura(fuente.split(':', 1)[1])
        if gris is None:
            e.error(f'{e.donde()}: no hay figura "{fuente}". Hay: play, documento, ventana, codigo.')
            return ''
    elif fuente == 'video':
        if not getattr(e, 'video_fuente', None):
            e.error(f'{e.donde()}: "fuente": "video" necesita el video de entrada.')
            return ''
        alto_c = 2 * int(columnas * 9 / 16 * 0.52 / 2 + 0.5)
        salida = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{t0:.3f}', '-t', f'{t1 - t0:.3f}', '-i', str(e.video_fuente),
                                 '-vf', f'fps=12,scale={columnas}:{alto_c}:flags=area,format=gray', '-f', 'rawvideo', '-'],
                                capture_output=True)
        datos = np.frombuffer(salida.stdout, dtype=np.uint8)
        n = len(datos) // (columnas * alto_c)
        if n == 0:
            e.error(f'{e.donde()}: no pude leer el video para pasarlo a ASCII.')
            return ''
        cuadros_video = [datos[i * columnas * alto_c:(i + 1) * columnas * alto_c].reshape(alto_c, columnas).astype(np.float32) / 255.0
                         for i in range(n)]
        gris = None
    else:
        ruta = e.recursos.get(gid, {}).get('origen')
        gris = cv2.imread(ruta, cv2.IMREAD_GRAYSCALE) if ruta else None
        if gris is None:
            e.error(f'{e.donde()}: no pude leer la imagen "{fuente}".')
            return ''
    grilla = cuadros_video[0] if cuadros_video else _grilla_de(gris, columnas)
    # Stretch the contrast so a dim picture still uses the four levels.
    bajo, alto_ = np.percentile(grilla, 5), np.percentile(grilla, 99)
    normal = lambda m: np.clip((m - bajo) / max(alto_ - bajo, 1e-3), 0, 1)  # noqa: E731
    finales = _celdas_finales(normal(grilla), caracteres, codigo)
    filas, cols = len(finales), len(finales[0])
    armado = float(d.get('armado', 1.6))
    estados = max(4, int(armado * ESTADOS_POR_SEGUNDO))
    modo = d.get('modo', 'lluvia')
    glifos = [c for c in codigo if not c.isspace()] or list('01')
    retrasos = [rnd.uniform(0, 0.45 * armado) for _ in range(cols)]
    resueltos = [[rnd.uniform(0, armado) for _ in range(cols)] for _ in range(filas)]
    pres = []
    for k in range(estados + 1):
        tau = k / ESTADOS_POR_SEGUNDO
        celdas = []
        for r in range(filas):
            fila = []
            for c in range(cols):
                ch, nivel = finales[r][c]
                if modo == 'armar':
                    if tau >= resueltos[r][c]:
                        fila.append((ch, nivel))
                    elif nivel:
                        fila.append((rnd.choice(glifos), 1))
                    else:
                        fila.append((' ', 0))
                    continue
                frente = (tau - retrasos[c]) * (filas + 3) / max(armado - retrasos[c], 1e-3)
                if r < frente - 2:
                    fila.append((ch, nivel))
                elif r < frente:
                    fila.append((rnd.choice(glifos), 4))
                else:
                    fila.append((' ', 0))
            celdas.append(fila)
        pres.append(_pre(celdas, f'{gid}-s{k}'))
    # With the video as the source, after assembling the picture keeps moving:
    # one state per sampled frame (12 per second).
    ids = [f'{gid}-s{k}' for k in range(estados + 1)]
    tiempos_ = [t0 + 0.1 + k / ESTADOS_POR_SEGUNDO for k in range(estados + 1)]
    extra = []
    for i, cuadro in enumerate(cuadros_video[1:], 1):
        extra.append((tiempos_[-1] + i / 12.0, _pre(_celdas_finales(normal(cuadro), caracteres, codigo), f'{gid}-v{i}')))
    for (i, ti), (j, tj) in zip(enumerate(tiempos_), list(enumerate(tiempos_))[1:]):
        e.tw('set', f'#{ids[i]}', {'display': 'block'}, t=ti)
        e.tw('set', f'#{ids[i]}', {'display': 'none'}, t=tj)
    e.tw('set', f'#{ids[-1]}', {'display': 'block'}, t=tiempos_[-1])
    anterior = ids[-1]
    for i, (ti, _p) in enumerate(extra):
        if ti >= t1 - 0.3:
            break
        e.tw('set', f'#{anterior}', {'display': 'none'}, t=ti)
        e.tw('set', f'#{gid}-v{i + 1}', {'display': 'block'}, t=ti)
        anterior = f'{gid}-v{i + 1}'
    lado = e.lado_de(d, 'centro')
    ancho = 1500 if lado == 'centro' else 900
    # The block fits a width for its side and at most 760 design px of height
    # (a portrait shape would run off the frame); the narrower wins.
    tam = min(ancho / (cols * 0.6), 760 / (filas * 1.15))
    ancho = cols * 0.6 * tam
    x = tipos._x_por_lado(lado, ancho)
    etiqueta = f'<div class="ascii-et" id="{gid}-e">{e.acento(d["etiqueta"])}</div>' if d.get('etiqueta') else ''
    clase = tipos.clase_velo(e, d, lado)
    velo = f'<div class="{clase}" id="{gid}-v"></div>' if clase else ''
    if velo:
        e.tw('fromTo', f'#{gid}-v', {'opacity': 0}, {'opacity': 1, 'duration': 0.3, 'ease': 'entra'}, t=t0)
        e.tw('to', f'#{gid}-v', {'opacity': 0, 'duration': 0.3, 'ease': 'sale'}, t=t1 - 0.3)
    if etiqueta:
        e.tw('fromTo', f'#{gid}-e', {'opacity': 0, 'y': 20}, {'opacity': 1, 'y': 0, 'duration': 0.4, 'ease': 'entra'},
             t=t0 + armado + 0.1)
    e.tw('to', f'#{gid}-a', {'opacity': 0, 'filter': 'blur(8px)', 'duration': 0.3, 'ease': 'sale'}, t=t1 - 0.32)
    e.sonar('glitch', t0 + 0.1, 0.35)
    e.sonar('switch', t0 + armado, 0.4)
    e.captura(min(t1 - 0.4, t0 + armado + 0.5))
    return (f'{velo}<div class="ascii" id="{gid}-a" style="left:{x:.0f}px;width:{ancho}px;font-size:{tam:.2f}px">'
            f'{"".join(pres)}{"".join(p for _t, p in extra)}{etiqueta}</div>')


# ---------------------------------------------------------------------------
# Scenes: objects and actions
# ---------------------------------------------------------------------------

LUGARES = {'izquierda': (500, 540), 'centro': (960, 540), 'derecha': (1420, 540),
           'arriba-izquierda': (500, 360), 'abajo-izquierda': (500, 760)}
WIREFRAME = {'navegador', 'pila', 'chip', 'grilla', 'hoja', 'archivo', 'tira'}


class Objeto:
    def __init__(self, oid, forma, datos, x, y, w, h):
        self.oid, self.forma, self.datos = oid, forma, datos
        self.x, self.y, self.w, self.h = x, y, w, h
        self.sel = None


def tono(clave, alfa):
    """A brand colour with alpha for an inline style, as a theme variable: rgba(var(--accent-rgb), a).

    `clave` is a key of catalogo.Brand (accent, accent_dim, coral, deep,
    elevated, text). Only for CSS: a GSAP tween takes e.marca.rgba(), resolved
    in Python, because GSAP cannot tween a variable.
    """
    nombre = {'coral': 'danger'}.get(clave, clave).replace('_', '-')
    return f'rgba(var(--{nombre}-rgb), {alfa})'


def _svg(w, h, cuerpo, clase='wf'):
    return f'<svg class="{clase}" width="{w}" height="{h}" viewBox="0 0 {w} {h}" fill="none">{cuerpo}</svg>'


def _r(x, y, w, h, rx=10, extra=''):
    return f'<rect class="dib" pathLength="1" x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}"{extra}/>'


def _l(x1, y1, x2, y2, extra=''):
    return f'<path class="dib" pathLength="1" d="M{x1},{y1} L{x2},{y2}"{extra}/>'


def forma_navegador(e, o, pid):
    w, h = 560, 380
    cont = o.datos.get('contenido', 'linea_de_tiempo')
    cuerpo = [_r(4, 4, w - 8, h - 8, 16), _l(4, 48, w - 4, 48)]
    cuerpo += [f'<circle class="dib" pathLength="1" cx="{30 + 22 * i}" cy="26" r="7"/>' for i in range(3)]
    cuerpo.append(_r(110, 16, 300, 20, 10))
    if cont == 'linea_de_tiempo':
        rnd = random.Random(5)
        for i in range(4):
            y = 120 + 52 * i
            cuerpo.append(_l(30, y + 18, w - 30, y + 18, ' class="tenue"'))
            x = 40 + rnd.randint(0, 60)
            while x < w - 90:
                largo = rnd.randint(60, 150)
                cuerpo.append(_r(x, y, min(largo, w - 50 - x), 30, 6, ' class="dib clipr"'))
                x += largo + rnd.randint(14, 40)
        cuerpo.append(f'<path class="dib cabezal" id="{pid}-ph" pathLength="1" d="M40,92 L40,{h - 24}"/>')
    elif cont == 'llamada':
        for i in range(4):
            cx, cy = 150 + 260 * (i % 2), 135 + 150 * (i // 2)
            cuerpo.append(_r(cx - 115, cy - 62, 230, 128, 12))
            cuerpo.append(f'<circle class="dib" pathLength="1" cx="{cx}" cy="{cy - 14}" r="22"/>')
            cuerpo.append(f'<path class="dib" pathLength="1" d="M{cx - 40},{cy + 52} Q{cx},{cy + 4} {cx + 40},{cy + 52}"/>')
    else:
        cuerpo += [_r(40, 80, 280, 26, 6), _r(40, 128, w - 80, 120, 10)]
        cuerpo += [_l(40, 280 + 26 * i, 40 + (w - 120) * (0.9 - 0.15 * i), 280 + 26 * i) for i in range(3)]
    if cont == 'linea_de_tiempo':
        # The playhead runs across the timeline while the window is on screen.
        e.tw('fromTo', f'#{pid}-ph', {'x': 0}, {'x': w - 90, 'duration': max(1.0, o.datos.get('_vida', 4.0)), 'ease': 'none'},
             t=o.datos['_t'] + 0.4)
    return _svg(w, h, ''.join(cuerpo)), w, h


def forma_pila(e, o, pid):
    w, h = 300, 190
    capas = int(o.datos.get('capas', 18))
    piezas = ''.join(f'<i class="capa-wf" id="{pid}-c{i}" style="transform:translateZ({-i * 14}px)"></i>' for i in range(capas))
    return f'<div class="pila3d">{piezas}</div>', w, h


def forma_chip(e, o, pid):
    w, h = 300, 300
    cuerpo = [_r(50, 50, 200, 200, 14), _r(95, 95, 110, 110, 8)]
    for i in range(6):
        p = 70 + 32 * i
        cuerpo += [_l(p, 50, p, 18), _l(p, 250, p, 282), _l(50, p, 18, p), _l(250, p, 282, p)]
    texto = html.escape(str(o.datos.get('texto', '')))
    carga = f'<i class="chip-carga" id="{pid}-f"></i>' if 'carga' in o.datos or o.datos.get('_acciones_carga') else ''
    return (f'<div class="chip-wf">{_svg(w, h, "".join(cuerpo))}{carga}<b class="chip-t">{texto}</b>'
            f'<b class="chip-pct" id="{pid}-p"></b></div>'), w, h


def forma_grilla(e, o, pid):
    columnas, filas = int(o.datos.get('columnas', 4)), int(o.datos.get('filas', 4))
    celda = int(o.datos.get('celda', 104))
    hueco = 14
    w, h = columnas * celda + (columnas - 1) * hueco, filas * celda * 9 // 16 + (filas - 1) * hueco
    rnd = random.Random(int(o.datos.get('semilla', 11)))
    looks = o.datos.get('looks', True)
    celdas = []
    for i in range(columnas * filas):
        estilo = ''
        if looks:
            a1, a2 = rnd.choice(['accent', 'accent_dim', 'coral', 'elevated']), rnd.choice(['accent', 'deep', 'accent_dim'])
            ang = rnd.randint(0, 359)
            estilo = (f'background:linear-gradient({ang}deg, {tono(a1, rnd.uniform(0.35, 0.9))}, '
                      f'{tono(a2, rnd.uniform(0.2, 0.7))})')
        celdas.append(f'<i class="celda" id="{pid}-c{i + 1}" style="width:{celda}px;height:{celda * 9 // 16}px;{estilo}"></i>')
    return (f'<div class="grilla-wf" style="grid-template-columns:repeat({columnas}, {celda}px);gap:{hueco}px">'
            f'{"".join(celdas)}</div>'), w, h


PERSONA = ('<circle class="dib" pathLength="1" cx="60" cy="52" r="34"/>'
           '<path class="dib" pathLength="1" d="M8,190 Q8,108 60,108 Q112,108 112,190"/>')


def forma_persona(e, o, pid):
    return f'<div class="persona-wf" id="{pid}-p">{_svg(120, 200, PERSONA)}</div>', 120, 200


def forma_paleta(e, o, pid):
    colores = ['var(--accent)', 'var(--accent-soft)', 'var(--accent-dim)', 'var(--elevated)', 'var(--danger)']
    hojas = ''.join(f'<i class="hoja-color" id="{pid}-h{i}" style="background:{c}"></i>' for i, c in enumerate(colores))
    return f'<div class="paleta">{hojas}<i class="paleta-eje"></i></div>', 420, 320


def forma_onda(e, o, pid):
    w, h = 760, 220
    rnd = random.Random(int(o.datos.get('semilla', 9)))
    barras = []
    n = 64
    for i in range(n):
        env = 0.35 + 0.65 * abs(math.sin(math.pi * i / 13)) * (0.6 + 0.4 * math.sin(i / 5))
        alto = max(10, int(h * 0.75 * env * rnd.uniform(0.55, 1.0)))
        barras.append(f'<i class="ob" style="height:{alto}px"></i>')
    alfileres = ''
    for k, alfiler in enumerate(o.datos.get('alfileres') or []):
        p = float(alfiler.get('en_x', (k + 1) / (len(o.datos['alfileres']) + 1)))
        alfileres += (f'<div class="alfiler" id="{pid}-a{k}" style="left:{p * 100:.1f}%"><i class="alf-cab"></i><i class="alf-pin"></i>'
                      f'<b class="alf-t">{e.acento(alfiler.get("texto", ""))}</b></div>')
    return f'<div class="onda-wf"><div class="onda-b">{"".join(barras)}</div>{alfileres}</div>', w, h


def forma_hoja(e, o, pid):
    w, h = 520, 340
    rnd = random.Random(4)
    miniaturas = ''.join(
        f'<i class="mini" id="{pid}-m{i}" style="background:linear-gradient({rnd.randint(0, 359)}deg, '
        f'{tono("accent", rnd.uniform(0.3, 0.8))}, {tono("deep", 0.6)})"></i>' for i in range(12))
    return (f'<div class="hoja-wf"><div class="hoja-g">{miniaturas}</div>'
            f'<div class="lupa" id="{pid}-l"><i class="lupa-v"></i><i class="lupa-m"></i></div></div>'), w, h


def forma_archivo(e, o, pid):
    w, h = 210, 270
    cuerpo = _svg(w, h, '<path class="dib" pathLength="1" d="M10,10 L150,10 L200,60 L200,260 L10,260 Z"/>'
                        '<path class="dib" pathLength="1" d="M150,10 L150,60 L200,60"/>')
    ext = html.escape(str(o.datos.get('texto', 'MP4')))
    return f'<div class="archivo-wf">{cuerpo}<b class="archivo-t">{ext}</b></div>', w, h


def forma_logo(e, o, pid):
    return f'<div class="logo-obj">{e.logo(o.datos.get("logo", ""))}</div>', 200, 200


def forma_barra(e, o, pid):
    valor = float(o.datos.get('valor', 0))
    return (f'<div class="barra-obj"><div class="barra-pista"><i class="barra-llena" id="{pid}-f" '
            f'style="transform:scaleX({valor / 100:.4f})"></i></div><b class="barra-pct" id="{pid}-p">{valor:.0f}%</b></div>'), 640, 80


def forma_log(e, o, pid):
    lineas = o.datos.get('lineas') or []
    filas = ''.join(f'<div class="log-l" id="{pid}-l{i}" style="display:none">{html.escape(str(l))}</div>'
                    for i, l in enumerate(lineas))
    titulo = html.escape(str(o.datos.get('titulo', 'render.log')))
    return (f'<div class="log-obj"><div class="log-bar"><b></b><b></b><b></b><span>{titulo}</span></div>'
            f'<div class="log-cuerpo">{filas}</div></div>'), 680, 360


def forma_tira(e, o, pid):
    n = int(o.datos.get('cuadros', 6))
    cuadros = ''.join(f'<i class="tira-c" id="{pid}-c{i}"></i>' for i in range(n))
    return f'<div class="tira-wf"><div class="tira-agujeros"></div><div class="tira-cs">{cuadros}</div><div class="tira-agujeros"></div></div>', n * 150 + 30, 160


def forma_numero(e, o, pid):
    sufijo = html.escape(str(o.datos.get('sufijo', '')))
    return (f'<div class="numero-obj"><span class="burst" id="{pid}-bu"></span><span id="{pid}-n">0</span>'
            f'<span class="suf">{sufijo}</span></div>'), 520, 240


def forma_etiqueta(e, o, pid):
    # One inline span inside the flex box, so the spaces around an accent survive.
    return f'<div class="etq-obj"><span>{e.acento(o.datos.get("texto", ""))}</span></div>', 600, 70


FORMAS = {'navegador': forma_navegador, 'pila': forma_pila, 'chip': forma_chip, 'grilla': forma_grilla,
          'persona': forma_persona, 'paleta': forma_paleta, 'onda': forma_onda, 'hoja': forma_hoja,
          'archivo': forma_archivo, 'logo': forma_logo, 'barra': forma_barra, 'log': forma_log, 'tira': forma_tira,
          'numero': forma_numero, 'etiqueta': forma_etiqueta}

ACCIONES = {
    'aparecer': 'entra (por default, con la palabra "en" del objeto).',
    'salir': 'se va.',
    'iluminar': 'se enciende (en una grilla, la celda "celda"; en una persona, la persona).',
    'disparar': 'se pone en coral y tiembla (una persona que cruza un umbral).',
    'girar': 'gira en 3D "grados" (default 360).',
    'volar': 'vuela en arco hasta el objeto "a" y se achica.',
    'crecer': 'pila: aparecen sus capas de a una hasta "hasta" (una palabra).',
    'contar': 'numero: cuenta hasta "valor" y llega en la palabra "hasta"; estalla.',
    'llenar': 'barra: se llena hasta "valor" en "duracion" segundos.',
    'sumar': 'log: aparece una línea cada "cada" segundos (o todas, de a una, hasta "hasta").',
    'emitir': 'tira: salen cuadros del objeto "desde" y se acomodan en la tira, uno cada "cada" segundos.',
    'clavar': 'onda: cae el alfiler número "alfiler" (desde 1).',
    'lupa': 'hoja: la lupa recorre las miniaturas en "duracion" segundos.',
    'marcar': 'grilla: se pintan las primeras "cantidad" celdas, de a una.',
    'cargar': 'chip: la carga sube hasta "valor" por ciento.',
}


@tipo('escena', 'Una escena con objetos (en wireframe 3D, logos a color, números, barras, logs) y acciones ancladas a palabras. La representación de una idea, no su subtítulo.', {
    'objetos': f'obligatorio. 1 a 8 {{"id", "forma", "x"/"y" en px de diseño o "lugar", "tam" (escala), "en", "etiqueta"?, ...}}. '
               f'Formas: {", ".join(FORMAS)}. Cada forma tiene sus campos: contenido (navegador: linea_de_tiempo, '
               'pagina, llamada), capas (pila), texto (chip, archivo, etiqueta), columnas/filas/looks (grilla), '
               'alfileres [{"texto", "en_x"}] (onda), lineas y titulo (log), cuadros (tira), logo, valor y sufijo.',
    'acciones': 'lista de {"objeto", "hacer", "en", ...}. Acciones: ' + '; '.join(f'{k}: {v}' for k, v in ACCIONES.items()),
    'etiqueta': 'chip arriba de la escena (opcional).',
    'fondo': 'velo (default), malla o nada.',
    'lado': 'izquierda, derecha o centro: hacia dónde va el velo (default centro).',
    'velo': tipos.VELO_DOC,
    'piso': 'true para una grilla de piso en perspectiva debajo de los objetos.',
})
def armar_escena(e, g, t0, t1):
    d = g['datos']
    gid = g['id']
    lado = e.lado_de(d, 'centro')
    partes = []
    fondo = d.get('fondo', 'velo')
    if fondo == 'malla':
        partes.append(malla_html(e, f'{gid}-m', t0, t1))
    elif fondo == 'velo':
        clase = tipos.clase_velo(e, d, lado)
        if clase:
            partes.append(f'<div class="{clase}" id="{gid}-v"></div>')
            e.tw('fromTo', f'#{gid}-v', {'opacity': 0}, {'opacity': 1, 'duration': 0.3, 'ease': 'entra'}, t=t0)
            e.tw('to', f'#{gid}-v', {'opacity': 0, 'duration': 0.3, 'ease': 'sale'}, t=t1 - 0.3)
    if d.get('piso'):
        partes.append(f'<div class="piso-wf" id="{gid}-piso"></div>')
        e.tw('fromTo', f'#{gid}-piso', {'opacity': 0}, {'opacity': 0.8, 'duration': 0.5, 'ease': 'entra'}, t=t0)
        e.tw('fromTo', f'#{gid}-piso', {'backgroundPosition': '0px 0px'},
             {'backgroundPosition': f'0px {96 * max(1, int((t1 - t0) / 1.2))}px', 'duration': t1 - t0, 'ease': 'none',
              'immediateRender': False}, t=t0)
    if d.get('etiqueta'):
        partes.append(f'<div class="chip escena-chip" id="{gid}-chip"><i></i>{html.escape(d["etiqueta"])}</div>')
        e.tw('fromTo', f'#{gid}-chip', {'opacity': 0, 'y': 16}, {'opacity': 1, 'y': 0, 'duration': 0.4, 'ease': 'entra'}, t=t0 + 0.05)
    objetos = {}
    acciones = d.get('acciones') or []
    capturas = [t0 + 0.9]
    for k, od in enumerate(d['objetos']):
        oid = od.get('id') or f'o{k + 1}'
        forma = od.get('forma')
        if forma not in FORMAS:
            e.error(f'{e.donde()} -> objetos[{k + 1}]: la forma "{forma}" no existe. Hay: {", ".join(FORMAS)}.')
            continue
        if not re.match(r'^[a-z][a-z0-9-]{0,20}$', oid) or oid in objetos:
            e.error(f'{e.donde()} -> objetos[{k + 1}]: el id "{oid}" no sirve o está repetido.')
            continue
        te = e.t(od['en'], f'{e.donde()} -> {oid} -> en') if od.get('en') else None
        te = (t0 + 0.1 + 0.25 * k) if te is None else max(t0, te - ADELANTO)
        x, y = LUGARES.get(od.get('lugar'), (od.get('x', 960), od.get('y', 540)))
        datos = dict(od, _t=te, _vida=t1 - te)
        datos['_acciones_carga'] = any(a.get('objeto') == oid and a.get('hacer') == 'cargar' for a in acciones)
        o = Objeto(oid, forma, datos, float(x), float(y), 0, 0)
        pid = f'{gid}-{oid}'
        interior, w, h = FORMAS[forma](e, o, pid)
        o.w, o.h, o.sel = w, h, f'#{pid}'
        escala = float(od.get('tam', 1.0))
        etq = f'<b class="obj-et" id="{pid}-et">{e.acento(od["etiqueta"])}</b>' if od.get('etiqueta') else ''
        tres_d = ' wf3d' if forma in WIREFRAME else ''
        partes.append(f'<div class="obj{tres_d}" id="{pid}" style="left:{x - w / 2:.0f}px;top:{y - h / 2:.0f}px;width:{w}px;'
                      f'height:{h}px"><div class="obj-in" id="{pid}-in">{interior}</div>{etq}</div>')
        e.tw('set', f'#{pid}', {'scale': escala}, t=t0 - 0.02)
        objetos[oid] = o
        # Entrance: a wireframe draws its lines while it turns into place;
        # the rest comes up out of a blur. Never from scale 0.
        if forma in WIREFRAME:
            ry, rx = float(od.get('giro', -18)), float(od.get('inclinacion', 8))
            e.tw('fromTo', f'#{pid}-in', {'opacity': 0, 'rotationY': ry - 40, 'rotationX': rx + 14, 'transformPerspective': 1400},
                 {'opacity': 1, 'rotationY': ry, 'rotationX': rx, 'duration': 0.9, 'ease': 'entra'}, t=te)
            if t1 - te > 2.2:
                e.tw('to', f'#{pid}-in', {'rotationY': ry + 10, 'duration': max(1.0, t1 - te - 1.2), 'ease': 'sine.inOut',
                                          'immediateRender': False}, t=te + 0.9)
            e.dibujar(f'#{pid}', te + 0.05, 0.7)
            e.sonar('whoosh_corto', te, 0.35)
        else:
            e.tw('fromTo', f'#{pid}-in', {'opacity': 0, 'y': 40, 'scale': 0.82, 'filter': 'blur(10px)'},
                 {'opacity': 1, 'y': 0, 'scale': 1, 'filter': 'blur(0px)', 'duration': 0.55, 'ease': 'back.out(1.5)'}, t=te)
            if forma in ('persona', 'onda', 'paleta'):
                e.dibujar(f'#{pid}', te + 0.05, 0.6)
            e.sonar('pop', te, 0.4)
        if forma == 'paleta':
            for i in range(5):
                e.tw('fromTo', f'#{pid}-h{i}', {'rotation': 0}, {'rotation': -48 + 24 * i, 'duration': 0.7,
                                                                 'ease': 'back.out(1.4)'}, t=te + 0.2 + 0.06 * i)
        if forma == 'pila':
            for i in range(int(od.get('capas', 18))):
                e.tw('set', f'#{pid}-c{i}', {'opacity': 0}, t=te - 0.01)
            e.tw('set', f'#{pid}-c0', {'opacity': 1}, t=te)
        if etq:
            e.tw('fromTo', f'#{pid}-et', {'opacity': 0, 'y': 14}, {'opacity': 1, 'y': 0, 'duration': 0.4, 'ease': 'entra'},
                 t=te + 0.25)
        capturas.append(te + 0.8)
    for k, a in enumerate(acciones):
        o = objetos.get(a.get('objeto'))
        donde = f'{e.donde()} -> acciones[{k + 1}]'
        if o is None:
            e.error(f'{donde}: no hay un objeto "{a.get("objeto")}".')
            continue
        hacer = a.get('hacer')
        if hacer not in ACCIONES:
            e.error(f'{donde}: la acción "{hacer}" no existe. Hay: {", ".join(ACCIONES)}.')
            continue
        ta = e.t(a['en'], f'{donde} -> en') if a.get('en') else None
        ta = (o.datos['_t'] + 0.8) if ta is None else ta - ADELANTO
        hasta = e.t(a['hasta'], f'{donde} -> hasta') if a.get('hasta') else None
        sel, pid = o.sel, o.sel[1:]
        if hacer == 'salir':
            e.tw('to', sel, {'opacity': 0, 'scale': 0.9, 'filter': 'blur(10px)', 'duration': 0.3, 'ease': 'sale'}, t=ta)
        elif hacer == 'aparecer':
            continue
        elif hacer == 'iluminar':
            objetivo = f'#{pid}-c{int(a["celda"])}' if o.forma == 'grilla' and a.get('celda') else f'#{pid}-in'
            if o.forma == 'grilla' and a.get('celda'):
                e.tw('to', f'#{pid} .celda', {'opacity': 0.35, 'duration': 0.4, 'ease': 'mueve'}, t=ta)
                e.tw('to', objetivo, {'opacity': 1, 'scale': 1.22, 'boxShadow': f'0 0 0 4px {e.marca.colors["accent"]}, 0 0 60px {e.marca.rgba("accent", 0.8)}',
                                      'zIndex': 5, 'duration': 0.45, 'ease': 'back.out(2)'}, t=ta)
            else:
                e.tw('to', f'{objetivo}, #{pid}-p', {'color': e.marca.colors['accent'], 'filter': f'drop-shadow(0 0 22px {e.marca.rgba("accent", 0.9)})',
                                      'duration': 0.35, 'ease': 'mueve'}, t=ta)
                e.tw('to', f'#{pid} .wf', {'fill': e.marca.rgba('accent', 0.25), 'duration': 0.35}, t=ta)
            e.sonar('pop2', ta, 0.4)
            capturas.append(ta + 0.5)
        elif hacer == 'disparar':
            e.tw('to', f'#{pid}-in, #{pid}-p', {'color': e.marca.colors['coral'], 'filter': f'drop-shadow(0 0 26px {e.marca.rgba("coral", 0.9)})',
                                      'duration': 0.2}, t=ta)
            e.tw('to', f'#{pid} .wf', {'fill': e.marca.rgba('coral', 0.3), 'duration': 0.2}, t=ta)
            rnd = random.Random(k + 3)
            for i in range(6):
                e.tw('set', f'#{pid}-in', {'x': rnd.randint(-9, 9), 'rotation': rnd.randint(-5, 5)}, t=ta + 0.03 * i)
            e.tw('set', f'#{pid}-in', {'x': 0, 'rotation': 0}, t=ta + 0.18)
            e.sonar('golpe', ta, 0.45)
            capturas.append(ta + 0.4)
        elif hacer == 'girar':
            e.tw('to', f'#{pid}-in', {'rotationY': f'+={float(a.get("grados", 360))}', 'duration': float(a.get('duracion', 1.0)),
                                      'ease': 'power2.inOut'}, t=ta)
            e.sonar('whoosh_corto', ta, 0.35)
        elif hacer == 'volar':
            destino = objetos.get(a.get('a'))
            if destino is None:
                e.error(f'{donde}: "volar" necesita "a", el id de otro objeto.')
                continue
            dx, dy = destino.x - o.x, destino.y - o.y
            dur = float(a.get('duracion', 0.9))
            e.tw('to', sel, {'x': dx * 0.5, 'y': dy * 0.5 - 160, 'scale': 0.75, 'rotation': -8, 'duration': dur / 2,
                             'ease': 'power2.out'}, t=ta)
            e.tw('to', sel, {'x': dx, 'y': dy, 'scale': 0.25, 'opacity': 0, 'rotation': 0, 'duration': dur / 2,
                             'ease': 'power2.in'}, t=ta + dur / 2)
            e.tw('to', destino.sel, {'scale': float(destino.datos.get('tam', 1.0)) * 1.15, 'duration': 0.15, 'yoyo': True, 'repeat': 1,
                                     'ease': 'power2.out'}, t=ta + dur)
            e.sonar('whoosh', ta, 0.4)
            e.sonar('pop2', ta + dur, 0.5)
            capturas.append(ta + dur * 0.5)
        elif hacer == 'crecer':
            capas = int(o.datos.get('capas', 18))
            fin = hasta if hasta is not None else ta + float(a.get('duracion', 2.0))
            for i in range(1, capas):
                ti = ta + (fin - ta) * (1 - (1 - i / (capas - 1)) ** 2)
                e.tw('fromTo', f'#{pid}-c{i}', {'opacity': 0}, {'opacity': 1, 'duration': 0.08, 'immediateRender': False}, t=ti)
            capturas.append(fin + 0.2)
        elif hacer == 'contar':
            valor = float(a.get('valor', o.datos.get('valor', 100)))
            fin = hasta if hasta is not None else ta + 1.5
            pasos = max(8, int((fin - ta) * 30))
            decimales = 0 if valor.is_integer() else 1
            previo = None
            for i in range(pasos + 1):
                x_ = i / pasos
                texto = f'{valor * (1 - (1 - x_) ** 3):.{decimales}f}'
                if texto != previo:
                    e.tw('set', f'#{pid}-n', {'textContent': texto}, t=ta + (fin - ta) * x_)
                    previo = texto
            g['estallidos'][f'{pid}-bu'] = e.estallido(f'{pid}-bu', fin, n=32, radio=(200, 460), semilla=k + 17)
            e.tw('fromTo', f'#{pid}-n', {'scale': 1.25}, {'scale': 1, 'duration': 0.5, 'ease': 'back.out(2)', 'immediateRender': False}, t=fin)
            if a.get('golpe', True):
                e.golpe(fin, 1.06, 8)
            e.sonar('campana', fin, 0.3)
            capturas.append(fin + 0.15)
        elif hacer == 'llenar':
            valor = float(a.get('valor', 100))
            dur = float(a.get('duracion', 1.5))
            e.tw('fromTo', f'#{pid}-f', {'scaleX': float(o.datos.get('valor', 0)) / 100},
                 {'scaleX': valor / 100, 'duration': dur, 'ease': a.get('curva', 'power1.inOut'), 'immediateRender': False}, t=ta)
            pasos = max(4, int(dur * 15))
            inicio = float(o.datos.get('valor', 0))
            for i in range(pasos + 1):
                e.tw('set', f'#{pid}-p', {'textContent': f'{inicio + (valor - inicio) * i / pasos:.0f}%'}, t=ta + dur * i / pasos)
        elif hacer == 'sumar':
            lineas = o.datos.get('lineas') or []
            cada = float(a.get('cada', 0.45))
            if hasta is not None and lineas:
                cada = max(0.08, (hasta - ta) / len(lineas))
            for i in range(len(lineas)):
                e.tw('set', f'#{pid}-l{i}', {'display': 'block'}, t=ta + cada * i)
                if i % 2 == 0:
                    e.sonar('tecla', ta + cada * i, 0.25)
            capturas.append(ta + cada * max(1, len(lineas) - 1) + 0.2)
        elif hacer == 'emitir':
            fuente_obj = objetos.get(a.get('desde'))
            n = int(o.datos.get('cuadros', 6))
            cada = float(a.get('cada', 0.35))
            for i in range(n):
                ti = ta + cada * i
                destino_x = o.x - o.w / 2 + 15 + 150 * i + 70
                if fuente_obj is not None:
                    dx, dy = fuente_obj.x - destino_x, fuente_obj.y - o.y
                else:
                    dx, dy = 0, -200
                e.tw('fromTo', f'#{pid}-c{i}', {'opacity': 0, 'x': dx, 'y': dy, 'scale': 0.6, 'rotation': -10},
                     {'opacity': 1, 'x': 0, 'y': 0, 'scale': 1, 'rotation': 0, 'duration': 0.5, 'ease': 'power3.out'}, t=ti)
                e.sonar('click', ti, 0.3)
            capturas.append(ta + cada * n + 0.3)
        elif hacer == 'clavar':
            i = int(a.get('alfiler', 1)) - 1
            e.tw('fromTo', f'#{pid}-a{i}', {'opacity': 0, 'y': -90}, {'opacity': 1, 'y': 0, 'duration': 0.42, 'ease': 'back.out(2.2)'}, t=ta)
            e.sonar('pop', ta + 0.3, 0.4)
            capturas.append(ta + 0.6)
        elif hacer == 'lupa':
            dur = float(a.get('duracion', 2.0))
            puntos = [(-180, -90), (0, -90), (180, -90), (-180, 30), (0, 30), (180, 30)]
            for i, (lx, ly) in enumerate(puntos):
                e.tw('to', f'#{pid}-l', {'x': lx, 'y': ly, 'duration': dur / len(puntos), 'ease': 'power2.inOut'},
                     t=ta + dur * i / len(puntos))
            capturas.append(ta + dur * 0.5)
        elif hacer == 'marcar':
            cantidad = int(a.get('cantidad', 1))
            dur = float(a.get('duracion', 1.2))
            for i in range(cantidad):
                e.tw('to', f'#{pid}-c{i + 1}', {'backgroundColor': e.marca.rgba(a.get('tono', 'coral'), 0.85),
                                                'boxShadow': f'0 0 14px {e.marca.rgba(a.get("tono", "coral"), 0.6)}',
                                                'duration': 0.12}, t=ta + dur * i / max(1, cantidad))
            capturas.append(ta + dur + 0.3)
        elif hacer == 'cargar':
            valor = float(a.get('valor', 80))
            dur = float(a.get('duracion', 1.2))
            e.tw('fromTo', f'#{pid}-f', {'scaleY': 0}, {'scaleY': valor / 100, 'duration': dur, 'ease': 'power2.out'}, t=ta)
            pasos = max(4, int(dur * 15))
            for i in range(pasos + 1):
                e.tw('set', f'#{pid}-p', {'textContent': f'{valor * i / pasos:.0f}%'}, t=ta + dur * i / pasos)
            capturas.append(ta + dur + 0.2)
    e.tw('to', f'#w-{gid} .obj, #w-{gid} .escena-chip', {'opacity': 0, 'y': -30, 'filter': 'blur(10px)', 'duration': 0.3,
                                                         'ease': 'sale'}, t=t1 - 0.32)
    for t in sorted(set(round(c, 2) for c in capturas)):
        if t0 < t < t1 - 0.3:
            e.captura(t)
    return ''.join(partes)


@tipo('wireframe', 'Un objeto en wireframe 3D que se dibuja y gira, con su etiqueta: la forma corta de una escena de un solo objeto.', {
    'forma': f'obligatorio. {", ".join(sorted(WIREFRAME | {"persona", "paleta", "onda"}))}.',
    'etiqueta': 'una etiqueta de pocas palabras debajo.',
    'lugar': 'izquierda, centro o derecha (default centro), o "x"/"y" en px de diseño.',
    'tam': 'escala (default 1,3).',
    'lado': 'hacia dónde va el velo.', 'velo': tipos.VELO_DOC,
    'contenido': 'navegador: linea_de_tiempo (default), pagina o llamada.',
    'texto': 'chip y archivo: el texto adentro.', 'capas': 'pila: cuántas capas.',
    'columnas': 'grilla.', 'filas': 'grilla.', 'looks': 'grilla: celdas con looks distintos (default true).',
    'giro': 'grados de giro en Y (default -18).', 'inclinacion': 'grados en X (default 8).',
    'x': 'centro en px de diseño.', 'y': 'centro en px de diseño.',
})
def armar_wireframe(e, g, t0, t1):
    d = dict(g['datos'])
    objeto = {k: v for k, v in d.items() if k not in ('lado', 'velo')}
    objeto.setdefault('tam', 1.3)
    objeto.setdefault('lugar', 'centro')
    objeto['id'] = 'w'
    g2 = dict(g, datos={'objetos': [objeto], 'lado': d.get('lado', 'centro'), 'velo': d.get('velo', True)})
    return armar_escena(e, g2, t0, t1)


# ---------------------------------------------------------------------------
# Lower third
# ---------------------------------------------------------------------------


@tipo('zocalo', 'Nombre y rol de quien habla, abajo, con el isotipo de la marca si hay: la ficha gira, la barra se dibuja, el nombre sube de su máscara y el rol se barre.', {
    'nombre': 'obligatorio. El nombre de quien habla, como está en brand/perfil.md o como lo dice la persona.',
    'rol': 'el rol, debajo, en mayúsculas de código; *así* en acento.',
    'rol_en': 'palabra en que entra el rol (default: 0,55 s después del nombre).',
    'lado': 'izquierda (default) o derecha.',
    'isotipo': 'false para sacarlo. Sin isotipo en brand/brand.json, va sin él.',
})
def armar_zocalo(e, g, t0, t1):
    d = g['datos']
    gid = g['id']
    lado = d.get('lado', 'izquierda')
    if lado not in ('izquierda', 'derecha'):
        e.error(f'{e.donde()}: "lado" vale izquierda o derecha.')
        lado = 'izquierda'
    t_rol = e.t(d['rol_en'], f'{e.donde()} -> rol_en') if d.get('rol_en') else None
    t_rol = t0 + 0.55 if t_rol is None else max(t0 + 0.3, t_rol - ADELANTO)
    iso = ''
    # Without an isotype in brand/brand.json the lower third goes without it: no empty tile.
    if d.get('isotipo', True) is not False and e.marca.isotype:
        iso = f'<div class="zoc-iso" id="{gid}-i"><img src="{e.marca.isotype}" alt=""></div>'
        e.tw('fromTo', f'#{gid}-i', {'opacity': 0, 'rotationY': -110, 'scale': 0.7, 'transformPerspective': 900},
             {'opacity': 1, 'rotationY': 0, 'scale': 1, 'duration': 0.7, 'ease': 'back.out(1.7)'}, t=t0)
        e.sonar('pop2', t0 + 0.05, 0.45)
    e.tw('fromTo', f'#{gid}-b', {'scaleY': 0}, {'scaleY': 1, 'duration': 0.42, 'ease': 'mueve'}, t=t0 + 0.12)
    nombre = []
    for k, palabra in enumerate(str(d['nombre']).split()):
        wid = f'{gid}-n{k}'
        nombre.append(f'<span class="mk"><span class="zw" id="{wid}">{html.escape(palabra)}</span></span>')
        e.tw('fromTo', f'#{wid}', {'yPercent': 115}, {'yPercent': 0, 'duration': 0.5, 'ease': 'entra'}, t=t0 + 0.2 + 0.09 * k)
    rol = ''
    if d.get('rol'):
        rol = f'<div class="zoc-rol" id="{gid}-r"><i class="zoc-punto"></i><span>{e.acento(d["rol"])}</span></div>'
        e.tw('fromTo', f'#{gid}-r', {'x': -24, 'clipPath': 'inset(0% 100% 0% 0%)'},
             {'x': 0, 'clipPath': 'inset(0% 0% 0% 0%)', 'duration': 0.5, 'ease': 'entra'}, t=t_rol)
    e.tw('fromTo', f'#{gid}-v', {'opacity': 0}, {'opacity': 1, 'duration': 0.35, 'ease': 'entra'}, t=t0)
    e.tw('to', f'#{gid}-v', {'opacity': 0, 'duration': 0.3, 'ease': 'sale'}, t=t1 - 0.3)
    e.tw('to', f'#{gid}', {'opacity': 0, 'y': 26, 'filter': 'blur(10px)', 'duration': 0.28, 'ease': 'sale'}, t=t1 - 0.3)
    e.sonar('whoosh_corto', t0 - 0.05, 0.4)
    e.captura(min(t1 - 0.4, t_rol + 0.8))
    return (f'<div class="zoc-velo {lado}" id="{gid}-v"></div>'
            f'<div class="zoc {lado}" id="{gid}">{iso}<i class="zoc-barra" id="{gid}-b"></i>'
            f'<div class="zoc-txt"><div class="zoc-nom">{" ".join(nombre)}</div>{rol}</div></div>')


# ---------------------------------------------------------------------------
# Styles of the new types
# ---------------------------------------------------------------------------

def hoja_de_estilo(marca):  # noqa: ARG001  (the signature tipos.ESTILOS_EXTRA expects)
    """The stylesheet of these types, all in variables of the brand theme (see tipos.hoja_de_estilo)."""
    return '''
      .malla { position:absolute; inset:0; background:var(--deep); overflow:hidden; opacity:0; }
      .mb { position:absolute; border-radius:50%; mix-blend-mode:screen; filter:blur(30px); }
      .malla-luz { position:absolute; inset:0; background:radial-gradient(120% 90% at 50% 40%, rgba(0,0,0,0) 40%, rgba(0,0,0,0.55) 100%); }
      .malla-centro { position:absolute; left:0; right:0; top:50%; display:flex; flex-direction:column;
                       align-items:center; text-align:center; }
      .malla-logo { width:200px; height:200px; margin-bottom:34px; padding:34px; border-radius:46px; background:rgba(var(--deep-ink-rgb), 0.6);
                     border:1.5px solid rgba(var(--text-rgb), 0.18); opacity:0; }
      .malla-tit { font-family:var(--f-titles), sans-serif; font-weight:900; font-size:150px; line-height:1; letter-spacing:-0.03em;
                    color:var(--text); text-shadow:0 20px 60px rgba(0,0,0,0.5); opacity:0; }
      .cin { position:absolute; left:120px; right:120px; top:50%; text-align:center; }
      .cl { display:block; font-family:var(--f-titles), sans-serif; font-weight:900; line-height:1.0; letter-spacing:-0.035em;
             color:var(--text); text-shadow:0 18px 60px rgba(0,0,0,0.45); margin:6px 0; }
      .cl.serif { font-family:var(--f-emphasis), serif; font-style:italic; font-weight:400; letter-spacing:-0.01em; color:var(--accent-soft); }
      .ck { position:relative; display:inline-block; }
      .ck.ac { color:var(--ac); text-shadow:0 0 50px rgba(var(--accent-rgb), 0.6); }
      .ascii { position:absolute; top:50%; transform:translateY(-50%); font-family:var(--f-mono), monospace; line-height:1.15; }
      .ascii-p { margin:0; white-space:pre; color:rgba(var(--accent-rgb), 0.22); font-family:inherit; }
      .ascii-p .a1 { color:rgba(var(--accent-rgb), 0.45); }
      .ascii-p .a2 { color:var(--accent); }
      .ascii-p .a3 { color:var(--accent-soft); text-shadow:0 0 8px rgba(var(--accent-rgb), 0.8); }
      .ascii-p .a4 { color:var(--text); text-shadow:0 0 10px var(--text); }
      .ascii-et { margin-top:22px; text-align:center; font-family:var(--f-titles), sans-serif; font-weight:800; font-size:44px; color:var(--text); opacity:0; }
      .obj { position:absolute; transform-origin:50% 50%; }
      .obj-in { position:absolute; inset:0; color:var(--accent); transform-style:preserve-3d; }
      .obj-et { position:absolute; left:50%; width:900px; margin-left:-450px; text-align:center; top:100%; margin-top:22px; white-space:nowrap;
                 font-family:var(--f-titles), sans-serif; font-weight:800; font-size:46px; color:var(--text); text-shadow:0 6px 24px rgba(0,0,0,0.8); }
      .escena-chip { position:absolute; left:0; right:0; top:120px; display:flex; justify-content:center; }
      .wf { overflow:visible; stroke:currentColor; stroke-width:4.5; stroke-linecap:round; stroke-linejoin:round;
             fill:rgba(var(--accent-rgb), 0.04); filter:drop-shadow(0 0 14px rgba(var(--accent-rgb), 0.75)); }
      .wf .dib { stroke-dasharray:1; stroke-dashoffset:1; }
      .wf .tenue { opacity:0.35; }
      .wf .clipr { fill:rgba(var(--accent-rgb), 0.14); }
      .wf .cabezal { stroke:var(--danger); stroke-width:4; }
      .pila3d { position:absolute; inset:0; transform-style:preserve-3d; }
      .capa-wf { position:absolute; inset:0; border:2.5px solid var(--accent); border-radius:12px; background:rgba(var(--accent-rgb), 0.05);
                  box-shadow:0 0 14px rgba(var(--accent-rgb), 0.4); }
      .chip-wf { position:absolute; inset:0; }
      .chip-carga { position:absolute; left:95px; top:95px; width:110px; height:110px; border-radius:8px; transform-origin:50% 100%;
                     transform:scaleY(0); background:linear-gradient(0deg, rgba(var(--accent-rgb), 0.85), rgba(var(--accent-rgb), 0.25)); }
      .chip-t { position:absolute; left:0; right:0; top:62px; text-align:center; font-family:var(--f-mono), monospace; font-size:24px;
                 color:var(--accent-soft); }
      .chip-pct { position:absolute; left:0; right:0; top:128px; text-align:center; font-family:var(--f-titles), sans-serif; font-weight:900;
                   font-size:44px; color:var(--text); }
      .grilla-wf { position:absolute; inset:0; display:grid; }
      .celda { display:block; border-radius:10px; border:1.5px solid rgba(var(--accent-rgb), 0.45); background:rgba(var(--accent-rgb), 0.06);
                transform-origin:50% 50%; position:relative; }
      .persona-wf { position:absolute; inset:0; color:rgba(var(--accent-rgb), 0.55); }
      .paleta { position:absolute; inset:0; }
      .hoja-color { position:absolute; left:180px; top:20px; width:70px; height:260px; border-radius:16px; transform-origin:50% 92%;
                     box-shadow:0 10px 30px rgba(0,0,0,0.5); border:1.5px solid rgba(var(--text-rgb), 0.25); }
      .paleta-eje { position:absolute; left:205px; top:262px; width:20px; height:20px; border-radius:50%; background:var(--text); }
      .onda-wf { position:absolute; inset:0; }
      .onda-b { position:absolute; left:0; right:0; top:0; bottom:0; display:flex; align-items:center; gap:4px; }
      .ob { flex:1; border-radius:4px; background:linear-gradient(180deg, var(--accent-soft), var(--accent)); box-shadow:0 0 10px rgba(var(--accent-rgb), 0.5); }
      .alfiler { position:absolute; top:-46px; width:0; opacity:0; }
      .alf-cab { position:absolute; left:-15px; top:0; width:30px; height:30px; border-radius:50%; background:var(--danger);
                  box-shadow:0 0 18px rgba(var(--danger-rgb), 0.7); }
      .alf-pin { position:absolute; left:-2px; top:28px; width:4px; height:150px; background:var(--text); border-radius:2px; }
      .alf-t { position:absolute; left:50%; top:-52px; transform:translateX(-50%); white-space:nowrap; font-family:var(--f-titles), sans-serif;
                font-weight:800; font-size:28px; color:var(--text); }
      .hoja-wf { position:absolute; inset:0; }
      .hoja-g { position:absolute; inset:0; display:grid; grid-template-columns:repeat(4, 1fr); gap:12px; padding:14px;
                 border:2.5px solid var(--accent); border-radius:14px; background:rgba(var(--deep-rgb), 0.7); }
      .mini { display:block; border-radius:6px; border:1px solid rgba(var(--text-rgb), 0.2); }
      .lupa { position:absolute; left:200px; top:120px; width:140px; height:140px; }
      .lupa-v { position:absolute; inset:0; border-radius:50%; border:7px solid var(--text); background:rgba(var(--text-rgb), 0.10);
                 box-shadow:0 0 30px rgba(var(--accent-rgb), 0.6), inset 0 0 30px rgba(var(--text-rgb), 0.25); backdrop-filter:none; }
      .lupa-m { position:absolute; left:118px; top:118px; width:70px; height:16px; border-radius:8px; background:var(--text);
                 transform:rotate(45deg); transform-origin:0 50%; }
      .archivo-wf { position:absolute; inset:0; }
      .archivo-t { position:absolute; left:0; right:0; top:120px; text-align:center; font-family:var(--f-titles), sans-serif; font-weight:900;
                    font-size:56px; color:var(--text); letter-spacing:0.04em; }
      .logo-obj { position:absolute; inset:0; padding:34px; border-radius:46px; background:rgba(var(--deep-ink-rgb), 0.88);
                   border:1.5px solid rgba(var(--text-rgb), 0.18); box-shadow:0 30px 70px rgba(0,0,0,0.6); }
      .barra-obj { position:absolute; inset:0; display:flex; align-items:center; gap:24px; }
      .barra-pista { flex:1; height:30px; border-radius:15px; background:rgba(var(--text-rgb), 0.08); border:1.5px solid rgba(var(--accent-rgb), 0.5);
                      overflow:hidden; }
      .barra-llena { display:block; height:100%; transform-origin:0 50%; background:linear-gradient(90deg, var(--accent), var(--accent-soft)); }
      .barra-pct { font-family:var(--f-titles), sans-serif; font-weight:900; font-size:46px; color:var(--text); min-width:120px; }
      .log-obj { position:absolute; inset:0; border-radius:18px; overflow:hidden; background:rgba(var(--deep-night-rgb), 0.94);
                  border:1.5px solid rgba(var(--accent-rgb), 0.45); box-shadow:0 40px 90px rgba(0,0,0,0.65); }
      .log-bar { height:46px; display:flex; align-items:center; gap:10px; padding:0 18px; background:rgba(var(--text-rgb), 0.05); }
      .log-bar b { width:14px; height:14px; border-radius:50%; background:rgba(var(--text-rgb), 0.25); }
      .log-bar span { margin-left:auto; font-family:var(--f-mono), monospace; font-size:20px; color:var(--soft); }
      .log-cuerpo { position:absolute; left:0; right:0; top:46px; bottom:0; padding:12px 20px; display:flex; flex-direction:column;
                     justify-content:flex-end; overflow:hidden; }
      .log-l { font-family:var(--f-mono), monospace; font-size:22px; line-height:1.45; color:var(--accent-soft); white-space:nowrap; }
      .tira-wf { position:absolute; inset:0; border-radius:12px; background:rgba(var(--deep-low-rgb), 0.92); border:2px solid var(--accent);
                  display:flex; flex-direction:column; justify-content:space-between; padding:8px 15px; }
      .tira-agujeros { height:14px; background:repeating-linear-gradient(90deg, rgba(var(--text-rgb), 0.35) 0 14px, transparent 14px 34px); }
      .tira-cs { display:flex; gap:10px; }
      .tira-c { display:block; width:140px; height:86px; border-radius:6px; opacity:0;
                 background:linear-gradient(135deg, rgba(var(--accent-rgb), 0.7), rgba(var(--deep-rgb), 0.7));
                 border:1.5px solid rgba(var(--text-rgb), 0.3); }
      .numero-obj { position:absolute; inset:0; display:flex; align-items:center; justify-content:center; font-family:var(--f-titles), sans-serif;
                     font-weight:900; font-size:200px; letter-spacing:-0.04em; color:var(--text); text-shadow:0 0 50px rgba(var(--accent-rgb), 0.5); }
      .numero-obj .suf { color:var(--ac); font-size:0.5em; margin-left:0.06em; }
      .etq-obj { position:absolute; inset:0; display:flex; align-items:center; justify-content:center; font-family:var(--f-titles), sans-serif;
                  font-weight:800; font-size:44px; color:var(--text); text-shadow:0 6px 24px rgba(0,0,0,0.8); white-space:nowrap; }
      .piso-wf { position:absolute; left:-540px; width:3000px; bottom:-60px; height:520px; opacity:0;
                  background-image:linear-gradient(rgba(var(--accent-rgb), 0.35) 2px, transparent 2px),
                                   linear-gradient(90deg, rgba(var(--accent-rgb), 0.35) 2px, transparent 2px);
                  background-size:96px 96px; transform:perspective(520px) rotateX(66deg); transform-origin:50% 100%;
                  -webkit-mask-image:linear-gradient(to top, #000 0%, rgba(0,0,0,0.5) 40%, transparent 85%);
                  mask-image:linear-gradient(to top, #000 0%, rgba(0,0,0,0.5) 40%, transparent 85%); }
      .ascii-caja { position:relative; }
      .ascii-txt { position:absolute; left:-200px; right:-200px; text-align:center; white-space:nowrap; font-family:var(--f-titles), sans-serif;
                    font-weight:800; color:var(--text); text-shadow:0 10px 40px rgba(0,0,0,0.5); opacity:0; }
      .zoc { position:absolute; bottom:110px; display:flex; align-items:center; gap:26px; }
      .zoc.izquierda { left:110px; }
      .zoc.derecha { right:110px; flex-direction:row-reverse; text-align:right; }
      .zoc-iso { width:108px; height:108px; flex:none; border-radius:28px; padding:20px; opacity:0; background:rgba(var(--deep-ink-rgb), 0.85);
                  border:1.5px solid rgba(var(--text-rgb), 0.18); box-shadow:0 20px 50px rgba(0,0,0,0.55), 0 0 34px rgba(var(--accent-rgb), 0.28); }
      .zoc-iso img { display:block; width:100%; height:100%; object-fit:contain; }
      .zoc-barra { display:block; flex:none; width:5px; height:122px; border-radius:3px; transform-origin:50% 100%;
                    background:linear-gradient(180deg, var(--accent-soft), var(--accent)); box-shadow:0 0 16px rgba(var(--accent-rgb), 0.7); }
      .zoc-nom { font-family:var(--f-titles), sans-serif; font-weight:900; font-size:68px; line-height:1.05; letter-spacing:-0.02em;
                  color:var(--text); text-shadow:0 8px 30px rgba(0,0,0,0.7); white-space:nowrap; }
      .zw { display:inline-block; }
      .zoc-rol { margin-top:12px; display:flex; align-items:center; gap:12px; font-family:var(--f-mono), monospace; font-weight:500;
                  font-size:26px; letter-spacing:0.06em; text-transform:uppercase; color:var(--accent-soft); white-space:nowrap;
                  text-shadow:0 4px 18px rgba(0,0,0,0.8); }
      .zoc.derecha .zoc-rol { flex-direction:row-reverse; }
      .zoc-punto { display:block; flex:none; width:10px; height:10px; border-radius:50%; background:var(--accent);
                    box-shadow:0 0 12px var(--accent); }
      .zoc-velo { position:absolute; bottom:0; width:1400px; height:460px; opacity:0; }
      .zoc-velo.izquierda { left:0; background:radial-gradient(75% 95% at 0% 100%, rgba(var(--deep-rgb), 0.86) 0%, rgba(var(--deep-rgb), 0.5) 45%, rgba(0,0,0,0) 78%); }
      .zoc-velo.derecha { right:0; background:radial-gradient(75% 95% at 100% 100%, rgba(var(--deep-rgb), 0.86) 0%, rgba(var(--deep-rgb), 0.5) 45%, rgba(0,0,0,0) 78%); }'''
