#!/usr/bin/env python3
"""
The motion language of animar_video.py (editar-yt-mid), for 16:9: the graphics that go over a
finished video, each anchored to a spoken word.

It takes the motion language of the reel engine (tools/motion/mg_reel.py) to
a horizontal frame, not the presentation catalog: kinetic type
word by word revealed by a mask, cards that come out of depth in 3D,
particles, glitch, full screen moments over the blurred recording, camera
punches and sound effects. On top of that: strokes drawn by hand over the
screen recording, brand logos in their own colors, counters, a path of steps,
comparison bars, a screenshot with a highlight, a vertical clip inside a phone
and a moving transition.

Rules of motion (motion-architect, MIT; see motion/THIRD_PARTY.md): entrances
ease out, nothing scales up from 0, one big thing at a time, every curve has a
reason. The three house curves ("entra", "mueve", "sale") are the same ones
mg_reel registers with GSAP's CustomEase.

What is reused from the presentation tool is only what is not style: the
brand (catalogo.Brand: the colours of brand/brand.json, the logos of
brand/assets/logos.svg and the isotype, if brand.json has one), the anchor
resolution (tiempos) and the HyperFrames calls (presentacion/animar.py).

THE BRAND: the composition carries studio_config.theme_head() (the fonts and
the CSS variables), and the stylesheets here write var(--accent),
rgba(var(--accent-rgb), a) and var(--f-titles) instead of a colour or a
family. GSAP cannot tween a CSS variable, so the few colours a tween animates
are resolved in Python from the same brand (catalogo.Brand.rgba). With the
starting theme the graphics draw exactly what they drew before the theme.

Coordinates: everything that floats over the video (the HUD) is laid out in
1920x1080 design pixels inside a container scaled to the video size, so a
plan looks the same on a 1080p or a 1440p video. Everything that points at the
recording (a circle around a button, a zoom zone) is in source pixels, inside
the layer that follows the camera.

Times: every tween is written on the absolute time of the video. The builder
that assembles the composition (animar_video.py) moves each graphic to its
window of the concatenated layer.
"""

import html
import json
import math
import random
import re
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))
sys.path.insert(0, str(AQUI.parent / 'presentacion'))

import studio_config  # noqa: E402  brand/brand.json: the derived tones

DISENO = (1920, 1080)
ADELANTO = 0.12
"""Seconds a word's motion starts before the word is heard. The reel engine
uses 0.15 at 9:16; in 16:9 the words are smaller and travel less, so they land
a touch later."""

ENTRADA = 0.2
"""Seconds a graphic starts before its "desde" word (catalogo.LEAD, the same
convention as the presentation)."""

SALIDA_LIMPIA = 0.35
"""Seconds after a graphic's exit tween ends before its window closes. The
layer is composited only inside windows: a graphic still visible at the edge
would be cut on one frame."""

# GSAP and CustomEase are vendored in vendor/ (THIRD_PARTY.md) and copied into each
# project: the render never loads a script from a CDN. The fonts are the brand's,
# in studio_config.theme_head(): the families of the starting theme come from
# Google Fonts, and one with its own file in brand/fonts/ goes embedded.

CURVAS = ('gsap.registerPlugin(CustomEase);\n'
          '      CustomEase.create("entra", "M0,0 C0.23,1 0.32,1 1,1");\n'
          '      CustomEase.create("mueve", "M0,0 C0.77,0 0.175,1 1,1");\n'
          '      CustomEase.create("sale", "M0,0 C0.55,0 1,0.45 1,1");\n')

LADOS = ('izquierda', 'derecha', 'centro')


class PlanInvalido(RuntimeError):
    def __init__(self, problemas):
        super().__init__('\n'.join(problemas))
        self.problemas = problemas


def color_claro(marca):  # noqa: ARG001  (kept for the callers; the tone is the brand's)
    """The light accent of these graphics as #RRGGBB: the brand's accent mixed 55 % toward white.

    It is `accent-soft` of studio_config.DERIVED_COLORS, the same tone the
    stylesheet reads as var(--accent-soft) (--ac2).
    """
    return studio_config.derived_color('accent-soft')


def norm(texto):
    import tiempos  # noqa: PLC0415
    return tiempos.normalize(texto)


# ---------------------------------------------------------------------------
# The scene: what every graphic adds
# ---------------------------------------------------------------------------

class Escena:
    """Markup, tweens, sounds, camera requests and captures of a plan."""

    def __init__(self, palabras, marca, ancho, alto, iconos, sonidos_validos):
        self.palabras = palabras
        self.marca = marca
        self.W, self.H = ancho, alto
        self.k = ancho / DISENO[0]
        self.iconos = iconos
        self.sonidos_validos = sonidos_validos
        self.silenciados = set()  # the plan's "sin_sonidos": valid names that are never added
        self.errores = []
        self.avisos = []
        self.graficos = []
        self.tweens = []
        self.sonidos = []
        self.golpes = []
        self.desenfoques = []
        self.logos = set()
        self.recursos = {}
        self.actual = None

    # Errors and anchors ---------------------------------------------------

    def error(self, mensaje):
        self.errores.append(mensaje)

    def t(self, momento, donde):
        """Absolute seconds of an anchor (the word's start). None after recording the error."""
        import tiempos  # noqa: PLC0415
        try:
            return self.palabras.resolve(momento, donde)
        except tiempos.PlanError as problema:
            self.error(str(problema))
            return None

    def indice_de(self, momento, donde):
        """Index in palabras.words of an anchor, for word-by-word sync."""
        t = self.t(momento, donde)
        if t is None:
            return None, None
        for i, palabra in enumerate(self.palabras.words):
            if abs(palabra['start'] - t) < 1e-6:
                return i, t
        return None, t

    # Tweens ---------------------------------------------------------------

    def tw(self, metodo, selector, *objetos, t):
        self.tweens.append({'g': self.actual['id'] if self.actual else None, 't': float(t),
                            'metodo': metodo, 'sel': selector, 'objetos': objetos})

    def sonar(self, nombre, t, vol=None):
        if nombre not in self.sonidos_validos:
            self.error(f'{self.donde()}: el sonido "{nombre}" no existe. Hay: {", ".join(sorted(self.sonidos_validos))}.')
            return
        if nombre in self.silenciados:
            return
        self.sonidos.append({'sonido': nombre, 't': round(float(t), 3), 'vol': vol,
                             'g': self.actual['id'] if self.actual else None})

    def donde(self):
        return self.actual['donde'] if self.actual else 'plan'

    def captura(self, t):
        self.actual['capturas'].append(round(float(t), 3))

    # Pieces -----------------------------------------------------------------

    def acento(self, texto):
        partes = re.split(r'(\*[^*]+\*)', html.escape(str(texto), quote=False))
        return ''.join(f'<span class="ac">{p[1:-1]}</span>' if p.startswith('*') else p for p in partes)

    def icono(self, nombre, clase='ico'):
        cuerpo = self.iconos.get(nombre)
        if cuerpo is None:
            self.error(f'{self.donde()}: no hay ícono "{nombre}". Disponibles: {", ".join(sorted(self.iconos))}.')
            return ''
        cuerpo = re.sub(r'<(path|circle|line|polyline|polygon|rect)\b', r'<\1 class="dib" pathLength="1"', cuerpo)
        return f'<svg class="{clase}" viewBox="0 0 24 24">{cuerpo}</svg>'

    def logo(self, nombre):
        ident = self.marca.logo_id(nombre) if isinstance(nombre, str) else None
        if not ident:
            disponibles = ', '.join(sorted(s[2:] for s in self.marca.symbols if s.startswith('l-')))
            self.error(f'{self.donde()}: el logo "{nombre}" no está en logos.svg. Disponibles: {disponibles}.')
            return ''
        self.logos.add(ident)
        caja = re.search(r'viewBox="([^"]+)"', self.marca.symbols[ident]).group(1)
        return (f'<svg class="logo-svg" viewBox="{caja}" preserveAspectRatio="xMidYMid meet">'
                f'<use href="#{ident}"/></svg>')

    def dibujar(self, selector, t, dur=0.45):
        self.tw('fromTo', f'{selector} .dib', {'strokeDashoffset': 1},
                {'strokeDashoffset': 0, 'duration': dur, 'ease': 'mueve', 'stagger': 0.08}, t=t)

    def tokens(self, texto):
        """Lines ('|') of words, each {'txt', 'post', 'ac'} with *accent* spans across words."""
        lineas, ac = [], False
        for linea in str(texto).split('|'):
            fila = []
            for tok in linea.split():
                if tok.startswith('*'):
                    ac, tok = True, tok[1:]
                if '*' in tok:
                    palabra, resto = tok.split('*', 1)
                    fila.append({'txt': palabra, 'post': resto, 'ac': True})
                    ac = False
                else:
                    fila.append({'txt': tok, 'post': '', 'ac': ac})
            lineas.append(fila)
        return lineas

    def sincronizar(self, plana, momento, hasta_t, donde):
        """The time of each word: the same word where it is said, searched forward from the anchor."""
        indice, t_ancla = self.indice_de(momento, donde)
        if t_ancla is None:
            return [0.0] * len(plana)
        if indice is None:
            indice = next((i for i, p in enumerate(self.palabras.words) if p['start'] >= t_ancla - 1e-6),
                          len(self.palabras.words))
        tiempos, previo = [], t_ancla - ADELANTO
        for n, w in enumerate(plana):
            objetivo = norm(w['txt'])
            hallado = None
            for j in range(indice, min(indice + 6, len(self.palabras.words))):
                palabra = self.palabras.words[j]
                if palabra['start'] - ADELANTO > hasta_t:
                    break
                if palabra['norm'] == objetivo:
                    hallado = j
                    break
            if hallado is not None:
                t = max(previo, self.palabras.words[hallado]['start'] - ADELANTO)
                indice = hallado + 1
            else:
                t = previo + (0.09 if n else 0.0)
            tiempos.append(t)
            previo = t
        return tiempos

    def cinetico(self, pid, texto, momento, hasta_t, glitch=None, burst=None, letras=False):
        """Markup and timing of words that rise out of a mask, each when it is said."""
        lineas = self.tokens(texto)
        plana = [w for fila in lineas for w in fila]
        tiempos = self.sincronizar(plana, momento, hasta_t, f'{self.donde()} -> texto')
        partes, n, ids = [], 0, []
        for fila in lineas:
            spans = []
            for w in fila:
                wid = f'{pid}-{n}'
                es_glitch = glitch is not None and norm(w['txt']) == norm(glitch)
                es_burst = burst is not None and norm(w['txt']) == norm(burst)
                txt = html.escape(w['txt'])
                interior = ''.join(f'<span class="l">{html.escape(c)}</span>' for c in w['txt']) if letras else txt
                copias = (f'<span class="gc r" id="{wid}-gr">{txt}</span><span class="gc c" id="{wid}-gc">{txt}</span>'
                          if es_glitch else '')
                estallido = f'<span class="burst" id="{wid}-bu"></span>' if es_burst else ''
                clase = 'wd ac' if w['ac'] else 'wd'
                spans.append(f'<span class="{clase}" id="{wid}"><span class="mk" id="{wid}-m"><span class="w" id="{wid}-w">'
                             f'{interior}{copias}{html.escape(w["post"])}</span></span>{estallido}</span>')
                ids.append((wid, w, es_glitch, es_burst))
                n += 1
            partes.append(' '.join(spans))
        for (wid, _w, _g, _b), t in zip(ids, tiempos):
            if letras:
                self.tw('fromTo', f'#{wid}-w .l', {'yPercent': 118, 'rotation': 8},
                        {'yPercent': 0, 'rotation': 0, 'duration': 0.5, 'ease': 'entra', 'stagger': 0.03}, t=t)
            else:
                self.tw('fromTo', f'#{wid}-w', {'yPercent': 118, 'rotation': 6},
                        {'yPercent': 0, 'rotation': 0, 'duration': 0.52, 'ease': 'entra'}, t=t)
        return '<br>'.join(partes), ids, tiempos

    def salir_palabras(self, ids, t, entradas=None):
        """Words leave upward. A word said late leaves after its own entrance has finished."""
        for n, (wid, *_rest) in enumerate(ids):
            salida = t if entradas is None else max(t, entradas[n] + 0.54)
            self.tw('to', f'#{wid}-w', {'yPercent': -118, 'duration': 0.24, 'ease': 'sale'}, t=salida)

    def estallido(self, contenedor, t, n=22, radio=(130, 300), colores=None, semilla=1, anillo=True):
        """Particles out of a point: dots, a few streaks and a shock ring."""
        rnd = random.Random(semilla)
        colores = colores or ['var(--accent)', 'var(--accent-soft)', 'var(--text)', 'var(--accent)']
        piezas = []
        for i in range(n):
            ang = 2 * math.pi * i / n + rnd.uniform(-0.25, 0.25)
            dist = rnd.uniform(*radio)
            dx, dy = round(math.cos(ang) * dist, 1), round(math.sin(ang) * dist, 1)
            pid = f'{contenedor}-p{i}'
            color = colores[i % len(colores)]
            if i % 4 == 3:
                largo = rnd.randint(30, 50)
                rot = math.degrees(ang) + 90
                piezas.append(f'<i class="pt raya" id="{pid}" style="width:6px;height:{largo}px;left:-3px;'
                              f'top:-{largo // 2}px;background:{color};transform:rotate({rot:.1f}deg)"></i>')
                self.tw('fromTo', f'#{pid}', {'x': 0, 'y': 0, 'opacity': 1, 'scaleY': 1.4},
                        {'x': dx, 'y': dy, 'opacity': 0, 'scaleY': 0.3, 'duration': 0.65, 'ease': 'power3.out',
                         'immediateRender': False}, t=t)
            else:
                tam = rnd.randint(9, 20)
                piezas.append(f'<i class="pt" id="{pid}" style="width:{tam}px;height:{tam}px;left:-{tam // 2}px;'
                              f'top:-{tam // 2}px;background:{color};box-shadow:0 0 16px {color}"></i>')
                self.tw('fromTo', f'#{pid}', {'x': 0, 'y': 0, 'opacity': 1, 'scale': 1},
                        {'x': dx, 'y': dy, 'opacity': 0, 'scale': 0.25, 'duration': rnd.uniform(0.7, 1.0),
                         'ease': 'power3.out', 'immediateRender': False}, t=t)
        if anillo:
            aid = f'{contenedor}-ring'
            piezas.append(f'<i class="onda-anillo" id="{aid}"></i>')
            self.tw('fromTo', f'#{aid}', {'scale': 0.35, 'opacity': 0.9},
                    {'scale': 2.2, 'opacity': 0, 'duration': 0.65, 'ease': 'power2.out', 'immediateRender': False}, t=t)
        return ''.join(piezas)

    def glitch(self, wid, caja, t, semilla=7):
        """The one glitch: RGB split, slices and a jolt, for about 0.4 s."""
        rnd = random.Random(semilla)
        self.tw('set', f'#{wid}-m', {'overflow': 'visible'}, t=t - 0.02)
        pasos = 9
        for i in range(pasos):
            ti = t + i * 0.04
            a, b = rnd.randint(0, 60), rnd.randint(0, 40)
            dx = rnd.choice([-1, 1]) * rnd.randint(8, 22)
            self.tw('set', f'#{wid}-gr', {'opacity': 0.95, 'x': dx, 'clipPath': f'inset({a}% 0 {b}% 0)'}, t=ti)
            self.tw('set', f'#{wid}-gc', {'opacity': 0.95, 'x': -dx, 'clipPath': f'inset({b}% 0 {a}% 0)'}, t=ti)
            self.tw('set', f'#{wid}-w', {'x': rnd.randint(-10, 10), 'skewX': rnd.randint(-14, 14)}, t=ti)
            self.tw('set', caja, {'x': rnd.randint(-12, 12)}, t=ti)
        fin = t + pasos * 0.04
        self.tw('set', f'#{wid}-gr', {'opacity': 0, 'x': 0, 'clipPath': 'inset(0% 0 0% 0)'}, t=fin)
        self.tw('set', f'#{wid}-gc', {'opacity': 0, 'x': 0, 'clipPath': 'inset(0% 0 0% 0)'}, t=fin)
        self.tw('set', f'#{wid}-w', {'x': 0, 'skewX': 0}, t=fin)
        self.tw('set', f'#{wid}-m', {'overflow': 'hidden'}, t=fin)
        self.tw('set', caja, {'x': 0}, t=fin)
        for i in (0, 3, 6):
            self.sonar('glitch', t + i * 0.04)

    def entrar_3d(self, selector, t, lado=1, hasta=None, profundidad=1.0):
        """A card that swings up out of depth, in perspective, and then floats."""
        self.tw('fromTo', selector,
                {'opacity': 0, 'rotationX': 58 * profundidad, 'rotationY': -26 * lado, 'y': 120, 'z': -320,
                 'transformPerspective': 1400, 'filter': 'blur(10px)'},
                {'opacity': 1, 'rotationX': 0, 'rotationY': 0, 'y': 0, 'z': 0, 'filter': 'blur(0px)',
                 'duration': 0.66, 'ease': 'back.out(1.25)'}, t=t)
        if hasta is not None and hasta - t > 1.6:
            vaivenes = max(1, int((hasta - t - 1.0) / 1.1))
            self.tw('to', selector, {'rotationY': 6 * lado, 'rotationX': -3, 'duration': 1.1, 'ease': 'sine.inOut',
                                     'yoyo': True, 'repeat': vaivenes - 1}, t=t + 0.66)

    def salir_3d(self, selector, t1, lado=1):
        self.tw('to', selector, {'opacity': 0, 'rotationX': -50, 'rotationY': 14 * lado, 'y': -80, 'z': -260,
                                 'filter': 'blur(12px)', 'duration': 0.28, 'ease': 'sale'}, t=t1 - 0.28)

    def marca_claro(self):
        return color_claro(self.marca)

    def golpe(self, t, fuerza=1.06, sacudida=0.0, sonido=True, vol=None):
        """A camera punch: it moves the recording (ffmpeg) and the HUD (HyperFrames) together."""
        self.golpes.append({'t': round(float(t), 3), 'fuerza': fuerza, 'sacudida': sacudida})
        self.tw('fromTo', '#flash', {'opacity': 0.28}, {'opacity': 0, 'duration': 0.32, 'immediateRender': False}, t=t)
        if sonido:
            self.sonar('golpe', t, vol)

    def lado_de(self, datos, defecto='derecha'):
        lado = datos.get('lado', defecto)
        if lado not in LADOS:
            self.error(f'{self.donde()}: "lado" vale {", ".join(LADOS)}.')
            return defecto
        return lado


