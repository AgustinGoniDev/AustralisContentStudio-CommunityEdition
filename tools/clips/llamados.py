#!/usr/bin/env python3
"""
El catalogo de palabras del llamado y la caja que lo pide al final de un clip.

Un clip cierra pidiendo comentar una palabra. A quien la comenta, en cualquier
post, le contesta un workflow de GoHighLevel que escucha esa palabra: uno por
palabra, nunca uno por video. La palabra es fija para su workflow; la frase que
invita a comentarla puede cambiar por clip.

Las palabras viven en un solo archivo, `llamados.json`, al lado de este
(un solo motor por tarea). Lo leen `montar.py`, que quema la caja, y el panel,
que la ofrece en sus formularios y arma el pie con la frase. Cada entrada dice
la `palabra`, la `frase` por defecto (lo que muestra la caja y la primera linea
del pie), que `recibe` quien la comenta y una nota sobre su workflow. Las
palabras por defecto van por tipo de pieza: `clips` y `sueltos`.

En `momentos.json`, cada momento dice `llamado: "<PALABRA>"` o `llamado: false`
(sin llamado) y, si quiere, su propia `frase`, que tiene que nombrar la palabra.
Sin `llamado`, el clip toma la palabra por defecto de los clips.

La caja es una tarjeta de vidrio con el lenguaje de las tarjetas de los clips
(`.tj` de motion/mg_reel.py, con los colores de brand/brand.json): flota sobre la
pantalla compartida, no tapa la camara ni el subtitulo, y resalta la palabra.
Se dibuja aca como un PNG con transparencia; `montar.py` la superpone.

Uso:
    python llamados.py                     # lista el catalogo y lo valida
    python llamados.py --caja YOUTUBE --salida caja.png [--frase "..."]
"""

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, 'reconfigure'):
        _stream.reconfigure(encoding='utf-8')

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))
import studio_config  # noqa: E402  brand/: el catalogo de llamados y los colores de la marca

LLAMADOS_JSON = studio_config.CALLOUTS_FILE
_NOMBRE_TIPOGRAFIA, TIPOGRAFIA = studio_config.display_font()  # fonts.display_file de brand/brand.json

# Mayusculas y nada mas, de 2 a 12: es lo que se escribe en el comentario. El
# disparador de GoHighLevel compara el comentario entero («Exact Match»), y en
# mayusculas la palabra se lee como lo que hay que escribir.
FORMA_PALABRA = re.compile(r'[A-ZÁÉÍÓÚÑÜ]{2,12}')

# Lo que entra en la caja en tres lineas a la letra mas chica, y en la primera
# linea del pie sin pasar el «ver mas» de Instagram.
LARGO_FRASE = 90

TIPOS = ('clips', 'sueltos')

# La version del dibujo de la caja. Entra en la huella de cada clip que la
# lleva: se sube cuando un cambio de este archivo cambia la caja que sale de la
# misma frase, para que el montaje siguiente rehaga esos clips.
VERSION_CAJA = 1

# La caja: el ancho de las tarjetas de los clips (.ov2 de mg_reel.py, de 70 a
# 1010) y su relleno, borde y radio (.tj). A la izquierda, el cuadro del icono
# como el de la tarjeta, mas chico; a la derecha, la frase en dos tiempos: hasta
# la palabra, grande y blanca (la orden y lo que hay que escribir), y el resto,
# mas chico y en el blanco suave de las tarjetas (lo que se recibe).
CAJA_ANCHO = 940
CAJA_X = 70
RADIO = 32
RELLENO_X = 34
RELLENO_Y = 30
CUADRO = 112
RADIO_CUADRO = 28
ESPACIO = 28
# La letra de la cabeza baja de a dos hasta que cabeza y resto entran en dos
# lineas cada uno; el resto va a RESTO de la cabeza.
LETRA_MAXIMA = 64
LETRA_MINIMA = 44
RESTO = 0.72
INTERLINEA = 1.14
LINEAS_CABEZA = 2
LINEAS_RESTO = 2
SEPARACION = 10
# El blanco suave de las tarjetas sobre video (colors.overlay_text_soft de brand/brand.json).
TEXTO_SUAVE = studio_config.rgb('overlay_text_soft')
COLORES_DE_PARTIDA = {'deep': (0x0C, 0x16, 0x18), 'accent': (0x00, 0xC4, 0xA0), 'text': (0xFF, 0xFF, 0xFF),
                      'suave': (0xC9, 0xD2, 0xE0)}
