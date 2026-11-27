"""Motion graphics for a vertical reel, built as a HyperFrames composition.

Usage:
  python mg_reel.py armar    <clip.mp4> <palabras.json> <plan.json> <project_dir>
  python mg_reel.py lint     <project_dir>
  python mg_reel.py snapshot <project_dir> [--at 1.2,3.4] [--capturas snaps]
  python mg_reel.py render   <project_dir> <output.mp4> [--forzar]

The clip is a vertical 1080x1920 video: the reel of editar-reel-mid before its
subtitles (tools/reel/reel.py runs this tool on the fixed paths of its work
folder), a trailer, or a clip from montar.py with its subtitles burned in.
The plan places each overlay by word, never by second:
  {"overlays": [{"tipo": "palabra", "desde": "construye", "hasta": {"frase": "lo que mucha"},
                  "texto": "...", ...}], "zoom": ["prompts", ...]}
Words come from transcribing the finished clip, so times are already in the
clip timeline (after silence cuts and speed-up).

Overlay types:
  palabra, lista, versus, pantalla   the first cards (2026-10-22)
  titulo     the opening title of the clip, drawn again over a stage
  cinetica   kinetic lines, each word revealed by a mask when it is spoken
  tarjeta    glass card whose icon flips in 3D and whose text swaps by steps
  tipeo      terminal card that types a prompt while it is said
  onda       waveform whose silences collapse on a word
  union      two pills that slide together and become one
  burbuja    chat bubble
  grilla     full-screen scene: a grid whose cells light one by one while a
             number counts up to them, a log that adds lines and a bar that
             fills in every cell at once (the "office of agents")
Plan-level effects: escenario (stage with depth), zoom (with "camara": true it
is a punch of the whole frame with motion blur), acercar (a slow push-in over a
stretch that drops back at a cut), particulas, barridos (light sweeps), emojis,
sfx. An impacto with "empuje" pushes the video in while it blurs and pulls it
back as it clears, a zoom transition instead of a flash. Sound effects are mixed
by HyperFrames itself: every <audio data-start> of the composition goes through
its audio stage.

THE BRAND comes from brand/brand.json through tools/studio_config.py: the
composition carries studio_config.theme_head() (the fonts and the CSS
variables), and every style sheet here writes var(--accent),
rgba(var(--accent-rgb), a) and var(--f-titles) instead of a colour or a family.
GSAP cannot tween a CSS variable, so the few colours a tween animates are
resolved in Python from the same brand (color_marca). With the starting theme
the composition draws exactly what it drew before the theme existed. The icons
come from brand/assets/iconos.svg and the logos from brand/assets/logos.svg,
which starts empty: a plan that asks for a logo that is not there stops and
says how to fetch it.

Every HyperFrames call goes through run_hyperframes(): the pinned version from
presentacion/config.py, telemetry and the skills notice off, run from inside
the project with relative arguments and no spaces. `hyperframes skills` is
never run: it writes into the global ~/.claude, which belongs to the person.
"""
import argparse
import html
import json
import math
import random
import re
import shutil
import subprocess
import sys
import unicodedata
from datetime import datetime
from pathlib import Path

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, 'reconfigure'):
        _stream.reconfigure(encoding='utf-8')

HERE = Path(__file__).resolve().parent
# The pinned HyperFrames version, its environment and the logo library live in
# the presentation tool; the brand, in studio_config. Imported, never copied.
sys.path.insert(0, str(HERE.parent))
import studio_config  # noqa: E402  brand/brand.json: colours, fonts and the theme
sys.path.insert(0, str(HERE.parent / 'presentacion'))
import catalogo  # noqa: E402
import config  # noqa: E402

sys.path.insert(0, str(HERE.parent / 'clips'))
import subtitular  # noqa: E402  the burned closing text: its words, sizes and heights

HF_VERSION = config.HYPERFRAMES_VERSION
W, H = 1080, 1920
ADELANTO = 0.15
SFX_DIR = HERE / 'sfx'
VENDOR = HERE.parent / 'animar' / 'vendor'
"""GSAP 3.14.2 and its CustomEase plugin, vendored in tools/animar/vendor/ (licence in
tools/animar/THIRD_PARTY.md) and copied into each project: the render loads no script from
the network. They are the same files the composition loaded from jsDelivr before."""
GSAP = 'vendor/gsap.min.js'
CUSTOM_EASE = 'vendor/CustomEase.min.js'
# The emoji font is not the brand's: the brand's families come with theme_head().
EMOJI_FONT = 'https://fonts.googleapis.com/css2?family=Noto+Color+Emoji&display=swap'
ICONOS = config.BRAND_ASSETS / 'iconos.svg'
"""The stroke icons of the visual system (geometry from Lucide, ISC; see THIRD_PARTY.md)."""
TRAER_LOGOS = 'node .claude/skills/armar-presentacion-yt/assets/traer-logos.js'
"""The command that adds a logo to brand/assets/logos.svg."""
SEMAFORO = ('#FF6B6B', '#F5C451', '#00C4A0')
"""The three lights of the drawn terminal (tipeo): a traffic light, not the brand."""
SIN_ESPACIOS = re.compile(r'^[^\s]+$')
# An ASS font size is not a CSS pixel size. Measured with the starting theme on
# a burned closing (2026-10-28): "Montserrat ExtraBold" at ASS 150 has a cap
# height of 70 px and at ASS 76 of 33 px, which is Montserrat at 0.625 of that
# size in CSS. It is what makes the redrawn closing (the `cta` type) land on the
# burned one. It holds for the starting fonts only: with another display font or
# another title family the redrawn text can land a little off the burned one.
ASS_A_CSS = 0.625


def norm(texto):
    texto = unicodedata.normalize('NFD', texto.lower())
    texto = ''.join(c for c in texto if unicodedata.category(c) != 'Mn')
    return re.sub(r'[^a-z0-9 ]', '', texto).strip()


def cargar_palabras(ruta):
    datos = json.loads(Path(ruta).read_text(encoding='utf-8'))
    segmentos = datos.get('segmentos') or datos.get('segments') or datos
    palabras = []
    for seg in segmentos:
        for p in seg.get('palabras') or seg.get('words') or []:
            texto = p.get('palabra') or p.get('word') or p.get('texto')
            inicio = p.get('inicio', p.get('start'))
            fin = p.get('fin', p.get('end'))
            if texto is None or inicio is None:
                continue
            palabras.append({'t': norm(texto), 'inicio': float(inicio), 'fin': float(fin)})
    return [p for p in palabras if p['t']]


def hallar(momento, palabras):
    """(index of the anchor word, time with the lead applied) for a plan anchor."""
    if isinstance(momento, (int, float)):
        t = float(momento)
        indice = next((i for i, p in enumerate(palabras) if p['inicio'] >= t), len(palabras))
        return indice, t
    if isinstance(momento, str):
        momento = {'palabra': momento}
    desfase = float(momento.get('desfase', 0))
    ocurrencia = int(momento.get('ocurrencia', 1))
    if 'frase' in momento:
        objetivo = norm(momento['frase']).split()
    else:
        objetivo = [norm(momento['palabra'])]
    hallados = []
    for i in range(len(palabras) - len(objetivo) + 1):
        if [p['t'] for p in palabras[i:i + len(objetivo)]] == objetivo:
            hallados.append(i)
    if len(hallados) < ocurrencia:
        contexto = ' '.join(p['t'] for p in palabras)
        raise SystemExit(f'No encuentro {momento} (hay {len(hallados)}). Texto: {contexto[:600]}')
    if len(hallados) > 1 and 'ocurrencia' not in momento:
        tiempos = [palabras[i]['inicio'] for i in hallados]
        raise SystemExit(f'{momento} aparece {len(hallados)} veces en {tiempos}: falta "ocurrencia".')
    i = hallados[ocurrencia - 1]
    return i, max(0.0, palabras[i]['inicio'] - ADELANTO + desfase)


def ubicar(momento, palabras):
    return hallar(momento, palabras)[1]


def acento(texto):
    partes = re.split(r'(\*[^*]+\*)', html.escape(texto))
    return ''.join(f'<span class="ac">{p[1:-1]}</span>' if p.startswith('*') else p for p in partes)


def duracion(clip):
    salida = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                             '-of', 'csv=p=0', str(clip)], capture_output=True, text=True)
    return float(salida.stdout.strip())


def fps_de(clip):
    salida = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
                             'stream=r_frame_rate', '-of', 'csv=p=0', str(clip)],
                            capture_output=True, text=True)
    num, den = salida.stdout.strip().split(',')[0].split('/')
    return round(int(num) / int(den))


def color_marca(nombre, alfa=None):
    """A brand colour as a concrete CSS value, for a GSAP tween (GSAP cannot tween a var()).

    `nombre` is a colour of brand.json (`accent`, `deep`, `text`...) or a
    derived tone of studio_config.DERIVED_COLORS (`accent-light`). With `alfa`,
    rgba(r,g,b,alfa).
    """
    if nombre in studio_config.DERIVED_COLORS:
        valor = studio_config.derived_color(nombre)
    else:
        valor = studio_config.color(nombre.replace('-', '_'))
    if alfa is None:
        return valor
    r, g, b = (int(valor[i:i + 2], 16) for i in (1, 3, 5))
    return f'rgba({r},{g},{b},{alfa})'


def css_base():
    """The page, and the names this sheet adds to the theme that studio_config.theme_head() declares.

    --ac and --coral are short names a plan can write in a colour field
    ("color": "var(--coral)"). The title box takes the clips' title colours
    (subtitles.title_box and subtitles.title_text of brand.json).
    """
    caja = ', '.join(str(v) for v in studio_config.rgb('title_box', 'subtitles'))
    return """
* { margin:0; padding:0; box-sizing:border-box; }
html, body { width:1080px; height:1920px; overflow:hidden; background:#000; }
body { font-family:var(--f-body), sans-serif; color:var(--text); }
:root { --ac:var(--accent); --coral:var(--danger); --hair:rgba(var(--text-rgb), 0.14);
        --tit-box-rgb:%s; }
""" % caja + CSS


CSS = """#vid { position:absolute; left:0; top:0; width:1080px; height:1920px; transform-origin:50% 40%; }
#velo { position:absolute; left:0; top:0; width:1080px; height:1062px; opacity:0;
        background:linear-gradient(180deg, rgba(var(--deep-rgb), 0.55) 0%, rgba(var(--deep-rgb), 0.88) 45%, rgba(var(--deep-rgb), 0.80) 100%); }
#barra { position:absolute; left:0; top:0; height:10px; width:1080px; transform-origin:left center;
         background:linear-gradient(90deg, var(--accent), var(--accent-light)); box-shadow:0 0 18px rgba(var(--accent-rgb), 0.7); }
.ov { position:absolute; left:70px; width:940px; top:430px; opacity:0; }
.card { padding:44px 48px; border-radius:34px; border:1.5px solid var(--hair);
        background:linear-gradient(160deg, rgba(var(--elevated-rgb), 0.96), rgba(var(--deep-rgb), 0.93));
        box-shadow:0 40px 100px rgba(0,0,0,0.55), 0 0 0 1px rgba(var(--accent-rgb), 0.10) inset; }
.chip { display:inline-flex; align-items:center; gap:14px; font-family:var(--f-mono), monospace;
        font-weight:700; font-size:26px; letter-spacing:0.18em; text-transform:uppercase; color:var(--accent);
        margin-bottom:24px; }
.chip i { width:14px; height:14px; border-radius:50%; background:var(--accent); box-shadow:0 0 18px var(--accent); }
.grande { font-family:var(--f-titles), sans-serif; font-weight:900; font-size:92px; line-height:1.0;
          letter-spacing:-0.02em; }
.serif { font-family:var(--f-emphasis), serif; font-style:italic; font-weight:400; font-size:84px;
         line-height:1.02; color:var(--accent); margin-top:10px; }
.ac { color:var(--accent); }
.sub { font-family:var(--f-body), sans-serif; font-weight:500; font-size:38px; line-height:1.3; color:var(--overlay-text-soft);
       margin-top:22px; }
.raya { height:8px; border-radius:4px; margin-top:26px; width:100%; transform-origin:left center;
        background:linear-gradient(90deg, var(--accent), rgba(var(--accent-rgb), 0.15)); }
.item { display:flex; align-items:center; gap:24px; font-family:var(--f-titles), sans-serif; font-weight:800;
        font-size:58px; line-height:1.1; margin:16px 0; }
.item .n { flex:none; width:70px; height:70px; border-radius:50%; display:flex; align-items:center;
           justify-content:center; font-family:var(--f-mono), monospace; font-size:30px; color:var(--deep);
           background:var(--accent); }
.vs { display:flex; flex-direction:column; gap:22px; }
.lado { position:relative; padding:30px 36px; border-radius:26px; font-family:var(--f-titles), sans-serif;
        font-weight:800; font-size:60px; line-height:1.08; }
.lado.a { background:rgba(var(--danger-rgb), 0.10); border:1.5px solid rgba(var(--danger-rgb), 0.45); color:var(--danger-light); }
.lado.b { background:rgba(var(--accent-rgb), 0.12); border:1.5px solid rgba(var(--accent-rgb), 0.55); }
.lado .tag { display:block; font-family:var(--f-mono), monospace; font-size:24px; letter-spacing:0.16em;
             margin-bottom:10px; opacity:0.85; }
.tacha { position:absolute; left:26px; right:26px; top:58%; height:10px; border-radius:5px;
         background:var(--danger); transform-origin:left center; transform:scaleX(0); }
.crece { overflow:hidden; }
.full { position:absolute; left:0; top:0; width:1080px; height:1920px; opacity:0;
        display:flex; flex-direction:column; align-items:center; justify-content:center; text-align:center;
        padding:0 80px; background:radial-gradient(circle at 50% 42%, var(--deep-tint) 0%, var(--deep) 62%); }
.full .grande { font-size:118px; }
.full .serif { font-size:100px; }
.full .emo-big { font-family:"Noto Color Emoji", sans-serif; font-size:190px; line-height:1; margin-bottom:40px; }
.full .chip { margin-bottom:34px; font-size:30px; }
.emo { position:absolute; font-family:"Noto Color Emoji", sans-serif; line-height:1; opacity:0;
       filter:drop-shadow(0 18px 30px rgba(0,0,0,0.45)); }
.flash { position:absolute; inset:0; background:#fff; opacity:0; mix-blend-mode:overlay; }
"""