# ---------------------------------------------------------------------------
# Graphic types
# ---------------------------------------------------------------------------

TIPOS = {}

PANTALLA_COMPLETA = {'pantalla', 'transicion', 'cinetica', 'malla'}
"""Types that cover the face on purpose (a full-screen moment). The face check
of animar_video.verificar counts them apart. A style built on this pipeline
that registers its own full-screen types adds them here."""

ESTILOS_EXTRA = []
"""Functions marca -> CSS of the types another module registers here (a style
built on this pipeline). animar_video.documento appends them to the
stylesheet; empty for editar-yt-mid."""


def tipo(nombre, resumen, campos):
    def registrar(funcion):
        TIPOS[nombre] = {'resumen': resumen, 'campos': campos, 'armar': funcion}
        return funcion
    return registrar


VELO_DOC = ('velo oscuro detrás para que se lea: true (default, llega hasta el 80 % del ancho), "corto" (se termina '
            'en el 45 %, para no oscurecer a la persona a cámara completa) o false.')


def clase_velo(e, d, lado):
    """'' for no veil, or the classes of the veil behind a block."""
    velo = d.get('velo', True)
    if velo is False:
        return ''
    if velo not in (True, 'corto'):
        e.error(f'{e.donde()}: "velo" vale true, "corto" o false.')
        return ''
    return f'velo-suave {lado}' + (' corto' if velo == 'corto' else '')


def _x_por_lado(lado, ancho):
    """Left edge, in design px, of a block of `ancho` on a side of the 1920 frame."""
    if lado == 'izquierda':
        return 110
    if lado == 'derecha':
        return DISENO[0] - 110 - ancho
    return (DISENO[0] - ancho) / 2


@tipo('texto', 'Tipografía cinética: palabras que suben de una máscara, cada una cuando se dice.', {
    'texto': 'obligatorio. Líneas separadas por "|"; *así* va en serif y en el color de acento.',
    'lado': 'izquierda, derecha o centro (default centro).',
    'tam': 'tamaño de la letra en px de diseño (default 112).',
    'arriba': 'altura del bloque en px de diseño (default: centrado).',
    'glitch': 'una palabra del texto que hace glitch al decirse.',
    'particulas': 'una palabra del texto que estalla en partículas.',
    'velo': VELO_DOC,
})
def armar_texto(e, g, t0, t1):
    d = g['datos']
    gid = g['id']
    lado = e.lado_de(d, 'centro')
    tam = d.get('tam', 112)
    cuerpo, ids, tiempos = e.cinetico(f'{gid}-w', d['texto'], g['desde'], t1, glitch=d.get('glitch'),
                                      burst=d.get('particulas'))
    alinear = {'izquierda': 'left', 'derecha': 'right', 'centro': 'center'}[lado]
    ancho = 1500 if lado == 'centro' else 1050
    x = _x_por_lado(lado, ancho)
    arriba = d.get('arriba')
    pos = f'top:{arriba}px;' if arriba is not None else 'top:50%;'
    if arriba is None:
        e.tw('set', f'#{gid}-k', {'yPercent': -50}, t=t0 - 0.02)
    velo = ''
    clase = clase_velo(e, d, lado)
    if clase:
        velo = f'<div class="{clase}" id="{gid}-v"></div>'
        e.tw('fromTo', f'#{gid}-v', {'opacity': 0}, {'opacity': 1, 'duration': 0.35, 'ease': 'entra'}, t=t0)
        e.tw('to', f'#{gid}-v', {'opacity': 0, 'duration': 0.3, 'ease': 'sale'}, t=t1 - 0.3)
    marca = (f'{velo}<div class="kin" id="{gid}-k" style="left:{x:.0f}px;width:{ancho}px;{pos}text-align:{alinear}">'
             f'<div class="ln" style="font-size:{tam}px">{cuerpo}</div></div>')
    for (wid, _w, es_glitch, es_burst), t in zip(ids, tiempos):
        if es_glitch:
            e.glitch(wid, f'#{gid}-k', t + ADELANTO + 0.18, semilla=len(e.graficos) + 3)
        if es_burst:
            e.tw('to', f'#{wid}', {'scale': 1.12, 'transformOrigin': '50% 60%', 'duration': 0.12,
                                   'ease': 'power3.out', 'yoyo': True, 'repeat': 1}, t=t + ADELANTO)
            g['estallidos'][f'{wid}-bu'] = e.estallido(f'{wid}-bu', t + ADELANTO, n=24, semilla=len(e.graficos) * 7)
            e.sonar('golpe', t + ADELANTO, 0.45)
    e.salir_palabras(ids, t1 - 0.3, tiempos)
    e.sonar('whoosh_corto', t0)
    e.captura(min(t1 - 0.4, tiempos[-1] + 0.6))
    return marca