"""Los colores de la caja con el tema de partida de brand/brand.json."""
# La palabra va en una pastilla del color de acento con la letra del fondo: es
# lo que hay que escribir, y se lee de un vistazo.
PASTILLA_X = 14
PASTILLA_Y = 6
# Lo que la sombra y el brillo necesitan alrededor de la caja dentro del PNG.
MARGEN = 110
# Cuanto sube la caja al entrar y cuanto tarda (ver montar.filtro).
SUBE = 26
ENTRADA = 0.35


class LlamadoInvalido(ValueError):
    """El catalogo o el llamado de un momento no sirven: el mensaje dice como arreglarlo."""


def _texto(valor):
    return valor.strip() if isinstance(valor, str) else ''


def nombra_palabra(frase, palabra):
    """Si la frase dice la palabra entera, con las mismas mayusculas."""
    return re.search(rf'(?<![\w]){re.escape(palabra)}(?![\w])', frase) is not None


def frase_valida(frase, palabra, origen):
    """La frase limpia, o LlamadoInvalido: tiene que nombrar la palabra y entrar en la caja."""
    limpia = ' '.join(_texto(frase).split())
    if not limpia:
        raise LlamadoInvalido(f'{origen}: la frase esta vacia.')
    if len(limpia) > LARGO_FRASE:
        raise LlamadoInvalido(f'{origen}: la frase tiene {len(limpia)} caracteres y entran {LARGO_FRASE}.')
    if not nombra_palabra(limpia, palabra):
        raise LlamadoInvalido(f'{origen}: la frase «{limpia}» no nombra {palabra} tal cual, en mayusculas.')
    if any(c in limpia for c in '"“”«»\''):
        raise LlamadoInvalido(f'{origen}: la frase va sin comillas, para que nadie las copie en el comentario.')
    return limpia


def leer(ruta=LLAMADOS_JSON):
    """El catalogo: {'por_defecto': {tipo: palabra}, 'llamados': {palabra: entrada}, 'orden': [palabras]}.

    Levanta LlamadoInvalido con lo que hay que corregir del archivo. Se lee al
    montar y no al importar este modulo. Sin el archivo, o con la lista
    `llamados` vacia, el catalogo queda vacio y ningun clip lleva llamado.
    """
    ruta = Path(ruta)
    vacio = {'por_defecto': {}, 'llamados': {}, 'orden': []}
    try:
        datos = json.loads(ruta.read_text(encoding='utf-8'))
    except FileNotFoundError:
        return vacio
    except (OSError, ValueError) as error:
        raise LlamadoInvalido(f'No se pudo leer el catalogo de llamados {ruta}: {error}') from error
    if not isinstance(datos, dict) or not isinstance(datos.get('llamados'), list):
        raise LlamadoInvalido(f'{ruta} tiene que tener una lista `llamados` (vacia, si no hay llamados).')
    if not datos['llamados']:
        return vacio
    llamados = {}
    for posicion, entrada in enumerate(datos['llamados'], start=1):
        if not isinstance(entrada, dict):
            raise LlamadoInvalido(f'{ruta}: la entrada {posicion} no es un objeto.')
        palabra = _texto(entrada.get('palabra'))
        if not FORMA_PALABRA.fullmatch(palabra):
            raise LlamadoInvalido(
                f'{ruta}: la entrada {posicion} tiene que decir una `palabra` de 2 a 12 letras en mayusculas, '
                f'sin espacios ni signos. Dice: {entrada.get("palabra")!r}'
            )
        if palabra in llamados:
            raise LlamadoInvalido(f'{ruta}: {palabra} esta dos veces.')
        llamados[palabra] = {
            'palabra': palabra,
            'frase': frase_valida(entrada.get('frase'), palabra, f'{ruta}, {palabra}'),
            'recibe': _texto(entrada.get('recibe')),
            'flujo': _texto(entrada.get('flujo')),
        }
    defectos = datos.get('por_defecto') if isinstance(datos.get('por_defecto'), dict) else {}
    por_defecto = {}
    for tipo in TIPOS:
        palabra = _texto(defectos.get(tipo))
        if palabra not in llamados:
            raise LlamadoInvalido(f'{ruta}: `por_defecto.{tipo}` tiene que ser una palabra del catalogo. Dice: {palabra!r}')
        por_defecto[tipo] = palabra
    return {'por_defecto': por_defecto, 'llamados': llamados, 'orden': list(llamados)}