# The newer types. Every class is new, so a plan with only the first cards renders as before.
CSS_NUEVO = """
#capas { position:absolute; left:0; top:0; width:1080px; height:1920px; transform-origin:50% 40%; }
.esc { position:absolute; left:0; width:1080px; overflow:hidden; opacity:0;
       background:radial-gradient(130% 90% at 50% 0%, var(--deep-tint) 0%, var(--deep) 58%); }
.esc .glow { position:absolute; width:1000px; height:1000px; left:-260px; top:-380px; border-radius:50%;
             background:radial-gradient(circle, rgba(var(--accent-rgb), 0.34) 0%, rgba(var(--accent-rgb), 0) 64%); }
.esc .glow.b { left:520px; top:120px; width:760px; height:760px;
               background:radial-gradient(circle, rgba(var(--accent-light-rgb), 0.16) 0%, rgba(var(--accent-light-rgb), 0) 62%); }
.esc .piso { position:absolute; left:-540px; width:2160px; bottom:-40px; height:560px;
             background-image:linear-gradient(rgba(var(--accent-rgb), 0.30) 2px, transparent 2px),
                              linear-gradient(90deg, rgba(var(--accent-rgb), 0.30) 2px, transparent 2px);
             background-size:96px 96px; transform:perspective(520px) rotateX(66deg); transform-origin:50% 100%;
             -webkit-mask-image:linear-gradient(to top, #000 0%, rgba(0,0,0,0.6) 35%, transparent 80%);
             mask-image:linear-gradient(to top, #000 0%, rgba(0,0,0,0.6) 35%, transparent 80%); }
.esc .polvo { position:absolute; border-radius:50%; background:var(--accent-pale); box-shadow:0 0 12px var(--accent); }
.esc .vig { position:absolute; inset:0; background:radial-gradient(120% 95% at 50% 45%, transparent 55%, rgba(0,0,0,0.55) 100%); }
.esc .borde { position:absolute; left:0; right:0; bottom:0; height:4px;
              background:linear-gradient(90deg, transparent, var(--accent) 30%, var(--accent-light) 50%, var(--accent) 70%, transparent);
              box-shadow:0 0 24px rgba(var(--accent-rgb), 0.8); }
.ov2 { position:absolute; left:70px; width:940px; opacity:0; }
.mk { display:inline-block; overflow:hidden; vertical-align:top; padding:0.08em 0.05em 0.12em; margin:-0.08em -0.05em -0.12em; }
.wd { position:relative; display:inline-block; }
.wd .w { position:relative; display:inline-block; }
.wd .l { display:inline-block; }
.wd.ac .w { color:var(--accent); text-shadow:0 0 34px rgba(var(--accent-rgb), 0.55); }
.gc { position:absolute; left:0; top:0; opacity:0; white-space:nowrap; mix-blend-mode:screen; pointer-events:none; }
.gc.r { color:#FF2E63; }
.gc.c { color:#00E5FF; }
.burst { position:absolute; left:50%; top:50%; width:0; height:0; }
.pt { position:absolute; border-radius:50%; opacity:0; }
.pt.raya { border-radius:3px; }
.onda-anillo { position:absolute; left:-90px; top:-90px; width:180px; height:180px; border-radius:50%;
               border:5px solid var(--accent); opacity:0; }
.ico { width:100%; height:100%; fill:none; stroke:currentColor; stroke-width:2.1; stroke-linecap:round;
       stroke-linejoin:round; overflow:visible; }
.ico .dib { stroke-dasharray:1; stroke-dashoffset:1; }
.logo-svg { width:100%; height:100%; }
.tit { position:absolute; left:0; width:1080px; display:flex; flex-direction:column; align-items:center; }
.tit .tl { display:block; overflow:hidden; margin-top:-2px; }
.tit .ti { display:inline-block; padding:8px 24px 6px; background:rgba(var(--tit-box-rgb), 0.97); color:var(--sub-title-text);
           font-family:var(--f-titles), sans-serif; font-weight:800; font-size:52px; letter-spacing:1px;
           line-height:1.12; text-transform:uppercase; white-space:nowrap; }
.tit .tac { position:relative; display:inline-block; padding:0 10px; margin:0 -4px; border-radius:8px;
            background:linear-gradient(90deg, var(--accent), var(--accent)) no-repeat 0 0 / 0% 100%; }
.kin { text-align:center; isolation:isolate; }
.kin .ln { display:block; font-family:var(--f-titles), sans-serif; font-weight:900; line-height:1.0;
           letter-spacing:-0.025em; color:var(--text); text-shadow:0 10px 40px rgba(0,0,0,0.45); }
.kin .ln.serif { font-family:var(--f-emphasis), serif; font-style:italic; font-weight:400; letter-spacing:0;
                 color:var(--accent); margin-top:6px; }
.kin .ln.mono { font-family:var(--f-mono), monospace; font-weight:700; letter-spacing:0.04em; }
.kin .ico-k { display:block; margin:0 auto 22px; color:var(--accent); }
.kin .wm { position:absolute; left:50%; top:50%; opacity:0; }
.tj { display:flex; align-items:center; gap:30px; padding:26px 34px; border-radius:32px;
      background:linear-gradient(150deg, rgba(var(--elevated-tint-rgb), 0.94), rgba(var(--deep-dim-rgb), 0.92));
      border:1.5px solid rgba(var(--text-rgb), 0.12);
      box-shadow:0 34px 90px rgba(0,0,0,0.55), 0 0 0 1px rgba(var(--accent-rgb), 0.14) inset, 0 0 60px rgba(var(--accent-rgb), 0.10); }
.tj .brillo { position:absolute; inset:0; border-radius:32px; overflow:hidden; pointer-events:none; }
.tj .tile { position:relative; flex:none; width:128px; height:128px; perspective:900px; }
.tj.grande .tile { width:164px; height:164px; }
.tj .tile-in { position:absolute; inset:0; transform-style:preserve-3d; }
.tj .cara { position:absolute; inset:0; border-radius:30px; backface-visibility:hidden; -webkit-backface-visibility:hidden;
            display:flex; align-items:center; justify-content:center; color:var(--accent);
            background:radial-gradient(circle at 30% 25%, rgba(var(--accent-rgb), 0.30), rgba(var(--accent-rgb), 0.08));
            border:1.5px solid rgba(var(--accent-rgb), 0.55); box-shadow:0 0 34px rgba(var(--accent-rgb), 0.25) inset; }
.tj .cara.f1 { transform:rotateY(180deg); }
.tj .paso { display:none; width:60%; height:60%; }
.tj .paso.logo { width:70%; height:70%; }
.tj .txs { flex:1; display:grid; }
.tj .txs > .t { grid-area:1 / 1; align-self:center; }
.tj .chip { font-size:22px; margin-bottom:12px; }
.tj .chip i { width:12px; height:12px; }
.tj .big { font-family:var(--f-titles), sans-serif; font-weight:900; font-size:64px; line-height:1.02; letter-spacing:-0.02em; }
.tj.grande .big { font-size:88px; }
.tj .esq { margin-top:16px; display:flex; flex-direction:column; gap:12px; }
.tj .esq i { display:block; height:12px; border-radius:6px; transform-origin:left center; transform:scaleX(0);
             background:linear-gradient(90deg, rgba(var(--accent-rgb), 0.75), rgba(var(--accent-rgb), 0.18)); }
.tj .flecha { display:inline-block; width:62px; height:62px; vertical-align:middle; margin-left:14px; color:var(--accent); }
.term-wrap { text-align:left; }
.rec { display:inline-flex; align-items:center; gap:16px; padding:12px 24px; border-radius:999px; margin:0 0 22px 6px;
       background:rgba(var(--text-rgb), 0.08); border:1.5px solid rgba(var(--text-rgb), 0.16);
       font-family:var(--f-mono), monospace; font-weight:700; font-size:26px; letter-spacing:0.14em;
       text-transform:uppercase; color:var(--text); }
.rec i { width:20px; height:20px; border-radius:50%; background:var(--danger); box-shadow:0 0 18px var(--danger); }
.term { border-radius:28px; overflow:hidden; background:rgba(var(--deep-shade-rgb), 0.94); border:1.5px solid rgba(var(--accent-rgb), 0.40);
        box-shadow:0 34px 90px rgba(0,0,0,0.6), 0 0 70px rgba(var(--accent-rgb), 0.16); }
.term .bar { height:62px; display:flex; align-items:center; gap:12px; padding:0 26px;
             background:rgba(var(--text-rgb), 0.05); border-bottom:1px solid rgba(var(--text-rgb), 0.10); }
.term .bar b { width:18px; height:18px; border-radius:50%; }
.term .bar .lab { margin-left:auto; font-family:var(--f-mono), monospace; font-size:24px; color:var(--overlay-text-soft);
                  letter-spacing:0.12em; }
.term .body { padding:38px 42px 44px; font-family:var(--f-mono), monospace; font-weight:700; font-size:78px;
              color:var(--text); white-space:nowrap; }
.term .ps { color:var(--accent); margin-right:22px; }
.term .ch { display:none; }
.term .cur { display:inline-block; width:0.55em; height:1.0em; margin-left:6px; vertical-align:-0.12em;
             background:var(--accent); box-shadow:0 0 18px var(--accent); }
.onda .wave { margin-top:34px; height:190px; display:flex; align-items:center; justify-content:center; position:relative; }
.onda .wave i { display:block; flex:none; width:10px; margin:0 3px; border-radius:5px; background:var(--accent);
                box-shadow:0 0 14px rgba(var(--accent-rgb), 0.45); }
.onda .wave i.s { background:var(--danger); box-shadow:0 0 14px rgba(var(--danger-rgb), 0.6); }
.onda .tij { position:absolute; display:block; top:-30px; width:76px; height:76px; margin-left:-38px; color:var(--text); opacity:0; }
.union .row { display:flex; align-items:center; justify-content:center; gap:26px; margin-top:6px; }
.union .pill { padding:22px 40px; border-radius:999px; font-family:var(--f-titles), sans-serif; font-weight:800; font-size:56px;
               background:rgba(var(--accent-rgb), 0.13); border:2px solid rgba(var(--accent-rgb), 0.65); white-space:nowrap; }
.union .pill.b { background:rgba(var(--text-rgb), 0.08); border-color:rgba(var(--text-rgb), 0.45); }
.union .mas { font-family:var(--f-titles), sans-serif; font-weight:900; font-size:64px; color:var(--accent); width:40px; text-align:center; }
.union.tj { flex-direction:column; align-items:center; }
.bub { text-align:right; }
.bub .chip { margin-right:8px; }
.burb { position:relative; display:inline-flex; align-items:center; gap:22px; padding:26px 40px 26px 46px;
        border-radius:46px 46px 12px 46px; background:linear-gradient(150deg, var(--accent-bright), var(--accent-deep));
        color:var(--deep); font-family:var(--f-titles), sans-serif; font-weight:900; font-size:76px;
        box-shadow:0 30px 80px rgba(0,0,0,0.5), 0 0 60px rgba(var(--accent-rgb), 0.35); }
.burb .wd.ac .w { color:var(--text); text-shadow:none; }
.burb .dots { position:absolute; left:46px; top:50%; display:flex; gap:14px; margin-top:-9px; }
.burb .dots i { width:18px; height:18px; border-radius:50%; background:var(--deep); opacity:0.75; }
.burb .tk { display:inline-block; width:64px; height:64px; color:var(--deep); }
.tj.prof, .term.prof, .union.prof, .burb.prof {
  box-shadow:0 80px 120px rgba(0,0,0,0.78), 0 26px 44px rgba(0,0,0,0.55), 0 0 0 1px rgba(var(--accent-rgb), 0.22) inset,
             0 0 90px rgba(var(--accent-rgb), 0.20); }
.imp { left:0 !important; top:0 !important; width:1080px !important; height:1920px; }
.imp-velo { position:absolute; inset:0; opacity:0;
            background:radial-gradient(90% 60% at 50% 45%, rgba(var(--deep-glow-rgb), 0.55) 0%, rgba(var(--deep-night-rgb), 0.86) 100%); }
.imp-col { position:absolute; left:60px; width:960px; display:flex; flex-direction:column; align-items:center;
           text-align:center; }
.imp-col .wm { position:absolute; left:50%; top:50%; opacity:0; }
.imp .tile { position:relative; width:250px; height:250px; perspective:1100px; margin-bottom:34px; }
.imp .tile-in { position:absolute; inset:0; transform-style:preserve-3d; }
.imp .cara { position:absolute; inset:0; border-radius:58px; backface-visibility:hidden; -webkit-backface-visibility:hidden;
             display:flex; align-items:center; justify-content:center; color:var(--accent);
             background:radial-gradient(circle at 30% 25%, rgba(var(--accent-rgb), 0.36), rgba(var(--accent-rgb), 0.08));
             border:2px solid rgba(var(--accent-rgb), 0.7);
             box-shadow:0 0 80px rgba(var(--accent-rgb), 0.45), 0 60px 90px rgba(0,0,0,0.6), 0 0 40px rgba(var(--accent-rgb), 0.3) inset; }
.imp .cara.f1 { transform:rotateY(180deg); }
.imp .paso { display:none; width:62%; height:62%; }
.imp .paso.logo { width:70%; height:70%; }
.imp .ico { stroke-width:2.3; }
.imp .txs { display:grid; width:100%; }
.imp .txs > .t { grid-area:1 / 1; }
.imp .ln { display:block; font-family:var(--f-titles), sans-serif; font-weight:900; line-height:0.98; letter-spacing:-0.03em;
           color:var(--text); text-shadow:0 14px 50px rgba(0,0,0,0.6); }
.imp .ln.serif { font-family:var(--f-emphasis), serif; font-style:italic; font-weight:400; letter-spacing:0; color:var(--accent);
                 margin-top:8px; }
.imp .ln .wd.ac .w { text-shadow:0 0 60px rgba(var(--accent-rgb), 0.75), 0 14px 50px rgba(0,0,0,0.6); }
.cta2 { left:0 !important; top:0 !important; width:1080px !important; height:1920px; }
.cta2 .cl { position:absolute; left:0; width:1080px; text-align:center; color:var(--text);
            font-family:var(--f-titles), sans-serif; font-weight:800; line-height:1; white-space:nowrap; text-transform:uppercase; }
.cta2 .nm { display:none; }
.brr { position:absolute; left:0; width:340px; opacity:0; pointer-events:none; mix-blend-mode:screen;
       background:linear-gradient(90deg, rgba(var(--text-rgb), 0) 0%, rgba(var(--accent-haze-rgb), 0.38) 50%, rgba(var(--text-rgb), 0) 100%);
       transform:skewX(-20deg); }
.grl { left:0 !important; top:0 !important; width:1080px !important; height:1920px; }
.esc.grl-fondo { background:radial-gradient(120% 75% at 50% 32%, rgba(var(--deep-tint-rgb), 0.86) 0%, rgba(var(--deep-rgb), 0.93) 58%,
                 rgba(var(--deep-low-rgb), 0.96) 100%); }
.grl-cam { position:absolute; inset:0; transform-origin:50% 45%; }
.grl .grl-chip { position:absolute; left:0; width:1080px; display:flex; justify-content:center; margin:0;
                 font-size:30px; opacity:0; }
.grl-num { position:absolute; left:0; width:1080px; text-align:center; font-family:var(--f-titles), sans-serif; font-weight:900;
           line-height:0.9; letter-spacing:-0.04em; color:var(--text);
           text-shadow:0 0 70px rgba(var(--accent-rgb), 0.55), 0 20px 60px rgba(0,0,0,0.5); opacity:0; }
.grl-num .burst { top:50%; }
.grl-et { position:absolute; left:0; width:1080px; text-align:center; font-family:var(--f-emphasis), serif; font-style:italic;
          font-weight:400; line-height:1; color:var(--accent); text-shadow:0 0 40px rgba(var(--accent-rgb), 0.45); }
.grl-grid { position:absolute; left:100px; width:880px; display:grid; gap:20px; }
.grl-cel { position:relative; height:128px; border-radius:24px; border:2px solid rgba(var(--accent-rgb), 0.38);
           background-color:rgba(var(--accent-rgb), 0.07); color:rgba(var(--accent-light-rgb), 0.55); display:flex; align-items:center;
           justify-content:center; overflow:hidden; opacity:0; }
.grl-cel .ico-c { width:58px; height:58px; margin-top:-12px; }
.grl-bar { position:absolute; left:16px; right:16px; bottom:14px; height:8px; border-radius:4px; overflow:hidden;
           background:rgba(var(--deep-rgb), 0.22); }
.grl-bar i { display:block; width:100%; height:100%; transform-origin:left center; transform:scaleX(0);
             background:linear-gradient(90deg, var(--deep), var(--deep-tint)); }
.grl-log { position:absolute; left:100px; width:880px; border-radius:26px; overflow:hidden; opacity:0;
           background:rgba(var(--deep-shade-rgb), 0.94); border:1.5px solid rgba(var(--accent-rgb), 0.38);
           box-shadow:0 40px 100px rgba(0,0,0,0.6), 0 0 70px rgba(var(--accent-rgb), 0.16); }
.grl-log .bar { height:58px; display:flex; align-items:center; gap:12px; padding:0 26px;
                background:rgba(var(--text-rgb), 0.05); border-bottom:1px solid rgba(var(--text-rgb), 0.10); }
.grl-log .bar b { width:16px; height:16px; border-radius:50%; background:rgba(var(--text-rgb), 0.22); }
.grl-log .bar span { margin-left:auto; font-family:var(--f-mono), monospace; font-size:26px; color:var(--overlay-text-soft);
                     letter-spacing:0.08em; }
.grl-log .cuerpo { padding:22px 32px 26px; font-family:var(--f-mono), monospace; font-weight:500; font-size:40px;
                   line-height:1.4; color:var(--accent-mist); }
.grl-log .l { display:none; white-space:nowrap; }
"""

# Lucide icons the icon set (brand/assets/iconos.svg) does not have. Lucide
# is ISC; see THIRD_PARTY.md.
ICONOS_EXTRA = {
    'scissors': '<circle cx="6" cy="6" r="3"/><path d="M8.12 8.12 12 12"/><path d="M20 4 8.12 15.88"/>'
                '<circle cx="6" cy="18" r="3"/><path d="M14.8 14.8 20 20"/>',
    'upload': '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><path d="m17 8-5-5-5 5"/><path d="M12 3v12"/>',
    'arrow-down': '<path d="M12 5v14"/><path d="m19 12-7 7-7-7"/>',
    'presentation': '<path d="M2 3h20"/><path d="M21 3v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V3"/><path d="m7 21 5-5 5 5"/>',
    'circle-check': '<circle cx="12" cy="12" r="10"/><path d="m9 12 2 2 4-4"/>',
    'check-check': '<path d="M18 6 7 17l-5-5"/><path d="m22 10-7.5 7.5L13 16"/>',
    'wand': '<path d="m21.64 3.64-1.28-1.28a1.21 1.21 0 0 0-1.72 0L2.36 18.64a1.21 1.21 0 0 0 0 1.72l1.28 1.28'
            'a1.2 1.2 0 0 0 1.72 0L21.64 5.36a1.2 1.2 0 0 0 0-1.72"/><path d="m14 7 3 3"/><path d="M5 6v4"/>'
            '<path d="M19 14v4"/><path d="M10 2v2"/><path d="M7 8H3"/><path d="M21 16h-4"/><path d="M11 3H9"/>',
}

# Sound effects. Kenney (CC0) and a keyboard pack (CC0) are files in sfx/;
# the whooshes are synthesized here with ffmpeg, so they carry no license.
SONIDOS = {
    'whoosh': {'sintesis': (0.62, 0.42, 0.20, 220, 4600), 'vol': 0.32},
    'whoosh_corto': {'sintesis': (0.34, 0.22, 0.12, 300, 5200), 'vol': 0.30},
    'golpe': {'archivo': 'kenney/impactSoft_heavy_003.ogg', 'vol': 0.60},
    'pop': {'archivo': 'kenney/impactSoft_medium_001.ogg', 'vol': 0.50},
    'pop2': {'archivo': 'kenney/impactSoft_medium_002.ogg', 'vol': 0.50},
    'campana': {'archivo': 'kenney/impactBell_heavy_000.ogg', 'vol': 0.30},
    'click': {'archivo': 'kenney/click_003.ogg', 'vol': 0.70},
    'switch': {'archivo': 'kenney/switch_005.ogg', 'vol': 0.32},
    'glitch': {'archivo': 'kenney/glitch_004.ogg', 'vol': 0.70},
    'gota': {'archivo': 'kenney/drop_002.ogg', 'vol': 0.55},
    'tecla': {'archivos': ['keyboard/keypress-003.wav', 'keyboard/keypress-007.wav', 'keyboard/keypress-012.wav',
                           'keyboard/keypress-018.wav', 'keyboard/keypress-024.wav'], 'vol': 0.45},
}