@tipo('pantalla', 'Pantalla completa sobre el video desenfocado: una sola cosa grande, con logo opcional.', {
    'lineas': 'obligatorio. 1 a 3 líneas {"texto", "en"?, "tam"?, "estilo": "serif"?}. Cada palabra entra cuando se dice.',
    'logo': 'un logo de logos.svg que entra girando arriba del texto, a color.',
    'particulas': 'una palabra de las líneas que estalla.',
    'desenfoque': 'sigma del desenfoque del video en px del video (default 18).',
    'golpe': 'false para no golpear la cámara al entrar (default true).',
})
def armar_pantalla(e, g, t0, t1):
    d = g['datos']
    gid = g['id']
    filas, todos, ultimos = [], [], []
    for n, linea in enumerate(d['lineas']):
        linea = linea if isinstance(linea, dict) else {'texto': linea}
        cuerpo, ids, tiempos = e.cinetico(f'{gid}-l{n}', linea['texto'], linea.get('en', g['desde']), t1,
                                          burst=d.get('particulas'), letras=n == 0)
        clase = 'ln serif' if linea.get('estilo') == 'serif' else 'ln'
        filas.append(f'<div class="{clase}" style="font-size:{linea.get("tam", 150 if n == 0 else 120)}px">{cuerpo}</div>')
        todos += ids
        ultimos.append(tiempos[-1])
        for (wid, _w, _g2, es_burst), t in zip(ids, tiempos):
            if es_burst:
                g['estallidos'][f'{wid}-bu'] = e.estallido(f'{wid}-bu', t + ADELANTO, n=32, radio=(180, 420),
                                                          semilla=len(e.graficos) * 11)
                e.sonar('campana', t + ADELANTO)
    tile = ''
    if d.get('logo'):
        tile = (f'<div class="tile3d" id="{gid}-tile"><div class="tile-in" id="{gid}-ti">'
                f'<div class="cara">{e.logo(d["logo"])}</div></div></div>')
        e.tw('fromTo', f'#{gid}-ti', {'rotationY': -120, 'opacity': 0}, {'rotationY': 0, 'opacity': 1, 'duration': 0.75,
                                                                        'ease': 'back.out(1.6)'}, t=t0 + 0.08)
    marca = (f'<div class="imp-velo" id="{gid}-v"></div>'
             f'<div class="imp-col" id="{gid}-c">{tile}{"".join(filas)}</div>'
             f'<div class="brillo-full"><i class="brr" id="{gid}-brr"></i></div>')
    e.desenfoques.append({'desde': t0, 'hasta': t1, 'sigma': float(d.get('desenfoque', 18))})
    e.tw('fromTo', f'#{gid}-v', {'opacity': 0}, {'opacity': 1, 'duration': 0.3, 'ease': 'entra'}, t=t0)
    e.tw('fromTo', f'#{gid}-c', {'yPercent': -50, 'scale': 1.3, 'filter': 'blur(16px)', 'opacity': 0},
         {'yPercent': -50, 'scale': 1, 'filter': 'blur(0px)', 'opacity': 1, 'duration': 0.5, 'ease': 'entra'}, t=t0 + 0.05)
    primero = min(ultimos) if ultimos else t0
    e.tw('fromTo', f'#{gid}-brr', {'x': -700, 'opacity': 1},
         {'x': 2300, 'opacity': 1, 'duration': 0.9, 'ease': 'mueve', 'immediateRender': False}, t=primero + 0.35)
    if d.get('golpe', True):
        e.golpe(t0 + 0.12, 1.05, 0, sonido=False)
    e.sonar('whoosh', t0 - 0.12)
    e.tw('to', f'#{gid}-c', {'scale': 0.88, 'opacity': 0, 'filter': 'blur(14px)', 'duration': 0.26, 'ease': 'sale'},
         t=t1 - 0.28)
    e.tw('to', f'#{gid}-v', {'opacity': 0, 'duration': 0.3, 'ease': 'sale'}, t=t1 - 0.3)
    e.sonar('whoosh_corto', t1 - 0.28)
    e.captura(min(t1 - 0.4, max(ultimos) + 0.5))
    return marca


@tipo('tarjeta', 'Tarjeta de vidrio que sale en 3D, con una ficha que gira y texto que cambia por pasos.', {
    'pasos': 'obligatorio. 1 a 4 {"texto", "logo" o "icono", "chip"?, "en"?}. Cada paso gira la ficha.',
    'lado': 'izquierda, derecha o centro (default derecha).',
    'arriba': 'altura en px de diseño (default 380).',
})
def armar_tarjeta(e, g, t0, t1):
    d = g['datos']
    gid = g['id']
    lado = e.lado_de(d)
    sentido = -1 if lado == 'izquierda' else 1
    pasos = d['pasos']
    caras = {0: [], 1: []}
    textos, tiempos_paso, ids_paso = [], [], {}
    for j, p in enumerate(pasos):
        tj = e.t(p['en'], f'{e.donde()} -> pasos[{j + 1}]') if p.get('en') else None
        if tj is None:
            tj = t0 if j == 0 else tiempos_paso[-1] + 1.2
        else:
            tj = max(t0, tj - ADELANTO)
        tiempos_paso.append(tj)
        contenido = (f'<div class="paso logo" id="{gid}-s{j}">{e.logo(p["logo"])}</div>' if p.get('logo')
                     else f'<div class="paso" id="{gid}-s{j}">{e.icono(p.get("icono", "sparkles"))}</div>')
        caras[j % 2].append(contenido)
        fin_paso = t1
        if j + 1 < len(pasos) and pasos[j + 1].get('en'):
            siguiente = e.t(pasos[j + 1]['en'], f'{e.donde()} -> pasos[{j + 2}]')
            fin_paso = siguiente if siguiente is not None else t1
        chip = f'<div class="chip"><i></i>{html.escape(p["chip"])}</div>' if p.get('chip') else ''
        cuerpo, ids, tiempos = e.cinetico(f'{gid}-t{j}w', p['texto'], p.get('en', g['desde']), fin_paso)
        textos.append(f'<div class="t" id="{gid}-t{j}">{chip}<div class="big">{cuerpo}</div></div>')
        ids_paso[j] = ids
        if j:
            e.salir_palabras(ids_paso[j - 1], tj - 0.02)
            e.tw('to', f'#{gid}-t{j - 1}', {'opacity': 0, 'duration': 0.2}, t=tj + 0.05)
            e.tw('fromTo', f'#{gid}-t{j}', {'opacity': 0}, {'opacity': 1, 'duration': 0.01}, t=tj)
        e.captura(min(fin_paso - 0.3, max(tiempos[-1] + 0.5, tj + 0.6)))
    ancho = 900
    x = _x_por_lado(lado, ancho)
    marca = (f'<div class="tj" id="{gid}" style="left:{x:.0f}px;top:{d.get("arriba", 380)}px;width:{ancho}px">'
             f'<div class="brillo"><i class="brr" id="{gid}-brr"></i></div>'
             f'<div class="tile" id="{gid}-tile"><div class="tile-in" id="{gid}-ti">'
             f'<div class="cara f0">{"".join(caras[0])}</div><div class="cara f1">{"".join(caras[1])}</div>'
             f'</div></div><div class="txs">{"".join(textos)}</div></div>')
    e.entrar_3d(f'#{gid}', t0, sentido, t1)
    e.tw('set', f'#{gid}-s0', {'display': 'block'}, t=t0 - 0.01)
    e.tw('fromTo', f'#{gid}-ti', {'rotationY': -100}, {'rotationY': 0, 'duration': 0.6, 'ease': 'back.out(1.5)'}, t=t0 + 0.05)
    if not pasos[0].get('logo'):
        e.dibujar(f'#{gid}-s0', t0 + 0.18)
    e.tw('fromTo', f'#{gid}-brr', {'x': -500, 'opacity': 1},
         {'x': 1300, 'opacity': 1, 'duration': 0.8, 'ease': 'mueve', 'immediateRender': False}, t=t0 + 0.35)
    e.sonar('whoosh_corto', t0 - 0.04)
    e.sonar('pop', t0 + 0.1)
    for j in range(1, len(pasos)):
        tj = tiempos_paso[j]
        e.tw('set', f'#{gid}-s{j}', {'display': 'block'}, t=tj - 0.01)
        if j >= 2:
            e.tw('set', f'#{gid}-s{j - 2}', {'display': 'none'}, t=tj - 0.01)
        e.tw('to', f'#{gid}-ti', {'rotationY': 180 * j, 'duration': 0.55, 'ease': 'mueve'}, t=tj)
        e.tw('to', f'#{gid}-tile', {'scale': 1.12, 'duration': 0.27, 'yoyo': True, 'repeat': 1, 'ease': 'sine.inOut'}, t=tj)
        if not pasos[j].get('logo'):
            e.dibujar(f'#{gid}-s{j}', tj + 0.2)
        e.sonar('switch', tj)
    e.salir_3d(f'#{gid}', t1, sentido)
    return marca


@tipo('versus', 'Dos tarjetas que entran girando en 3D, una de cada lado, con filas que aparecen al decirse.', {
    'a': 'obligatorio. {"titulo", "filas": [{"texto", "en"?}], "tono": "coral" (default) o "acento", "logo"?}. Entra con "desde".',
    'b': 'obligatorio. Igual que "a", con "en" (cuándo entra) y "tono" "acento" por default.',
    'lado': 'centro (default, todo el ancho), derecha o izquierda (las dos tarjetas en dos tercios del cuadro).',
})
def armar_versus(e, g, t0, t1):
    d = g['datos']
    gid = g['id']
    piezas = []
    tiempos_b = None
    for clave, sentido in (('a', -1), ('b', 1)):
        lado = d[clave]
        if clave == 'a':
            tl = t0
        else:
            tl = e.t(lado.get('en'), f'{e.donde()} -> b -> en') if lado.get('en') else t0 + 1.0
            tl = (t0 + 1.0) if tl is None else tl - ADELANTO
            tiempos_b = tl
        tono = lado.get('tono', 'coral' if clave == 'a' else 'acento')
        filas = []
        ultimo = tl
        for n, fila in enumerate(lado.get('filas') or []):
            fila = fila if isinstance(fila, dict) else {'texto': fila}
            tf = e.t(fila['en'], f'{e.donde()} -> {clave} -> filas[{n + 1}]') if fila.get('en') else None
            tf = (ultimo + 0.45) if tf is None else max(tf - ADELANTO, tl + 0.35)
            ultimo = tf
            fid = f'{gid}-{clave}f{n}'
            filas.append(f'<div class="fila" id="{fid}"><i class="vineta"></i><span>{e.acento(fila["texto"])}</span></div>')
            e.tw('fromTo', f'#{fid}', {'opacity': 0, 'x': -40 * sentido * -1, 'clipPath': 'inset(0% 100% 0% 0%)'},
                 {'opacity': 1, 'x': 0, 'clipPath': 'inset(0% 0% 0% 0%)', 'duration': 0.45, 'ease': 'entra'}, t=tf)
            e.sonar('pop', tf, 0.35)
        logo = f'<div class="vs-logo">{e.logo(lado["logo"])}</div>' if lado.get('logo') else ''
        piezas.append(f'<div class="vs-card {tono} {clave}" id="{gid}-{clave}">{logo}'
                      f'<div class="vs-tit">{e.acento(lado["titulo"])}</div><div class="vs-filas">{"".join(filas)}</div></div>')
        e.tw('fromTo', f'#{gid}-{clave}',
             {'opacity': 0, 'rotationY': 75 * sentido, 'x': 260 * sentido, 'z': -380, 'transformPerspective': 1600,
              'filter': 'blur(12px)'},
             {'opacity': 1, 'rotationY': 8 * sentido * -1, 'x': 0, 'z': 0, 'filter': 'blur(0px)', 'duration': 0.7,
              'ease': 'back.out(1.3)'}, t=tl)
        e.sonar('whoosh_corto', tl - 0.04)
        e.captura(min(t1 - 0.4, ultimo + 0.6))
    lado = e.lado_de(d, 'centro')
    marca = (f'<div class="vs {lado}" id="{gid}">{piezas[0]}<div class="vs-badge" id="{gid}-vs">vs</div>{piezas[1]}</div>')
    e.tw('fromTo', f'#{gid}-vs', {'opacity': 0, 'scale': 0.6, 'rotation': -25},
         {'opacity': 1, 'scale': 1, 'rotation': 0, 'duration': 0.45, 'ease': 'back.out(2.2)'}, t=tiempos_b - 0.1)
    e.tw('to', f'#{gid}-a', {'filter': 'brightness(0.5) saturate(0.5)', 'scale': 0.95, 'duration': 0.5, 'ease': 'mueve'},
         t=tiempos_b + 0.2)
    e.tw('to', f'#{gid}', {'opacity': 0, 'y': -60, 'filter': 'blur(12px)', 'duration': 0.28, 'ease': 'sale'}, t=t1 - 0.28)
    return marca