def llamado_de(momento, catalogo, tipo='clips'):
    """(palabra, frase) del cierre de un momento, o (None, None) sin llamado. Levanta LlamadoInvalido.

    `llamado: false` no pide nada. `llamado: "<PALABRA>"` pide esa palabra del
    catalogo; sin la clave (o `true`, de planes viejos), la de `tipo`. La frase
    es la del momento (`frase`) o la del catalogo para esa palabra.
    """
    pedido = momento.get('llamado')
    if pedido is False:
        return None, None
    if isinstance(pedido, str):
        palabra = pedido.strip().upper()
        if palabra not in catalogo['llamados']:
            raise LlamadoInvalido(
                f'`llamado: "{pedido}"` no es una palabra del catalogo ({", ".join(catalogo["orden"])}). '
                f'Se corrige el momento o se suma la palabra a {LLAMADOS_JSON.name}, con su workflow armado.'
            )
    elif pedido is None or pedido is True:
        if tipo not in catalogo['por_defecto']:
            # El catalogo esta vacio: sin llamado, como `llamado: false`.
            return None, None
        palabra = catalogo['por_defecto'][tipo]
    else:
        raise LlamadoInvalido(f'`llamado` tiene que ser una palabra del catalogo o false. Dice: {pedido!r}')
    propia = momento.get('frase')
    if propia is None:
        return palabra, catalogo['llamados'][palabra]['frase']
    return palabra, frase_valida(propia, palabra, 'la `frase` del momento')


# ------------------------------------------------------------------- la caja

def colores_de_marca():
    """Los colores de la marca, de brand/brand.json: el fondo (deep), el acento y el texto."""
    try:
        return {clave: studio_config.rgb(clave) for clave in ('deep', 'accent', 'text')}
    except studio_config.ConfigError as error:
        raise LlamadoInvalido(str(error)) from error


def _partir(fichas, ancho_de, ancho):
    """Las fichas en lineas de hasta `ancho`, cortando entre fichas."""
    lineas, actual, largo = [], [], 0.0
    espacio = ancho_de(' ')
    for ficha in fichas:
        medida = ancho_de(ficha)
        suma = medida if not actual else largo + espacio + medida
        if actual and suma > ancho:
            lineas.append(actual)
            actual, largo = [ficha], medida
        else:
            actual.append(ficha)
            largo = suma
    if actual:
        lineas.append(actual)
    return lineas


def partes_de_frase(frase, palabra):
    """(cabeza, resto): la frase hasta la palabra incluida, y lo que sigue."""
    hallado = re.search(rf'(?<![\w]){re.escape(palabra)}(?![\w])', frase)
    if hallado is None:
        return frase, ''
    corte = hallado.end()
    # La puntuacion pegada a la palabra queda con ella.
    while corte < len(frase) and frase[corte] in '.,;:!?':
        corte += 1
    return frase[:corte].strip(), frase[corte:].strip()


