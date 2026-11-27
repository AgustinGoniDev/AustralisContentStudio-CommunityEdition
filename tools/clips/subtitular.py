#!/usr/bin/env python3
"""
Arma el archivo ASS de un clip: los subtitulos y el titulo que abre.

El cierre que pide comentar la palabra del llamado ya no va aca: es una caja
que dibuja `llamados.py` y superpone `montar.py` (desde el 2026-11-13). Este
archivo solo sabe donde termina la voz cuando el clip lleva la cola de la
miniatura, para no dejar un subtitulo prendido sobre ella.

No toca video. Escribe un `.ass` y nada mas, igual que `reencuadre.py` escribe
un JSON y nada mas. Quien quema los subtitulos es `montar.py`, en la misma
pasada de encode en la que corta: pasar dos veces por libx264 para agregar
texto degrada la imagen sin necesidad.

Los tiempos que recibe ya vienen en la linea de tiempo del clip montado, no en
la del video original. Esa conversion la hace `montar.py` cuando saca los
silencios, porque es el unico que sabe cuanto se acorto cada tramo.

La altura del subtitulo tampoco se decide aca: `montar.py` la pasa en
`margen_abajo`, y es fija, abajo.

Uso:
    python subtitular.py --palabras palabras.json --titulo "..." --duracion 42.5 --salida clip.ass

El JSON de --palabras es una lista de {inicio, fin, texto}, en segundos.
"""

import argparse
import json
import sys
from pathlib import Path

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, 'reconfigure'):
        _stream.reconfigure(encoding='utf-8')

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import studio_config  # noqa: E402  los colores de la marca, de brand/brand.json

# Los colores salen de `subtitles` en brand/brand.json (con el tema de partida
# donde falte uno). ASS escribe el color como &HAABBGGRR: alfa invertido (00
# opaco) y los canales al reves que en CSS; studio_config.ass_color lo traduce.
BLANCO = studio_config.ass_color(studio_config.color('text', 'subtitles'))  # el texto del subtitulo
NEGRO = studio_config.ass_color(studio_config.color('outline', 'subtitles'))  # su contorno
TINTA = studio_config.ass_color(studio_config.color('title_text', 'subtitles'))  # la letra del titulo

# El titulo es una caja blanca con texto negro. Es lo que lo hace llamativo: el
# subtitulo es blanco sobre la imagen, y el titulo invierte esa relacion. Un
# titulo del mismo color que el subtitulo se lee como un subtitulo mas grande.
CAJA_CLARA = studio_config.ass_color(studio_config.color('title_box', 'subtitles'), alpha=0x08)  # la caja, al 97%

# El titulo "franja" (opciones.titulo_estilo del plan): para una fuente con la
# camara entre franjas negras, el titulo va sin caja, en blanco con la parte
# resaltada en amarillo, sobre la franja de arriba, y se queda hasta que entra
# la caja del llamado. La franja ya separa el titulo de la imagen: una caja
# blanca encima seria redundante.
TITULO_FRANJA = 'franja'
AMARILLO = studio_config.ass_color(studio_config.color('highlight', 'subtitles'))  # el resaltado
TITULO_FRANJA_TAM = 78
ESTILO_TITULO_FRANJA = 'TituloFranja'

# La tipografia de la marca (`fonts.display` y `fonts.display_file` de
# brand/brand.json), la misma de los subtitulos y las tarjetas, para que un clip
# y una slide se lean como el mismo sistema. No hace falta instalarla: montar.py
# le pasa a libass la carpeta del archivo por --fontsdir. Sin ese fontsdir,
# libass cae a otra tipografia y NO avisa. Con el tema de partida es Montserrat
# ExtraBold, que viaja en `assets/` con su licencia (OFL.txt).
FUENTE, ARCHIVO_FUENTE = studio_config.display_font()

# Tres palabras es lo que se lee de un vistazo en vertical sin mover los ojos.
# Cuatro ya obliga a barrer la linea y se pierde el sincronismo con la voz.
MAX_PALABRAS = 3
MAX_CARACTERES = 18

CORTE_FUERTE = '.?!:'
CORTE_SUAVE = ',;'

# Las dos franjas que Instagram puede tapar con su propia interfaz. Arriba, la
# barra de estado y los botones de la camara; abajo, el pie de foto, el usuario,
# el audio y la columna de botones. Medido sobre un reel publicado del canal, el
# titulo entra comodo en 300 y el cierre en 480.
MARGEN_ARRIBA = 300
MARGEN_CTA = 480

