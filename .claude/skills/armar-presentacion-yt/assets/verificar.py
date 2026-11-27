"""Chequeo automatico de un deck antes de darlo por terminado.

Corre el deck en cuatro formas de ventana y falla si encuentra:

  1. DESBORDE     algo no entra o se sale de la ventana
  2. DESCENTRADO  el bloque de contenido no esta centrado en la slide
  3. PADDING      un contenedor que centra tiene padding asimetrico
  4. PANELES      en una slide partida los dos lados no arrancan igual

Los chequeos 2, 3 y 4 existen porque el verificador anterior solo miraba
desborde: daba verde 4/4 mientras la slide estaba visiblemente descentrada y
pegada a un costado. Una luz verde que no mira lo que el ojo mira es peor que no
tener verificador.

Es opcional: el deck se entrega sin correrlo. Conviene en un deck grande, con
CSS propio arriesgado o antes de una grabacion importante.

Uso, desde la raiz del repositorio:

    python .claude/skills/armar-presentacion-yt/assets/verificar.py \
        <ruta-al-deck.html> <carpeta-de-salida>

Necesita Playwright para Python con su Chromium, el mismo que dibuja los
subtitulos (viene con las dependencias del estudio):

    python -m playwright install chromium

Abre el deck con las tipografias del tema: las de Google Fonts piden red.
Sale con codigo 1 si hay fallas, para poder encadenarlo.
"""

import sys
from pathlib import Path

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, 'reconfigure'):
        _stream.reconfigure(encoding='utf-8')

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    print('Falta Playwright, que es lo que abre el navegador para mirar el deck.', file=sys.stderr)
    print('Se instala con las dependencias del estudio (uv sync, o pip install -e .) y '
          'python -m playwright install chromium', file=sys.stderr)
    print('Es opcional: sin el se puede armar la presentacion, pero no verificarla.',
          file=sys.stderr)
    sys.exit(1)

VISTAS = [
    {'id': 'horizontal', 'w': 1920, 'h': 1080, 'nota': 'escena horizontal'},
    {'id': '16-10', 'w': 1920, 'h': 1200, 'nota': 'monitor 16:10'},
    {'id': 'vertical', 'w': 1080, 'h': 1920, 'nota': 'escena vertical de OBS, ventana completa'},
    {'id': 'vert-media', 'w': 1080, 'h': 1000,
     'nota': 'ventana vertical recortada (presentacion arriba)'},
]

# Lo que sangra a proposito y no cuenta para el centrado.
DECORATIVO = '.marca-agua, .marca-logo, .slide-num-bg, .atmos, .grid-tex'

