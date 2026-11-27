#!/usr/bin/env python3
"""
The overlay catalog: every animation type a plan can use, with its fields,
its markup and its GSAP tweens.

The design is the one approved on 2026-10-07 for a hand-built presentation
composition, carried over to code: same panel, same type scale, same easing.
Brand colors are read from brand/brand.json (tools/studio_config.py) at build
time, the isotype from `isotype` of brand.json (optional: without it the
overlays that show it leave it out) and the logo symbols from
brand/assets/logos.svg, the library that armar-presentacion-yt fills with
traer-logos.js. There is a single source for each part of the brand.

Timing rules, shared by every type (all in seconds on the cut timeline):

- An overlay appears LEAD before its "desde" word and leaves LEAD before its
  "hasta" word. Two overlays that share a word ("hasta" of one, "desde" of the
  next) end up back to back, never on top of each other.
- The chip (etiqueta) enters CHIP_DELAY after the overlay appears. The main
  line enters on the "desde" word itself.
- Every later line can carry its own word ("en"). Lines after the first sit in
  a growing wrapper (height 0 to auto) that opens GROW_AHEAD before the line,
  so a panel never shows the empty room of a line that has not arrived yet.
- A line without its own word enters CASCADE after the previous one.
- Panels fade out during EXIT_FADE, starting EXIT_BEFORE before the end.
"""

import html
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import studio_config  # noqa: E402  the brand colours, from brand/brand.json

LEAD = 0.2
CHIP_DELAY = 0.1
GROW_AHEAD = 0.05
CASCADE = 0.5
EXIT_BEFORE = 0.35
EXIT_FADE = 0.3
MIN_SHOWN = 1.0
MIN_VISIBLE = 0.3
"""An element has to be on screen at least this long before its overlay starts
leaving; otherwise nobody gets to read it."""

SIDES = ('izquierda', 'derecha')
NOTE_STYLES = {'serif': 'soft serif', 'suave': 'soft', 'tag': 'tag', 'tag-coral': 'tag coral'}
TAG_TONES = {'acento': 'tag', 'coral': 'tag coral'}

# Overlay-only tokens. They are not the deck's on purpose: the deck is read on
# a flat dark background and these overlays sit on top of live video, where the
# deck's text_soft and 0.10 hairline were too faint. Approved values from the
# 2026-10-07 composition; the soft text is colors.overlay_text_soft of brand.json.
SOFT_TEXT = studio_config.color('overlay_text_soft')
HAIRLINE_ALPHA = 0.12


LOGOS_FILE = studio_config.BRAND_DIR / 'assets' / 'logos.svg'
"""The logo library: one <symbol id="l-<slug>"> per logo, filled on demand by
.claude/skills/armar-presentacion-yt/assets/traer-logos.js. It can be empty."""


class Brand:
    """Colors from brand/brand.json, plus the isotype and the logo symbols."""

    TOKENS = {
        'deep': 'deep',
        'elevated': 'elevated',
        'accent': 'accent',
        'accent_dim': 'accent_dim',
        'coral': 'danger',
        'text': 'text',
    }

    def __init__(self, logos_file=None):
        self.colors = {key: studio_config.color(token) for key, token in self.TOKENS.items()}
        logos_file = Path(logos_file) if logos_file else LOGOS_FILE
        if logos_file.is_dir():
            logos_file = logos_file / 'logos.svg'
        logos = logos_file.read_text(encoding='utf-8') if logos_file.is_file() else ''
        self.symbols = {
            match.group(1): match.group(0)
            for match in re.finditer(r'<symbol[^>]*\bid="([^"]+)"[\s\S]*?</symbol>', logos)
        }
        isotype = studio_config.brand_image('isotype')
        self.isotype = studio_config.image_data_uri(isotype) if isotype else ''
        """The isotype as a data URI, or '' when brand.json has none."""

    def isotype_img(self, css_class, element_id):
        """The isotype <img>. Without an isotype it stays in the markup, hidden, so its tweens still find it."""
        if self.isotype:
            return f'<img class="{css_class}" id="{element_id}" src="{self.isotype}" alt="">'
        return f'<img class="{css_class}" id="{element_id}" alt="" style="display:none">'

    def rgba(self, key, alpha):
        value = self.colors[key].lstrip('#')
        red, green, blue = (int(value[i:i + 2], 16) for i in (0, 2, 4))
        return f'rgba({red},{green},{blue},{alpha})'

    def logo_id(self, name):
        """'openai' or 'l-openai' to the symbol id, or None if it does not exist."""
        candidate = name if str(name).startswith('l-') else f'l-{name}'
        return candidate if candidate in self.symbols else None


def fmt(value):
    text = f'{value:.3f}'.rstrip('0').rstrip('.')
    return text or '0'


# ---------------------------------------------------------------------------
# Field specs
# ---------------------------------------------------------------------------

class Field:
    """One field of an overlay type, with the doc that `animar.py catalogo` prints."""

    def __init__(self, name, kind, doc, required=False, **options):
        self.name = name
        self.kind = kind
        self.doc = doc
        self.required = required
        self.options = options


ETIQUETA = Field('etiqueta', 'texto', 'Chip de arriba, en mayúsculas y con el punto de acento.')


def nota_field(doc='Línea final.'):
    return Field(
        'nota', 'elemento',
        f'{doc} Estilo con "estilo": serif (default), suave, tag o tag-coral.',
        extra=('estilo',),
    )


TYPES = {}


def overlay_type(name, summary, fields):
    def register(builder):
        TYPES[name] = {'summary': summary, 'fields': fields, 'build': builder}
        return builder
    return register


# ---------------------------------------------------------------------------
# Build context
# ---------------------------------------------------------------------------

class Context:
    """What every builder needs: the timeline, the brand, the side and the errors."""

    def __init__(self, timeline, brand, side):
        self.timeline = timeline
        self.brand = brand
        self.side = side
        self.outward = -1 if side == 'izquierda' else 1
        self.errors = []
        self.warnings = []

    def error(self, message):
        self.errors.append(message)

    def anchor(self, value, where):
        from tiempos import PlanError
        try:
            return self.timeline.resolve(value, where)
        except PlanError as problem:
            self.error(str(problem))
            return None