# Cuanto dura el cierre de texto libre en pantalla, al final del clip.
CTA_SEGUNDOS = 4.0

# El cierre de un clip de un video largo: la caja del llamado (llamados.py)
# durante los ultimos CTA_PLACA_SEGUNDOS de la voz, y solo si el clip lleva la
# miniatura, cuando termina de hablar, una cola quieta de PLACA_SEGUNDOS: fondo
# negro, la misma caja en el mismo lugar y la miniatura del video completo
# debajo. Las medidas de la cola viven aca porque montar.py las lee de aca.
#
# Los valores por defecto: la caja dura 3,5 s (desde el 2026-11-13; el panel de
# antes duraba 5 s, y hasta el 2026-11-10, 15 s) y la cola 3 s. Un plan que los
# dice conserva los suyos.
CTA_PLACA_SEGUNDOS = 3.5
PLACA_SEGUNDOS = 3.0
COLA_MINIATURA_ANCHO = 1000
COLA_MINIATURA_ARRIBA = 790

# El cierre con numero de antes del 2026-11-08 ("Comentá "100" y te mando el
# video completo"). montar.py ya no lo quema: los clips publicados con numero
# conservan el suyo. Queda porque mg_reel.py (el objeto `cta` de un trailer)
# dibuja este texto y estas medidas encima del cierre quemado.
CIERRE_NUMERO_TAM = 150
CIERRE_TEXTO_TAM = 76
CIERRE_NUMERO_Y = 490
CIERRE_TEXTO_Y = 615
TEXTO_CIERRE = ('Comentá "{numero}"', 'y te mando el video completo')


def _tiempo(segundos):
    """Segundos a H:MM:SS.cc, que es como ASS mide el tiempo."""
    segundos = max(0.0, segundos)
    horas, resto = divmod(segundos, 3600)
    minutos, seg = divmod(resto, 60)
    return f'{int(horas)}:{int(minutos):02d}:{int(seg):02d}.{int(round(seg % 1 * 100)):02d}'


def _escapar(texto):
    """Neutraliza lo que ASS lee como marca de formato."""
    return texto.replace('\\', '\\\\').replace('{', '(').replace('}', ')').replace('\n', ' ')


def _estilo_titulo_franja(fuente, margen_arriba):
    """El estilo del titulo franja: blanco, sin caja, con un borde fino para que se lea sobre cualquier fondo."""
    return (f'Style: {ESTILO_TITULO_FRANJA},{fuente},{TITULO_FRANJA_TAM},{BLANCO},{BLANCO},{NEGRO},{NEGRO},'
            f'-1,0,0,0,100,100,1,0,1,3,0,8,60,60,{margen_arriba},1\n')


def titulo_franja(titulo, resaltar=None):
    """El texto ASS del titulo franja: en mayusculas, con `resaltar` en amarillo.

    `resaltar` es un pedazo del titulo, sin importar mayusculas. Si no aparece
    en el titulo, el titulo sale entero en blanco: quien llama lo avisa.
    """
    texto = titulo.upper()
    if resaltar:
        pedazo = resaltar.upper()
        desde = texto.find(pedazo)
        if desde >= 0:
            hasta = desde + len(pedazo)
            return (f'{_escapar(texto[:desde])}{{\\c{AMARILLO}&}}{_escapar(texto[desde:hasta])}'
                    f'{{\\c{BLANCO}&}}{_escapar(texto[hasta:])}')
    return _escapar(texto)


def agrupar(palabras, max_palabras=MAX_PALABRAS, max_caracteres=MAX_CARACTERES):
    """Parte la lista de palabras en grupos que se muestran juntos."""
    grupos = []
    actual = []
    for palabra in palabras:
        actual.append(palabra)
        texto = ' '.join(p['texto'] for p in actual)
        ultimo = palabra['texto'].rstrip()
        cierra = (
            len(actual) >= max_palabras
            or len(texto) >= max_caracteres
            or (ultimo and ultimo[-1] in CORTE_FUERTE)
            or (ultimo and ultimo[-1] in CORTE_SUAVE and len(actual) >= 2)
        )
        if cierra:
            grupos.append(actual)
            actual = []
    if actual:
        grupos.append(actual)
    return grupos


