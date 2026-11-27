#!/usr/bin/env python3
"""
El motor de edicion del video largo: analiza una vez, decide afuera, entrega.

Es el paso que faltaba antes del pipeline de clips. Clips corta piezas
verticales de un video ya editado; esto edita el video largo: le saca los
silencios y los tramos que sobran, y deja un archivo listo.

La division en subcomandos no es cosmetica. El analisis es el unico paso caro
—un pase completo de decodificacion de audio, y la transcripcion si se pide— y
se corre UNA vez. Despues se reconstruye tantas veces como haga falta, gratis,
cambiando la decision de corte. Sin esa division, probar otro corte cuesta lo
mismo que la primera vez y nadie prueba dos veces.

    analyze   mide el archivo y guarda el resultado caro en trabajo.json
    senales   marca donde alguien avisa hablando que eso sobra (candidatos)
    words     el segundo exacto de cada palabra de un tramo
    fotograma la imagen del original en un segundo, para ubicar un parche
    build     el .fcpxml, que referencia los originales y no recodifica nada
    render    el .mp4 ya editado, cortado por frame exacto

La entrega a YouTube (presentacion adelante, 2560x1440, audio limpio y
nivelado) no es un subcomando de aca: es ensamblar.py, que toma el render.

QUE DECIDE ESTE CODIGO Y QUE NO. Automatico hay tres cosas, y ninguna es
criterio de contenido:

  - los silencios, medidos por nivel de audio;
  - los ruidos sin palabras (golpes, clics), solo si analyze corrio con
    --ruidos: cada uno se confirma transcribiendo su recorte solo (ruidos.py);
  - las marcas habladas de corte ("corte aca" ... "retomamos"), solo si
    analyze corrio con --marcas: quien graba las dice a proposito para eso.

Todo lo demas —que bloque sobra, que frase se repite, donde arranca el
delirio— se decide leyendo la transcripcion, y entra por cortes.json. No hay
heuristica de contenido y no la va a haber mientras no este medida sobre
material propio: escribirla sin medir seria inventar criterio.

Ruidos y marcas son opcionales a proposito: el motor lo usan tambien otras
capacidades que no los piden, y sin las dos banderas analyze, build y render se
comportan como antes. Las dos capacidades de YouTube los piden: editar-yt-low,
que aplica sin aprobacion previa y entrega la lista de cortes, y editar-yt-mid,
donde todo corte que se lleva palabras lo aprueba una persona antes del render.

EL ARCHIVO DE DECISION es cortes.json y dice QUE TRAMOS QUEDAN, no cuales se
van. Se puede escribir de dos formas:

    {"sacar": [[66.8, 73.5], [120.0, "fin"]]}   los silencios se sacan solos,
                                                 y ademas estos tramos
    {"tramos": [[0, 66.8], [73.5, 120.0]]}      la decision literal y final,
                                                 sin pasar por los silencios

Con "sacar", build y render calculan lo que queda y lo escriben de vuelta en
cortes.json como "tramos". Eso es lo que despues lee comparar.py para medir la
propuesta contra el export final, y es la semilla de todo aprendizaje: sin la
decision persistida no se puede medir nada.

EL MARGEN Y EL REFINADO son opcionales y van en el mismo archivo, por archivo
o en la raiz para todos. Sin ellos el motor corta como siempre:

    {"sacar": [...], "refinar": true}           margen MARGEN_REFINADO (0,20) y
                                                 los empalmes refinados
    {"sacar": [...], "refinar": {"pantalla": [x, y, ancho, alto]}}
                                                 ademas no corta un movimiento
                                                 de esa zona de la pantalla
    {"sacar": [...], "margen": 0.15}            otro margen de silencio, con o
                                                 sin refinar

El refinado solo achica cortes, para que ningun empalme suene brusco; el
detalle y las mediciones estan en empalmes.py. build lo informa y deja cada
cambio en refinar-informe.txt. Es lo que piden los niveles de edicion de
YouTube; con una decision literal ("tramos") no se aplica.

CONTRATO DE TRAMOS: los tramos se pegan EN EL ORDEN EN QUE ESTAN. Pueden venir
desordenados a proposito, porque mover un bloque de lugar es una decision de
edicion como cualquier otra. Cuando los calcula el motor salen en orden.

LOS RUIDOS DECIDIDOS FUERA DE ESTE ANALISIS son los de un analisis anterior del
mismo audio, que no hace falta repetir: la receta del cuerpo de un lote de reels
decide el corte de un ruido una vez, a 1,0x, y lo pasa a cada variante
(reel.py variante). Van por archivo, en segundos del archivo:

    {"sacar": [...], "ruidos_decididos": [[36.13, 45.13]]}

y se tratan como los ruidos que detecta analyze --ruidos: se suman a los cortes
y el refinado ajusta sus bordes, porque no sacan palabras. Escritos en "sacar"
quedarian fijos, como un corte de contenido, sin el aire que el refinado deja
junto a la voz. Con una decision literal ("tramos") no se aplican.

LOS PARCHES son la otra decision que entra por cortes.json: no sacan un tramo,
tapan una zona de la imagen mientras dura ("parches", por archivo, en segundos
y pixeles del original). Como se declaran y por que se aplican antes del corte
esta en parches.py. Sin "parches", build y render hacen exactamente lo de
siempre.

Uso:
    python editar.py analyze --slug charla-abril video.mkv
    python editar.py analyze --slug charla-abril intro.mkv cuerpo.mkv --transcribe 1
    python editar.py analyze --slug charla-abril a.mkv b.mkv --transcribe all --ruidos --marcas
    python editar.py senales --slug charla-abril
    python editar.py words   --slug charla-abril --desde 60 --hasta 90
    python editar.py fotograma --slug charla-abril --en 510 560
    python editar.py build   --slug charla-abril
    python editar.py render  --slug charla-abril --verify

Nada de esto sube ni publica nada: escribe archivos en la carpeta de trabajo
del video y ahi termina. Los originales no se tocan nunca.
"""

import argparse
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, 'reconfigure'):
        _stream.reconfigure(encoding='utf-8')

# El tool es una carpeta plana: con esto `config` y `silencios` se resuelven
# igual corriendo este archivo suelto que importandolo desde otro lado.
sys.path.insert(0, str(Path(__file__).resolve().parent))

import config  # noqa: E402
import empalmes  # noqa: E402
import parches  # noqa: E402
import ruidos  # noqa: E402
import silencios  # noqa: E402


AQUI = Path(__file__).resolve().parent
TRANSCRIBIR = AQUI.parents[1] / 'tools' / 'transcribir' / 'transcribir.py'
PROGRESO_CLIPS = AQUI.parents[1] / 'tools' / 'clips' / 'progreso.py'


# ---------------------------------------------------------------------------
# Progreso
# ---------------------------------------------------------------------------
# La clase vive en clips/progreso.py porque la comparten los dos motores y una
# capacidad vive en un solo lugar. Se carga por ruta y no metiendo clips/ en
# sys.path: ahi adentro hay modulos con nombres genericos y sumarlos al path
# para traer una clase es la forma barata de que un dia `config` resuelva al
# archivo equivocado.

def _cargar_progreso():
    """La clase Progreso de clips, o un reemplazo que no escribe nada.

    clips/progreso.py existe y esta en el repositorio: es el camino normal. El
    reemplazo de abajo es una defensa, no un estado esperado: cubre el caso de
    que el archivo se mueva o se borre. Si eso pasa, el motor corre igual y el
    panel se queda sin ver el avance de la corrida, que es preferible a que el
    render entero no arranque por un archivo de reporte. Se avisa por stderr
    para que la falta no pase por normal.
    """
    import importlib.util

    if PROGRESO_CLIPS.exists():
        spec = importlib.util.spec_from_file_location('progreso_clips', PROGRESO_CLIPS)
        modulo = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(modulo)
        return modulo.Progreso

    print(
        f'Aviso: no existe {PROGRESO_CLIPS}, asi que esta corrida no va a escribir\n'
        'progreso.json y el panel no va a poder seguirla. El render funciona igual.',
        file=sys.stderr,
    )

    class ProgresoAusente:
        """Misma API que la de clips, sin disco. Que falte no rompe el render."""

        def __init__(self, carpeta, slug, total, activo=True):
            self.datos = {'hechos': 0, 'salteados': 0}

        def escribir(self, **cambios):
            self.datos.update(cambios)

        def hecho(self):
            self.datos['hechos'] += 1

        def salteado(self):
            self.datos['salteados'] += 1

        def cerrar(self, estado, detalle=None):
            self.datos['estado'] = estado

    return ProgresoAusente


# ---------------------------------------------------------------------------
# ffmpeg / ffprobe
# ---------------------------------------------------------------------------

def _correr(comando):
    return subprocess.run(
        comando, capture_output=True, text=True, encoding='utf-8', errors='replace',
    )


def info_de_video(ruta):
    """fps racional, codec, pix_fmt, tamano y duracion del stream de video.

    El fps se devuelve como fraccion y no como decimal a proposito. NTSC es
    30000/1001, no 29.97: redondear el numerador rompe la grilla de frames, y
    todo lo que sigue —el corte por frame, el audio que sale del frame, el
    formato declarado en el fcpxml— se calcula sobre esa grilla.

    Chequea el returncode y nombra el archivo: sin eso, cuando ffprobe falla,
    el json.loads de la linea siguiente revienta con un error que no dice cual
    de los archivos era. Y tampoco inventa defaults: caer a 1920x1080@30 cuando
    el probe viene vacio tapa el fallo y deja salir un archivo con el formato
    equivocado en silencio.
    """
    config.exigir_ffmpeg()
    salida = _correr([
        config.FFPROBE, '-v', 'error', '-select_streams', 'v:0',
        '-show_entries',
        'stream=width,height,r_frame_rate,codec_name,pix_fmt,duration',
        '-show_entries', 'format=duration',
        '-of', 'json', str(ruta),
    ])
    if salida.returncode != 0:
        raise RuntimeError(
            f'ffprobe no pudo leer {ruta}:\n{(salida.stderr or "").strip()[-500:]}',
        )
    datos = json.loads(salida.stdout or '{}')
    streams = datos.get('streams') or []
    if not streams:
        raise RuntimeError(
            f'{ruta} no tiene stream de video. Si es solo audio, este motor no es el camino: '
            'usar el tool de transcripcion o sincronizar.py.',
        )
    stream = streams[0]

    crudo = stream.get('r_frame_rate') or ''
    try:
        num, den = (int(parte) for parte in crudo.split('/'))
    except (ValueError, TypeError):
        raise RuntimeError(
            f'ffprobe devolvio un fps que no entiendo para {ruta}: {crudo!r}. '
            'Sin fps no se puede cortar por frame.',
        ) from None
    if num <= 0 or den <= 0:
        raise RuntimeError(f'fps invalido en {ruta}: {num}/{den}.')

    ancho, alto = stream.get('width'), stream.get('height')
    if not ancho or not alto:
        raise RuntimeError(f'ffprobe no devolvio el tamano del video de {ruta}.')

    duracion_video = stream.get('duration')
    duracion_formato = (datos.get('format') or {}).get('duration')
    return {
        'fps_num': num,
        'fps_den': den,
        'fps': num / den,
        'codec': stream.get('codec_name'),
        'pix_fmt': stream.get('pix_fmt'),
        'ancho': int(ancho),
        'alto': int(alto),
        'duracion_video': float(duracion_video) if duracion_video else None,
        'duracion_contenedor': float(duracion_formato) if duracion_formato else None,
    }


def info_de_audio(ruta):
    """Frecuencia de muestreo y canales del primer stream de audio.

    La frecuencia real del archivo, no 48000 por costumbre: de ella se derivan
    las muestras de cada corte, y usar la equivocada corre el audio.
    """
    config.exigir_ffmpeg()
    salida = _correr([
        config.FFPROBE, '-v', 'error', '-select_streams', 'a:0',
        '-show_entries', 'stream=sample_rate,channels', '-of', 'json', str(ruta),
    ])
    if salida.returncode != 0:
        raise RuntimeError(
            f'ffprobe no pudo leer el audio de {ruta}:\n{(salida.stderr or "").strip()[-500:]}',
        )
    streams = (json.loads(salida.stdout or '{}').get('streams') or [])
    if not streams:
        raise RuntimeError(
            f'{ruta} no tiene pista de audio. Este motor corta imagen y sonido juntos; '
            'si el audio quedo en otro archivo, sincronizarlo primero con sincronizar.py.',
        )
    stream = streams[0]
    return int(stream.get('sample_rate') or 48000), int(stream.get('channels') or 2)


def audio_opcional(ruta):
    """Frecuencia y canales del primer stream de audio, o None si no hay pista.

    A diferencia de info_de_audio(), no falla sin audio: analyze la usa para
    dejar constancia de lo que trae el original, y "no tiene audio" es un dato
    que el fcpxml tiene que respetar, no un error. Solo se guardan los valores
    que ffprobe devolvio; los que falten quedan en None.
    """
    salida = _correr([
        config.FFPROBE, '-v', 'error', '-select_streams', 'a:0',
        '-show_entries', 'stream=sample_rate,channels', '-of', 'json', str(ruta),
    ])
    if salida.returncode != 0:
        raise RuntimeError(
            f'ffprobe no pudo leer el audio de {ruta}:\n{(salida.stderr or "").strip()[-500:]}',
        )
    streams = (json.loads(salida.stdout or '{}').get('streams') or [])
    if not streams:
        return None
    stream = streams[0]
    frecuencia = stream.get('sample_rate')
    canales = stream.get('channels')
    return {
        'frecuencia': int(frecuencia) if frecuencia else None,
        'canales': int(canales) if canales else None,
    }


def etiquetas_de_color(ruta):
    """Las etiquetas de color del original, como argumentos para la salida.

    Si no se replican, el reproductor interpreta el rango distinto y el video se
    ve lavado o quemado: mismos pixeles, otro contraste. Es el clasico "quedo
    distinto" que despues nadie sabe explicar.

    Solo se agregan las que ffprobe realmente devolvio. Si el original no las
    declara, no se inventa ninguna: declarar un espacio de color que el material
    no tiene es exactamente el mismo bug al reves.
    """
    salida = _correr([
        config.FFPROBE, '-v', 'error', '-select_streams', 'v:0',
        '-show_entries',
        'stream=color_range,color_space,color_transfer,color_primaries',
        '-of', 'json', str(ruta),
    ])
    if salida.returncode != 0:
        return []
    streams = (json.loads(salida.stdout or '{}').get('streams') or [{}])
    stream = streams[0] if streams else {}
    banderas = []
    for clave, bandera in (
        ('color_range', '-color_range'),
        ('color_space', '-colorspace'),
        ('color_transfer', '-color_trc'),
        ('color_primaries', '-color_primaries'),
    ):
        if stream.get(clave):
            banderas += [bandera, stream[clave]]
    return banderas


def probar_salida(ruta):
    """Lo que quedo escrito de verdad: codec, tamano, frames y duraciones."""
    salida = _correr([
        config.FFPROBE, '-v', 'error', '-show_entries',
        'stream=codec_type,codec_name,duration,nb_frames,r_frame_rate,pix_fmt,'
        'color_range,color_space,width,height',
        '-show_entries', 'format=duration', '-of', 'json', str(ruta),
    ])
    return json.loads(salida.stdout or '{}')


def formato_corto(segundos):
    """M:SS, que es como se lee un tiempo en un reporte."""
    return f'{int(segundos // 60)}:{int(segundos % 60):02d}'


def _ahora():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


# ---------------------------------------------------------------------------
# Transcripcion
# ---------------------------------------------------------------------------
# No se importa el transcriptor: se lo invoca como subproceso. Hay UN solo
# transcriptor en el sistema y es tools/transcribir/, que ya resuelve la carga
# de las DLL de CUDA y elige modelo segun haya GPU o no. Reimplementar eso aca
# seria tener dos, y el dia que una se arregle la otra queda vieja.

def transcribir_archivo(ruta, destino_json, modelo=None):
    """Corre el tool de transcripcion del estudio y deja su JSON en destino_json.

    La salida de texto del hijo se deja pasar a stderr y no se captura: imprime
    la transcripcion entera mientras avanza, y para un video largo eso es lo
    unico que muestra que la cosa no se colgo.
    """
    if not TRANSCRIBIR.exists():
        raise RuntimeError(
            f'No encontre el tool de transcripcion en {TRANSCRIBIR}. '
            'Es el que transcribe en todo el sistema; este motor no lo reimplementa.',
        )
    comando = [
        sys.executable, str(TRANSCRIBIR), str(ruta),
        '--palabras', '--json', str(destino_json),
        # Idioma fijo: la deteccion automatica mira los primeros
        # segundos y una intro con terminos en ingles la puede confundir. Ver
        # config.IDIOMA_TRANSCRIPCION.
        '--idioma', config.IDIOMA_TRANSCRIPCION,
    ]
    if modelo:
        comando += ['--modelo', modelo]
    resultado = subprocess.run(comando, stdout=subprocess.DEVNULL)
    if resultado.returncode != 0 or not Path(destino_json).exists():
        raise RuntimeError(
            f'La transcripcion de {ruta} fallo (codigo {resultado.returncode}). '
            'El detalle salio arriba. Si falta faster-whisper, instalarlo con '
            '`pip install -r tools/transcribir/requirements.txt`.',
        )
    return json.loads(Path(destino_json).read_text(encoding='utf-8'))