class Overlay:
    """One overlay being built: its window, its markup helpers and its tweens."""

    def __init__(self, oid, kind, data, start, end, anchor_time, ctx, where):
        self.id = oid
        self.kind = kind
        self.data = data
        self.start = start
        self.end = end
        self.t = anchor_time
        self.ctx = ctx
        self.where = where
        self.js = []
        self.entrances = []
        self.exit_at = end - EXIT_BEFORE
        self.last_t = anchor_time

    # Markup -------------------------------------------------------------

    def eid(self, suffix):
        return f'{self.id}-{suffix}'

    def sel(self, suffix):
        return f'#{self.id}-{suffix}'

    def text(self, value, label):
        escaped = html.escape(str(value), quote=False)
        if escaped.count('*') % 2:
            self.ctx.error(f'{self.where} -> {label}: hay un asterisco sin cerrar en "{value}".')
            return escaped
        return re.sub(r'\*([^*]+)\*', r'<span class="serif ac">\1</span>', escaped)

    def chip(self, html_parts):
        label = self.data.get('etiqueta')
        if not label:
            return
        html_parts.append(
            f'<div class="chip" id="{self.eid("chip")}"><span class="dot"></span>'
            f'{self.text(label, "etiqueta")}</div>'
        )
        self.enter('chip', self.start + CHIP_DELAY, 12)

    def grow(self, suffix, inner, at):
        """Wrap `inner` in a growing container that opens right before `at`."""
        wrapper = f'w-{self.id}-{suffix}'
        self.js.append(f'tl.set("#{wrapper}", {{height:0}}, 0);')
        self.js.append(
            f'tl.to("#{wrapper}", {{height:"auto", duration:0.32, ease:"power2.out"}}, '
            f'{fmt(max(at - GROW_AHEAD, self.start))});'
        )
        return f'<div class="crece" id="{wrapper}">{inner}</div>'

    # Timing -------------------------------------------------------------

    def element_time(self, element, label):
        """When an element enters: its own word, or CASCADE after the previous one."""
        if element.get('en') is not None:
            t = self.ctx.anchor(element['en'], f'{self.where} -> {label} -> "en"')
            if t is None:
                return self.last_t
            if t < self.last_t - 1e-6:
                self.ctx.error(
                    f'{self.where} -> {label}: entra en {t:.2f} s, antes que el elemento '
                    f'anterior ({self.last_t:.2f} s). Los elementos van en el orden en que se dicen.'
                )
        else:
            t = self.last_t + CASCADE
        self.last_t = t
        return t

    def mark(self, label, t):
        self.entrances.append((label, t))

    # Tweens -------------------------------------------------------------

    def enter(self, suffix, t, y, duration=0.5, label=None):
        self.js.append(
            f'tl.fromTo("{self.sel(suffix)}", {{opacity:0, y:{y}}}, '
            f'{{opacity:1, y:0, duration:{fmt(duration)}, ease:"power3.out"}}, {fmt(t)});'
        )
        if label:
            self.mark(label, t)

    def pop(self, suffix, t, scale, duration, ease, label=None, extra_from='', extra_to=''):
        self.js.append(
            f'tl.fromTo("{self.sel(suffix)}", {{opacity:0, scale:{scale}{extra_from}}}, '
            f'{{opacity:1, scale:1{extra_to}, duration:{fmt(duration)}, ease:"{ease}"}}, {fmt(t)});'
        )
        if label:
            self.mark(label, t)

    def panel_exit(self, before=EXIT_BEFORE, duration=EXIT_FADE):
        self.exit_at = self.end - before
        self.js.append(
            f'tl.to("#{self.id} .panel", {{opacity:0, duration:{fmt(duration)}}}, {fmt(self.exit_at)});'
        )

    def note(self, field='nota', default_style='serif', y=14, duration=0.5):
        """The closing line of a panel, in a growing wrapper. Returns its markup."""
        element = self.data.get(field)
        if not element:
            return ''
        style = element.get('estilo', default_style)
        if style not in NOTE_STYLES:
            self.ctx.error(
                f'{self.where} -> {field}: estilo "{style}" no existe. '
                f'Opciones: {", ".join(NOTE_STYLES)}.'
            )
            style = default_style
        t = self.element_time(element, field)
        inner = (
            f'<div class="{NOTE_STYLES[style]}" id="{self.eid(field)}">'
            f'{self.text(element["texto"], field)}</div>'
        )
        self.enter(field, t, y, duration, label=field)
        return self.grow(field, inner, t)

    def capture_time(self):
        """A moment where everything of this overlay is on screen: for snapshots."""
        last = max([t for _label, t in self.entrances] + [self.t])
        return round(max(self.start + 0.1, min(last + 0.7, self.exit_at - 0.05)), 2)


def panel(inner, extra_class=''):
    return f'<div class="panel{(" " + extra_class) if extra_class else ""}">{"".join(inner)}</div>'


# ---------------------------------------------------------------------------
# Types
# ---------------------------------------------------------------------------

@overlay_type(
    'zocalo', 'Nombre y rol de quien habla, abajo, con el isotipo.',
    [
        Field('nombre', 'texto', 'Nombre de quien habla.', required=True),
        Field('rol', 'texto', 'Rol o bajada, en una línea.', required=True),
    ],
)
def build_zocalo(o):
    d = o.data
    s = o.start
    body = (
        '<div class="lowerthird">'
        f'<div class="lt-bar" id="{o.eid("bar")}"></div>'
        f'{o.ctx.brand.isotype_img("lt-iso", o.eid("iso"))}'
        '<div class="lt-txt">'
        f'<div class="lt-nombre" id="{o.eid("nombre")}">{o.text(d["nombre"], "nombre")}</div>'
        f'<div class="lt-rol" id="{o.eid("rol")}">{o.text(d["rol"], "rol")}</div>'
        '</div></div>'
    )
    o.js.append(f'tl.fromTo("{o.sel("bar")}", {{scaleY:0}}, {{scaleY:1, duration:0.4, ease:"power3.out"}}, {fmt(s + 0.1)});')
    o.pop('iso', s + 0.2, 0.6, 0.45, 'back.out(1.7)')
    o.enter('nombre', s + 0.3, 18, label='nombre')
    o.enter('rol', s + 0.5, 18, label='rol')
    o.exit_at = o.end - 0.5
    targets = ','.join(f'"{o.sel(x)}"' for x in ('bar', 'iso', 'nombre', 'rol'))
    o.js.append(
        f'tl.to([{targets}], {{opacity:0, x:{30 * o.ctx.outward}, duration:0.35, ease:"power2.in"}}, '
        f'{fmt(o.exit_at)});'
    )
    return body


@overlay_type(
    'titulo', 'Chip y título en dos líneas; la segunda va en serif y en el color de acento.',
    [
        ETIQUETA,
        Field('linea1', 'texto', 'Primera línea. Entra con la palabra de "desde".', required=True),
        Field('linea2', 'elemento', 'Segunda línea, en serif.'),
    ],
)
def build_titulo(o):
    d = o.data
    parts = []
    o.chip(parts)
    parts.append(f'<div class="h1" id="{o.eid("1")}">{o.text(d["linea1"], "linea1")}</div>')
    o.enter('1', o.t, 30, label='linea1')
    if d.get('linea2'):
        t = o.element_time(d['linea2'], 'linea2')
        inner = f'<div class="h1 serif" id="{o.eid("2")}">{o.text(d["linea2"]["texto"], "linea2")}</div>'
        parts.append(o.grow('2', inner, t))
        o.enter('2', t, 30, label='linea2')
    o.panel_exit()
    return panel(parts)


@overlay_type(
    'chips', 'Pastillas que entran de a una, con una línea final opcional.',
    [
        ETIQUETA,
        Field('items', 'elementos', 'Las pastillas (1 a 5). La primera entra con "desde" si no trae "en".',
              required=True, min=1, max=5),
        nota_field(),
    ],
)
def build_chips(o):
    d = o.data
    parts = []
    o.chip(parts)
    for index, item in enumerate(d['items'], 1):
        label = f'items[{index}]'
        t = o.t if index == 1 and item.get('en') is None else o.element_time(item, label)
        if index == 1:
            o.last_t = t
        inner = f'<div class="pill" id="{o.eid(index)}">{o.text(item["texto"], label)}</div>'
        parts.append(inner if index == 1 else o.grow(index, inner, t))
        o.pop(index, t, 0.7, 0.45, 'back.out(2)', label=label)
    parts.append(o.note())
    o.panel_exit()
    return panel(parts)


