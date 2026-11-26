#!/usr/bin/env python3
"""
La pantalla de un clip vertical, arreglada con la grabacion horizontal.

OBS graba a la vez dos archivos:

  - la horizontal, `<DD-MM HH-MM>.mkv`: la pantalla entera (2560x1440) con la
    camara en un recuadro que se mueve de esquina segun la escena;
  - la vertical, `Vertical/<DD-MM HH-MM>-vertical.mkv` (1080x1920): arriba un
    recorte FIJO de la pantalla y abajo la camara.

Ese recorte fijo es el problema. Medido en `06-11 10-41`: muestra la region
x 752-2494 de la pantalla (escala 0,62), asi que lo que esta a la izquierda
-los nombres de archivo de GitHub, el texto de un chat, un documento abierto en
la mitad izquierda- sale cortado. La horizontal tiene la pantalla entera: esto
elige, para cada clip, la ventana de la horizontal que muestra lo que importa y
`montar.py` la pone en lugar del panel de arriba de la vertical. La camara de
abajo, el audio y los tiempos siguen saliendo de la vertical.

Cuatro medidas, todas sobre los archivos, ninguna a mano:

  1. El par. La gemela de una vertical se busca por el nombre (sin
     `-vertical`, en la carpeta de arriba o en la misma). Sin gemela, el clip
     se monta como siempre: la vertical tal cual.
  2. El registro. Donde termina el panel de la pantalla en la vertical (la
     fila donde cambia la imagen, 812 en esta PC) y que region de la
     horizontal muestra (busqueda del panel, a varias escalas, dentro del
     cuadro horizontal). Con eso se sabe que muestra hoy la vertical.
  3. El desfase. Las dos grabaciones no arrancan en el mismo milisegundo: la
     correlacion del audio de las dos dice cuanto (112 ms en `06-11 10-41`,
     igual al minuto 1, al 25 y al 50).
  4. La ventana de cada clip, sobre cuadros de la horizontal en sus tramos:
     - el recuadro de la camara se encuentra por su ruido: una captura de
       pantalla no tiene ruido de sensor y una camara si, asi que los pixeles
       que cambian un poco entre dos cuadros casi siempre son la camara;
     - la barra de tareas de Windows, si esta, queda afuera;
     - lo que importa es donde hay texto o interfaz (bordes del cuadro
       mediano) y, el doble, donde algo se mueve (se escribe, se desplaza);
     - se prueba cada ventana con la proporcion del panel y se queda la que
       mas cubre sin cortar texto en sus bordes, prefiriendo la mas chica (el
       texto se lee mas grande). Si la vertical ya muestra casi lo mismo, el
       clip queda como estaba: solo se arregla lo que esta cortado.
     Si la ventana pisa el recuadro de la camara, esa parte se tapa con el
     color del fondo que lo rodea, para que la cara no salga dos veces.

Escribe `pantalla.json` en la carpeta del clip: el par, el registro, el
desfase y la ventana de cada momento (con la huella de sus tramos, para
recalcular solo lo que cambio). Lo lee `montar.py`. Con `--hoja`, deja ademas
`pantalla-NN.jpg`: la vertical y el arreglo lado a lado, para mirarlo.

Un momento puede pedir su encuadre en el plan: `"encuadre": "vertical"` lo
deja como la vertical aunque la horizontal muestre mas; `"encuadre":
"pantalla"` usa la ventana de la horizontal aunque la vertical ya alcance; y
`"encuadre": {"video": "<mp4>", "desfase": <s>}` pone en el panel un video
propio, ya a su medida: la presentacion renderizada desde su HTML, que arma
`diapositivas.py`. Si ese video no cubre los tramos, vuelve a la ventana de la
horizontal.

Cuando la grabacion vertical se corto y se volvio a largar mientras la
horizontal seguia, una horizontal cubre varias verticales y no hay gemela por
el nombre. El plan lo dice en la raiz: `"horizontal": {"ruta": "<mkv>",
"inicio": <s>}`, el segundo de la horizontal donde arranca esta vertical,
aproximado (la medida fina sale del audio). Lo leen igual la terminal y el
panel, que conserva el plan entero.

La escena de cada clip, con o sin horizontal: que muestra la vertical dentro
de los tramos del clip (el video cambia de escena entre la intro y la
pantalla compartida). La mide `trailer.escena_de`, la misma de `reel.py
fuente`, y deja en el clip `escena`: 'camara' (la camara sola) o 'pantalla'
(la pantalla arriba y la camara abajo), o null con `escena_motivo` cuando no se
puede saber. Con la camara sola, `camara` lleva la caja de la imagen y la cara
(`cara_x`, `menton_y`) en pixeles de la vertical, como el `corte.json` del
trailer. De ahi sale el estilo sugerido del clip en el panel. Va fuera de la
huella de la ventana (`huella_rangos`) y `montar.py` no la lee: medirla no
cambia ningun render. `--solo-escena` mide solo eso, sin tocar el par ni las
ventanas: es como se completa la escena de los clips que ya estan montados.

Uso:
    python pantalla.py --plan clips/<slug>/momentos.json [--momento 3] [--hoja]
    python pantalla.py --plan ... --horizontal "<grabaciones>/06-11 10-41.mkv"
    python pantalla.py --plan clips/<slug>/momentos.json --solo-escena
"""

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from progreso import reemplazar  # noqa: E402

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, 'reconfigure'):
        _stream.reconfigure(encoding='utf-8')

ARCHIVO = 'pantalla.json'

# Version del analisis. Entra en la huella de cada ventana: se sube cuando un
# cambio de este archivo cambia la ventana que sale de los mismos tramos.
VERSION = 4

# Version de la medida de la escena (trailer.escena_de). Entra solo en la
# huella de la escena: subirla vuelve a medir la escena sin tocar las ventanas.
VERSION_ESCENA = 1

# Las claves de la escena en el clip de pantalla.json. Ninguna entra en lo que
# lee montar.py.
CLAVES_ESCENA = ('escena', 'camara', 'escena_motivo', 'huella_escena')

# El cuadro vertical de salida, el de montar.py.
ANCHO_V = 1080
ALTO_V = 1920

# Resolucion de trabajo para analizar la horizontal. A 640 de ancho el texto
# todavia deja bordes y el recuadro de la camara mide unos 160x135.
ANCHO_A = 640
ALTO_A = 360

# Un pixel de camara cambia un poco entre dos cuadros casi siempre; uno de la
# pantalla, nunca o mucho (cuando algo se mueve). En la muestra del 06-11, la
# camara dio mas del 50 % de pares con un cambio de 1 a 10 niveles.
RUIDO_MAXIMO = 10
RUIDO_FRACCION = 0.5
# Lo que cuenta como movimiento de la pantalla: mas que ruido.
MOVIMIENTO = 25
# Un recuadro de camara ocupa entre esto y lo otro del cuadro. Mas que el
# tope es la camara a pantalla completa: ahi la horizontal no tiene pantalla.
RECUADRO_MINIMO = 0.015
RECUADRO_MAXIMO = 0.45

# Cuantos cuadros se miran por segundo de clip, y el tope.
CUADROS_POR_SEGUNDO = 1.0
CUADROS_MAXIMOS = 60

# La ventana mas chica, en pixeles de la horizontal: a 1080 de ancho el panel
# queda 1:1 con la grabacion, mas zoom ya agranda pixeles.
VENTANA_MINIMA = 1080

# Cuando se cambia la ventana de la vertical: solo si corta texto en sus
# bordes (la fraccion de sus columnas de borde que pasa por texto) y la nueva
# corta menos de la mitad sin cubrir menos. Si no corta, el clip queda como
# estaba aunque otra ventana cubra un poco mas: lo que se arregla es la
# pantalla cortada, no el gusto de otro encuadre.
CORTE_MINIMO = 0.08

# O si la ventana nueva cubre esto mas de lo que importa (un panel entero que
# la vertical deja afuera, aunque no lo parta por la mitad).
MEJORA_MINIMA = 0.10

# Pesos de la eleccion (ver elegir_ventana()).
PESO_CORTE = 1.5
PESO_TAPADO = 1.0
PESO_TAMANO = 0.06
PESO_DISTANCIA = 0.10

# El desfase entre las dos grabaciones se mide en estos segundos de la vertical.
PUNTOS_DESFASE = (0.06, 0.5, 0.94)
SEGUNDOS_DESFASE = 20.0
FRECUENCIA_DESFASE = 8000
DISPERSION_MAXIMA = 0.02  # s entre las tres medidas
CORRELACION_MINIMA = 0.5


class SinPantalla(RuntimeError):
    """La horizontal no sirve para este clip: el motivo, para decirlo."""


# --------------------------------------------------------------- utilidades

def correr(comando, **extra):
    return subprocess.run(comando, capture_output=True, **extra)


def sondear(video):
    """{ancho, alto, duracion} o None si ffprobe no lo puede leer."""
    salida = correr(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
                     'stream=width,height:format=duration', '-of', 'json', str(video)], text=True)
    try:
        datos = json.loads(salida.stdout)
        flujo = datos['streams'][0]
        return {'ancho': int(flujo['width']), 'alto': int(flujo['height']),
                'duracion': float(datos['format']['duration'])}
    except (json.JSONDecodeError, KeyError, IndexError, TypeError, ValueError):
        return None