def adaptar_transcripcion(datos, etiqueta):
    """El JSON de transcribir.py, aplanado a lo que consume el resto del motor.

    Es el UNICO lugar que conoce el shape del tool de transcripcion:
    {'segmentos': [{'inicio','fin','texto','palabras':[{'inicio','fin','texto'}]}]}.
    Si ese shape cambia, se arregla aca y nada mas se entera.

    Devuelve {'segmentos': [...], 'tiene_palabras': bool}. La bandera importa:
    sin tiempo por palabra los gatillos caen a resolucion de segmento (~5 s) y
    `words` no tiene nada que mostrar, y las dos cosas hay que poder decirlas en
    voz alta en vez de devolver una lista vacia.
    """
    if not isinstance(datos, dict) or 'segmentos' not in datos:
        raise RuntimeError(
            f'La transcripcion {etiqueta} no tiene "segmentos". Se espera el JSON que escribe '
            'tools/transcribir/transcribir.py --palabras --json.',
        )
    segmentos = []
    con_palabras = 0
    for crudo in datos['segmentos']:
        palabras = [
            {
                'inicio': float(p['inicio']),
                'fin': float(p['fin']),
                'texto': str(p.get('texto', '')).strip(),
            }
            for p in (crudo.get('palabras') or [])
            if str(p.get('texto', '')).strip()
        ]
        if palabras:
            con_palabras += 1
        segmentos.append({
            'inicio': float(crudo['inicio']),
            'fin': float(crudo['fin']),
            'texto': str(crudo.get('texto', '')).strip(),
            'palabras': palabras,
        })
    return {'segmentos': segmentos, 'tiene_palabras': con_palabras > 0}


def texto_con_tiempos(transcripcion):
    """La transcripcion como texto plano con tiempos, una linea por segmento.

    Va a un archivo y no a stdout. Impresa entera, en un video de
    veinticinco minutos son decenas de miles de tokens, y si quien lee es un
    agente eso le come el contexto de una sola vez. En un archivo se lee el
    pedazo que hace falta.
    """
    return '\n'.join(
        f'[{s["inicio"]:.1f}s -> {s["fin"]:.1f}s] {s["texto"]}'
        for s in transcripcion['segmentos']
    )


# ---------------------------------------------------------------------------
# Gatillos hablados
# ---------------------------------------------------------------------------

def cargar_gatillos(ruta=None):
    """Los gatillos desde gatillos.json. Son datos, no codigo.

    Cambiarlos es medir un video y editar un JSON, no tocar Python. Un archivo
    vacio o sin gatillos es un estado valido y esperado: la lista arranca vacia
    y se llena midiendo con material propio.
    """
    ruta = Path(ruta or config.GATILLOS)
    if not ruta.exists():
        raise RuntimeError(
            f'No existe {ruta}. Es la lista de gatillos hablados; si no hay ninguno todavia, '
            'tiene que existir igual con "gatillos": [].',
        )
    datos = json.loads(ruta.read_text(encoding='utf-8'))
    gatillos = datos.get('gatillos')
    if gatillos is None:
        raise RuntimeError(f'{ruta} no tiene la clave "gatillos".')

    compilados = []
    for gatillo in gatillos:
        try:
            patron = re.compile(gatillo['patron'], re.IGNORECASE)
        except (KeyError, re.error) as fallo:
            raise RuntimeError(
                f'El gatillo {gatillo.get("nombre", "(sin nombre)")} de {ruta} tiene un patron '
                f'que no compila: {fallo}',
            ) from fallo
        marca = gatillo.get('marca')
        if marca not in (None, 'corte', 'retomar'):
            raise RuntimeError(
                f'El gatillo {gatillo.get("nombre", "(sin nombre)")} de {ruta} tiene "marca": '
                f'{marca!r}. Los valores posibles son "corte" y "retomar".',
            )
        compilados.append({
            'nombre': gatillo.get('nombre', '(sin nombre)'),
            'patron': patron,
            'antes': float(gatillo.get('antes', 0)),
            'despues': float(gatillo.get('despues', 0)),
            'precision': gatillo.get('precision', 's/d'),
            'marca': marca,
        })
    return compilados


def _texto_y_posiciones(transcripcion, solo_palabras=False):
    """El texto hablado reconstruido, y de que palabra sale cada caracter.

    Devuelve (texto, posiciones), con una posicion por pieza:
    (caracter_inicio, caracter_fin, segundo_inicio, segundo_fin, texto).

    Whisper devuelve cada palabra CON su espacio adelante (" mucha"). Un join
    crudo deja espacios dobles y entonces ningun patron de dos palabras matchea
    nunca. Por eso se limpia palabra por palabra y se reconstruye el indice de
    caracteres a mano, para poder volver del match al tiempo.

    Sin tiempo por palabra se cae a los segmentos (resolucion de varios
    segundos), salvo que se pida `solo_palabras`: las marcas de corte cortan
    en el borde de una frase y con un segmento entero no hay borde.
    """
    piezas, posiciones, cursor = [], [], 0

    def sumar(texto, inicio, fin):
        nonlocal cursor
        texto = (texto or '').strip()
        if not texto:
            return
        if piezas:
            cursor += 1  # el espacio que separa esta pieza de la anterior
        piezas.append(texto)
        posiciones.append((cursor, cursor + len(texto), float(inicio), float(fin), texto))
        cursor += len(texto)

    for segmento in transcripcion['segmentos']:
        for palabra in segmento['palabras']:
            sumar(palabra['texto'], palabra['inicio'], palabra['fin'])
    if not piezas and not solo_palabras:
        for segmento in transcripcion['segmentos']:
            sumar(segmento['texto'], segmento['inicio'], segmento['fin'])
    return ' '.join(piezas), posiciones


def detectar_marcas(transcripcion, gatillos):
    """Las marcas habladas de corte, con el borde exacto de cada frase.

    Una marca es un gatillo con "marca" en gatillos.json: "corte" (cortar justo
    antes de la frase) o "retomar" (el video sigue con lo que viene justo
    despues). A diferencia de los demas gatillos no son candidatos: quien graba
    las dice a proposito para editar, y build las aplica solas (ver
    cortes_por_marcas).

    Devuelve [{tipo, gatillo, frase, inicio, fin, palabra, anterior, siguiente}]
    ordenadas por tiempo. `inicio` es donde arranca la primera palabra de la
    frase y `fin` donde termina la ultima; `palabra` es el indice de la primera
    palabra en el archivo (0 = el archivo arranca con la marca); `anterior` y
    `siguiente` son las palabras de al lado (inicio, fin), o None en un borde.
    Sin tiempo por palabra no devuelve nada: ver _texto_y_posiciones.
    """
    texto, posiciones = _texto_y_posiciones(transcripcion, solo_palabras=True)
    if not posiciones:
        return []
    marcas = []
    for gatillo in gatillos:
        if not gatillo.get('marca'):
            continue
        for hallazgo in gatillo['patron'].finditer(texto):
            dentro = [
                i for i, p in enumerate(posiciones)
                if p[0] < hallazgo.end() and p[1] > hallazgo.start()
            ]
            if not dentro:
                continue
            primera, ultima = dentro[0], dentro[-1]
            marcas.append({
                'tipo': gatillo['marca'],
                'gatillo': gatillo['nombre'],
                'frase': ' '.join(posiciones[i][4] for i in dentro),
                'inicio': posiciones[primera][2],
                'fin': posiciones[ultima][3],
                'palabra': primera,
                'anterior': posiciones[primera - 1][2:4] if primera > 0 else None,
                'siguiente': (
                    posiciones[ultima + 1][2:4] if ultima + 1 < len(posiciones) else None
                ),
            })
    marcas.sort(key=lambda m: m['inicio'])
    return marcas


def detectar_senales(transcripcion, gatillos, duracion=None):
    """Los tramos donde alguien avisa hablando que eso sobra. CANDIDATOS.

    No corta nada y no decide nada: devuelve ventanas para mirar primero. En la
    medicion de partida el recall de este mecanismo fue 22%, o sea que
    14 de cada 18 bloques que se terminaban cortando no llevaban ningun gatillo.
    Suma candidatos; no reemplaza leer la transcripcion entera.

    Dos detalles del mecanismo que costaron encontrar y que parecen adorno:

    1. El texto se reconstruye palabra por palabra (_texto_y_posiciones): un
       join crudo de lo que devuelve Whisper no matchea patrones de dos
       palabras.
    2. Sin tiempo por palabra se cae a los segmentos y la resolucion se degrada
       a varios segundos. Se sigue devolviendo algo, pero el llamador tiene que
       poder decir que la ventana es gruesa.

    Las marcas de corte tambien salen aca, como cualquier gatillo, para que
    senales.txt las muestre; quien las aplica es build (cortes_por_marcas).
    """
    texto, posiciones = _texto_y_posiciones(transcripcion)
    encontradas = []
    for gatillo in gatillos:
        for hallazgo in gatillo['patron'].finditer(texto):
            # Primero la palabra que contiene el arranque del match. El slack
            # de dos caracteres cubre que el match caiga sobre el espacio entre
            # dos palabras en vez de adentro de una; sin probar antes la que lo
            # contiene, un match que arranca justo en una palabra se asignaba a
            # la anterior (medido el 08/10/2026: "Corte aca" salia en 935,54 s,
            # el inicio de la palabra de antes, y no en 938,06 s).
            instante = next(
                (p[2] for p in posiciones if p[0] <= hallazgo.start() < p[1]), None,
            )
            if instante is None:
                instante = next(
                    (p[2] for p in posiciones if p[0] <= hallazgo.start() <= p[1] + 2), None,
                )
            if instante is None:
                continue
            fin = instante + gatillo['despues']
            if duracion is not None:
                # Se acota el fin, no solo el inicio: si no, una ventana de 45 s
                # cerca del final termina apuntando despues del archivo.
                fin = min(fin, duracion)
            encontradas.append({
                'gatillo': gatillo['nombre'],
                'frase': hallazgo.group(0),
                'precision': gatillo['precision'],
                'inicio': round(max(0.0, instante - gatillo['antes']), 2),
                'fin': round(fin, 2),
            })
    encontradas.sort(key=lambda s: s['inicio'])
    return encontradas


def texto_de_senales(senales, tiene_palabras):
    """El reporte de gatillos, con su advertencia pegada.

    La advertencia va siempre, tambien cuando no hubo ninguno: "sin gatillos" no
    significa "no hay nada que cortar", y ese malentendido es el unico modo en
    que este mecanismo hace dano.
    """
    lineas = []
    if not tiene_palabras:
        lineas.append(
            'OJO: esta transcripcion no trae tiempo por palabra, asi que las ventanas '
            'salen con resolucion de segmento (varios segundos). Volver a transcribir '
            'con --palabras para afinarlas.',
        )
        lineas.append('')
    if senales:
        lineas.append(f'{len(senales)} candidatos. NO son cortes: son tramos para mirar primero.')
        lineas.append('')
        for senal in senales:
            lineas.append(
                f'[{senal["inicio"]:8.2f} - {senal["fin"]:8.2f}]  {senal["gatillo"]:20s} '
                f'<< "{senal["frase"]}"   (precision {senal["precision"]})',
            )
        lineas.append('')
    else:
        lineas.append('Ningun gatillo hablado en esta transcripcion.')
        lineas.append('')
    lineas.append(
        'El recall de este mecanismo, en la medicion de partida, fue 22%: '
        '14 de cada 18 bloques que se terminaban cortando no llevaban gatillo. Hay que leer '
        'la transcripcion entera igual.',
    )
    return '\n'.join(lineas)


# ---------------------------------------------------------------------------
# De silencios y cortes a tramos que quedan
# ---------------------------------------------------------------------------

def fusionar(rangos):
    """Ordena y une los rangos que se solapan o apenas se tocan.

    Unir los que solo se tocan es lo que evita que un corte marcado a mano
    encimado a un silencio produzca un tramo de duracion negativa mas adelante.
    """
    ordenados = sorted([list(r) for r in rangos], key=lambda r: r[0])
    unidos = []
    for rango in ordenados:
        if unidos and rango[0] <= unidos[-1][1]:
            unidos[-1][1] = max(unidos[-1][1], rango[1])
        else:
            unidos.append(list(rango))
    return unidos


# Un tramo de 0.05 s o menos no es una decision de nadie: es un resto de
# redondeo entre dos cortes pegados. Valor de partida.
TRAMO_DESPRECIABLE = 0.05


def tramos_que_quedan(cortes, duracion):
    """El complemento de los cortes sobre [0, duracion]: lo que SE MANTIENE.

    Es el unico lugar donde se juntan los silencios automaticos con los cortes
    que decidio una persona. Los dos entran como rangos a sacar y salen como una
    sola lista de lo que queda.
    """
    quedan = []
    borde = 0.0
    for inicio, fin in fusionar(cortes):
        if inicio > borde:
            quedan.append([round(borde, 3), round(min(inicio, duracion), 3)])
        borde = max(borde, fin)
    if borde < duracion:
        quedan.append([round(borde, 3), round(duracion, 3)])
    return [t for t in quedan if (t[1] - t[0]) > TRAMO_DESPRECIABLE]


def sin_fragmentos_de_borde(tramos, pad=None):
    """Saca los tramos que no son mas largos que el margen de silencio.

    Un tramo asi no es contenido: es el aire que el corte de un silencio deja
    junto a lo que suena, pegado a algo que no suena. Pasa contra el borde del
    archivo y contra el borde de un corte que no deja margen (un "sacar", una
    marca): en el video del 07/10/2026, un silencio que arrancaba en 0,0 dejo
    un tramo de 0,12 s al principio de la tanda.

    Se puede sacar sin mirar donde esta porque entre dos silencios cortados un
    tramo con sonido mide al menos dos margenes MAS el sonido. En la zona de
    margen apretado (0,05 s por lado) eso deja afuera un sonido de 0,02 s o
    menos entre dos silencios: un clic, no una palabra.

    `pad` es el margen con que se cortaron los silencios de ese archivo (PAD si
    no se dice, o el de cortes.json: ver _margen).
    """
    pad = config.PAD if pad is None else pad
    return [t for t in tramos if (t[1] - t[0]) > pad + 1e-3]


def _pad_del_archivo(zona, pad=None):
    """El margen que le toca a un silencio segun donde arranca, en este archivo."""
    pad = config.PAD if pad is None else pad
    return lambda inicio: silencios.padding_de(inicio, zona, pad)


def _pide_refinar(decision, donde='cortes.json'):
    """Lo que pide "refinar" en la decision de un archivo (empalmes.opciones), o None."""
    return empalmes.opciones(decision.get('refinar'), donde)


def _margen(decision, donde='cortes.json'):
    """El margen de silencio de un archivo.

    "margen" de cortes.json si esta; si no, MARGEN_REFINADO cuando el archivo
    pide "refinar" (el refinado se midio con ese margen); si no, PAD, como
    siempre.
    """
    valor = decision.get('margen')
    if valor is None:
        return config.MARGEN_REFINADO if _pide_refinar(decision, donde) else config.PAD
    if isinstance(valor, bool) or not isinstance(valor, (int, float)) or not 0 <= valor < 1:
        raise RuntimeError(f'{donde} -> "margen" son segundos de aire a cada lado de un silencio, '
                           f'entre 0 y 1; vino {valor!r}.')
    return float(valor)


def _borde_antes(instante, anterior, silencios_, padding):
    """Donde empieza un corte que tiene que caer "justo antes" de `instante`.

    Si entre la palabra anterior y `instante` hay una pausa, el corte arranca
    donde arranca el corte de esa pausa (su inicio mas el margen): asi no queda
    un pedazo de aire, ni el arranque de la frase, colgando antes del corte. Se
    toma la primera pausa que empieza despues de la mitad de la palabra
    anterior; la mitad y no el final porque Whisper suele estirar el final de
    una palabra sobre la pausa que le sigue. Sin pausa, el corte arranca en
    `instante`. Sin palabra anterior, en 0.
    """
    if anterior is None:
        return 0.0
    mitad = (anterior[0] + anterior[1]) / 2
    for silencio in sorted(silencios_, key=lambda s: s['inicio']):
        if silencio['fin'] > mitad and silencio['inicio'] < instante:
            if silencio['inicio'] <= 1e-3:
                return 0.0
            return round(max(silencio['inicio'] + padding(silencio['inicio']), mitad), 3)
    return round(instante, 3)


def _borde_despues(instante, siguiente, silencios_, padding, duracion):
    """Donde termina un corte que tiene que caer "justo despues" de `instante`.

    El espejo de _borde_antes: si entre `instante` y la palabra siguiente hay
    una pausa, el corte llega hasta donde termina el corte de la ultima de
    esas pausas. Sin palabra siguiente, hasta el final del archivo.
    """
    if siguiente is None:
        return float(duracion)
    mitad = (siguiente[0] + siguiente[1]) / 2
    elegido = None
    for silencio in sorted(silencios_, key=lambda s: s['inicio']):
        if silencio['fin'] > instante and silencio['inicio'] < mitad:
            elegido = silencio
    if elegido is None:
        return round(instante, 3)
    if elegido['fin'] >= duracion - 1e-3:
        return float(duracion)
    return round(min(elegido['fin'] - padding(elegido['inicio']), mitad), 3)


