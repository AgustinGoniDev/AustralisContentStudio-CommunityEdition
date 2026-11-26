#!/usr/bin/env python3
"""
Decide como recortar un video horizontal a vertical 9:16.

NO corta: calcula el encuadre y lo imprime. Cortar es trabajo de cortar.py, que
ya valida el plan entero antes de escribir nada. Separarlos mantiene esa
propiedad: se puede revisar el encuadre elegido sin renderizar un solo frame.

Tres modos, y el barato es el default:

  centro   Recorta la franja central. Cero dependencias, instantaneo, y es lo
           correcto para el caso mas comun del canal: una persona hablando a
           camara, centrada. Anda siempre.

  cara     Muestrea frames, detecta caras y centra la franja donde esta la
           persona. Necesita OpenCV, que es OPCIONAL. Vale cuando el sujeto no
           esta centrado (dos personas, alguien corrido a un lado).

  tipo     Todo lo de `cara`, y ademas clasifica el material antes de
           recortarlo: "camara" si la persona llena el cuadro, "pantalla" si lo
           que se ve es una pantalla compartida. En una pantalla con la webcam
           en una esquina, el recorte centrado en la cara encuadra la webcam y
           deja afuera lo que se esta mostrando: el clip no se entiende. Este
           modo no arregla eso, lo avisa, y de paso dice donde esta el circulo
           de la webcam y que franja de la pantalla queda sin ella.

`cara` y `tipo` caen solos a `centro` si OpenCV no esta, si no hay detector de
caras o si no encuentran ninguna. Nunca fallan por eso: un encuadre razonable
siempre sale. `tipo` ademas devuelve `tipo: null` con el motivo cuando no pudo
mirar, en vez de adivinar una clase.

Deteccion de caras: se usa la cascada Haar si esta, y si no YuNet. OpenCV 5 ya
no trae la cascada, y YuNet necesita un modelo que se baja una vez (ver
`detector_de_caras`).

Uso:
    python reencuadre.py <video>
    python reencuadre.py <video> --modo cara
    python reencuadre.py <video> --modo cara --inicio 12.4 --fin 41.0
    python reencuadre.py <video> --modo tipo
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, 'reconfigure'):
        _stream.reconfigure(encoding='utf-8')

# 9:16. Es la relacion de Shorts, Reels y TikTok; no hay decision que tomar aca.
ASPECTO_W = 9
ASPECTO_H = 16

# Cuantos frames se miran en modo `cara` y en modo `tipo`. Doce alcanza para
# saber donde esta la persona en un clip de un minuto sin que el muestreo tarde
# mas que el corte.
MUESTRAS = 12

# A que ancho se achican los frames antes de buscar caras. El detector no gana
# nada con mas pixeles y pierde mucho tiempo.
ANCHO_MUESTRA = 640

# Donde cae la frente dentro de la caja de la cara, como fraccion de su alto.
# La caja de la cascada frontal arranca ARRIBA del nacimiento del pelo, asi que
# un quinto hacia abajo cae en las cejas y el subtitulo termina tapando los
# ojos. Medido sobre material real, la frente esta cerca del octavo. Se midio
# con la cascada Haar; con YuNet la caja puede empezar en otro lado y no esta
# comparado.
FRENTE = 0.12

# El modelo de YuNet, el detector de caras que trae OpenCV 5. No viene con el
# paquete: se baja una vez de opencv_zoo. YUNET_MODELO en el entorno pisa esta
# ruta, que es solo el lugar donde se busca si nadie dice otra cosa.
MODELO_YUNET = Path(__file__).resolve().parent / 'modelos' / 'face_detection_yunet_2023mar.onnx'
ORIGEN_YUNET = 'https://github.com/opencv/opencv_zoo/tree/main/models/face_detection_yunet'

# Confianza minima para aceptar una cara de YuNet, y los otros dos parametros
# del detector. Son los defaults de los ejemplos de OpenCV; no estan medidos con
# material propio.
CONFIANZA_YUNET = 0.9
SOLAPE_YUNET = 0.3
TOPE_YUNET = 5000

# Criterio para "habla a camara":
# la cara mas grande ocupa al menos el 16% del ancho del cuadro en al menos el
# 40% de los frames. Se mide TAMANO y no presencia: una webcam chica en una
# esquina tambien es una cara, y no convierte una pantalla en camara.
# Valores de partida, hasta medir con material propio. Se calibraron con la
# cascada Haar; con YuNet la caja de la cara puede medir distinto.
CARA_GRANDE = 0.16
FRAMES_CON_CARA_GRANDE = 0.40

# Que parte del tramo se mira para clasificar: se deja afuera el 8% de cada
# punta, donde suelen caer la intro y el cierre. Valor de partida.
BORDE_TIPO = 0.08

# A que ancho se leen los frames en modo `tipo`. La cara se busca igual sobre
# ANCHO_MUESTRA, pero el circulo de la webcam se busca sobre esta lectura: el
# umbral de votos de Hough depende de cuantos pixeles tiene el borde, y los
# umbrales estan puestos sobre 1920x1080. Una fuente 4K se achica a esto para no tener doce
# frames de 25 MB en memoria.
ANCHO_CIRCULO = 1920

# Webcam estimada desde la cara, para cuando no aparece el circulo. El detector
# encuentra la CARA, no la webcam: la persona no esta centrada dentro de su
# propia webcam y la webcam muestra mas que la cara. Hay un caso documentado
# donde la estimacion dio radio 78 contra un circulo real de 145, con el centro
# 59 px corrido. Por eso primero se busca el circulo y la estimacion sale
# marcada. Valores de partida, hasta medir con material propio.
RADIO_POR_CARA = 1.45
BAJADA_POR_CARA = 0.15

# Busqueda del circulo con HoughCircles: una ventana de cuatro radios alrededor
# de la cara, y un radio aceptado entre 0.65 y 1.9 veces el estimado. Umbral de
# Canny 110 y 55 votos en el acumulador. Valores de partida, hasta medir con
# material propio.
VENTANA_CIRCULO = 4.0
RADIO_MINIMO = 0.65
RADIO_MAXIMO = 1.9
HOUGH_BORDE = 110
HOUGH_VOTOS = 55

# Espacio entre el borde de la webcam y el recorte de la pantalla, y ancho
# minimo de la pantalla recortada, en pixeles del video. Valores de partida,
# puestos sobre 1920 de ancho, hasta medir con material propio.
MARGEN_WEBCAM = 30
ANCHO_MINIMO_PANTALLA = 400


class SinDetector(RuntimeError):
    """Esta instalacion de OpenCV no tiene con que buscar caras."""


def dimensiones(video):
    """Ancho y alto del video, via ffprobe."""
    if shutil.which('ffprobe') is None:
        raise RuntimeError('No encontre `ffprobe`. Viene con ffmpeg.')

    salida = subprocess.run(
        [
            'ffprobe', '-v', 'error',
            '-select_streams', 'v:0',
            '-show_entries', 'stream=width,height',
            '-of', 'json',
            str(video),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    stream = json.loads(salida.stdout)['streams'][0]
    return int(stream['width']), int(stream['height'])


def duracion(video):
    """
    Duracion en segundos, la del contenedor y no la del stream.

    En un .mkv, que es lo que graba OBS, los streams no traen `duration`: la del
    contenedor es la unica que esta siempre.
    """
    salida = subprocess.run(
        ['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'json', str(video)],
        capture_output=True,
        text=True,
        check=True,
    )
    return float(json.loads(salida.stdout)['format']['duration'])


def par(n):
    """
    El par inmediatamente menor o igual.

    h264 con yuv420p exige lados pares. Sin esto, ffmpeg ajusta por su cuenta y
    el archivo termina con dimensiones distintas a las que el plan declaro —
    una diferencia chica, pero es el plan diciendo una cosa y el resultado otra.
    """
    return n - (n % 2)


def mediana(valores, clave=None):
    """
    El elemento del medio, no el promedio de los dos del medio.

    Mediana y no promedio: una deteccion espuria en un borde no arrastra el
    resultado a un lugar donde no hay nadie. Y el elemento del medio, no un
    valor interpolado, para que con `clave` devuelva una deteccion que existio.
    """
    ordenados = sorted(valores, key=clave)
    return ordenados[len(ordenados) // 2]


def minimo_de_frames(total):
    """
    En cuantos frames tiene que aparecer algo para creer que esta.

    Es la vara para aceptar el circulo de la webcam: un tercio de
    los frames, y nunca menos de tres. Se usa tambien para la cara que siembra
    esa busqueda, porque una webcam esta todo el video y una cara que aparece
    en un frame suelto es otra cosa.
    """
    return max(3, total // 3)


def franja_vertical(ancho, alto):
    """El ancho de la franja 9:16 mas grande que entra, y su alto."""
    ancho_franja = int(alto * ASPECTO_W / ASPECTO_H)
    if ancho_franja <= ancho:
        return par(ancho_franja), par(alto)
    # Video mas angosto que 9:16: entra entero a lo ancho y se recorta el alto.
    return par(ancho), par(int(ancho * ASPECTO_H / ASPECTO_W))


def muestrear(video, ancho, alto, desde, hasta):
    """Saca hasta MUESTRAS frames del tramo, en una sola pasada de ffmpeg.

    Pedirle los frames a OpenCV uno por uno con `CAP_PROP_POS_MSEC` funciona,
    pero sobre un HEVC largo cada salto vuelve a decodificar desde un punto
    lejano: medido en este repositorio, doce muestras tardaban minutos. Una
    sola pasada de ffmpeg sobre el tramo, achicando a ANCHO_MUESTRA, tarda
    segundos — y de paso el detector corre sobre imagenes chicas, que es donde
    es rapido.

    Devuelve una lista de frames BGR, o None si no se pudo leer el video.
    """
    try:
        import numpy  # noqa: PLC0415
    except ImportError:
        print('Falta `numpy`, que viene con OpenCV. Uso el recorte centrado.', file=sys.stderr)
        return None

    duracion_tramo = max(0.1, hasta - desde)
    ancho_m = ANCHO_MUESTRA
    # Alto par: ffmpeg redondea, y un alto distinto del calculado desalinea el
    # reshape y convierte los frames en ruido sin avisar.
    alto_m = int(round(alto * ancho_m / ancho / 2)) * 2

    salida = subprocess.run(
        [
            'ffmpeg', '-v', 'error',
            '-ss', f'{desde:.3f}', '-t', f'{duracion_tramo:.3f}', '-i', str(video),
            '-vf', f'fps={MUESTRAS / duracion_tramo:.6f},scale={ancho_m}:{alto_m}',
            '-frames:v', str(MUESTRAS),
            '-pix_fmt', 'bgr24', '-f', 'rawvideo', '-',
        ],
        capture_output=True,
    )
    if salida.returncode != 0 or not salida.stdout:
        print('No pude leer frames del video. Uso el recorte centrado.', file=sys.stderr)
        return None

    por_frame = ancho_m * alto_m * 3
    cantidad = len(salida.stdout) // por_frame
    if cantidad == 0:
        print('El tramo no dio ningun frame. Uso el recorte centrado.', file=sys.stderr)
        return None

    crudo = numpy.frombuffer(salida.stdout[: cantidad * por_frame], dtype=numpy.uint8)
    return list(crudo.reshape(cantidad, alto_m, ancho_m, 3))


def muestrear_instantes(video, ancho, alto, instantes, ancho_lectura):
    """
    Un frame por instante, cada uno con su propio salto de ffmpeg.

    `muestrear` lee el tramo de corrido, que para un clip de un minuto es lo
    mas rapido. Para clasificar un video entero seria decodificar la hora
    completa. Aca cada frame se pide con -ss ANTES de -i, que salta al keyframe
    previo sin decodificar lo anterior: son doce saltos cortos.

    Devuelve los frames BGR que se pudieron leer, que pueden ser menos que los
    instantes pedidos: un instante ilegible se saltea y quien llama cuenta
    sobre lo que volvio.
    """
    import numpy  # noqa: PLC0415

    alto_l = int(round(alto * ancho_lectura / ancho / 2)) * 2
    por_frame = ancho_lectura * alto_l * 3
    frames = []
    for instante in instantes:
        salida = subprocess.run(
            [
                'ffmpeg', '-v', 'error',
                '-ss', f'{instante:.3f}', '-i', str(video),
                '-frames:v', '1', '-vf', f'scale={ancho_lectura}:{alto_l}',
                '-pix_fmt', 'bgr24', '-f', 'rawvideo', '-',
            ],
            capture_output=True,
        )
        if salida.returncode != 0 or len(salida.stdout) < por_frame:
            continue
        crudo = numpy.frombuffer(salida.stdout[:por_frame], dtype=numpy.uint8)
        frames.append(crudo.reshape(alto_l, ancho_lectura, 3))

    if len(frames) < len(instantes):
        print(f'Lei {len(frames)} de {len(instantes)} frames.', file=sys.stderr)
    return frames


def detector_de_caras(cv2):
    """
    Devuelve (nombre, detectar), donde detectar(frame) es la lista de cajas
    (x, y, w, h) de las caras del frame. Levanta SinDetector si no hay con que.

    Dos detectores, y se usa el primero que ande:

      haar    La cascada frontal, la que este script uso siempre y contra la que
              estan medidos FRENTE y los umbrales de partida. Viene con OpenCV 4.
              OpenCV 5 la saco: con opencv-python 5.0.0 `cv2.CascadeClassifier`
              no existe y cv2/data no trae ningun .xml.

      yunet   `cv2.FaceDetectorYN`, el detector que OpenCV 5 si trae. Necesita
              un modelo .onnx que no viene con el paquete (MODELO_YUNET).
    """
    haar = getattr(getattr(cv2, 'data', None), 'haarcascades', None)
    if hasattr(cv2, 'CascadeClassifier') and haar:
        cascada = cv2.CascadeClassifier(str(Path(haar) / 'haarcascade_frontalface_default.xml'))
        if not cascada.empty():
            def con_haar(frame):
                gris = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                halladas = cascada.detectMultiScale(gris, scaleFactor=1.15, minNeighbors=5, minSize=(40, 40))
                return [tuple(int(v) for v in caja) for caja in halladas]

            return 'haar', con_haar

    if not hasattr(cv2, 'FaceDetectorYN'):
        raise SinDetector(
            f'OpenCV {cv2.__version__} no trae ni la cascada Haar ni YuNet. '
            'Hace falta instalar opencv-python 4.10 o posterior.',
        )

    modelo = Path(os.environ.get('YUNET_MODELO') or MODELO_YUNET)
    if not modelo.exists():
        raise SinDetector(
            f'OpenCV {cv2.__version__} ya no trae la cascada Haar, y falta el modelo de YuNet '
            f'que la reemplaza. Bajar face_detection_yunet_2023mar.onnx de {ORIGEN_YUNET} '
            f'y dejalo en {MODELO_YUNET}, o apunta YUNET_MODELO a donde este.',
        )
    try:
        yunet = cv2.FaceDetectorYN.create(
            str(modelo), '', (ANCHO_MUESTRA, ANCHO_MUESTRA), CONFIANZA_YUNET, SOLAPE_YUNET, TOPE_YUNET,
        )
    except cv2.error as error:
        raise SinDetector(f'No pude cargar el modelo de YuNet ({modelo}): {error}') from error

    def con_yunet(frame):
        alto_f, ancho_f = frame.shape[:2]
        yunet.setInputSize((ancho_f, alto_f))
        _, halladas = yunet.detect(frame)
        if halladas is None:
            return []
        # YuNet puede devolver una caja que arranca fuera del cuadro cuando la
        # cara toca el borde. Se acota el origen para que `arriba` no salga
        # negativo; el ancho queda como vino.
        return [(max(0.0, float(f[0])), max(0.0, float(f[1])), float(f[2]), float(f[3])) for f in halladas]

    return 'yunet', con_yunet


def cara_mas_grande(detectar, frame):
    """
    La caja de la cara mas grande del frame, o None.

    La cara mas grande del frame es la persona que habla. Las chicas son
    reflejos, retratos de fondo o falsos positivos del detector.
    """
    halladas = detectar(frame)
    if not halladas:
        return None
    return max(halladas, key=lambda caja: caja[2] * caja[3])


def resumir_caras(cajas, escala):
    """
    Donde esta la persona, a partir de una caja por frame, en pixeles del video.

    Devuelve el centro horizontal (para el recorte 9:16) y ademas la banda
    vertical que ocupa la cara. Esa banda es lo que `montar.py` usa para poner
    el subtitulo a la altura de la frente: en una grabacion con pantalla
    compartida arriba y camara abajo la cara cae por el 55% de la altura, y en
    una de camara completa por el 40%. Un margen fijo no puede servir para las
    dos, y es el mismo muestreo, asi que se calcula de una sola pasada.
    """
    if not cajas:
        return None

    tope = mediana(y * escala for _, y, _, _ in cajas)
    base = mediana((y + h) * escala for _, y, _, h in cajas)
    frente = tope + (base - tope) * FRENTE
    resultado = {
        'centro': mediana((x + w / 2) * escala for x, _, w, _ in cajas),
        'arriba': int(tope),
        'abajo': int(base),
        'frente': int(frente),
        'detecciones': len(cajas),
    }
    print(
        f'{len(cajas)} detecciones, centro en x={resultado["centro"]:.0f}, '
        f'cara y={resultado["arriba"]}..{resultado["abajo"]}, frente y={resultado["frente"]}',
        file=sys.stderr,
    )
    return resultado


def caras(video, ancho, alto, inicio, fin):
    """
    Donde estan las caras, o None si no se puede saber.

    Devuelve None ante cualquier problema — sin OpenCV, sin detector, sin
    caras, un frame ilegible — porque el llamador ya tiene un default correcto
    y forzar una respuesta inventada seria peor que no responder.
    """
    try:
        import cv2  # noqa: PLC0415
    except ImportError:
        print(
            'OpenCV no esta instalado, asi que uso el recorte centrado.\n'
            'Es opcional: `pip install opencv-python` si el sujeto no esta centrado.',
            file=sys.stderr,
        )
        return None

    try:
        _, detectar = detector_de_caras(cv2)
    except SinDetector as error:
        print(f'{error}\nUso el recorte centrado.', file=sys.stderr)
        return None

    desde = inicio if inicio is not None else 0.0
    hasta = fin if fin is not None else desde + 60.0
    if hasta <= desde:
        hasta = desde + 1.0

    frames = muestrear(video, ancho, alto, desde, hasta)
    if frames is None:
        return None

    cajas = [caja for caja in (cara_mas_grande(detectar, frame) for frame in frames) if caja is not None]
    resultado = resumir_caras(cajas, ancho / ANCHO_MUESTRA)
    if resultado is None:
        print('No detecte caras. Uso el recorte centrado.', file=sys.stderr)
    return resultado


def buscar_circulo(cv2, frames, escala, cx, cy, radio):
    """
    El circulo de la webcam, buscado alrededor de donde aparecio la cara.

    Existe porque escalar desde la cara deja el recorte torcido (ver
    RADIO_POR_CARA). Cuando la webcam es redonda se la busca como lo que es, un
    circulo, y el centro deja de depender de donde cae la cara adentro.

    `frames` estan en pixeles de lectura; cx, cy, radio y el resultado, en
    pixeles del video (escala = video / lectura). Devuelve (cx, cy, radio) o
    None si no hay un circulo claro: webcam cuadrada, sin webcam, o un borde
    poco marcado. Se toma la MEDIANA por radio: en un frame suelto Hough se
    engancha con un logo o una tarjeta redondeada.
    """
    r = radio / escala
    lado = int(r * VENTANA_CIRCULO)
    hallazgos = []
    for frame in frames:
        alto_f, ancho_f = frame.shape[:2]
        # Cerca del borde la ventana se corre para quedar adentro del cuadro en
        # vez de achicarse: una ventana recortada cambia la escala contra la
        # que estan puestos minDist y los radios.
        x0 = max(0, min(int(cx / escala - lado / 2), ancho_f - lado))
        y0 = max(0, min(int(cy / escala - lado / 2), alto_f - lado))
        ventana = frame[y0:y0 + lado, x0:x0 + lado]
        if ventana.size == 0:
            continue
        gris = cv2.medianBlur(cv2.cvtColor(ventana, cv2.COLOR_BGR2GRAY), 5)
        # minDist del tamano de la ventana: se busca un solo circulo por frame.
        halladas = cv2.HoughCircles(
            gris, cv2.HOUGH_GRADIENT, dp=1.2, minDist=lado,
            param1=HOUGH_BORDE, param2=HOUGH_VOTOS,
            minRadius=int(r * RADIO_MINIMO), maxRadius=int(r * RADIO_MAXIMO),
        )
        if halladas is None:
            continue
        a, b, rr = halladas[0][0]
        hallazgos.append(((float(a) + x0) * escala, (float(b) + y0) * escala, float(rr) * escala))

    if len(hallazgos) < minimo_de_frames(len(frames)):
        print(
            f'El circulo de la webcam aparecio en {len(hallazgos)} de {len(frames)} frames: '
            'no alcanza para creerlo.',
            file=sys.stderr,
        )
        return None
    return mediana(hallazgos, clave=lambda circulo: circulo[2])


def pantalla_sin_webcam(ancho, alto, cx, radio):
    """
    La franja de la pantalla que queda sin la webcam, con margen.

    Se corta del lado opuesto a la webcam y no siempre del mismo: recortar
    siempre hasta el centro de la webcam deja en pantalla justo lo que hay que
    sacar cuando esta abajo a la izquierda.
    """
    if cx < ancho / 2:
        x = int(cx + radio + MARGEN_WEBCAM)
        franja = ancho - x
    else:
        x = 0
        franja = int(cx - radio - MARGEN_WEBCAM)
    # El tope minimo y, despues, acotar al cuadro: sin eso la franja se podria
    # salir por la derecha.
    franja = par(min(ancho, max(ANCHO_MINIMO_PANTALLA, franja)))
    x = max(0, min(x, ancho - franja))
    return {'ancho': franja, 'alto': par(alto), 'x': x, 'y': 0}


def clasificar(video, ancho, alto, inicio, fin):
    """
    Camara o pantalla, y donde esta la webcam cuando es pantalla.

    Devuelve un dict con `cara` (la misma forma que el modo `cara`, sacada de
    los mismos frames), `tipo`, `cam`, `cam_estimada`, `recorte_pantalla` y
    `medida`, que trae los numeros con los que se decidio: son los que hacen
    falta para recalibrar los umbrales de partida con material propio.

    Sin --inicio ni --fin mira el video entero, porque la pregunta es sobre el
    material y no sobre un clip. Cuando no puede mirar (sin OpenCV, sin
    detector, sin frames) devuelve `tipo: None` y el motivo: "pantalla" seria
    una clase inventada, y el unico consumidor hoy es un aviso.
    """
    medida = {
        'detector': None, 'frames': 0, 'frames_con_cara': 0,
        'frames_cara_grande': 0, 'ancho_cara': None, 'motivo': None,
    }
    resultado = {
        'cara': None, 'tipo': None, 'cam': None, 'cam_estimada': False,
        'recorte_pantalla': None, 'medida': medida,
    }

    def sin_clasificar(motivo):
        print(f'{motivo}\nNo clasifico el material y uso el recorte centrado.', file=sys.stderr)
        medida['motivo'] = motivo
        return resultado

    try:
        import cv2  # noqa: PLC0415
        import numpy  # noqa: F401, PLC0415
    except ImportError:
        return sin_clasificar('OpenCV no esta instalado. Es opcional: `pip install opencv-python`.')

    try:
        nombre, detectar = detector_de_caras(cv2)
    except SinDetector as error:
        return sin_clasificar(str(error))
    medida['detector'] = nombre

    try:
        total = duracion(video)
    except (subprocess.CalledProcessError, KeyError, ValueError) as error:
        return sin_clasificar(f'No pude leer la duracion del video: {error}')

    desde = inicio if inicio is not None else 0.0
    hasta = min(fin, total) if fin is not None else total
    if hasta <= desde:
        return sin_clasificar(f'El tramo {desde:.1f}s -> {hasta:.1f}s esta vacio (el video dura {total:.1f}s).')

    margen = (hasta - desde) * BORDE_TIPO
    primero, ultimo = desde + margen, hasta - margen
    instantes = [primero + (ultimo - primero) * i / (MUESTRAS - 1) for i in range(MUESTRAS)]
    ancho_lectura = par(min(ancho, ANCHO_CIRCULO))
    frames = muestrear_instantes(video, ancho, alto, instantes, ancho_lectura)
    if not frames:
        return sin_clasificar('No pude leer ningun frame del video.')

    alto_m = int(round(alto * ANCHO_MUESTRA / ancho / 2)) * 2
    cajas = []
    anchos = []
    for frame in frames:
        chico = cv2.resize(frame, (ANCHO_MUESTRA, alto_m), interpolation=cv2.INTER_AREA)
        caja = cara_mas_grande(detectar, chico)
        if caja is not None:
            cajas.append(caja)
            # Fraccion del ancho del cuadro: da lo mismo medirla en el frame
            # chico que en el original.
            anchos.append(caja[2] / ANCHO_MUESTRA)

    escala = ancho / ANCHO_MUESTRA
    grandes = sum(1 for fraccion in anchos if fraccion >= CARA_GRANDE)
    # El denominador son los frames leidos, no los que tuvieron cara: una
    # pantalla sin nadie en cuadro tiene que dar pantalla, no "sin datos".
    tipo = 'camara' if grandes / len(frames) >= FRAMES_CON_CARA_GRANDE else 'pantalla'
    medida.update(
        frames=len(frames),
        frames_con_cara=len(cajas),
        frames_cara_grande=grandes,
        ancho_cara=round(mediana(anchos), 3) if anchos else None,
    )
    resultado['cara'] = resumir_caras(cajas, escala)
    resultado['tipo'] = tipo

    if tipo == 'pantalla':
        # Sin webcam, toda la imagen es pantalla y no hay nada que sacar.
        resultado['recorte_pantalla'] = {'ancho': par(ancho), 'alto': par(alto), 'x': 0, 'y': 0}
        if len(cajas) >= minimo_de_frames(len(frames)):
            x, y, w, h = mediana(cajas, clave=lambda caja: max(caja[2], caja[3]))
            lado = max(w, h) * escala
            cx = (x + w / 2) * escala
            cy = (y + h / 2) * escala + lado * BAJADA_POR_CARA
            radio = lado * RADIO_POR_CARA
            circulo = buscar_circulo(cv2, frames, ancho / ancho_lectura, cx, cy, radio)
            if circulo is not None:
                cx, cy, radio = circulo
            resultado['cam'] = [round(cx), round(cy), round(radio)]
            # True cuando no aparecio el circulo y `cam` sale de escalar desde
            # la cara: una webcam cuadrada, o un borde que Hough no vio. Es una
            # estimacion, y el que la use tiene que mirarla antes de confiar.
            resultado['cam_estimada'] = circulo is None
            resultado['recorte_pantalla'] = pantalla_sin_webcam(ancho, alto, cx, radio)

    webcam = ''
    if resultado['cam']:
        cx, cy, radio = resultado['cam']
        estimada = ' (estimada desde la cara)' if resultado['cam_estimada'] else ''
        webcam = f', webcam en x={cx} y={cy} radio={radio}{estimada}'
    print(
        f'{tipo}: {grandes}/{len(frames)} frames con cara de al menos {CARA_GRANDE:.0%} del ancho '
        f'(detector {nombre}){webcam}',
        file=sys.stderr,
    )
    return resultado


def main():
    parser = argparse.ArgumentParser(description='Calcula el encuadre vertical 9:16 de un video.')
    parser.add_argument('video', help='Ruta al video')
    parser.add_argument('--modo', choices=['centro', 'cara', 'tipo'], default='centro')
    parser.add_argument(
        '--inicio', type=float, default=None,
        help='Segundo donde empieza el clip (en modo tipo, sin esto se mira desde el principio)',
    )
    parser.add_argument(
        '--fin', type=float, default=None,
        help='Segundo donde termina el clip (en modo tipo, sin esto se mira hasta el final)',
    )
    args = parser.parse_args()

    fuente = Path(args.video)
    if not fuente.exists():
        print(f'No existe: {fuente}', file=sys.stderr)
        return 1

    try:
        ancho, alto = dimensiones(fuente)
    except Exception as error:  # noqa: BLE001
        print(f'No pude leer las dimensiones: {error}', file=sys.stderr)
        return 1

    ancho_franja, alto_franja = franja_vertical(ancho, alto)

    cara = None
    clasificacion = None
    if args.modo == 'cara':
        cara = caras(fuente, ancho, alto, args.inicio, args.fin)
    elif args.modo == 'tipo':
        clasificacion = clasificar(fuente, ancho, alto, args.inicio, args.fin)
        cara = clasificacion.pop('cara')
    centro = cara['centro'] if cara else ancho / 2

    # La franja tiene que entrar entera en el video, asi que el centro se
    # limita en vez de dejar que ffmpeg recorte fuera de rango.
    x = int(centro - ancho_franja / 2)
    x = max(0, min(x, ancho - ancho_franja))
    y = max(0, (alto - alto_franja) // 2)

    plan = {
        'video': str(fuente),
        'origen': {'ancho': ancho, 'alto': alto},
        'recorte': {'ancho': ancho_franja, 'alto': alto_franja, 'x': x, 'y': y},
        # Se informa si hubo deteccion, no si el centro dio distinto del medio:
        # una cara justo en el centro daba "cara no disponible" siendo falso.
        'modo': args.modo if (cara or args.modo == 'centro') else 'centro (cara no disponible)',
        # Donde esta la persona. `montar.py` lo usa para la altura del subtitulo;
        # es null cuando no se pudo saber, y ahi el llamador usa su default.
        'cara': cara,
        # Lo que cortar.py le pasa a ffmpeg tal cual.
        'filtro': f'crop={ancho_franja}:{alto_franja}:{x}:{y}',
    }
    if clasificacion is not None:
        # Solo en modo tipo: `centro` y `cara` siguen emitiendo exactamente lo
        # de siempre. "pantalla" significa que el recorte 9:16 de arriba deja
        # afuera lo que se esta mostrando; por ahora es un aviso para quien
        # monta, porque el layout partido todavia no existe.
        plan.update(clasificacion)
    print(json.dumps(plan, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    sys.exit(main())
