#!/usr/bin/env python3
"""
The camera: moves over the whole timeline, described once and rendered twice.

A camera state maps a point P of the source frame to the output frame:

    O = c + f * (s * P + t - c) + d

- (s, t) is the base camera: a scale and a translation in output pixels.
  Push-ins, lateral reframes, drifts and zooms to a zone of the screen are
  moves of the base camera.
- f is the punch (golpe): a quick scale around a point c (the face when there
  is one, the frame center if not), on top of whatever the base camera is
  doing.
- d is the shake (sacudida): a translation in output pixels that changes by
  steps.

The same description produces:

- an ffmpeg `perspective` filter whose corner expressions are built as an
  expression tree (Ex). The tree renders to ffmpeg syntax and also evaluates
  in Python, so the numbers ffmpeg uses and the numbers the graphics use are
  the same formulas, checked frame by frame (verificar_expresiones);
- per-frame values for the HyperFrames layer, so graphics anchored to the
  screen (a circle around a button) follow the same camera, and the preview
  composition can show the move.

Why ffmpeg and not Chrome for the video: HyperFrames converts video frames to
RGB on the way in, and that conversion moves the luma about one level down
(measured on 2026-10-28 on the Opus 5.5 body: -1.09 Y in the extracted frames,
-2.0 after HyperFrames' own encode). Any frame of the recording that went
through Chrome would jump in brightness at the edge of a window. With the
camera in ffmpeg the recording only goes through one encode, and outside a
move the `perspective` filter is not even enabled (an identity mapping with
cubic interpolation is bit exact, measured the same day).

The zoom has a ceiling, measured on the same body by downscaling a region and
scaling it back: the webcam picture keeps 41-48 dB at 1.25x and 41-46.5 dB at
1.5x (it is softer than its pixels), while the screen text already drops to
38-42 dB at 1.1x. ZOOM_MAXIMO_PERSONA and ZOOM_MAXIMO_PANTALLA come from there.
"""

import math
import random

ZOOM_MAXIMO_PERSONA = 1.4
"""Ceiling for a move centered on the person. Measured on 2026-10-28 on the
Opus 5.5 body (webcam region at 2560x1440): down and up by 1.25 gave 48.2,
43.9 and 48.4 dB; by 1.5, 46.2, 41.0 and 46.5 dB. 1.4 keeps the worst sample
above 41 dB."""

ZOOM_MAXIMO_PANTALLA = 1.6
"""Ceiling for a zoom to a zone of the screen. Screen text is sharp at its
native pixels (38-42 dB already at 1.1x on the same body), so any zoom softens
it; 1.6 is the point where 17 px interface text becomes readable at 1080p
playback without turning into a blur. Not measured as a threshold: chosen
while looking at the effort selector of the Claude app on that body."""

PROFUNDIDAD_MAXIMA = 90
SEGMENTOS_POR_VENTANA = 20
"""ffmpeg's expression parser (libavutil/eval.c) refuses an expression nested
more than 100 levels deep with EINVAL. Every segment of a track adds two
levels (two nested if), so one perspective filter holds about 40 segments per
track. Measured on 2026-11-06: a camera of 50 jumps (100 segments) and one of
200 failed with "Invalid argument" before the first frame, and a camera of 400
jumps also overflows Python's recursion while rendering the tree. The moves of
editar-yt-mid stay far under it; a camera that jumps at every seam goes over it
in a minute of video, so such a camera is cut into windows of at most 20 items
per track (Camara.ventanas_de_expresion)."""

MARGEN_PERSONA = 0.06
"""Margin around the person zone, as a fraction of its size, when checking that
a move does not cut it."""


# ---------------------------------------------------------------------------
# Eases: one formula, three renderings (Python, ffmpeg expression, GSAP name)
# ---------------------------------------------------------------------------

def _p2_inout(x):
    return 4 * x ** 3 if x < 0.5 else 1 - (2 - 2 * x) ** 3 / 2


EASES = {
    'lineal': lambda x: x,
    'sine.inOut': lambda x: (1 - math.cos(math.pi * x)) / 2,
    'power2.out': lambda x: 1 - (1 - x) ** 3,
    'power2.inOut': _p2_inout,
    'power3.out': lambda x: 1 - (1 - x) ** 4,
}


# ---------------------------------------------------------------------------
# Expression trees
# ---------------------------------------------------------------------------