def medidas_de_caja(frase, palabra):
    """Como entra la frase en la caja: {letra, letra_resto, cabeza, resto, alto, alto_texto}.

    `cabeza` y `resto` son listas de lineas, cada una una lista de fichas. La
    letra es la mas grande con la que cada parte entra en sus lineas.
    """
    from PIL import ImageFont

    texto_ancho = CAJA_ANCHO - 2 * RELLENO_X - CUADRO - ESPACIO
    cabeza, resto = partes_de_frase(frase, palabra)

    def probar(letra):
        grande = ImageFont.truetype(str(TIPOGRAFIA), letra)
        chica = ImageFont.truetype(str(TIPOGRAFIA), round(letra * RESTO))

        def ancho_grande(ficha):
            extra = 2 * PASTILLA_X if ficha.strip('.,;:!?¿¡') == palabra else 0
            return grande.getlength(ficha) + extra

        lineas_cabeza = _partir(cabeza.split(), ancho_grande, texto_ancho)
        lineas_resto = _partir(resto.split(), chica.getlength, texto_ancho) if resto else []
        return lineas_cabeza, lineas_resto

    # Primero con la cabeza en una sola linea, que es como mejor se lee la
    # orden con la palabra; si a ninguna letra entra, en dos.
    elegida = None
    for tope in range(1, LINEAS_CABEZA + 1):
        for letra in range(LETRA_MAXIMA, LETRA_MINIMA - 1, -2):
            lineas_cabeza, lineas_resto = probar(letra)
            if len(lineas_cabeza) <= tope and len(lineas_resto) <= LINEAS_RESTO:
                elegida = (letra, lineas_cabeza, lineas_resto)
                break
        if elegida:
            break
    if elegida is None:
        # LARGO_FRASE no deja llegar aca; si pasa, va a la letra mas chica.
        elegida = (LETRA_MINIMA, *probar(LETRA_MINIMA))
    letra, lineas_cabeza, lineas_resto = elegida
    letra_resto = round(letra * RESTO)
    alto_texto = round(letra * INTERLINEA) * len(lineas_cabeza)
    if lineas_resto:
        alto_texto += SEPARACION + round(letra_resto * INTERLINEA) * len(lineas_resto)
    alto = max(CUADRO, alto_texto) + 2 * RELLENO_Y
    return {'letra': letra, 'letra_resto': letra_resto, 'cabeza': lineas_cabeza, 'resto': lineas_resto,
            'alto': alto, 'alto_texto': alto_texto}


