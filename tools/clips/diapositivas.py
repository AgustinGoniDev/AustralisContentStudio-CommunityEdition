"""
El panel de arriba de un clip vertical, armado desde la presentacion HTML que se ve en el.

Cuando la pantalla grabada es la presentacion del video, recortarla de la
horizontal trae el recuadro de la camara encima y el texto chico. Esto, para un
momento del plan:

  1. renderiza cada diapositiva del deck a la medida del panel (1080 x el alto
     del panel), en una ventana CSS chica (`--css`, 560 por defecto) para que el
     texto, que el deck escala con clamp(), quede grande y nitido;
  2. mide que diapositiva muestra la horizontal en cada instante del clip,
     comparando cada cuadro con la diapositiva renderizada a 16:9, y ubica cada
     cambio al cuadro;
  3. captura la animacion de entrada de cada diapositiva cuadro por cuadro, con
     las animaciones del deck pausadas y avanzadas a mano;
  4. escribe `panel-deck-NN.mp4` (30 fps) en la carpeta del plan y deja en el
     momento `"encuadre": {"video", "desfase"}`, que pantalla.py lee.

Despues van pantalla.py y montar.py, como siempre. Necesita el par medido en
pantalla.json (la horizontal y su desfase) y Playwright con Chromium.

Uso:
    python diapositivas.py --plan <momentos.json> --momento N [--momento M] --deck <YT-x.html> [--css 560]
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pantalla  # noqa: E402

FPS = 30
MUESTRA_FPS = 10
ANIM_S = 1.2
W_CMP, H_CMP = 320, 180


def mascara():
    m = np.ones((H_CMP, W_CMP), bool)
    m[:int(H_CMP * 0.39), int(W_CMP * 0.735):] = False  # camera box, top right
    m[-8:, :] = False  # deck hint and counter
    return m


def correlacion(a, b, m):
    x = a[m] - a[m].mean()
    y = b[m] - b[m].mean()
    return float((x * y).sum() / (np.sqrt((x * x).sum() * (y * y).sum()) + 1e-6))


def cuadros_gris(video, desde, largo, fps, w, h):
    cmd = ['ffmpeg', '-v', 'error', '-ss', f'{desde:.3f}', '-t', f'{largo:.3f}', '-i', str(video),
           '-vf', f'fps={fps},scale={w}:{h}', '-pix_fmt', 'gray', '-f', 'rawvideo', '-']
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, h, w).astype(np.float32)


def render_deck(deck, salida, css_w, panel_alto):
    """Static final state of every slide at panel size, at 16:9 for matching, and each slide's entry animation."""
    from playwright.sync_api import sync_playwright

    dpr = 1080 / css_w
    css_h = int(np.ceil(panel_alto / dpr))
    url = Path(deck).resolve().as_uri()
    ocultar = '#hint,#counter{display:none!important}'
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={'width': 2560, 'height': 1440})
        pg.goto(url)
        pg.add_style_tag(content=ocultar)
        total = int(pg.inner_text('#tot'))
        for n in range(1, total + 1):
            pg.keyboard.press(str(n))
            pg.wait_for_timeout(3000)
            pg.screenshot(path=str(salida / f'ancho-{n}.png'))
        pg.close()
        pg = b.new_page(viewport={'width': css_w, 'height': css_h}, device_scale_factor=dpr)
        pg.goto(url)
        pg.add_style_tag(content=ocultar)
        for n in range(1, total + 1):
            pg.keyboard.press(str(n))
            pg.wait_for_timeout(3000)
            pg.screenshot(path=str(salida / f'panel-{n}.png'))
        pg.close()
        # Entry animation of slide n coming from n-1, frame by frame, with every animation paused and stepped.
        for n in range(2, total + 1):
            pg = b.new_page(viewport={'width': css_w, 'height': css_h}, device_scale_factor=dpr)
            pg.goto(url)
            pg.add_style_tag(content=ocultar)
            pg.keyboard.press(str(n - 1))
            pg.wait_for_timeout(3000)
            pg.evaluate('() => { window.setTimeout = () => 0; }')
            pg.keyboard.press(str(n))
            pg.evaluate('() => { window.__anims = document.getAnimations(); window.__anims.forEach(a => a.pause()); }')
            carpeta = salida / f'anim-{n}'
            carpeta.mkdir(exist_ok=True)
            for k in range(int(ANIM_S * FPS)):
                ms = k * 1000 / FPS
                pg.evaluate(f'() => window.__anims.forEach(a => {{ a.currentTime = {ms}; }})')
                pg.screenshot(path=str(carpeta / f'{k:03d}.png'))
            pg.close()
        b.close()
    return total


def recortar_panel(png, panel_alto):
    img = cv2.imread(str(png))
    if img.shape[1] != 1080:
        img = cv2.resize(img, (1080, round(img.shape[0] * 1080 / img.shape[1])), interpolation=cv2.INTER_AREA)
    img = img[:panel_alto]
    if img.shape[0] < panel_alto:
        img = cv2.copyMakeBorder(img, 0, panel_alto - img.shape[0], 0, 0, cv2.BORDER_REPLICATE)
    cv2.imwrite(str(png), img)