@tipo('contador', 'Un número que sube hasta su valor justo cuando se dice y estalla en partículas, con golpe de cámara.', {
    'valor': 'obligatorio. El número que se dice.',
    'en': 'la palabra donde el número llega a su valor (default: un segundo después de "desde").',
    'desde_valor': 'de dónde arranca la cuenta (default 0).',
    'prefijo': 'texto antes del número ("$").', 'sufijo': 'texto después ("%").',
    'etiqueta': 'chip arriba del número.', 'bajada': 'línea debajo del número.',
    'lado': 'izquierda, derecha o centro (default centro).',
    'golpe': 'false para no golpear la cámara al estallar (default true).',
    'velo': VELO_DOC,
})
def armar_contador(e, g, t0, t1):
    d = g['datos']
    gid = g['id']
    lado = e.lado_de(d, 'centro')
    valor = d['valor']
    if not isinstance(valor, (int, float)) or isinstance(valor, bool):
        e.error(f'{e.donde()}: "valor" tiene que ser un número.')
        return ''
    inicio = float(d.get('desde_valor', 0))
    llega = e.t(d['en'], f'{e.donde()} -> en') if d.get('en') else None
    llega = (t0 + 1.0) if llega is None else llega
    arranca = t0 + 0.2
    if llega - arranca < 0.3:
        arranca = max(t0, llega - 0.3)
    decimales = 0 if float(valor).is_integer() else len(str(valor).split('.')[1])
    pasos = max(8, int((llega - arranca) * 30))
    valores = []
    for i in range(pasos + 1):
        x = i / pasos
        v = inicio + (valor - inicio) * (1 - (1 - x) ** 3)
        texto = f'{v:.{decimales}f}'
        if not valores or valores[-1][1] != texto:
            valores.append((arranca + (llega - arranca) * x, texto))
    prefijo = html.escape(str(d.get('prefijo', '')))
    sufijo = html.escape(str(d.get('sufijo', '')))
    cifras = ''.join(f'<span class="nm" id="{gid}-n{i}">{texto}</span>' for i, (_t, texto) in enumerate(valores))
    for i, (ti, _texto) in enumerate(valores):
        e.tw('set', f'#{gid}-n{i}', {'display': 'inline'}, t=ti)
        if i + 1 < len(valores):
            e.tw('set', f'#{gid}-n{i}', {'display': 'none'}, t=valores[i + 1][0])
        if i % 3 == 0 and i + 1 < len(valores):
            e.sonar('click', ti, 0.25)
    chip = f'<div class="chip" id="{gid}-chip"><i></i>{html.escape(d["etiqueta"])}</div>' if d.get('etiqueta') else ''
    bajada = f'<div class="cnt-baj" id="{gid}-b">{e.acento(d["bajada"])}</div>' if d.get('bajada') else ''
    ancho = 1100 if lado == 'centro' else 820
    x = _x_por_lado(lado, ancho)
    marca = (f'<div class="{clase_velo(e, d, lado) or "velo-suave sin"}" id="{gid}-v"></div>'
             f'<div class="cnt" id="{gid}" style="left:{x:.0f}px;width:{ancho}px">{chip}'
             f'<div class="cnt-num" id="{gid}-num"><span class="burst" id="{gid}-bu"></span>{prefijo}{cifras}'
             f'<span class="suf">{sufijo}</span></div>{bajada}</div>')
    e.tw('fromTo', f'#{gid}-v', {'opacity': 0}, {'opacity': 1, 'duration': 0.35, 'ease': 'entra'}, t=t0)
    e.tw('fromTo', f'#{gid}', {'opacity': 0, 'y': 50, 'scale': 0.9, 'filter': 'blur(10px)'},
         {'opacity': 1, 'y': 0, 'scale': 1, 'filter': 'blur(0px)', 'duration': 0.5, 'ease': 'entra'}, t=t0)
    if chip:
        e.tw('fromTo', f'#{gid}-chip', {'opacity': 0, 'x': -30}, {'opacity': 1, 'x': 0, 'duration': 0.4, 'ease': 'entra'}, t=t0 + 0.1)
    e.tw('fromTo', f'#{gid}-num', {'scale': 1.22}, {'scale': 1, 'duration': 0.5, 'ease': 'back.out(2)', 'immediateRender': False},
         t=llega)
    # GSAP cannot tween a CSS variable: the two shadows take the brand's colours resolved in Python.
    e.tw('fromTo', f'#{gid}-num', {'textShadow': f'0 0 90px {e.marca.rgba("text", 0.9)}'},
         {'textShadow': f'0 0 40px {e.marca.rgba("accent", 0.45)}', 'duration': 0.6, 'immediateRender': False}, t=llega)
    g['estallidos'][f'{gid}-bu'] = e.estallido(f'{gid}-bu', llega, n=36, radio=(220, 520), semilla=len(e.graficos) * 13)
    if bajada:
        tb = e.t(d['bajada_en'], f'{e.donde()} -> bajada_en') if d.get('bajada_en') else None
        tb = llega + 0.35 if tb is None else tb
        e.tw('fromTo', f'#{gid}-b', {'opacity': 0, 'y': 24, 'clipPath': 'inset(0% 0% 100% 0%)'},
             {'opacity': 1, 'y': 0, 'clipPath': 'inset(0% 0% 0% 0%)', 'duration': 0.45, 'ease': 'entra'}, t=tb)
    if d.get('golpe', True):
        e.golpe(llega, 1.07, 10, sonido=True)
    e.sonar('campana', llega + 0.02, 0.28)
    e.sonar('whoosh_corto', t0)
    e.tw('to', f'#{gid}', {'opacity': 0, 'y': -50, 'filter': 'blur(12px)', 'duration': 0.26, 'ease': 'sale'}, t=t1 - 0.28)
    e.tw('to', f'#{gid}-v', {'opacity': 0, 'duration': 0.3, 'ease': 'sale'}, t=t1 - 0.3)
    e.captura(llega + 0.12)
    e.captura(min(t1 - 0.4, llega + 0.9))
    return marca


@tipo('recorrido', 'Un recorrido de pasos que se arma: cada nodo entra cuando se nombra y la línea lo une con el anterior.', {
    'pasos': 'obligatorio. 2 a 6 {"texto", "en"?, "icono"?}.',
    'etiqueta': 'chip arriba del recorrido.',
    'arriba': 'altura de la fila en px de diseño (default 700).',
})
def armar_recorrido(e, g, t0, t1):
    d = g['datos']
    gid = g['id']
    pasos = d['pasos']
    n = len(pasos)
    ancho_total = min(1700, 300 * n)
    x0 = (DISENO[0] - ancho_total) / 2
    paso_x = ancho_total / n
    arriba = d.get('arriba', 700)
    nodos, lineas = [], []
    previo = t0
    tiempos = []
    for j, p in enumerate(pasos):
        tj = e.t(p['en'], f'{e.donde()} -> pasos[{j + 1}]') if p.get('en') else None
        tj = (previo + 0.6 if j else t0 + 0.1) if tj is None else max(tj - ADELANTO, previo + 0.15)
        tiempos.append(tj)
        previo = tj
        cx = x0 + paso_x * (j + 0.5)
        interior = e.icono(p['icono']) if p.get('icono') else f'<b>{j + 1:02d}</b>'
        nodos.append(f'<div class="nodo" id="{gid}-n{j}" style="left:{cx - 70:.0f}px;top:{arriba - 70}px">'
                     f'<div class="nodo-c">{interior}</div><div class="nodo-t">{e.acento(p["texto"])}</div></div>')
        e.tw('fromTo', f'#{gid}-n{j}', {'opacity': 0, 'scale': 0.6, 'y': 30},
             {'opacity': 1, 'scale': 1, 'y': 0, 'duration': 0.5, 'ease': 'back.out(2)'}, t=tj)
        if p.get('icono'):
            e.dibujar(f'#{gid}-n{j}', tj + 0.12, 0.4)
        e.sonar('pop', tj, 0.45)
        if j:
            cx_prev = x0 + paso_x * (j - 0.5)
            lid = f'{gid}-l{j}'
            lineas.append(f'<i class="riel" id="{lid}" style="left:{cx_prev + 76:.0f}px;top:{arriba - 3}px;'
                          f'width:{paso_x - 152:.0f}px"></i>'
                          f'<i class="pulso" id="{lid}-p" style="left:{cx_prev + 76:.0f}px;top:{arriba - 9}px"></i>')
            e.tw('fromTo', f'#{lid}', {'scaleX': 0}, {'scaleX': 1, 'duration': 0.42, 'ease': 'mueve'}, t=tj - 0.3)
            e.tw('fromTo', f'#{lid}-p', {'x': 0, 'opacity': 1}, {'x': paso_x - 152, 'opacity': 0, 'duration': 0.42,
                                                                  'ease': 'mueve'}, t=tj - 0.3)
            e.tw('to', f'#{gid}-n{j - 1} .nodo-c', {'boxShadow': '0 0 0 rgba(0,0,0,0)', 'opacity': 0.75,
                                                    'duration': 0.4}, t=tj)
    chip = ''
    if d.get('etiqueta'):
        chip = f'<div class="chip rec-chip" id="{gid}-chip" style="top:{arriba - 230}px"><i></i>{html.escape(d["etiqueta"])}</div>'
        e.tw('fromTo', f'#{gid}-chip', {'opacity': 0, 'y': 20}, {'opacity': 1, 'y': 0, 'duration': 0.4, 'ease': 'entra'}, t=t0)
    marca = (f'<div class="banda" id="{gid}-banda" style="top:{arriba - 260}px"></div>'
             f'<div class="rec" id="{gid}">{chip}{"".join(lineas)}{"".join(nodos)}</div>')
    e.tw('fromTo', f'#{gid}-banda', {'opacity': 0}, {'opacity': 1, 'duration': 0.4, 'ease': 'entra'}, t=t0)
    e.tw('to', f'#{gid}, #{gid}-banda', {'opacity': 0, 'y': -30, 'duration': 0.28, 'ease': 'sale'}, t=t1 - 0.3)
    e.captura(min(t1 - 0.4, tiempos[-1] + 0.7))
    return marca


@tipo('barras', 'Barras de comparación que crecen hasta su valor, con la cifra contando.', {
    'barras': 'obligatorio. 2 a 4 {"texto", "valor", "cifra"? (lo que se lee, default el valor), "en"?, "tono"?}.',
    'titulo': 'línea arriba de las barras.',
    'lado': 'izquierda, derecha o centro (default derecha).',
})
def armar_barras(e, g, t0, t1):
    d = g['datos']
    gid = g['id']
    lado = e.lado_de(d)
    barras = d['barras']
    maximo = max(float(b['valor']) for b in barras) or 1.0
    ancho = 860
    x = _x_por_lado(lado, ancho)
    filas = []
    previo = t0
    for j, b in enumerate(barras):
        tb = e.t(b['en'], f'{e.donde()} -> barras[{j + 1}]') if b.get('en') else None
        tb = (previo + 0.5 if j else t0 + 0.2) if tb is None else max(tb - ADELANTO, previo + 0.2)
        previo = tb
        proporcion = float(b['valor']) / maximo
        tono = b.get('tono', 'acento' if j == len(barras) - 1 else 'tenue')
        cifra = html.escape(str(b.get('cifra', b['valor'])))
        bid = f'{gid}-b{j}'
        filas.append(f'<div class="barra-fila"><div class="barra-t">{e.acento(b["texto"])}</div>'
                     f'<div class="barra-riel"><i class="barra {tono}" id="{bid}" style="width:{proporcion * 100:.1f}%"></i>'
                     f'<span class="barra-cifra" id="{bid}-c">{cifra}</span></div></div>')
        e.tw('fromTo', f'#{bid}', {'clipPath': 'inset(0% 100% 0% 0%)'},
             {'clipPath': 'inset(0% 0% 0% 0%)', 'duration': 0.8, 'ease': 'mueve'}, t=tb)
        e.tw('fromTo', f'#{bid}-c', {'opacity': 0, 'x': -20}, {'opacity': 1, 'x': 0, 'duration': 0.35, 'ease': 'entra'},
             t=tb + 0.55)
        e.sonar('switch', tb, 0.4)
    titulo = f'<div class="barras-tit">{e.acento(d["titulo"])}</div>' if d.get('titulo') else ''
    marca = (f'<div class="panel-v" id="{gid}" style="left:{x:.0f}px;top:330px;width:{ancho}px">{titulo}'
             f'{"".join(filas)}</div>')
    e.entrar_3d(f'#{gid}', t0, -1 if lado == 'izquierda' else 1, t1, 0.6)
    e.sonar('whoosh_corto', t0)
    e.salir_3d(f'#{gid}', t1)
    e.captura(min(t1 - 0.4, previo + 1.0))
    return marca


