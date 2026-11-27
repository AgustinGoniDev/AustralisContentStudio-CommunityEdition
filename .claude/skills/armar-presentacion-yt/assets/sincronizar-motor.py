#!/usr/bin/env python3
"""
Pega o actualiza el motor de un deck sin tocar sus slides: el CSS y el JS del
motor, el tema de la marca y el isotipo.

Por qué existe: el deck es la fuente. Se edita a mano, se le tocan textos, se
le acomodan slides. Regenerarlo entero desde una plantilla pisaría ese trabajo
sin avisar. Este script reemplaza solo cinco cosas:

  1. el bloque del tema, entre las marcas brand-theme del <head>, con
     studio_config.theme_head(): las tipografías y los colores de
     brand/brand.json como variables CSS (si el deck no tiene las marcas, las
     agrega antes del <style> del motor y saca el link fijo de Google Fonts);
  2. el CSS del motor, desde el comienzo del <style> del deck hasta el
     marcador de escenas (`/* ===== ESCENAS`);
  3. la línea `var ISOTIPO = "...";`, con el isotipo de brand.json como data
     URI, o vacía si no hay (el deck saca entonces la marca de agua y la firma
     de las ventanas);
  4. el contenido del último <script>, con motor.js;
  5. el idioma de <html lang>, con el `language` de config.json.

Todo lo demás (las slides, el CSS de las escenas, los símbolos) queda intacto.
Si el bloque de slides cambiara, aborta sin escribir.

Es también el último paso del armado: el deck se escribe con base.html, que
trae el lugar del motor vacío, y este script lo completa. Cuando cambia la
marca, `python tools/theme/theme.py apply <deck>` actualiza colores y
tipografías; este script además actualiza el isotipo y el motor.

Uso, desde la raíz del repositorio:
    python .claude/skills/armar-presentacion-yt/assets/sincronizar-motor.py \\
        workspace/videos/<AAAA-MM-DD>-<slug>/YT-<slug>.html

Si el deck ya tenía el motor, antes de escribir deja una copia
`YT-<slug>.bak-<AAAAMMDD-HHMMSS>.html` al lado.
"""

from __future__ import annotations

import re
import shutil
import sys
from datetime import datetime
from pathlib import Path

ASSETS = Path(__file__).resolve().parent


def _studio_config():
    for folder in ASSETS.parents:
        if (folder / '.studio-root').is_file():
            sys.path.insert(0, str(folder / 'tools'))
            import studio_config  # noqa: E402
            return studio_config
    raise SystemExit('No encontré la raíz del estudio (el archivo .studio-root) subiendo desde ' + str(ASSETS))


SC = _studio_config()

MARCA_ESCENAS = '/* ===== ESCENAS'
MOTOR_SENTINELA = 'MOTOR DEL DECK'
"""Una línea del encabezado de motor.css: si el deck ya la tiene, el motor ya estaba pegado."""
PATRON_ISOTIPO = re.compile(r'var ISOTIPO = "[^"]*";')
PATRON_FUENTES_FIJAS = re.compile(r'[ \t]*<link[^>]+fonts\.googleapis\.com[^>]*>[ \t]*\r?\n?')


def slides(texto: str) -> str:
    try:
        return texto[texto.index('<main'):texto.index('</main>')]
    except ValueError:
        raise SystemExit('El deck no tiene el bloque <main> ... </main> de las slides.') from None


def sincronizar(ruta: Path) -> str:
    deck = ruta.read_text(encoding='utf-8')
    antes = slides(deck)
    tenia_motor = MOTOR_SENTINELA in deck
    motor_css = (ASSETS / 'motor.css').read_text(encoding='utf-8')
    motor_js = (ASSETS / 'motor.js').read_text(encoding='utf-8')

    # 1. El tema.
    inicio, fin = deck.find(SC.THEME_START), deck.find(SC.THEME_END)
    if inicio >= 0 and fin > inicio:
        deck = deck[:inicio] + SC.theme_head() + deck[fin + len(SC.THEME_END):]
    else:
        deck = PATRON_FUENTES_FIJAS.sub('', deck)
        estilo = deck.find('<style>')
        if estilo < 0:
            raise SystemExit('El deck no tiene el <style> del motor.')
        deck = deck[:estilo] + SC.theme_head() + '\n  ' + deck[estilo:]
    fin_tema = deck.find(SC.THEME_END) + len(SC.THEME_END)

    # 2. El CSS del motor: el primer <style> sin atributos después del tema.
    try:
        ini = deck.index('<style>', fin_tema) + len('<style>')
        fin_css = deck.index(MARCA_ESCENAS, ini)
    except ValueError:
        raise SystemExit(f'No encontré el marcador "{MARCA_ESCENAS}" en el <style> del deck. Agregalo antes '
                         'del CSS propio del deck para que se sepa dónde termina el motor.') from None
    deck = deck[:ini] + '\n' + motor_css + '\n' + deck[fin_css:]

    # 3. El isotipo.
    imagen = SC.brand_image('isotype')
    uri = SC.image_data_uri(imagen) if imagen else ''
    deck, cambios = PATRON_ISOTIPO.subn(lambda _m: f'var ISOTIPO = "{uri}";', deck, count=1)
    if not cambios:
        print('Aviso: el deck no tiene la línea `var ISOTIPO = "...";` del molde: el isotipo no se tocó.')

    # 4. El JS del motor, en el último <script>.
    js_ini = deck.rindex('<script>') + len('<script>')
    js_fin = deck.rindex('</script>')
    deck = deck[:js_ini] + '\n' + motor_js + '\n' + deck[js_fin:]

    # 5. El idioma.
    deck = re.sub(r'<html lang="[^"]*"', f'<html lang="{SC.language()}"', deck, count=1)

    if slides(deck) != antes:
        raise SystemExit('ABORTADO: el bloque de slides cambió. No se escribió nada.')

    copia = None
    if tenia_motor:
        copia = ruta.with_name(f'{ruta.stem}.bak-{datetime.now():%Y%m%d-%H%M%S}{ruta.suffix}')
        shutil.copy2(ruta, copia)
    ruta.write_text(deck, encoding='utf-8', newline='\n')

    n = antes.count('<section class="slide')
    lineas = [f'motor, tema e isotipo sincronizados en {ruta.name}',
              f'{n} slides intactas' + (f' · copia en {copia.name}' if copia else ''),
              'isotipo: el de brand.json' if uri else
              'isotipo: brand.json no tiene; el deck sale sin marca de agua ni firma en las ventanas']
    return '\n'.join(lineas)


def main(argv: list[str]) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8')
    if len(argv) != 1:
        print('uso: python .claude/skills/armar-presentacion-yt/assets/sincronizar-motor.py <deck.html>',
              file=sys.stderr)
        return 1
    ruta = Path(argv[0])
    if not ruta.is_file():
        print(f'No existe el deck: {ruta}', file=sys.stderr)
        return 1
    try:
        print(sincronizar(ruta))
    except SC.ConfigError as error:
        print(str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