def cortes_por_marcas(marcas, silencios_, duracion, padding):
    """Los rangos que sacan las marcas habladas de un archivo, y los avisos.

    La regla es la que usa quien graba (decision de partida, 08/10/2026):

      - "corte aca" (o "cortamos"): se corta justo antes de esa frase.
      - "retomamos" (o "continua el video"): el video sigue con lo que viene
        justo despues de esa frase.
      - Todo lo que hay entre las dos se va.

    Cuando el corte cruza de un archivo al siguiente se resuelve en cada
    archivo por separado, con dos reglas: una marca de corte sin retomar en el
    mismo archivo corta hasta el final; un archivo que ARRANCA con la marca de
    retomar (es lo primero que se dice) se corta desde 0 hasta despues de la
    frase.

    Un "retomamos" sin un corte antes y que no es lo primero del archivo NO
    corta nada: puede ser habla normal ("retomamos lo de antes"), y ante la
    duda no se corta. Se avisa para mirarlo.

    Lo que viene despues de retomar (un falso arranque, una frase repetida) no
    lo decide esta regla: se lee en la transcripcion como cualquier otro corte.

    Devuelve (rangos, avisos). Cada rango es {inicio, fin, detalle}.
    """
    rangos, avisos = [], []
    abierta = None
    for marca in marcas:
        if marca['tipo'] == 'corte':
            if abierta is None:
                abierta = marca
            continue
        if abierta is not None:
            rangos.append({
                'inicio': _borde_antes(abierta['inicio'], abierta['anterior'], silencios_, padding),
                'fin': _borde_despues(marca['fin'], marca['siguiente'], silencios_, padding, duracion),
                'detalle': f'"{abierta["frase"]}" ... "{marca["frase"]}"',
            })
            abierta = None
        elif marca['palabra'] == 0:
            rangos.append({
                'inicio': 0.0,
                'fin': _borde_despues(marca['fin'], marca['siguiente'], silencios_, padding, duracion),
                'detalle': f'el archivo arranca con "{marca["frase"]}"',
            })
        else:
            avisos.append(
                f'"{marca["frase"]}" en {marca["inicio"]:.2f} s no tiene una marca de corte antes '
                'y no es lo primero del archivo: no se corta. Mirarlo en la transcripcion.',
            )
    if abierta is not None:
        rangos.append({
            'inicio': _borde_antes(abierta['inicio'], abierta['anterior'], silencios_, padding),
            'fin': float(duracion),
            'detalle': f'"{abierta["frase"]}" sin retomar en este archivo: hasta el final',
        })
    return rangos, avisos


def _limite(valor, duracion, donde):
    """Un extremo de rango a segundos. "fin" es el final del archivo.

    Usar "X-999" como idioma para "hasta el final" se sostiene por un
    accidente controlado: un rango invertido se reinterpretaba como abierto. Eso
    funcionaba solo mientras el archivo durara mas de 999 segundos, y el dia que
    duraba menos el motor tomaba el 999 como corte real, el cursor no avanzaba y
    la cola salia DUPLICADA en el timeline. Un numero magico que depende de la
    duracion del archivo es una trampa que se vuelve a pisar, asi que aca la
    intencion se escribe: "fin".
    """
    if isinstance(valor, str):
        if valor.strip().lower() in ('fin', 'final'):
            return float(duracion)
        raise RuntimeError(
            f'No entiendo {valor!r} en {donde}. Se espera un numero de segundos o "fin".',
        )
    try:
        return float(valor)
    except (TypeError, ValueError):
        raise RuntimeError(
            f'No entiendo {valor!r} en {donde}. Se espera un numero de segundos o "fin".',
        ) from None


def leer_rangos(crudos, duracion, donde):
    """Rangos de cortes.json a [[inicio, fin], ...], con errores que se entienden.

    Con un split sin manejo de error, un rango mal escrito revienta con
    "too many values to unpack", que no dice cual de los
    cuarenta rangos del archivo era. Aca cada fallo nombra el rango y dice que
    se esperaba.
    """
    rangos = []
    for item in crudos or []:
        if isinstance(item, dict):
            if 'inicio' not in item or 'fin' not in item:
                raise RuntimeError(f'Falta "inicio" o "fin" en {item!r} ({donde}).')
            par = (item['inicio'], item['fin'])
        elif isinstance(item, (list, tuple)) and len(item) == 2:
            par = tuple(item)
        else:
            raise RuntimeError(
                f'No entiendo el tramo {item!r} de {donde}. Se esperan pares '
                '[inicio, fin] o objetos con "inicio" y "fin".',
            )
        inicio = _limite(par[0], duracion, donde)
        fin = _limite(par[1], duracion, donde)
        if fin <= inicio:
            raise RuntimeError(
                f'El tramo [{par[0]}, {par[1]}] de {donde} termina antes de empezar. '
                'Para decir "hasta el final del archivo", escribir "fin" como segundo '
                'valor.',
            )
        rangos.append([inicio, fin])
    return rangos


def leer_cortes(carpeta, cantidad_de_archivos):
    """cortes.json, o un error que explica como se escribe.

    Se acepta el atajo de un solo archivo (claves en la raiz) y la forma
    explicita por archivo. Lo que no se entiende aborta diciendo que formas si
    entiende: adivinar el shape de un archivo de decision es como se termina
    cortando un video contra la decision equivocada.
    """
    ruta = Path(carpeta) / 'cortes.json'
    if not ruta.exists():
        raise RuntimeError(
            f'Falta {ruta}, que es donde se escribe la decision de corte.\n'
            'La forma mas corta, para sacar solo los silencios:\n'
            '    {"sacar": []}\n'
            'Para sacar ademas unos tramos:\n'
            '    {"sacar": [[66.8, 73.5], [120.0, "fin"]]}\n'
            'Para dictar la decision final sin pasar por los silencios:\n'
            '    {"tramos": [[0, 66.8], [73.5, 120.0]]}',
        )
    try:
        datos = json.loads(ruta.read_text(encoding='utf-8'))
    except json.JSONDecodeError as fallo:
        raise RuntimeError(f'{ruta} no es JSON valido: {fallo}') from fallo
    if not isinstance(datos, dict):
        raise RuntimeError(f'{ruta} tiene que ser un objeto JSON, no {type(datos).__name__}.')

    por_archivo = datos.get('archivos')
    if por_archivo is None:
        # Atajo: con un solo archivo las claves van en la raiz.
        por_archivo = [{
            clave: datos[clave]
            for clave in ('sacar', 'tramos', 'momentos', 'silencios', 'zona_apretada', 'etiqueta',
                          'parches', 'margen', 'refinar', 'ruidos_decididos')
            if clave in datos
        }]
        if cantidad_de_archivos > 1:
            raise RuntimeError(
                f'{ruta} usa el atajo de un solo archivo, pero el analisis tiene '
                f'{cantidad_de_archivos}. Escribir "archivos": [ {{...}}, {{...}} ] con una '
                'entrada por archivo, en el mismo orden del analisis.',
            )
    if len(por_archivo) != cantidad_de_archivos:
        raise RuntimeError(
            f'{ruta} trae {len(por_archivo)} entradas en "archivos" y el analisis tiene '
            f'{cantidad_de_archivos}. Tiene que haber una por archivo, en el mismo orden.',
        )
    # "margen" y "refinar" en la raiz valen para cada archivo que no diga otra
    # cosa. Se arma una copia: lo que se escribe de vuelta es `datos`, y la
    # decision de cada archivo no se toca.
    comunes = {clave: datos[clave] for clave in ('margen', 'refinar') if clave in datos}
    if comunes and 'archivos' in datos:
        por_archivo = [dict(comunes, **decision) for decision in por_archivo]
    return datos, por_archivo, ruta


def leer_parches(decision, archivo, indice):
    """Los parches que cortes.json declara para un archivo, ya validados.

    Los tiempos pasan por leer_rangos, la misma lectura de los cortes: asi
    "fin" vale tambien aca y un rango al reves falla con el mismo mensaje. La
    zona y el paso a cuadros son de parches.normalizar. Sin "parches" devuelve
    una lista vacia, que es el caso de siempre.
    """
    donde = f'cortes.json, archivo {indice} -> "parches"'
    crudos = decision.get('parches')
    if crudos is None:
        return []
    if not isinstance(crudos, list):
        raise RuntimeError(f'{donde} tiene que ser una lista de parches.')
    leidos = []
    for numero, crudo in enumerate(crudos, 1):
        este = f'{donde}, parche {numero}'
        if not isinstance(crudo, dict) or 'desde' not in crudo or 'hasta' not in crudo:
            raise RuntimeError(
                f'No entiendo {crudo!r} ({este}). Un parche es un objeto con "desde", "hasta", '
                '"x", "y", "ancho", "alto" y "motivo".',
            )
        (desde, hasta), = leer_rangos([[crudo['desde'], crudo['hasta']]], archivo['duracion'], este)
        leidos.append(
            parches.normalizar(crudo, desde, hasta, archivo['info'], archivo['duracion'], este),
        )
    return leidos


def parches_declarados(trabajo, por_archivo):
    """Los parches de cada archivo del analisis, como {indice: [parche, ...]}.

    Es lo que cortes.json declara hoy, sin resolver ningun corte ni escribir
    nada. Lo usa ensamblar.py para comparar contra lo que el render dejo
    aplicado (parches.huella).
    """
    return {
        indice: leer_parches(decision, archivo, indice)
        for indice, (archivo, decision) in enumerate(zip(trabajo['archivos'], por_archivo))
    }


def resolver_tramos(decision, archivo, indice, automaticos=None):
    """Los tramos que quedan de un archivo, y como se llego a ellos.

    `automaticos` son los cortes de marcas y ruidos de cortes_automaticos(),
    que en el camino calculado se suman como un "sacar" mas.

    Dos caminos, y el que se uso se devuelve para que el reporte lo diga:

      literal  cortes.json trae "tramos" (o "momentos"): es la decision final.
               Se respeta el ORDEN EN QUE ESTAN, porque mover un bloque de lugar
               es una decision de edicion y no un desorden.
      calculado  cortes.json trae "sacar": se le suman los silencios detectados
               (salvo que se apaguen) y lo que queda es el complemento.

    PRECEDENCIA, y no es un detalle: si hay "sacar", manda "sacar", aunque el
    archivo tambien tenga "tramos". Es que build y render ESCRIBEN el resultado
    de vuelta como "tramos" —comparar.py lo necesita ahi para medir la propuesta
    contra el export final—, y sin esta regla ese resultado volveria a entrar
    como insumo en la corrida siguiente: se tocaria "sacar", no cambiaria nada, y
    nadie entenderia por que. Es la misma leccion de borrar los keeps del
    workfile antes de guardarlo: el archivo de decision guarda el INSUMO, y el resultado que ademas queda escrito es una salida, no
    una entrada.
    """
    duracion = archivo['duracion']
    donde = f'cortes.json, archivo {indice}'

    if 'sacar' not in decision and ('tramos' in decision or 'momentos' in decision):
        if _pide_refinar(decision, donde):
            raise RuntimeError(
                f'{donde}: "refinar" achica los cortes de una decision calculada ("sacar"). '
                'Con "tramos" la decision es literal y no se refina: sacar "refinar" o '
                'escribir la decision como "sacar".',
            )
        if 'momentos' in decision:
            # Mismo contrato que momentos.json de clips: un momento puede ser
            # varios pedazos no contiguos, y se pegan en el orden en que estan.
            crudos = []
            for momento in decision['momentos']:
                if isinstance(momento, dict) and momento.get('tramos'):
                    crudos.extend(momento['tramos'])
                else:
                    crudos.append(momento)
        else:
            crudos = decision['tramos']
        tramos = leer_rangos(crudos, duracion, donde)
        if not tramos:
            raise RuntimeError(f'{donde}: "tramos" vino vacio, no queda nada para armar.')
        for inicio, fin in tramos:
            if fin > duracion + 0.001:
                raise RuntimeError(
                    f'{donde}: el tramo [{inicio}, {fin}] se pasa de la duracion del archivo '
                    f'({duracion:.2f} s).',
                )
        return tramos, 'literal', []

    sacar = leer_rangos(decision.get('sacar'), duracion, f'{donde} -> "sacar"')
    cortes = list(sacar)
    # Las marcas habladas y los ruidos confirmados (cortes_automaticos) entran
    # como un rango mas a sacar, igual que los silencios.
    cortes += [[a['inicio'], a['fin']] for a in (automaticos or [])]
    usa_silencios = decision.get('silencios', True)
    margen = _margen(decision, donde)
    if usa_silencios:
        cortes += silencios.tramos_a_cortar(
            archivo['silencios'],
            duracion,
            # La zona de margen apretado se PUEDE declarar por archivo con
            # "zona_apretada" en cortes.json. Pero el default sigue siendo el de
            # partida: si no se declara, cada archivo
            # recibe config.ZONA_PRIMER_MINUTO (60 s) desde su propio arranque.
            # En un timeline de varias partes eso le aprieta el arranque al
            # cuerpo y al cierre tambien; para evitarlo hay
            # que poner "zona_apretada": 0 en esas entradas. Con 0 queda apagada.
            _zona(decision),
            pad=margen,
        )
    tramos = sin_fragmentos_de_borde(tramos_que_quedan(cortes, duracion), margen)
    if not tramos:
        raise RuntimeError(
            f'{donde}: no queda ni un tramo. Los cortes se comen el archivo entero; '
            'revisar "sacar" o apagar los silencios con "silencios": false.',
        )
    return tramos, ('calculado' if usa_silencios else 'calculado sin silencios'), sacar


def _zona(decision):
    """Los segundos de margen apretado de un archivo (ver resolver_tramos)."""
    return float(decision.get('zona_apretada', config.ZONA_PRIMER_MINUTO))


def _palabras_de(archivo):
    """La transcripcion adaptada de un archivo, o None si no tiene."""
    ruta = archivo.get('transcripcion')
    if not ruta or not Path(ruta).exists():
        return None
    datos = json.loads(Path(ruta).read_text(encoding='utf-8'))
    return adaptar_transcripcion(datos, Path(ruta).name)


def cortes_automaticos(trabajo, datos, por_archivo):
    """Los cortes que build aplica solo, ademas de los silencios: marcas y ruidos.

    Las dos cosas son opcionales y se prenden en analyze (--marcas, --ruidos):
    sin eso este motor se comporta como antes, que es lo que necesitan los
    consumidores que no las piden. Se apagan por archivo, o para todo el
    analisis, con "marcas": false o "ruidos": false en cortes.json.

    Un archivo con decision literal ("tramos" sin "sacar") no recibe nada: esa
    es la decision final. Tampoco recibe ruidos un archivo con "silencios":
    false, porque el corte de un ruido se define junto con el de sus silencios
    vecinos (ruidos.cortes_de_ruido).

    Devuelve ({indice: [{inicio, fin, origen, detalle}]}, avisos).
    """
    archivos = trabajo['archivos']
    gatillos = cargar_gatillos() if trabajo.get('marcas') else []
    automaticos, avisos = {}, []
    arrastre = None
    # Se recorre en el orden de la linea de tiempo ("orden" en cortes.json),
    # que es el que importa para avisar de una marca que cruza de archivo.
    orden = datos.get('orden')
    if not isinstance(orden, list) or sorted(orden) != list(range(len(archivos))):
        orden = list(range(len(archivos)))
    for indice in orden:
        archivo, decision = archivos[indice], por_archivo[indice]
        lista = []
        literal = 'sacar' not in decision and ('tramos' in decision or 'momentos' in decision)
        padding = _pad_del_archivo(_zona(decision), _margen(decision, f'cortes.json, archivo {indice}'))
        duracion = archivo['duracion']

        if trabajo.get('marcas') and datos.get('marcas', True) and decision.get('marcas', True):
            transcripcion = _palabras_de(archivo)
            if transcripcion is None or not transcripcion['tiene_palabras']:
                avisos.append(
                    f'[{indice}] sin transcripcion con tiempo por palabra: las marcas de corte '
                    'no se pueden buscar en este archivo.',
                )
                marcas = []
            else:
                marcas = detectar_marcas(transcripcion, gatillos)
            if arrastre is not None and not (marcas and marcas[0]['tipo'] == 'retomar'
                                             and marcas[0]['palabra'] == 0):
                avisos.append(
                    f'[{arrastre}] termina cortado por una marca de corte y [{indice}] no arranca '
                    'con la marca de retomar. Revisar el arranque de este archivo.',
                )
            rangos, avisos_marca = cortes_por_marcas(marcas, archivo['silencios'], duracion, padding)
            avisos += [f'[{indice}] {aviso}' for aviso in avisos_marca]
            arrastre = indice if rangos and rangos[-1]['fin'] >= duracion - 1e-3 else None
            if not literal:
                lista += [dict(r, origen='marca') for r in rangos]

        ruido = archivo.get('ruidos')
        if (ruido and not literal and datos.get('ruidos', True) and decision.get('ruidos', True)
                and decision.get('silencios', True)):
            rangos = ruidos.cortes_de_ruido(
                ruido.get('confirmados') or [], archivo['silencios'], duracion, padding,
            )
            for rango, confirmado in zip(rangos, ruido.get('confirmados') or []):
                lista.append({
                    'inicio': rango[0], 'fin': rango[1], 'origen': 'ruido',
                    'detalle': f'sonido sin palabras en {confirmado["inicio"]:.2f}-'
                               f'{confirmado["fin"]:.2f} s',
                })
        # The noise cuts an earlier analysis of the same audio decided (a reel body's recipe): applied like the ones
        # found here, so the refine adjusts their edges instead of keeping them as a content cut.
        decididos = decision.get('ruidos_decididos')
        if decididos and not literal and decision.get('silencios', True):
            for inicio, fin in leer_rangos(decididos, duracion, f'cortes.json, archivo {indice} -> "ruidos_decididos"'):
                lista.append({'inicio': inicio, 'fin': fin, 'origen': 'ruido',
                              'detalle': 'sonido sin palabras, decidido fuera de este análisis'})
        automaticos[indice] = lista
    return automaticos, avisos