class Ex:
    """A tiny expression tree that renders to ffmpeg syntax and evaluates in Python."""

    def __init__(self, op, *args):
        self.op = op
        self.args = args

    # Construction -------------------------------------------------------

    @staticmethod
    def c(value):
        return Ex('c', float(value))

    @staticmethod
    def var(name):
        return Ex('var', name)

    def __add__(self, other):
        return Ex('+', self, _ex(other))

    def __radd__(self, other):
        return Ex('+', _ex(other), self)

    def __sub__(self, other):
        return Ex('-', self, _ex(other))

    def __rsub__(self, other):
        return Ex('-', _ex(other), self)

    def __mul__(self, other):
        return Ex('*', self, _ex(other))

    def __rmul__(self, other):
        return Ex('*', _ex(other), self)

    def __truediv__(self, other):
        return Ex('/', self, _ex(other))

    def __neg__(self):
        return Ex('-', Ex.c(0), self)

    # Rendering ----------------------------------------------------------

    def ffmpeg(self, variables):
        op, a = self.op, self.args
        if op == 'c':
            return _num(a[0])
        if op == 'var':
            return variables[a[0]]
        if op in '+-*/':
            return f'({a[0].ffmpeg(variables)}{op}{a[1].ffmpeg(variables)})'
        if op == 'pow':
            return f'pow({a[0].ffmpeg(variables)},{_num(a[1])})'
        if op == 'cos':
            return f'cos({a[0].ffmpeg(variables)})'
        if op == 'if_lt':
            return (f'if(lt({a[0].ffmpeg(variables)},{_num(a[1])}),'
                    f'{a[2].ffmpeg(variables)},{a[3].ffmpeg(variables)})')
        raise ValueError(op)

    def eval(self, values):
        op, a = self.op, self.args
        if op == 'c':
            return a[0]
        if op == 'var':
            return values[a[0]]
        if op == '+':
            return a[0].eval(values) + a[1].eval(values)
        if op == '-':
            return a[0].eval(values) - a[1].eval(values)
        if op == '*':
            return a[0].eval(values) * a[1].eval(values)
        if op == '/':
            return a[0].eval(values) / a[1].eval(values)
        if op == 'pow':
            return a[0].eval(values) ** a[1]
        if op == 'cos':
            return math.cos(a[0].eval(values))
        if op == 'if_lt':
            return a[2].eval(values) if a[0].eval(values) < a[1] else a[3].eval(values)
        raise ValueError(op)


def _ex(value):
    return value if isinstance(value, Ex) else Ex.c(value)


def _num(value):
    text = f'{value:.6f}'.rstrip('0').rstrip('.')
    if text in ('', '-0'):
        text = '0'
    return text


def ease_ex(name, x):
    """The ease `name` of expression x (already clipped to 0..1) as a tree."""
    if name == 'lineal':
        return x
    if name == 'sine.inOut':
        return (1 - Ex('cos', x * math.pi)) / 2
    if name == 'power2.out':
        return 1 - Ex('pow', 1 - x, 3)
    if name == 'power3.out':
        return 1 - Ex('pow', 1 - x, 4)
    if name == 'power2.inOut':
        return Ex('if_lt', x, 0.5, Ex('pow', x, 3) * 4, 1 - Ex('pow', 2 - x * 2, 3) / 2)
    raise ValueError(f'Curva desconocida: {name}')


# ---------------------------------------------------------------------------
# Tracks
# ---------------------------------------------------------------------------

class Pista:
    """A scalar that holds a value and changes along eased segments.

    Segments are (a, b, v0, v1, ease) with a < b, sorted and not overlapping.
    Before the first segment the value is `base`; between segments it holds the
    end of the previous one.
    """

    def __init__(self, base):
        self.base = float(base)
        self.segmentos = []

    def agregar(self, a, b, v0, v1, ease):
        if b <= a:
            raise ValueError('segmento vacío')
        self.segmentos.append((float(a), float(b), float(v0), float(v1), ease))
        self.segmentos.sort()

    def valor(self, t):
        actual = self.base
        for a, b, v0, v1, ease in self.segmentos:
            if t < a:
                return actual
            if t < b:
                return v0 + (v1 - v0) * EASES[ease]((t - a) / (b - a))
            actual = v1
        return actual

    def ex(self, T):
        """The same function as an expression tree of T."""
        resultado = Ex.c(self.segmentos[-1][3]) if self.segmentos else Ex.c(self.base)
        previo = [self.base] + [s[3] for s in self.segmentos[:-1]]
        for (a, b, v0, v1, ease), antes in reversed(list(zip(self.segmentos, previo))):
            x = (T - a) / (b - a)
            dentro = Ex.c(v0) + ease_ex(ease, x) * (v1 - v0) if v1 != v0 else Ex.c(v0)
            resultado = Ex('if_lt', T, b, dentro, resultado)
            resultado = Ex('if_lt', T, a, Ex.c(antes), resultado)
        return resultado