def overlay_html(k, o):
    chip = f'<div class="chip" id="o{k}-chip"><i></i>{html.escape(o["chip"])}</div>' if o.get('chip') else ''
    tipo = o['tipo']
    if tipo == 'palabra':
        cuerpo = f'<div class="grande" id="o{k}-a">{acento(o["texto"])}</div>'
        if o.get('serif'):
            cuerpo += f'<div class="crece" id="o{k}-wb"><div class="serif" id="o{k}-b">{html.escape(o["serif"]["texto"] if isinstance(o["serif"], dict) else o["serif"])}</div></div>'
        if o.get('sub'):
            cuerpo += f'<div class="crece" id="o{k}-wc"><div class="sub" id="o{k}-c">{acento(o["sub"]["texto"] if isinstance(o["sub"], dict) else o["sub"])}</div></div>'
        cuerpo += f'<div class="raya" id="o{k}-r"></div>'
    elif tipo == 'lista':
        cuerpo = ''.join(
            f'<div class="crece" id="o{k}-w{j}"><div class="item" id="o{k}-i{j}"><span class="n">{j + 1}</span><span>{acento(it["texto"] if isinstance(it, dict) else it)}</span></div></div>'
            for j, it in enumerate(o['items']))
    elif tipo == 'versus':
        a, b = o['a'], o['b']
        cuerpo = (f'<div class="vs"><div class="lado a" id="o{k}-a"><span class="tag">{html.escape(a.get("tag", ""))}</span>'
                  f'{acento(a["texto"])}<div class="tacha" id="o{k}-t"></div></div>'
                  f'<div class="crece" id="o{k}-wb"><div class="lado b" id="o{k}-b"><span class="tag">{html.escape(b.get("tag", ""))}</span>{acento(b["texto"])}</div></div></div>')
    elif tipo == 'pantalla':
        emo = f'<div class="emo-big" id="o{k}-e">{o["emoji"]}</div>' if o.get('emoji') else ''
        serif = f'<div class="serif" id="o{k}-b">{acento(o["serif"]["texto"] if isinstance(o["serif"], dict) else o["serif"])}</div>' if o.get('serif') else ''
        return (f'<div class="full" id="o{k}">{emo}{chip}<div class="grande" id="o{k}-a">{acento(o["texto"])}</div>'
                f'{serif}</div>')
    else:
        raise SystemExit(f'Tipo desconocido: {tipo}')
    top = o.get('top', 430)
    return f'<div class="ov" id="o{k}" style="top:{top}px"><div class="card">{chip}{cuerpo}</div></div>'


def timeline(k, o, palabras, fin_clip):
    t0 = ubicar(o['desde'], palabras)
    t1 = ubicar(o['hasta'], palabras) if 'hasta' in o else min(fin_clip - 0.2, t0 + o.get('duracion', 3.5))
    t1 = min(t1, fin_clip)
    sel = f'#o{k}'
    if o['tipo'] == 'pantalla':
        js = [f'tl.fromTo("{sel}", {{opacity:0, scale:1.08}}, {{opacity:1, scale:1, duration:0.3, ease:"power3.out"}}, {t0:.3f});']
        if o.get('emoji'):
            js.append(f'tl.fromTo("{sel}-e", {{scale:0, rotation:-25}}, {{scale:1, rotation:0, duration:0.5, ease:"back.out(3)"}}, {t0 + 0.05:.3f});')
        if o.get('chip'):
            js.append(f'tl.fromTo("{sel}-chip", {{opacity:0, y:20}}, {{opacity:1, y:0, duration:0.3}}, {t0 + 0.1:.3f});')
        js.append(f'tl.fromTo("{sel}-a", {{opacity:0, y:50, scale:0.9}}, {{opacity:1, y:0, scale:1, duration:0.4, ease:"back.out(2)"}}, {t0 + 0.12:.3f});')
        if o.get('serif'):
            en = o['serif'].get('en') if isinstance(o['serif'], dict) else None
            t = ubicar(en, palabras) if en else t0 + 0.6
            js.append(f'tl.fromTo("{sel}-b", {{opacity:0, y:30}}, {{opacity:1, y:0, duration:0.4, ease:"power3.out"}}, {t:.3f});')
        js.append(f'tl.to("{sel}", {{opacity:0, scale:0.96, duration:0.25, ease:"power2.in"}}, {t1 - 0.28:.3f});')
        return t0, t1, js
    js = [f'tl.fromTo("{sel}", {{opacity:0, y:60, scale:0.92}}, {{opacity:1, y:0, scale:1, duration:0.45, ease:"back.out(1.7)"}}, {t0:.3f});',
          f'tl.to("#velo", {{opacity:1, duration:0.3, ease:"power2.out"}}, {t0:.3f});']
    if o.get('chip'):
        js.append(f'tl.fromTo("{sel}-chip", {{opacity:0, x:-30}}, {{opacity:1, x:0, duration:0.35, ease:"power3.out"}}, {t0 + 0.08:.3f});')
    if o['tipo'] == 'palabra':
        js.append(f'tl.fromTo("{sel}-a", {{opacity:0, y:30}}, {{opacity:1, y:0, duration:0.4, ease:"power3.out"}}, {t0 + 0.12:.3f});')
        js.append(f'tl.fromTo("{sel}-r", {{scaleX:0}}, {{scaleX:1, duration:0.6, ease:"power2.inOut"}}, {t0 + 0.3:.3f});')
        for clave, sufijo in (('serif', 'b'), ('sub', 'c')):
            if o.get(clave):
                en = o[clave].get('en') if isinstance(o[clave], dict) else None
                t = ubicar(en, palabras) if en else t0 + 0.5
                js.append(f'tl.set("{sel}-w{sufijo}", {{height:0}}, 0);')
                js.append(f'tl.to("{sel}-w{sufijo}", {{height:"auto", duration:0.3, ease:"power2.out"}}, {t - 0.05:.3f});')
                js.append(f'tl.fromTo("{sel}-{sufijo}", {{opacity:0, y:24}}, {{opacity:1, y:0, duration:0.4, ease:"power3.out"}}, {t:.3f});')
    elif o['tipo'] == 'lista':
        for j, it in enumerate(o['items']):
            en = it.get('en') if isinstance(it, dict) else None
            t = ubicar(en, palabras) if en else t0 + 0.15 + 0.5 * j
            if j or (isinstance(it, dict) and it.get('en')):
                js.append(f'tl.set("{sel}-w{j}", {{height:0}}, 0);')
                js.append(f'tl.to("{sel}-w{j}", {{height:"auto", duration:0.3, ease:"power2.out"}}, {t - 0.05:.3f});')
            js.append(f'tl.fromTo("{sel}-i{j}", {{opacity:0, x:-60}}, {{opacity:1, x:0, duration:0.4, ease:"back.out(1.6)"}}, {t:.3f});')
    elif o['tipo'] == 'versus':
        tb = ubicar(o['b']['en'], palabras) if o['b'].get('en') else t0 + 0.8
        tt = ubicar(o['tachar'], palabras) if o.get('tachar') else tb - 0.1
        js.append(f'tl.fromTo("{sel}-a", {{opacity:0, y:30}}, {{opacity:1, y:0, duration:0.4, ease:"power3.out"}}, {t0 + 0.1:.3f});')
        js.append(f'tl.to("{sel}-t", {{scaleX:1, duration:0.35, ease:"power2.out"}}, {tt:.3f});')
        js.append(f'tl.set("{sel}-wb", {{height:0}}, 0);')
        js.append(f'tl.to("{sel}-wb", {{height:"auto", duration:0.3, ease:"power2.out"}}, {tb - 0.05:.3f});')
        js.append(f'tl.fromTo("{sel}-b", {{opacity:0, y:30, scale:0.9}}, {{opacity:1, y:0, scale:1, duration:0.45, ease:"back.out(1.8)"}}, {tb:.3f});')
    js.append(f'tl.to("{sel}", {{opacity:0, y:-30, duration:0.25, ease:"power2.in"}}, {t1 - 0.28:.3f});')
    if not o.get('mantener_velo'):
        js.append(f'tl.to("#velo", {{opacity:0, duration:0.25}}, {t1 - 0.28:.3f});')
    return t0, t1, js


# ---------------------------------------------------------------------------
# The new types
# ---------------------------------------------------------------------------

def tw(metodo, sel, *objetos, t):
    """One GSAP call on the timeline, with JSON for the vars so nothing needs escaping."""
    args = ', '.join(json.dumps(o, ensure_ascii=False) for o in objetos)
    return f'tl.{metodo}({json.dumps(sel)}, {args}, {t:.3f});'


ENTRA = {'ease': 'entra'}