# ---------------------------------------------------------------------------
# Corte por frame
# ---------------------------------------------------------------------------

def cuantizar(tramos, fps_num, fps_den, frecuencia):
    """Alinea cada tramo a la grilla de frames y DERIVA el audio del mismo frame.

    Es el corazon del render y la trampa mas cara de todo el motor. Si el video
    se corta por frame y el audio por tiempo decimal, cada empalme deja un resto
    de milisegundos que SE ACUMULA corte a corte: a los veinte empalmes el audio
    ya va corrido, y un video largo con los silencios sacados tiene cientos.
    Derivando la muestra del numero de frame, cada tramo dura exactamente lo
    mismo en las dos pistas y el desfase es cero por construccion.

    Asume tasa constante. Sobre material de tasa variable —OBS puede grabar
    asi— el numero de frame no mapea linealmente al tiempo y esta cuenta miente;
    por eso el render fuerza tasa constante en la salida y la verificacion
    compara los frames que salieron contra los esperados.
    """
    cuantizados = []
    for inicio, fin in tramos:
        frame_inicio = int(round(inicio * fps_num / fps_den))
        frame_fin = int(round(fin * fps_num / fps_den))
        if frame_fin <= frame_inicio:
            continue
        muestra_inicio = int(round(frame_inicio * fps_den * frecuencia / fps_num))
        muestra_fin = int(round(frame_fin * fps_den * frecuencia / fps_num))
        cuantizados.append((frame_inicio, frame_fin, muestra_inicio, muestra_fin))
    return cuantizados


_BANDERA_GRAFO = None


def bandera_de_filtergraph():
    """Como se le pasa a ESTE ffmpeg un filter_complex guardado en un archivo.

    Hay que pasarlo por archivo y no por linea de comandos: un video largo con
    trescientos silencios genera un grafo de decenas de miles de caracteres que
    en la linea de comandos de Windows no entra.

    Y la forma de hacerlo cambio. `-filter_complex_script` ya no sirve: ffmpeg
    lo ELIMINO: en ffmpeg 9.0.1 (el de esta maquina, verificado el
    20/09/2026) responde "Unrecognized option 'filter_complex_script'" y el
    render se pierde entero. El reemplazo es `-/filter_complex archivo`, la
    sintaxis general de leer el valor de una opcion desde un archivo, que existe
    desde ffmpeg 7.0.

    Se prueba con un encode de dos cuadros en vez de mirar el numero de version:
    la version dice que build es, no que opciones acepta ese build. El resultado
    se cachea en memoria del proceso.
    """
    global _BANDERA_GRAFO
    if _BANDERA_GRAFO is not None:
        return _BANDERA_GRAFO

    import tempfile

    _BANDERA_GRAFO = '-filter_complex_script'
    with tempfile.TemporaryDirectory() as temporal:
        prueba = Path(temporal) / 'grafo.txt'
        prueba.write_text('[0:v]null[vout]', encoding='utf-8')
        resultado = _correr([
            config.FFMPEG, '-v', 'error',
            '-f', 'lavfi', '-i', 'color=black:s=64x64:r=30:d=0.1',
            '-/filter_complex', str(prueba), '-map', '[vout]',
            '-f', 'null', '-',
        ])
        if resultado.returncode == 0:
            _BANDERA_GRAFO = '-/filter_complex'
    return _BANDERA_GRAFO


def huecos_de_cuadros(ruta, fps_num, fps_den):
    """Si el video de un archivo es una grilla continua de cuadros, sin huecos.

    Lee la marca de tiempo de cada paquete de video (sin decodificar nada) y
    busca saltos de mas de un cuadro y medio, o cuadros repetidos en el mismo
    instante. Devuelve {paquetes, huecos, mayor_salto, primer_hueco}: huecos ==
    0 quiere decir que el cuadro N de la fuente esta en N / fps, y entonces
    renumerar los cuadros (ver armar_filtergraph) no mueve ninguno de lugar.

    `primer_hueco` es el numero del primer cuadro que viene DESPUES de un
    salto, contando desde 0, o None si no hay ninguno. Todos los cuadros
    anteriores a ese estan en su lugar de la grilla; de ese en adelante, no se
    sabe. Es lo que le deja decidir a render si un hueco importa (ver
    renumerable): uno que cae despues del ultimo cuadro que usa algun tramo no
    puede correr ninguna imagen.

    Medido el 07/10/2026 sobre las dos tandas de OBS de ese dia: 56455 y 49347
    paquetes, cero huecos, a pesar de que el MKV guarda los tiempos redondeados
    al milisegundo. Las del 12/10/2026 si traen uno, y siempre en el mismo
    lugar: justo antes del ultimo cuadro (ver cola_suelta). No esta averiguado
    que cambio entre una fecha y la otra.
    """
    salida = _correr([
        config.FFPROBE, '-v', 'error', '-select_streams', 'v:0',
        '-show_entries', 'packet=pts_time', '-of', 'csv=p=0', str(ruta),
    ])
    if salida.returncode != 0:
        raise RuntimeError(
            f'ffprobe no pudo leer los paquetes de {ruta}:\n{(salida.stderr or "").strip()[-500:]}',
        )
    tiempos = sorted(
        float(linea.strip().strip(',')) for linea in salida.stdout.splitlines()
        if linea.strip().strip(',') not in ('', 'N/A')
    )
    paso = fps_den / fps_num
    saltos = [b - a for a, b in zip(tiempos, tiempos[1:])]
    fuera = [i + 1 for i, salto in enumerate(saltos) if salto > 1.5 * paso or salto < 0.5 * paso]
    return {
        'paquetes': len(tiempos),
        'huecos': len(fuera),
        'mayor_salto': round(max(saltos), 4) if saltos else 0.0,
        'primer_hueco': fuera[0] if fuera else None,
    }


def cola_suelta(medida, fps_num, fps_den):
    """Si lo unico irregular del archivo es su ultimo cuadro, donde termina la grilla.

    Es lo que deja OBS cuando se corta la grabacion: el ultimo cuadro que llego
    a escribir queda sin el anterior, o sin los dos anteriores. Medido el
    13/10/2026 en dos grabaciones del 12/10/2026, a 60 fps: en una, los ultimos
    cuadros estan en 751,667, 751,683 y 751,717 s (falta el de 751,700); en la
    otra faltan dos. Ese cuadro no esta donde lo pone la cuenta por cuadros, y
    un tramo que llegara hasta el final lo usaria corrido y pediria ademas
    cuadros que no existen.

    La condicion es estricta a proposito y no lleva ningun numero elegido: UN
    solo salto, y que sea el que queda justo antes del ultimo cuadro. Cualquier
    otra forma (un salto antes, dos saltos, mas de un cuadro despues del salto)
    no es este defecto y no se toca.

    Devuelve los segundos donde termina la grilla continua, que es donde
    analyze da por terminado el archivo, o None.
    """
    if medida['huecos'] != 1 or medida['primer_hueco'] != medida['paquetes'] - 1:
        return None
    return medida['primer_hueco'] * fps_den / fps_num


def renumerable(medida, segmentos):
    """Si renumerar esta fuente no mueve ninguno de los cuadros que se usan.

    Sin huecos, siempre. Con huecos, solo si el primero cae despues del ultimo
    cuadro que usa algun tramo: los cuadros anteriores al primer salto estan en
    su lugar de la grilla, y los que vienen despues no los pide nadie, asi que
    no hay imagen que se pueda correr. Un hueco antes de eso deja todo como
    estaba: no se renumera.

    `segmentos` son los tramos ya cuantizados de esa fuente (cuantizar).
    Devuelve (si o no, ultimo): `ultimo` es el numero del cuadro donde termina
    el tramo que mas lejos llega, que es el que hay que comparar con
    primer_hueco y el que render muestra.
    """
    ultimo = max(fin for _, fin, _, _ in segmentos)
    if medida['huecos'] == 0:
        return True, ultimo
    return medida['primer_hueco'] >= ultimo, ultimo


def armar_filtergraph(segmentos_por_entrada, solo_video=False, rejilla=None,
                      parches_por_entrada=None):
    """El filter_complex que corta y concatena TODO en un solo pase.

    Un pase y no un archivo por tramo: sin archivos intermedios no hay encodes
    encadenados y no se paga perdida dos veces.

    El grafo escala con la cantidad de tramos. Un video largo con trescientos
    silencios genera unos seiscientos filtros y un split de trescientas salidas,
    que en la linea de comandos de Windows no entra: por eso se escribe a un
    archivo y se pasa con la bandera que elige bandera_de_filtergraph().

    LA REJILLA, y por que existe. El MKV de OBS guarda las marcas de tiempo
    redondeadas al milisegundo; el audio es exacto porque se cuenta por
    muestras. Con cientos de tramos, cada tramo de video dura +-1 ms distinto
    que su audio, `concat` rellena cada tramo hasta la pista mas larga y esa
    diferencia se acumula. Medido el 07/10/2026 con 438 tramos: 65 ms de deriva,
    `-fps_mode cfr` duplico 4 cuadros (87365 contra 87361) y el PSNR de --verify
    dio 35 dB porque compara por numero de cuadro. Renumerar antes de cortar
    (`settb=1/fps,setpts=N` en el video, `asetpts=N/SR/TB` en el audio) deja
    cada cuadro y cada muestra en su lugar exacto: 87361 de 87361, desfase 0 ms
    y 53,2 dB.

    `rejilla` es una lista con una entrada por archivo: (fps_num, fps_den) para
    renumerar ese archivo, o None para dejarlo como viene. Solo vale renumerar
    una fuente SIN huecos de cuadros (huecos_de_cuadros): con un hueco, el
    cuadro de despues pasaria a ocupar el lugar del que falta y desde ahi la
    imagen iria adelantada. La unica excepcion es un hueco que cae despues del
    ultimo cuadro que usa algun tramo, que no puede correr nada (renumerable).
    Sin `rejilla` el grafo es el de antes, que es lo que reciben los que llaman
    con un solo argumento.

    `parches_por_entrada` es una lista con una entrada por archivo: los parches
    de ese archivo (parches.normalizar), o una lista vacia. Se aplican sobre la
    imagen de la fuente ANTES del split, por numero de cuadro del original:
    por eso un parche no depende de donde caigan los cortes (ver parches.py).
    Sin parches el grafo es, letra por letra, el de antes.
    """
    lineas = []
    salidas = 0
    for entrada, segmentos in enumerate(segmentos_por_entrada):
        if not segmentos:
            continue
        cantidad = len(segmentos)
        grilla = rejilla[entrada] if rejilla and entrada < len(rejilla) else None
        previo_video = f'settb={grilla[1]}/{grilla[0]},setpts=N,' if grilla else ''
        previo_audio = 'asetpts=N/SR/TB,' if grilla else ''
        cabecera = f'[{entrada}:v]{previo_video}'
        if parches_por_entrada and entrada < len(parches_por_entrada) and parches_por_entrada[entrada]:
            tapado, cabecera = parches.cadena(
                cabecera, parches_por_entrada[entrada], f'p{entrada}', renumerada=grilla is not None,
            )
            lineas += tapado
        lineas.append(
            f'{cabecera}split={cantidad}'
            + ''.join(f'[sv{entrada}_{j}]' for j in range(cantidad)),
        )
        if not solo_video:
            lineas.append(
                f'[{entrada}:a]{previo_audio}asplit={cantidad}'
                + ''.join(f'[sa{entrada}_{j}]' for j in range(cantidad)),
            )
        for j, (frame_inicio, frame_fin, muestra_inicio, muestra_fin) in enumerate(segmentos):
            lineas.append(
                f'[sv{entrada}_{j}]trim=start_frame={frame_inicio}:end_frame={frame_fin},'
                f'setpts=PTS-STARTPTS[V{salidas}]',
            )
            if not solo_video:
                lineas.append(
                    f'[sa{entrada}_{j}]atrim=start_sample={muestra_inicio}:'
                    f'end_sample={muestra_fin},asetpts=PTS-STARTPTS[A{salidas}]',
                )
            salidas += 1
    if salidas == 0:
        raise RuntimeError('No quedan tramos para renderizar.')
    if solo_video:
        lineas.append(
            ''.join(f'[V{k}]' for k in range(salidas)) + f'concat=n={salidas}:v=1:a=0[vout]',
        )
    else:
        lineas.append(
            ''.join(f'[V{k}][A{k}]' for k in range(salidas))
            + f'concat=n={salidas}:v=1:a=1[vout][aout]',
        )
    return ';\n'.join(lineas), salidas


def renderizar(entradas, segmentos_por_entrada, destino, fps_num, fps_den, frecuencia,
               canales, encoder, etiquetas_color, grafo_en, calidad=None, rejilla=None,
               parches_por_entrada=None):
    """Escribe el mp4 ya editado. Un solo pase de encode.

    El grafo queda escrito en la carpeta de trabajo y no se borra: cuando un
    render de trescientos tramos falla, lo primero que se quiere mirar es el
    grafo que se le paso, y en un temporal de Windows ya no esta.

    La calidad y el preset salen de config segun el encoder. Un solo numero
    --crf usado como CRF en x264 y como CQ en NVENC mezcla escalas distintas y
    no comparables, y el --preset se ignora en silencio cuando el encoder es
    NVENC: cada uno cree estar usando algo que no se aplica.

    `calidad` pisa el numero de entrega: es lo que usa --mezzanine para pedir
    config.CALIDAD_MEZZANINE. Sin eso va el de entrega de ese encoder.

    Los parches (`parches_por_entrada`) van en este mismo pase: tapar no suma
    un encode.
    """
    grafo, cantidad = armar_filtergraph(
        segmentos_por_entrada, rejilla=rejilla, parches_por_entrada=parches_por_entrada,
    )
    Path(grafo_en).write_text(grafo, encoding='utf-8')

    if calidad is None:
        calidad = config.calidad_de(encoder)
    preset = config.preset_de(encoder)
    if encoder == 'h264_nvenc':
        argumentos_video = [
            '-c:v', 'h264_nvenc', '-preset', preset, '-tune', 'hq',
            '-rc', 'vbr', '-cq', str(calidad), '-b:v', '0', '-profile:v', 'high',
        ]
    elif encoder == config.VIDEOTOOLBOX:
        argumentos_video = config.argumentos_videotoolbox(calidad)
    else:
        argumentos_video = [
            '-c:v', 'libx264', '-preset', preset, '-crf', str(calidad),
            '-profile:v', 'high',
        ]

    comando = [config.FFMPEG, '-y', '-hide_banner', '-loglevel', 'error', '-stats']
    for entrada in entradas:
        comando += ['-i', str(entrada)]
    comando += [
        bandera_de_filtergraph(), str(grafo_en),
        '-map', '[vout]', '-map', '[aout]',
        *argumentos_video, '-pix_fmt', 'yuv420p', *etiquetas_color,
        # Tasa constante forzada: los tramos se cortaron por numero de frame, y
        # una salida de tasa variable no tendria la cantidad de frames que esa
        # cuenta predice, con lo cual la verificacion no podria decir nada.
        '-fps_mode', 'cfr', '-r', f'{fps_num}/{fps_den}',
        '-c:a', 'aac', '-b:a', config.BITRATE_AUDIO, '-ar', str(frecuencia),
        '-ac', str(canales),
        '-movflags', '+faststart', str(destino),
    ]
    resultado = subprocess.run(comando, capture_output=True, text=True,
                               encoding='utf-8', errors='replace')
    if resultado.returncode != 0:
        raise RuntimeError(
            f'ffmpeg fallo renderizando {destino}:\n{(resultado.stderr or "")[-2000:]}\n'
            f'El grafo que se le paso quedo en {grafo_en}.',
        )
    return cantidad