@overlay_type(
    'piramide', 'Capas apiladas, la más angosta arriba. Se arman de abajo hacia arriba, o aparecen tenues y se iluminan de a una.',
    [
        ETIQUETA,
        Field('capas', 'textos', 'Los nombres de las capas, de la base hacia arriba (2 a 7). Se numeran solas desde 01.',
              required=True, min=2, max=7),
        Field('modo', 'opcion', '"armar" (default): entran de abajo hacia arriba con "desde". '
              '"iluminar": aparecen tenues y se encienden de a una con "iluminar".',
              choices=('armar', 'iluminar'), default='armar'),
        Field('iluminar', 'momento', 'Cuándo empiezan a encenderse. Obligatorio con modo "iluminar".'),
        Field('etiquetas', 'elementos', 'Etiquetas debajo, en una fila (1 a 3). "tono": acento (default) o coral.',
              min=1, max=3, extra=('tono',)),
        nota_field(),
    ],
)
def build_piramide(o):
    d = o.data
    brand = o.ctx.brand
    parts = []
    o.chip(parts)
    layers = list(reversed(d['capas']))  # top row first
    count = len(layers)
    rows = []
    for row, name in enumerate(layers):
        top = 0.30 + 0.70 * row / count
        bottom = 0.30 + 0.70 * (row + 1) / count
        inset_top = (1 - top) / 2 * 100
        inset_bottom = (1 - bottom) / 2 * 100
        polygon = (
            f'polygon({inset_top:.2f}% 0, {100 - inset_top:.2f}% 0, '
            f'{100 - inset_bottom:.2f}% 100%, {inset_bottom:.2f}% 100%)'
        )
        rows.append(
            f'<div class="capa" id="{o.eid(f"c{row}")}" style="width:460px;clip-path:{polygon}">'
            f'<span class="n">{count - row:02d}</span><span class="t">{o.text(name, "capas")}</span></div>'
        )
    parts.append(f'<div class="piramide" id="{o.eid("pir")}">{"".join(rows)}</div>')

    mode = d.get('modo', 'armar')
    bottom_up = list(range(count - 1, -1, -1))
    if mode == 'armar' and d.get('iluminar') is not None:
        o.ctx.error(f'{o.where}: "iluminar" solo se usa con "modo": "iluminar".')
    if mode == 'armar':
        for step, row in enumerate(bottom_up):
            t = o.t + step * 0.16
            o.js.append(
                f'tl.fromTo("{o.sel(f"c{row}")}", {{opacity:0, y:30}}, '
                f'{{opacity:1, y:0, duration:0.45, ease:"power3.out"}}, {fmt(t)});'
            )
            o.mark('capas', t)
        o.last_t = o.t + (count - 1) * 0.16
    else:
        lit = None
        if d.get('iluminar') is None:
            o.ctx.error(f'{o.where}: con modo "iluminar" hace falta el momento "iluminar".')
        else:
            lit = o.ctx.anchor(d['iluminar'], f'{o.where} -> iluminar')
        for row in range(count):
            o.js.append(f'tl.set("{o.sel(f"c{row}")}", {{opacity:0, backgroundColor:"{brand.colors["elevated"]}"}}, 0);')
            o.js.append(f'tl.to("{o.sel(f"c{row}")}", {{opacity:0.35, duration:0.4}}, {fmt(o.t + 0.1)});')
        o.mark('capas', o.t + 0.1)
        if lit is not None:
            if lit < o.t:
                o.ctx.error(f'{o.where} -> iluminar: cae en {lit:.2f} s, antes de "desde" ({o.t:.2f} s).')
            for step, row in enumerate(bottom_up):
                t = lit + step * 0.17
                o.js.append(
                    f'tl.to("{o.sel(f"c{row}")}", {{opacity:1, backgroundColor:"{brand.colors["accent"]}", duration:0.2}}, {fmt(t)});'
                )
                o.js.append(
                    f'tl.to("{o.sel(f"c{row}")}", {{backgroundColor:"{brand.colors["elevated"]}", duration:0.35}}, {fmt(t + 0.22)});'
                )
                o.mark('iluminar', t)
            o.last_t = lit + (count - 1) * 0.17

    tags = d.get('etiquetas') or []
    if tags:
        tag_parts = []
        first = None
        for index, tag in enumerate(tags, 1):
            label = f'etiquetas[{index}]'
            tone = tag.get('tono', 'acento')
            if tone not in TAG_TONES:
                o.ctx.error(f'{o.where} -> {label}: tono "{tone}" no existe. Opciones: acento, coral.')
                tone = 'acento'
            t = o.element_time(tag, label)
            first = t if first is None else first
            tag_parts.append(f'<div class="{TAG_TONES[tone]}" id="{o.eid(f"t{index}")}">{o.text(tag["texto"], label)}</div>')
            o.js.append(
                f'tl.fromTo("{o.sel(f"t{index}")}", {{opacity:0, x:{20 * o.ctx.outward}}}, '
                f'{{opacity:1, x:0, duration:0.4, ease:"power3.out"}}, {fmt(t)});'
            )
            o.mark(label, t)
        parts.append(o.grow('tags', f'<div class="tags">{"".join(tag_parts)}</div>', first))
    parts.append(o.note())
    o.panel_exit()
    return panel(parts)


@overlay_type(
    'ecuacion', 'Una comparación A ≠ B: A arriba, el signo, B en serif y una línea final opcional.',
    [
        ETIQUETA,
        Field('a', 'texto', 'Lo de la izquierda de la comparación. Entra con "desde".', required=True),
        Field('signo', 'elemento', 'El signo, "≠" por default.'),
        Field('b', 'elemento', 'Lo de la derecha, en serif y en el color de acento.', required=True),
        nota_field(),
    ],
)
def build_ecuacion(o):
    d = o.data
    parts = []
    o.chip(parts)
    parts.append(f'<div class="h1" id="{o.eid("a")}">{o.text(d["a"], "a")}</div>')
    o.enter('a', o.t, 30, label='a')
    sign = d.get('signo') or {'texto': '≠'}
    t_sign = o.element_time(sign, 'signo')
    parts.append(o.grow('s', f'<div class="neq" id="{o.eid("s")}">{o.text(sign["texto"], "signo")}</div>', t_sign))
    o.pop('s', t_sign, 0.4, 0.5, 'back.out(2)', label='signo', extra_from=', rotation:-20', extra_to=', rotation:0')
    t_b = o.element_time(d['b'], 'b')
    parts.append(o.grow('b', f'<div class="h1 serif" id="{o.eid("b")}">{o.text(d["b"]["texto"], "b")}</div>', t_b))
    o.enter('b', t_b, 30, label='b')
    parts.append(o.note())
    o.panel_exit()
    return panel(parts)