class Armado:
    """What the new types add to the composition: markup, tweens, sounds and captures."""

    def __init__(self, palabras, marca, iconos_marca, fin, intensidad=1.0):
        self.palabras = palabras
        self.marca = marca
        self.iconos_marca = iconos_marca
        self.fin = fin
        self.js = []
        self.sonidos = []
        self.capturas = []
        self.logos = set()
        self.intensidad = intensidad
        self.sfx_activo = True
        self.mapa_sfx = {}
        # Intensity switches, all off by default (see the "intensidad" plans).
        self.entrada = 'suave'
        self.golpes_pasos = False
        self.estallidos_pasos = False
        self.brillo_entradas = False
        self.letras = False
        self.sacudida = False
        self._lado = 1
        self.volumen = 1.0
        self.impactos = []
        # Windows where the scale of the video is driven by a slow move (an
        # acercar, or an impacto with empuje): two of them must not overlap.
        self.movimientos = []

    # -- anchors -----------------------------------------------------------

    def t(self, momento):
        return ubicar(momento, self.palabras)

    def sonar(self, evento, t, vol=None):
        if not self.sfx_activo:
            return
        nombre = self.mapa_sfx.get(evento, evento)
        if not nombre:
            return
        if nombre not in SONIDOS:
            raise SystemExit(f'Sonido desconocido: {nombre}. Hay: {", ".join(SONIDOS)}')
        if 0 <= t < self.fin:
            self.sonidos.append({'sonido': nombre, 't': round(t, 3), 'vol': vol})

    # -- pieces ------------------------------------------------------------

    def icono(self, nombre, clase='ico'):
        cuerpo = self.iconos_marca.get(nombre) or ICONOS_EXTRA.get(nombre)
        if cuerpo is None:
            disponibles = sorted({*self.iconos_marca, *ICONOS_EXTRA})
            raise SystemExit(f'No hay ícono "{nombre}". Disponibles: {", ".join(disponibles)}')
        cuerpo = re.sub(r'<(path|circle|line|polyline|polygon|rect)\b', r'<\1 class="dib" pathLength="1"', cuerpo)
        return f'<svg class="{clase}" viewBox="0 0 24 24">{cuerpo}</svg>'

    def logo(self, nombre):
        ident = self.marca.logo_id(nombre)
        if not ident:
            disponibles = ', '.join(sorted(s[2:] for s in self.marca.symbols)) or 'ninguno todavía'
            raise SystemExit(f'No hay logo "{nombre}" en brand/assets/logos.svg (hay: {disponibles}).\n'
                             f'Se trae con: {TRAER_LOGOS} {nombre}\n'
                             f'O se cambia ese gráfico por un "icono".')
        self.logos.add(ident)
        caja = re.search(r'viewBox="([^"]+)"', self.marca.symbols[ident]).group(1)
        return f'<svg class="logo-svg" viewBox="{caja}" preserveAspectRatio="xMidYMid meet"><use href="#{ident}"/></svg>'

    def dibujar(self, sel, t, dur=0.45):
        self.js.append(tw('fromTo', f'{sel} .dib', {'strokeDashoffset': 1}, {'strokeDashoffset': 0, 'duration': dur,
                                                                              'ease': 'mueve', 'stagger': 0.08}, t=t))

    def tokens(self, texto):
        lineas, ac = [], False
        for linea in texto.split('|'):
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

    def palabra(self, pid, w, letras=False, glitch=False, burst=False):
        txt = html.escape(w['txt'])
        interior = ''.join(f'<span class="l">{html.escape(c)}</span>' for c in w['txt']) if letras else txt
        copias = (f'<span class="gc r" id="{pid}-gr">{txt}</span><span class="gc c" id="{pid}-gc">{txt}</span>'
                  if glitch else '')
        estallido = f'<span class="burst" id="{pid}-bu"></span>' if burst else ''
        clase = 'wd ac' if w['ac'] else 'wd'
        return (f'<span class="{clase}" id="{pid}"><span class="mk" id="{pid}-m"><span class="w" id="{pid}-w">'
                f'{interior}{copias}{html.escape(w["post"])}</span></span>{estallido}</span>')

    def sincronizar(self, fila_plana, momento, paso=0.09, hasta_t=None):
        """The time of each word: the same word where it is spoken, searched forward from the anchor.

        Only words spoken before `hasta_t` (the end of the step or overlay)
        count: a later "lo" is another sentence, not this one.
        """
        indice, t_ancla = hallar(momento, self.palabras)
        tiempos, previo = [], t_ancla
        for n, w in enumerate(fila_plana):
            objetivo = norm(w['txt'])
            hallado = None
            for j in range(indice, min(indice + 6, len(self.palabras))):
                if hasta_t is not None and self.palabras[j]['inicio'] - ADELANTO > hasta_t:
                    break
                if self.palabras[j]['t'] == objetivo:
                    hallado = j
                    break
            if hallado is not None:
                t = max(previo, self.palabras[hallado]['inicio'] - ADELANTO)
                indice = hallado + 1
            else:
                t = previo + (paso if n else 0.0)
            tiempos.append(t)
            previo = t
        return tiempos

    def texto_cinetico(self, pid, texto, momento, letras=False, glitch=None, burst=None, ritmo='habla', hasta_t=None):
        """Markup and timing for a line of words that rise from a mask, each when it is said."""
        lineas = self.tokens(texto)
        plana = [w for fila in lineas for w in fila]
        if ritmo == 'habla':
            tiempos = self.sincronizar(plana, momento, hasta_t=hasta_t)
        else:
            t0 = self.t(momento) if not isinstance(momento, float) else momento
            tiempos = [t0 + 0.07 * i for i in range(len(plana))]
        partes, n, ids = [], 0, []
        for fila in lineas:
            spans = []
            for w in fila:
                wid = f'{pid}-{n}'
                es_glitch = glitch is not None and norm(w['txt']) == norm(glitch)
                es_burst = burst is not None and norm(w['txt']) == norm(burst)
                spans.append(self.palabra(wid, w, letras=letras, glitch=es_glitch, burst=es_burst))
                ids.append((wid, w, es_glitch, es_burst))
                n += 1
            partes.append(' '.join(spans))
        for (wid, _w, _g, _b), t in zip(ids, tiempos):
            if letras:
                self.js.append(tw('fromTo', f'#{wid}-w .l', {'yPercent': 118, 'rotation': 8},
                                  {'yPercent': 0, 'rotation': 0, 'duration': 0.5, 'ease': 'entra', 'stagger': 0.03}, t=t))
            else:
                self.js.append(tw('fromTo', f'#{wid}-w', {'yPercent': 118, 'rotation': 6},
                                  {'yPercent': 0, 'rotation': 0, 'duration': 0.52, 'ease': 'entra'}, t=t))
        return '<br>'.join(partes), ids, tiempos

    def salir_palabras(self, ids, t):
        for wid, *_ in ids:
            self.js.append(tw('to', f'#{wid}-w', {'yPercent': -118, 'duration': 0.24, 'ease': 'sale'}, t=t))

    def estallido(self, contenedor, t, n=18, radio=(110, 260), colores=None, semilla=1, anillo=True):
        """Particles out of a point: dots, a few streaks and a shock ring."""
        n = int(round(n * self.intensidad))
        rnd = random.Random(semilla)
        colores = colores or ['var(--accent)', 'var(--accent-light)', 'var(--text)', 'var(--accent)']
        piezas = []
        for i in range(n):
            ang = 2 * math.pi * i / n + rnd.uniform(-0.25, 0.25)
            dist = rnd.uniform(*radio) * (0.85 + 0.3 * self.intensidad / 2)
            dx, dy = round(math.cos(ang) * dist, 1), round(math.sin(ang) * dist, 1)
            pid = f'{contenedor}-p{i}'
            if i % 4 == 3:
                largo = rnd.randint(28, 46)
                rot = math.degrees(ang) + 90
                piezas.append(f'<i class="pt raya" id="{pid}" style="width:6px;height:{largo}px;left:-3px;top:-{largo // 2}px;'
                              f'background:{colores[i % len(colores)]};transform:rotate({rot:.1f}deg)"></i>')
                self.js.append(tw('fromTo', f'#{pid}', {'x': 0, 'y': 0, 'opacity': 1, 'scaleY': 1.4},
                                  {'x': dx, 'y': dy, 'opacity': 0, 'scaleY': 0.3, 'duration': 0.65, 'ease': 'power3.out',
                                   'immediateRender': False}, t=t))
            else:
                tam = rnd.randint(8, 18)
                piezas.append(f'<i class="pt" id="{pid}" style="width:{tam}px;height:{tam}px;left:-{tam // 2}px;top:-{tam // 2}px;'
                              f'background:{colores[i % len(colores)]};box-shadow:0 0 14px {colores[i % len(colores)]}"></i>')
                self.js.append(tw('fromTo', f'#{pid}', {'x': 0, 'y': 0, 'opacity': 1, 'scale': 1},
                                  {'x': dx, 'y': dy, 'opacity': 0, 'scale': 0.25, 'duration': rnd.uniform(0.7, 1.0),
                                   'ease': 'power3.out', 'immediateRender': False}, t=t))
        if anillo:
            aid = f'{contenedor}-ring'
            piezas.append(f'<i class="onda-anillo" id="{aid}"></i>')
            self.js.append(tw('fromTo', f'#{aid}', {'scale': 0.35, 'opacity': 0.9},
                              {'scale': 1.9, 'opacity': 0, 'duration': 0.6, 'ease': 'power2.out', 'immediateRender': False}, t=t))
        return ''.join(piezas)

    def glitch(self, wid, sel_caja, t, semilla=7):
        """The one glitch: RGB split, slices and shake, for about 0.4 s."""
        rnd = random.Random(semilla)
        self.js.append(tw('set', f'#{wid}-m', {'overflow': 'visible'}, t=t - 0.02))
        pasos = 9
        for i in range(pasos):
            ti = t + i * 0.04
            a, b = rnd.randint(0, 60), rnd.randint(0, 40)
            dx = rnd.choice([-1, 1]) * rnd.randint(8, 22)
            self.js.append(tw('set', f'#{wid}-gr', {'opacity': 0.95, 'x': dx, 'clipPath': f'inset({a}% 0 {b}% 0)'}, t=ti))
            self.js.append(tw('set', f'#{wid}-gc', {'opacity': 0.95, 'x': -dx, 'clipPath': f'inset({b}% 0 {a}% 0)'}, t=ti))
            self.js.append(tw('set', f'#{wid}-w', {'x': rnd.randint(-10, 10), 'skewX': rnd.randint(-14, 14)}, t=ti))
            self.js.append(tw('set', sel_caja, {'x': rnd.randint(-12, 12)}, t=ti))
        fin = t + pasos * 0.04
        self.js.append(tw('set', f'#{wid}-gr', {'opacity': 0, 'x': 0, 'clipPath': 'inset(0% 0 0% 0)'}, t=fin))
        self.js.append(tw('set', f'#{wid}-gc', {'opacity': 0, 'x': 0, 'clipPath': 'inset(0% 0 0% 0)'}, t=fin))
        self.js.append(tw('set', f'#{wid}-w', {'x': 0, 'skewX': 0}, t=fin))
        self.js.append(tw('set', sel_caja, {'x': 0}, t=fin))
        self.js.append(tw('fromTo', '#flash', {'opacity': 0.3}, {'opacity': 0, 'duration': 0.25, 'immediateRender': False}, t=t))
        if self.sacudida:
            for i in range(pasos):
                self.js.append(tw('set', '#vid', {'x': rnd.randint(-14, 14), 'y': rnd.randint(-8, 8),
                                                  'filter': f'hue-rotate({rnd.choice([60, 140, 220, 300])}deg) saturate(1.8) contrast(1.25)'
                                                  if i % 3 == 0 else 'none'}, t=t + i * 0.04))
            self.js.append(tw('set', '#vid', {'x': 0, 'y': 0, 'filter': 'none'}, t=fin))
        for i in (0, 3, 6):
            self.sonar('glitch', t + i * 0.04)

    def entrar(self, sel, t, y=44, escala=0.94, blur=10, dur=0.5, hasta=None):
        if self.entrada == '3d':
            # A card that swings up out of depth, in perspective, and then floats.
            self._lado = -self._lado
            self.js.append(tw('fromTo', sel, {'opacity': 0, 'rotationX': 68, 'rotationY': -22 * self._lado, 'y': 140,
                                              'z': -260, 'transformPerspective': 1300, 'filter': 'blur(10px)'},
                              {'opacity': 1, 'rotationX': 0, 'rotationY': 0, 'y': 0, 'z': 0, 'filter': 'blur(0px)',
                               'duration': 0.62, 'ease': 'back.out(1.25)'}, t=t))
            if hasta is not None and hasta - t > 1.4:
                vaivenes = max(1, int((hasta - t - 0.9) / 0.9))
                self.js.append(tw('to', sel, {'rotationY': 7 * self._lado, 'rotationX': -4, 'duration': 0.9,
                                              'ease': 'sine.inOut', 'yoyo': True, 'repeat': vaivenes - 1}, t=t + 0.62))
            self.sonar('whoosh_corto', t - 0.04)
            return
        if self.entrada == 'latigo':
            # Whip: in from one side with skew and motion blur, alternating sides.
            self._lado = -self._lado
            self.js.append(tw('fromTo', sel, {'opacity': 0, 'x': 280 * self._lado, 'skewX': -16 * self._lado,
                                              'scale': 0.96, 'filter': 'blur(18px)'},
                              {'opacity': 1, 'x': 0, 'skewX': 0, 'scale': 1, 'filter': 'blur(0px)', 'duration': 0.42,
                               'ease': 'entra'}, t=t))
            self.sonar('whoosh_corto', t - 0.05)
            return
        self.js.append(tw('fromTo', sel, {'opacity': 0, 'y': y, 'scale': escala, 'filter': f'blur({blur}px)'},
                          {'opacity': 1, 'y': 0, 'scale': 1, 'filter': 'blur(0px)', 'duration': dur, 'ease': 'entra'}, t=t))

    def salir(self, sel, t1, dur=0.24):
        if self.entrada == '3d':
            self.js.append(tw('to', sel, {'opacity': 0, 'rotationX': -55, 'y': -90, 'z': -220, 'filter': 'blur(12px)',
                                          'duration': 0.24, 'ease': 'sale'}, t=t1 - 0.24))
            return
        if self.entrada == 'latigo':
            self.js.append(tw('to', sel, {'opacity': 0, 'x': 280 * self._lado, 'skewX': 16 * self._lado,
                                          'filter': 'blur(18px)', 'duration': 0.2, 'ease': 'sale'}, t=t1 - 0.2))
            return
        self.js.append(tw('to', sel, {'opacity': 0, 'y': -46, 'filter': 'blur(12px)', 'duration': dur, 'ease': 'sale'},
                          t=t1 - dur))

    def golpe(self, t, fuerza=1.08, blur=0, sonido=True, vol=None, objetivo='todo', origen=None, mantener=0.0,
              sacudida=False):
        """A punch of the camera, blurred on the fast half.

        objetivo "todo" moves video and graphics together; "video" moves only
        the clip, around `origen` (the face), and can hold the close-up.
        """
        sel = '#vid' if objetivo == 'video' else '#vid, #capas'
        # Inside a full-screen moment the clip is already blurred by it: the
        # punch blurs only the graphics, or it would clear that blur.
        sel_blur = '#capas' if any(a <= t <= b for a, b in self.impactos) and objetivo != 'video' else sel
        if origen:
            self.js.append(tw('set', sel, {'transformOrigin': origen}, t=t - 0.01))
        self.js.append(tw('to', sel, {'scale': fuerza, 'duration': 0.09, 'ease': 'power3.out'}, t=t))
        self.js.append(tw('to', sel, {'scale': 1.0, 'duration': 0.55, 'ease': 'mueve'}, t=t + 0.09 + mantener))
        if origen:
            self.js.append(tw('set', sel, {'transformOrigin': '50% 40%'}, t=t + 0.66 + mantener))
        if blur:
            self.js.append(tw('fromTo', sel_blur, {'filter': 'blur(0px)'},
                              {'filter': f'blur({blur}px)', 'duration': 0.05, 'ease': 'none', 'immediateRender': False}, t=t))
            self.js.append(tw('to', sel_blur, {'filter': 'blur(0px)', 'duration': 0.2, 'ease': 'entra'}, t=t + 0.05))
        if sacudida:
            rnd = random.Random(int(t * 100))
            for i in range(6):
                self.js.append(tw('set', sel, {'x': rnd.randint(-12, 12), 'y': rnd.randint(-9, 9)}, t=t + 0.03 * i))
            self.js.append(tw('set', sel, {'x': 0, 'y': 0}, t=t + 0.18))
        self.js.append(tw('fromTo', '#flash', {'opacity': 0.35}, {'opacity': 0, 'duration': 0.35, 'immediateRender': False}, t=t))
        if sonido:
            self.sonar('golpe', t, vol)

    def registrar_movimiento(self, t0, t1, nombre):
        """Keeps two slow moves of the video scale from overlapping: the later tween would win mid-way."""
        for a0, a1, otro in self.movimientos:
            if t0 < a1 - 0.03 and a0 < t1 - 0.03:
                raise SystemExit(f'Se pisan dos movimientos de cámara: {otro} ({a0:.2f}-{a1:.2f}) y {nombre} ({t0:.2f}-{t1:.2f})')
        self.movimientos.append((t0, t1, nombre))

    def empujar(self, fuerza, origen, t0, t1, nombre):
        """The video pushes in to `fuerza` over 0.55 s from t0 and pulls back to 1 in the last 0.3 s before t1."""
        self.registrar_movimiento(t0, t1, nombre)
        self.js.append(tw('set', '#vid', {'transformOrigin': origen}, t=t0))
        self.js.append(tw('fromTo', '#vid', {'scale': 1.0}, {'scale': fuerza, 'duration': 0.55, 'ease': 'entra',
                                                           'immediateRender': False}, t=t0))
        self.js.append(tw('fromTo', '#vid', {'scale': fuerza}, {'scale': 1.0, 'duration': 0.3, 'ease': 'mueve',
                                                              'immediateRender': False}, t=t1 - 0.3))
        self.js.append(tw('set', '#vid', {'transformOrigin': '50% 40%'}, t=t1))

    def acercar(self, a):
        """A slow push-in over a stretch: the frame grows from 1 to `fuerza` between two words.

        It is the camera of a dopamine edit without punches: the move is
        continuous, and at `hasta` it drops back to 1 at once ("vuelta":
        "corte", the default), which only reads well on a cut of the clip; the
        anchor takes a "desfase" to land on the cut frame. With "vuelta" in
        seconds it eases back instead. "objetivo" "video" (the default) moves
        only the clip, so the graphics stay put; "todo" moves both.
        """
        t0 = ubicar(a['desde'], self.palabras) + ADELANTO
        t1 = min(ubicar(a['hasta'], self.palabras) + ADELANTO, self.fin)
        if t1 - t0 < 0.4:
            raise SystemExit(f'acercar {a["desde"]} -> {a["hasta"]}: dura {t1 - t0:.2f} s, menos de 0,4.')
        fuerza = float(a.get('fuerza', 1.06))
        if not 1.0 < fuerza <= 1.3:
            raise SystemExit(f'acercar {a["desde"]}: fuerza {fuerza} fuera de 1,0-1,3.')
        vuelta = a.get('vuelta', 'corte')
        fin = t1 if vuelta == 'corte' else t1 + float(vuelta)
        nombre = a.get('nombre') or f'acercar {t0:.2f}'
        self.registrar_movimiento(t0, fin, nombre)
        sel = '#vid' if a.get('objetivo', 'video') == 'video' else '#vid, #capas'
        self.js.append(tw('set', sel, {'transformOrigin': a.get('origen', '50% 40%')}, t=t0))
        self.js.append(tw('fromTo', sel, {'scale': 1.0}, {'scale': fuerza, 'duration': t1 - t0,
                                                        'ease': a.get('curva', 'sine.inOut'), 'immediateRender': False}, t=t0))
        if vuelta == 'corte':
            self.js.append(tw('set', sel, {'scale': 1.0}, t=t1))
        else:
            self.js.append(tw('fromTo', sel, {'scale': fuerza}, {'scale': 1.0, 'duration': float(vuelta), 'ease': 'mueve',
                                                               'immediateRender': False}, t=t1))
        print(f'  {nombre:<28} {t0:6.2f} a {t1:6.2f} s  x{fuerza:.2f}  vuelta {vuelta}')

    # -- types -------------------------------------------------------------

    def escenario(self, j, e):
        t0 = self.t(e['desde'])
        t1 = self.t(e['hasta'])
        top, alto = e.get('top', 0), e.get('alto', 812)
        sid = f'esc{j}'
        rnd = random.Random(40 + j)
        polvo = []
        for i in range(26):
            x, y = rnd.randint(20, 1060), rnd.randint(20, max(30, alto - 20))
            tam = rnd.choice([3, 4, 5, 6])
            polvo.append(f'<i class="polvo" id="{sid}-d{i}" style="left:{x}px;top:{y}px;width:{tam}px;height:{tam}px;'
                         f'opacity:{rnd.uniform(0.15, 0.6):.2f}"></i>')
            self.js.append(tw('to', f'#{sid}-d{i}', {'y': -rnd.randint(60, 180), 'x': rnd.randint(-40, 40),
                                                      'duration': t1 - t0, 'ease': 'none'}, t=t0))
        marca = (f'<div class="esc" id="{sid}" style="top:{top}px;height:{alto}px">'
                 f'<div class="glow" id="{sid}-g"></div><div class="glow b" id="{sid}-g2"></div>'
                 f'<div class="piso" id="{sid}-p"></div>{"".join(polvo)}<div class="vig"></div><div class="borde"></div></div>')
        if t0 <= 0.01:
            self.js.append(tw('set', f'#{sid}', {'opacity': 1}, t=0))
        else:
            self.js.append(tw('fromTo', f'#{sid}', {'opacity': 0}, {'opacity': 1, 'duration': 0.3, 'ease': 'entra'}, t=t0))
        vueltas = max(1, int((t1 - t0) / 1.2))
        self.js.append(tw('fromTo', f'#{sid}-p', {'backgroundPosition': '0px 0px'},
                          {'backgroundPosition': f'0px {96 * vueltas}px', 'duration': t1 - t0, 'ease': 'none'}, t=t0))
        self.js.append(tw('to', f'#{sid}-g', {'x': 420, 'y': 160, 'duration': t1 - t0, 'ease': 'sine.inOut'}, t=t0))
        self.js.append(tw('to', f'#{sid}-g2', {'x': -380, 'duration': t1 - t0, 'ease': 'sine.inOut'}, t=t0))
        self.js.append(tw('to', f'#{sid}', {'opacity': 0, 'duration': e.get('salida', 0.35), 'ease': 'sale'}, t=t1))
        if t1 < self.fin:
            self.sonar('whoosh', t1 - 0.1)
        return marca

    def titulo(self, k, o, t0, t1):
        oid = f'o{k}'
        filas = []
        for n, linea in enumerate(o['texto'].split('|')):
            partes = re.split(r'(\*[^*]+\*)', html.escape(linea.strip()))
            interior = ''.join(f'<span class="tac" id="{oid}-ac{n}">{p[1:-1]}</span>' if p.startswith('*') else p
                               for p in partes)
            filas.append(f'<div class="tl"><span class="ti" id="{oid}-l{n}">{interior}</span></div>')
        marca = f'<div class="tit" id="{oid}" style="top:{o.get("top", 290)}px">{"".join(filas)}</div>'
        if o.get('cinetico'):
            self.js.append(tw('set', f'#{oid}', {'opacity': 1}, t=0))
            for n in range(len(filas)):
                tn = t0 + 0.14 * n
                self.js.append(tw('fromTo', f'#{oid}-l{n}', {'clipPath': 'inset(0% 100% 0% 0%)', 'x': -40},
                                  {'clipPath': 'inset(0% 0% 0% 0%)', 'x': 0, 'duration': 0.45, 'ease': 'entra'}, t=tn))
                self.sonar('whoosh_corto', tn)
            self.js.append(tw('fromTo', f'#{oid}', {'scale': 1.12}, {'scale': 1, 'duration': 0.7, 'ease': 'entra'}, t=t0))
        elif t0 <= 0.01:
            # The first frame is the clip's cover: the title is already there.
            self.js.append(tw('set', f'#{oid}', {'opacity': 1}, t=0))
        else:
            self.entrar(f'#{oid}', t0)
        for n in range(len(filas)):
            if f'id="{oid}-ac{n}"' in marca:
                self.js.append(tw('to', f'#{oid}-ac{n}', {'backgroundSize': '100% 100%', 'color': color_marca('deep'),
                                                           'duration': 0.5, 'ease': 'mueve'}, t=t0 + 0.25))
        for n in range(len(filas)):
            self.js.append(tw('to', f'#{oid}-l{n}', {'yPercent': -110, 'duration': 0.26, 'ease': 'sale'},
                              t=t1 - 0.3 + 0.05 * n))
        self.js.append(tw('to', f'#{oid}', {'opacity': 0, 'duration': 0.1}, t=t1 - 0.05))
        self.capturas.append(t0 + 1.0)
        return marca

    def cinetica(self, k, o, t0, t1):
        oid = f'o{k}'
        bloques = []
        if o.get('icono'):
            ic = o['icono'] if isinstance(o['icono'], dict) else {'nombre': o['icono']}
            tam = ic.get('tam', 110)
            color = ic.get('color', 'var(--accent)')
            bloques.append(f'<div class="ico-k" id="{oid}-ic" style="width:{tam}px;height:{tam}px;color:{color}">'
                           f'{self.icono(ic["nombre"])}</div>')
            ti = self.t(ic['en']) if ic.get('en') else t0
            self.js.append(tw('fromTo', f'#{oid}-ic', {'scale': 0.8, 'opacity': 0, 'rotation': -12},
                              {'scale': 1, 'opacity': 1, 'rotation': 0, 'duration': 0.5, 'ease': 'back.out(2)'}, t=ti))
            self.dibujar(f'#{oid}-ic', ti + 0.05)
            self.sonar('pop', ti)
        if o.get('marca_agua'):
            ma = o['marca_agua']
            tam = ma.get('tam', 380)
            bloques.append(f'<div class="wm" id="{oid}-wm" style="width:{tam}px;height:{tam}px;margin:-{tam // 2}px 0 0 -{tam // 2}px">'
                           f'{self.logo(ma["logo"])}</div>')
            tm = self.t(ma['en'])
            self.js.append(tw('fromTo', f'#{oid}-wm', {'opacity': 0, 'scale': 0.7, 'rotation': -60},
                              {'opacity': ma.get('opacidad', 0.22), 'scale': 1, 'rotation': 0, 'duration': 0.7, 'ease': 'entra'}, t=tm))
            self.js.append(tw('to', f'#{oid}-wm', {'rotation': 40, 'duration': max(0.5, t1 - tm), 'ease': 'none'}, t=tm + 0.7))
        for n, linea in enumerate(o['lineas']):
            lid = f'{oid}-ln{n}'
            estilo = linea.get('estilo', '')
            tam = linea.get('tam', 96)
            cuerpo, ids, tiempos = self.texto_cinetico(lid, linea['texto'], linea.get('en', o['desde']),
                                                       letras=linea.get('letras', self.letras), glitch=linea.get('glitch'),
                                                       burst=linea.get('particulas'), hasta_t=t1)
            bloques.append(f'<div class="ln {estilo}" id="{lid}" style="font-size:{tam}px">{cuerpo}</div>')
            for (wid, w, es_glitch, es_burst), t in zip(ids, tiempos):
                if es_glitch:
                    self.glitch(wid, f'#{oid}', t + ADELANTO + 0.2)
                if es_burst:
                    self.js.append(tw('to', f'#{wid}', {'scale': 1.1, 'transformOrigin': '0% 60%', 'duration': 0.12,
                                                         'ease': 'power3.out', 'yoyo': True, 'repeat': 1}, t=t + ADELANTO))
            if linea.get('particulas'):
                hit = next(t for (wid, w, g, b), t in zip(ids, tiempos) if b) + ADELANTO
                wid = next(wid for (wid, w, g, b) in ids if b)
                self.js_html_burst = getattr(self, 'js_html_burst', {})
                self.js_html_burst[f'{wid}-bu'] = self.estallido(f'{wid}-bu', hit, n=22, semilla=k * 10 + n)
                self.sonar('golpe', hit)
            self.capturas.append(tiempos[-1] + 0.45)
        self.js.append(tw('set', f'#{oid}', {'opacity': 1}, t=t0))
        if o.get('brillo'):
            tb = self.t(o['brillo']) + ADELANTO
            bloques.append(f'<i class="brr" id="{oid}-brr" style="top:-40px;height:{o.get("alto_brillo", 420)}px"></i>')
            self.js.append(tw('fromTo', f'#{oid}-brr', {'x': -500, 'opacity': 1},
                              {'x': 1400, 'opacity': 1, 'duration': 0.8, 'ease': 'mueve', 'immediateRender': False}, t=tb))
        if o.get('salida') == 'glitch':
            rnd = random.Random(k)
            for i in range(4):
                self.js.append(tw('set', f'#{oid}', {'x': rnd.randint(-30, 30), 'skewX': rnd.randint(-20, 20),
                                                    'opacity': 1 - 0.2 * i}, t=t1 - 0.2 + i * 0.04))
            self.js.append(tw('set', f'#{oid}', {'opacity': 0, 'x': 0, 'skewX': 0}, t=t1 - 0.02))
        else:
            self.salir(f'#{oid}', t1)
        self.sonar('whoosh_corto', t0)
        return f'<div class="ov2 kin" id="{oid}" style="top:{o.get("top", 480)}px">{"".join(bloques)}</div>'

    def impacto(self, k, o, t0, t1):
        """A full-screen moment: the frame darkens and blurs, and one big thing takes it."""
        oid = f'o{k}'
        pasos = o['pasos']
        caras = {0: [], 1: []}
        textos, tiempos_paso, ids_paso = [], [], {}
        con_tile = any(p.get('icono') or p.get('logo') for p in pasos)
        for j, p in enumerate(pasos):
            tj = self.t(p['en']) if p.get('en') else t0
            tiempos_paso.append(tj)
            fin_paso = self.t(pasos[j + 1]['en']) if j + 1 < len(pasos) else t1
            if p.get('logo'):
                caras[j % 2].append(f'<div class="paso logo" id="{oid}-s{j}">{self.logo(p["logo"])}</div>')
            elif p.get('icono'):
                caras[j % 2].append(f'<div class="paso" id="{oid}-s{j}">{self.icono(p["icono"])}</div>')
            filas, todos = [], []
            for n, linea in enumerate(p['lineas']):
                lid = f'{oid}-t{j}l{n}'
                cuerpo, ids, tiempos = self.texto_cinetico(lid, linea['texto'], linea.get('en', p.get('en', o['desde'])),
                                                           letras=linea.get('letras', True), burst=linea.get('particulas'),
                                                           hasta_t=fin_paso)
                filas.append(f'<div class="ln {linea.get("estilo", "")}" style="font-size:{linea.get("tam", 150)}px">{cuerpo}</div>')
                todos += ids
                for (wid, w, g, b), t in zip(ids, tiempos):
                    if b:
                        self.js_html_burst = getattr(self, 'js_html_burst', {})
                        self.js_html_burst[f'{wid}-bu'] = self.estallido(f'{wid}-bu', t + ADELANTO, n=30, radio=(160, 380),
                                                                         colores=linea.get('colores'), semilla=k * 10 + n)
                        self.sonar(linea.get('sonido', 'golpe'), t + ADELANTO)
                self.capturas.append(min(fin_paso - 0.25, tiempos[-1] + 0.4))
            textos.append(f'<div class="t" id="{oid}-t{j}">{"".join(filas)}</div>')
            ids_paso[j] = todos
            if j:
                self.salir_palabras(ids_paso[j - 1], tj - 0.02)
                self.js.append(tw('to', f'#{oid}-t{j - 1}', {'opacity': 0, 'duration': 0.2}, t=tj + 0.05))
                self.js.append(tw('fromTo', f'#{oid}-t{j}', {'opacity': 0}, {'opacity': 1, 'duration': 0.01}, t=tj))
        bursts = []
        for j, p in enumerate(pasos):
            if p.get('particulas'):
                hit = self.t(p['particulas']) + ADELANTO
                bursts.append(self.estallido(f'{oid}-bu{j}', hit, n=34, radio=(200, 460), colores=p.get('colores'),
                                             semilla=k * 10 + j))
                self.sonar(p.get('sonido', 'campana'), hit)
                self.capturas.append(hit + 0.12)
        tile = ''
        if con_tile:
            tile = (f'<div class="tile" id="{oid}-tile"><div class="tile-in" id="{oid}-ti">'
                    f'<div class="cara f0">{"".join(caras[0])}</div><div class="cara f1">{"".join(caras[1])}</div></div>'
                    f'<div class="burst" id="{oid}-bu">{"".join(bursts)}</div></div>')
        wm = ''
        if o.get('marca_agua'):
            ma = o['marca_agua']
            tam = ma.get('tam', 720)
            wm = (f'<div class="wm" id="{oid}-wm" style="width:{tam}px;height:{tam}px;margin:-{tam // 2}px 0 0 -{tam // 2}px">'
                  f'{self.logo(ma["logo"])}</div>')
            tm = self.t(ma['en'])
            self.js.append(tw('fromTo', f'#{oid}-wm', {'opacity': 0, 'scale': 0.6, 'rotation': -90},
                              {'opacity': ma.get('opacidad', 0.3), 'scale': 1, 'rotation': 0, 'duration': 0.8, 'ease': 'entra'}, t=tm))
            self.js.append(tw('to', f'#{oid}-wm', {'rotation': 50, 'duration': max(0.5, t1 - tm - 0.8), 'ease': 'none'}, t=tm + 0.8))
        centro = o.get('centro', 930)
        suelto = '' if con_tile else f'<div class="burst" id="{oid}-bu">{"".join(bursts)}</div>'
        marca = (f'<div class="ov2 imp" id="{oid}"><div class="imp-velo" id="{oid}-v"></div>'
                 f'<div class="imp-col" id="{oid}-c" style="top:{centro}px">{wm}{tile}<div class="txs">{"".join(textos)}</div>'
                 f'{suelto}</div>'
                 # The sweep spans the whole frame: a band of 840 px showed its
                 # hard top and bottom edges over the blurred video.
                 f'<div class="brillo" style="position:absolute;inset:0;overflow:hidden"><i class="brr" id="{oid}-brr" '
                 f'style="top:0px;height:{H}px;width:460px"></i></div></div>')
        self.impactos.append((t0, t1))
        self.js.append(tw('set', f'#{oid}', {'opacity': 1}, t=t0))
        self.js.append(tw('fromTo', f'#{oid}-v', {'opacity': 0}, {'opacity': 1, 'duration': 0.3, 'ease': 'entra'}, t=t0))
        self.js.append(tw('fromTo', '#vid', {'filter': 'blur(0px)'}, {'filter': f'blur({o.get("desenfoque", 16)}px)',
                                                                       'duration': 0.3, 'ease': 'entra', 'immediateRender': False}, t=t0))
        self.js.append(tw('to', '#vid', {'filter': 'blur(0px)', 'duration': 0.25, 'ease': 'sale'}, t=t1 - 0.25))
        if o.get('empuje'):
            # A zoom transition instead of a flash: the video pushes in while it
            # blurs and pulls back while it clears.
            self.empujar(float(o['empuje']), o.get('origen', '50% 34%'), t0, t1, o.get('nombre') or 'impacto')
        self.js.append(tw('fromTo', f'#{oid}-c', {'yPercent': -50, 'scale': 1.35, 'filter': 'blur(16px)', 'opacity': 0},
                          {'yPercent': -50, 'scale': 1, 'filter': 'blur(0px)', 'opacity': 1, 'duration': 0.45,
                           'ease': 'entra'}, t=t0 + 0.05))
        self.sonar('whoosh', t0 - 0.15)
        if con_tile:
            self.js.append(tw('set', f'#{oid}-s0', {'display': 'block'}, t=0))
            self.js.append(tw('fromTo', f'#{oid}-ti', {'rotationY': -110}, {'rotationY': 0, 'duration': 0.7,
                                                                            'ease': 'back.out(1.6)'}, t=t0 + 0.08))
            if not pasos[0].get('logo'):
                self.dibujar(f'#{oid}-s0', t0 + 0.2, 0.5)
            for j in range(1, len(pasos)):
                tj = tiempos_paso[j]
                self.js.append(tw('set', f'#{oid}-s{j}', {'display': 'block'}, t=tj - 0.01))
                if j >= 2:
                    self.js.append(tw('set', f'#{oid}-s{j - 2}', {'display': 'none'}, t=tj - 0.01))
                self.js.append(tw('to', f'#{oid}-ti', {'rotationY': 180 * j, 'duration': 0.55, 'ease': 'mueve'}, t=tj))
                self.js.append(tw('to', f'#{oid}-tile', {'scale': 1.15, 'duration': 0.27, 'yoyo': True, 'repeat': 1,
                                                          'ease': 'sine.inOut'}, t=tj))
                if not pasos[j].get('logo'):
                    self.dibujar(f'#{oid}-s{j}', tj + 0.2)
                self.sonar('switch', tj)
        if o.get('brillo'):
            tb = self.t(o['brillo']) + ADELANTO
            self.js.append(tw('fromTo', f'#{oid}-brr', {'x': -600, 'opacity': 1},
                              {'x': 1500, 'opacity': 1, 'duration': 0.85, 'ease': 'mueve', 'immediateRender': False}, t=tb))
        self.js.append(tw('to', f'#{oid}-c', {'scale': 0.88, 'opacity': 0, 'filter': 'blur(14px)', 'duration': 0.24,
                                               'ease': 'sale'}, t=t1 - 0.24))
        self.js.append(tw('to', f'#{oid}-v', {'opacity': 0, 'duration': 0.3, 'ease': 'sale'}, t=t1 - 0.2))
        self.sonar('whoosh_corto', t1 - 0.25)
        return marca

    def cta(self, k, o, t0, t1):
        """The closing text of montar.py, drawn again where it is burned, with the number rolling.

        It lands on top of the burned one, so when the stage fades the burned
        text is already in the same place and the handoff does not show.
        """
        oid = f'o{k}'
        numero = int(o['numero'])
        linea_num, linea_txt = (linea.format(numero=numero) for linea in subtitular.TEXTO_CIERRE)
        antes, _, despues = linea_num.partition(str(numero))
        valores = sorted({int(round(numero * (1 - (1 - i / 11) ** 3))) for i in range(12)})
        cifras = ''.join(f'<span class="nm" id="{oid}-n{v}">{v}</span>' for v in valores)
        marca = (f'<div class="ov2 cta2" id="{oid}">'
                 f'<div class="cl" id="{oid}-a" style="top:{subtitular.CIERRE_NUMERO_Y}px;font-size:{subtitular.CIERRE_NUMERO_TAM * ASS_A_CSS:.0f}px;'
                 f'letter-spacing:2px">{html.escape(antes)}{cifras}{html.escape(despues)}</div>'
                 f'<div class="cl" id="{oid}-b" style="top:{subtitular.CIERRE_TEXTO_Y}px;font-size:{subtitular.CIERRE_TEXTO_TAM * ASS_A_CSS:.0f}px;'
                 f'letter-spacing:1px">{html.escape(linea_txt)}</div></div>')
        self.js.append(tw('set', f'#{oid}', {'opacity': 1}, t=t0))
        self.js.append(tw('fromTo', f'#{oid}-a', {'yPercent': -50, 'scale': 1.3, 'opacity': 0, 'filter': 'blur(14px)'},
                          {'yPercent': -50, 'scale': 1, 'opacity': 1, 'filter': 'blur(0px)', 'duration': 0.4, 'ease': 'entra'}, t=t0))
        self.js.append(tw('fromTo', f'#{oid}-b', {'yPercent': 30, 'opacity': 0},
                          {'yPercent': -50, 'opacity': 1, 'duration': 0.4, 'ease': 'entra'}, t=t0 + 0.15))
        for i, v in enumerate(valores):
            ti = t0 + 0.045 * i
            self.js.append(tw('set', f'#{oid}-n{v}', {'display': 'inline'}, t=ti))
            if i + 1 < len(valores):
                self.js.append(tw('set', f'#{oid}-n{v}', {'display': 'none'}, t=t0 + 0.045 * (i + 1)))
        self.sonar('whoosh_corto', t0 - 0.05)
        self.sonar('pop', t0 + 0.045 * len(valores))
        # It fades with the stage: from then on the burned text is the only one.
        self.js.append(tw('to', f'#{oid}', {'opacity': 0, 'duration': 0.28, 'ease': 'sale'}, t=t1 - 0.28))
        self.capturas.append(t0 + 0.7)
        return marca

    def tarjeta(self, k, o, t0, t1):
        oid = f'o{k}'
        pasos = o['pasos']
        caras = {0: [], 1: []}
        textos = []
        tiempos_paso = []
        for j, p in enumerate(pasos):
            tj = t0 if j == 0 and not p.get('en') else self.t(p['en']) if p.get('en') else t0
            tiempos_paso.append(tj)
            if p.get('logo'):
                contenido = f'<div class="paso logo" id="{oid}-s{j}">{self.logo(p["logo"])}</div>'
            else:
                contenido = f'<div class="paso" id="{oid}-s{j}">{self.icono(p["icono"])}</div>'
            caras[j % 2].append(contenido)
            pid = f'{oid}-t{j}'
            chip = f'<div class="chip"><i></i>{html.escape(p["chip"])}</div>' if p.get('chip') else ''
            fin_paso = self.t(pasos[j + 1]['en']) if j + 1 < len(pasos) else t1
            cuerpo, ids, tiempos = self.texto_cinetico(f'{pid}w', p['texto'], p.get('en', o['desde']), hasta_t=fin_paso)
            extra = ''
            if p.get('extra') == 'lineas':
                extra = f'<div class="esq" id="{pid}-esq"><i style="width:92%"></i><i style="width:74%"></i><i style="width:56%"></i></div>'
                self.js.append(tw('to', f'#{pid}-esq i', {'scaleX': 1, 'duration': 0.5, 'ease': 'entra', 'stagger': 0.14},
                                  t=tiempos[-1] + 0.15))
            if p.get('extra') == 'flecha':
                cuerpo += f'<span class="flecha" id="{pid}-fl">{self.icono("arrow-down")}</span>'
                ta = tiempos[0] + 0.25
                self.js.append(tw('fromTo', f'#{pid}-fl', {'opacity': 0, 'y': -30},
                                  {'opacity': 1, 'y': 0, 'duration': 0.35, 'ease': 'entra'}, t=ta))
                self.dibujar(f'#{pid}-fl', ta, 0.3)
                rebotes = max(1, int((fin_paso - 0.3 - ta - 0.4) / 0.5))
                self.js.append(tw('to', f'#{pid}-fl', {'y': 16, 'duration': 0.25, 'ease': 'sine.inOut', 'yoyo': True,
                                                        'repeat': rebotes * 2 - 1}, t=ta + 0.4))
            textos.append(f'<div class="t" id="{pid}">{chip}<div class="big">{cuerpo}</div>{extra}</div>')
            if j:
                anteriores = self._ids_paso[j - 1]
                self.salir_palabras(anteriores, tj - 0.02)
                self.js.append(tw('to', f'#{oid}-t{j - 1}', {'opacity': 0, 'duration': 0.2}, t=tj + 0.05))
                self.js.append(tw('fromTo', f'#{pid}', {'opacity': 0}, {'opacity': 1, 'duration': 0.01}, t=tj))
            self._ids_paso = getattr(self, '_ids_paso', {})
            self._ids_paso[j] = ids
            self.capturas.append(min(fin_paso - 0.3, max(tiempos[-1] + 0.45, tj + 0.6)))
        clase = 'ov2 tj grande' if o.get('grande') else 'ov2 tj'
        if self.entrada == '3d':
            clase += ' prof'
        burst = f'<div class="burst" id="{oid}-bu"></div>'
        marca = (f'<div class="{clase}" id="{oid}" style="top:{o.get("top", 690)}px">'
                 f'<div class="brillo"><i class="brr" id="{oid}-brr" style="top:-20px;height:400px"></i></div>'
                 f'<div class="tile" id="{oid}-tile"><div class="tile-in" id="{oid}-ti">'
                 f'<div class="cara f0">{"".join(caras[0])}</div><div class="cara f1">{"".join(caras[1])}</div>'
                 f'</div>{burst}</div><div class="txs">{"".join(textos)}</div></div>')
        # Entrance: the card rises, the tile flips in, the first icon draws itself.
        self.entrar(f'#{oid}', t0, hasta=t1)
        self.js.append(tw('set', f'#{oid}-s0', {'display': 'block'}, t=0))
        self.js.append(tw('fromTo', f'#{oid}-ti', {'rotationY': -100}, {'rotationY': 0, 'duration': 0.6,
                                                                        'ease': 'back.out(1.5)'}, t=t0 + 0.05))
        self.dibujar(f'#{oid}-s0', t0 + 0.18)
        self.sonar('pop', t0)
        for j in range(1, len(pasos)):
            tj = tiempos_paso[j]
            self.js.append(tw('set', f'#{oid}-s{j}', {'display': 'block'}, t=tj - 0.01))
            if j >= 2:
                self.js.append(tw('set', f'#{oid}-s{j - 2}', {'display': 'none'}, t=tj - 0.01))
            self.js.append(tw('to', f'#{oid}-ti', {'rotationY': 180 * j, 'duration': 0.55, 'ease': 'mueve'}, t=tj))
            self.js.append(tw('to', f'#{oid}-tile', {'scale': 1.12, 'duration': 0.27, 'yoyo': True, 'repeat': 1,
                                                      'ease': 'sine.inOut'}, t=tj))
            if not pasos[j].get('logo'):
                self.dibujar(f'#{oid}-s{j}', tj + 0.2)
            self.sonar('switch', tj)
            if self.golpes_pasos and not pasos[j].get('particulas'):
                self.golpe(tj + 0.25, 1.05, 3, vol=0.4)
        bursts = []
        if self.brillo_entradas:
            self.js.append(tw('fromTo', f'#{oid}-brr', {'x': -420, 'opacity': 1},
                              {'x': 1300, 'opacity': 1, 'duration': 0.75, 'ease': 'mueve', 'immediateRender': False}, t=t0 + 0.3))
        for j, p in enumerate(pasos):
            if not p.get('particulas') and self.estallidos_pasos and j:
                bursts.append(self.estallido(f'{oid}-bu{j}', tiempos_paso[j] + 0.3, n=14, radio=(90, 190),
                                             colores=p.get('colores'), semilla=k * 10 + j))
            if p.get('particulas'):
                hit = (self.t(p['particulas']) + ADELANTO) if isinstance(p['particulas'], (str, dict)) else tiempos_paso[j] + 0.3
                bursts.append(self.estallido(f'{oid}-bu{j}', hit, n=26, colores=p.get('colores'), semilla=k * 10 + j))
                self.sonar(p.get('sonido', 'campana'), hit)
            if p.get('acento'):
                hit = self.t(p['acento']) + ADELANTO
                bursts.append(self.estallido(f'{oid}-ac{j}', hit, n=16, radio=(100, 200), colores=p.get('colores'),
                                             semilla=k * 10 + j + 5))
                self.golpe(hit, 1.05, 2, vol=0.45)
                self.js.append(tw('fromTo', f'#{oid}-brr', {'x': -420, 'opacity': 1},
                                  {'x': 1300, 'opacity': 1, 'duration': 0.7, 'ease': 'mueve', 'immediateRender': False},
                                  t=hit + 0.05))
                self.capturas.append(hit + 0.15)
            if p.get('brillo'):
                hit = tiempos_paso[j] + 0.35
                self.js.append(tw('fromTo', f'#{oid}-brr', {'x': -420, 'opacity': 1},
                                  {'x': 1300, 'opacity': 1, 'duration': 0.8, 'ease': 'mueve', 'immediateRender': False}, t=hit))
        if bursts:
            marca = marca.replace(burst, f'<div class="burst" id="{oid}-bu">{"".join(bursts)}</div>')
        self.salir(f'#{oid}', t1)
        return marca

    def tipeo(self, k, o, t0, t1):
        oid = f'o{k}'
        texto = o['texto']
        caracteres = ''.join(f'<span class="ch" id="{oid}-c{i}">{"&nbsp;" if c == " " else html.escape(c)}</span>'
                             for i, c in enumerate(texto))
        rec = ''
        if o.get('chip'):
            rec = f'<div class="rec" id="{oid}-rec"><i id="{oid}-dot"></i><span>{html.escape(o["chip"])}</span></div>'
        marca = (f'<div class="ov2 term-wrap" id="{oid}" style="top:{o.get("top", 390)}px">{rec}'
                 f'<div class="term{" prof" if self.entrada == "3d" else ""}" id="{oid}-term"><div class="bar"><b style="background:{SEMAFORO[0]}"></b>'
                 f'<b style="background:{SEMAFORO[1]}"></b><b style="background:{SEMAFORO[2]}"></b>'
                 f'<span class="lab">{html.escape(o.get("barra", ""))}</span></div>'
                 f'<div class="body"><span class="ps">&gt;</span>{caracteres}<span class="cur" id="{oid}-cur"></span></div></div></div>')
        self.js.append(tw('set', f'#{oid}', {'opacity': 1}, t=t0))
        if rec:
            self.js.append(tw('fromTo', f'#{oid}-rec', {'opacity': 0, 'x': -40, 'filter': 'blur(8px)'},
                              {'opacity': 1, 'x': 0, 'filter': 'blur(0px)', 'duration': 0.45, 'ease': 'entra'}, t=t0))
            parada = self.t(o['para']) if o.get('para') else t0 + 0.8
            # An odd number of repeats ends the blink lit, and it never runs past the stop.
            repeticiones = max(1, int((parada - t0) / 0.22) - 1)
            repeticiones -= 0 if repeticiones % 2 else 1
            self.js.append(tw('to', f'#{oid}-dot', {'opacity': 0.35, 'duration': 0.22, 'yoyo': True,
                                                     'repeat': max(1, repeticiones), 'ease': 'sine.inOut'}, t=t0))
            self.js.append(tw('to', f'#{oid}-dot', {'opacity': 1, 'borderRadius': '4px', 'backgroundColor': color_marca('text'),
                                                     'boxShadow': f'0 0 0px {color_marca("text")}', 'duration': 0.2, 'ease': 'entra'}, t=parada))
            self.sonar('click', parada)
        self.entrar(f'#{oid}-term', t0 + 0.12, hasta=t1)
        self.sonar('whoosh_corto', t0)
        a = self.t(o['escribe']['desde']) + ADELANTO * 0.5
        b = self.t(o['escribe']['hasta']) + ADELANTO
        n = len(texto)
        for i in range(n):
            ti = a + (b - a) * i / max(1, n - 1)
            self.js.append(tw('set', f'#{oid}-c{i}', {'display': 'inline'}, t=ti))
            if texto[i] != ' ' and i % 2 == 0:
                self.sonar('tecla', ti)
        fin_tipeo = b + 0.05
        parpadeos = max(1, int((t1 - fin_tipeo) / 0.5))
        self.js.append(tw('to', f'#{oid}-cur', {'opacity': 0, 'duration': 0.04, 'yoyo': True, 'repeat': parpadeos * 2 - 1,
                                                 'repeatDelay': 0.25}, t=fin_tipeo))
        if o.get('enter'):
            te = self.t(o['enter']) + ADELANTO
            self.js.append(tw('to', f'#{oid}-term', {'borderColor': color_marca('accent', 1),
                                                      'boxShadow': f'0 34px 90px rgba(0,0,0,0.6), 0 0 120px {color_marca("accent", 0.55)}',
                                                      'duration': 0.18, 'ease': 'entra'}, t=te))
            self.js.append(tw('to', f'#{oid}-term', {'scale': 1.035, 'duration': 0.12, 'yoyo': True, 'repeat': 1,
                                                      'ease': 'power2.out'}, t=te))
            self.sonar('click', te)
        self.capturas.append(fin_tipeo + 0.2)
        self.salir(f'#{oid}', t1)
        return marca

    def onda(self, k, o, t0, t1):
        oid = f'o{k}'
        cuerpo, ids, tiempos = self.texto_cinetico(f'{oid}-w', o['texto'], o.get('en', o['desde']), hasta_t=t1)
        rnd = random.Random(k)
        tramos = o.get('tramos', [16, -7, 14, -6, 13])
        barras, i, huecos = [], 0, []
        paso_x = 16
        total = sum(abs(n) for n in tramos) * paso_x
        quitado = sum(-n for n in tramos if n < 0) * paso_x
        izquierda = (940 - total) / 2
        # The silences collapse with transforms only: each voice segment slides
        # left by the silence before it, and the whole wave recenters.
        corrimientos, silencio_previo = [], 0
        for g, n in enumerate(tramos):
            if n < 0:
                huecos.append(izquierda + (i + (-n) / 2) * paso_x)
                for _ in range(-n):
                    barras.append('<i class="s" style="height:8px"></i>')
                    i += 1
                silencio_previo += -n * paso_x
            else:
                for m in range(n):
                    env = math.sin(math.pi * (m + 0.5) / n)
                    alto = int(30 + 150 * env * rnd.uniform(0.45, 1.0))
                    barras.append(f'<i class="v g{g}" style="height:{alto}px"></i>')
                    i += 1
                corrimientos.append((g, quitado / 2 - silencio_previo))
        tijeras = ''.join(f'<span class="tij" id="{oid}-x{h}" style="left:{x:.0f}px">{self.icono("scissors")}</span>'
                          for h, x in enumerate(huecos))
        marca = (f'<div class="ov2 kin onda" id="{oid}" style="top:{o.get("top", 330)}px">'
                 f'<div class="ln" style="font-size:{o.get("tam", 92)}px">{cuerpo}</div>'
                 f'<div class="wave" id="{oid}-wave">{"".join(barras)}{tijeras}</div></div>')
        self.js.append(tw('set', f'#{oid}', {'opacity': 1}, t=t0))
        self.js.append(tw('fromTo', f'#{oid}-wave i', {'scaleY': 0.1}, {'scaleY': 1, 'duration': 0.45, 'ease': 'entra',
                                                                         'stagger': 0.008}, t=t0 + 0.05))
        tc = self.t(o['corte']) + ADELANTO
        for h in range(len(huecos)):
            th = tc - 0.28 + 0.1 * h
            self.js.append(tw('fromTo', f'#{oid}-x{h}', {'opacity': 0, 'scale': 0.7, 'rotation': -30},
                              {'opacity': 1, 'scale': 1, 'rotation': 0, 'duration': 0.2, 'ease': 'back.out(2.5)'}, t=th))
            self.dibujar(f'#{oid}-x{h}', th, 0.2)
            self.js.append(tw('to', f'#{oid}-x{h}', {'rotation': 25, 'duration': 0.08, 'yoyo': True, 'repeat': 1}, t=th + 0.2))
            self.js.append(tw('to', f'#{oid}-x{h}', {'opacity': 0, 'y': -30, 'duration': 0.2, 'ease': 'sale'}, t=tc + 0.25))
        self.js.append(tw('to', f'#{oid}-wave i.s', {'scaleX': 0.2, 'scaleY': 0.2, 'opacity': 0,
                                                      'duration': 0.3, 'ease': 'sale'}, t=tc))
        for g, dx in corrimientos:
            self.js.append(tw('to', f'#{oid}-wave i.g{g}', {'x': round(dx, 1), 'duration': 0.45, 'ease': 'mueve'}, t=tc + 0.05))
        self.js.append(tw('to', f'#{oid}-wave i.v', {'scaleY': 1.18, 'duration': 0.14, 'yoyo': True, 'repeat': 1,
                                                      'ease': 'power2.out', 'stagger': 0.004}, t=tc + 0.35))
        self.sonar('switch', tc - 0.2)
        self.sonar('pop2', tc + 0.3)
        if self.golpes_pasos:
            self.golpe(tc + 0.05, 1.05, 3, sonido=False)
        self.sonar('whoosh_corto', t0)
        self.capturas.append(tc - 0.12)
        self.capturas.append(tc + 0.8)
        self.salir(f'#{oid}', t1)
        return marca

    def union(self, k, o, t0, t1):
        oid = f'o{k}'
        chip = f'<div class="chip"><i></i>{html.escape(o["chip"])}</div>' if o.get('chip') else ''
        a, b = o['a'], o['b']
        marca = (f'<div class="ov2 tj union{" prof" if self.entrada == "3d" else ""}" id="{oid}" style="top:{o.get("top", 700)}px">'
                 f'<div class="brillo"><i class="brr" id="{oid}-brr" style="top:-20px;height:340px"></i></div>{chip}'
                 f'<div class="row" id="{oid}-row"><div class="pill a" id="{oid}-a">{acento(a)}</div>'
                 f'<div class="mas" id="{oid}-m">+</div><div class="pill b" id="{oid}-b">{acento(b)}</div></div>'
                 f'<div class="burst" id="{oid}-bu"></div></div>')
        self.entrar(f'#{oid}', t0, hasta=t1)
        self.js.append(tw('fromTo', f'#{oid}-a', {'x': -160, 'opacity': 0}, {'x': 0, 'opacity': 1, 'duration': 0.5,
                                                                            'ease': 'entra'}, t=t0 + 0.08))
        self.js.append(tw('fromTo', f'#{oid}-b', {'x': 160, 'opacity': 0}, {'x': 0, 'opacity': 1, 'duration': 0.5,
                                                                           'ease': 'entra'}, t=t0 + 0.16))
        tm = self.t(o['en']) + ADELANTO
        self.js.append(tw('to', f'#{oid}-row', {'gap': 0, 'duration': 0.4, 'ease': 'mueve'}, t=tm))
        self.js.append(tw('to', f'#{oid}-m', {'width': 0, 'opacity': 0, 'scale': 0.5, 'duration': 0.3, 'ease': 'mueve'}, t=tm))
        self.js.append(tw('to', f'#{oid}-a', {'borderTopRightRadius': 0, 'borderBottomRightRadius': 0, 'borderRightWidth': 0,
                                               'duration': 0.3, 'ease': 'mueve'}, t=tm + 0.1))
        self.js.append(tw('to', f'#{oid}-b', {'borderTopLeftRadius': 0, 'borderBottomLeftRadius': 0, 'borderLeftWidth': 0,
                                               'backgroundColor': color_marca('accent', 0.13), 'borderColor': color_marca('accent', 0.65),
                                               'duration': 0.3, 'ease': 'mueve'}, t=tm + 0.1))
        self.js.append(tw('fromTo', f'#{oid}-brr', {'x': -420, 'opacity': 1},
                          {'x': 1300, 'opacity': 1, 'duration': 0.7, 'ease': 'mueve', 'immediateRender': False}, t=tm + 0.35))
        self.js.append(tw('to', f'#{oid}-row', {'scale': 1.06, 'duration': 0.14, 'yoyo': True, 'repeat': 1,
                                                 'ease': 'power2.out'}, t=tm + 0.38))
        self.sonar('pop', t0)
        self.sonar('pop2', tm + 0.38)
        if self.golpes_pasos:
            self.golpe(tm + 0.38, 1.05, 3, sonido=False)
        if self.estallidos_pasos:
            piezas = self.estallido(f'{oid}-bu', tm + 0.38, n=18, radio=(140, 300), semilla=k * 10)
            marca = marca.replace(f'<div class="burst" id="{oid}-bu"></div>', f'<div class="burst" id="{oid}-bu">{piezas}</div>')
        self.capturas.append(min(t1 - 0.3, tm + 0.55))
        self.salir(f'#{oid}', t1)
        return marca

    def burbuja(self, k, o, t0, t1):
        oid = f'o{k}'
        chip = f'<div class="chip" id="{oid}-chip"><i></i>{html.escape(o["chip"])}</div><br>' if o.get('chip') else ''
        cuerpo, ids, tiempos = self.texto_cinetico(f'{oid}-w', o['texto'], o.get('en', o['desde']), hasta_t=t1)
        marca = (f'<div class="ov2 bub" id="{oid}" style="top:{o.get("top", 720)}px">{chip}'
                 f'<div class="burb{" prof" if self.entrada == "3d" else ""}" id="{oid}-b">'
                 f'<span class="dots" id="{oid}-d"><i></i><i></i><i></i></span><span>{cuerpo}</span><span class="tk" id="{oid}-tk">'
                 f'{self.icono("check-check")}</span></div></div>')
        self.js.append(tw('set', f'#{oid}', {'opacity': 1}, t=t0))
        if chip:
            self.js.append(tw('fromTo', f'#{oid}-chip', {'opacity': 0, 'x': 40}, {'opacity': 1, 'x': 0, 'duration': 0.4,
                                                                                  'ease': 'entra'}, t=t0))
        tb = t0 + 0.1
        self.js.append(tw('fromTo', f'#{oid}-b', {'opacity': 0, 'scale': 0.82, 'y': 40, 'transformOrigin': '92% 100%'},
                          {'opacity': 1, 'scale': 1, 'y': 0, 'duration': 0.55, 'ease': 'back.out(2.2)'}, t=tb))
        self.dibujar(f'#{oid}-tk', tiempos[-1] + 0.05, 0.3)
        # While the words have not been said, the bubble shows that it is typing.
        espera = tiempos[0] - tb
        if espera > 0.4:
            saltos = max(1, int((espera - 0.1) / 0.36))
            self.js.append(tw('to', f'#{oid}-d i', {'y': -12, 'duration': 0.18, 'ease': 'sine.inOut', 'yoyo': True,
                                                     'repeat': saltos * 2 - 1, 'stagger': 0.09}, t=tb + 0.1))
        self.js.append(tw('set', f'#{oid}-d', {'opacity': 0}, t=tiempos[0]))
        self.sonar('gota', tb)
        if self.golpes_pasos:
            self.golpe(tb + 0.1, 1.04, 2, sonido=False)
        self.capturas.append(min(t1 - 0.3, tiempos[-1] + 0.45))
        self.salir(f'#{oid}', t1)
        return marca

    def barrido(self, j, b):
        t = self.t(b['en'])
        bid = f'brr{j}'
        self.js.append(tw('fromTo', f'#{bid}', {'x': -500, 'opacity': 1},
                          {'x': 1500, 'opacity': 1, 'duration': b.get('dur', 0.9), 'ease': 'mueve', 'immediateRender': False}, t=t))
        self.capturas.append(t + 0.4)
        return f'<i class="brr" id="{bid}" style="top:{b.get("top", 0)}px;height:{b.get("alto", 400)}px;width:{b.get("ancho", 420)}px"></i>'

    def grilla(self, k, o, t0, t1):
        """A full-screen scene: a grid whose cells light one by one while a number counts up to them.

        It is the "office of agents" of editar-yt-mid's escena carried to 9:16:
        the frame blurs behind a dark stage, a chip names the scene, the cells
        draw themselves in, light in step with the count ("marcar": from "en"
        to "hasta", where the number lands), a log adds its lines one by one
        and a bar fills in every cell at once ("paralelo", by default when the
        log starts). From the first frame something moves, so it can open a
        reel. It leaves pushing towards the camera while the video comes back
        into focus. Fields: chip, columnas, filas, icono, marcar {en, hasta},
        numero {valor, etiqueta, tam, curva}, log {titulo, lineas, en, hasta},
        paralelo, brillo, desenfoque.
        """
        oid = f'o{k}'
        columnas, filas = int(o.get('columnas', 5)), int(o.get('filas', 2))
        n = columnas * filas
        icono = o.get('icono', 'bot')
        marcar = o['marcar']
        ta = self.t(marcar['en'])
        tb = self.t(marcar['hasta']) + ADELANTO
        numero = o.get('numero') or {}
        valor = int(numero.get('valor', n))
        abre = t0 < 0.05
        partes = []

        # The stage: the same pieces as the escenario (glows, floor, dust, vignette).
        rnd = random.Random(70 + k)
        polvo = []
        for i in range(22):
            x, y = rnd.randint(20, 1060), rnd.randint(280, 1880)
            tam = rnd.choice([3, 4, 5, 6])
            polvo.append(f'<i class="polvo" id="{oid}-d{i}" style="left:{x}px;top:{y}px;width:{tam}px;height:{tam}px;'
                         f'opacity:{rnd.uniform(0.15, 0.55):.2f}"></i>')
            self.js.append(tw('to', f'#{oid}-d{i}', {'y': -rnd.randint(60, 160), 'x': rnd.randint(-40, 40),
                                                    'duration': t1 - t0, 'ease': 'none'}, t=t0))
        partes.append(f'<div class="esc grl-fondo" id="{oid}-f" style="top:0;height:{H}px">'
                      f'<div class="glow" id="{oid}-g"></div><div class="glow b" id="{oid}-g2"></div>'
                      f'<div class="piso" id="{oid}-p"></div>{"".join(polvo)}<div class="vig"></div></div>')
        self.js.append(tw('fromTo', f'#{oid}-p', {'backgroundPosition': '0px 0px'},
                          {'backgroundPosition': f'0px {96 * max(1, int((t1 - t0) / 1.2))}px', 'duration': t1 - t0,
                           'ease': 'none', 'immediateRender': False}, t=t0))
        self.js.append(tw('to', f'#{oid}-g', {'x': 380, 'y': 220, 'duration': t1 - t0, 'ease': 'sine.inOut'}, t=t0))
        self.js.append(tw('to', f'#{oid}-g2', {'x': -340, 'y': 160, 'duration': t1 - t0, 'ease': 'sine.inOut'}, t=t0))

        cam = []
        if o.get('chip'):
            cam.append(f'<div class="chip grl-chip" id="{oid}-chip" style="top:300px"><i></i>{html.escape(o["chip"])}</div>')
            tc = self.t(o['chip_en']) if o.get('chip_en') else t0
            if abre and tc < 0.05:
                # On the first frame already, settling in.
                self.js.append(tw('set', f'#{oid}-chip', {'opacity': 1}, t=0))
                self.js.append(tw('fromTo', f'#{oid}-chip', {'scale': 1.14, 'y': -10},
                                  {'scale': 1, 'y': 0, 'duration': 0.6, 'ease': 'entra', 'immediateRender': False}, t=0))
            else:
                self.js.append(tw('fromTo', f'#{oid}-chip', {'opacity': 0, 'y': 18, 'filter': 'blur(8px)'},
                                  {'opacity': 1, 'y': 0, 'filter': 'blur(0px)', 'duration': 0.4, 'ease': 'entra',
                                   'immediateRender': False}, t=tc))

        # The number counts with a soft ease-out and lands on "hasta"; each cell
        # lights on the frame its value appears. "curva" is the exponent of the
        # ease: the cubic of the escena counter (3) holds the last value about a
        # second in a 2 s count, which reads as a stall at the opening of a reel.
        curva = float(numero.get('curva', 1.4))
        tiempos = {v: ta + (tb - ta) * (1 - (1 - v / valor) ** (1 / curva)) for v in range(1, valor + 1)}
        tam_num = int(numero.get('tam', 290))
        estallido = self.estallido(f'{oid}-bu', tb, n=30, radio=(200, 460), semilla=k * 10 + 3)
        cam.append(f'<div class="grl-num" id="{oid}-num" style="top:360px;font-size:{tam_num}px">'
                   f'<span class="burst" id="{oid}-bu">{estallido}</span><span id="{oid}-n">0</span></div>')
        if abre:
            # The 0 is there from the first frame and starts counting with "marcar".
            self.js.append(tw('set', f'#{oid}-num', {'opacity': 1}, t=0))
            self.js.append(tw('fromTo', f'#{oid}-num', {'scale': 0.9}, {'scale': 1, 'duration': 0.5, 'ease': 'back.out(1.6)',
                                                                       'immediateRender': False}, t=0))
        else:
            self.js.append(tw('fromTo', f'#{oid}-num', {'opacity': 0, 'scale': 0.8, 'filter': 'blur(10px)'},
                              {'opacity': 1, 'scale': 1, 'filter': 'blur(0px)', 'duration': 0.4, 'ease': 'back.out(1.6)',
                               'immediateRender': False}, t=ta))
        for v, tv in tiempos.items():
            self.js.append(tw('set', f'#{oid}-n', {'textContent': str(v)}, t=tv))
        self.js.append(tw('fromTo', f'#{oid}-n', {'scale': 1.25}, {'scale': 1, 'duration': 0.5, 'ease': 'back.out(2)',
                                                                 'immediateRender': False}, t=tb))
        self.sonar('campana', tb, 0.25)
        self.capturas.append(tb + 0.15)
        if numero.get('etiqueta'):
            cuerpo, _ids, _t = self.texto_cinetico(f'{oid}-et', numero['etiqueta'], marcar['hasta'], letras=True, hasta_t=t1)
            cam.append(f'<div class="grl-et" id="{oid}-etq" style="top:{360 + int(tam_num * 0.95)}px;'
                       f'font-size:{int(numero.get("tam_etiqueta", 120))}px">{cuerpo}</div>')

        # The cells: they come in and draw their icon from the first frame.
        celdas = []
        for i in range(n):
            cid = f'{oid}-c{i}'
            celdas.append(f'<div class="grl-cel" id="{cid}"><span class="ico-c">{self.icono(icono)}</span>'
                          f'<i class="grl-bar"><i id="{cid}-b"></i></i></div>')
        top_grilla = 820
        cam.append(f'<div class="grl-grid" id="{oid}-grid" style="top:{top_grilla}px;'
                   f'grid-template-columns:repeat({columnas}, 1fr)">{"".join(celdas)}</div>')
        entrada = t0 if abre else t0 + 0.1
        desde_opacidad = 0.6 if abre else 0.0
        if abre:
            # The first frame already shows the grid, so the reel never opens empty.
            self.js.append(tw('set', f'#{oid}-grid .grl-cel', {'opacity': desde_opacidad}, t=0))
        self.js.append(tw('fromTo', f'#{oid}-grid .grl-cel', {'opacity': desde_opacidad, 'y': 34, 'scale': 0.9},
                          {'opacity': 1, 'y': 0, 'scale': 1, 'duration': 0.45, 'ease': 'entra', 'stagger': 0.03,
                           'immediateRender': False}, t=entrada))
        # Each icon draws itself on its own, so the ten are done within half a second.
        for i in range(n):
            self.dibujar(f'#{oid}-c{i}', entrada + 0.03 * i, 0.4)
        for i in range(n):
            cid = f'{oid}-c{i}'
            ti = tiempos[max(1, min(valor, math.ceil((i + 1) * valor / n)))]
            self.js.append(tw('fromTo', f'#{cid}',
                              {'backgroundColor': color_marca('accent', 0.07), 'borderColor': color_marca('accent', 0.38),
                               'color': color_marca('accent-light', 0.55), 'boxShadow': f'0 0 0px {color_marca("accent", 0)}'},
                              {'backgroundColor': color_marca('accent', 0.92), 'borderColor': color_marca('accent-light', 1),
                               'color': color_marca('deep', 1), 'boxShadow': f'0 0 38px {color_marca("accent", 0.6)}',
                               'duration': 0.22, 'ease': 'entra', 'immediateRender': False}, t=ti))
            self.js.append(tw('fromTo', f'#{cid}', {'scale': 1.16}, {'scale': 1, 'duration': 0.4, 'ease': 'back.out(2)',
                                                                   'immediateRender': False}, t=ti))
            # A key press per cell: 'click' (click_003, 10 ms) is shorter than
            # the 0.02 s floor of preparar_sonidos and never sounds.
            self.sonar('tecla', ti, 0.35)
        self.capturas.append(ta + (tb - ta) * 0.45)

        # The log adds its lines one by one between "en" and "hasta".
        tp = None
        log = o.get('log')
        if log:
            lineas = log.get('lineas') or []
            tl0 = self.t(log['en'])
            tl1 = self.t(log['hasta']) + ADELANTO if log.get('hasta') else tl0 + 0.3 * len(lineas)
            filas_log = ''.join(f'<div class="l" id="{oid}-l{i}">{acento(str(l))}</div>' for i, l in enumerate(lineas))
            cam.append(f'<div class="grl-log" id="{oid}-log" style="top:{top_grilla + filas * 128 + (filas - 1) * 20 + 54}px">'
                       f'<div class="bar"><b></b><b></b><b></b><span>{html.escape(log.get("titulo", ""))}</span></div>'
                       f'<div class="cuerpo" style="min-height:{48 + 56 * len(lineas)}px">{filas_log}</div></div>')
            self.js.append(tw('fromTo', f'#{oid}-log', {'opacity': 0, 'y': 60, 'rotationX': 38, 'transformPerspective': 1200,
                                                       'filter': 'blur(10px)'},
                              {'opacity': 1, 'y': 0, 'rotationX': 0, 'filter': 'blur(0px)', 'duration': 0.5, 'ease': 'entra',
                               'immediateRender': False}, t=tl0))
            self.sonar('whoosh_corto', tl0 - 0.04)
            cada = (tl1 - tl0 - 0.15) / max(1, len(lineas))
            for i in range(len(lineas)):
                tli = tl0 + 0.15 + cada * i
                self.js.append(tw('set', f'#{oid}-l{i}', {'display': 'block'}, t=tli))
                self.sonar('tecla', tli, 0.4)
            self.capturas.append(tl1 + 0.1)
            tp = tl0
        if o.get('paralelo'):
            tp = self.t(o['paralelo'])
        if tp is not None:
            # In parallel: every cell fills its bar at once, each at its own pace.
            for i in range(n):
                self.js.append(tw('fromTo', f'#{oid}-c{i}-b', {'scaleX': 0},
                                  {'scaleX': 1, 'duration': max(0.6, (t1 - tp - 0.5) * rnd.uniform(0.7, 1.0)),
                                   'ease': 'power1.inOut', 'immediateRender': False}, t=tp + rnd.uniform(0.0, 0.15)))
        if o.get('brillo'):
            tbr = self.t(o['brillo']) + ADELANTO
            partes_brillo = (f'<div class="brillo" style="position:absolute;inset:0;overflow:hidden"><i class="brr" '
                             f'id="{oid}-brr" style="top:0px;height:{H}px;width:460px"></i></div>')
            cam.append(partes_brillo)
            self.js.append(tw('fromTo', f'#{oid}-brr', {'x': -600, 'opacity': 1},
                              {'x': 1500, 'opacity': 1, 'duration': 0.85, 'ease': 'mueve', 'immediateRender': False}, t=tbr))
            self.js.append(tw('to', f'#{oid}-grid .grl-cel', {'scale': 1.07, 'duration': 0.16, 'yoyo': True, 'repeat': 1,
                                                              'ease': 'power2.out', 'stagger': 0.025}, t=tbr))
            self.sonar('whoosh_corto', tbr)

        partes.append(f'<div class="grl-cam" id="{oid}-cam">{"".join(cam)}</div>')
        marca = f'<div class="ov2 grl" id="{oid}">{"".join(partes)}</div>'

        # In: set on the first frame when it opens the reel, a short fade otherwise.
        self.impactos.append((t0, t1))
        self.js.append(tw('set', f'#{oid}', {'opacity': 1}, t=t0))
        desenfoque = f'blur({o.get("desenfoque", 16)}px)'
        if abre:
            self.js.append(tw('set', f'#{oid}-f', {'opacity': 1}, t=0))
            self.js.append(tw('set', '#vid', {'filter': desenfoque}, t=0))
        else:
            self.js.append(tw('fromTo', f'#{oid}-f', {'opacity': 0}, {'opacity': 1, 'duration': 0.3, 'ease': 'entra'}, t=t0))
            self.js.append(tw('fromTo', '#vid', {'filter': 'blur(0px)'}, {'filter': desenfoque, 'duration': 0.3,
                                                                           'ease': 'entra', 'immediateRender': False}, t=t0))
            self.sonar('whoosh', t0 - 0.15)
        # The scene drifts closer the whole time, then leaves towards the camera.
        salida = 0.42
        self.js.append(tw('fromTo', f'#{oid}-cam', {'scale': 1.0}, {'scale': 1.05, 'duration': max(0.5, t1 - salida - t0),
                                                                   'ease': 'sine.inOut', 'immediateRender': False}, t=t0))
        self.js.append(tw('fromTo', f'#{oid}-cam', {'scale': 1.05, 'opacity': 1, 'filter': 'blur(0px)'},
                          {'scale': 1.4, 'opacity': 0, 'filter': 'blur(16px)', 'duration': salida, 'ease': 'sale',
                           'immediateRender': False}, t=t1 - salida))
        self.js.append(tw('to', f'#{oid}-f', {'opacity': 0, 'duration': 0.38, 'ease': 'sale'}, t=t1 - 0.38))
        self.js.append(tw('to', '#vid', {'filter': 'blur(0px)', 'duration': 0.38, 'ease': 'sale'}, t=t1 - 0.38))
        self.js.append(tw('set', f'#{oid}', {'opacity': 0}, t=t1))
        self.sonar('whoosh', t1 - 0.45)
        self.capturas += [t0 + 0.5, t1 - 0.6]
        return marca