def psnr_de(entradas, segmentos_por_entrada, destino, grafo_en, rejilla=None, parches_=None):
    """PSNR del render contra los mismos cortes sobre el original, sin encodear.

    La referencia se arma en memoria con el mismo grafo, asi que se compara
    contra lo que el render deberia haber dado y no contra el archivo entero.

    Numerar los frames de los DOS lados no es opcional: sin eso el filtro psnr
    empareja por marca de tiempo, y un corrimiento de un solo frame hunde el
    resultado aunque la imagen sea perfecta. Es la trampa que hace parecer rota
    la verificacion cuando lo que esta mal es la comparacion.

    EL ORDEN DE LOS DOS FILTROS IMPORTA. Al reves, `setpts=N,settb=AVTB` fija
    la marca de tiempo al numero de
    frame EN LA BASE DE TIEMPO QUE TRAE CADA LADO, y recien despues cambia la
    base, que reescala lo que acaba de fijar. Los dos lados no traen la misma
    base —medido el 20/09/2026 sobre material sintetico, la referencia salia en
    1/1000 y el mp4 renderizado en 1/15360— asi que el frame N de uno quedaba en
    otro instante que el frame N del otro y la comparacion emparejaba frames
    distintos: 17.7 dB con dos encoders distintos, o sea un numero que hablaba
    de la comparacion y no del render. Poniendo `settb=AVTB,setpts=N` primero se
    unifica la base y despues se numera, el frame N es el frame N en los dos
    lados, y el mismo render da 61.7 dB.

    Es caro: decodifica todo el material dos veces. Por eso va detras de
    --verify y no corre siempre.

    CON PARCHES (`parches_`, la lista de parches.aplicados) el render ya no es
    el original recortado: donde hay un parche la imagen cambio a proposito, y
    el promedio de siempre bajaria por una diferencia que se pidio. No se
    resuelve bajando el minimo. Se parte la pregunta en dos, y cada mitad
    conserva el minimo de siempre (config.PSNR_MINIMO):

      1. Fuera de los parches no se toco nada. Se tapa de negro la zona de cada
         parche en los DOS lados, en sus cuadros, y se mide todo el cuadro
         contra el original recortado SIN parches. Es el numero de siempre, y
         no depende del filtro que tapa: si ese filtro tocara algo fuera de lo
         declarado, la referencia no lo tendria.
      2. Adentro de cada parche esta el parche, en todos sus cuadros. Las zonas
         se juntan en pocas cajas (parches._cajas) y la caja del render se
         compara contra la del original con todos los parches puestos, en los
         cuadros de sus parches. Lo que cuenta es el PEOR cuadro, no el
         promedio: un solo cuadro con el dato a la vista es el fallo que
         importa, y en un promedio de miles se pierde. Cada parche reporta el
         peor cuadro de su caja.

    La segunda mitad no repite la cuenta del render. El render tapa por numero
    de cuadro del original, antes de cortar; aca la zona se busca por numero de
    cuadro del render (parches.en_la_salida), despues de cortar. Si las dos
    cuentas no coinciden en un cuadro, ese cuadro sale sin parche de un lado y
    con parche del otro, y el peor cuadro lo muestra.

    Medido el 13/10/2026 sobre un recorte de 2560x1440, con renders mal hechos
    a proposito y libx264 (CRF 15, preset veryfast): con el parche bien puesto
    el peor cuadro de la zona dio 58,6 dB. Con el parche empezando UN cuadro tarde, el promedio
    de la zona dio 45,8 dB, que pasa el minimo, y el peor cuadro 23,1, que no.
    Sin el parche, 23,1. Con la zona corrida 40 pixeles, 33,2, y ahi el numero
    de fuera de los parches bajo de 51,0 a 48,2 sin llegar a fallar: el
    promedio de todo el cuadro solo no alcanza para ver un parche mal puesto.

    Lo que esto NO ve: si la zona declarada cubre el dato, ni si el desenfoque
    alcanza para que no se lea. Eso se mira en las capturas (parches.capturar).

    Devuelve (valor, detalle, zonas). `zonas` va en el orden de los parches que
    tienen algun cuadro en el render: [(parche, promedio, peor)]. Sin parches
    es una lista vacia y el grafo es el de siempre.
    """
    # La referencia se arma con la MISMA rejilla que el render: si el render
    # renumero los cuadros y la referencia no, las dos cuentan cuadros
    # distintos y el PSNR mide la comparacion, no la imagen.
    grafo, _ = armar_filtergraph(segmentos_por_entrada, solo_video=True, rejilla=rejilla)
    indice_render = len(entradas)
    salidas, verificados, caja_de = ['[cmp]'], [], []
    if parches_ and any(parche['salida'] for parche in parches_):
        lineas, salidas, verificados, caja_de = parches.grafo_de_verificacion(
            parches_, indice_render,
        )
        grafo_completo = ';\n'.join([grafo] + lineas)
    else:
        grafo_completo = (
            grafo
            + ';[vout]settb=AVTB,setpts=N[ref]'
            + f';[{indice_render}:v]settb=AVTB,setpts=N[dis]'
            + ';[dis][ref]psnr[cmp]'
        )
    Path(grafo_en).write_text(grafo_completo, encoding='utf-8')

    comando = [config.FFMPEG, '-hide_banner', '-loglevel', 'info']
    for entrada in entradas:
        comando += ['-i', str(entrada)]
    comando += ['-i', str(destino), bandera_de_filtergraph(), str(grafo_en)]
    for salida in salidas:
        comando += ['-map', salida, '-f', 'null', '-']
    resultado = _correr(comando)
    if not verificados:
        hallazgos = re.findall(r'average:([\d.]+|inf)', resultado.stderr or '')
        if not hallazgos:
            # Devolver None en silencio hace que "no se pudo medir" y
            # "midio mal" se vean igual. Se dice.
            return None, (resultado.stderr or '').strip()[-500:], []
        return hallazgos[-1], None, []

    # Con parches hay un filtro psnr por comparacion y cada uno imprime su
    # linea. ffmpeg los nombra Parsed_psnr_<n>, con n creciente en el orden en
    # que aparecen en el grafo, que es el de `salidas`: primero [cmp], despues
    # una por caja. Si no salen todas no se adivina cual falta.
    esperadas = len(salidas)
    hallazgos = sorted(
        (int(numero), promedio, peor)
        for numero, promedio, peor in re.findall(
            r'Parsed_psnr_(\d+)[^\n]*?average:([\d.]+|inf) min:([\d.]+|inf)', resultado.stderr or '',
        )
    )
    if len(hallazgos) != esperadas:
        return None, (
            f'se esperaban {esperadas} mediciones (el cuadro y {esperadas - 1} cajas de '
            f'parches) y ffmpeg devolvio {len(hallazgos)}. '
            f'{(resultado.stderr or "").strip()[-400:]}'
        ), []
    zonas = [
        (parche, hallazgos[1 + caja][1], hallazgos[1 + caja][2])
        for parche, caja in zip(verificados, caja_de)
    ]
    return hallazgos[0][1], None, zonas


def verificar_salida(destino, frames_esperados, tramos_esperados):
    """Mira lo que quedo escrito y devuelve (lineas del reporte, problemas).

    Una verificacion que solo imprime numeros y no falla nunca, con ningun
    valor, es una verificacion que nadie mira:
    aca los problemas vuelven al llamador y cortan la entrega.
    """
    datos = probar_salida(destino)
    streams = {s.get('codec_type'): s for s in datos.get('streams', [])}
    video = streams.get('video', {})
    audio = streams.get('audio', {})

    lineas = []
    problemas = []

    if not video:
        problemas.append('el archivo de salida no tiene stream de video')
        return lineas, problemas

    tamano_mb = Path(destino).stat().st_size / 1e6
    lineas.append(f'{Path(destino).name}  ({tamano_mb:.1f} MB, {tramos_esperados} tramos)')
    lineas.append(
        f'  video: {video.get("codec_name")} {video.get("width")}x{video.get("height")} '
        f'{video.get("pix_fmt")} rango={video.get("color_range")} '
        f'espacio={video.get("color_space")} @ {video.get("r_frame_rate")}',
    )

    frames = video.get('nb_frames')
    if frames and str(frames).isdigit():
        frames = int(frames)
        lineas.append(f'  fotogramas: {frames} (esperados {frames_esperados})')
        if frames != frames_esperados:
            problemas.append(
                f'salieron {frames} fotogramas y se esperaban {frames_esperados}. '
                'Suele pasar con material de tasa variable, que al forzar tasa constante '
                'duplica o descarta cuadros.',
            )
    else:
        # nb_frames puede venir vacio segun el contenedor. Decirlo, en vez de
        # dejar pasar la comparacion como si hubiera dado bien.
        lineas.append(
            f'  fotogramas: el contenedor no los declara, no se pudo comparar contra '
            f'{frames_esperados}',
        )

    duracion_video = float(video.get('duration') or 0)
    duracion_audio = float(audio.get('duration') or 0)
    if duracion_video and duracion_audio:
        desfase = abs(duracion_video - duracion_audio)
        lineas.append(
            f'  desfase video/audio: {desfase * 1000:.0f} ms '
            f'(v {duracion_video:.3f}s / a {duracion_audio:.3f}s)',
        )
        # Medio frame a 30 fps. Mas que eso ya no es redondeo del contenedor.
        if desfase > 0.017:
            problemas.append(f'el video y el audio quedaron corridos {desfase * 1000:.0f} ms')
    return lineas, problemas


# ---------------------------------------------------------------------------
# fcpxml
# ---------------------------------------------------------------------------

def armar_fcpxml(archivos, nombre_proyecto):
    """Un FCPXML 1.10 con N originales en un solo spine, sin recodificar nada.

    Es un archivo de texto que describe el timeline y referencia los originales:
    generarlo no necesita ningun editor instalado, y en esta maquina no hay
    ninguno. Existe para el dia que el material tenga que seguir a mano.

    Dos lecciones que valen para cualquier salida contada por frame:

    1. El timebase va como fraccion EXACTA, no redondeado. NTSC es 30000/1001;
       con round(fps) el clip real no cae en la grilla del formato declarado.
    2. Nunca se declaran mas frames de los que el video tiene. Si el audio es
       mas largo que la imagen, declarar la duracion del contenedor hace que el
       timeline prometa cuadros que no existen. Se usa el menor de los dos.

    No lleva retime por velocidad: acelerar en el editor no corrige el
    tono del audio y habria que activarlo clip por clip en cientos de clips. La
    aceleracion se hace en el encode, que es lo que hace pegar.py.

    El audio se declara con lo que midio ffprobe en analyze (archivo['audio']),
    no con valores fijos: estereo a 48k escrito a mano hace que el editor
    reinterprete un original mono o a 44.1k. Un archivo sin pista no declara
    audio, y un atributo que ffprobe no devolvio se omite en vez de inventarse.
    """
    primero = archivos[0]['info']
    num, den = primero['fps_num'], primero['fps_den']
    fps = num / den
    ancho, alto = primero['ancho'], primero['alto']

    def tb(frames):
        """F frames como racional en la base del archivo: "{F*den}/{num}s"."""
        return f'{int(frames) * den}/{num}s'

    recursos, clips = [], []
    posicion = 0

    for indice, archivo in enumerate(archivos):
        referencia = f'r{indice + 2}'
        info = archivo['info']
        nombre = Path(archivo['ruta']).stem
        etiqueta = archivo.get('etiqueta') or nombre
        url = Path(archivo['ruta']).resolve().as_uri()

        duracion_video = info.get('duracion_video') or archivo['duracion']
        total = round(min(archivo['duracion'], duracion_video) * fps)

        if (info['fps_num'], info['fps_den']) != (num, den) or \
                info['ancho'] != ancho or info['alto'] != alto:
            print(
                f'  Aviso: "{nombre}" es {info["ancho"]}x{info["alto"]} @ '
                f'{info["fps_num"]}/{info["fps_den"]} y el timeline se declara '
                f'{ancho}x{alto} @ {num}/{den}. El editor lo va a reinterpretar.',
            )

        audio = archivo.get('audio')
        atributos_audio = ''
        if audio:
            atributos_audio = ' hasAudio="1" audioSources="1"'
            if audio.get('canales'):
                atributos_audio += f' audioChannels="{audio["canales"]}"'
            if audio.get('frecuencia'):
                atributos_audio += f' audioRate="{audio["frecuencia"]}"'
        recursos.append(
            f'\t\t<asset id="{referencia}" name="{nombre}" start="0s" hasVideo="1" '
            f'format="r1"{atributos_audio} '
            f'duration="{tb(total)}">\n'
            f'\t\t\t<media-rep kind="original-media" src="{url}" />\n'
            f'\t\t</asset>',
        )

        primero_del_bloque = True
        for inicio, fin in archivo['tramos']:
            frame_inicio = round(inicio * fps)
            frame_fin = round(fin * fps)
            largo = frame_fin - frame_inicio
            if largo <= 0:
                continue
            marca = ''
            if primero_del_bloque:
                marca = (
                    f'\n\t\t\t\t\t\t<marker start="{tb(frame_inicio)}" duration="{tb(1)}" '
                    f'value="{etiqueta}" />'
                )
                primero_del_bloque = False
            if marca:
                clips.append(
                    f'\t\t\t\t\t<asset-clip name="{etiqueta}" ref="{referencia}" '
                    f'offset="{tb(posicion)}" duration="{tb(largo)}" '
                    f'start="{tb(frame_inicio)}" tcFormat="NDF">{marca}\n'
                    f'\t\t\t\t\t</asset-clip>',
                )
            else:
                clips.append(
                    f'\t\t\t\t\t<asset-clip name="{etiqueta}" ref="{referencia}" '
                    f'offset="{tb(posicion)}" duration="{tb(largo)}" '
                    f'start="{tb(frame_inicio)}" tcFormat="NDF" />',
                )
            posicion += largo

    recursos_xml = '\n'.join(recursos)
    clips_xml = '\n'.join(clips)

    # La secuencia toma el audio del primer archivo que tenga pista. Solo se
    # declara lo que tiene nombre en el vocabulario de FCPXML; un layout o una
    # frecuencia fuera de esas listas se omite y el editor usa el suyo.
    atributos_secuencia = ''
    audio_secuencia = next((a['audio'] for a in archivos if a.get('audio')), None)
    if audio_secuencia:
        layout = {1: 'mono', 2: 'stereo', 6: 'surround'}.get(audio_secuencia.get('canales'))
        tasa = {
            32000: '32k', 44100: '44.1k', 48000: '48k', 88200: '88.2k',
            96000: '96k', 176400: '176.4k', 192000: '192k',
        }.get(audio_secuencia.get('frecuencia'))
        if layout:
            atributos_secuencia += f' audioLayout="{layout}"'
        if tasa:
            atributos_secuencia += f' audioRate="{tasa}"'
    return f'''<?xml version='1.0' encoding='utf-8'?>
<fcpxml version="1.10">
\t<resources>
\t\t<format id="r1" name="FFVideoFormatRateUndefined" frameDuration="{den}/{num}s" width="{ancho}" height="{alto}" colorSpace="1-1-1 (Rec. 709)" />
{recursos_xml}
\t</resources>
\t<library>
\t\t<event name="Editado">
\t\t\t<project name="{nombre_proyecto}">
\t\t\t\t<sequence format="r1" tcStart="0s" tcFormat="NDF"{atributos_secuencia}>
\t\t\t\t\t<spine>
{clips_xml}
\t\t\t\t\t</spine>
\t\t\t\t</sequence>
\t\t\t</project>
\t\t</event>
\t</library>
</fcpxml>'''


def verificar_fcpxml(ruta):
    """Chequea que el XML parsee y que cada original siga donde dice.

    Verificar la salida contra la realidad y no solo escribirla: un fcpxml que
    apunta a un archivo movido se importa igual y falla recien adentro del
    editor, cuando ya nadie se acuerda de este paso.
    """
    import xml.etree.ElementTree as ET
    from urllib.parse import unquote, urlparse

    raiz = ET.parse(ruta).getroot()
    faltan = []
    for asset in raiz.findall('.//asset'):
        representacion = asset.find('media-rep')
        if representacion is None:
            continue
        camino = unquote(urlparse(representacion.get('src')).path)
        # El URI de Windows queda como /C:/... y esa barra de adelante sobra.
        if camino.startswith('/') and ':' in camino[:4]:
            camino = camino[1:]
        if not Path(camino).exists():
            faltan.append((asset.get('name'), camino))
    cantidad = len(raiz.findall('.//asset-clip'))
    return cantidad, faltan


# ---------------------------------------------------------------------------
# El workfile
# ---------------------------------------------------------------------------

def escribir_trabajo(carpeta, datos):
    """trabajo.json, escrito de forma atomica.

    Atomico porque el panel puede estar leyendolo mientras se escribe, igual que
    progreso.json.
    """
    ruta = Path(carpeta) / 'trabajo.json'
    temporal = ruta.with_suffix('.json.tmp')
    datos['actualizado'] = _ahora()
    temporal.write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding='utf-8')
    temporal.replace(ruta)
    return ruta


def leer_trabajo(carpeta):
    """trabajo.json, o un error que dice que hay que analizar primero."""
    ruta = Path(carpeta) / 'trabajo.json'
    if not ruta.exists():
        raise RuntimeError(
            f'Falta {ruta}. Correr primero:\n'
            f'    python editar.py analyze --slug {Path(carpeta).name} <archivos...>',
        )
    datos = json.loads(ruta.read_text(encoding='utf-8'))
    for archivo in datos.get('archivos', []):
        ruta_original = Path(archivo['ruta'])
        if not ruta_original.exists():
            raise RuntimeError(
                f'El analisis apunta a {ruta_original}, que ya no existe. '
                'Si se movio el original, volver a correr analyze.',
            )
        # Sin guardar nada de las fuentes, ningun subcomando puede saber si el
        # workfile corresponde a los archivos que uno cree. Se guarda el
        # tamano y la fecha, y se avisa si cambiaron: no corta, porque un remux
        # legitimo tambien los cambia, pero deja de ser invisible.
        estado = ruta_original.stat()
        if archivo.get('tamano') and archivo['tamano'] != estado.st_size:
            print(
                f'Aviso: {ruta_original.name} cambio de tamano desde el analisis. '
                'Los silencios guardados pueden no corresponder; volver a correr analyze.',
                file=sys.stderr,
            )
    return datos