@tipo('lista', 'Una lista que entra de a un ítem, cada uno cuando se dice; el anterior se apaga.', {
    'items': 'obligatorio. 1 a 5 {"texto", "en"?}.',
    'titulo': 'línea arriba de la lista.',
    'lado': 'izquierda, derecha o centro (default izquierda).',
    'velo': VELO_DOC,
})
def armar_lista(e, g, t0, t1):
    d = g['datos']
    gid = g['id']
    lado = e.lado_de(d, 'izquierda')
    ancho = 900
    x = _x_por_lado(lado, ancho)
    items = []
    previo = t0
    ultimo = t0
    for j, it in enumerate(d['items']):
        it = it if isinstance(it, dict) else {'texto': it}
        ti = e.t(it['en'], f'{e.donde()} -> items[{j + 1}]') if it.get('en') else None
        ti = (previo + 0.5 if j else t0 + 0.15) if ti is None else max(ti - ADELANTO, previo + 0.2)
        iid = f'{gid}-i{j}'
        items.append(f'<div class="crece" id="{iid}-w"><div class="item" id="{iid}"><span class="n">{j + 1}</span>'
                     f'<span class="it-t">{e.acento(it["texto"])}</span></div></div>')
        if j:
            e.tw('set', f'#{iid}-w', {'height': 0}, t=t0 - 0.05)
            e.tw('to', f'#{iid}-w', {'height': 'auto', 'duration': 0.3, 'ease': 'mueve'}, t=ti - 0.05)
            e.tw('to', f'#{gid}-i{j - 1}', {'opacity': 0.45, 'duration': 0.35, 'ease': 'mueve'}, t=ti)
        e.tw('fromTo', f'#{iid}', {'opacity': 0, 'x': -70, 'clipPath': 'inset(0% 100% 0% 0%)'},
             {'opacity': 1, 'x': 0, 'clipPath': 'inset(0% 0% 0% 0%)', 'duration': 0.5, 'ease': 'entra'}, t=ti)
        e.tw('fromTo', f'#{iid} .n', {'scale': 0.6, 'rotation': -30}, {'scale': 1, 'rotation': 0, 'duration': 0.45,
                                                                        'ease': 'back.out(2.5)'}, t=ti + 0.05)
        e.sonar('pop', ti, 0.45)
        previo = ti
        ultimo = ti
    titulo = f'<div class="lista-tit" id="{gid}-tit">{e.acento(d["titulo"])}</div>' if d.get('titulo') else ''
    marca = (f'<div class="{clase_velo(e, d, lado) or "velo-suave sin"}" id="{gid}-v"></div>'
             f'<div class="lista" id="{gid}" style="left:{x:.0f}px;width:{ancho}px">{titulo}{"".join(items)}</div>')
    e.tw('set', f'#{gid}', {'yPercent': -50}, t=t0 - 0.02)
    e.tw('fromTo', f'#{gid}-v', {'opacity': 0}, {'opacity': 1, 'duration': 0.35, 'ease': 'entra'}, t=t0)
    if titulo:
        e.tw('fromTo', f'#{gid}-tit', {'opacity': 0, 'y': 30, 'clipPath': 'inset(0% 0% 100% 0%)'},
             {'opacity': 1, 'y': 0, 'clipPath': 'inset(0% 0% 0% 0%)', 'duration': 0.45, 'ease': 'entra'}, t=t0)
    e.tw('to', f'#{gid}', {'opacity': 0, 'x': -60, 'filter': 'blur(10px)', 'duration': 0.26, 'ease': 'sale'}, t=t1 - 0.28)
    e.tw('to', f'#{gid}-v', {'opacity': 0, 'duration': 0.3, 'ease': 'sale'}, t=t1 - 0.3)
    e.captura(min(t1 - 0.4, ultimo + 0.7))
    return marca


@tipo('captura', 'Una captura de una página fuente que entra en 3D y marca una zona con un recuadro que se dibuja.', {
    'imagen': 'obligatorio. Ruta de la imagen (relativa a la raíz del repositorio o a la carpeta de trabajo).',
    'zona': '{"x", "y", "ancho", "alto"} en px de la imagen: lo que se marca.',
    'marcar': 'la palabra en la que se marca la zona (default: un segundo después de entrar).',
    'pie': 'línea debajo de la captura (de dónde sale).',
    'lado': 'izquierda, derecha o centro (default derecha).',
    'ancho': 'ancho de la captura en px de diseño (default 980).',
})
def armar_captura(e, g, t0, t1):
    d = g['datos']
    gid = g['id']
    lado = e.lado_de(d)
    recurso = e.recursos.get(gid)
    if not recurso:
        e.error(f'{e.donde()}: no encontré la imagen "{d["imagen"]}".')
        return ''
    ancho = d.get('ancho', 980)
    escala = ancho / recurso['ancho']
    alto = recurso['alto'] * escala
    x = _x_por_lado(lado, ancho)
    arriba = max(120, (DISENO[1] - alto - 60) / 2)
    marca_zona = ''
    tm = None
    if d.get('zona'):
        z = d['zona']
        zx, zy, zw, zh = (z['x'] * escala, z['y'] * escala, z['ancho'] * escala, z['alto'] * escala)
        tm = e.t(d['marcar'], f'{e.donde()} -> marcar') if d.get('marcar') else None
        tm = t0 + 1.0 if tm is None else tm - ADELANTO
        marca_zona = (f'<div class="foco" id="{gid}-f" style="left:{zx:.0f}px;top:{zy:.0f}px;width:{zw:.0f}px;height:{zh:.0f}px"></div>'
                      f'<svg class="recuadro" id="{gid}-r" style="left:{zx - 10:.0f}px;top:{zy - 10:.0f}px" '
                      f'width="{zw + 20:.0f}" height="{zh + 20:.0f}" viewBox="0 0 {zw + 20:.0f} {zh + 20:.0f}">'
                      f'<rect class="dib" pathLength="1" x="4" y="4" width="{zw + 12:.0f}" height="{zh + 12:.0f}" rx="12"/></svg>')
        e.tw('fromTo', f'#{gid}-f', {'opacity': 0}, {'opacity': 1, 'duration': 0.4, 'ease': 'mueve'}, t=tm)
        e.dibujar(f'#{gid}-r', tm, 0.55)
        e.sonar('click', tm, 0.55)
    pie = f'<div class="cap-pie">{e.acento(d["pie"])}</div>' if d.get('pie') else ''
    marca = (f'<div class="cap" id="{gid}" style="left:{x:.0f}px;top:{arriba:.0f}px;width:{ancho}px">'
             f'<div class="cap-barra"><b></b><b></b><b></b></div>'
             f'<div class="cap-img" style="height:{alto:.0f}px"><img src="{recurso["src"]}" alt="">{marca_zona}</div>{pie}</div>')
    sentido = -1 if lado == 'izquierda' else 1
    e.tw('fromTo', f'#{gid}', {'opacity': 0, 'rotationY': -38 * sentido, 'rotationX': 14, 'z': -400, 'x': 200 * sentido,
                               'transformPerspective': 1800, 'filter': 'blur(10px)'},
         {'opacity': 1, 'rotationY': -9 * sentido, 'rotationX': 3, 'z': 0, 'x': 0, 'filter': 'blur(0px)',
          'duration': 0.75, 'ease': 'entra'}, t=t0)
    if tm is not None:
        e.tw('to', f'#{gid}', {'rotationY': 0, 'rotationX': 0, 'scale': 1.04, 'duration': 0.7, 'ease': 'mueve'}, t=tm - 0.1)
    e.sonar('whoosh_corto', t0 - 0.04)
    e.tw('to', f'#{gid}', {'opacity': 0, 'rotationY': 30 * sentido, 'x': 160 * sentido, 'filter': 'blur(12px)',
                           'duration': 0.3, 'ease': 'sale'}, t=t1 - 0.3)
    e.captura(min(t1 - 0.4, (tm or t0) + 0.9))
    return marca


@tipo('inserto', 'Un clip vertical dentro de un celular que entra girando desde un costado.', {
    'video': 'obligatorio. Ruta del clip (relativa a la raíz del repositorio o a la carpeta de trabajo).',
    'inicio': 'segundo del clip desde el que se reproduce (default 0).',
    'lado': 'izquierda o derecha (default derecha); centro, con "fondo": "malla", para mostrar un resultado.',
    'tam': 'escala del celular (default 1; 1,2 llena el alto del cuadro).',
    'reproducir': 'la palabra en la que el clip arranca desde "inicio" (default: cuando entra el celular). '
                  'Para un clip cuyo audio está en el video: se ancla al instante en que arranca ese audio.',
    'etiqueta': 'chip arriba del celular.',
    'fondo': '"malla" para poner el celular sobre un gradient mesh de la marca a pantalla completa.',
})
def armar_inserto(e, g, t0, t1):
    d = g['datos']
    gid = g['id']
    lado = e.lado_de(d)
    recurso = e.recursos.get(gid)
    if not recurso:
        e.error(f'{e.donde()}: no encontré el clip "{d["video"]}".')
        return ''
    if lado == 'centro' and d.get('fondo') != 'malla':
        e.error(f'{e.donde()}: el celular va al centro solo con "fondo": "malla"; sin ella tapa a la persona.')
        lado = 'derecha'
    tam = float(d.get('tam', 1))
    if not 0.6 <= tam <= 1.25:
        e.error(f'{e.donde()}: "tam" va de 0,6 a 1,25.')
        tam = 1.0
    ancho = round(400 * tam)
    alto = round(ancho * 16 / 9)
    x = _x_por_lado(lado, ancho + 40)
    arriba = (DISENO[1] - alto - 40) / 2
    chip = f'<div class="chip tel-chip" id="{gid}-chip"><i></i>{html.escape(d["etiqueta"])}</div>' if d.get('etiqueta') else ''
    arranque = t0
    if d.get('reproducir') is not None:
        arranque = e.t(d['reproducir'], f'{e.donde()} -> reproducir')
        if arranque is None or not t0 <= arranque < t1:
            e.error(f'{e.donde()}: "reproducir" tiene que caer mientras el celular está en pantalla '
                    f'({t0:.2f} a {t1:.2f} s).')
            arranque = t0
    g['video'] = {'id': f'{gid}-clip', 'src': recurso['src'], 'inicio': float(d.get('inicio', 0)), 'desde': arranque,
                  'hasta': t1}
    fondo = ''
    if d.get('fondo') == 'malla':
        import escenas  # noqa: PLC0415  (escenas imports this module)
        fondo = escenas.malla_html(e, f'{gid}-m', t0, t1)
    marca = (fondo + f'<div class="tel" id="{gid}" style="left:{x:.0f}px;top:{arriba:.0f}px;width:{ancho + 40}px;height:{alto + 40}px">'
             f'{chip}<div class="tel-pantalla">@@VIDEO:{gid}@@</div><i class="tel-isla"></i></div>')
    sentido = -1 if lado == 'izquierda' else 1
    e.tw('fromTo', f'#{gid}', {'opacity': 0, 'rotationY': 70 * sentido, 'rotationZ': 8 * sentido, 'x': 420 * sentido,
                               'z': -300, 'transformPerspective': 1600},
         {'opacity': 1, 'rotationY': -10 * sentido, 'rotationZ': 2 * sentido, 'x': 0, 'z': 0, 'duration': 0.8,
          'ease': 'back.out(1.2)'}, t=t0)
    if t1 - t0 > 2.2:
        vaivenes = max(1, int((t1 - t0 - 1.4) / 1.2))
        e.tw('to', f'#{gid}', {'rotationY': -4 * sentido, 'y': -14, 'duration': 1.2, 'ease': 'sine.inOut',
                               'yoyo': True, 'repeat': vaivenes - 1}, t=t0 + 0.8)
    if chip:
        e.tw('fromTo', f'#{gid}-chip', {'opacity': 0, 'y': 20}, {'opacity': 1, 'y': 0, 'duration': 0.4, 'ease': 'entra'}, t=t0 + 0.4)
    e.sonar('whoosh', t0 - 0.1)
    e.tw('to', f'#{gid}', {'opacity': 0, 'rotationY': 60 * sentido, 'x': 380 * sentido, 'duration': 0.32, 'ease': 'sale'},
         t=t1 - 0.32)
    e.sonar('whoosh_corto', t1 - 0.32)
    e.captura(t0 + 1.2)
    e.captura(min(t1 - 0.4, t0 + (t1 - t0) * 0.7))
    return marca