def huella_de_archivo(ruta):
    """Lo que identifica una grabacion sin leerla entera: nombre, tamano y fecha."""
    dato = Path(ruta).stat()
    return f'{Path(ruta).name}|{dato.st_size}|{int(dato.st_mtime)}'


def horizontal_de(vertical):
    """La grabacion horizontal gemela de una vertical de OBS, o None.

    `<grabaciones>/Vertical/06-11 10-41-vertical.mkv` -> `<grabaciones>/06-11 10-41.mkv`.
    Se busca en la carpeta de arriba y en la misma, con la misma extension o
    con las otras que deja OBS.
    """
    vertical = Path(vertical)
    stem = vertical.stem
    for sufijo in ('-vertical', ' vertical', '_vertical'):
        if stem.lower().endswith(sufijo):
            base = stem[: -len(sufijo)]
            break
    else:
        return None
    extensiones = [vertical.suffix] + [e for e in ('.mkv', '.mp4', '.mov') if e != vertical.suffix]
    for carpeta in (vertical.parent.parent, vertical.parent):
        for extension in extensiones:
            candidata = carpeta / f'{base}{extension}'
            if candidata.is_file() and candidata.resolve() != vertical.resolve():
                return candidata
    return None


def cuadro_gris(video, segundo, ancho, alto):
    salida = correr(['ffmpeg', '-v', 'error', '-ss', f'{segundo:.3f}', '-i', str(video), '-frames:v', '1',
                     '-vf', f'scale={ancho}:{alto}:flags=area', '-f', 'rawvideo', '-pix_fmt', 'gray', '-'])
    if len(salida.stdout) != ancho * alto:
        raise SinPantalla(f'ffmpeg no pudo leer un cuadro de {Path(video).name} en {segundo:.1f} s')
    return np.frombuffer(salida.stdout, np.uint8).reshape(alto, ancho)