TIPOS_NUEVOS = {'titulo', 'cinetica', 'tarjeta', 'tipeo', 'onda', 'union', 'burbuja', 'impacto', 'cta', 'grilla'}


def leer_iconos_marca():
    if not ICONOS.is_file():
        print(f'  (no está {ICONOS}: solo hay los íconos propios de mg_reel)')
        return {}
    texto = ICONOS.read_text(encoding='utf-8')
    return {m.group(1)[2:]: m.group(2)
            for m in re.finditer(r'<symbol[^>]*\bid="(i-[^"]+)"[^>]*>([\s\S]*?)</symbol>', texto)}


def sintetizar_whoosh(destino, d, entrada, salida, pasa_alto, pasa_bajo, semilla):
    filtro = (f'highpass=f={pasa_alto},lowpass=f={pasa_bajo},afade=t=in:st=0:d={entrada}:curve=exp,'
              f'afade=t=out:st={d - salida:.3f}:d={salida}:curve=exp,aformat=channel_layouts=stereo')
    r = subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i',
                        f'anoisesrc=d={d}:c=pink:r=48000:a=0.9:s={semilla}', '-af', filtro, '-c:a', 'pcm_s16le',
                        str(destino)], capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f'No pude sintetizar {destino.name}: {r.stderr[-400:]}')