@overlay_type(
    'logos', 'Fichas grandes de logos (o de texto) que entran de a una; opcionalmente se apagan.',
    [
        ETIQUETA,
        Field('items', 'items_logo', 'Las fichas (1 a 6): {"logo": "openai"} o {"texto": "+ lo que sea"}, cada una con su "en".',
              required=True, min=1, max=6),
        Field('apagar', 'momento', 'Cuándo se apagan las fichas (quedan tenues).'),
        nota_field(),
    ],
)
def build_logos(o):
    d = o.data
    parts = []
    o.chip(parts)
    tiles = []
    first = None
    selectors = []
    for index, item in enumerate(d['items'], 1):
        label = f'items[{index}]'
        t = o.element_time(item, label)
        first = t if first is None else first
        if 'logo' in item:
            tiles.append(
                f'<div class="tile" id="{o.eid(index)}"><svg viewBox="0 0 256 256" '
                f'preserveAspectRatio="xMidYMid meet"><use href="#{item["logo"]}"/></svg></div>'
            )
        else:
            tiles.append(f'<div class="tile mas" id="{o.eid(index)}">{o.text(item["texto"], label)}</div>')
        o.pop(index, t, 0.6, 0.4, 'back.out(2)', label=label)
        selectors.append(f'"{o.sel(index)}"')
    parts.append(o.grow('tiles', f'<div class="tiles">{"".join(tiles)}</div>', first))
    if d.get('apagar') is not None:
        t = o.ctx.anchor(d['apagar'], f'{o.where} -> apagar')
        if t is not None:
            if t < o.last_t:
                o.ctx.error(f'{o.where} -> apagar: cae en {t:.2f} s, antes de que entre la última ficha.')
            o.js.append(
                f'tl.to([{",".join(selectors)}], {{opacity:0.32, scale:0.92, duration:0.6, ease:"power2.out"}}, {fmt(t)});'
            )
            o.mark('apagar', t)
            o.last_t = max(o.last_t, t)
    parts.append(o.note())
    o.panel_exit()
    return panel(parts)


@overlay_type(
    'anillo', 'Puntos que cierran un círculo, con un número o un texto corto en el centro.',
    [
        ETIQUETA,
        Field('centro', 'elemento', 'Lo del centro, hasta 8 caracteres ("360°", "24/7").', required=True, max_chars=8),
        Field('puntos', 'entero', 'Cuántos puntos (8 a 32, default 16). Empiezan a entrar con "desde".',
              min=8, max=32, default=16),
        nota_field('Línea debajo del anillo.'),
    ],
)
def build_anillo(o):
    d = o.data
    parts = []
    o.chip(parts)
    count = d.get('puntos', 16)
    step = 360 / count
    dots = ''.join(
        f'<div class="pt" id="{o.eid(f"p{i}")}" style="transform:rotate({fmt(i * step)}deg) translateY(-170px)"></div>'
        for i in range(count)
    )
    for i in range(count):
        o.pop(f'p{i}', o.t + i * 0.045, 0, 0.18, 'back.out(3)')
    o.mark('puntos', o.t)
    o.last_t = o.t
    center = d['centro']
    if center.get('en') is None:
        # Without its own word, the center lands right after the ring closes.
        t = o.t + (count - 1) * 0.045 + 0.1
        o.last_t = t
    else:
        t = o.element_time(center, 'centro')
    parts.append(f'<div class="anillo">{dots}<div class="v360" id="{o.eid("num")}">{o.text(center["texto"], "centro")}</div></div>')
    o.pop('num', t, 0.6, 0.45, 'back.out(2)', label='centro')
    parts.append(o.note(y=12, duration=0.35))
    o.panel_exit(before=0.3, duration=0.25)
    return panel(parts, 'centro')


@overlay_type(
    'lista', 'Líneas que entran de a una, cada una con su palabra.',
    [
        ETIQUETA,
        Field('lineas', 'elementos', 'Las líneas (1 a 5). La primera entra con "desde" si no trae "en".',
              required=True, min=1, max=5),
    ],
)
def build_lista(o):
    d = o.data
    parts = []
    o.chip(parts)
    for index, line in enumerate(d['lineas'], 1):
        label = f'lineas[{index}]'
        t = o.t if index == 1 and line.get('en') is None else o.element_time(line, label)
        if index == 1:
            o.last_t = t
        inner = f'<div class="h2" id="{o.eid(index)}">{o.text(line["texto"], label)}</div>'
        parts.append(inner if index == 1 else o.grow(index, inner, t))
        o.enter(index, t, 26, label=label)
    o.panel_exit()
    return panel(parts)


@overlay_type(
    'tachado', 'Un título y debajo una palabra grande que se tacha.',
    [
        ETIQUETA,
        Field('titulo', 'texto', 'El título. Entra con "desde".', required=True),
        Field('palabra', 'elemento', 'La palabra que se tacha, hasta 14 caracteres.', required=True, max_chars=14),
        Field('tachar', 'momento', 'Cuándo se tacha. Sin esto, medio segundo después de que entra la palabra.'),
    ],
)
def build_tachado(o):
    d = o.data
    parts = []
    o.chip(parts)
    parts.append(f'<div class="h1" id="{o.eid("1")}">{o.text(d["titulo"], "titulo")}</div>')
    o.enter('1', o.t, 26, label='titulo')
    word = d['palabra']
    t = o.element_time(word, 'palabra')
    size = len(word['texto'])
    size_class = '' if size <= 4 else (' mediana' if size <= 7 else ' chica')
    inner = (
        f'<div class="abc{size_class}" id="{o.eid("2")}">{o.text(word["texto"], "palabra")}'
        f'<div class="tacha" id="{o.eid("3")}"></div></div>'
    )
    parts.append(o.grow('2', inner, t))
    o.pop('2', t, 0.8, 0.35, 'power3.out', label='palabra')
    if d.get('tachar') is not None:
        strike = o.ctx.anchor(d['tachar'], f'{o.where} -> tachar')
        if strike is not None and strike < t:
            o.ctx.error(f'{o.where} -> tachar: cae en {strike:.2f} s, antes de que entre la palabra ({t:.2f} s).')
        strike = t + 0.5 if strike is None else strike
    else:
        strike = t + 0.5
    o.js.append(
        f'tl.fromTo("{o.sel("3")}", {{scaleX:0}}, {{scaleX:1, duration:0.35, ease:"power2.out"}}, {fmt(strike)});'
    )
    o.mark('tachar', strike)
    o.panel_exit()
    return panel(parts)


@overlay_type(
    'concepto', 'Chip, título y bajada: una idea fuerza con su explicación corta.',
    [
        ETIQUETA,
        Field('titulo', 'texto', 'El título. Entra con "desde".', required=True),
        Field('bajada', 'elemento', 'La bajada, en texto suave.'),
    ],
)
def build_concepto(o):
    d = o.data
    parts = []
    o.chip(parts)
    parts.append(f'<div class="h2" id="{o.eid("1")}">{o.text(d["titulo"], "titulo")}</div>')
    o.enter('1', o.t, 24, label='titulo')
    if d.get('bajada'):
        t = o.element_time(d['bajada'], 'bajada')
        inner = f'<div class="soft" id="{o.eid("2")}">{o.text(d["bajada"]["texto"], "bajada")}</div>'
        parts.append(o.grow('2', inner, t))
        o.enter('2', t, 14, label='bajada')
    o.panel_exit()
    return panel(parts)