class Escalones:
    """A scalar that changes by steps: [(t, value)], `base` before the first."""

    def __init__(self, base=0.0):
        self.base = float(base)
        self.pasos = []

    def agregar(self, t, valor):
        self.pasos.append((float(t), float(valor)))
        self.pasos.sort()

    def valor(self, t):
        actual = self.base
        for momento, valor in self.pasos:
            if t < momento:
                return actual
            actual = valor
        return actual

    def ex(self, T):
        resultado = Ex.c(self.pasos[-1][1]) if self.pasos else Ex.c(self.base)
        previos = [self.base] + [v for _t, v in self.pasos[:-1]]
        for (momento, _valor), antes in reversed(list(zip(self.pasos, previos))):
            resultado = Ex('if_lt', T, momento, Ex.c(antes), resultado)
        return resultado


class Camara:
    """Every move of the video, on absolute time."""

    def __init__(self, ancho, alto, fps_num, fps_den):
        self.W = float(ancho)
        self.H = float(alto)
        self.fps_num = int(fps_num)
        self.fps_den = int(fps_den)
        self.s = Pista(1.0)
        self.tx = Pista(0.0)
        self.ty = Pista(0.0)
        self.f = Pista(1.0)
        self.dx = Escalones()
        self.dy = Escalones()
        # The point a punch zooms to, in output pixels. It only matters while
        # f is above 1, so it changes by steps right before each punch.
        self.gx = Escalones(self.W / 2)
        self.gy = Escalones(self.H / 2)
        self.desenfoque = Pista(0.0)
        self.intervalos = []
        self.intervalos_desenfoque = []
        self.movimientos = []

    # Building -------------------------------------------------------------

    def base(self, t):
        return self.s.valor(t), self.tx.valor(t), self.ty.valor(t)

    def mover(self, a, b, destino, ease, etiqueta):
        """A base move from the state at `a` to `destino` (s, tx, ty), over [a, b]."""
        s0, tx0, ty0 = self.base(a)
        s1, tx1, ty1 = destino
        for pista, v0, v1 in ((self.s, s0, s1), (self.tx, tx0, tx1), (self.ty, ty0, ty1)):
            pista.agregar(a, b, v0, v1, ease)
        self.intervalos.append((a, b))
        self.movimientos.append({'etiqueta': etiqueta, 'desde': round(a, 3), 'hasta': round(b, 3),
                                 'estado': [round(s1, 4), round(tx1, 2), round(ty1, 2)]})

    def sostener(self, a, b):
        """The base camera holds a non-identity state over [a, b]."""
        self.intervalos.append((a, b))

    def golpe(self, t, fuerza=1.08, ataque=0.09, mantener=0.0, soltar=0.55, sacudida=0.0, semilla=1, centro=None):
        """A punch of `fuerza` around `centro` (output pixels; the frame center if None)."""
        cx, cy = centro if centro is not None else (self.W / 2, self.H / 2)
        self.gx.agregar(t - 0.001, round(cx, 2))
        self.gy.agregar(t - 0.001, round(cy, 2))
        self.f.agregar(t, t + ataque, 1.0, fuerza, 'power2.out')
        self.f.agregar(t + ataque + mantener, t + ataque + mantener + soltar, fuerza, 1.0, 'sine.inOut')
        fin = t + ataque + mantener + soltar
        if sacudida:
            # The shake starts once the punch is in: before that there is no
            # margin and, at zoom 1, it would show past the recording.
            rnd = random.Random(semilla)
            pasos = 7
            for i in range(pasos):
                caida = 1 - i / pasos
                self.dx.agregar(t + ataque + 0.03 * i, round(rnd.uniform(-1, 1) * sacudida * caida, 2))
                self.dy.agregar(t + ataque + 0.03 * i, round(rnd.uniform(-1, 1) * sacudida * 0.7 * caida, 2))
            self.dx.agregar(t + ataque + 0.03 * pasos, 0.0)
            self.dy.agregar(t + ataque + 0.03 * pasos, 0.0)
        self.intervalos.append((t, fin))
        self.movimientos.append({'etiqueta': 'golpe', 'desde': round(t, 3), 'hasta': round(fin, 3),
                                 'estado': [fuerza]})

    def desenfocar(self, a, b, sigma, rampa=0.3):
        """Blur the recording over [a, b], with ramps in and out."""
        self.desenfoque.agregar(a, a + rampa, 0.0, sigma, 'power2.out')
        self.desenfoque.agregar(b - rampa, b, sigma, 0.0, 'sine.inOut')
        self.intervalos_desenfoque.append((a, b))

    # Evaluation -------------------------------------------------------------

    def estado(self, t):
        """(S, Tx, Ty, f, hud_x, hud_y): the composite transform and the HUD transform."""
        s, tx, ty = self.base(t)
        f = self.f.valor(t)
        dx, dy = self.dx.valor(t), self.dy.valor(t)
        cx, cy = self.gx.valor(t), self.gy.valor(t)
        S = f * s
        Tx = cx + f * (tx - cx) + dx
        Ty = cy + f * (ty - cy) + dy
        hud_x = cx * (1 - f) + dx
        hud_y = cy * (1 - f) + dy
        return S, Tx, Ty, f, hud_x, hud_y

    def vista(self, t):
        """The source rectangle shown at t: (left, top, right, bottom)."""
        S, Tx, Ty, *_ = self.estado(t)
        return -Tx / S, -Ty / S, (self.W - Tx) / S, (self.H - Ty) / S

    def activo(self, t):
        return any(a <= t <= b for a, b in self.intervalos)

    def profundidad(self):
        """An upper estimate of how deep the corner expressions nest (ffmpeg's parser stops at 100)."""
        pistas = [len(p.segmentos) for p in (self.s, self.tx, self.ty, self.f, self.desenfoque)]
        escalones = [len(e.pasos) for e in (self.dx, self.dy, self.gx, self.gy)]
        return 2 * max(pistas + escalones) + 16

    def ventanas_de_expresion(self):
        """[(a, b, camera)]: the timeline split so each piece's expressions stay under PROFUNDIDAD_MAXIMA.

        One piece, the camera itself over all time, when it already fits: the
        moves of editar-yt-mid always do, and their filter does not change. A
        longer camera (one that jumps at every seam) is cut at half
        frames into windows with at most SEGMENTOS_POR_VENTANA items on any
        track; each window is a camera that holds only the items that touch it,
        starting from the value the full camera has there.
        """
        if self.profundidad() <= PROFUNDIDAD_MAXIMA:
            return [(None, None, self)]
        paso = 1 / self.fps()
        pistas = ('s', 'tx', 'ty', 'f', 'desenfoque')
        escalones = ('dx', 'dy', 'gx', 'gy')
        eventos = sorted([(seg[0], nombre) for nombre in pistas for seg in getattr(self, nombre).segmentos]
                         + [(t, nombre) for nombre in escalones for t, _v in getattr(self, nombre).pasos])
        cortes, cuenta = [], {}
        for t, nombre in eventos:
            if cuenta.get(nombre, 0) >= SEGMENTOS_POR_VENTANA:
                corte = (math.floor(t / paso + 0.5) - 0.5) * paso
                if not cortes or corte > cortes[-1] + paso:
                    cortes.append(corte)
                cuenta = {}
            cuenta[nombre] = cuenta.get(nombre, 0) + 1
        bordes = [-paso / 2] + cortes + [math.inf]
        ventanas = []
        for a, b in zip(bordes, bordes[1:]):
            parte = Camara(self.W, self.H, self.fps_num, self.fps_den)
            for nombre in pistas:
                original = getattr(self, nombre)
                dentro = [seg for seg in original.segmentos if seg[1] > a and seg[0] < b]
                nueva = Pista(original.valor(dentro[0][0] - 1e-9) if dentro else original.valor(max(a, 0.0)))
                nueva.segmentos = dentro
                setattr(parte, nombre, nueva)
            for nombre in escalones:
                original = getattr(self, nombre)
                nueva = Escalones(original.valor(max(a, 0.0)))
                nueva.pasos = [(t, v) for t, v in original.pasos if a < t < b]
                setattr(parte, nombre, nueva)
            parte.intervalos = self.intervalos
            ventanas.append((a, b, parte))
        return ventanas

    def expresiones(self):
        """The `perspective` corner expressions: {x0: ..., y0: ..., ...} and the tree for checks."""
        T = Ex.var('T')
        s, tx, ty = self.s.ex(T), self.tx.ex(T), self.ty.ex(T)
        f = self.f.ex(T)
        dx, dy = self.dx.ex(T), self.dy.ex(T)
        cx, cy = self.gx.ex(T), self.gy.ex(T)
        S = f * s
        Tx = cx + f * (tx - cx) + dx
        Ty = cy + f * (ty - cy) + dy
        izquierda = -Tx / S
        arriba = -Ty / S
        derecha = (self.W - Tx) / S
        abajo = (self.H - Ty) / S
        return {'x0': izquierda, 'y0': arriba, 'x1': derecha, 'y1': arriba,
                'x2': izquierda, 'y2': abajo, 'x3': derecha, 'y3': abajo}

    def filtro_perspectiva(self):
        """The perspective filter for ffmpeg, or '' if the camera never moves.

        A camera too deep for one expression (ventanas_de_expresion) becomes a
        chain of perspective filters, each enabled only inside its window: a
        disabled filter passes the frame through untouched.
        """
        if not self.intervalos:
            return ''
        T = f'((in-1)*{self.fps_den}/{self.fps_num})'
        habilitado = '+'.join(f'between(t,{_num(a - 0.5 / self.fps())},{_num(b + 0.5 / self.fps())})'
                              for a, b in fusionar(self.intervalos))
        filtros = []
        for a, b, parte in self.ventanas_de_expresion():
            arboles = parte.expresiones()
            partes = [f"{k}='{arbol.ffmpeg({'T': T})}'" for k, arbol in arboles.items()]
            enable = habilitado if a is None else f'between(t,{_num(a)},{_num(b) if b != math.inf else "1e9"})*({habilitado})'
            filtros.append('perspective=' + ':'.join(partes) + f":interpolation=cubic:eval=frame:enable='{enable}'")
        return ','.join(filtros)

    def fps(self):
        return self.fps_num / self.fps_den

    def comandos_desenfoque(self):
        """sendcmd lines that set gblur's sigma frame by frame during blur ramps."""
        if not self.intervalos_desenfoque:
            return '', ''
        lineas = []
        previo = None
        paso = 1 / self.fps()
        for a, b in fusionar(self.intervalos_desenfoque):
            n0 = int(math.floor(a * self.fps()))
            n1 = int(math.ceil(b * self.fps()))
            for n in range(n0, n1 + 1):
                sigma = max(0.01, round(self.desenfoque.valor(n * paso), 2))
                if sigma != previo:
                    # Half a frame before the frame: sendcmd fires on the first
                    # frame whose time is at or after the command.
                    lineas.append(f'{_num(max(0.0, (n - 0.5) * paso))} gblur sigma {sigma};')
                    previo = sigma
        habilitado = '+'.join(f'between(t,{_num(a)},{_num(b)})' for a, b in fusionar(self.intervalos_desenfoque))
        return '\n'.join(lineas) + '\n', habilitado

    def verificar_expresiones(self, cuadros):
        """Max difference between the ffmpeg trees and the Python model over the given frames.

        Each frame is evaluated with the tree of the window ffmpeg enables for it.
        """
        ventanas = [(a, b, parte.expresiones()) for a, b, parte in self.ventanas_de_expresion()]
        peor = 0.0
        for n in cuadros:
            t = n * self.fps_den / self.fps_num
            arboles = next(arb for a, b, arb in ventanas if a is None or a <= t < b)
            izquierda, arriba, derecha, abajo = self.vista(t)
            valores = {'T': t}
            esperado = {'x0': izquierda, 'y0': arriba, 'x1': derecha, 'y3': abajo}
            for clave, valor in esperado.items():
                peor = max(peor, abs(arboles[clave].eval(valores) - valor))
        return peor