def preparar_sonidos(eventos, proyecto, fin, volumen=1.0):
    """Copies or synthesizes each sound into the project and returns the <audio> elements."""
    carpeta = proyecto / 'sfx'
    carpeta.mkdir(exist_ok=True)
    elementos, ultimos, rotacion = [], {}, {}
    duraciones = {}
    for n, ev in enumerate(sorted(eventos, key=lambda e: e['t'])):
        nombre = ev['sonido']
        if ev['t'] - ultimos.get(nombre, -9) < 0.07:
            continue
        ultimos[nombre] = ev['t']
        spec = SONIDOS[nombre]
        if 'sintesis' in spec:
            archivo = f'{nombre}.wav'
            if not (carpeta / archivo).exists():
                sintetizar_whoosh(carpeta / archivo, *spec['sintesis'], semilla=11 if nombre == 'whoosh' else 23)
        else:
            if 'archivos' in spec:
                i = rotacion.get(nombre, 0)
                origen = spec['archivos'][i % len(spec['archivos'])]
                rotacion[nombre] = i + 1
            else:
                origen = spec['archivo']
            archivo = Path(origen).name
            if not (carpeta / archivo).exists():
                shutil.copyfile(SFX_DIR / origen, carpeta / archivo)
        if archivo not in duraciones:
            duraciones[archivo] = duracion(carpeta / archivo)
        dur = min(duraciones[archivo], fin - ev['t'])
        if dur <= 0.02:
            continue
        vol = min(1.0, (ev['vol'] if ev.get('vol') is not None else spec['vol']) * volumen)
        elementos.append(f'<audio id="sfx{n}" class="clip" src="sfx/{archivo}" data-start="{ev["t"]:.3f}" '
                         f'data-duration="{dur:.3f}" data-track-index="{20 + n}" data-volume="{vol:.2f}"></audio>')
    return elementos