@tipo('trazo', 'Un trazo a mano alzada sobre la pantalla grabada: círculo, subrayado, flecha o recuadro. Sigue a la cámara.', {
    'forma': 'circulo, subrayado, flecha o recuadro (default circulo).',
    'zona': 'obligatorio. {"x", "y", "ancho", "alto"} en px del video: lo que se marca.',
    'color': 'acento o coral (default acento).',
    'en': 'la palabra en la que se dibuja (default "desde").',
})
def armar_trazo(e, g, t0, t1):
    d = g['datos']
    gid = g['id']
    z = d['zona']
    forma = d.get('forma', 'circulo')
    if forma not in ('circulo', 'subrayado', 'flecha', 'recuadro'):
        e.error(f'{e.donde()}: "forma" vale circulo, subrayado, flecha o recuadro.')
        return ''
    color = 'var(--danger)' if d.get('color') == 'coral' else 'var(--accent)'
    rnd = random.Random(len(e.graficos) * 17 + 5)
    x, y, w, h = float(z['x']), float(z['y']), float(z['ancho']), float(z['alto'])
    m = max(w, h) * 0.18 + 30
    caja = (x - m, y - m, w + 2 * m, h + 2 * m)
    ox, oy = caja[0], caja[1]
    grosor = 9 * (e.W / 2560) if not d.get('grosor') else d['grosor']
    puntos = []
    if forma == 'circulo':
        cx, cy, rx, ry = x + w / 2 - ox, y + h / 2 - oy, w / 2 + m * 0.6, h / 2 + m * 0.6
        vueltas = 1.12
        for i in range(73):
            a = -math.pi * 0.6 + 2 * math.pi * vueltas * i / 72
            ruido = 1 + 0.035 * math.sin(3 * a + rnd.uniform(0, 0.3)) + 0.02 * (i / 72)
            puntos.append((cx + rx * ruido * math.cos(a), cy + ry * ruido * math.sin(a)))
    elif forma == 'subrayado':
        base = y + h + m * 0.35 - oy
        for i in range(25):
            u = i / 24
            puntos.append((x - ox + w * u * 1.02, base + math.sin(u * math.pi * 2.3) * 6 + u * 4))
    elif forma == 'recuadro':
        x0, y0, x1, y1 = x - ox - m * 0.4, y - oy - m * 0.4, x + w - ox + m * 0.4, y + h - oy + m * 0.4
        esquinas = [(x0, y0 + 4), (x1 + 3, y0 - 2), (x1 - 2, y1 + 3), (x0 + 3, y1 - 2), (x0 - 2, y0 + 10)]
        puntos = esquinas
    else:
        fin = (x - ox - 14, y + h / 2 - oy)
        inicio = (fin[0] - m * 1.6, fin[1] + m * 1.1)
        control = (fin[0] - m * 1.3, fin[1] - m * 0.4)
        for i in range(25):
            u = i / 24
            puntos.append(((1 - u) ** 2 * inicio[0] + 2 * (1 - u) * u * control[0] + u ** 2 * fin[0],
                           (1 - u) ** 2 * inicio[1] + 2 * (1 - u) * u * control[1] + u ** 2 * fin[1]))
    camino = 'M' + ' L'.join(f'{px:.1f},{py:.1f}' for px, py in puntos)
    extra = ''
    if forma == 'flecha':
        fx, fy = puntos[-1]
        ax, ay = puntos[-4]
        ang = math.atan2(fy - ay, fx - ax)
        largo = 34 * (e.W / 2560)
        p1 = (fx - largo * math.cos(ang - 0.5), fy - largo * math.sin(ang - 0.5))
        p2 = (fx - largo * math.cos(ang + 0.5), fy - largo * math.sin(ang + 0.5))
        extra = f'<path class="dib" pathLength="1" d="M{p1[0]:.1f},{p1[1]:.1f} L{fx:.1f},{fy:.1f} L{p2[0]:.1f},{p2[1]:.1f}"/>'
    tdib = e.t(d['en'], f'{e.donde()} -> en') if d.get('en') else None
    tdib = t0 + 0.05 if tdib is None else tdib - ADELANTO
    marca = (f'<svg class="trazo" id="{gid}" style="left:{ox:.0f}px;top:{oy:.0f}px;stroke:{color}" width="{caja[2]:.0f}" '
             f'height="{caja[3]:.0f}" viewBox="0 0 {caja[2]:.0f} {caja[3]:.0f}" fill="none" '
             f'stroke-width="{grosor:.1f}" stroke-linecap="round" stroke-linejoin="round">'
             f'<path class="dib" pathLength="1" d="{camino}"/>{extra}</svg>')
    g['anclado'] = True
    e.tw('set', f'#{gid}', {'opacity': 1}, t=t0)
    e.dibujar(f'#{gid}', tdib, 0.55 if forma != 'subrayado' else 0.4)
    e.sonar('whoosh_corto', tdib, 0.3)
    e.tw('to', f'#{gid}', {'opacity': 0, 'duration': 0.3, 'ease': 'sale'}, t=t1 - 0.3)
    e.captura(min(t1 - 0.4, tdib + 0.8))
    return marca


@tipo('logos', 'Logos de marca, a color, que entran girando en 3D de a uno cuando se nombran.', {
    'logos': 'obligatorio. 1 a 5 {"logo", "en"?} con logos de logos.svg (nunca se recolorean), o {"nombre", "en"?} para una herramienta sin logo, que va con su nombre.',
    'texto': 'línea debajo de los logos.',
    'lado': 'izquierda, derecha o centro (default centro).',
    'arriba': 'altura en px de diseño (default 380).',
    'velo': VELO_DOC,
})
def armar_logos(e, g, t0, t1):
    d = g['datos']
    gid = g['id']
    lado = e.lado_de(d, 'centro')
    lista = d['logos']
    tam = 230
    hueco = 46
    ancho = len(lista) * tam + (len(lista) - 1) * hueco
    x = _x_por_lado(lado, max(ancho, 400))
    fichas = []
    previo = t0
    for j, item in enumerate(lista):
        item = item if isinstance(item, dict) else {'logo': item}
        tl = e.t(item['en'], f'{e.donde()} -> logos[{j + 1}]') if item.get('en') else None
        tl = (previo + 0.3 if j else t0 + 0.05) if tl is None else max(tl - ADELANTO, previo + 0.15)
        previo = tl
        lid = f'{gid}-l{j}'
        if item.get('logo'):
            cara = e.logo(item['logo'])
        elif item.get('nombre'):
            cara = f'<div class="ficha-nombre">{html.escape(str(item["nombre"]))}</div>'
        else:
            e.error(f'{e.donde()} -> logos[{j + 1}]: va "logo" o "nombre".')
            cara = ''
        fichas.append(f'<div class="ficha-logo" id="{lid}"><div class="ficha-in" id="{lid}-in">{cara}</div>'
                      f'<i class="ficha-halo" id="{lid}-h"></i></div>')
        e.tw('fromTo', f'#{lid}-in', {'opacity': 0, 'rotationY': -110, 'scale': 0.7, 'transformPerspective': 900},
             {'opacity': 1, 'rotationY': 0, 'scale': 1, 'duration': 0.7, 'ease': 'back.out(1.7)'}, t=tl)
        e.tw('fromTo', f'#{lid}-h', {'opacity': 0.9, 'scale': 0.6}, {'opacity': 0, 'scale': 1.6, 'duration': 0.8,
                                                                     'ease': 'power2.out'}, t=tl + 0.15)
        if t1 - tl > 2:
            e.tw('to', f'#{lid}-in', {'y': -12, 'duration': 1.0, 'ease': 'sine.inOut', 'yoyo': True,
                                      'repeat': max(1, int((t1 - tl - 1.2) / 1.0)) - 1}, t=tl + 0.7)
        e.sonar('pop2', tl, 0.5)
    texto = f'<div class="logos-t" id="{gid}-t">{e.acento(d["texto"])}</div>' if d.get('texto') else ''
    # The veil follows the side, like the other blocks: a centred one darkens
    # the person when the logos go to one side.
    marca = (f'<div class="{clase_velo(e, d, lado) or "velo-suave sin"}" id="{gid}-v"></div>'
             f'<div class="logos" id="{gid}" style="left:{x:.0f}px;top:{d.get("arriba", 380)}px;'
             f'width:{max(ancho, 400)}px">{"".join(fichas)}{texto}</div>')
    e.tw('fromTo', f'#{gid}-v', {'opacity': 0}, {'opacity': 1, 'duration': 0.3, 'ease': 'entra'}, t=t0)
    e.tw('to', f'#{gid}-v', {'opacity': 0, 'duration': 0.3, 'ease': 'sale'}, t=t1 - 0.3)
    if texto:
        e.tw('fromTo', f'#{gid}-t', {'opacity': 0, 'y': 24}, {'opacity': 1, 'y': 0, 'duration': 0.4, 'ease': 'entra'},
             t=previo + 0.3)
    e.tw('to', f'#{gid}', {'opacity': 0, 'scale': 0.9, 'filter': 'blur(10px)', 'duration': 0.26, 'ease': 'sale'}, t=t1 - 0.28)
    e.captura(min(t1 - 0.4, previo + 0.8))
    return marca


@tipo('transicion', 'Una transición con movimiento: un barrido de color que tapa y destapa el cuadro, para un corte o un cambio de tema.', {
    'texto': 'una palabra o dos que se leen mientras el cuadro está tapado (opcional).',
    'direccion': 'izquierda o derecha: hacia dónde barre (default derecha).',
    'mitad': 'tapa: solo tapa, y el cuadro queda tapado hasta el final del video. Cierra un video que se pega '
             'con otro (una presentación antes del cuerpo): el corte cae con el cuadro tapado. destapa: el '
             'cuadro arranca tapado en "desde" y se destapa; abre lo que sigue a un "tapa" (opcional).',
})
def armar_transicion(e, g, t0, t1):
    d = g['datos']
    gid = g['id']
    sentido = -1 if d.get('direccion') == 'izquierda' else 1
    mitad = d.get('mitad')
    # The anchor is the instant the frame is fully covered. With "tapa" the
    # window runs to the end of the video, so the covered instant is not the
    # middle; with "destapa" the window starts covered.
    medio = d['_tapado'] if mitad == 'tapa' else t0 if mitad == 'destapa' else (t0 + t1) / 2
    texto = f'<div class="trans-t" id="{gid}-t">{e.acento(d["texto"])}</div>' if d.get('texto') else ''
    marca = (f'<div class="trans a" id="{gid}-a"></div><div class="trans b" id="{gid}-b"></div>{texto}'
             f'<i class="trans-luz" id="{gid}-luz"></i>')
    for capa, retraso in (('a', 0.0), ('b', 0.06)):
        if mitad != 'destapa':
            e.tw('fromTo', f'#{gid}-{capa}', {'xPercent': -130 * sentido, 'skewX': -14 * sentido, 'filter': 'blur(18px)'},
                 {'xPercent': 0, 'skewX': 0, 'filter': 'blur(0px)', 'duration': medio - t0 - retraso,
                  'ease': 'power3.inOut'}, t=t0 + retraso)
        if mitad != 'tapa':
            e.tw('fromTo', f'#{gid}-{capa}', {'xPercent': 0, 'skewX': 0, 'filter': 'blur(0px)'},
                 {'xPercent': 130 * sentido, 'skewX': 14 * sentido, 'filter': 'blur(18px)',
                  'duration': t1 - medio - 0.06 + retraso, 'ease': 'power3.inOut', 'immediateRender': mitad == 'destapa'},
                 t=medio + 0.06 - retraso)
    luz = 2 * (medio - t0) if mitad == 'tapa' else 2 * (t1 - t0) if mitad == 'destapa' else t1 - t0
    luz_desde = t0 - (t1 - t0) if mitad == 'destapa' else t0
    e.tw('fromTo', f'#{gid}-luz', {'xPercent': -150 * sentido, 'opacity': 1},
         {'xPercent': 150 * sentido, 'opacity': 0.0, 'duration': luz, 'ease': 'mueve'}, t=luz_desde)
    if texto:
        e.tw('fromTo', f'#{gid}-t', {'opacity': 0, 'scale': 1.25, 'filter': 'blur(10px)'},
             {'opacity': 1, 'scale': 1, 'filter': 'blur(0px)', 'duration': 0.3, 'ease': 'entra'}, t=medio - 0.2)
        if mitad != 'tapa':
            e.tw('to', f'#{gid}-t', {'opacity': 0, 'duration': 0.15}, t=medio + 0.12)
    if mitad != 'destapa':
        e.sonar('whoosh', t0 - 0.05)
    e.captura(medio + 0.05 if mitad == 'tapa' else (t0 + t1) / 2 if mitad == 'destapa' else medio)
    return marca