def _cabecera(ancho, alto, fuente, cuerpo, titulo_tam, margen_abajo, margen_arriba, margen_cta, estilos_extra=''):
    return f"""[Script Info]
ScriptType: v4.00+
PlayResX: {ancho}
PlayResY: {alto}
WrapStyle: 0
ScaledBorderAndShadow: yes
YCbCrMatrix: TV.709

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Sub,{fuente},{cuerpo},{BLANCO},{BLANCO},{NEGRO},&H64000000,-1,0,0,0,100,100,0,0,1,7,3,2,80,80,{margen_abajo},1
Style: Titulo,{fuente},{titulo_tam},{TINTA},{TINTA},{CAJA_CLARA},{CAJA_CLARA},-1,0,0,0,100,100,2,0,3,22,0,8,70,70,{margen_arriba},1
Style: Cta,{fuente},{titulo_tam},{TINTA},{TINTA},{CAJA_CLARA},{CAJA_CLARA},-1,0,0,0,100,100,2,0,3,22,0,2,70,70,{margen_cta},1
{estilos_extra}
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def construir(
    palabras,
    titulo=None,
    duracion=None,
    ancho=1080,
    alto=1920,
    fuente=FUENTE,
    cuerpo=78,
    titulo_tam=64,
    titulo_segundos=10.0,
    margen_abajo=340,
    margen_arriba=MARGEN_ARRIBA,
    cta=None,
    cta_segundos=CTA_SEGUNDOS,
    margen_cta=MARGEN_CTA,
    cierre=None,
    titulo_estilo=None,
    titulo_resaltar=None,
    titulo_fin=None,
):
    """Devuelve el contenido completo del archivo ASS.

    `titulo_estilo` en `TITULO_FRANJA` dibuja el titulo sin caja, en blanco con
    `titulo_resaltar` en amarillo, desde el cuadro 0 hasta `titulo_fin` (o el
    final del clip). Sin `titulo_estilo`, el archivo sale igual que siempre.

    `cierre` es el cierre de un clip de video largo: {cola}. `cola` es cuanto
    dura la cola quieta con la miniatura que `montar.py` pega despues de la
    voz, contando el encadenado, o None si el clip no la lleva: con cola, ningun
    subtitulo queda prendido despues de `duracion`, porque `montar.py` quema
    este .ass tambien sobre la cola. La caja que pide comentar la palabra no va
    en este archivo (llamados.py). Con `cierre`, el `cta` de texto libre no se
    usa. Sin `cierre`, el archivo sale igual que siempre, byte a byte.
    """
    cola = None
    if cierre and duracion is not None:
        cola = cierre.get('cola') or None
    if cierre:
        cta = None
    franja = titulo_estilo == TITULO_FRANJA
    extra = _estilo_titulo_franja(fuente, margen_arriba) if franja else ''
    lineas = [
        _cabecera(ancho, alto, fuente, cuerpo, titulo_tam, margen_abajo, margen_arriba, margen_cta, extra),
    ]

    if titulo and franja:
        fin = titulo_fin if titulo_fin is not None else (duracion if duracion is not None else titulo_segundos)
        if fin > 0.5:
            lineas.append(
                f'Dialogue: 0,{_tiempo(0)},{_tiempo(fin)},{ESTILO_TITULO_FRANJA},,0,0,0,,'
                f'{{\\fad(0,300)}}{titulo_franja(titulo, titulo_resaltar)}\n',
            )
    elif titulo:
        # Diez segundos es lo pedido, pero en un clip de once el titulo taparia
        # el clip entero. El tope proporcional lo deja como apertura y no como
        # placa fija. Se apaga con fundido: cortar de golpe se lee como un error
        # de reproduccion, no como una decision.
        fin = titulo_segundos
        if duracion is not None:
            fin = min(titulo_segundos, duracion * 0.45, duracion - 0.2)
        if fin > 0.5:
            # En mayusculas y en una caja blanca por linea. Es lo que lo hace
            # llamativo: cajas del ancho de cada linea, escalonadas, leen como
            # una placa puesta encima; una banda pareja de borde a borde lee
            # como parte del video.
            # Sin fundido de entrada: el titulo se ve entero desde el cuadro 0,
            # que es la portada del reel, y la portada tiene que mostrarlo
            # (valor de partida, 2026-11-10). Solo se apaga con fundido.
            lineas.append(
                f'Dialogue: 0,{_tiempo(0)},{_tiempo(fin)},Titulo,,0,0,0,,'
                f'{{\\fad(0,400)}}{_escapar(titulo).upper()}\n',
            )

    if cta and duracion is not None:
        # El cierre va abajo, encima de la franja donde Instagram pone el pie y
        # los botones: es donde el ojo ya esta cuando el clip termina, y donde
        # esta el boton de comentar. Arriba lo dejaria lejos de la accion que
        # pide. Se ancla al final y no a un segundo fijo, porque lo que importa
        # es que sea lo ultimo que se ve.
        desde = max(0.0, duracion - cta_segundos)
        if duracion - desde > 0.8:
            lineas.append(
                f'Dialogue: 0,{_tiempo(desde)},{_tiempo(duracion)},Cta,,0,0,0,,'
                f'{{\\fad(300,250)}}{_escapar(cta).upper()}\n',
            )

    cola_desde = duracion if cola else None
    grupos = agrupar(palabras)
    for indice, grupo in enumerate(grupos):
        # Un evento por grupo, no uno por palabra. Cuando la palabra que sonaba
        # iba en otro color hacia falta un evento por cada una; en blanco plano
        # esa multiplicacion no compra nada y solo engorda el archivo.
        arranca = grupo[0]['inicio']
        siguiente = grupos[indice + 1][0]['inicio'] if indice + 1 < len(grupos) else None
        apaga = grupo[-1]['fin'] + 0.35
        if siguiente is not None:
            # El grupo se apaga cuando arranca el siguiente si estan pegados.
            # Sin esto el texto parpadea en cada respiro del que habla.
            #
            # Este tope no se negocia con un minimo de permanencia: dos eventos
            # que se pisan cinco centesimas no se ven como un parpadeo, se ven
            # como dos subtitulos apilados. Un grupo demasiado corto se saltea.
            apaga = min(apaga, siguiente)
        if cola_desde is not None:
            # Con cola, el ultimo subtitulo no se puede quedar prendido sobre
            # ella: este mismo .ass se quema tambien ahi.
            apaga = min(apaga, cola_desde)
        if apaga - arranca < 0.06:
            continue
        texto = ' '.join(_escapar(palabra['texto']) for palabra in grupo)
        lineas.append(f'Dialogue: 0,{_tiempo(arranca)},{_tiempo(apaga)},Sub,,0,0,0,,{texto}\n')

    return ''.join(lineas)


def main():
    parser = argparse.ArgumentParser(description='Genera el ASS de un clip: subtitulos y titulo de apertura.')
    parser.add_argument('--palabras', required=True, help='JSON con la lista de {inicio, fin, texto}')
    parser.add_argument('--salida', required=True, help='Archivo .ass a escribir')
    parser.add_argument('--titulo', default=None, help='Titulo que abre el clip')
    parser.add_argument('--duracion', type=float, default=None, help='Duracion del clip montado, en segundos')
    parser.add_argument('--titulo-segundos', type=float, default=10.0, help='Cuanto dura el titulo (default: 10)')
    parser.add_argument('--fuente', default=FUENTE, help=f'Tipografia (default: {FUENTE})')
    parser.add_argument('--cuerpo', type=int, default=78, help='Tamano del subtitulo')
    parser.add_argument('--titulo-tam', type=int, default=64, help='Tamano del titulo')
    parser.add_argument('--margen-abajo', type=int, default=340, help='Distancia del subtitulo al borde de abajo')
    parser.add_argument('--titulo-arriba', type=int, default=MARGEN_ARRIBA,
                        help=f'Distancia del titulo al borde de arriba (default: {MARGEN_ARRIBA})')
    parser.add_argument('--cta', default=None, help='Texto de cierre, en los ultimos segundos')
    parser.add_argument('--cta-segundos', type=float, default=CTA_SEGUNDOS,
                        help=f'Cuanto dura el cierre (default: {CTA_SEGUNDOS})')
    parser.add_argument('--ancho', type=int, default=1080)
    parser.add_argument('--alto', type=int, default=1920)
    args = parser.parse_args()

    palabras = json.loads(Path(args.palabras).read_text(encoding='utf-8'))
    if not palabras:
        print('La lista de palabras esta vacia: no hay nada que subtitular.', file=sys.stderr)
        return 1

    salida = Path(args.salida)
    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_text(
        construir(
            palabras,
            titulo=args.titulo,
            duracion=args.duracion,
            ancho=args.ancho,
            alto=args.alto,
            fuente=args.fuente,
            cuerpo=args.cuerpo,
            titulo_tam=args.titulo_tam,
            titulo_segundos=args.titulo_segundos,
            margen_abajo=args.margen_abajo,
            margen_arriba=args.titulo_arriba,
            cta=args.cta,
            cta_segundos=args.cta_segundos,
        ),
        encoding='utf-8',
    )
    print(f'{salida}', file=sys.stderr)
    return 0


if __name__ == '__main__':
    sys.exit(main())
