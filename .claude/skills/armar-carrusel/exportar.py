#!/usr/bin/env python3
"""
Exporta cada lámina de un carrusel HTML a PNG de 1080x1350 a escala 2
(2160x2700, 4:5), lista para subir a Instagram a mano.

Antes de exportar le aplica la marca de brand/brand.json, por
tools/studio_config.py, la única fuente de la marca:

- el tema (las tipografías y los colores como variables CSS), entre las marcas
  brand-theme del <head>;
- el isotipo, como data URI, en <img id="isotipo"> (sin isotipo, las láminas
  salen sin él);
- el nombre de la marca (`name`) en cada <span class="firma-nombre">;
- el idioma de config.json en <html lang>.

El HTML queda escrito con la marca aplicada. Otra corrida la vuelve a aplicar,
así un cambio de brand.json llega a un carrusel ya hecho.

Uso, desde la raíz del repositorio:
    python .claude/skills/armar-carrusel/exportar.py <carrusel.html> [--format plain|json]

Las PNG se escriben al lado del HTML como 01.png, 02.png, ...

Códigos de salida: 0 exportado; 1 error de uso o de render, una medida
incorrecta o un desborde; 2 quedaron marcadores sin completar o datos sin
confirmar y no se generó nada; 3 falta Playwright o su Chromium.
"""

from __future__ import annotations

import argparse
import html as html_lib
import json
import re
import struct
import sys
from pathlib import Path

DIR_SKILL = Path(__file__).resolve().parent


def _studio_config():
    for folder in DIR_SKILL.parents:
        if (folder / '.studio-root').is_file():
            sys.path.insert(0, str(folder / 'tools'))
            import studio_config  # noqa: E402
            return studio_config
    raise SystemExit('No encontré la raíz del estudio (el archivo .studio-root) subiendo desde ' + str(DIR_SKILL))


SC = _studio_config()

SALIDA_OK = 0
SALIDA_ERROR = 1
SALIDA_PLACEHOLDERS = 2
SALIDA_SIN_MOTOR = 3

ANCHO = 1080
ALTO = 1350
ESCALA = 2
LAMINAS_ESPERADAS = 9
PATRON_PNG_PREVIO = re.compile(r'^\d{2}\.png$')
PATRON_PENDIENTE = re.compile(r'\[PENDIENTE DE CONFIRMAR[^\]]{0,300}\]')
PATRON_PLACEHOLDER = re.compile(r'\{\{[^{}]{1,80}\}\}')
PATRON_ISOTIPO = re.compile(r'(<img id="isotipo" src=")[^"]*(")')
PATRON_FIRMA = re.compile(r'(<span class="firma-nombre">)[^<]*(</span>)')
INSTALAR = ('instalá las dependencias del estudio (uv sync, o pip install -e .) y después '
            'python -m playwright install chromium')
ESPERA_RED_MS = 15000
ESPERA_ASIENTO_MS = 250


class ErrorDeUso(Exception):
    """Algo del archivo o de la línea de comandos no se puede usar. Código 1."""


class FaltaMotor(Exception):
    """Falta Playwright o su Chromium. Código 3."""