@overlay_type(
    'herramientas', 'Una fila de logos chicos que entran en cascada, una línea que crece y una etiqueta.',
    [
        ETIQUETA,
        Field('logos', 'logos', 'Los logos (1 a 6), en el orden en que entran, desde "desde".',
              required=True, min=1, max=6),
        Field('linea', 'momento', 'Cuándo crece la línea. Sin esto, después del último logo.'),
        nota_field('Etiqueta final.'),
    ],
)
def build_herramientas(o):
    d = o.data
    parts = []
    o.chip(parts)
    tiles = []
    for index, logo in enumerate(d['logos'], 1):
        tiles.append(
            f'<div class="tile" id="{o.eid(index)}"><svg viewBox="0 0 256 256" '
            f'preserveAspectRatio="xMidYMid meet"><use href="#{logo}"/></svg></div>'
        )
        t = o.t + 0.1 + (index - 1) * 0.15
        o.js.append(
            f'tl.fromTo("{o.sel(index)}", {{opacity:0, y:20}}, '
            f'{{opacity:1, y:0, duration:0.35, ease:"power3.out"}}, {fmt(t)});'
        )
        o.mark('logos', t)
    o.last_t = o.t + 0.1 + (len(d['logos']) - 1) * 0.15
    parts.append(f'<div class="tiles seis">{"".join(tiles)}</div>')
    parts.append(f'<div class="linea" id="{o.eid("linea")}"></div>')
    if d.get('linea') is not None:
        t = o.ctx.anchor(d['linea'], f'{o.where} -> linea')
        if t is not None and t < o.last_t:
            o.ctx.error(f'{o.where} -> linea: cae en {t:.2f} s, antes de que entre el último logo.')
        t = o.last_t + 0.4 if t is None else t
    else:
        t = o.last_t + 0.4
    o.js.append(
        f'tl.fromTo("{o.sel("linea")}", {{scaleX:0}}, {{scaleX:1, duration:0.8, ease:"power2.inOut"}}, {fmt(t)});'
    )
    o.mark('linea', t)
    o.last_t = max(o.last_t, t)
    parts.append(o.note())
    o.panel_exit()
    return panel(parts)


@overlay_type(
    'pasos', 'Un título corto y una fila de puntos que aparecen: para "paso a paso".',
    [
        ETIQUETA,
        Field('titulo', 'texto', 'El título. Entra con "desde".', required=True),
        Field('cantidad', 'entero', 'Cuántos puntos (2 a 6, default 3).', min=2, max=6, default=3),
    ],
)
def build_pasos(o):
    d = o.data
    parts = []
    o.chip(parts)
    parts.append(f'<div class="h2" id="{o.eid("1")}">{o.text(d["titulo"], "titulo")}</div>')
    o.enter('1', o.t, 20, label='titulo')
    count = d.get('cantidad', 3)
    parts.append('<div class="steps">' + ''.join(f'<span id="{o.eid(f"s{k}")}"></span>' for k in range(count)) + '</div>')
    for k in range(count):
        t = o.t + 0.24 + k * 0.14
        o.pop(f's{k}', t, 0, 0.25, 'back.out(3)')
        o.mark('puntos', t)
    o.panel_exit()
    return panel(parts)


@overlay_type(
    'cierre', 'Velo sobre el lado libre, isotipo y una frase de salida.',
    [
        Field('texto', 'texto', 'La frase. Con *asteriscos* va en serif y en el color de acento.', required=True),
    ],
)
def build_cierre(o):
    d = o.data
    s = o.start
    body = (
        f'<div class="velo" id="{o.eid("velo")}" style="opacity:0"></div>'
        f'<div class="outro" id="{o.eid("outro")}">'
        f'{o.ctx.brand.isotype_img("ou-iso", o.eid("iso"))}'
        f'<div class="ou-txt" id="{o.eid("txt")}">{o.text(d["texto"], "texto")}</div></div>'
    )
    o.js.append(f'tl.fromTo("{o.sel("velo")}", {{opacity:0}}, {{opacity:1, duration:0.6, ease:"power2.out"}}, {fmt(s + 0.1)});')
    o.pop('iso', s + 0.4, 0.7, 0.5, 'back.out(1.8)')
    o.enter('txt', s + 0.7, 24, label='texto')
    if o.end < o.ctx.timeline.duration - 0.1:
        o.exit_at = o.end - EXIT_BEFORE
        o.js.append(
            f'tl.to(["{o.sel("velo")}","{o.sel("outro")}"], {{opacity:0, duration:{fmt(EXIT_FADE)}}}, {fmt(o.exit_at)});'
        )
    else:
        o.exit_at = o.end
    return body


# ---------------------------------------------------------------------------
# Stylesheet
# ---------------------------------------------------------------------------

DESIGN_SIZE = (1920, 1080)