def armar(clip, ruta_palabras, ruta_plan, proyecto):
    clip, proyecto = Path(clip), Path(proyecto)
    proyecto.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(clip, proyecto / 'clip.mp4')
    palabras = cargar_palabras(ruta_palabras)
    plan = json.loads(Path(ruta_plan).read_text(encoding='utf-8'))
    dur = duracion(clip)
    limite = float(plan.get('limite', dur))
    marca = catalogo.Brand(config.BRAND_ASSETS)
    nuevo = Armado(palabras, marca, leer_iconos_marca(), limite, float(plan.get('intensidad', 1.0)))
    nuevo.entrada = plan.get('entrada', 'suave')
    nuevo.golpes_pasos = bool(plan.get('golpes_en_pasos'))
    nuevo.estallidos_pasos = bool(plan.get('estallidos_en_pasos'))
    nuevo.brillo_entradas = bool(plan.get('brillo_en_entradas'))
    nuevo.letras = bool(plan.get('letras'))
    nuevo.sacudida = bool(plan.get('sacudida_glitch'))
    if plan.get('sonido') is False:
        nuevo.sfx_activo = False
    elif isinstance(plan.get('sonido'), dict):
        nuevo.mapa_sfx = plan['sonido']
    cuerpos, js, ventanas = [], [], []
    for j, e in enumerate(plan.get('escenario', [])):
        cuerpos.append(nuevo.escenario(j, e))
    for k, o in enumerate(plan['overlays']):
        # The closing text is the one overlay that belongs right before the tail.
        if o['tipo'] != 'cta' and ubicar(o['desde'], palabras) > limite - 1.5:
            print(f'  (se saltea {o.get("chip") or o["tipo"]}: arranca después del cierre)')
            continue
        if o['tipo'] in TIPOS_NUEVOS:
            t0 = ubicar(o['desde'], palabras)
            t1 = ubicar(o['hasta'], palabras) if 'hasta' in o else min(limite - 0.2, t0 + o.get('duracion', 3.5))
            t1 = min(t1, limite)
            cuerpos.append(getattr(nuevo, o['tipo'])(k, o, t0, t1))
            if not o.get('paralelo'):
                ventanas.append((t0, t1, o.get('nombre') or o['tipo']))
            continue
        cuerpos.append(overlay_html(k, o))
        t0, t1, lineas = timeline(k, o, palabras, limite)
        ventanas.append((t0, t1, o.get('chip') or o['tipo']))
        js += lineas
    ventanas.sort()
    for (a0, a1, n1), (b0, b1, n2) in zip(ventanas, ventanas[1:]):
        if b0 < a1 - 0.03:
            raise SystemExit(f'Se pisan: {n1} ({a0:.2f}-{a1:.2f}) y {n2} ({b0:.2f}-{b1:.2f})')
    # Particles that live inside a word are written into that word's burst span.
    for clave, piezas in getattr(nuevo, 'js_html_burst', {}).items():
        cuerpos = [c.replace(f'<span class="burst" id="{clave}"></span>',
                             f'<span class="burst" id="{clave}">{piezas}</span>') for c in cuerpos]
    for j, b in enumerate(plan.get('barridos', [])):
        cuerpos.append(nuevo.barrido(j, b))
    for z in plan.get('zoom', []):
        t = ubicar(z, palabras) + ADELANTO
        if t > limite - 0.5:
            continue
        if isinstance(z, dict) and z.get('camara'):
            nuevo.golpe(t, z.get('fuerza', 1.08), z.get('blur', 0), z.get('sonido', True), z.get('vol'),
                        z.get('objetivo', 'todo'), z.get('origen'), z.get('mantener', 0.0), z.get('sacudida', False))
            continue
        js.append(f'tl.to("#vid", {{scale:1.06, duration:0.12, ease:"power2.out"}}, {t:.3f});')
        js.append(f'tl.to("#vid", {{scale:1.0, duration:0.5, ease:"power2.inOut"}}, {t + 0.12:.3f});')
        js.append(f'tl.fromTo("#flash", {{opacity:0.35}}, {{opacity:0, duration:0.35}}, {t:.3f});')
    for a in plan.get('acercar', []):
        nuevo.acercar(a)
    emos = []
    for j, e in enumerate(plan.get('emojis', [])):
        t = ubicar(e['en'], palabras) + ADELANTO
        if t > limite - 1.0:
            continue
        dur_e = min(e.get('dur', 1.6), max(0.3, limite - t - 0.8))
        size = e.get('size', 150)
        emos.append(f'<div class="emo" id="e{j}" style="left:{e.get("x", 820)}px; top:{e.get("y", 560)}px; font-size:{size}px">{e["emoji"]}</div>')
        js.append(f'tl.fromTo("#e{j}", {{opacity:0, scale:0, rotation:-30}}, {{opacity:1, scale:1, rotation:0, duration:0.45, ease:"back.out(3)"}}, {t:.3f});')
        js.append(f'tl.to("#e{j}", {{y:-40, rotation:8, duration:{dur_e:.2f}, ease:"sine.inOut"}}, {t + 0.45:.3f});')
        js.append(f'tl.to("#e{j}", {{opacity:0, scale:0.6, duration:0.3, ease:"power2.in"}}, {t + 0.45 + dur_e:.3f});')
    for s in plan.get('sfx', []):
        nuevo.sonar(s['sonido'], ubicar(s['en'], palabras) + ADELANTO + s.get('desfase', 0), s.get('vol'))
    js.insert(0, f'tl.fromTo("#barra", {{scaleX:0}}, {{scaleX:1, duration:{dur:.3f}, ease:"none"}}, 0);')
    js += nuevo.js
    usa_nuevo = bool(nuevo.js)
    audios = preparar_sonidos(nuevo.sonidos, proyecto, limite, float(plan.get('volumen_sfx', 1.0))) if nuevo.sonidos else []
    cabeza_nueva = ''
    defs = ''
    curvas = ''
    if usa_nuevo:
        cabeza_nueva = f'\n    <script src="{CUSTOM_EASE}"></script>'
        # The house curves of motion-architect (MIT, see THIRD_PARTY.md): strong
        # ease-out to enter, ease-in-out to move on screen, ease-in only to leave.
        curvas = ('gsap.registerPlugin(CustomEase);\n'
                  '      CustomEase.create("entra", "M0,0 C0.23,1 0.32,1 1,1");\n'
                  '      CustomEase.create("mueve", "M0,0 C0.77,0 0.175,1 1,1");\n'
                  '      CustomEase.create("sale", "M0,0 C0.55,0 1,0.45 1,1");\n')
        simbolos = ''.join(marca.symbols[i] for i in sorted(nuevo.logos))
        defs = f'<svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs>{simbolos}</defs></svg>'
    estilo = css_base() + (CSS_NUEVO if usa_nuevo else '')
    documento = f"""<!doctype html>
<html lang="es">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width={W}, height={H}" />
    {studio_config.theme_head()}
    <link href="{EMOJI_FONT}" rel="stylesheet">
    <script src="{GSAP}"></script>{cabeza_nueva}
    <style>{estilo}</style>
  </head>
  <body>
    {defs}
    <div id="root" data-composition-id="main" data-start="0" data-duration="{dur:.3f}" data-width="{W}" data-height="{H}">
      <video id="vid" class="clip" src="clip.mp4" playsinline data-start="0" data-duration="{dur:.3f}" data-track-index="0" data-has-audio="true"></video>
      <div id="velo" class="clip" data-start="0" data-duration="{dur:.3f}" data-track-index="1"></div>
      <div id="capas" class="clip" data-start="0" data-duration="{dur:.3f}" data-track-index="2">
        {''.join(cuerpos)}
        {''.join(emos)}
      </div>
      <div id="flash" class="flash clip" data-start="0" data-duration="{dur:.3f}" data-track-index="3"></div>
      <div id="barra" class="clip" data-start="0" data-duration="{dur:.3f}" data-track-index="4"></div>
      {''.join(audios)}
    </div>
    <script>
      {curvas}window.__timelines = window.__timelines || {{}};
      const tl = gsap.timeline({{ paused: true }});
      tl.set("#vid", {{scale:1}}, 0);
      {chr(10).join('      ' + l for l in js)}
      window.__timelines["main"] = tl;
    </script>
  </body>
</html>
"""
    (proyecto / 'index.html').write_text(documento, encoding='utf-8')
    (proyecto / 'vendor').mkdir(exist_ok=True)
    for nombre in ('gsap.min.js', 'CustomEase.min.js'):
        shutil.copyfile(VENDOR / nombre, proyecto / 'vendor' / nombre)
    (proyecto / 'hyperframes.json').write_text(json.dumps({
        '$schema': 'https://hyperframes.heygen.com/schema/hyperframes.json',
        'registry': 'https://raw.githubusercontent.com/heygen-com/hyperframes/main/registry',
        'paths': {'blocks': 'compositions', 'components': 'compositions/components', 'assets': 'assets'},
        'media': {'autoProxy': True}}, indent=2), encoding='utf-8')
    (proyecto / 'package.json').write_text(json.dumps({
        'name': proyecto.name, 'private': True, 'type': 'module'}, indent=2), encoding='utf-8')
    capturas = sorted({round(t, 2) for t in nuevo.capturas if 0 < t < limite})
    if not capturas:
        capturas = [round(t0 + 0.6 * (t1 - t0), 2) for t0, t1, _n in ventanas]
    (proyecto / 'meta.json').write_text(json.dumps({'fps': fps_de(clip), 'duracion': dur, 'ventanas': ventanas,
                                                     'capturas': capturas, 'sonidos': len(audios),
                                                     'plan': str(Path(ruta_plan))}, indent=2), encoding='utf-8')
    for t0, t1, n in ventanas:
        print(f'  {n:<28} {t0:6.2f} a {t1:6.2f} s')
    if audios:
        print(f'  {len(audios)} efectos de sonido')
    print(f'Composición en {proyecto} ({dur:.2f} s)')