# Una lámina desborda si su contenido pide más lugar del que tiene. .cuerpo es
# flex:1 y crece con lo que lleva adentro, así que el texto de más no se sale de
# .cuerpo: es .cuerpo el que se sale de la lámina, y el overflow hidden de
# .lamina lo corta sin aviso. Por eso todo se mide contra la caja de la LÁMINA
# (1080x1350): cada línea de texto de la lámina (incluidos .seguir y el
# encabezado) con sus rectángulos reales, y la caja de cada elemento de .cuerpo
# (miniatura, palabra, fichas, íconos). Además se avisa cuando el texto de
# .cuerpo pisa el encabezado, el "Deslizá/Seguí" o el margen inferior. La marca
# de agua (.agua) desborda a propósito y no se mide.
JS_DESBORDES = """
() => Array.from(document.querySelectorAll('.lamina')).map((lamina, i) => {
  const problemas = new Set();
  const L = lamina.getBoundingClientRect();
  const nombre = (el) => (el.getAttribute('class') || el.tagName.toLowerCase()).split(' ')[0];
  const fuera = (r) => {
    const lados = [];
    if (r.top < L.top - 1) lados.push('arriba');
    if (r.bottom > L.bottom + 1) lados.push('abajo');
    if (r.left < L.left - 1) lados.push('izquierda');
    if (r.right > L.right + 1) lados.push('derecha');
    return lados;
  };
  const pisa = (a, b) => a.left < b.right - 1 && a.right > b.left + 1 && a.top < b.bottom - 1 && a.bottom > b.top + 1;

  const lineas = [];
  const recorrido = document.createTreeWalker(lamina, NodeFilter.SHOW_TEXT);
  for (let nodo = recorrido.nextNode(); nodo; nodo = recorrido.nextNode()) {
    if (!nodo.textContent.trim()) continue;
    const el = nodo.parentElement;
    if (!el || el.closest('.agua')) continue;
    const rango = document.createRange();
    rango.selectNodeContents(nodo);
    Array.from(rango.getClientRects()).forEach((r) => {
      if (r.width > 0 && r.height > 0) lineas.push({ el: el, r: r });
    });
  }
  lineas.forEach(({ el, r }) => {
    const lados = fuera(r);
    if (lados.length) problemas.add('texto cortado (' + lados.join(', ') + '): ' + nombre(el));
  });

  const cuerpo = lamina.querySelector('.cuerpo');
  if (cuerpo) {
    cuerpo.querySelectorAll('*').forEach((el) => {
      const r = el.getBoundingClientRect();
      if (!r.width || !r.height) return;
      const lados = fuera(r);
      if (lados.length) problemas.add('se sale de la lamina (' + lados.join(', ') + '): ' + nombre(el));
    });
    const cabeza = lamina.querySelector('.cabeza');
    const seguir = lamina.querySelector('.seguir');
    const tope = cabeza ? cabeza.getBoundingClientRect().bottom : L.top;
    // El padding inferior de .cuerpo es el margen de seguridad del pie: si el
    // texto entra ahí, la lámina no alcanza aunque todavía no se corte.
    const piso = L.bottom - parseFloat(getComputedStyle(cuerpo).paddingBottom);
    lineas.filter(({ el }) => cuerpo.contains(el)).forEach(({ el, r }) => {
      if (r.top < tope - 1) problemas.add('tapa el encabezado: ' + nombre(el));
      if (r.bottom > piso + 1) problemas.add('invade el margen inferior: ' + nombre(el));
      if (seguir && pisa(r, seguir.getBoundingClientRect())) problemas.add('pisa el aviso de swipe: ' + nombre(el));
    });
  }
  return { lamina: i + 1, problemas: Array.from(problemas) };
}).filter((x) => x.problemas.length)
"""


def medida_png(ruta: Path) -> tuple[int, int]:
    """Ancho y alto de una PNG, leídos de su cabecera IHDR."""
    with open(ruta, 'rb') as archivo:
        cabecera = archivo.read(24)
    return struct.unpack('>II', cabecera[16:24])


def aplicar_marca(html: str) -> tuple[str, bool, bool]:
    """El HTML con la marca de brand.json aplicada, y si llevó isotipo y nombre."""
    inicio, fin = html.find(SC.THEME_START), html.find(SC.THEME_END)
    if inicio < 0 or fin < inicio:
        raise ErrorDeUso('el HTML no tiene las marcas del tema (brand-theme:start y brand-theme:end): '
                         'copiá de nuevo plantilla.html')
    html = html[:inicio] + SC.theme_head() + html[fin + len(SC.THEME_END):]

    imagen = SC.brand_image('isotype')
    uri = SC.image_data_uri(imagen) if imagen else ''
    html = PATRON_ISOTIPO.sub(lambda m: m.group(1) + uri + m.group(2), html)

    nombre = str(SC.brand().get('name') or '').strip()
    html = PATRON_FIRMA.sub(lambda m: m.group(1) + html_lib.escape(nombre, quote=False) + m.group(2), html)

    html = re.sub(r'<html lang="[^"]*"', f'<html lang="{SC.language()}"', html, count=1)
    return html, bool(uri), bool(nombre)


def sin_repetir(encontrados: list[str]) -> list[str]:
    vistos: list[str] = []
    for item in encontrados:
        if item not in vistos:
            vistos.append(item)
    return vistos


def importar_playwright():
    try:
        from playwright.sync_api import sync_playwright, Error as ErrorPlaywright
        from playwright.sync_api import TimeoutError as TimeoutPlaywright
    except ImportError as error:
        raise FaltaMotor(f'falta Playwright: {INSTALAR}') from error
    return sync_playwright, ErrorPlaywright, TimeoutPlaywright