def nombres_de_transcripcion(carpeta, indice):
    """Donde van la transcripcion de un archivo. El primero usa el nombre pelado.

    El caso comun es un solo video y ahi los nombres son transcripcion.txt y
    transcripcion.json, que es lo que esperan ritmo.py y aprender.py. Con varias
    partes, las demas llevan su indice.
    """
    sufijo = '' if indice == 0 else f'-{indice}'
    carpeta = Path(carpeta)
    return carpeta / f'transcripcion{sufijo}.txt', carpeta / f'transcripcion{sufijo}.json'


# ---------------------------------------------------------------------------
# Subcomandos
# ---------------------------------------------------------------------------

def cmd_analyze(args):
    """Mide cada archivo una vez y guarda el resultado caro.

    Los silencios se detectan SIEMPRE, tambien sin --transcribe: ese es el
    camino barato y es el caso principal del video largo. Exigir una
    transcripcion con tiempo por palabra de veinticinco minutos solo para sacar
    las pausas seria cambiar el camino barato por el caro.

    No se transcodea nada. Convertir todo a H.264 8 bits solo hace falta para un
    editor que no decodifica HEVC de 10 bits; aca la entrega la hace ffmpeg, que
    lo lee sin problema, y ese pase de encode entero por archivo se ahorra. Del
    codec solo se deja constancia en el reporte.

    La duracion que queda guardada es la del contenedor, salvo en un caso: una
    grabacion de OBS que termina con el ultimo cuadro suelto (cola_suelta) se
    da por terminada donde termina su grilla continua de cuadros, uno o dos
    cuadros antes. Lo imprime y lo deja escrito en trabajo.json ("cola").

    --ruidos confirma, en cada archivo transcripto, los tramos con sonido y sin
    palabras (ruidos.py). Es caro —otra pasada del transcriptor sobre los
    recortes— y por eso vive aca y no en build. --marcas deja escrito en
    trabajo.json que build aplique las marcas habladas de corte; las marcas en
    si se buscan en build, que es barato y asi toma los cambios de
    gatillos.json sin volver a analizar.
    """
    config.exigir_ffmpeg()
    carpeta = config.carpeta_trabajo(args.slug)
    print(f'Carpeta de trabajo: {carpeta}')

    pedidos = set()
    crudo = (args.transcribe or '').strip().lower()
    if crudo == 'all':
        pedidos = set(range(len(args.archivos)))
    elif crudo not in ('', 'none'):
        try:
            pedidos = {int(x) for x in crudo.split(',') if x.strip()}
        except ValueError:
            print(
                f'--transcribe no entiende {args.transcribe!r}. Se esperan indices de archivo '
                '("0", "0,1"), "all" o "none".',
                file=sys.stderr,
            )
            return 1
    fuera = {i for i in pedidos if i >= len(args.archivos)}
    if fuera:
        print(
            f'--transcribe pide el indice {sorted(fuera)[0]} y solo se pasaron '
            f'{len(args.archivos)} archivo(s), numerados desde 0.',
            file=sys.stderr,
        )
        return 1

    archivos = []
    print('\n== ANALISIS ==')
    for indice, camino in enumerate(args.archivos):
        original = Path(camino).resolve()
        if not original.exists():
            print(f'No existe el archivo: {original}', file=sys.stderr)
            return 1
        print(f'[{indice}] {original.name}')
        try:
            info = info_de_video(original)
            duracion = silencios.duracion_de(original)
            # La cola suelta que deja OBS (cola_suelta) se resuelve aca, que es
            # donde se fija cuanto dura el archivo para todo lo que sigue: los
            # silencios, "fin" y los tramos. Dandolo por terminado donde termina
            # la grilla continua, ningun tramo puede pedir el cuadro suelto, y
            # render renumera sin que haga falta una copia recortada a mano.
            medida = huecos_de_cuadros(original, info['fps_num'], info['fps_den'])
            fin_de_grilla = cola_suelta(medida, info['fps_num'], info['fps_den'])
            cola = None
            if fin_de_grilla is not None and fin_de_grilla < duracion:
                cola = {
                    'duracion_contenedor': round(duracion, 3),
                    'salto': medida['mayor_salto'],
                    'cuadros': medida['paquetes'],
                }
                duracion = fin_de_grilla
            audio = audio_opcional(original)
            if audio:
                detectados = silencios.detectar(original)
            else:
                # Sin pista no hay silencios que medir, pero el archivo se
                # puede cortar igual con "tramos" y armar su fcpxml. El render
                # si exige audio y lo dice cuando llega.
                detectados = []
                print(
                    '    Aviso: no tiene pista de audio. No se detectan silencios y el '
                    'render no va a poder usarlo; build si.',
                    file=sys.stderr,
                )
        except RuntimeError as fallo:
            print(fallo, file=sys.stderr)
            return 1

        estado = original.stat()
        archivos.append({
            'ruta': str(original),
            'info': info,
            'audio': audio,
            'duracion': round(duracion, 3),
            'tamano': estado.st_size,
            'modificado': int(estado.st_mtime),
            'silencios': [
                {clave: round(valor, 3) for clave, valor in silencio.items()}
                for silencio in detectados
            ],
        })
        if cola:
            # Queda escrito en trabajo.json por que "duracion" no es la del
            # contenedor: sin esto, dentro de seis meses parece un error.
            archivos[-1]['cola'] = cola
        total_silencio = sum(s['duracion'] for s in detectados)
        print(
            f'    {formato_corto(duracion)} | {info["ancho"]}x{info["alto"]} @ '
            f'{info["fps_num"]}/{info["fps_den"]} | {info["codec"]}/{info["pix_fmt"]} | '
            f'{len(detectados)} silencios ({formato_corto(total_silencio)}, '
            f'{total_silencio / duracion * 100:.1f}%)',
        )
        if cola:
            print(
                f'    Cola suelta: el ultimo de los {cola["cuadros"]} cuadros tiene un salto de '
                f'{cola["salto"]} s antes, que es lo que deja OBS al cortar la grabacion. El '
                f'archivo se toma hasta {duracion:.3f} s, donde termina la grilla continua de '
                f'cuadros, y no hasta {cola["duracion_contenedor"]:.3f} s: ese cuadro queda afuera.',
            )
        elif medida['huecos']:
            num, den = info['fps_num'], info['fps_den']
            print(
                f'    Aviso: {medida["huecos"]} huecos o cuadros repetidos, el primero en el cuadro '
                f'{medida["primer_hueco"]} ({medida["primer_hueco"] * den / num:.2f} s; salto mayor '
                f'{medida["mayor_salto"]} s). No es la cola suelta de OBS. render solo renumera si '
                'ningun tramo usa cuadros desde ahi; si no, lo avisa y la verificacion decide.',
                file=sys.stderr,
            )

    trabajo = {
        'slug': args.slug,
        'creado': _ahora(),
        'umbrales': config.resumen_de_umbrales(),
        'archivos': archivos,
    }
    if args.marcas:
        trabajo['marcas'] = True
    sin_transcribir = [i for i in range(len(archivos)) if i not in pedidos]
    if (args.ruidos or args.marcas) and sin_transcribir:
        print(
            f'\nAviso: --ruidos y --marcas necesitan la transcripcion, y los archivos '
            f'{sin_transcribir} no se transcriben en esta corrida: en esos no se buscan. '
            'Para todos, --transcribe all.',
            file=sys.stderr,
        )

    gatillos = cargar_gatillos()
    for indice in sorted(pedidos):
        archivo = archivos[indice]
        destino_txt, destino_json = nombres_de_transcripcion(carpeta, indice)
        print(f'\nTranscribiendo [{indice}] {Path(archivo["ruta"]).name} ...')
        try:
            datos = transcribir_archivo(archivo['ruta'], destino_json, args.modelo)
            transcripcion = adaptar_transcripcion(datos, f'[{indice}]')
        except RuntimeError as fallo:
            print(fallo, file=sys.stderr)
            return 1
        destino_txt.write_text(texto_con_tiempos(transcripcion), encoding='utf-8')
        archivo['transcripcion'] = str(destino_json)
        archivo['tiene_palabras'] = transcripcion['tiene_palabras']
        print(f'  {len(transcripcion["segmentos"])} segmentos -> {destino_txt.name}')
        if not transcripcion['tiene_palabras']:
            print(
                '  Aviso: sin tiempo por palabra. `words` no va a tener nada que mostrar.',
                file=sys.stderr,
            )
        senales = detectar_senales(transcripcion, gatillos, archivo['duracion'])
        ruta_senales = carpeta / ('senales.txt' if indice == 0 else f'senales-{indice}.txt')
        ruta_senales.write_text(
            texto_de_senales(senales, transcripcion['tiene_palabras']), encoding='utf-8',
        )
        print(f'  {len(senales)} gatillos candidatos -> {ruta_senales.name}')

        if args.ruidos:
            if not transcripcion['tiene_palabras']:
                print('  Aviso: sin tiempo por palabra no se pueden buscar ruidos.', file=sys.stderr)
                continue
            candidatos = ruidos.candidatos(
                archivo['silencios'],
                [p for s in transcripcion['segmentos'] for p in s['palabras']],
                archivo['duracion'],
            )
            print(f'  {len(candidatos)} tramos con sonido y sin palabras; se confirman uno por uno ...')
            try:
                confirmados, descartados = ruidos.confirmar(
                    archivo['ruta'], candidatos, carpeta, '' if indice == 0 else f'-{indice}',
                    TRANSCRIBIR, args.modelo,
                )
            except RuntimeError as fallo:
                print(fallo, file=sys.stderr)
                return 1
            archivo['ruidos'] = {
                'margen': config.MARGEN_RUIDO,
                'candidatos': len(candidatos),
                'confirmados': confirmados,
                'descartados': descartados,
            }
            print(
                f'  {len(confirmados)} ruidos confirmados; {len(descartados)} con palabras, '
                'que no se cortan:',
            )
            for descartado in descartados:
                print(f'    {descartado["inicio"]:8.2f} s  se oye "{descartado["oido"]}"')

    ruta = escribir_trabajo(carpeta, trabajo)
    print(f'\nAnalisis en {ruta}')
    print('Siguiente paso: escribir la decision de corte en cortes.json y correr `build`, que muestra cuanto recorta sin renderizar.')
    if not pedidos:
        print('Sin transcripcion: alcanza para sacar los silencios. Para decidir que bloques')
        print('sobran hace falta leerla, y para eso se corre analyze con --transcribe 0.')
    return 0


def cmd_senales(args):
    """Vuelve a listar los gatillos sin re-transcribir.

    Un archivo sin transcripcion no se saltea en silencio: si no, "sin
    gatillos" y "sin transcripcion" se verian igual, y el segundo caso es
    una instruccion que falta, no un resultado.
    """
    carpeta = config.carpeta_trabajo(args.slug, crear=False)
    try:
        trabajo = leer_trabajo(carpeta)
        gatillos = cargar_gatillos()
    except RuntimeError as fallo:
        print(fallo, file=sys.stderr)
        return 1

    indices = range(len(trabajo['archivos'])) if args.indice is None else [args.indice]
    encontrados = 0
    for indice in indices:
        archivo = trabajo['archivos'][indice]
        ruta_json = archivo.get('transcripcion')
        if not ruta_json or not Path(ruta_json).exists():
            print(
                f'[{indice}] {Path(archivo["ruta"]).name}: sin transcripcion. '
                f'Correr `analyze --slug {args.slug} ... --transcribe {indice}` primero.',
            )
            continue
        datos = json.loads(Path(ruta_json).read_text(encoding='utf-8'))
        transcripcion = adaptar_transcripcion(datos, f'[{indice}]')
        senales = detectar_senales(transcripcion, gatillos, archivo['duracion'])
        encontrados += len(senales)
        reporte = texto_de_senales(senales, transcripcion['tiene_palabras'])
        destino = carpeta / ('senales.txt' if indice == 0 else f'senales-{indice}.txt')
        destino.write_text(reporte, encoding='utf-8')
        print(f'\n== [{indice}] {Path(archivo["ruta"]).name} -> {destino.name} ==')
        print(reporte)
    if not encontrados and not gatillos:
        print(
            '\nNota: gatillos.json no tiene ningun gatillo cargado todavia. La lista arranca '
            'vacia a proposito y se llena midiendo material propio.',
        )
    return 0


def cmd_words(args):
    """El tiempo exacto de cada palabra de un tramo.

    Es la pieza que hace que un corte caiga en el segundo que es y no "mas o
    menos ahi". Se lee la transcripcion, se elige el tramo, y aca se busca el
    borde exacto antes de escribirlo en cortes.json.

    El filtro es por segmento que INTERSECTA el rango, asi que aparecen tambien
    las palabras del segmento que lo cruza. Es util —se ve donde empieza la
    frase— pero hay que saberlo.
    """
    carpeta = config.carpeta_trabajo(args.slug, crear=False)
    try:
        trabajo = leer_trabajo(carpeta)
    except RuntimeError as fallo:
        print(fallo, file=sys.stderr)
        return 1

    archivo = trabajo['archivos'][args.indice]
    ruta_json = archivo.get('transcripcion')
    if not ruta_json or not Path(ruta_json).exists():
        print(
            f'El archivo [{args.indice}] no esta transcripto, asi que no hay palabras que '
            f'mostrar.\nCorrer: python editar.py analyze --slug {args.slug} '
            f'<archivos...> --transcribe {args.indice}',
            file=sys.stderr,
        )
        return 1

    datos = json.loads(Path(ruta_json).read_text(encoding='utf-8'))
    transcripcion = adaptar_transcripcion(datos, f'[{args.indice}]')
    if not transcripcion['tiene_palabras']:
        print(
            'Esa transcripcion no trae tiempo por palabra. Volver a transcribir: el tool se '
            'invoca con --palabras y sin eso solo hay segmentos.',
            file=sys.stderr,
        )
        return 1

    mostrados = 0
    for segmento in transcripcion['segmentos']:
        if segmento['fin'] < args.desde or segmento['inicio'] > args.hasta:
            continue
        print(f'--- segmento [{segmento["inicio"]:.2f} - {segmento["fin"]:.2f}] ---')
        for palabra in segmento['palabras']:
            print(f'  {palabra["inicio"]:8.2f} - {palabra["fin"]:8.2f}  {palabra["texto"]}')
        mostrados += 1
    if not mostrados:
        print(f'Ningun segmento entre {args.desde} y {args.hasta} segundos.')
    return 0


def cmd_fotograma(args):
    """La imagen del original en un segundo dado, para ubicar la zona de un parche.

    Es para los parches lo que `words` es para los cortes: el dato exacto antes
    de escribir cortes.json. Deja un PNG por segundo pedido en la carpeta de
    trabajo, al tamano del original y sin achicar, porque la zona de un parche
    va en pixeles del original.

    Con --zona dibuja ese rectangulo en rojo y recorta la imagen alrededor. Es
    la forma de comprobar que la zona pensada cubre el dato ANTES de renderizar:
    lo que queda adentro del borde rojo es lo que se va a tapar. El borde se
    dibuja hacia adentro de la zona.

    Lee del original que indica trabajo.json y no escribe nada fuera de la
    carpeta de trabajo. No usa la placa: es un cuadro.
    """
    config.exigir_ffmpeg()
    carpeta = config.carpeta_trabajo(args.slug, crear=False)
    try:
        trabajo = leer_trabajo(carpeta)
    except RuntimeError as fallo:
        print(fallo, file=sys.stderr)
        return 1
    if not 0 <= args.indice < len(trabajo['archivos']):
        print(
            f'--indice {args.indice} no existe: el analisis tiene '
            f'{len(trabajo["archivos"])} archivo(s), numerados desde 0.',
            file=sys.stderr,
        )
        return 1
    archivo = trabajo['archivos'][args.indice]
    ancho, alto = archivo['info']['ancho'], archivo['info']['alto']

    filtro, sufijo = None, ''
    if args.zona:
        x, y, ancho_zona, alto_zona = args.zona
        if min(x, y) < 0 or ancho_zona <= 0 or alto_zona <= 0 \
                or x + ancho_zona > ancho or y + alto_zona > alto:
            print(
                f'La zona {args.zona} se sale del cuadro, que mide {ancho}x{alto}. Va como '
                'X Y ANCHO ALTO, en pixeles del original.',
                file=sys.stderr,
            )
            return 1
        margen = parches.MARGEN_CAPTURA
        izquierda, arriba = max(0, x - margen), max(0, y - margen)
        filtro = (
            f'drawbox=x={x}:y={y}:w={ancho_zona}:h={alto_zona}:color=red:t=2,'
            f'crop={min(ancho, x + ancho_zona + margen) - izquierda}:'
            f'{min(alto, y + alto_zona + margen) - arriba}:{izquierda}:{arriba}'
        )
        sufijo = '-zona'

    for segundo in args.en:
        if not 0 <= segundo <= archivo['duracion']:
            print(
                f'{segundo} s esta fuera del archivo [{args.indice}], que dura '
                f'{archivo["duracion"]:.2f} s.',
                file=sys.stderr,
            )
            return 1
        destino = carpeta / f'fotograma-{args.indice}-{segundo:.2f}{sufijo}.png'
        comando = [
            config.FFMPEG, '-v', 'error', '-y', '-ss', f'{segundo:.3f}', '-i', archivo['ruta'],
            '-frames:v', '1',
        ]
        if filtro:
            comando += ['-vf', filtro]
        comando += ['-update', '1', str(destino)]
        resultado = _correr(comando)
        if resultado.returncode != 0 or not destino.exists():
            print(
                f'ffmpeg no pudo sacar el cuadro de {segundo} s:\n'
                f'{(resultado.stderr or "").strip()[-500:]}',
                file=sys.stderr,
            )
            return 1
        print(f'{segundo:.2f} s -> {destino}')
    if args.zona:
        print('Recortado alrededor de la zona, a tamano real: adentro del borde rojo esta lo '
              'que se tapa.')
    else:
        print(
            f'El cuadro mide {ancho}x{alto}. Las coordenadas de un parche van en esos pixeles: '
            'si la imagen se ve achicada, hay que llevarlas a esa escala. Comprobar la zona con '
            '--zona X Y ANCHO ALTO antes de renderizar.',
        )
    return 0