# ---------------------------------------------------------------------------
# Stylesheet
# ---------------------------------------------------------------------------

def hoja_de_estilo(marca, ancho, alto, transparente):
    """The stylesheet of the types. Every colour and family is a variable of the brand theme
    (studio_config.theme_head(), which the composition carries); --ac, --ac2, --elev, --coral, --soft and
    --hair are the short names these rules use."""
    k = ancho / DISENO[0]
    return f'''
      * {{ margin:0; padding:0; box-sizing:border-box; }}
      html, body {{ width:{ancho}px; height:{alto}px; overflow:hidden; background:{"transparent" if transparente else "#000"}; }}
      body {{ font-family:var(--f-body), sans-serif; color:var(--text); }}
      :root {{ --elev:var(--elevated); --ac:var(--accent); --ac2:var(--accent-soft); --coral:var(--danger);
               --soft:var(--overlay-text-soft); --hair:rgba(var(--text-rgb), 0.14); }}
      #fondo {{ position:absolute; left:0; top:0; width:{ancho}px; height:{alto}px; transform-origin:0 0; }}
      #plano {{ position:absolute; left:0; top:0; width:{ancho}px; height:{alto}px; transform-origin:0 0; }}
      #hud {{ position:absolute; left:0; top:0; width:{ancho}px; height:{alto}px; transform-origin:0 0; }}
      #flash {{ position:absolute; inset:0; background:#fff; opacity:0; mix-blend-mode:overlay; }}
      .escena {{ position:absolute; left:0; top:0; width:{DISENO[0]}px; height:{DISENO[1]}px;
                 transform:scale({k:.6f}); transform-origin:0 0; }}
      .g {{ position:absolute; inset:0; opacity:0; }}
      .ac {{ color:var(--ac); }}
      .serif, .ln.serif {{ font-family:var(--f-emphasis), serif; font-style:italic; font-weight:400; }}
      .chip {{ display:inline-flex; align-items:center; gap:12px; font-family:var(--f-mono), monospace; font-weight:700;
               font-size:22px; letter-spacing:0.18em; text-transform:uppercase; color:var(--ac); margin-bottom:18px; }}
      .chip i {{ width:12px; height:12px; border-radius:50%; background:var(--ac); box-shadow:0 0 18px var(--ac); }}
      .ico {{ width:100%; height:100%; fill:none; stroke:currentColor; stroke-width:2.1; stroke-linecap:round;
              stroke-linejoin:round; overflow:visible; }}
      .ico .dib {{ stroke-dasharray:1; stroke-dashoffset:1; }}
      .logo-svg {{ width:100%; height:100%; }}
      .velo-suave {{ position:absolute; inset:0; opacity:0; pointer-events:none; }}
      .velo-suave.centro {{ background:radial-gradient(70% 62% at 50% 50%, rgba(var(--deep-night-rgb), 0.93) 0%, rgba(var(--deep-night-rgb), 0.80) 45%, rgba(var(--deep-night-rgb), 0.25) 85%, rgba(var(--deep-night-rgb), 0) 100%); }}
      .velo-suave.izquierda {{ background:linear-gradient(90deg, rgba(var(--deep-night-rgb), 0.95) 0%, rgba(var(--deep-night-rgb), 0.88) 46%, rgba(var(--deep-night-rgb), 0.35) 66%, rgba(var(--deep-night-rgb), 0) 80%); }}
      .velo-suave.derecha {{ background:linear-gradient(270deg, rgba(var(--deep-night-rgb), 0.95) 0%, rgba(var(--deep-night-rgb), 0.88) 46%, rgba(var(--deep-night-rgb), 0.35) 66%, rgba(var(--deep-night-rgb), 0) 80%); }}
      .velo-suave.izquierda.corto {{ background:linear-gradient(90deg, rgba(var(--deep-night-rgb), 0.90) 0%, rgba(var(--deep-night-rgb), 0.72) 28%, rgba(var(--deep-night-rgb), 0) 45%); }}
      .velo-suave.derecha.corto {{ background:linear-gradient(270deg, rgba(var(--deep-night-rgb), 0.90) 0%, rgba(var(--deep-night-rgb), 0.72) 28%, rgba(var(--deep-night-rgb), 0) 45%); }}
      .velo-suave.centro.corto {{ background:radial-gradient(40% 45% at 50% 50%, rgba(var(--deep-night-rgb), 0.85) 0%, rgba(var(--deep-night-rgb), 0) 100%); }}
      .kin {{ position:absolute; isolation:isolate; }}
      .ln {{ display:block; font-family:var(--f-titles), sans-serif; font-weight:900; line-height:1.0; letter-spacing:-0.025em;
             color:var(--text); text-shadow:0 12px 44px rgba(0,0,0,0.55); }}
      .ln.serif {{ letter-spacing:0; color:var(--ac); margin-top:8px; }}
      .mk {{ display:inline-block; overflow:hidden; vertical-align:top; padding:0.08em 0.05em 0.14em; margin:-0.08em -0.05em -0.14em; }}
      .wd {{ position:relative; display:inline-block; }}
      .wd .w {{ position:relative; display:inline-block; }}
      .wd .l {{ display:inline-block; }}
      .wd.ac .w {{ color:var(--ac); text-shadow:0 0 38px rgba(var(--accent-rgb), 0.55); }}
      .gc {{ position:absolute; left:0; top:0; opacity:0; white-space:nowrap; mix-blend-mode:screen; pointer-events:none; }}
      .gc.r {{ color:#FF2E63; }}
      .gc.c {{ color:#00E5FF; }}
      .burst {{ position:absolute; left:50%; top:50%; width:0; height:0; }}
      .pt {{ position:absolute; border-radius:50%; opacity:0; }}
      .pt.raya {{ border-radius:3px; }}
      .onda-anillo {{ position:absolute; left:-110px; top:-110px; width:220px; height:220px; border-radius:50%;
                      border:5px solid var(--ac); opacity:0; }}
      .brr {{ position:absolute; top:-200px; width:460px; height:1500px; opacity:0; pointer-events:none; mix-blend-mode:screen;
              background:linear-gradient(90deg, rgba(var(--text-rgb), 0) 0%, rgba(var(--accent-haze-rgb), 0.32) 50%, rgba(var(--text-rgb), 0) 100%);
              transform:skewX(-20deg); }}
      .brillo, .brillo-full {{ position:absolute; inset:0; overflow:hidden; pointer-events:none; border-radius:inherit; }}
      .imp-velo {{ position:absolute; inset:0; opacity:0;
                   background:radial-gradient(85% 70% at 50% 48%, rgba(var(--deep-veil-rgb), 0.55) 0%, rgba(var(--deep-abyss-rgb), 0.88) 100%); }}
      .imp-col {{ position:absolute; left:110px; width:1700px; top:50%; display:flex; flex-direction:column; align-items:center;
                  text-align:center; opacity:0; }}
      .imp-col .ln .wd.ac .w {{ text-shadow:0 0 70px rgba(var(--accent-rgb), 0.75), 0 14px 50px rgba(0,0,0,0.6); }}
      .tile3d {{ width:210px; height:210px; perspective:1100px; margin-bottom:40px; }}
      .tile3d .tile-in {{ position:absolute; width:210px; height:210px; transform-style:preserve-3d; }}
      .tile3d .cara {{ position:absolute; inset:0; border-radius:48px; display:flex; align-items:center; justify-content:center;
                       background:radial-gradient(circle at 30% 25%, rgba(var(--accent-rgb), 0.30), rgba(var(--deep-dim-rgb), 0.92));
                       border:2px solid rgba(var(--accent-rgb), 0.65); box-shadow:0 0 80px rgba(var(--accent-rgb), 0.4), 0 50px 80px rgba(0,0,0,0.6); }}
      .tile3d .logo-svg {{ width:62%; height:62%; }}
      .tj {{ position:absolute; display:flex; align-items:center; gap:34px; padding:30px 38px; border-radius:34px; opacity:0;
             background:linear-gradient(150deg, rgba(var(--elevated-tint-rgb), 0.95), rgba(var(--deep-dim-rgb), 0.93)); border:1.5px solid rgba(var(--text-rgb), 0.12);
             box-shadow:0 80px 120px rgba(0,0,0,0.7), 0 0 0 1px rgba(var(--accent-rgb), 0.2) inset, 0 0 90px rgba(var(--accent-rgb), 0.16); }}
      .tj .tile {{ position:relative; flex:none; width:150px; height:150px; perspective:900px; }}
      .tj .tile-in {{ position:absolute; inset:0; transform-style:preserve-3d; }}
      .tj .cara {{ position:absolute; inset:0; border-radius:34px; backface-visibility:hidden; -webkit-backface-visibility:hidden;
                   display:flex; align-items:center; justify-content:center; color:var(--ac);
                   background:radial-gradient(circle at 30% 25%, rgba(var(--accent-rgb), 0.30), rgba(var(--accent-rgb), 0.08));
                   border:1.5px solid rgba(var(--accent-rgb), 0.55); }}
      .tj .cara.f1 {{ transform:rotateY(180deg); }}
      .tj .paso {{ display:none; width:58%; height:58%; }}
      .tj .paso.logo {{ width:66%; height:66%; }}
      .tj .txs {{ flex:1; display:grid; }}
      .tj .txs > .t {{ grid-area:1 / 1; align-self:center; }}
      .tj .big {{ font-family:var(--f-titles), sans-serif; font-weight:900; font-size:66px; line-height:1.04; letter-spacing:-0.02em; }}
      .vs {{ position:absolute; left:120px; right:120px; top:250px; display:flex; align-items:flex-start; justify-content:center;
             gap:40px; perspective:1600px; }}
      .vs.derecha {{ left:640px; right:70px; gap:22px; }}
      .vs.izquierda {{ left:70px; right:640px; gap:22px; }}
      .vs.derecha .vs-card, .vs.izquierda .vs-card {{ width:520px; padding:34px 34px 30px; }}
      .vs.derecha .vs-tit, .vs.izquierda .vs-tit {{ font-size:48px; }}
      .vs.derecha .fila, .vs.izquierda .fila {{ font-size:30px; }}
      .vs.derecha .vs-badge, .vs.izquierda .vs-badge {{ width:96px; height:96px; font-size:50px; }}
      .vs-card {{ width:720px; padding:40px 44px 36px; border-radius:34px; opacity:0; transform-style:preserve-3d;
                  background:linear-gradient(155deg, rgba(var(--elevated-lift-rgb), 0.96), rgba(var(--deep-ink-rgb), 0.94)); border:1.5px solid var(--hair);
                  box-shadow:0 70px 110px rgba(0,0,0,0.7); }}
      .vs-card.coral {{ border-color:rgba(var(--danger-rgb), 0.5); box-shadow:0 70px 110px rgba(0,0,0,0.7), 0 0 70px rgba(var(--danger-rgb), 0.14); }}
      .vs-card.acento {{ border-color:rgba(var(--accent-rgb), 0.6); box-shadow:0 70px 110px rgba(0,0,0,0.7), 0 0 90px rgba(var(--accent-rgb), 0.22); }}
      .vs-tit {{ font-family:var(--f-titles), sans-serif; font-weight:900; font-size:60px; line-height:1.04; margin-bottom:26px; }}
      .vs-card.coral .vs-tit {{ color:var(--danger-light); }}
      .vs-logo {{ width:84px; height:84px; margin-bottom:20px; }}
      .fila {{ display:flex; align-items:center; gap:18px; font-family:var(--f-body), sans-serif; font-weight:600; font-size:36px;
               color:var(--text-mist); padding:14px 0; border-top:1px solid rgba(var(--text-rgb), 0.08); opacity:0; }}
      .vineta {{ flex:none; width:14px; height:14px; border-radius:4px; background:var(--ac); box-shadow:0 0 14px var(--ac); }}
      .vs-card.coral .vineta {{ background:var(--coral); box-shadow:0 0 14px var(--coral); }}
      .vs-badge {{ align-self:center; width:120px; height:120px; flex:none; border-radius:50%; display:flex; align-items:center;
                   justify-content:center; font-family:var(--f-emphasis), serif; font-style:italic; font-size:64px; color:var(--deep);
                   background:radial-gradient(circle at 35% 30%, var(--ac2), var(--ac)); box-shadow:0 0 60px rgba(var(--accent-rgb), 0.6);
                   opacity:0; }}
      .cnt {{ position:absolute; top:50%; margin-top:-230px; text-align:center; opacity:0; }}
      .cnt .chip {{ font-size:26px; }}
      .cnt-num {{ position:relative; font-family:var(--f-titles), sans-serif; font-weight:900; font-size:330px; line-height:1;
                  letter-spacing:-0.04em; color:var(--text); text-shadow:0 0 40px rgba(var(--accent-rgb), 0.45); }}
      .cnt-num .nm {{ display:none; }}
      .cnt-num .suf {{ color:var(--ac); font-size:0.62em; margin-left:0.04em; }}
      .cnt-baj {{ font-family:var(--f-emphasis), serif; font-style:italic; font-size:70px; color:var(--ac2); margin-top:6px; opacity:0; }}
      .banda {{ position:absolute; left:0; right:0; height:470px; opacity:0;
                background:linear-gradient(180deg, rgba(var(--deep-night-rgb), 0) 0%, rgba(var(--deep-night-rgb), 0.92) 22%, rgba(var(--deep-night-rgb), 0.92) 78%, rgba(var(--deep-night-rgb), 0) 100%); }}
      .rec {{ position:absolute; inset:0; }}
      .rec-chip {{ position:absolute; left:0; right:0; justify-content:center; display:flex; }}
      .nodo {{ position:absolute; width:140px; display:flex; flex-direction:column; align-items:center; opacity:0; }}
      .nodo-c {{ width:140px; height:140px; border-radius:50%; display:flex; align-items:center; justify-content:center;
                 color:var(--ac); background:radial-gradient(circle at 32% 28%, rgba(var(--accent-rgb), 0.35), rgba(var(--deep-hush-rgb), 0.95));
                 border:3px solid var(--ac); box-shadow:0 0 50px rgba(var(--accent-rgb), 0.5); }}
      .nodo-c .ico {{ width:56%; height:56%; }}
      .nodo-c b {{ font-family:var(--f-mono), monospace; font-size:44px; color:var(--text); }}
      .nodo-t {{ margin-top:22px; width:280px; text-align:center; font-family:var(--f-titles), sans-serif; font-weight:800; font-size:34px;
                 line-height:1.1; text-shadow:0 6px 24px rgba(0,0,0,0.8); }}
      .riel {{ position:absolute; height:6px; border-radius:3px; transform-origin:left center; transform:scaleX(0);
               background:linear-gradient(90deg, var(--ac), var(--ac2)); box-shadow:0 0 18px rgba(var(--accent-rgb), 0.6); }}
      .pulso {{ position:absolute; width:18px; height:18px; border-radius:50%; background:var(--text); box-shadow:0 0 24px var(--text), 0 0 40px var(--ac); opacity:0; }}
      .panel-v {{ position:absolute; padding:42px 46px; border-radius:32px; opacity:0;
                  background:linear-gradient(155deg, rgba(var(--elevated-lift-rgb), 0.95), rgba(var(--deep-ink-rgb), 0.93)); border:1.5px solid var(--hair);
                  box-shadow:0 70px 110px rgba(0,0,0,0.7), 0 0 70px rgba(var(--accent-rgb), 0.14); }}
      .barras-tit {{ font-family:var(--f-titles), sans-serif; font-weight:900; font-size:52px; line-height:1.05; margin-bottom:30px; }}
      .barra-fila {{ margin:22px 0; }}
      .barra-t {{ font-family:var(--f-body), sans-serif; font-weight:600; font-size:32px; color:var(--soft); margin-bottom:12px; }}
      .barra-riel {{ position:relative; height:64px; border-radius:16px; background:rgba(var(--text-rgb), 0.05); }}
      .barra {{ position:absolute; left:0; top:0; bottom:0; border-radius:16px; display:block; }}
      .barra.tenue {{ background:linear-gradient(90deg, rgba(var(--text-rgb), 0.22), rgba(var(--text-rgb), 0.12)); }}
      .barra.acento {{ background:linear-gradient(90deg, var(--ac), var(--ac2)); box-shadow:0 0 40px rgba(var(--accent-rgb), 0.5); }}
      .barra.coral {{ background:linear-gradient(90deg, var(--coral), var(--danger-soft)); }}
      .barra-cifra {{ position:absolute; right:18px; top:50%; transform:translateY(-50%); font-family:var(--f-titles), sans-serif;
                      font-weight:900; font-size:38px; color:var(--text); text-shadow:0 2px 10px rgba(0,0,0,0.6); opacity:0; }}
      .lista {{ position:absolute; top:50%; }}
      .lista-tit {{ font-family:var(--f-emphasis), serif; font-style:italic; font-size:76px; color:var(--ac2); margin-bottom:22px; opacity:0; }}
      .crece {{ overflow:hidden; }}
      .item {{ display:flex; align-items:center; gap:28px; font-family:var(--f-titles), sans-serif; font-weight:900; font-size:66px;
               line-height:1.1; margin:18px 0; opacity:0; text-shadow:0 8px 30px rgba(0,0,0,0.6); }}
      .item .n {{ flex:none; width:84px; height:84px; border-radius:50%; display:flex; align-items:center; justify-content:center;
                  font-family:var(--f-mono), monospace; font-size:36px; color:var(--deep);
                  background:radial-gradient(circle at 35% 30%, var(--ac2), var(--ac)); box-shadow:0 0 30px rgba(var(--accent-rgb), 0.5); }}
      .cap {{ position:absolute; border-radius:22px; overflow:hidden; opacity:0; background:var(--deep-fade);
              border:1.5px solid rgba(var(--text-rgb), 0.16); box-shadow:0 80px 130px rgba(0,0,0,0.75), 0 0 80px rgba(var(--accent-rgb), 0.15); }}
      .cap-barra {{ height:46px; display:flex; align-items:center; gap:10px; padding:0 20px; background:rgba(var(--text-rgb), 0.06); }}
      .cap-barra b {{ width:14px; height:14px; border-radius:50%; background:rgba(var(--text-rgb), 0.25); }}
      .cap-img {{ position:relative; }}
      .cap-img img {{ position:absolute; inset:0; width:100%; height:100%; }}
      .foco {{ position:absolute; border-radius:10px; opacity:0; box-shadow:0 0 0 2000px rgba(var(--deep-void-rgb), 0.55); }}
      .recuadro {{ position:absolute; overflow:visible; fill:none; stroke:var(--ac); stroke-width:6; filter:drop-shadow(0 0 12px var(--ac)); }}
      .recuadro .dib, .trazo .dib {{ stroke-dasharray:1; stroke-dashoffset:1; }}
      .cap-pie {{ padding:16px 22px; font-family:var(--f-mono), monospace; font-size:22px; color:var(--soft); letter-spacing:0.06em; }}
      .tel {{ position:absolute; border-radius:64px; padding:20px; opacity:0;
              background:linear-gradient(160deg, var(--elevated-glass), var(--deep-pit)); border:2px solid rgba(var(--text-rgb), 0.18);
              box-shadow:0 90px 140px rgba(0,0,0,0.8), 0 0 0 6px rgba(0,0,0,0.6) inset, 0 0 90px rgba(var(--accent-rgb), 0.2); }}
      .tel-pantalla {{ position:relative; width:100%; height:100%; border-radius:46px; overflow:hidden; background:#000; }}
      .tel-pantalla video {{ position:absolute; inset:0; width:100%; height:100%; object-fit:cover; }}
      .tel-isla {{ position:absolute; left:50%; top:34px; width:120px; height:34px; margin-left:-60px; border-radius:20px; background:#000; }}
      .tel-chip {{ position:absolute; top:-70px; left:0; right:0; justify-content:center; display:flex; }}
      .trazo {{ position:absolute; overflow:visible; opacity:0; filter:drop-shadow(0 0 10px rgba(0,0,0,0.5)); }}
      .logos {{ position:absolute; display:flex; flex-wrap:wrap; justify-content:center; gap:46px; }}
      .ficha-logo {{ position:relative; width:230px; height:230px; }}
      .ficha-in {{ position:absolute; inset:0; border-radius:52px; padding:46px; opacity:0;
                   background:radial-gradient(circle at 30% 25%, rgba(var(--text-rgb), 0.12), rgba(var(--deep-dim-rgb), 0.94));
                   border:1.5px solid rgba(var(--text-rgb), 0.18); box-shadow:0 50px 90px rgba(0,0,0,0.65); }}
      .ficha-halo {{ position:absolute; inset:-10px; border-radius:60px; border:4px solid var(--ac); opacity:0; }}
      .logos-t {{ width:100%; text-align:center; font-family:var(--f-titles), sans-serif; font-weight:900; font-size:64px; margin-top:10px;
                  opacity:0; text-shadow:0 6px 24px rgba(0,0,0,0.8); }}
      .trans {{ position:absolute; top:-10%; height:120%; left:-20%; width:140%; }}
      .trans.a {{ background:linear-gradient(90deg, var(--ac), var(--ac2)); }}
      .trans.b {{ background:var(--deep); }}
      .trans-t {{ position:absolute; left:0; right:0; top:50%; margin-top:-70px; text-align:center; font-family:var(--f-titles), sans-serif;
                  font-weight:900; font-size:120px; color:var(--text); opacity:0; }}
      .trans-luz {{ position:absolute; top:-10%; height:120%; left:30%; width:30%; opacity:0; mix-blend-mode:screen;
                    background:linear-gradient(90deg, rgba(var(--text-rgb), 0), rgba(var(--text-rgb), 0.6), rgba(var(--text-rgb), 0)); }}
      .ficha-in .logo-svg {{ filter:drop-shadow(0 6px 18px rgba(0,0,0,0.4)); }}
      .ficha-nombre {{ position:absolute; inset:0; display:flex; align-items:center; justify-content:center; text-align:center;
                       font-family:var(--f-titles), sans-serif; font-weight:900; font-size:26px; line-height:1.1; letter-spacing:-0.02em;
                       color:var(--text); padding:12px; }}'''