def fusionar(intervalos):
    ordenados = sorted(intervalos)
    resultado = []
    for a, b in ordenados:
        if resultado and a <= resultado[-1][1] + 1e-6:
            resultado[-1] = (resultado[-1][0], max(resultado[-1][1], b))
        else:
            resultado.append((a, b))
    return resultado


# ---------------------------------------------------------------------------
# Targets
# ---------------------------------------------------------------------------

def acotar(camara, s, tx, ty):
    """The closest state with the same scale whose view stays inside the frame."""
    W, H = camara.W, camara.H
    s = max(1.0, s)
    tx = min(0.0, max(W - s * W, tx))
    ty = min(0.0, max(H - s * H, ty))
    return s, tx, ty


def centrar_en(camara, s, cx, cy):
    """State with scale s that puts source point (cx, cy) at the output center, inside the frame."""
    return acotar(camara, s, camara.W / 2 - s * cx, camara.H / 2 - s * cy)


def zona_a_estado(camara, zona, maximo=ZOOM_MAXIMO_PANTALLA, aire=0.12):
    x, y, w, h = zona
    s = min(camara.W / (w * (1 + aire)), camara.H / (h * (1 + aire)), maximo)
    return centrar_en(camara, s, x + w / 2, y + h / 2)


def encuadrar(camara, z, zona, centro_x):
    """State with scale <= z that puts the zone's center at output x `centro_x` and keeps
    the zone (with MARGEN_PERSONA) inside the view; the scale drops until it fits.

    Returns (s, tx, ty) or None if not even scale 1 fits.
    """
    x, y, w, h = zona
    mx, my = w * MARGEN_PERSONA, h * MARGEN_PERSONA
    escala = z
    while escala >= 1.0:
        alto_vista = camara.H / escala
        # Vertical: the view top has to sit between the zone's bottom minus the
        # view height and the zone's top, both with margin; the middle of that
        # range, inside the frame.
        alto_min = max(0.0, y + h + my - alto_vista)
        alto_max = min(camara.H - alto_vista, y - my)
        ancho_vista = camara.W / escala
        izq_min = max(0.0, x + w + mx - ancho_vista)
        izq_max = min(camara.W - ancho_vista, x - mx)
        if alto_min <= alto_max and izq_min <= izq_max:
            arriba = (alto_min + alto_max) / 2
            izquierda = (x + w / 2) - centro_x / escala
            izquierda = min(max(izquierda, izq_min), izq_max)
            return escala, -escala * izquierda, -escala * arriba
        escala = round(escala - 0.01, 4)
    return None