def _plan_de_corte(trabajo, carpeta):
    """Resuelve cortes.json contra el analisis y devuelve el plan por archivo.

    Devuelve tambien lo que hay que escribir de vuelta en cortes.json: la
    decision resuelta. Persistirla es lo que permite que comparar.py mida la
    propuesta contra el export final; sin eso no se puede aprender nada.
    """
    archivos = trabajo['archivos']
    datos, por_archivo, ruta = leer_cortes(carpeta, len(archivos))
    automaticos, avisos = cortes_automaticos(trabajo, datos, por_archivo)

    plan = []
    for indice, (archivo, decision) in enumerate(zip(archivos, por_archivo)):
        tramos, origen, sacados = resolver_tramos(
            decision, archivo, indice, automaticos.get(indice),
        )
        refinado = None
        pedido = _pide_refinar(decision, f'cortes.json, archivo {indice}')
        if pedido is not None:
            # Lo que saca palabras no se destapa: los "sacar" y las marcas.
            contenido = [list(r) for r in sacados] + [
                [a['inicio'], a['fin']] for a in automaticos.get(indice) or [] if a['origen'] == 'marca'
            ]
            tramos, refinado = empalmes.refinar_archivo(archivo, carpeta, indice, tramos, contenido, pedido)
            origen += ', refinado'
        plan.append({
            'automaticos': automaticos.get(indice) or [],
            'avisos': [aviso for aviso in avisos if aviso.startswith(f'[{indice}]')],
            'indice': indice,
            'ruta': archivo['ruta'],
            'info': archivo['info'],
            # Un trabajo.json anterior a que analyze guardara el audio no trae
            # la clave: se mide ahora en vez de suponer estereo a 48k.
            'audio': archivo['audio'] if 'audio' in archivo else audio_opcional(archivo['ruta']),
            'duracion': archivo['duracion'],
            'tramos': tramos,
            'origen': origen,
            'margen': _margen(decision, f'cortes.json, archivo {indice}') if origen != 'literal' else None,
            'refinado': refinado,
            'sacar': sacados,
            'etiqueta': decision.get('etiqueta'),
            # Los parches no cambian que tramos quedan: viajan con la parte
            # hasta el grafo del render, que los aplica antes de cortar.
            'parches': leer_parches(decision, archivo, indice),
        })

    orden = datos.get('orden')
    if orden is not None:
        if sorted(orden) != list(range(len(archivos))):
            raise RuntimeError(
                f'{ruta}: "orden" tiene que nombrar cada archivo una vez '
                f'(0 a {len(archivos) - 1}), y trae {orden!r}.',
            )
        plan = [plan[i] for i in orden]

    # La decision resuelta vuelve al archivo. "sacar" queda como estaba: es lo
    # que una persona decidio, y separarlo de los silencios es lo que despues
    # permite preguntar cuanto aporto cada cosa.
    datos.setdefault('slug', trabajo.get('slug'))
    datos['resuelto'] = _ahora()
    if len(archivos) == 1 and 'archivos' not in datos:
        datos['tramos'] = plan[0]['tramos']
    else:
        datos['tramos_por_archivo'] = {
            str(p['indice']): p['tramos'] for p in sorted(plan, key=lambda p: p['indice'])
        }
    # Lo que aplicaron las marcas y los ruidos, por archivo. Es una salida,
    # como "tramos": nadie lo vuelve a leer como insumo. Para apagarlos estan
    # "marcas": false y "ruidos": false.
    if any(p['automaticos'] for p in plan):
        datos['automaticos'] = {
            str(p['indice']): p['automaticos'] for p in sorted(plan, key=lambda p: p['indice'])
        }
    else:
        datos.pop('automaticos', None)
    ruta.write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding='utf-8')
    return plan, ruta


def _reportar_automaticos(plan):
    """Las marcas y los ruidos que se aplicaron solos, y los avisos."""
    hubo = False
    for parte in plan:
        marcas = [a for a in parte['automaticos'] if a['origen'] == 'marca']
        ruidos_ = [a for a in parte['automaticos'] if a['origen'] == 'ruido']
        for marca in marcas:
            hubo = True
            print(
                f'[{parte["indice"]}] marca: {marca["inicio"]:.2f} - {marca["fin"]:.2f} s '
                f'({marca["fin"] - marca["inicio"]:.1f} s)  {marca["detalle"]}',
            )
        if ruidos_:
            hubo = True
            donde = ', '.join(f'{r["detalle"].split(" en ")[-1]}' for r in ruidos_)
            print(f'[{parte["indice"]}] ruidos sin palabras cortados: {len(ruidos_)} ({donde})')
        for aviso in parte['avisos']:
            hubo = True
            print(f'AVISO {aviso}')
    return hubo


CONTEXTO_EMPALME = 8
"""Palabras que se muestran de cada lado de un empalme en cortes-aplicados.txt.
Alcanza para leer la frase que queda; mas, y la lista deja de leerse."""


def escribir_cortes_aplicados(plan, trabajo, carpeta):
    """cortes-aplicados.txt: cada corte que no es un silencio, con lo que se va.

    Es la lista que se le muestra a la persona al entregar, para que pueda
    revertir lo que no le cierre: el tramo, cuanto dura, de donde sale (un
    "sacar" escrito leyendo la transcripcion, una marca hablada o un ruido), el
    texto que se va y el empalme, es decir como se lee lo de antes pegado a lo
    de despues. Los ruidos van juntos en una linea: no se llevan palabras.

    El texto sale de los tiempos de Whisper (una palabra se va si su punto
    medio cae adentro del corte), asi que en un borde puede errar una palabra.
    Sin transcripcion, el archivo lista los tramos sin texto.
    """
    lineas = [
        f'Cortes aplicados en {trabajo.get("slug")}, sin contar los silencios.',
        'Para revertir uno: sacarlo de "sacar" en cortes.json (las marcas se apagan con '
        '"marcas": false y los ruidos con "ruidos": false) y volver a correr build, render y '
        'el ensamblado.',
        '',
    ]
    palabras_por_parte = {}
    for parte in plan:
        transcripcion = _palabras_de(trabajo['archivos'][parte['indice']])
        palabras = []
        if transcripcion:
            palabras = [p for s in transcripcion['segmentos'] for p in s['palabras']]
        palabras_por_parte[parte['indice']] = palabras

    def se_escucha(palabra, tramos):
        medio = (palabra['inicio'] + palabra['fin']) / 2
        return any(a <= medio <= b for a, b in tramos)

    for posicion, parte in enumerate(plan):
        palabras = palabras_por_parte[parte['indice']]
        quedan = [p for p in palabras if se_escucha(p, parte['tramos'])]
        lineas.append(f'== [{parte["indice"]}] {Path(parte["ruta"]).name} ==')
        cortes = [{'inicio': a, 'fin': b, 'origen': 'sacar', 'detalle': ''} for a, b in parte['sacar']]
        cortes += [a for a in parte['automaticos'] if a['origen'] == 'marca']
        for corte in sorted(cortes, key=lambda c: c['inicio']):
            a, b = corte['inicio'], corte['fin']
            origen = corte['origen'] + (f': {corte["detalle"]}' if corte['detalle'] else '')
            lineas.append(f'[{a:.2f} - {b:.2f}] {b - a:.1f} s  {origen}')
            if not palabras:
                continue
            se_va = [p['texto'] for p in palabras if se_escucha(p, [(a, b)])]
            antes = [p['texto'] for p in quedan if (p['inicio'] + p['fin']) / 2 < a][-CONTEXTO_EMPALME:]
            despues = [p['texto'] for p in quedan if (p['inicio'] + p['fin']) / 2 > b][:CONTEXTO_EMPALME]
            if not antes and posicion > 0:
                previa = plan[posicion - 1]
                antes = [f'[{previa["indice"]}]'] + [
                    p['texto'] for p in palabras_por_parte[previa['indice']]
                    if se_escucha(p, previa['tramos'])
                ][-CONTEXTO_EMPALME:]
            if not despues and posicion + 1 < len(plan):
                siguiente = plan[posicion + 1]
                despues = [f'[{siguiente["indice"]}]'] + [
                    p['texto'] for p in palabras_por_parte[siguiente['indice']]
                    if se_escucha(p, siguiente['tramos'])
                ][:CONTEXTO_EMPALME]
            lineas.append(f'  se va: «{" ".join(se_va) or "(sin palabras)"}»')
            lineas.append(f'  empalme: «...{" ".join(antes)}» | «{" ".join(despues)}...»')
        ruidos_ = [a for a in parte['automaticos'] if a['origen'] == 'ruido']
        if ruidos_:
            donde = ', '.join(r['detalle'].split(' en ')[-1] for r in ruidos_)
            lineas.append(f'ruidos sin palabras ({len(ruidos_)}): {donde}')
        for aviso in parte['avisos']:
            lineas.append(f'AVISO {aviso}')
        lineas.append('')
    destino = Path(carpeta) / 'cortes-aplicados.txt'
    destino.write_text('\n'.join(lineas), encoding='utf-8')
    return destino


def _reportar_refinado(plan, carpeta):
    """El margen y el refinado de cada archivo que los pidio, y refinar-informe.txt.

    El informe lista cada corte que el refinado cambio y por que. Se escribe
    igual en build y en render: los dos resuelven la misma decision.
    """
    for parte in plan:
        if parte.get('margen') is not None and abs(parte['margen'] - config.PAD) > 1e-9:
            print(f'[{parte["indice"]}] margen de silencio {parte["margen"]:g} s (PAD es {config.PAD:g})')
    refinadas = [parte for parte in plan if parte.get('refinado')]
    if not refinadas:
        return None
    for parte in refinadas:
        informe = parte['refinado']
        print(f'[{parte["indice"]}] refinado: {informe["tramos_antes"]} -> {informe["tramos"]} tramos, '
              f'{informe["segundos_antes"]:.1f} -> {informe["segundos"]:.1f} s, '
              f'{informe["cambiados"]} cortes cambiados')
        if informe['empalmes']:
            e = informe['empalmes']
            print(f'    pausa en los empalmes: mediana {e["mediana"]:.2f} s (p10 {e["p10"]:.2f}); '
                  f'cortes con sonido en el borde: {e["sobre_sonido"]} de {e["empalmes"]}')
    destino = Path(carpeta) / 'refinar-informe.txt'
    destino.write_text(empalmes.texto_del_informe(plan), encoding='utf-8')
    print(f'Cada corte que cambio el refinado, y por que -> {destino.name}')
    return destino


def _reportar_plan(plan):
    original_total = 0.0
    queda_total = 0.0
    for parte in plan:
        queda = sum(fin - inicio for inicio, fin in parte['tramos'])
        original_total += parte['duracion']
        queda_total += queda
        print(
            f'[{parte["indice"]}] {Path(parte["ruta"]).name}: {len(parte["tramos"])} tramos | '
            f'{formato_corto(queda)} de {formato_corto(parte["duracion"])} '
            f'(recorta {(1 - queda / parte["duracion"]) * 100:.1f}%, {parte["origen"]})',
        )
    if len(plan) > 1:
        print(
            f'TOTAL: {formato_corto(queda_total)} de {formato_corto(original_total)} '
            f'(recorta {formato_corto(original_total - queda_total)})',
        )
    return queda_total


def _parches_del_plan(plan, segmentos_por_entrada=None):
    """Los parches del plan, con los cuadros del render donde cae cada uno.

    render ya tiene los tramos cuantizados y los pasa. build no renderiza, asi
    que hace aca la misma cuenta. La frecuencia de audio no mueve los cuadros:
    cuando un archivo no tiene pista se usa 48000 solo para completar la
    llamada.
    """
    if not any(parte['parches'] for parte in plan):
        return []
    if segmentos_por_entrada is None:
        segmentos_por_entrada = [
            cuantizar(
                parte['tramos'], parte['info']['fps_num'], parte['info']['fps_den'],
                int((parte.get('audio') or {}).get('frecuencia') or 48000),
            )
            for parte in plan
        ]
    return parches.aplicados(plan, segmentos_por_entrada)


def _reportar_parches(parches_, fps_num, fps_den):
    """Una linea por parche: que tapa, de que archivo sale y donde cae en el cuerpo."""
    for parche in parches_:
        quedan = sum(fin - inicio for inicio, fin in parche['salida'])
        donde = (
            f'en el cuerpo, {parches.donde_cae(parche, fps_num, fps_den)} ({quedan} cuadros)'
            if quedan else 'no aparece en el cuerpo: todo su rango cae en tramos cortados'
        )
        print(
            f'[{parche["indice"]}] parche {parche["numero"]} ({parche["tipo"]}): '
            f'{parche["ancho"]}x{parche["alto"]} en ({parche["x"]}, {parche["y"]}), '
            f'{parche["desde"]:.2f} - {parche["hasta"]:.2f} s del original; {donde}. '
            f'Motivo: {parche["motivo"]}',
        )


def _lista_de_parches(carpeta, slug, plan, parches_, fps_num, fps_den):
    """Escribe parches-aplicados.txt y devuelve su ruta, o None si no hay parches.

    Sin parches borra la lista que hubiera: es una salida del motor, y dejarla
    seria mostrar como tapado algo que cortes.json ya no declara. Si en la
    carpeta hay un render verificado con estos mismos parches, la lista lo dice
    y trae sus numeros y sus capturas; si no, dice que falta renderizar.
    """
    destino = Path(carpeta) / parches.LISTA
    if not parches_:
        if destino.exists():
            destino.unlink()
        return None
    registro = parches.registro_vigente(carpeta, Path(carpeta) / f'{slug}.mp4')
    declarados = parches.huella({parte['indice']: parte['parches'] for parte in plan})
    if registro and registro.get('huella') != declarados:
        registro = None
    destino.write_text(
        parches.texto_de_lista(slug, parches_, fps_num, fps_den, registro), encoding='utf-8',
    )
    return destino


def cmd_build(args):
    """El .fcpxml desde cortes.json. No recodifica: referencia los originales."""
    config.exigir_ffmpeg()
    carpeta = config.carpeta_trabajo(args.slug, crear=False)
    try:
        trabajo = leer_trabajo(carpeta)
        plan, ruta_cortes = _plan_de_corte(trabajo, carpeta)
    except RuntimeError as fallo:
        print(fallo, file=sys.stderr)
        return 1

    print('== CORTES ==')
    _reportar_plan(plan)
    if _reportar_automaticos(plan):
        print('(marcas y ruidos ya estan descontados del total de arriba)')
    _reportar_refinado(plan, carpeta)
    aplicados = escribir_cortes_aplicados(plan, trabajo, carpeta)
    print(f'Lista de cortes con el texto que se va y el empalme -> {aplicados.name}')

    parches_ = _parches_del_plan(plan)
    fps_num, fps_den = plan[0]['info']['fps_num'], plan[0]['info']['fps_den']
    lista = _lista_de_parches(carpeta, args.slug, plan, parches_, fps_num, fps_den)
    if parches_:
        print('\n== PARCHES ==')
        _reportar_parches(parches_, fps_num, fps_den)
        print(f'Lista de parches -> {lista.name}. Se aplican en render, que ademas los verifica.')

    destino = carpeta / f'{args.slug}.fcpxml'
    destino.write_text(armar_fcpxml(plan, args.slug), encoding='utf-8')

    try:
        cantidad, faltan = verificar_fcpxml(destino)
    except Exception as fallo:  # noqa: BLE001 - lo que tire el parser, el XML no sirve
        print(f'\nEl fcpxml que se escribio no parsea: {fallo}', file=sys.stderr)
        return 1

    print(f'\nfcpxml -> {destino}')
    print(f'  XML valido, {cantidad} clips')
    if parches_:
        # El fcpxml apunta a los originales, donde el dato se ve. Quien lo abra
        # en un editor y exporte desde ahi saca un video sin tapar.
        print('  Aviso: el fcpxml referencia los originales y NO lleva los parches.')
    if faltan:
        for nombre, camino in faltan:
            print(f'  ERROR: el clip "{nombre}" apunta a {camino}, que no existe',
                  file=sys.stderr)
        return 1
    print(f'  decision persistida en {ruta_cortes.name}')
    return 0