def leer_iconos(assets):
    texto = (assets / 'iconos.svg').read_text(encoding='utf-8')
    return {m.group(1)[2:]: m.group(2)
            for m in re.finditer(r'<symbol[^>]*\bid="(i-[^"]+)"[^>]*>([\s\S]*?)</symbol>', texto)}


def describir():
    lineas = ['# Tipos de animar_video.py', '',
              'Campos comunes: "tipo", "id" (opcional), "desde" (la palabra con la que entra) y "hasta" (la palabra '
              'con la que se va) o "duracion" en segundos. Un momento es una palabra, una frase {"frase": ...} o '
              '{"palabra": ..., "ocurrencia": n}, con "desfase" opcional. *así* va en serif y en el color de acento.', '']
    for nombre, spec in TIPOS.items():
        lineas.append(f'## {nombre}')
        lineas.append('')
        lineas.append(spec['resumen'])
        lineas.append('')
        for campo, doc in spec['campos'].items():
            lineas.append(f'- `{campo}`: {doc}')
        lineas.append('')
    return '\n'.join(lineas)


def js_tween(tw, t_local):
    t_local = max(0.0, t_local)
    args = ', '.join(json.dumps(o, ensure_ascii=False) for o in tw['objetos'])
    return f'tl.{tw["metodo"]}({json.dumps(tw["sel"])}, {args}, {t_local:.3f});'