def centro_de_golpe(camara, t, fuerza, deseado, zona, sacudida=0.0):
    """The punch center closest to `deseado` (output px), or None.

    It keeps the view inside the recording and, with a zone, the zone inside
    the view, with room for the shake on top (`sacudida` px; 0.7 of it on y).
    """
    S, Tx, Ty, *_ = camara.estado(t)
    k = 1 - 1 / fuerza
    centro = []
    for eje, (d, borde, holgura) in enumerate(((deseado[0], camara.W, sacudida), (deseado[1], camara.H, sacudida * 0.7))):
        T = Tx if eje == 0 else Ty
        # The recording edges, in output pixels under the base camera.
        bajo = (T + holgura / fuerza) / k
        alto = (T + S * borde - (borde + holgura) / fuerza) / k
        if zona is not None:
            z0, z1 = (zona[0], zona[0] + zona[2]) if eje == 0 else (zona[1], zona[1] + zona[3])
            margen = (z1 - z0) * MARGEN_PERSONA
            z0o = (z0 - margen) * S + T
            z1o = (z1 + margen) * S + T
            alto = min(alto, (z0o - holgura / fuerza) / k)
            bajo = max(bajo, (z1o - (borde - holgura) / fuerza) / k)
        if bajo > alto:
            return None
        centro.append(min(max(d, bajo), alto))
    return tuple(centro)


def corta_a_la_persona(vista, persona):
    """True if the view shows only part of the person box (a cut face)."""
    if persona is None:
        return False
    izquierda, arriba, derecha, abajo = vista
    x, y, w, h = persona
    mx, my = w * MARGEN_PERSONA, h * MARGEN_PERSONA
    adentro = (x - mx >= izquierda - 0.5 and y - my >= arriba - 0.5
               and x + w + mx <= derecha + 0.5 and y + h + my <= abajo + 0.5)
    afuera = x + w <= izquierda or x >= derecha or y + h <= arriba or y >= abajo
    return not adentro and not afuera