def stylesheet(brand, side, stage):
    """The approved CSS, with the free side and the output size as parameters.

    Every colour and family is a variable of the brand theme
    (studio_config.theme_head(), in the document's <head>); --coral, --soft and
    --hair are the short names these rules use. Every overlay is laid out
    inside a .escena of DESIGN_SIZE, the coordinates of the approved design,
    scaled as a whole to the output size. The text is rasterized at the output
    size, so it stays sharp; the design does not move.
    """
    edge = 'left' if side == 'izquierda' else 'right'
    veil_angle = 90 if side == 'izquierda' else 270
    width, height = stage
    scale = width / DESIGN_SIZE[0]
    return f'''
      * {{ margin:0; padding:0; box-sizing:border-box; }}
      html, body {{ width:{width}px; height:{height}px; overflow:hidden; background:#000; }}
      body {{ font-family:var(--f-body), sans-serif; color:var(--text); }}
      :root {{ --coral:var(--danger); --soft:var(--overlay-text-soft); --hair:rgba(var(--text-rgb), {HAIRLINE_ALPHA}); }}
      .capa-overlay {{ position:absolute; inset:0; pointer-events:none; }}
      .escena {{ position:absolute; left:0; top:0; width:{DESIGN_SIZE[0]}px; height:{DESIGN_SIZE[1]}px;
                 transform:scale({scale:.6f}); transform-origin:0 0; }}
      .crece {{ overflow:hidden; }}
      .serif {{ font-family:var(--f-emphasis), serif; font-style:italic; font-weight:400; }}
      .ac {{ color:var(--accent); }}
      .panel {{ position:absolute; {edge}:90px; top:170px; width:560px; padding:38px 40px;
               background:linear-gradient(160deg, rgba(var(--elevated-rgb), 0.92), rgba(var(--deep-rgb), 0.86));
               border:1px solid var(--hair); border-radius:24px;
               box-shadow:0 30px 80px rgba(0,0,0,0.45); }}
      .panel.centro {{ display:flex; flex-direction:column; align-items:center; padding:46px 40px 40px; }}
      .chip {{ display:inline-flex; align-items:center; gap:10px; font-family:var(--f-mono), monospace;
               font-weight:700; font-size:18px; letter-spacing:0.16em; text-transform:uppercase;
               color:var(--accent); margin-bottom:22px; }}
      .chip .dot {{ width:10px; height:10px; border-radius:50%; background:var(--accent);
                    box-shadow:0 0 14px var(--accent); }}
      .h1 {{ font-family:var(--f-titles), sans-serif; font-weight:800; font-size:62px; line-height:1.04; letter-spacing:-0.01em; }}
      .h1.serif {{ font-family:var(--f-emphasis), serif; font-weight:400; font-size:70px; color:var(--accent); line-height:1.0; margin-top:6px; }}
      .h2 {{ font-family:var(--f-titles), sans-serif; font-weight:800; font-size:52px; line-height:1.15; }}
      .h2 .serif {{ font-size:60px; }}
      .soft {{ font-size:26px; color:var(--soft); margin-top:18px; line-height:1.35; }}
      .soft.serif {{ font-size:36px; color:var(--text); }}
      .pill {{ display:block; width:fit-content; margin:12px 0; padding:14px 26px; border-radius:999px;
               font-family:var(--f-titles), sans-serif; font-weight:700; font-size:34px;
               background:rgba(var(--accent-rgb), 0.10); border:1.5px solid rgba(var(--accent-rgb), 0.55); }}
      .tags {{ display:flex; gap:14px; margin-top:24px; }}
      .tag {{ display:inline-block; padding:10px 20px; border-radius:12px; font-family:var(--f-titles), sans-serif;
              font-weight:700; font-size:26px; background:rgba(var(--accent-rgb), 0.14); color:var(--accent);
              border:1px solid rgba(var(--accent-rgb), 0.45); margin-top:18px; }}
      .tag.coral {{ background:rgba(var(--danger-rgb), 0.12); color:var(--coral); border-color:rgba(var(--danger-rgb), 0.5); }}
      .neq {{ font-family:var(--f-titles), sans-serif; font-weight:900; font-size:110px; line-height:1; color:var(--coral); margin:4px 0; }}
      .piramide {{ display:flex; flex-direction:column; align-items:center; gap:7px; margin-top:6px; }}
      .capa {{ height:62px; display:flex; align-items:center; justify-content:center; gap:12px;
               background:var(--elevated); border-top:1px solid rgba(var(--accent-rgb), 0.35);
               background-image:linear-gradient(180deg, rgba(var(--accent-rgb), 0.22), rgba(var(--accent-rgb), 0.06)); }}
      .capa .n {{ font-family:var(--f-mono), monospace; font-weight:700; font-size:18px; color:var(--accent); }}
      .capa .t {{ font-family:var(--f-titles), sans-serif; font-weight:800; font-size:24px; }}
      .tiles {{ display:flex; gap:18px; flex-wrap:wrap; }}
      .tiles.seis {{ gap:14px; }}
      .tile {{ width:132px; height:132px; border-radius:22px; background:rgba(var(--text-rgb), 0.06);
               border:1px solid var(--hair); display:flex; align-items:center; justify-content:center; }}
      .tiles.seis .tile {{ width:146px; height:110px; }}
      .tile svg {{ width:62%; height:62%; }}
      .tile.mas {{ width:150px; font-family:var(--f-titles), sans-serif; font-weight:700; font-size:24px; color:var(--soft); text-align:center; }}
      .linea {{ height:4px; margin-top:22px; border-radius:2px; transform-origin:left center;
                background:linear-gradient(90deg, var(--accent), rgba(var(--accent-rgb), 0.2)); }}
      .anillo {{ position:relative; width:380px; height:380px; display:flex; align-items:center; justify-content:center; }}
      .pt {{ position:absolute; left:calc(50% - 9px); top:calc(50% - 9px); width:18px; height:18px; border-radius:50%;
             background:var(--accent); box-shadow:0 0 16px var(--accent); }}
      .v360 {{ font-family:var(--f-titles), sans-serif; font-weight:900; font-size:104px; }}
      .steps {{ display:flex; gap:16px; margin-top:22px; }}
      .steps span {{ width:46px; height:46px; border-radius:50%; border:3px solid var(--accent); background:rgba(var(--accent-rgb), 0.18); }}
      .abc {{ position:relative; display:inline-block; margin-top:18px; font-family:var(--f-titles), sans-serif;
              font-weight:900; font-size:120px; color:rgba(var(--text-rgb), 0.85); line-height:1; }}
      .abc.mediana {{ font-size:84px; }}
      .abc.chica {{ font-size:60px; }}
      .tacha {{ position:absolute; left:-12px; right:-12px; top:50%; height:12px; margin-top:-6px; border-radius:6px;
                background:var(--coral); transform-origin:left center; }}
      .lowerthird {{ position:absolute; {edge}:90px; bottom:110px; display:flex; align-items:center; gap:22px;
                     padding:22px 34px 22px 26px; border-radius:22px;
                     background:linear-gradient(160deg, rgba(var(--elevated-rgb), 0.92), rgba(var(--deep-rgb), 0.88)); border:1px solid var(--hair); }}
      .lt-bar {{ width:6px; height:84px; border-radius:3px; background:var(--accent); transform-origin:center bottom; }}
      .lt-iso {{ width:72px; height:72px; object-fit:contain; }}
      .lt-nombre {{ font-family:var(--f-titles), sans-serif; font-weight:800; font-size:44px; line-height:1.05; }}
      .lt-rol {{ font-size:24px; color:var(--soft); margin-top:6px; }}
      .velo {{ position:absolute; inset:0; background:linear-gradient({veil_angle}deg, rgba(var(--deep-rgb), 0.96) 0%, rgba(var(--deep-rgb), 0.86) 45%, rgba(var(--deep-rgb), 0.35) 100%); }}
      .outro {{ position:absolute; {edge}:120px; top:50%; transform:translateY(-50%); display:flex; align-items:center; gap:34px; }}
      .ou-iso {{ width:150px; height:150px; object-fit:contain; }}
      .ou-txt {{ font-family:var(--f-titles), sans-serif; font-weight:800; font-size:96px; line-height:1; }}
      .ou-txt .serif {{ font-size:112px; }}'''


GSAP = 'https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js'


def document(overlays_html, timeline_js, defs, duration, side, brand, stage):
    width, height = stage
    return f'''<!doctype html>
<html lang="{html.escape(studio_config.language())}">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width={width}, height={height}" />
    {studio_config.theme_head()}
    <script src="{GSAP}"></script>
    <style>{stylesheet(brand, side, stage)}
    </style>
  </head>
  <body>
    <svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs>{defs}</defs></svg>
    <div id="root" data-composition-id="main" data-start="0" data-duration="{duration}" data-width="{width}" data-height="{height}">
      <video id="a-roll" class="clip" src="cuerpo.mp4" playsinline data-start="0" data-duration="{duration}" data-track-index="0"
        style="position:absolute; inset:0; width:100%; height:100%; object-fit:cover" data-has-audio="true"></video>
      {overlays_html}
    </div>
    <script>
      window.__timelines = window.__timelines || {{}};
      const tl = gsap.timeline({{ paused: true }});
      {timeline_js}
      window.__timelines["main"] = tl;
    </script>
  </body>
</html>
'''