def cuadro_color(video, segundo, ancho, alto):
    salida = correr(['ffmpeg', '-v', 'error', '-ss', f'{segundo:.3f}', '-i', str(video), '-frames:v', '1',
                     '-vf', f'scale={ancho}:{alto}:flags=area', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'])
    if len(salida.stdout) != ancho * alto * 3:
        raise SinPantalla(f'ffmpeg no pudo leer un cuadro de {Path(video).name} en {segundo:.1f} s')
    return np.frombuffer(salida.stdout, np.uint8).reshape(alto, ancho, 3)


def cuadros_de_tramo(video, desde, largo, fps):
    """Cuadros grises a ANCHO_A x ALTO_A de un tramo. Prueba primero con la placa (CUDA) y si no, sin ella."""
    filtro = f'fps={fps:.4f},scale={ANCHO_A}:{ALTO_A}:flags=area,format=gray'
    base = ['-ss', f'{max(0.0, desde):.3f}', '-t', f'{largo:.3f}', '-i', str(video), '-an', '-vf', filtro,
            '-f', 'rawvideo', '-']
    for acelerado in (True, False):
        comando = ['ffmpeg', '-v', 'error'] + (['-hwaccel', 'cuda'] if acelerado else []) + base
        salida = correr(comando)
        n = len(salida.stdout) // (ANCHO_A * ALTO_A)
        if salida.returncode == 0 and n > 0:
            return np.frombuffer(salida.stdout[: n * ANCHO_A * ALTO_A], np.uint8).reshape(n, ALTO_A, ANCHO_A)
    raise SinPantalla(f'ffmpeg no pudo leer {Path(video).name} entre {desde:.1f} y {desde + largo:.1f} s')


def audio_mono(video, desde, largo):
    salida = correr(['ffmpeg', '-v', 'error', '-ss', f'{desde:.3f}', '-t', f'{largo:.3f}', '-i', str(video), '-vn',
                     '-ac', '1', '-ar', str(FRECUENCIA_DESFASE), '-f', 's16le', '-'])
    return np.frombuffer(salida.stdout, np.int16).astype(np.float32)


# ----------------------------------------------------------------- el par

def medir_desfase(vertical, horizontal, duracion, base=0.0):
    """Cuanto despues suena lo mismo en la horizontal que en la vertical, en segundos.

    Correlacion cruzada del audio en tres puntos de la grabacion. `base` es
    donde arranca la vertical dentro de la horizontal, aproximado (0 en una
    gemela de la misma toma): la medida fina se busca alrededor y el desfase
    devuelto ya lo incluye. Devuelve (desfase, detalle) o levanta SinPantalla
    si las medidas no coinciden: dos grabaciones que no son gemelas no dan un
    desfase parejo.
    """
    medidas = []
    for fraccion in PUNTOS_DESFASE:
        desde = max(0.0, min(duracion - SEGUNDOS_DESFASE - 1, duracion * fraccion))
        v = audio_mono(vertical, desde, SEGUNDOS_DESFASE)
        h = audio_mono(horizontal, desde + base, SEGUNDOS_DESFASE)
        n = min(len(v), len(h))
        if n < FRECUENCIA_DESFASE * 5:
            continue
        v = v[:n] - v[:n].mean()
        h = h[:n] - h[:n].mean()
        normas = float(np.linalg.norm(v) * np.linalg.norm(h))
        if normas == 0:
            continue
        largo = 1 << (2 * n - 1).bit_length()
        correlacion = np.fft.irfft(np.fft.rfft(h, largo) * np.conj(np.fft.rfft(v, largo)), largo)
        indice = int(np.argmax(correlacion))
        retraso = indice - largo if indice > largo // 2 else indice
        medidas.append((retraso / FRECUENCIA_DESFASE, float(correlacion[indice]) / normas))
    if len(medidas) < 2:
        raise SinPantalla('no se pudo medir el desfase entre las dos grabaciones: falta audio en una de ellas')
    retrasos = [m[0] for m in medidas]
    picos = [m[1] for m in medidas]
    if max(retrasos) - min(retrasos) > DISPERSION_MAXIMA or min(picos) < CORRELACION_MINIMA:
        raise SinPantalla(
            f'el audio de las dos grabaciones no coincide parejo ({", ".join(f"{r * 1000:+.0f} ms" for r in retrasos)}, '
            f'correlacion {min(picos):.2f}): no parecen gemelas')
    return base + float(np.median(retrasos)), {'medidas_ms': [round(r * 1000, 1) for r in retrasos],
                                               'correlacion': round(min(picos), 3)}


def medir_panel(vertical, duracion):
    """La fila donde termina el panel de la pantalla en la vertical (exclusiva).

    Es la fila donde la imagen cambia de golpe en todos los cuadros: el borde
    entre la pantalla y la camara. Se busca entre el 30 % y el 60 % del alto.
    """
    saltos = []
    for fraccion in (0.15, 0.35, 0.55, 0.75, 0.9):
        cuadro = cuadro_gris(vertical, duracion * fraccion, ANCHO_V, ALTO_V).astype(np.float32)
        filas = cuadro.mean(axis=1)
        saltos.append(np.abs(np.diff(filas)))
    mediana = np.median(np.array(saltos), axis=0)
    desde, hasta = int(ALTO_V * 0.3), int(ALTO_V * 0.6)
    fila = desde + int(np.argmax(mediana[desde:hasta]))
    if mediana[fila] < 4:
        raise SinPantalla('la vertical no tiene un panel de pantalla arriba (no hay un borde parejo con la cámara)')
    return fila + 1


def medir_ventana_nativa(vertical, horizontal, panel_alto, duracion, info_h, base=0.0):
    """Que region de la horizontal muestra el panel de la vertical: (x, y, ancho, alto) en pixeles de la horizontal.

    Busca el panel, achicado a varias escalas, dentro del cuadro horizontal
    (correlacion normalizada de OpenCV) en tres momentos, y se queda con la
    medida que mas se repite. Levanta SinPantalla si no aparece. `base` es
    donde arranca la vertical dentro de la horizontal (ver medir_desfase).
    """
    import cv2

    escala_trabajo = 0.5
    ancho_t = int(info_h['ancho'] * escala_trabajo)
    alto_t = int(info_h['alto'] * escala_trabajo)
    resultados = []
    for fraccion in (0.2, 0.5, 0.8):
        segundo = duracion * fraccion
        v = cuadro_gris(vertical, segundo, ANCHO_V, ALTO_V)[:panel_alto]
        h = cuadro_gris(horizontal, segundo + base, ancho_t, alto_t)
        mejor = None
        for escala in np.arange(0.45, 0.86, 0.005):
            tw = int(round(ANCHO_V / escala * escala_trabajo))
            th = int(round(panel_alto / escala * escala_trabajo))
            if tw > ancho_t or th > alto_t:
                continue
            plantilla = cv2.resize(v, (tw, th), interpolation=cv2.INTER_AREA)
            mapa = cv2.matchTemplate(h, plantilla, cv2.TM_CCOEFF_NORMED)
            _, maximo, _, lugar = cv2.minMaxLoc(mapa)
            if mejor is None or maximo > mejor[0]:
                mejor = (maximo, round(float(escala), 3), lugar[0], lugar[1], tw, th)
        if mejor is not None:
            resultados.append(mejor)
    if not resultados:
        raise SinPantalla('el panel de la vertical no entra en la horizontal a ninguna escala')
    # La medida que mas se repite (escala y lugar, con tolerancia), y de esas la de mayor puntaje.
    def clave(r):
        return (round(r[1] / 0.01), round(r[2] / 4), round(r[3] / 4))
    votos = {}
    for r in resultados:
        votos.setdefault(clave(r), []).append(r)
    grupo = max(votos.values(), key=lambda g: (len(g), max(x[0] for x in g)))
    puntaje, escala, x, y, tw, th = max(grupo, key=lambda r: r[0])
    if puntaje < 0.3 and len(grupo) < 2:
        raise SinPantalla(f'el panel de la vertical no aparece claro en la horizontal (correlación {puntaje:.2f})')
    k = 1 / escala_trabajo
    return {
        'x': int(round(x * k)), 'y': int(round(y * k)),
        'ancho': int(round(tw * k)), 'alto': int(round(th * k)),
        'escala': escala, 'correlacion': round(float(puntaje), 3), 'coincidencias': len(grupo),
    }


def medir_par(vertical, horizontal, inicio=None):
    """El registro entre las dos grabaciones. Levanta SinPantalla con el motivo si no sirven juntas.

    Sin `inicio`, las dos son la misma toma: tienen que durar lo mismo. Con
    `inicio` (segundos), la vertical es un tramo de una horizontal mas larga
    que arranca ahi, aproximado: pasa cuando se corta y se vuelve a largar solo
    la grabacion vertical mientras la horizontal sigue (el 17-11, una
    horizontal de 51 minutos cubrio dos verticales). Tiene que entrar entera.
    """
    info_v = sondear(vertical)
    info_h = sondear(horizontal)
    if info_v is None or info_h is None:
        raise SinPantalla('ffprobe no pudo leer una de las dos grabaciones')
    if (info_v['ancho'], info_v['alto']) != (ANCHO_V, ALTO_V):
        raise SinPantalla(f'la vertical es {info_v["ancho"]}x{info_v["alto"]}, no la escena vertical de OBS')
    if info_h['ancho'] <= info_h['alto']:
        raise SinPantalla(f'la gemela es {info_h["ancho"]}x{info_h["alto"]}: no es horizontal')
    if inicio is None:
        if abs(info_v['duracion'] - info_h['duracion']) > 3:
            raise SinPantalla(
                f'las dos grabaciones no duran lo mismo ({info_v["duracion"]:.1f} y {info_h["duracion"]:.1f} s): '
                'no son de la misma toma')
        base = 0.0
        duracion = min(info_v['duracion'], info_h['duracion'])
    else:
        base = float(inicio)
        if base < -3 or base + info_v['duracion'] > info_h['duracion'] + 3:
            raise SinPantalla(
                f'la vertical ({info_v["duracion"]:.1f} s) no entra en la horizontal ({info_h["duracion"]:.1f} s) '
                f'arrancando en {base:.2f} s')
        duracion = min(info_v['duracion'], info_h['duracion'] - base)
    panel_alto = medir_panel(vertical, duracion)
    nativa = medir_ventana_nativa(vertical, horizontal, panel_alto, duracion, info_h, base)
    desfase, detalle = medir_desfase(vertical, horizontal, duracion, base)
    return {
        'inicio': inicio,
        'vertical': Path(vertical).resolve().as_posix(),
        'horizontal': Path(horizontal).resolve().as_posix(),
        'huella_vertical': huella_de_archivo(vertical),
        'huella_horizontal': huella_de_archivo(horizontal),
        'horizontal_medidas': [info_h['ancho'], info_h['alto']],
        'panel_alto': panel_alto,
        'ventana_nativa': nativa,
        'desfase': round(desfase, 4),
        'desfase_detalle': detalle,
        'version': VERSION,
    }


# ------------------------------------------------------- la ventana de un clip

def componentes(mascara):
    import cv2

    cantidad, _etiquetas, datos, _centros = cv2.connectedComponentsWithStats(mascara.astype(np.uint8))
    return [tuple(int(v) for v in datos[i]) for i in range(1, cantidad)]


def interseccion(a, b):
    """La interseccion de dos cajas (x, y, ancho, alto), o None."""
    x0, y0 = max(a[0], b[0]), max(a[1], b[1])
    x1, y1 = min(a[0] + a[2], b[0] + b[2]), min(a[1] + a[3], b[1] + b[3])
    if x1 <= x0 or y1 <= y0:
        return None
    return (x0, y0, x1 - x0, y1 - y0)


def restar(caja, quitar):
    """Lo que queda de `caja` sin `quitar`, como hasta cuatro cajas."""
    corte = interseccion(caja, quitar)
    if corte is None:
        return [caja]
    x, y, w, h = caja
    cx, cy, cw, ch = corte
    partes = [
        (x, y, w, cy - y),                      # arriba
        (x, cy + ch, w, y + h - (cy + ch)),     # abajo
        (x, cy, cx - x, ch),                    # izquierda
        (cx + cw, cy, x + w - (cx + cw), ch),   # derecha
    ]
    return [p for p in partes if p[2] > 0 and p[3] > 0]


def nativa_en(par, k):
    """La ventana de la vertical en coordenadas de analisis: (x, y, ancho, alto)."""
    n = par['ventana_nativa']
    return (int(round(n['x'] / k)), int(round(n['y'] / k)), int(round(n['ancho'] / k)), int(round(n['alto'] / k)))


def cuadros_del_panel(vertical, desde, largo, fps, panel_alto, ancho, alto):
    """El panel de la pantalla de la vertical, gris, llevado a `ancho` x `alto` (la ventana de la vertical en analisis)."""
    filtro = f'fps={fps:.4f},crop={ANCHO_V}:{panel_alto}:0:0,scale={ancho}:{alto}:flags=area,format=gray'
    salida = correr(['ffmpeg', '-v', 'error', '-ss', f'{max(0.0, desde):.3f}', '-t', f'{largo:.3f}', '-i', str(vertical),
                     '-an', '-vf', filtro, '-f', 'rawvideo', '-'])
    n = len(salida.stdout) // (ancho * alto)
    if salida.returncode != 0 or n == 0:
        raise SinPantalla(f'ffmpeg no pudo leer el panel de {Path(vertical).name} entre {desde:.1f} y {desde + largo:.1f} s')
    return np.frombuffer(salida.stdout[: n * ancho * alto], np.uint8).reshape(n, alto, ancho)


def analizar_cuadros(horizontal, panel, nativa):
    """Lo que se mira de la pantalla en un tramo, a resolucion de analisis.

    `horizontal` son los cuadros de la horizontal; `panel`, los del panel de
    la vertical en los mismos instantes, a la medida de `nativa` (la ventana
    de la vertical). Devuelve (importancia, bordes, recuadros, perdidos, barra,
    motivo):

      - `recuadros`: las cajas de la camara en la horizontal (por su ruido);
      - lo que el recuadro tapa y la vertical muestra se repone con el panel
        de la vertical: la vertical recorta la pantalla cruda, sin el recuadro.
        `perdidos` es lo que el recuadro tapa fuera de la vertical, que nadie
        tiene: ahi la importancia es cero y una ventana que lo incluya lo tapa;
      - `importancia`: los bordes del cuadro mediano (texto, interfaz) y, el
        doble, lo que se mueve;
      - `bordes`: los bordes crudos, para medir si una ventana corta texto;
      - `barra`: la fila donde empieza la barra de tareas, o None;
      - `motivo`: no es None cuando la horizontal no tiene pantalla (la camara
        a cuadro lleno).
    """
    import cv2

    n = min(len(horizontal), len(panel))
    horizontal, panel = horizontal[:n], panel[:n]
    enteros = horizontal.astype(np.int16)
    if n >= 2:
        diferencias = np.abs(np.diff(enteros, axis=0))
        ruido = ((diferencias > 0) & (diferencias <= RUIDO_MAXIMO)).mean(axis=0)
    else:
        ruido = np.zeros((ALTO_A, ANCHO_A))

    camara = (ruido > RUIDO_FRACCION).astype(np.uint8)
    camara = cv2.morphologyEx(camara, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    camara = cv2.morphologyEx(camara, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    total = ANCHO_A * ALTO_A
    recuadros = []
    for x, y, ancho, alto, area in componentes(camara):
        if area > RECUADRO_MAXIMO * total:
            return None, None, [], [], None, 'la horizontal muestra la cámara a cuadro lleno en este tramo'
        if area >= RECUADRO_MINIMO * total and area >= 0.5 * ancho * alto:
            # Un poco mas grande: el borde redondeado y la sombra tambien son camara.
            x0, y0 = max(0, x - 3), max(0, y - 3)
            recuadros.append((x0, y0, min(ANCHO_A, x + ancho + 3) - x0, min(ALTO_A, y + alto + 3) - y0))

    reparados = horizontal.copy()
    perdidos = []
    nx, ny, nw, nh = nativa
    for recuadro in recuadros:
        visto = interseccion(recuadro, nativa)
        if visto is not None:
            x, y, w, h = visto
            reparados[:, y:y + h, x:x + w] = panel[:, y - ny:y - ny + h, x - nx:x - nx + w]
            perdidos.extend(restar(recuadro, visto))
        else:
            perdidos.append(recuadro)

    mediana = np.median(reparados, axis=0).astype(np.uint8)
    bordes = cv2.Canny(mediana, 40, 120) > 0
    if n >= 2:
        movimiento = (np.abs(np.diff(reparados.astype(np.int16), axis=0)) > MOVIMIENTO).mean(axis=0).astype(np.float32)
    else:
        movimiento = np.zeros((ALTO_A, ANCHO_A), np.float32)

    # La barra de tareas: una franja de abajo, quieta, con un borde parejo arriba.
    barra = None
    filas = mediana.astype(np.float32).mean(axis=1)
    desde = int(ALTO_A * 0.93)
    saltos = np.abs(np.diff(filas[desde - 1:]))
    if len(saltos):
        fila = desde + int(np.argmax(saltos))
        if saltos.max() > 6 and movimiento[fila:].mean() < 0.01 and fila < ALTO_A - 3:
            barra = fila

    importancia = cv2.blur(bordes.astype(np.float32), (9, 9)) + 2.0 * cv2.blur(movimiento, (9, 9))
    for x, y, w, h in perdidos:
        importancia[y:y + h, x:x + w] = 0
        bordes[y:y + h, x:x + w] = False
    if barra is not None:
        importancia[barra:, :] = 0
        bordes[barra:, :] = False
    return importancia, bordes, recuadros, perdidos, barra, None


def tabla_de_cortes(bordes):
    """Por columna, cuantas filas (acumuladas) cruzan esa columna con texto de los dos lados.

    Una fila "cruza" la columna x si tiene bordes a 2-6 pixeles de analisis a
    la izquierda y a la derecha: una palabra partida por el borde de la
    ventana. Una linea vertical de la interfaz justo en el borde no cuenta (sus
    bordes estan pegados a ella), ni un margen vacio.
    """
    e = bordes.astype(np.int32)
    acumulado = np.concatenate([np.zeros((e.shape[0], 1), np.int32), np.cumsum(e, axis=1)], axis=1)

    def hay(desde, hasta):
        # Bordes en las columnas [x+desde, x+hasta) para cada x.
        x = np.arange(ANCHO_A)
        a = np.clip(x + desde, 0, ANCHO_A)
        b = np.clip(x + hasta, 0, ANCHO_A)
        return (acumulado[:, b] - acumulado[:, a]) > 0

    cruza = hay(-6, -1) & hay(2, 7)
    return np.concatenate([np.zeros((1, ANCHO_A), np.int32), np.cumsum(cruza.astype(np.int32), axis=0)], axis=0)


def medidas_de_ventana(integral, cortes, total, caja, perdidos):
    """(cubierto, corte, tapado) de una ventana (x, y, ancho, alto) en coordenadas de analisis.

    `cubierto`: la fraccion de lo que importa que entra. `corte`: la fraccion
    de las filas de la ventana que su borde izquierdo o derecho parte por la
    mitad de un texto, el promedio de los dos: es "la pantalla cortada".
    `tapado`: la fraccion de la ventana que queda tapada (lo que el recuadro
    de la camara cubre y la vertical no tiene).
    """
    x, y, ancho, alto = caja
    x1, y1 = min(ANCHO_A, x + ancho), min(ALTO_A, y + alto)
    cubierto = float(integral[y1, x1] - integral[y, x1] - integral[y1, x] + integral[y, x]) / total
    filas = max(1, y1 - y)
    izquierda = float(cortes[y1, x] - cortes[y, x]) if x > 0 else 0.0
    derecha = float(cortes[y1, x1 - 1] - cortes[y, x1 - 1]) if x1 < ANCHO_A else 0.0
    corte = (izquierda + derecha) / (2 * filas)
    tapado = 0.0
    for perdido in perdidos:
        comun = interseccion(perdido, (x, y, ancho, alto))
        if comun is not None:
            tapado += comun[2] * comun[3]
    return cubierto, corte, tapado / max(1, ancho * alto)


def elegir_ventana(importancia, bordes, perdidos, barra, par):
    """La mejor ventana, en pixeles de la horizontal, y las medidas de esa y de la de la vertical.

    El puntaje de una ventana: lo que cubre, menos lo que corta texto en sus
    bordes (mucho), menos lo que queda tapado (mucho: se ve una caja), menos su
    tamano (poco: el texto se lee mas chico) y menos lo que se aparta de la
    ventana de la vertical (poco: entre dos ventanas igual de buenas, la que
    menos cambia lo que se ve).
    """
    import cv2

    ancho_h, alto_h = par['horizontal_medidas']
    k = ancho_h / ANCHO_A
    aspecto = ANCHO_V / par['panel_alto']
    alto_util = (barra * k) if barra is not None else alto_h
    integral = cv2.integral(importancia.astype(np.float64))
    total = float(integral[-1, -1])
    if total <= 0:
        raise SinPantalla('la horizontal no tiene nada legible en este tramo')
    cortes = tabla_de_cortes(bordes)

    ancho_max_h = min(ancho_h, int(alto_util * aspecto))
    ancho_min_h = min(VENTANA_MINIMA, ancho_max_h)
    a_min = int(round(ancho_min_h / k))
    a_max = int(round(ancho_max_h / k))

    nativa = nativa_en(par, k)
    centro_nativo = nativa[0] + nativa[2] / 2
    m_nativa = medidas_de_ventana(integral, cortes, total, nativa, [])

    mejor = None
    pasos = sorted(set(list(range(a_min, a_max + 1, 24)) + [a_max]))
    for ancho in pasos:
        alto = int(round(ancho / aspecto))
        tope_y = int(alto_util / k) - alto
        if tope_y < 0:
            continue
        tamano = (ancho - a_min) / max(1, a_max - a_min)
        for y in range(0, tope_y + 1, 2):
            for x in range(0, ANCHO_A - ancho + 1, 2):
                cubierto, corte, tapado = medidas_de_ventana(integral, cortes, total, (x, y, ancho, alto), perdidos)
                distancia = abs(x + ancho / 2 - centro_nativo) / ANCHO_A
                p = (cubierto - PESO_CORTE * corte - PESO_TAPADO * tapado - PESO_TAMANO * tamano
                     - PESO_DISTANCIA * distancia)
                if mejor is None or p > mejor[0]:
                    mejor = (p, (cubierto, corte, tapado), x, y, ancho, alto)
    if mejor is None:
        raise SinPantalla('no entra ninguna ventana con la proporción del panel')
    _p, m_nueva, x, y, ancho, alto = mejor

    def par_(valor):
        # A pixeles de la horizontal, en pares: el recorte cae sobre la grilla del croma.
        return int(round(valor * k / 2)) * 2
    ventana = {'x': par_(x), 'y': par_(y), 'ancho': par_(ancho), 'alto': par_(alto)}
    ventana['ancho'] = min(ventana['ancho'], ancho_h - ventana['x'])
    ventana['alto'] = min(ventana['alto'], int(alto_util) - ventana['y'])

    def redondo(m):
        return {'cubierto': round(m[0], 3), 'corte': round(m[1], 3), 'tapado': round(m[2], 3)}
    return ventana, redondo(m_nueva), redondo(m_nativa)


def a_horizontal(caja, k):
    """Una caja de analisis a pixeles de la horizontal, en pares."""
    x, y, w, h = caja
    x0, y0 = int(x * k) // 2 * 2, int(y * k) // 2 * 2
    x1, y1 = int(np.ceil((x + w) * k / 2)) * 2, int(np.ceil((y + h) * k / 2)) * 2
    return {'x': x0, 'y': y0, 'ancho': x1 - x0, 'alto': y1 - y0}


def parches_de(recuadros, par, k):
    """Lo que el recuadro de la camara tapa y la vertical muestra, en pixeles de la horizontal, en pares.

    Cada parche se repone, al montar, con el panel de la vertical llevado a la
    escala de la horizontal.
    """
    n = par['ventana_nativa']
    nativa = (n['x'], n['y'], n['ancho'], n['alto'])
    parches = []
    for recuadro in recuadros:
        caja = a_horizontal(recuadro, k)
        visto = interseccion((caja['x'], caja['y'], caja['ancho'], caja['alto']), nativa)
        if visto is None:
            continue
        x, y, w, h = visto
        x0, y0 = (x + 1) // 2 * 2, (y + 1) // 2 * 2
        x1, y1 = (x + w) // 2 * 2, (y + h) // 2 * 2
        if x1 - x0 >= 4 and y1 - y0 >= 4:
            parches.append({'x': x0, 'y': y0, 'ancho': x1 - x0, 'alto': y1 - y0})
    return parches


def relleno_de(horizontal, segundo, caja_a, ventana, k):
    """El color del fondo alrededor de una caja (en analisis), dentro de la ventana: '#rrggbb'."""
    color = cuadro_color(horizontal, segundo, ANCHO_A, ALTO_A).astype(np.float32)
    rx, ry, rw, rh = caja_a
    vx, vy = int(ventana['x'] / k), int(ventana['y'] / k)
    vw, vh = int(ventana['ancho'] / k), int(ventana['alto'] / k)
    anillo = np.zeros((ALTO_A, ANCHO_A), bool)
    margen = 10
    anillo[max(0, ry - margen):ry + rh + margen, max(0, rx - margen):rx + rw + margen] = True
    anillo[ry:ry + rh, rx:rx + rw] = False
    dentro = np.zeros_like(anillo)
    dentro[vy:vy + vh, vx:vx + vw] = True
    zona = anillo & dentro
    muestras = color[zona] if zona.any() else color[dentro]
    r, g, b = (int(v) for v in np.median(muestras, axis=0))
    return f'#{r:02x}{g:02x}{b:02x}'


def tapas_de(perdidos, ventana, k, horizontal, segundo):
    """Lo que la ventana muestra de la camara y nadie mas tiene, en pixeles de la ventana, con su color."""
    tapas = []
    caja_v = (ventana['x'], ventana['y'], ventana['ancho'], ventana['alto'])
    for perdido in perdidos:
        caja = a_horizontal(perdido, k)
        comun = interseccion((caja['x'], caja['y'], caja['ancho'], caja['alto']), caja_v)
        if comun is None:
            continue
        x, y, w, h = comun
        tapas.append({
            'x': x - ventana['x'], 'y': y - ventana['y'], 'ancho': w, 'alto': h,
            'color': relleno_de(horizontal, segundo, perdido, ventana, k),
        })
    return tapas


def huella_de_rangos(rangos):
    material = json.dumps({'version': VERSION, 'rangos': [[round(a, 2), round(b, 2)] for a, b in rangos]})
    return hashlib.sha256(material.encode('utf-8')).hexdigest()[:16]


def analizar_clip(par, rangos, pedido=None):
    """La ventana de un clip: dict para pantalla.json. `rangos` en segundos de la vertical.

    `pedido` es el `encuadre` del momento: None (que decida esto), 'vertical'
    o 'pantalla'.
    """
    horizontal = par['horizontal']
    desfase = par['desfase']
    k = par['horizontal_medidas'][0] / ANCHO_A
    nativa = nativa_en(par, k)
    duracion = sum(b - a for a, b in rangos)
    fps = min(2.0, max(CUADROS_POR_SEGUNDO, 20.0 / max(duracion, 1.0)))
    if duracion * fps > CUADROS_MAXIMOS:
        fps = CUADROS_MAXIMOS / duracion
    pilas_h, pilas_v = [], []
    for a, b in rangos:
        h = cuadros_de_tramo(horizontal, a + desfase, b - a, fps)
        v = cuadros_del_panel(par['vertical'], a, b - a, fps, par['panel_alto'], nativa[2], nativa[3])
        n = min(len(h), len(v))
        pilas_h.append(h[:n])
        pilas_v.append(v[:n])
    cuadros_h = np.concatenate(pilas_h, axis=0)
    cuadros_v = np.concatenate(pilas_v, axis=0)
    importancia, bordes, recuadros, perdidos, barra, motivo = analizar_cuadros(cuadros_h, cuadros_v, nativa)
    base = {'huella_rangos': huella_de_rangos(rangos), 'pedido': pedido, 'cuadros': int(len(cuadros_h))}
    if motivo is not None:
        return {**base, 'modo': 'vertical', 'motivo': motivo}
    ventana, nueva, vertical = elegir_ventana(importancia, bordes, perdidos, barra, par)
    medio = rangos[0][0] + desfase + (rangos[0][1] - rangos[0][0]) / 2
    resultado = {
        **base,
        'ventana': ventana,
        'recuadros': [a_horizontal(r, k) for r in recuadros],
        'barra_de_tareas': int(barra * k) if barra is not None else None,
        'nueva': nueva,
        'vertical': vertical,
    }
    corta = vertical['corte'] >= CORTE_MINIMO
    mejora = nueva['cubierto'] - vertical['cubierto'] >= MEJORA_MINIMA
    no_empeora = nueva['corte'] <= max(vertical['corte'], 0.02) and nueva['cubierto'] >= vertical['cubierto'] - 0.02
    if pedido == 'vertical':
        return {**resultado, 'modo': 'vertical', 'motivo': 'el momento pide la vertical tal cual'}
    if pedido != 'pantalla':
        if not (corta or mejora):
            return {**resultado, 'modo': 'vertical',
                    'motivo': (f'la vertical ya muestra la pantalla (parte el texto en {vertical["corte"]:.0%} de las '
                               f'filas y cubre {vertical["cubierto"]:.0%} de lo que importa, contra '
                               f'{nueva["cubierto"]:.0%})')}
        if not no_empeora:
            return {**resultado, 'modo': 'vertical',
                    'motivo': ('la vertical corta la pantalla y ninguna ventana de la horizontal lo arregla sin '
                               'perder lo que se ve')}
    resultado['parches'] = parches_de(recuadros, par, k)
    resultado['tapas'] = tapas_de(perdidos, ventana, k, horizontal, medio)
    if pedido == 'pantalla':
        motivo = 'el momento pide la pantalla de la horizontal'
    else:
        motivo = (f'la vertical corta la pantalla: parte el texto en {vertical["corte"]:.0%} de las filas y cubre '
                  f'{vertical["cubierto"]:.0%} de lo que importa; la ventana nueva corta {nueva["corte"]:.0%} y '
                  f'cubre {nueva["cubierto"]:.0%}')
    return {**resultado, 'modo': 'pantalla', 'motivo': motivo}


# ------------------------------------------------------ lo que la edicion tapo

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import studio_config  # noqa: E402  the root and workspace/ of the studio

RAIZ = studio_config.ROOT
EDITAR = studio_config.WORKSPACE / 'editar'


def misma_ruta(a, b):
    return Path(a).as_posix().lower() == Path(b).as_posix().lower()


def tapados_de_edicion(horizontal):
    """Los parches que la edicion del video largo puso sobre esta grabacion horizontal.

    `editar/<slug>/trabajo.json` nombra las grabaciones del video largo y
    `cortes.json`, en el mismo orden, los parches de cada una: una zona de la
    pantalla (en pixeles de la horizontal) tapada con blur u opaco entre dos
    segundos de la grabacion, porque mostraba un dato que no puede salir. La
    vertical no los lleva (`sacar-clips`, paso 1). Devuelve
    [{desde, hasta, x, y, ancho, alto, tipo, motivo}] o [].
    """
    if not EDITAR.is_dir():
        return []
    for carpeta in sorted(EDITAR.iterdir()):
        trabajo = carpeta / 'trabajo.json'
        if not trabajo.is_file():
            continue
        try:
            archivos = json.loads(trabajo.read_text(encoding='utf-8-sig')).get('archivos') or []
            indice = next((i for i, a in enumerate(archivos) if misma_ruta(a.get('ruta', ''), horizontal)), None)
            if indice is None:
                continue
            cortes = json.loads((carpeta / 'cortes.json').read_text(encoding='utf-8-sig'))
            crudos = (cortes.get('archivos') or [])[indice].get('parches') or []
        except (OSError, ValueError, IndexError, AttributeError):
            continue
        tapados = []
        for p in crudos:
            try:
                tapados.append({
                    'desde': float(p['desde']), 'hasta': float(p['hasta']),
                    'x': int(p['x']), 'y': int(p['y']), 'ancho': int(p['ancho']), 'alto': int(p['alto']),
                    'tipo': 'opaco' if p.get('tipo') == 'opaco' else 'blur', 'motivo': str(p.get('motivo') or ''),
                })
            except (KeyError, TypeError, ValueError):
                continue
        return tapados
    return []


def tapados_del_clip(tapados, rangos, desfase):
    """Los parches que caen en los tramos de un clip (segundos de la vertical; los parches van en los de la horizontal)."""
    return [t for t in tapados if any(t['desde'] < b + desfase and t['hasta'] > a + desfase for a, b in rangos)]


def tapados_en_vertical(par, tapados):
    """Los parches llevados al panel de la vertical: su zona dentro de la ventana de la vertical, a la escala del panel.

    Los que caen fuera de lo que muestra la vertical no hacen falta: la
    vertical no los ve. El tiempo pasa a segundos de la vertical.
    """
    n = par['ventana_nativa']
    panel = par['panel_alto']
    ex, ey = ANCHO_V / n['ancho'], panel / n['alto']
    salida = []
    for t in tapados:
        comun = interseccion((t['x'], t['y'], t['ancho'], t['alto']), (n['x'], n['y'], n['ancho'], n['alto']))
        if comun is None:
            continue
        x, y, w, h = comun
        xv, yv = int((x - n['x']) * ex) // 2 * 2, int((y - n['y']) * ey) // 2 * 2
        wv = min(ANCHO_V - xv, max(4, int(np.ceil(w * ex / 2)) * 2))
        hv = min(panel - yv, max(4, int(np.ceil(h * ey / 2)) * 2))
        salida.append({**t, 'x': xv, 'y': yv, 'ancho': wv, 'alto': hv,
                       'desde': t['desde'] - par['desfase'], 'hasta': t['hasta'] - par['desfase']})
    return salida


def cadena_tapados(entrada, salida, tapados, inicio, largo, prefijo):
    """Las partes del filter_complex que tapan los parches de un tramo: blur (u opaco) en su zona y su tiempo.

    `inicio` es el segundo (de la escala de tiempo de `tapados`) donde arranca
    el tramo, que en el filtro es t=0; `largo`, lo que dura. Devuelve las
    partes; si ningun parche cae en el tramo, un `null` de `entrada` a `salida`.
    """
    activos = []
    for t in tapados:
        t0, t1 = max(0.0, t['desde'] - inicio), min(largo + 1.0, t['hasta'] - inicio)
        if t1 > 0 and t0 < largo + 1.0:
            activos.append((t, t0, t1))
    if not activos:
        return [f'[{entrada}]null[{salida}]']
    partes = []
    actual = entrada
    for j, (t, t0, t1) in enumerate(activos):
        siguiente = salida if j == len(activos) - 1 else f'{prefijo}t{j}'
        x, y = t['x'] // 2 * 2, t['y'] // 2 * 2
        w, h = max(4, t['ancho'] // 2 * 2), max(4, t['alto'] // 2 * 2)
        cuando = f"enable='between(t,{t0:.3f},{t1:.3f})'"
        if t['tipo'] == 'opaco':
            partes.append(f'[{actual}]drawbox=x={x}:y={y}:w={w}:h={h}:color=0x101010@1:t=fill:{cuando}[{siguiente}]')
        else:
            radio = max(2, min(24, min(w, h) // 4))
            partes.append(f'[{actual}]split=2[{prefijo}a{j}][{prefijo}b{j}]')
            partes.append(f'[{prefijo}b{j}]crop={w}:{h}:{x}:{y},boxblur={radio}:3[{prefijo}c{j}]')
            partes.append(f'[{prefijo}a{j}][{prefijo}c{j}]overlay={x}:{y}:{cuando}[{siguiente}]')
        actual = siguiente
    return partes


def firma_de(tapados):
    return hashlib.sha256(json.dumps(tapados, sort_keys=True).encode('utf-8')).hexdigest()[:16]


# ------------------------------------------------------------ para montar.py

def leer(carpeta):
    """pantalla.json de una carpeta de clips, o None."""
    ruta = Path(carpeta) / ARCHIVO
    if not ruta.exists():
        return None
    try:
        return json.loads(ruta.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None


def para_el_clip(datos, numero, rangos):
    """({'par', 'clip'}, None) para montar un clip con la pantalla de la horizontal, o (None, motivo).

    Solo cuando pantalla.json tiene la ventana de ESOS tramos (su huella) y
    dice `pantalla`. Cualquier otra cosa monta la vertical como siempre.
    """
    if not datos or not datos.get('par'):
        return None, (datos or {}).get('motivo')
    clip = (datos.get('clips') or {}).get(str(numero))
    if not clip:
        return None, 'sin analizar'
    if clip.get('huella_rangos') != huella_de_rangos(rangos):
        return None, 'los tramos cambiaron desde que se analizo la pantalla'
    if clip.get('modo') != 'pantalla' or not clip.get('ventana'):
        return None, clip.get('motivo')
    par = datos['par']
    fuente = clip.get('fuente')
    if fuente:
        # El panel sale de un video propio del clip (ver fuente_de_momento): montar.py lo abre como si fuera la
        # horizontal, con su desfase y su huella.
        if not Path(fuente['video']).is_file():
            return None, f'no esta el video del panel {fuente["video"]}'
        par = {**par, 'horizontal': fuente['video'], 'desfase': fuente['desfase'], 'huella_horizontal': fuente['huella']}
    elif not Path(par['horizontal']).is_file():
        return None, f'no esta la horizontal {par["horizontal"]}'
    return {'par': par, 'clip': clip}, None


def fuente_de_momento(momento, carpeta, panel_alto, rangos):
    """El clip de pantalla.json para un momento que trae su propio video de panel, o None.

    `"encuadre": {"video": "<mp4>", "desfase": <s>}` en el momento: el panel de
    arriba sale entero de ese video, ya a la medida del panel (1080 x el alto
    del panel), en lugar de una ventana de la horizontal. `desfase` lleva un
    segundo de la vertical a ese video, como el del par. Sirve para poner la
    presentacion renderizada desde su HTML, limpia y sin el recuadro de la
    camara encima. La ruta puede ser relativa a la carpeta del plan.
    """
    pedido = momento.get('encuadre')
    if not isinstance(pedido, dict) or not pedido.get('video'):
        return None
    video = Path(pedido['video'])
    if not video.is_absolute():
        video = carpeta / video
    info = sondear(video) if video.is_file() else None
    if info is None:
        raise SinPantalla(f'no se puede leer el video del panel {video}')
    # Un alto par de mas se acepta: yuv420p no se encodea con alto impar, y la ventana toma las filas de arriba.
    if info['ancho'] != ANCHO_V or info['alto'] not in (panel_alto, panel_alto + 1):
        raise SinPantalla(f'el video del panel mide {info["ancho"]}x{info["alto"]}, no {ANCHO_V}x{panel_alto}')
    desfase = float(pedido.get('desfase', 0.0))
    # Los tramos tienen que caer adentro del video (con el segundo de aire que montar.py abre de mas).
    if any(a + desfase < -0.05 or b + desfase > info['duracion'] + 0.05 for a, b in rangos):
        raise SinPantalla(f'{video.name} no cubre los tramos del clip: hay que volver a armarlo')
    return {
        'huella_rangos': huella_de_rangos(rangos), 'pedido': 'video', 'modo': 'pantalla',
        'motivo': f'el panel sale de {video.name}',
        'ventana': {'x': 0, 'y': 0, 'ancho': ANCHO_V, 'alto': panel_alto},
        'fuente': {'video': video.resolve().as_posix(), 'desfase': desfase, 'huella': huella_de_archivo(video)},
    }


def tapados_para_vertical(datos, numero, rangos):
    """Los parches de la edicion que la vertical muestra en un clip montado sin la horizontal, o []."""
    if not datos or not datos.get('par'):
        return []
    clip = (datos.get('clips') or {}).get(str(numero))
    if not clip or clip.get('huella_rangos') != huella_de_rangos(rangos) or clip.get('modo') == 'pantalla':
        return []
    return clip.get('tapados_vertical') or []


def cadena_compuesta(i, entrada_v, entrada_h, arranca_v, termina_v, arranca_h, termina_h, cuarto, fps, escala_v,
                     rango_h, compuesto, inicio_h=0.0, largo=0.0):
    """Las partes del filter_complex de un tramo con la pantalla de la horizontal. Devuelve (partes, etiqueta).

    La imagen de la vertical sale como siempre (`escala_v` la lleva a 1080x1920).
    La horizontal se recorta con los mismos tiempos (corridos el desfase, que
    montar.py ya aplico al abrir su input), se lleva al rango limitado, se le
    reponen con la vertical los parches que tapaba el recuadro de la camara, se
    recorta la ventana, se tapa lo que nadie tiene y se escala a la medida del
    panel. Despues se pone encima del panel de la vertical: la camara de abajo
    queda como estaba. `inicio_h` es el segundo de la horizontal donde arranca el
    tramo y `largo` lo que dura: con eso se tapan, a su tiempo, los parches de la
    edicion (`tapados`).
    """
    par, clip = compuesto['par'], compuesto['clip']
    n = par['ventana_nativa']
    panel = par['panel_alto']
    ventana = clip['ventana']
    parches = clip.get('parches') or []
    tiempo = f'setpts=PTS-STARTPTS+{cuarto:.6f}/TB,fps={fps},setpts=PTS-STARTPTS'
    partes = []
    base_v = f'vb{i}'
    if parches:
        partes.append(f'[{entrada_v}]trim={arranca_v:.4f}:{termina_v:.4f},{tiempo},{escala_v},'
                      f'split={len(parches) + 1}[{base_v}]' + ''.join(f'[vp{i}_{j}]' for j in range(len(parches))))
    else:
        partes.append(f'[{entrada_v}]trim={arranca_v:.4f}:{termina_v:.4f},{tiempo},{escala_v}[{base_v}]')
    partes.append(f'[{entrada_h}]trim={max(0.0, arranca_h):.4f}:{termina_h:.4f},{tiempo},'
                  f'scale=w=iw:h=ih:in_range={rango_h}:out_range=limited,format=yuv420p[h{i}_0]')
    actual = f'h{i}_0'
    for j, parche in enumerate(parches):
        # El parche en pixeles de la vertical: su lugar dentro de la ventana de la vertical, a la escala del panel.
        ex, ey = ANCHO_V / n['ancho'], panel / n['alto']
        xv = int(round((parche['x'] - n['x']) * ex / 2)) * 2
        yv = int(round((parche['y'] - n['y']) * ey / 2)) * 2
        wv = max(2, int(round(parche['ancho'] * ex / 2)) * 2)
        hv = max(2, int(round(parche['alto'] * ey / 2)) * 2)
        wv, hv = min(wv, ANCHO_V - xv), min(hv, panel - yv)
        partes.append(f'[vp{i}_{j}]crop={wv}:{hv}:{xv}:{yv},scale={parche["ancho"]}:{parche["alto"]}:flags=lanczos,'
                      f'format=yuv420p[pa{i}_{j}]')
        siguiente = f'h{i}_{j + 1}'
        partes.append(f'[{actual}][pa{i}_{j}]overlay={parche["x"]}:{parche["y"]}[{siguiente}]')
        actual = siguiente
    tapados = clip.get('tapados') or []
    if tapados:
        # Lo que la edicion del video largo tapo, tapado igual: la ventana puede mostrar lo que la vertical no.
        partes.extend(cadena_tapados(actual, f'h{i}_tap', tapados, inicio_h, largo, f'k{i}'))
        actual = f'h{i}_tap'
    recorte = f'crop={ventana["ancho"]}:{ventana["alto"]}:{ventana["x"]}:{ventana["y"]}'
    for tapa in clip.get('tapas') or []:
        recorte += (f',drawbox=x={tapa["x"]}:y={tapa["y"]}:w={tapa["ancho"]}:h={tapa["alto"]}:'
                    f'color=0x{tapa["color"].lstrip("#")}@1:t=fill')
    partes.append(f'[{actual}]{recorte},scale={ANCHO_V}:{panel}:flags=lanczos,setsar=1,format=yuv420p[hp{i}]')
    partes.append(f'[{base_v}][hp{i}]overlay=0:0:shortest=1[v{i}]')
    return partes, f'v{i}'


# ------------------------------------------------------------------ la hoja

def compuesto_en(par, clip, segundo):
    """El cuadro arreglado en un segundo de la vertical, como numpy RGB 1080x1920 (o la vertical, sin ventana)."""
    import cv2

    vertical = cuadro_color(par['vertical'], segundo, ANCHO_V, ALTO_V).copy()
    if clip.get('modo') != 'pantalla':
        return vertical
    fuente = clip.get('fuente')
    if fuente:
        panel = par['panel_alto']
        vertical[:panel] = cuadro_color(fuente['video'], max(0.0, segundo + fuente['desfase']), ANCHO_V, panel)
        return vertical
    ancho_h, alto_h = par['horizontal_medidas']
    horizontal = cuadro_color(par['horizontal'], segundo + par['desfase'], ancho_h, alto_h).copy()
    n = par['ventana_nativa']
    panel = par['panel_alto']
    escalado = cv2.resize(vertical[:panel], (n['ancho'], n['alto']), interpolation=cv2.INTER_LANCZOS4)
    for parche in clip.get('parches') or []:
        x, y, w, h = parche['x'], parche['y'], parche['ancho'], parche['alto']
        horizontal[y:y + h, x:x + w] = escalado[y - n['y']:y - n['y'] + h, x - n['x']:x - n['x'] + w]
    v = clip['ventana']
    recorte = horizontal[v['y']:v['y'] + v['alto'], v['x']:v['x'] + v['ancho']].copy()
    for tapa in clip.get('tapas') or []:
        color = tuple(int(tapa['color'][i:i + 2], 16) for i in (1, 3, 5))
        recorte[tapa['y']:tapa['y'] + tapa['alto'], tapa['x']:tapa['x'] + tapa['ancho']] = color
    arreglo = vertical.copy()
    arreglo[:panel] = cv2.resize(recorte, (ANCHO_V, panel), interpolation=cv2.INTER_AREA)
    return arreglo


def hoja(par, clip, rangos, destino):
    """La vertical y el arreglo lado a lado, en el medio del clip, para mirarlo."""
    import cv2

    segundo = rangos[0][0] + (rangos[0][1] - rangos[0][0]) / 2
    vertical = cuadro_color(par['vertical'], segundo, ANCHO_V, ALTO_V)
    arreglo = compuesto_en(par, clip, segundo)
    lado = np.concatenate([vertical, np.full((ALTO_V, 24, 3), 255, np.uint8), arreglo], axis=1)
    chica = cv2.resize(lado, (lado.shape[1] // 2, lado.shape[0] // 2), interpolation=cv2.INTER_AREA)
    cv2.imwrite(str(destino), cv2.cvtColor(chica, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 85])


# --------------------------------------------------------- la escena del clip

def huella_de_escena(rangos):
    material = json.dumps({'escena': VERSION_ESCENA, 'rangos': [[round(a, 2), round(b, 2)] for a, b in rangos]})
    return hashlib.sha256(material.encode('utf-8')).hexdigest()[:16]


def medir_escena(vertical, info, rangos):
    """La escena de un clip para pantalla.json: {escena, camara? | escena_motivo?, huella_escena}.

    `info` es sondear() de la vertical, o None si no se pudo leer. Un fallo de
    la medida no frena el analisis de la pantalla: queda como motivo, a la
    vista, y el clip no sugiere estilo.
    """
    huella = {'huella_escena': huella_de_escena(rangos)}
    if info is None:
        return {'escena': None, 'escena_motivo': f'ffprobe no pudo leer {Path(vertical).name}', **huella}
    # Se importa aca y no arriba: montar.py importa este modulo y nunca mide la escena.
    carpeta_trailer = str(Path(__file__).resolve().parents[1] / 'trailer')
    if carpeta_trailer not in sys.path:
        sys.path.insert(0, carpeta_trailer)
    import trailer  # noqa: PLC0415  la escena de reel.py fuente, en un solo lugar (un solo motor por tarea)

    try:
        medida = trailer.escena_de(vertical, info, rangos)
    except Exception as error:  # noqa: BLE001  cualquier fallo queda como motivo: la escena no frena la pantalla
        return {'escena': None, 'escena_motivo': f'no se pudo medir la escena: {error}'[:300], **huella}
    if medida['toma'] == 'camara':
        cara = medida['cara']
        camara = {'imagen': medida['imagen'], 'cara_x': cara[0] if cara else None,
                  'menton_y': cara[1] if cara else None}
        return {'escena': 'camara', 'camara': camara, **huella}
    if medida['toma'] == 'pantalla':
        return {'escena': 'pantalla', **huella}
    return {'escena': None,
            'escena_motivo': ('la imagen ocupa el cuadro y no se midió la cara: no se sabe si es la cámara sola o la '
                              'pantalla con la cámara'),
            **huella}


def escena_vigente(previo, vertical, info, rangos):
    """La escena de un clip: la de `previo` si se midio sobre los mismos tramos; si no, medida ahora."""
    if previo and previo.get('huella_escena') == huella_de_escena(rangos):
        return {clave: previo[clave] for clave in CLAVES_ESCENA if clave in previo}
    return medir_escena(vertical, info, rangos)


def con_escena(clip, escena):
    """El clip de pantalla.json con su escena: las claves viejas de la escena se reemplazan, el resto queda."""
    return {**{c: v for c, v in clip.items() if c not in CLAVES_ESCENA}, **escena}


def solo_escenas(datos):
    """La escena de cada clip de un pantalla.json anterior, sin su ventana: lo que vale sin la horizontal."""
    salida = {}
    for numero, clip in ((datos or {}).get('clips') or {}).items():
        escena = {clave: clip[clave] for clave in CLAVES_ESCENA if clave in clip}
        if escena:
            salida[numero] = escena
    return salida


def decir_escena(numero, clip):
    if clip.get('escena') == 'camara':
        camara = clip.get('camara') or {}
        imagen = camara.get('imagen') or {}
        cara = (f'cara x={camara["cara_x"]}, mentón y={camara["menton_y"]}' if camara.get('cara_x') is not None
                else 'sin la cara medida')
        detalle = f'la cámara sola, imagen {imagen.get("ancho")}x{imagen.get("alto")} en y={imagen.get("y")}; {cara}'
    elif clip.get('escena') == 'pantalla':
        detalle = 'la pantalla arriba y la cámara abajo'
    else:
        detalle = f'sin escena: {clip.get("escena_motivo")}'
    print(f'[{numero}] escena: {detalle}', file=sys.stderr)


def medir_escenas(datos, vertical, elegidos, carpeta, rehacer=False):
    """La escena de los clips `elegidos` [(numero, momento)], en datos['clips'], guardando despues de cada uno.

    Con un par medido, solo los clips que ya tienen su ventana: un clip sin
    ella no gana una entrada nueva por la escena.
    """
    info = sondear(vertical)
    for numero, momento in elegidos:
        clave = str(numero)
        previo = datos['clips'].get(clave)
        if datos.get('par') and previo is None:
            print(f'[{numero}] sin la ventana de la pantalla: corré pantalla.py sin --solo-escena', file=sys.stderr)
            continue
        rangos = rangos_del_momento(momento)
        escena = escena_vigente(None if rehacer else previo, vertical, info, rangos)
        datos['clips'][clave] = con_escena(previo or {}, escena)
        guardar(carpeta, datos)
        decir_escena(numero, datos['clips'][clave])


# ------------------------------------------------------------------- main

def rangos_del_momento(momento):
    """Los rangos de la vertical de un momento del plan (tramos, o inicio-fin)."""
    tramos = momento.get('tramos')
    if tramos:
        return [(float(a), float(b)) for a, b in tramos]
    return [(float(momento['inicio']), float(momento['fin']))]


def guardar(carpeta, datos):
    ruta = Path(carpeta) / ARCHIVO
    temporal = ruta.with_name(ruta.name + '.tmp')
    temporal.write_text(json.dumps(datos, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    reemplazar(temporal, ruta)


def rangos_montados(carpeta, numero):
    """Los tramos que montar.py uso para el clip, si ya se monto: son los que se ven."""
    try:
        montaje = json.loads((Path(carpeta) / 'montaje.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None
    for clip in montaje.get('clips', []):
        if clip.get('numero') == numero and clip.get('tramos'):
            return [(float(a), float(b)) for a, b in clip['tramos']]
    return None


def main():
    parser = argparse.ArgumentParser(description='Elige la ventana de la grabacion horizontal para el panel de cada clip.')
    parser.add_argument('--plan', required=True, help='momentos.json')
    parser.add_argument('--horizontal', default=None,
                        help='La grabacion horizontal (default: la del plan, "horizontal.ruta", o la gemela por el nombre)')
    parser.add_argument('--inicio', type=float, default=None,
                        help='Segundo de la horizontal donde arranca la vertical, si es un tramo de una horizontal mas '
                             'larga (default: el del plan, "horizontal.inicio"; sin el, las dos son la misma toma)')
    parser.add_argument('--momento', type=int, action='append', default=None, help='Solo estos momentos. Repetible')
    parser.add_argument('--rehacer', action='store_true', help='Vuelve a medir el par y todas las ventanas')
    parser.add_argument('--hoja', action='store_true', help='Deja pantalla-NN.jpg con la vertical y el arreglo')
    parser.add_argument('--solo-escena', action='store_true',
                        help='Mide solo la escena de cada clip, sin tocar el par ni las ventanas')
    args = parser.parse_args()

    plan_ruta = Path(args.plan)
    plan = json.loads(plan_ruta.read_text(encoding='utf-8'))
    carpeta = plan_ruta.parent
    vertical = Path(plan.get('video', ''))
    if not vertical.is_file():
        print(f'El plan apunta a un video que no existe: {vertical}', file=sys.stderr)
        return 1

    elegidos = [(numero, momento) for numero, momento in enumerate(plan.get('momentos', []), start=1)
                if (not args.momento or numero in args.momento) and momento.get('incluido') is not False]

    if args.solo_escena:
        # Solo la escena: el par, las ventanas y los parches quedan como estan.
        actual = leer(carpeta)
        if actual is None and (carpeta / ARCHIVO).exists():
            print(f'No se puede leer {carpeta / ARCHIVO}: no se toca.', file=sys.stderr)
            return 1
        datos = actual or {'par': None, 'motivo': None, 'clips': {}}
        datos['clips'] = datos.get('clips') or {}
        medir_escenas(datos, vertical, elegidos, carpeta, rehacer=args.rehacer)
        guardar(carpeta, datos)
        return 0

    previo = None if args.rehacer else leer(carpeta)
    # El plan puede fijar la horizontal y donde arranca la vertical en ella: lo leen igual el panel y la terminal.
    del_plan = plan.get('horizontal') if isinstance(plan.get('horizontal'), dict) else {}
    ruta_h = args.horizontal or del_plan.get('ruta')
    inicio = args.inicio if args.inicio is not None else del_plan.get('inicio')
    if inicio is not None and not isinstance(inicio, (int, float)):
        print(f'"horizontal.inicio" del plan tiene que ser un numero de segundos: {inicio!r}', file=sys.stderr)
        return 1
    horizontal = Path(ruta_h) if ruta_h else horizontal_de(vertical)
    if horizontal is None or not horizontal.is_file():
        datos = {'par': None, 'motivo': f'no hay grabación horizontal gemela de {vertical.name}',
                 'clips': solo_escenas(previo)}
        guardar(carpeta, datos)
        print(f'Sin grabación horizontal gemela de {vertical.name}: los clips se montan con la vertical tal cual.',
              file=sys.stderr)
        medir_escenas(datos, vertical, elegidos, carpeta)
        return 0

    par = (previo or {}).get('par')
    vigente = (par and par.get('version') == VERSION and par.get('horizontal') == horizontal.resolve().as_posix()
               and par.get('inicio') == inicio
               and par.get('huella_vertical') == huella_de_archivo(vertical)
               and par.get('huella_horizontal') == huella_de_archivo(horizontal))
    clips_previos = (previo or {}).get('clips') or {}
    if not vigente:
        print(f'Midiendo el par: {vertical.name} con {horizontal.name}...', file=sys.stderr)
        try:
            par = medir_par(vertical, horizontal) if inicio is None else medir_par(vertical, horizontal, inicio)
        except SinPantalla as motivo:
            datos = {'par': None, 'motivo': str(motivo), 'clips': solo_escenas(previo)}
            guardar(carpeta, datos)
            print(f'La horizontal no sirve: {motivo}. Los clips se montan con la vertical tal cual.', file=sys.stderr)
            medir_escenas(datos, vertical, elegidos, carpeta)
            return 0
        # Un par nuevo vuelve a medir todas las ventanas; la escena no depende de la horizontal y se conserva.
        clips_previos = solo_escenas(previo)
        n = par['ventana_nativa']
        print(f'  la vertical muestra x {n["x"]}-{n["x"] + n["ancho"]}, y {n["y"]}-{n["y"] + n["alto"]} de la '
              f'horizontal (escala {n["escala"]}, correlacion {n["correlacion"]}); panel de {par["panel_alto"]} px; '
              f'desfase {par["desfase"] * 1000:+.0f} ms', file=sys.stderr)

    datos = {'par': par, 'motivo': None, 'clips': dict(clips_previos)}
    tapados_todos = tapados_de_edicion(horizontal)
    if tapados_todos:
        print(f'La edicion del video largo tiene {len(tapados_todos)} parche(s) sobre {horizontal.name}.', file=sys.stderr)
    info_vertical = sondear(vertical)
    for numero, momento in elegidos:
        # Los tramos que se ven: los del montaje si el clip ya se monto con este plan; si no, los del plan.
        rangos = rangos_del_momento(momento)
        pedido = momento.get('encuadre') if momento.get('encuadre') in ('vertical', 'pantalla') else None
        previo_clip = datos['clips'].get(str(numero))
        try:
            propio = fuente_de_momento(momento, carpeta, par['panel_alto'], rangos)
        except SinPantalla as motivo:
            # Sin el video propio, la ventana de la horizontal: la pantalla sale entera aunque no tan limpia.
            print(f'[{numero}] el video propio del panel no sirve ({motivo}): se elige la ventana de la horizontal',
                  file=sys.stderr)
            propio = None
            if previo_clip and previo_clip.get('fuente'):
                previo_clip = None
        if propio is not None:
            datos['clips'][str(numero)] = propio
            guardar(carpeta, datos)
            print(f'[{numero}] {propio["modo"]}: {propio["motivo"]}', file=sys.stderr)
        elif (previo_clip and previo_clip.get('huella_rangos') == huella_de_rangos(rangos)
                and previo_clip.get('pedido') == pedido):
            print(f'[{numero}] sin cambios: {previo_clip.get("modo")} ({previo_clip.get("motivo")})', file=sys.stderr)
        else:
            try:
                clip = analizar_clip(par, rangos, pedido)
            except SinPantalla as motivo:
                clip = {'huella_rangos': huella_de_rangos(rangos), 'pedido': pedido, 'modo': 'vertical',
                        'motivo': str(motivo)}
            datos['clips'][str(numero)] = clip
            guardar(carpeta, datos)
            ventana = clip.get('ventana')
            detalle = (f' ventana x {ventana["x"]} y {ventana["y"]} {ventana["ancho"]}x{ventana["alto"]}'
                       if clip['modo'] == 'pantalla' and ventana else '')
            print(f'[{numero}] {clip["modo"]}: {clip["motivo"]}{detalle}', file=sys.stderr)
        # La escena, fuera de la huella de la ventana: la que ya estaba si los tramos no cambiaron.
        escena = escena_vigente(previo_clip, vertical, info_vertical, rangos)
        datos['clips'][str(numero)] = con_escena(datos['clips'][str(numero)], escena)
        decir_escena(numero, datos['clips'][str(numero)])
        clip = datos['clips'][str(numero)]
        # Un panel con video propio no muestra la pantalla grabada: no hay nada de la edicion que tapar en el.
        del_clip = [] if clip.get('fuente') else tapados_del_clip(tapados_todos, rangos, par['desfase'])
        clip['tapados'] = del_clip if clip.get('modo') == 'pantalla' else []
        clip['tapados_vertical'] = tapados_en_vertical(par, del_clip) if clip.get('modo') != 'pantalla' else []
        if del_clip:
            print(f'     {len(del_clip)} parche(s) de la edicion caen en este clip: se tapan igual al montar', file=sys.stderr)
        guardar(carpeta, datos)
        if args.hoja:
            destino = carpeta / f'pantalla-{numero:02d}.jpg'
            try:
                hoja(par, datos['clips'][str(numero)], rangos, destino)
                print(f'     {destino}', file=sys.stderr)
            except SinPantalla as motivo:
                print(f'     sin hoja: {motivo}', file=sys.stderr)
    guardar(carpeta, datos)
    return 0


if __name__ == '__main__':
    sys.exit(main())