# ---------------------------------------------------------------------------
# HyperFrames: lint, snapshot, render
# ---------------------------------------------------------------------------

def run_hyperframes(proyecto, argumentos, log=None):
    """npx hyperframes@<pinned> <argumentos>, run from inside the project, like animar.py."""
    for argumento in argumentos:
        if not SIN_ESPACIOS.match(str(argumento)):
            raise SystemExit(f'El argumento "{argumento}" tiene espacios: en Windows se rompe al pasar por cmd.')
    comando = [config.npx_path(), '--yes', f'hyperframes@{HF_VERSION}', *argumentos]
    if log is None:
        return subprocess.run(comando, cwd=proyecto, env=config.hyperframes_env(),
                              capture_output=True, text=True, encoding='utf-8', errors='replace')
    with open(log, 'a', encoding='utf-8') as salida:
        return subprocess.run(comando, cwd=proyecto, env=config.hyperframes_env(),
                              stdout=salida, stderr=subprocess.STDOUT)


def cmd_lint(proyecto):
    r = run_hyperframes(Path(proyecto), ['lint', '.'])
    salida = (r.stdout or '') + (r.stderr or '')
    m = re.search(r'(\d+) error\(s\), (\d+) warning\(s\)', salida)
    if not m:
        print(salida[-3000:])
        raise SystemExit('No encontré el resumen de lint en la salida de HyperFrames.')
    codigos = sorted(set(re.findall(r'[⚠✖] (?:\[[^\]]*\] )?([a-z_]+)', salida)))
    print(f'lint: {m.group(1)} error(es), {m.group(2)} aviso(s). Códigos: {", ".join(codigos) or "ninguno"}.')
    if int(m.group(1)):
        print(salida[-4000:])
        raise SystemExit(1)


def cmd_snapshot(proyecto, at=None, capturas='snaps'):
    proyecto = Path(proyecto)
    meta = json.loads((proyecto / 'meta.json').read_text(encoding='utf-8'))
    momentos = [float(x) for x in at.split(',')] if at else meta.get('capturas') or []
    if not momentos:
        raise SystemExit('No hay momentos para capturar: pasar --at.')
    texto = ','.join(f'{t:.2f}' for t in momentos)
    r = run_hyperframes(proyecto, ['snapshot', '.', '--at', texto, '--no-end', '--describe', 'false',
                                   '--timeout', '15000', '-o', capturas])
    hojas = sorted((proyecto / capturas).glob('contact-sheet*.jpg'))
    if r.returncode != 0 or not hojas:
        print(((r.stdout or '') + (r.stderr or ''))[-3000:])
        raise SystemExit('El snapshot falló.')
    for hoja in hojas:
        print(f'Hoja de contacto: {hoja}')
    print(f'Momentos: {texto}')


def codifica_con_placa():
    """Whether HyperFrames encodes with --gpu: only where the editing engine's real test finds NVENC.

    NVENC is what this render was measured with. HyperFrames' GPU encoding on a
    Mac (VideoToolbox) was not tried, so there it encodes on the CPU, which is
    slower and gives the same picture.
    """
    try:
        return config.load_editor().config.encoder_de_video(gpu=True) == 'h264_nvenc'
    except (RuntimeError, OSError, subprocess.SubprocessError):
        return False


def render(proyecto, salida, forzar=False):
    proyecto, salida = Path(proyecto), Path(salida)
    if salida.exists() and not forzar:
        raise SystemExit(f'{salida} ya existe. No se pisa: elegir otro nombre o --forzar.')
    fps = json.loads((proyecto / 'meta.json').read_text(encoding='utf-8'))['fps']
    nombre = 'render-mg.mp4'
    log = proyecto / 'render.log'
    inicio = datetime.now()
    with open(log, 'w', encoding='utf-8') as h:
        h.write(f'# inicio {inicio.isoformat(timespec="seconds")}\n')
    placa = codifica_con_placa()
    print(f'Renderizando {proyecto.name} a {fps} fps {"con NVENC" if placa else "por CPU"}. Log: {log}', flush=True)
    r = run_hyperframes(proyecto, ['render', '.', '-q', 'high', *(['--gpu'] if placa else []), '--crf', '17',
                                   '-f', str(fps), '-w', '4', '-o', nombre], log=log)
    segundos = (datetime.now() - inicio).total_seconds()
    with open(log, 'a', encoding='utf-8') as h:
        h.write(f'\n# fin {datetime.now().isoformat(timespec="seconds")} codigo {r.returncode} segundos {segundos:.0f}\n')
    if r.returncode != 0:
        raise SystemExit(f'El render falló (código {r.returncode}) a los {segundos:.0f} s. Ver {log}.')
    salida.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(proyecto / nombre, salida)
    print(f'Listo en {segundos:.0f} s: {salida}')


def main():
    parser = argparse.ArgumentParser(description='Motion graphics de un reel vertical con HyperFrames.')
    sub = parser.add_subparsers(dest='comando', required=True)
    c = sub.add_parser('armar')
    for nombre in ('clip', 'palabras', 'plan', 'proyecto'):
        c.add_argument(nombre)
    c = sub.add_parser('lint')
    c.add_argument('proyecto')
    c = sub.add_parser('snapshot')
    c.add_argument('proyecto')
    c.add_argument('--at')
    c.add_argument('--capturas', default='snaps')
    c = sub.add_parser('render')
    c.add_argument('proyecto')
    c.add_argument('salida')
    c.add_argument('--forzar', action='store_true')
    args = parser.parse_args()
    if args.comando == 'armar':
        armar(args.clip, args.palabras, args.plan, args.proyecto)
    elif args.comando == 'lint':
        cmd_lint(args.proyecto)
    elif args.comando == 'snapshot':
        cmd_snapshot(args.proyecto, args.at, args.capturas)
    elif args.comando == 'render':
        render(args.proyecto, args.salida, args.forzar)


if __name__ == '__main__':
    main()