def cmd_render(args):
    """El .mp4 ya editado, cortado por frame exacto y concatenado en un pase.

    No procesa el audio ni cambia el tamano: sale con el formato del original.
    La limpieza del audio, la escala a 2560x1440, la presentacion adelante y los
    subtitulos son de ensamblar.py, y editar-yt-mid depende de que este render
    sea el corte tal cual (es la imagen de su base para animar).

    Lo unico que cambia la imagen son los parches, si cortes.json los declara.
    Con parches la verificacion corre siempre, se pida o no --verify: un parche
    que no se comprobo no se da por aplicado. Si pasa, quedan una captura por
    parche, la lista (parches-aplicados.txt) y el registro que despues le exige
    ensamblar.py (parches-aplicados.json).
    """
    config.exigir_ffmpeg()
    carpeta = config.carpeta_trabajo(args.slug, crear=False)
    Progreso = _cargar_progreso()

    try:
        trabajo = leer_trabajo(carpeta)
        plan, _ = _plan_de_corte(trabajo, carpeta)
    except RuntimeError as fallo:
        print(fallo, file=sys.stderr)
        return 1

    print('== CORTES ==')
    _reportar_plan(plan)
    _reportar_automaticos(plan)
    _reportar_refinado(plan, carpeta)
    escribir_cortes_aplicados(plan, trabajo, carpeta)

    # Un solo archivo de salida: el video largo se entrega entero. Las partes se
    # pegan en el orden del plan, que es el que dice cortes.json.
    destino = carpeta / f'{args.slug}.mp4'
    entradas = [parte['ruta'] for parte in plan]

    # El destino es fijo (carpeta/<slug>.mp4), y si alguien dejo un original
    # justo ahi con ese nombre, ffmpeg lo pisaria mientras lo lee. Se compara
    # la ruta resuelta y normalizada: en Windows mayusculas y minusculas son el
    # mismo archivo.
    destino_normalizado = os.path.normcase(str(destino.resolve()))
    for entrada in entradas:
        if os.path.normcase(str(Path(entrada).resolve())) == destino_normalizado:
            print(
                f'El destino del render es {destino}, que es uno de los originales. '
                'Renderizar ahi lo pisaria. Mover el original fuera de la carpeta de trabajo '
                '(y volver a correr analyze) o usar otro slug.',
                file=sys.stderr,
            )
            return 1

    # La placa por defecto (decision de partida, 08/10/2026): NVENC, probado con
    # un encode real, y libx264 si no responde. --cpu fuerza libx264. Ver
    # config.py, "Encoder de video".
    encoder = config.encoder_de_video(
        'libx264' if args.cpu else None, gpu=not args.cpu,
    )
    if not args.cpu and encoder == config.ENCODER_POR_DEFECTO:
        print(
            f'Aviso: la placa no pudo encodear; se usa {encoder}.',
            file=sys.stderr,
        )
    calidad = config.CALIDAD_MEZZANINE if args.mezzanine else config.calidad_de(encoder)
    print(f'\nEncoder: {encoder} (calidad {calidad}'
          f'{" mezzanine" if args.mezzanine else ""}, preset {config.preset_de(encoder)})')

    progreso = Progreso(carpeta, args.slug, 1)
    progreso.escribir(paso='editar', unidad='videos', actual=f'{args.slug}.mp4')
    segmentos_por_entrada = []
    frames_esperados = 0
    tramos_totales = 0
    parches_ = []
    fps_num, fps_den = plan[0]['info']['fps_num'], plan[0]['info']['fps_den']

    try:
        for parte in plan:
            frecuencia, canales = info_de_audio(parte['ruta'])
            parte['frecuencia'], parte['canales'] = frecuencia, canales
            segmentos = cuantizar(
                parte['tramos'], parte['info']['fps_num'], parte['info']['fps_den'], frecuencia,
            )
            if not segmentos:
                raise RuntimeError(
                    f'El archivo [{parte["indice"]}] se quedo sin tramos al cuantizar a frames. '
                    'Los tramos son mas cortos que un cuadro.',
                )
            segmentos_por_entrada.append(segmentos)
            frames_esperados += sum(fin - inicio for inicio, fin, _, _ in segmentos)
            tramos_totales += len(segmentos)

        # La rejilla (ver armar_filtergraph): se renumera cada fuente que es
        # una grilla continua de cuadros, y se avisa de la que no. Un hueco que
        # cae despues del ultimo cuadro que usa algun tramo no cuenta: no puede
        # correr ninguna imagen (renumerable). Es el caso de la cola suelta de
        # OBS, y vale igual para un hueco en un final que se corto entero.
        rejilla = []
        for parte, segmentos in zip(plan, segmentos_por_entrada):
            num, den = parte['info']['fps_num'], parte['info']['fps_den']
            medida = huecos_de_cuadros(parte['ruta'], num, den)
            se_puede, ultimo = renumerable(medida, segmentos)
            if medida['huecos'] == 0:
                rejilla.append((num, den))
                print(
                    f'[{parte["indice"]}] {medida["paquetes"]} cuadros sin huecos: se renumeran '
                    f'a la grilla de {num}/{den}.',
                )
            elif se_puede:
                rejilla.append((num, den))
                print(
                    f'[{parte["indice"]}] {medida["paquetes"]} cuadros, con {medida["huecos"]} '
                    f'hueco(s) desde el cuadro {medida["primer_hueco"]} (salto mayor '
                    f'{medida["mayor_salto"]} s). Ningun tramo usa cuadros de ahi en adelante (el '
                    f'que mas lejos llega termina en el {ultimo}), asi que no puede correr ninguna '
                    f'imagen: se renumeran a la grilla de {num}/{den}.',
                )
            else:
                rejilla.append(None)
                print(
                    f'Aviso: [{parte["indice"]}] tiene {medida["huecos"]} huecos o cuadros '
                    f'repetidos (salto mayor {medida["mayor_salto"]} s), el primero en el cuadro '
                    f'{medida["primer_hueco"]}, y hay tramos que usan cuadros hasta el {ultimo}: '
                    'no se renumera. Si el render sale con cuadros de mas o de menos, la '
                    'verificacion lo va a decir.',
                    file=sys.stderr,
                )

        primera = plan[0]
        if len(plan) > 1:
            # Con varias partes, la salida toma el formato de la primera, pero
            # cada parte se cuantizo con SU fps y SU frecuencia. Si difieren, la
            # cuenta de frames no cierra y el audio se corre. Unir igual deja el
            # desfase para el final; aca se para antes.
            distintas = [
                p['indice'] for p in plan[1:]
                if (p['info']['fps_num'], p['info']['fps_den']) !=
                   (primera['info']['fps_num'], primera['info']['fps_den'])
                or p['frecuencia'] != primera['frecuencia']
                or p['canales'] != primera['canales']
            ]
            if distintas:
                raise RuntimeError(
                    f'Las partes {distintas} tienen otro fps, otra frecuencia de audio o otra '
                    f'cantidad de canales que la primera. Unirlas asi corre el audio. '
                    'Normalizarlas antes, o renderizarlas por separado y pegarlas con pegar.py.',
                )

        if destino.exists():
            print(f'\nAviso: {destino.name} ya existe y se va a pisar.', file=sys.stderr)

        # El registro y las capturas del render anterior dejan de valer aca,
        # antes de pisar el cuerpo: si este render falla, no puede quedar un
        # registro viejo dando por tapado un archivo nuevo. La lista se
        # reescribe en el mismo momento, y por eso dice "falta renderizar"
        # hasta que la verificacion pase.
        parches.borrar_registro(carpeta)
        parches_ = _parches_del_plan(plan, segmentos_por_entrada)
        _lista_de_parches(carpeta, args.slug, plan, parches_, fps_num, fps_den)
        if parches_:
            print('\n== PARCHES ==')
            _reportar_parches(parches_, fps_num, fps_den)

        print(f'\nRenderizando {tramos_totales} tramos -> {destino.name} ...')
        inicio = datetime.now(timezone.utc)
        renderizar(
            entradas, segmentos_por_entrada, destino,
            primera['info']['fps_num'], primera['info']['fps_den'],
            primera['frecuencia'], primera['canales'], encoder,
            etiquetas_de_color(primera['ruta']),
            carpeta / 'filtergraph.txt',
            calidad=calidad,
            rejilla=rejilla,
            parches_por_entrada=[parte['parches'] for parte in plan],
        )
        tardo = (datetime.now(timezone.utc) - inicio).total_seconds()
        print(f'Render en {tardo:.1f} s')
    except RuntimeError as fallo:
        progreso.cerrar('fallo', str(fallo)[:800])
        print(f'\n{fallo}', file=sys.stderr)
        return 1

    print('\n== VERIFICACION ==')
    lineas, problemas = verificar_salida(destino, frames_esperados, tramos_totales)
    for linea in lineas:
        print(linea)

    if args.verify or parches_:
        if parches_ and not args.verify:
            print('  Hay parches: el PSNR se mide aunque no se haya pedido --verify.')
        valor, detalle, zonas = psnr_de(
            entradas, segmentos_por_entrada, destino, carpeta / 'filtergraph-psnr.txt',
            rejilla=rejilla, parches_=parches_,
        )
        # Con parches el numero de siempre se mide sobre lo que no es parche, y
        # cada parche lleva el suyo. El porque esta en psnr_de.
        donde = ' fuera de los parches' if zonas else ''
        if valor is None:
            problemas.append(
                'no se pudo medir el PSNR: ffmpeg no devolvio el promedio. '
                f'Ultimo error: {detalle}',
            )
        elif valor == 'inf':
            print(f'  PSNR{donde}: inf dB (identico al original recortado)')
        else:
            print(f'  PSNR{donde}: {valor} dB (minimo aceptado {config.PSNR_MINIMO})')
            if float(valor) < config.PSNR_MINIMO:
                problemas.append(
                    f'el PSNR{donde} dio {valor} dB y el minimo es {config.PSNR_MINIMO}: '
                    'la imagen se degrado mas de lo aceptable.',
                )
        for parche, promedio, peor in zonas:
            parche['peor'] = peor
            cuadros = sum(fin - inicio for inicio, fin in parche['salida'])
            print(
                f'  parche {parche["numero"]} de [{parche["indice"]}] ({cuadros} cuadros): '
                f'{peor} dB en el peor cuadro de su caja en todo el video, contra el '
                f'original con los parches puestos (promedio {promedio}, minimo aceptado '
                f'{config.PSNR_MINIMO})',
            )
            if peor != 'inf' and float(peor) < config.PSNR_MINIMO:
                problemas.append(
                    f'el parche {parche["numero"]} de [{parche["indice"]}] dio {peor} dB en su '
                    f'peor cuadro y el minimo es {config.PSNR_MINIMO}: en algun cuadro de su '
                    'rango la zona del render no es la del parche.',
                )

    if problemas:
        progreso.cerrar('fallo', '; '.join(problemas)[:800])
        print('\nLa verificacion no dio:', file=sys.stderr)
        for problema in problemas:
            print(f'  - {problema}', file=sys.stderr)
        print(f'\nEl archivo quedo en {destino}, pero no se da por bueno.', file=sys.stderr)
        return 1

    if parches_:
        # Recien aca, con la verificacion pasada: las capturas para mirar, el
        # registro que le exige ensamblar.py y la lista con los numeros.
        try:
            for parche in parches_:
                if not parche['salida']:
                    continue
                nombre = parches.nombre_de_captura(parche)
                parches.capturar(
                    destino, parche, fps_num, fps_den,
                    primera['info']['ancho'], primera['info']['alto'], frames_esperados,
                    carpeta / nombre,
                )
                parche['captura'] = nombre
        except RuntimeError as fallo:
            progreso.cerrar('fallo', str(fallo)[:800])
            print(f'\n{fallo}', file=sys.stderr)
            print('Sin la captura no hay como revisar el parche: no se da por bueno.',
                  file=sys.stderr)
            return 1
        parches.escribir_registro(
            carpeta, destino, {parte['indice']: parte['parches'] for parte in plan},
            parches_, fps_num, fps_den,
        )
        lista = _lista_de_parches(carpeta, args.slug, plan, parches_, fps_num, fps_den)
        vistos = [parche['captura'] for parche in parches_ if parche.get('captura')]
        print(f'\nParches: {len(parches_)} declarados, {len(vistos)} en el cuerpo -> {lista.name}')
        for captura in vistos:
            print(f'  mirar {carpeta / captura}')
        print('  En cada captura: el cuadro anterior al parche, el primero, el del medio, el '
              'ultimo y el posterior.')

    progreso.hecho()
    progreso.cerrar('termino')
    print(f'\nListo: {destino}')
    print('Nada se subio ni se publico: el archivo esta en la carpeta de trabajo.')
    return 0


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description='Motor de edicion del video largo: silencios, cortes y entrega.',
        epilog='El flujo es: analyze -> (senales, words, fotograma) -> escribir cortes.json -> build -> render -> ensamblar.py. build no renderiza: imprime cuanto recorta, deja el fcpxml y la lista de cortes con el texto que se va (cortes-aplicados.txt). Los parches que tapan una zona de la imagen se declaran en cortes.json y los aplica render (parches-aplicados.txt). Quien aprueba que y cuando lo dice cada capacidad.',
    )
    sub = parser.add_subparsers(dest='comando', required=True)

    # El orden en la ayuda es el del flujo real, no el alfabetico.
    analizar = sub.add_parser('analyze', help='mide los archivos y guarda trabajo.json')
    analizar.add_argument('--slug', required=True, help='nombre de la carpeta de trabajo')
    analizar.add_argument('archivos', nargs='+', help='rutas, en el orden del timeline')
    analizar.add_argument('--transcribe', default='none',
                          help='indices a transcribir: "0", "0,1", "all" o "none" (default: none)')
    analizar.add_argument('--modelo', default=None,
                          help='modelo de whisper. Sin esto lo elige el tool de transcripcion')
    analizar.add_argument('--ruidos', action='store_true',
                          help='confirma los tramos con sonido y sin palabras (golpes, clics) '
                               'transcribiendo cada recorte solo; build los corta. Necesita '
                               'transcripcion')
    analizar.add_argument('--marcas', action='store_true',
                          help='build aplica las marcas habladas de corte ("corte aca" ... '
                               '"retomamos"). Necesita transcripcion')

    senales = sub.add_parser('senales', help='gatillos hablados de un analisis ya hecho')
    senales.add_argument('--slug', required=True)
    senales.add_argument('--indice', type=int, default=None, help='un solo archivo')

    palabras = sub.add_parser('words', help='el tiempo exacto de cada palabra de un tramo')
    palabras.add_argument('--slug', required=True)
    palabras.add_argument('--desde', type=float, default=0.0, help='segundo inicial')
    palabras.add_argument('--hasta', type=float, default=1e9, help='segundo final')
    palabras.add_argument('--indice', type=int, default=0, help='que archivo (default: 0)')

    fotograma = sub.add_parser('fotograma',
                               help='la imagen del original en un segundo, para ubicar un parche')
    fotograma.add_argument('--slug', required=True)
    fotograma.add_argument('--indice', type=int, default=0, help='que archivo (default: 0)')
    fotograma.add_argument('--en', type=float, nargs='+', required=True,
                           help='segundos del original, uno o varios')
    fotograma.add_argument('--zona', type=int, nargs=4, metavar=('X', 'Y', 'ANCHO', 'ALTO'),
                           help='dibuja esa zona sobre el cuadro y recorta alrededor, para '
                                'comprobarla antes de declararla en "parches"')

    construir = sub.add_parser('build', help='escribe el .fcpxml desde cortes.json')
    construir.add_argument('--slug', required=True)

    render = sub.add_parser('render', help='escribe el .mp4 editado desde cortes.json')
    render.add_argument('--slug', required=True)
    render.add_argument('--verify', action='store_true',
                        help='mide el PSNR contra el original recortado y falla si no llega. '
                             'Comprueba la calidad del encode y el conteo de fotogramas, NO la '
                             'posicion exacta de cada corte: un corrimiento de un fotograma '
                             'puede pasar el umbral de PSNR. Con parches corre siempre, y mide '
                             'ademas cada parche en su peor cuadro')
    placa = render.add_mutually_exclusive_group()
    placa.add_argument('--gpu', action='store_true',
                       help='NVENC, que ya es el default. Se mantiene por compatibilidad. Si '
                            'la placa no responde, cae a libx264')
    placa.add_argument('--cpu', action='store_true',
                       help='fuerza libx264 (CRF 15, preset slow: valores de partida) en vez de '
                            'la placa')
    render.add_argument('--mezzanine', action='store_true',
                        help='sale casi sin perdida (CALIDAD_MEZZANINE de config.py) para '
                             'cuando otro paso hace el encode de entrega. Con la placa rinde '
                             'casi igual que sin --mezzanine: NVENC con -cq y -b:v 0 tiene un '
                             'techo de bitrate propio. Para un mezzanine de '
                             'verdad, usarlo con --cpu')

    args = parser.parse_args()
    comandos = {
        'analyze': cmd_analyze,
        'senales': cmd_senales,
        'words': cmd_words,
        'fotograma': cmd_fotograma,
        'build': cmd_build,
        'render': cmd_render,
    }
    try:
        return comandos[args.comando](args)
    except (RuntimeError, ValueError) as fallo:
        print(fallo, file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print('\nCortado a mano.', file=sys.stderr)
        return 130


if __name__ == '__main__':
    sys.exit(main())