def exportar(html_path: Path) -> tuple[int, dict]:
    if not html_path.is_file():
        raise ErrorDeUso(f'no existe el archivo: {html_path}')
    try:
        html = html_path.read_text(encoding='utf-8')
    except UnicodeDecodeError as error:
        raise ErrorDeUso(f'el HTML no está en UTF-8 ({error.reason})') from error

    html, hay_isotipo, hay_nombre = aplicar_marca(html)
    faltan = sin_repetir(PATRON_PLACEHOLDER.findall(html))
    pendientes = sin_repetir(PATRON_PENDIENTE.findall(html))
    if faltan or pendientes:
        return SALIDA_PLACEHOLDERS, {'estado': 'placeholders', 'placeholders': faltan, 'pendientes': pendientes}
    html_path.write_text(html, encoding='utf-8', newline='\n')

    carpeta = html_path.parent
    for previa in carpeta.iterdir():
        if PATRON_PNG_PREVIO.match(previa.name):
            previa.unlink()

    sync_playwright, error_playwright, timeout_playwright = importar_playwright()
    pngs: list[Path] = []
    avisos: list[str] = []
    with sync_playwright() as pw:
        try:
            navegador = pw.chromium.launch()
        except error_playwright as error:
            if 'Executable doesn' in str(error) or 'playwright install' in str(error):
                raise FaltaMotor(f'falta el Chromium de Playwright: {INSTALAR}') from error
            raise
        try:
            pagina = navegador.new_page(viewport={'width': ANCHO, 'height': ALTO}, device_scale_factor=ESCALA)
            try:
                pagina.goto(html_path.resolve().as_uri(), wait_until='networkidle', timeout=ESPERA_RED_MS)
            except timeout_playwright:
                avisos.append('la red no terminó de cargar a tiempo: revisá las tipografías en las PNG')
            pagina.evaluate('document.fonts.ready.then(() => true)')
            pagina.wait_for_timeout(ESPERA_ASIENTO_MS)
            desbordes = pagina.evaluate(JS_DESBORDES)
            laminas = pagina.query_selector_all('.lamina')
            if not laminas:
                raise ErrorDeUso('el HTML no tiene ninguna .lamina')
            for numero, lamina in enumerate(laminas, 1):
                destino = carpeta / f'{numero:02d}.png'
                lamina.screenshot(path=str(destino))
                pngs.append(destino)
        finally:
            navegador.close()

    esperada = (ANCHO * ESCALA, ALTO * ESCALA)
    medidas_malas = [f'{p.name}: {medida_png(p)[0]}x{medida_png(p)[1]}' for p in pngs if medida_png(p) != esperada]
    if len(pngs) != LAMINAS_ESPERADAS:
        avisos.append(f'el carrusel tiene {len(pngs)} láminas; el molde pide {LAMINAS_ESPERADAS}')
    if not hay_isotipo:
        avisos.append('brand/brand.json no tiene isotipo: las láminas salen sin él')
    if not hay_nombre:
        avisos.append('brand/brand.json no tiene name: la firma de las láminas va sin nombre (se completa con /arranque)')
    return SALIDA_OK, {
        'estado': 'ok',
        'html': str(html_path),
        'pngs': [str(p) for p in pngs],
        'medida': f'{esperada[0]}x{esperada[1]}',
        'medidas_incorrectas': medidas_malas,
        'desbordes': desbordes,
        'avisos': avisos,
    }


def imprimir(formato: str, resultado: dict) -> None:
    if formato == 'json':
        print(json.dumps(resultado, ensure_ascii=False, indent=2))
        return
    estado = resultado.get('estado')
    if estado == 'ok':
        print(f'{len(resultado["pngs"])} PNG de {resultado["medida"]} en {Path(resultado["html"]).parent}')
        for linea in resultado['medidas_incorrectas']:
            print(f'Medida incorrecta: {linea}')
        for desborde in resultado['desbordes']:
            print(f'Lámina {desborde["lamina"]}: ' + '; '.join(desborde['problemas']))
        for aviso in resultado['avisos']:
            print(f'Aviso: {aviso}')
    elif estado == 'placeholders':
        print('No se exportó nada: quedan marcadores sin completar o datos sin confirmar.')
        for marcador in resultado['placeholders'] + resultado['pendientes']:
            print(f'  {marcador}')
    else:
        print(f'Error: {resultado.get("error")}')


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser(description='Exporta las láminas de un carrusel a PNG.')
    parser.add_argument('html', type=Path, help='El carrusel.html ya completado')
    parser.add_argument('--format', choices=('plain', 'json'), default='plain')
    args = parser.parse_args(argv)
    try:
        codigo, resultado = exportar(args.html)
    except FaltaMotor as error:
        codigo, resultado = SALIDA_SIN_MOTOR, {'estado': 'sin_motor', 'error': str(error)}
    except (ErrorDeUso, SC.ConfigError) as error:
        codigo, resultado = SALIDA_ERROR, {'estado': 'error', 'error': str(error)}
    imprimir(args.format, resultado)
    if codigo == SALIDA_OK and (resultado['medidas_incorrectas'] or resultado['desbordes']):
        return SALIDA_ERROR
    return codigo


if __name__ == '__main__':
    sys.exit(main())