def dibujar_caja(frase, palabra, destino):
    """La caja del llamado como PNG con transparencia: (ruta, ancho del PNG, alto, alto de la caja).

    La caja va adentro del PNG con MARGEN alrededor para la sombra y el
    brillo: quien la superpone la corre MARGEN hacia arriba y a la izquierda.
    Cada capa se compone sobre la anterior: dibujar con transparencia
    directamente sobre el vidrio lo agujerearia.
    """
    from PIL import Image, ImageDraw, ImageFilter, ImageFont

    colores = colores_de_marca()
    deep, acento, blanco = colores['deep'], colores['accent'], colores['text']
    medidas = medidas_de_caja(frase, palabra)
    alto = medidas['alto']
    e = 2
    ancho_png = (CAJA_ANCHO + 2 * MARGEN) * e
    alto_png = (alto + 2 * MARGEN) * e
    x0, y0 = MARGEN * e, MARGEN * e
    x1, y1 = x0 + CAJA_ANCHO * e, y0 + alto * e
    caja = (x0, y0, x1, y1)

    def capa():
        return Image.new('RGBA', (ancho_png, alto_png), (0, 0, 0, 0))

    # La sombra de abajo (0 34px 90px negro al 55 %) y el brillo de acento
    # alrededor (0 0 60px al 10 %), como .tj.
    sombra = capa()
    ImageDraw.Draw(sombra).rounded_rectangle((x0, y0 + 34 * e, x1, y1 + 34 * e), radius=RADIO * e, fill=(0, 0, 0, 140))
    lienzo = sombra.filter(ImageFilter.GaussianBlur(45 * e))
    brillo = capa()
    ImageDraw.Draw(brillo).rounded_rectangle(caja, radius=RADIO * e, fill=(*acento, 60))
    lienzo = Image.alpha_composite(lienzo, brillo.filter(ImageFilter.GaussianBlur(30 * e)))

    # El vidrio: un degradado de arriba a abajo entre los dos tonos de .tj,
    # recortado con la forma redondeada.
    arriba, abajo = (17, 36, 37, 240), (10, 18, 20, 235)
    degradado = Image.new('RGBA', (1, alto * e))
    for fila in range(alto * e):
        mezcla = fila / max(1, alto * e - 1)
        degradado.putpixel((0, fila), tuple(round(a + (b - a) * mezcla) for a, b in zip(arriba, abajo)))
    vidrio = capa()
    vidrio.paste(degradado.resize((CAJA_ANCHO * e, alto * e)), (x0, y0))
    mascara = Image.new('L', (ancho_png, alto_png), 0)
    ImageDraw.Draw(mascara).rounded_rectangle(caja, radius=RADIO * e, fill=255)
    vidrio.putalpha(Image.composite(vidrio.getchannel('A'), Image.new('L', vidrio.size, 0), mascara))
    lienzo = Image.alpha_composite(lienzo, vidrio)

    # El borde claro de 1,5 px y el anillo de acento de adentro.
    bordes = capa()
    trazo = ImageDraw.Draw(bordes)
    trazo.rounded_rectangle(caja, radius=RADIO * e, outline=(255, 255, 255, 31), width=3)
    trazo.rounded_rectangle((x0 + 3, y0 + 3, x1 - 3, y1 - 3), radius=RADIO * e - 3, outline=(*acento, 36), width=2)
    lienzo = Image.alpha_composite(lienzo, bordes)

    # El cuadro del icono: el de la tarjeta, con un globo de comentario.
    cx0 = x0 + RELLENO_X * e
    cy0 = y0 + (alto * e - CUADRO * e) // 2
    cuadro = (cx0, cy0, cx0 + CUADRO * e, cy0 + CUADRO * e)
    icono = capa()
    ImageDraw.Draw(icono).rounded_rectangle(cuadro, radius=RADIO_CUADRO * e, fill=(*acento, 50),
                                            outline=(*acento, 140), width=3)
    lienzo = Image.alpha_composite(lienzo, icono)
    _globo(ImageDraw.Draw(lienzo), cuadro, acento, e)

    # La frase: la cabeza grande, con la palabra en su pastilla, y el resto debajo.
    dibujo = ImageDraw.Draw(lienzo)
    letra, letra_resto = medidas['letra'], medidas['letra_resto']
    grande = ImageFont.truetype(str(TIPOGRAFIA), letra * e)
    chica = ImageFont.truetype(str(TIPOGRAFIA), letra_resto * e)
    tx = cx0 + (CUADRO + ESPACIO) * e
    y = y0 + (alto * e - medidas['alto_texto'] * e) // 2

    def escribir(x, arriba_renglon, alto_renglon, texto, fuente, tam, color):
        # Centrado en el renglon por la altura de las mayusculas, que es lo que se ve.
        _l, t, _r, b = fuente.getbbox('ÁM')
        base = arriba_renglon + (alto_renglon - (b - t)) // 2 - t
        dibujo.text((x, base), texto, font=fuente, fill=(*color, 255))
        return x + fuente.getlength(texto)

    paso = round(letra * INTERLINEA) * e
    for linea in medidas['cabeza']:
        x = tx
        for posicion, ficha in enumerate(linea):
            if ficha.strip('.,;:!?¿¡') == palabra:
                antes, _, despues = ficha.partition(palabra)
                if antes:
                    x = escribir(x, y, paso, antes, grande, letra, blanco)
                ancho_palabra = grande.getlength(palabra)
                alto_pastilla = round(letra * 0.98) * e
                arriba_p = y + (paso - alto_pastilla) // 2
                dibujo.rounded_rectangle((x, arriba_p, x + ancho_palabra + 2 * PASTILLA_X * e, arriba_p + alto_pastilla),
                                         radius=14 * e, fill=(*acento, 255))
                x = escribir(x + PASTILLA_X * e, y, paso, palabra, grande, letra, deep) + PASTILLA_X * e
                if despues:
                    x = escribir(x, y, paso, despues, grande, letra, blanco)
            else:
                x = escribir(x, y, paso, ficha, grande, letra, blanco)
            if posicion < len(linea) - 1:
                x += grande.getlength(' ')
        y += paso
    if medidas['resto']:
        y += SEPARACION * e
        paso_resto = round(letra_resto * INTERLINEA) * e
        for linea in medidas['resto']:
            escribir(tx, y, paso_resto, ' '.join(linea), chica, letra_resto, TEXTO_SUAVE)
            y += paso_resto

    final = lienzo.resize((ancho_png // e, alto_png // e), Image.LANCZOS)
    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    final.save(destino)
    return destino, ancho_png // e, alto_png // e, alto


def _globo(dibujo, cuadro, acento, e):
    """Un globo de comentario con tres puntos, en el color de acento, centrado en el cuadro."""
    x0, y0, x1, y1 = cuadro
    lado = x1 - x0
    gx0, gy0 = x0 + lado * 0.22, y0 + lado * 0.24
    gx1, gy1 = x1 - lado * 0.22, y1 - lado * 0.34
    trazo = 5 * e
    dibujo.rounded_rectangle((gx0, gy0, gx1, gy1), radius=int(lado * 0.12), outline=(*acento, 255), width=trazo)
    # La cola del globo, abajo a la izquierda.
    cola = [(gx0 + lado * 0.12, gy1 - trazo), (gx0 + lado * 0.12, gy1 + lado * 0.14), (gx0 + lado * 0.30, gy1 - trazo)]
    dibujo.polygon(cola, fill=(*acento, 255))
    radio = lado * 0.045
    medio_y = (gy0 + gy1) / 2
    for i in (-1, 0, 1):
        cx = (gx0 + gx1) / 2 + i * lado * 0.15
        dibujo.ellipse((cx - radio, medio_y - radio, cx + radio, medio_y + radio), fill=(*acento, 255))


def arriba_de_caja(alto, panel_alto, margen_arriba):
    """Donde va el borde de arriba de la caja: centrada en la pantalla compartida, debajo de la franja de Instagram."""
    centro = (margen_arriba + panel_alto) / 2
    return int(max(margen_arriba + 20, centro - alto / 2))


def caja_para(frase, palabra, carpeta):
    """El PNG de la caja de esa frase en <carpeta>/.edicion/llamado-<huella>.png: (ruta, alto de la caja, huella)."""
    datos = {'frase': frase, 'palabra': palabra, 'version': VERSION_CAJA}
    colores = {**colores_de_marca(), 'suave': TEXTO_SUAVE}
    if colores != COLORES_DE_PARTIDA:
        # Otra paleta en brand/brand.json es otra caja. Con la de partida, la huella de siempre.
        datos['colores'] = {clave: list(valor) for clave, valor in colores.items()}
    if not studio_config.display_font_is_default():
        # Otra tipografia en brand/brand.json tambien es otra caja.
        datos['tipografia'] = _NOMBRE_TIPOGRAFIA
    firma = hashlib.sha256(json.dumps(datos, ensure_ascii=False).encode('utf-8')).hexdigest()[:12]
    ruta = Path(carpeta) / '.edicion' / f'llamado-{firma}.png'
    alto = medidas_de_caja(frase, palabra)['alto']
    if not ruta.exists():
        dibujar_caja(frase, palabra, ruta)
    return ruta, alto, firma


def main():
    parser = argparse.ArgumentParser(description='El catalogo de llamados y la caja que los pide.')
    parser.add_argument('--caja', default=None, help='Dibuja la caja de esta palabra del catalogo')
    parser.add_argument('--frase', default=None, help='Una frase propia para la caja (tiene que nombrar la palabra)')
    parser.add_argument('--salida', default=None, help='El PNG de la caja')
    args = parser.parse_args()
    try:
        catalogo = leer()
    except LlamadoInvalido as error:
        print(error, file=sys.stderr)
        return 1
    if not args.caja:
        for palabra in catalogo['orden']:
            entrada = catalogo['llamados'][palabra]
            tipos = [t for t, p in catalogo['por_defecto'].items() if p == palabra]
            print(f'{palabra}{f" (por defecto: {", ".join(tipos)})" if tipos else ""}\n  {entrada["frase"]}\n  {entrada["recibe"]}')
        return 0
    try:
        palabra, frase = llamado_de({'llamado': args.caja, **({'frase': args.frase} if args.frase else {})}, catalogo)
    except LlamadoInvalido as error:
        print(error, file=sys.stderr)
        return 1
    ruta, ancho, alto_png, alto = dibujar_caja(frase, palabra, args.salida or f'caja-{palabra.lower()}.png')
    print(f'{ruta} ({ancho}x{alto_png}, caja de {CAJA_ANCHO}x{alto})')
    return 0


if __name__ == '__main__':
    sys.exit(main())