# Corre dentro de la pagina, sobre la slide activa. Devuelve la lista de problemas.
CHEQUEO = r"""
(DECO) => {
  const problemas = [];
  const s = document.querySelector('.slide.active');
  const vw = window.innerWidth, vh = window.innerHeight;

  // caja que envuelve al contenido real (sin decoracion que sangra)
  function cajaDe(cont) {
    let x1 = Infinity, y1 = Infinity, x2 = -Infinity, y2 = -Infinity, n = 0;
    cont.querySelectorAll('*').forEach(function (el) {
      if (el.closest(DECO)) return;
      if (!el.textContent.trim() && !el.matches('svg, img, .rule, .filo, .ui-ventana, .ui-chat')) return;
      const b = el.getBoundingClientRect();
      if (b.width < 2 || b.height < 2) return;
      if (getComputedStyle(el).opacity === '0') return;
      x1 = Math.min(x1, b.left); y1 = Math.min(y1, b.top);
      x2 = Math.max(x2, b.right); y2 = Math.max(y2, b.bottom); n++;
    });
    return n ? { x1: x1, y1: y1, x2: x2, y2: y2 } : null;
  }

  function chequearCentro(cont, etiqueta, saltearVertical) {
    const r = cont.getBoundingClientRect();
    const c = cajaDe(cont);
    if (!c) return;
    // 1. DESBORDE
    const desb = Math.max(0, cont.scrollHeight - cont.clientHeight);
    if (desb > 2) problemas.push(etiqueta + ': DESBORDE vertical de ' + desb + 'px');
    if (c.x2 > vw + 1 || c.x1 < -1 || c.y2 > vh + 1 || c.y1 < -1)
      problemas.push(etiqueta + ': contenido fuera de la ventana');

    // 2. DESCENTRADO: centro del contenido contra centro del contenedor
    const cx = (c.x1 + c.x2) / 2, cy = (c.y1 + c.y2) / 2;
    const ex = (r.left + r.right) / 2, ey = (r.top + r.bottom) / 2;
    const tolX = r.width * 0.025, tolY = r.height * 0.025;
    if (Math.abs(cx - ex) > tolX)
      problemas.push(etiqueta + ': DESCENTRADO horizontal ' + Math.round(cx - ex) + 'px (tolerancia ' + Math.round(tolX) + ')');
    // En paneles lado a lado el criterio es alinear arriba, no centrar:
    // ese chequeo lo hace el punto 4.
    if (!saltearVertical && Math.abs(cy - ey) > tolY)
      problemas.push(etiqueta + ': DESCENTRADO vertical ' + Math.round(cy - ey) + 'px (tolerancia ' + Math.round(tolY) + ')');

    // 3. PADDING asimetrico en algo que dice centrar
    const cs = getComputedStyle(cont);
    if (cs.justifyContent === 'center') {
      const pt = parseFloat(cs.paddingTop), pb = parseFloat(cs.paddingBottom);
      if (Math.abs(pt - pb) > Math.max(6, (pt + pb) * 0.12))
        problemas.push(etiqueta + ': padding vertical ASIMETRICO (' + Math.round(pt) + ' arriba / ' + Math.round(pb) + ' abajo)');
    }
    const pl = parseFloat(cs.paddingLeft), pr = parseFloat(cs.paddingRight);
    if (Math.abs(pl - pr) > Math.max(6, (pl + pr) * 0.12))
      problemas.push(etiqueta + ': padding horizontal ASIMETRICO (' + Math.round(pl) + ' izq / ' + Math.round(pr) + ' der)');
  }

  const split = s.querySelector('.surface-split');
  if (split) {
    const panes = split.querySelectorAll('.pane-cream, .pane-dark');
    const apilado = getComputedStyle(split).gridTemplateColumns.split(' ').length === 1;
    panes.forEach(function (pane, k) { chequearCentro(pane, 'panel ' + (k + 1), !apilado); });

    // 4. PANELES: mismo arranque y mismo ancho de columna
    if (panes.length === 2) {
      const a = cajaDe(panes[0]), b = cajaDe(panes[1]);
      if (a && b) {
        if (!apilado && Math.abs(a.y1 - b.y1) > 4)
          problemas.push('paneles: arrancan a distinta altura (' + Math.round(Math.abs(a.y1 - b.y1)) + 'px de diferencia)');
        const wa = a.x2 - a.x1, wb = b.x2 - b.x1;
        if (Math.abs(wa - wb) > Math.max(12, wa * 0.2))
          problemas.push('paneles: columnas de ancho muy distinto (' + Math.round(wa) + ' vs ' + Math.round(wb) + ')');
      }
    }
  } else {
    const inner = s.querySelector('.slide-inner');
    if (inner) chequearCentro(inner, 'slide-inner');
  }
  return problemas;
}
"""


def main() -> int:
    if len(sys.argv) < 3:
        print('uso: python verificar.py <deck.html> <carpeta-salida>', file=sys.stderr)
        return 1

    deck = Path(sys.argv[1]).resolve()
    salida = Path(sys.argv[2]).resolve()
    if not deck.is_file():
        print('No existe el deck: {}'.format(deck), file=sys.stderr)
        return 1
    salida.mkdir(parents=True, exist_ok=True)

    fallas = 0
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for v in VISTAS:
            page = browser.new_page(viewport={'width': v['w'], 'height': v['h']},
                                    device_scale_factor=1)
            page.goto(deck.as_uri(), wait_until='networkidle')
            page.wait_for_timeout(1500)

            total = page.evaluate("() => document.querySelectorAll('.slide').length")
            malas = []

            for i in range(total):
                if i > 0:
                    page.keyboard.press('ArrowRight')
                # Lo que tarda la transicion de una slide a la siguiente.
                page.wait_for_timeout(4300)
                page.screenshot(path=str(salida / '{}-{:02d}.png'.format(v['id'], i + 1)))

                problemas = page.evaluate(CHEQUEO, DECORATIVO)
                if problemas:
                    malas.append('  slide {}:\n    {}'.format(i + 1, '\n    '.join(problemas)))
                    fallas += len(problemas)

            print('[{}] {}x{} - {}'.format(v['id'], v['w'], v['h'], v['nota']))
            print('\n'.join(malas) if malas else '  ok')
            page.close()
        browser.close()

    if fallas:
        print('\n{} fallas. Corregir y volver a correr.'.format(fallas))
    else:
        print('\nSin fallas. Igual hay que mirar los PNG: el chequeo no ve jerarquia ni gusto.')
    return 1 if fallas else 0


if __name__ == '__main__':
    sys.exit(main())