# ---------------------------------------------------------------------------
# Plan: fields, windows and the whole composition
# ---------------------------------------------------------------------------

COMMON_KEYS = {'id', 'tipo', 'desde', 'hasta', 'duracion'}
ID_PATTERN = re.compile(r'^[a-z][a-z0-9-]{0,30}$')


def _is_text(value):
    return isinstance(value, str) and value.strip() != ''


def _element(value, field, ctx, where):
    """A text or {"texto", "en", ...} to a dict, or None after recording an error."""
    if isinstance(value, str):
        value = {'texto': value}
    if not isinstance(value, dict):
        ctx.error(f'{where}: se espera un texto o un objeto {{"texto": ..., "en": ...}}.')
        return None
    allowed = {'texto', 'en', *field.options.get('extra', ())}
    unknown = set(value) - allowed
    if unknown:
        ctx.error(f'{where}: no entiendo {sorted(unknown)}. Se aceptan: {", ".join(sorted(allowed))}.')
        return None
    if not _is_text(value.get('texto')):
        ctx.error(f'{where}: falta "texto".')
        return None
    limit = field.options.get('max_chars')
    if limit and len(value['texto']) > limit:
        ctx.error(f'{where}: "{value["texto"]}" tiene {len(value["texto"])} caracteres; el máximo es {limit}.')
        return None
    return value


def _count_ok(items, field, ctx, where):
    low, high = field.options.get('min', 1), field.options.get('max', 99)
    if not isinstance(items, list) or not (low <= len(items) <= high):
        ctx.error(f'{where}: se espera una lista de {low} a {high}.')
        return False
    return True


def normalize_field(field, value, ctx, where):
    """Checks one field and returns its normalized value (None on error)."""
    kind = field.kind
    if kind == 'texto':
        if not _is_text(value):
            ctx.error(f'{where}: se espera un texto no vacío.')
            return None
        return value
    if kind == 'elemento':
        return _element(value, field, ctx, where)
    if kind == 'elementos':
        if not _count_ok(value, field, ctx, where):
            return None
        items = [_element(item, field, ctx, f'{where}[{i}]') for i, item in enumerate(value, 1)]
        return items if all(items) else None
    if kind == 'momento':
        return value
    if kind == 'entero':
        low, high = field.options['min'], field.options['max']
        if not isinstance(value, int) or isinstance(value, bool) or not (low <= value <= high):
            ctx.error(f'{where}: se espera un entero entre {low} y {high}.')
            return None
        return value
    if kind == 'opcion':
        if value not in field.options['choices']:
            ctx.error(f'{where}: "{value}" no es una opción. Opciones: {", ".join(field.options["choices"])}.')
            return None
        return value
    if kind == 'textos':
        if not _count_ok(value, field, ctx, where):
            return None
        if not all(_is_text(item) for item in value):
            ctx.error(f'{where}: todos tienen que ser textos no vacíos.')
            return None
        return value
    if kind == 'logos':
        if not _count_ok(value, field, ctx, where):
            return None
        found = []
        for index, name in enumerate(value, 1):
            symbol = ctx.brand.logo_id(name) if isinstance(name, str) else None
            if not symbol:
                ctx.error(_unknown_logo(name, ctx, f'{where}[{index}]'))
                return None
            found.append(symbol)
        return found
    if kind == 'items_logo':
        if not _count_ok(value, field, ctx, where):
            return None
        items = []
        for index, item in enumerate(value, 1):
            spot = f'{where}[{index}]'
            if isinstance(item, str):
                item = {'logo': item}
            if not isinstance(item, dict) or ('logo' in item) == ('texto' in item):
                ctx.error(f'{spot}: cada ficha lleva "logo" o "texto", uno de los dos, y opcionalmente "en".')
                return None
            unknown = set(item) - {'logo', 'texto', 'en'}
            if unknown:
                ctx.error(f'{spot}: no entiendo {sorted(unknown)}.')
                return None
            if 'logo' in item:
                symbol = ctx.brand.logo_id(item['logo']) if isinstance(item['logo'], str) else None
                if not symbol:
                    ctx.error(_unknown_logo(item['logo'], ctx, spot))
                    return None
                item = dict(item, logo=symbol)
            elif not _is_text(item['texto']):
                ctx.error(f'{spot}: "texto" vacío.')
                return None
            items.append(item)
        return items
    raise RuntimeError(f'Tipo de campo sin implementar: {kind}')


def _unknown_logo(name, ctx, where):
    available = ', '.join(sorted(s[2:] for s in ctx.brand.symbols))
    return (
        f'{where}: el logo "{name}" no existe en logos.svg. Disponibles: {available}. '
        'Uno nuevo se suma con traer-logos.js de armar-presentacion-yt.'
    )