def linea_de_tiempo(horizontal, desfase, v0, v1, refs):
    """[(vertical_second, slide)] at MUESTRA_FPS, smoothed, and the change instants refined at 30 fps."""
    m = mascara()
    cuadros = cuadros_gris(horizontal, v0 + desfase, v1 - v0, MUESTRA_FPS, W_CMP, H_CMP)
    crudo = []
    for f in cuadros:
        puntajes = {n: correlacion(f, r, m) for n, r in refs.items()}
        crudo.append(max(puntajes, key=puntajes.get))
    # Mode filter over 5 samples: a frame in the middle of a transition matches nothing well.
    suave = []
    for i in range(len(crudo)):
        ventana = crudo[max(0, i - 2):i + 3]
        suave.append(max(set(ventana), key=ventana.count))
    tramos = []
    for i, n in enumerate(suave):
        t = v0 + i / MUESTRA_FPS
        if tramos and tramos[-1][1] == n:
            continue
        tramos.append([t, n])
    # Refine each change: the first 30 fps frame that differs from the previous one, near the coarse instant.
    for k in range(1, len(tramos)):
        t = tramos[k][0]
        cerca = cuadros_gris(horizontal, t - 0.6 + desfase, 1.0, FPS, W_CMP, H_CMP)
        dif = [float(np.abs(cerca[i] - cerca[i - 1])[m].mean()) for i in range(1, len(cerca))]
        umbral = max(1.5, 0.2 * max(dif)) if dif else 0
        primero = next((i for i, d in enumerate(dif) if d > umbral), None)
        if primero is not None:
            tramos[k][0] = t - 0.6 + (primero + 1) / FPS
    return tramos


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--plan', required=True)
    ap.add_argument('--momento', type=int, action='append', required=True)
    ap.add_argument('--deck', required=True)
    ap.add_argument('--css', type=int, default=560)
    args = ap.parse_args()

    plan_ruta = Path(args.plan)
    plan = json.loads(plan_ruta.read_text(encoding='utf-8'))
    carpeta = plan_ruta.parent
    datos = json.loads((carpeta / 'pantalla.json').read_text(encoding='utf-8'))
    par = datos['par']
    panel_alto = par['panel_alto']
    trabajo = carpeta / 'deck'
    trabajo.mkdir(exist_ok=True)
    total = render_deck(args.deck, trabajo, args.css, panel_alto)
    for png in trabajo.glob('panel-*.png'):
        recortar_panel(png, panel_alto)
    for png in trabajo.glob('anim-*/*.png'):
        recortar_panel(png, panel_alto)
    refs = {}
    for n in range(1, total + 1):
        g = cv2.imread(str(trabajo / f'ancho-{n}.png'), cv2.IMREAD_GRAYSCALE)
        refs[n] = cv2.resize(g, (W_CMP, H_CMP), interpolation=cv2.INTER_AREA).astype(np.float32)

    for numero in args.momento:
        momento = plan['momentos'][numero - 1]
        rangos = pantalla.rangos_del_momento(momento)
        v0 = max(0.0, min(a for a, _ in rangos) - 1.0)
        v1 = max(b for _, b in rangos) + 1.5
        tramos = linea_de_tiempo(par['horizontal'], par['desfase'], v0, v1, refs)
        print(f'[{numero}] ' + ' | '.join(f'{t:.2f}s diapositiva {n}' for t, n in tramos), file=sys.stderr)
        # Concat list: static slide until the next change, then that slide's entry animation.
        lista = []
        for k, (t, n) in enumerate(tramos):
            fin = tramos[k + 1][0] if k + 1 < len(tramos) else v1
            inicio = t
            anim = trabajo / f'anim-{n}'
            if k > 0 and anim.is_dir():
                cuadros = sorted(anim.glob('*.png'))[:max(0, int((fin - t) * FPS))]
                for c in cuadros:
                    lista.append((c, 1 / FPS))
                inicio = t + len(cuadros) / FPS
            if fin > inicio:
                lista.append((trabajo / f'panel-{n}.png', fin - inicio))
        txt = trabajo / f'lista-{numero:02d}.txt'
        with txt.open('w', encoding='utf-8') as f:
            for ruta, dur in lista:
                f.write(f"file '{ruta.resolve().as_posix()}'\nduration {dur:.6f}\n")
            f.write(f"file '{lista[-1][0].resolve().as_posix()}'\n")
        salida = carpeta / f'panel-deck-{numero:02d}.mp4'
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', str(txt),
                        '-vf', f'fps={FPS},pad=1080:{panel_alto + panel_alto % 2}:0:0,format=yuv420p', '-color_range', 'tv', '-t', f'{v1 - v0:.3f}',
                        '-c:v', 'libx264', '-crf', '14', '-preset', 'medium', str(salida)], check=True)
        momento['encuadre'] = {'video': salida.name, 'desfase': round(-v0, 4)}
        print(f'[{numero}] {salida.name}: {v1 - v0:.2f} s, desfase {-v0:.3f}', file=sys.stderr)
    plan_ruta.write_text(json.dumps(plan, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return 0


if __name__ == '__main__':
    sys.exit(main())