def build_plan(plan, timeline, brand, data_duration, stage=DESIGN_SIZE):
    """Validates a plan and builds the composition.

    Returns (document_html, overlays, warnings). Raises PlanInvalid with every
    problem found; in that case nothing has been written anywhere.
    """
    ctx = Context(timeline, brand, 'izquierda')
    if not isinstance(plan, dict):
        raise PlanInvalid(['El plan tiene que ser un objeto JSON con "lado" y "overlays".'])
    unknown = {key for key in plan if not key.startswith('_')} - {'lado', 'titulo', 'overlays'}
    if unknown:
        ctx.error(f'plan: no entiendo {sorted(unknown)}. Se aceptan "lado", "titulo" y "overlays" '
                  '(las claves que empiezan con "_" se ignoran: sirven de comentario).')
    side = plan.get('lado')
    if side not in SIDES:
        ctx.error('plan: "lado" es obligatorio y vale "izquierda" o "derecha": el lado libre del '
                  'encuadre, donde van las animaciones.')
    else:
        ctx.side = side
        ctx.outward = -1 if side == 'izquierda' else 1
    raw_overlays = plan.get('overlays')
    if not isinstance(raw_overlays, list) or not raw_overlays:
        ctx.error('plan: "overlays" tiene que ser una lista con al menos un overlay.')
        raise PlanInvalid(ctx.errors)

    pending = []
    seen_ids = set()
    for position, raw in enumerate(raw_overlays, 1):
        where = f'overlay {position}'
        if not isinstance(raw, dict):
            ctx.error(f'{where}: tiene que ser un objeto.')
            continue
        kind = raw.get('tipo')
        if kind not in TYPES:
            ctx.error(f'{where}: el tipo "{kind}" no existe. Tipos: {", ".join(TYPES)}.')
            continue
        oid = raw.get('id') or f'{kind}-{position}'
        where = f'overlay {position} ({oid})'
        if not isinstance(oid, str) or not ID_PATTERN.match(oid):
            ctx.error(f'{where}: "id" va en minúsculas, empieza con letra y lleva solo letras, números y guiones.')
            continue
        if oid in seen_ids:
            ctx.error(f'{where}: el id "{oid}" está repetido.')
            continue
        seen_ids.add(oid)
        spec = TYPES[kind]
        names = {field.name for field in spec['fields']}
        unknown = set(raw) - COMMON_KEYS - names
        if unknown:
            ctx.error(f'{where}: {kind} no tiene {sorted(unknown)}. Sus campos: {", ".join(sorted(names))}.')
            continue
        data = {}
        ok = True
        for field in spec['fields']:
            if field.name not in raw:
                if field.required:
                    ctx.error(f'{where}: falta "{field.name}" ({field.doc})')
                    ok = False
                elif 'default' in field.options:
                    data[field.name] = field.options['default']
                continue
            value = normalize_field(field, raw[field.name], ctx, f'{where} -> {field.name}')
            if value is None:
                ok = False
            else:
                data[field.name] = value
        if 'desde' not in raw:
            ctx.error(f'{where}: falta "desde", el momento en que aparece.')
            continue
        if 'hasta' in raw and 'duracion' in raw:
            ctx.error(f'{where}: va "hasta" o "duracion", no los dos.')
            continue
        anchor_time = ctx.anchor(raw['desde'], f'{where} -> desde')
        if anchor_time is None or not ok:
            continue
        start = round(max(0.0, anchor_time - LEAD), 3)
        end = None
        if 'hasta' in raw:
            until = ctx.anchor(raw['hasta'], f'{where} -> hasta')
            if until is None:
                continue
            end = round(until - LEAD, 3)
        elif 'duracion' in raw:
            length = raw['duracion']
            if not isinstance(length, (int, float)) or isinstance(length, bool) or length <= 0:
                ctx.error(f'{where}: "duracion" tiene que ser un número positivo de segundos.')
                continue
            end = round(start + float(length), 3)
        pending.append({'id': oid, 'kind': kind, 'data': data, 'start': start, 'end': end,
                        't': anchor_time, 'where': where})

    if pending:
        last = max(pending, key=lambda item: item['start'])
        for item in pending:
            if item['end'] is None:
                if item is last:
                    item['end'] = data_duration
                else:
                    ctx.error(f'{item["where"]}: falta "hasta". Solo el último overlay puede omitirlo.')
    windows = []
    for item in pending:
        if item['end'] is None:
            continue
        if item['end'] > data_duration + 1e-3:
            ctx.error(f'{item["where"]}: termina en {item["end"]:.2f} s y el video dura {data_duration:.2f} s.')
            continue
        if item['end'] - item['start'] < MIN_SHOWN:
            ctx.error(
                f'{item["where"]}: queda en pantalla {item["end"] - item["start"]:.2f} s '
                f'({item["start"]:.2f} a {item["end"]:.2f}); el mínimo es {MIN_SHOWN} s. Revisar "desde" y "hasta".'
            )
            continue
        windows.append(item)
    windows.sort(key=lambda item: item['start'])
    for before, after in zip(windows, windows[1:]):
        if before['end'] > after['start'] + 1e-6:
            ctx.error(
                f'{before["where"]} ({before["start"]:.2f} a {before["end"]:.2f} s) se pisa con '
                f'{after["where"]} ({after["start"]:.2f} a {after["end"]:.2f} s). Usar como "hasta" del primero '
                'la misma palabra que el "desde" del segundo deja uno pegado al otro.'
            )

    built = []
    for item in windows:
        overlay = Overlay(item['id'], item['kind'], item['data'], item['start'], item['end'],
                          item['t'], ctx, item['where'])
        body = TYPES[item['kind']]['build'](overlay)
        for label, t in overlay.entrances:
            if t < overlay.start - 1e-6:
                ctx.error(f'{overlay.where} -> {label}: entra en {t:.2f} s, antes de que aparezca el overlay '
                          f'({overlay.start:.2f} s).')
            elif t > overlay.exit_at - MIN_VISIBLE + 1e-6:
                ctx.error(
                    f'{overlay.where} -> {label}: entra en {t:.2f} s y el overlay empieza a irse en '
                    f'{overlay.exit_at:.2f} s, así que no se llega a ver. Correr "hasta" a una palabra posterior '
                    'o adelantar el "en".'
                )
        built.append((overlay, body))

    if ctx.errors:
        raise PlanInvalid(ctx.errors)
    if not 10 <= len(built) <= 15:
        ctx.warnings.append(f'El plan tiene {len(built)} overlays; la capacidad apunta a entre 10 y 15.')

    used_logos = set()
    for overlay, _body in built:
        for item in overlay.data.get('items') or []:
            if isinstance(item, dict) and 'logo' in item:
                used_logos.add(item['logo'])
        for logo in overlay.data.get('logos') or []:
            used_logos.add(logo)
    defs = '\n'.join(brand.symbols[logo] for logo in sorted(used_logos))
    clips = '\n      '.join(
        f'<div id="{o.id}" class="clip capa-overlay" data-start="{fmt(o.start)}" '
        f'data-duration="{fmt(o.end - o.start)}" data-track-index="1"><div class="escena">{body}</div></div>'
        for o, body in built
    )
    tweens = '\n      '.join(line for o, _body in built for line in o.js)
    doc = document(clips, tweens, defs, fmt(data_duration), ctx.side, brand, stage)
    summary = [{
        'id': o.id,
        'tipo': o.kind,
        'inicio': o.start,
        'fin': o.end,
        'captura': o.capture_time(),
        'entradas': [[label, round(t, 2)] for label, t in o.entrances],
    } for o, _body in built]
    return doc, summary, ctx.warnings


class PlanInvalid(RuntimeError):
    """The plan has problems; `problems` lists every one of them."""

    def __init__(self, problems):
        def position(problem):
            match = re.match(r'overlay (\d+)', problem)
            return int(match.group(1)) if match else 0

        ordered = sorted(problems, key=position)
        super().__init__('\n'.join(ordered))
        self.problems = ordered


def describe():
    """The catalog as Markdown: what `animar.py catalogo` prints."""
    lines = [
        '# Catálogo de overlays',
        '',
        'Campos comunes a todos: "tipo" (obligatorio), "id" (opcional, letras minúsculas, '
        'números y guiones), "desde" (obligatorio: el momento en que aparece), "hasta" (el momento '
        'en que se va; solo el último overlay puede omitirlo y dura hasta el final) o, en su lugar, '
        '"duracion" en segundos.',
        '',
        'Un momento es una palabra o una frase de la transcripción: "capas", '
        '{"palabra": "capas", "ocurrencia": 2}, {"frase": "para que después"}, con "desfase" '
        'opcional (hasta 2 s) para un ajuste fino.',
        '',
        'Un elemento es un texto, o un objeto {"texto": ..., "en": <momento>}. Sin "en", entra '
        f'{str(CASCADE).replace(".", ",")} s después del anterior. En cualquier texto, *así* va en serif y en el color de acento.',
        '',
    ]
    for name, spec in TYPES.items():
        lines.append(f'## {name}')
        lines.append('')
        lines.append(spec['summary'])
        lines.append('')
        for field in spec['fields']:
            required = 'obligatorio' if field.required else 'opcional'
            lines.append(f'- `{field.name}` ({required}): {field.doc}')
        lines.append('')
    return '\n'.join(lines)
