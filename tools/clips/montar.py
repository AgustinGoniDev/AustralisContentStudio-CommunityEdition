#!/usr/bin/env python3
"""
Monta los clips: corta, saca los silencios, quema los subtitulos y pone el
titulo de apertura. Una sola pasada de encode por clip.

Es el reemplazo de `cortar.py` para video hablado. `cortar.py` saca un tramo
tal cual esta; esto lo edita: mueve los bordes a donde termina una frase, tira
los silencios de adentro, y deja el texto en pantalla. La diferencia importa
porque un clip vertical que arranca a mitad de palabra o que tiene dos segundos
de aire en el medio no se termina de ver, por bueno que sea lo que dice.

Lo que hace, en orden, por cada momento del plan:

  1. Mueve `inicio` y `fin` a limites de palabra, y si hay un final de frase
     cerca, ahi. El modelo elige el momento leyendo texto; los milisegundos los
     pone esto, que tiene el tiempo de cada palabra.
  2. Parte el tramo en pedazos por cada hueco mas largo que --silencio, y deja
     solo --deja segundos de aire en la costura.
  3. Recalcula el tiempo de cada palabra sobre la linea de tiempo ya montada.
     Sin este paso los subtitulos se corren tanto como se acorto el clip.
  4. Llama a subtitular.py para el ASS y renderiza todo junto.

Un momento puede ser varios rangos no contiguos del video (`tramos` en el
plan). Cada rango pasa por los pasos 1 y 2 por separado y los pedazos se pegan
en el orden en que vienen, que puede no ser el cronologico a proposito.

La salida es siempre vertical, 1080x1920. Una fuente que no es 9:16 (un
archivo horizontal, un video bajado de YouTube) se recorta al centro a la
franja 9:16 mas grande que entra antes de escalarla (ver encuadre_de). Una
fuente vertical se monta exactamente como antes.

Uso:
    python montar.py --plan clips/<slug>/momentos.json --salida "~/Reels"
    python montar.py --plan ... --solo 3 --dry-run
"""

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import subtitular  # noqa: E402
# El id de un link de YouTube se lee en un solo lugar: el mismo parser con el
# que miniatura.py escribio el id que se compara aca.
from miniatura import DATOS as MINIATURA_DATOS  # noqa: E402
from miniatura import IMAGEN as MINIATURA_IMAGEN  # noqa: E402
from miniatura import id_de_youtube  # noqa: E402
from miniatura import leer_previo as leer_miniatura  # noqa: E402
from progreso import Progreso, reemplazar  # noqa: E402
from reencuadre import franja_vertical  # noqa: E402
import edicion  # noqa: E402  las tarjetas, la musica y la marca de agua de la edicion liviana
import llamados  # noqa: E402  el catalogo de palabras del llamado y la caja que lo pide
import pantalla  # noqa: E402  la pantalla de la grabacion horizontal cuando la vertical la corta
sys.path.insert(1, str(Path(__file__).resolve().parent.parent / 'transcribir'))
sys.path.insert(2, str(Path(__file__).resolve().parent.parent))
import studio_config  # noqa: E402  los colores de brand/brand.json, para la huella
import glosario  # noqa: E402  como se busca una frase o una palabra para corregirla, la misma del glosario


def _cargar_dopaminica():
    """dopaminica.py de esta carpeta, el estilo "dopaminica" de un momento.

    Se carga por su ruta y con otro nombre: tools/dopaminica/dopaminica.py (la
    de editar-yt-full) se llama igual, y un `import dopaminica` dependeria del
    orden de sys.path del proceso que importa este archivo.
    """
    import importlib.util  # noqa: PLC0415

    nombre = 'clips_dopaminica'
    ruta = Path(__file__).resolve().parent / 'dopaminica.py'
    if not ruta.is_file():
        # La Dopaminica de un clip no viaja en esta version: un momento que la
        # pide se monta sin ella y lo dice (ver ESTILO_DOPAMINICA).
        return None
    if nombre not in sys.modules:
        spec = importlib.util.spec_from_file_location(nombre, ruta)
        modulo = importlib.util.module_from_spec(spec)
        sys.modules[nombre] = modulo
        spec.loader.exec_module(modulo)
    return sys.modules[nombre]


dopaminica = _cargar_dopaminica()

def colores_de_marca(partida=False):
    """Los colores de la marca que quema el montaje: los de brand/brand.json, o los del tema de partida."""
    def color(clave, grupo):
        if partida:
            return studio_config.BRAND_DEFAULTS[grupo][clave].upper()
        return studio_config.color(clave, grupo)
    return {**{f'subtitles.{c}': color(c, 'subtitles') for c in studio_config.BRAND_DEFAULTS['subtitles']},
            **{f'colors.{c}': color(c, 'colors') for c in ('deep', 'accent', 'text', 'overlay_text_soft')}}


ESTILO_DOPAMINICA = 'dopaminica'
"""El valor de `estilo` de un momento que pide la Dopaminica. Sin dopaminica.py, se monta sin ella."""


def desde_de_caja(duracion, velocidad, cta_segundos, titulo_segundos):
    """El segundo de la voz (antes del cambio de velocidad) en que entra la caja del llamado.

    Los ultimos `cta_segundos` del clip terminado, nunca antes de que se apague
    el titulo. Es la cuenta que usa el filtro de la caja.
    """
    fin_titulo = min(titulo_segundos * velocidad, duracion * 0.45, duracion - 0.2)
    return max(0.0, duracion - cta_segundos * velocidad, fin_titulo if fin_titulo > 0.5 else 0.0)

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, 'reconfigure'):
        _stream.reconfigure(encoding='utf-8')

DURACION_MINIMA = 3.0
DURACION_MAXIMA = 180.0

# Un hueco de menos de esto es una respiracion y se deja: sacarla hace que el
# tipo suene apurado. De aca para arriba es tiempo muerto.
SILENCIO_MAXIMO = 0.85
SILENCIO_QUE_QUEDA = 0.36

# Un hueco de mas de esto no es una pausa: es un cambio de escena. En material
# grabado con OBS ahi es donde se apaga la pantalla compartida, cambia el
# encuadre o arranca otra toma. Puentearlo produce exactamente el corte brusco
# que se quiere evitar, asi que el clip se corta ahi.
HUECO_MAXIMO = 10.0

# Aire en los bordes. Cortar exacto en el limite de la palabra come la ultima
# silaba, porque el tiempo que da el modelo es donde deja de haber energia, no
# donde termina el sonido.
AIRE_ANTES = 0.22
AIRE_DESPUES = 0.48

# Cuanto se permite mover un borde para caer en un final de frase.
TOLERANCIA = 2.5

# El video de salida. 1080x1920 es la unica medida que aceptan Reels, Shorts y
# TikTok sin recomprimir de su lado.
ANCHO = 1080
ALTO = 1920

# Cuanto se puede apartar de 9:16 la relacion de la fuente sin que se la
# recorte, como fraccion. La grabacion vertical de OBS es 1080x1920 justo; una
# fuente horizontal (un archivo cualquiera o un video bajado de YouTube) queda
# lejisimos. El panel aplica la misma regla para avisar antes de montar
# (`encuadreDe` en panel/lib/modulos/clips.ts): si cambia aca, cambia alla.
TOLERANCIA_VERTICAL = 0.02

# Altura del subtitulo: abajo, justo encima de la franja que tapa la interfaz
# de Reels. Es fija y no depende de donde este la cara: arriba, en los ultimos
# segundos, flota la caja del llamado sobre la pantalla compartida, y el
# subtitulo sigue en su lugar debajo de la cara.
MARGEN_ABAJO = 340

# Fundido de salida de la imagen y encadenado con la cola del cierre. No hay
# fundido de entrada: el primer cuadro de un clip es su portada y nunca puede
# ser negro (valor de partida, 2026-10-08). El titulo de apertura tampoco
# tiene fundido de entrada: se ve entero desde el cuadro 0, asi la portada del
# reel lo muestra (2026-11-10).
FUNDIDO = 0.30

# Encadenado en cada costura. Un corte seco donde se saco un silencio cae, en
# material grabado con pantalla compartida, justo cuando una slide esta
# animando, y se lee como un error de reproduccion. Un cuarto de segundo de
# mezcla lo convierte en una transicion.
SOLAPE = 0.22

# Donde vive la tipografia de la marca, que no esta instalada en el sistema: la
# carpeta del archivo de `fonts.display_file` (con el tema de partida,
# `assets/`). Es lo que hace que un clip salga igual en cualquier maquina: sin
# esto libass elige otra fuente y no lo dice. El nombre de la tipografia entra
# en la huella (`fuente`), asi que cambiarla en brand.json rehace los clips; con
# la de partida, la huella es la de siempre.
ASSETS = subtitular.ARCHIVO_FUENTE.parent
FIN_DE_FRASE = '.?!'

# Version del montaje. Entra en la huella: se sube cuando un cambio en este
# script cambia el archivo que sale a partir del mismo plan, para que la
# corrida siguiente rehaga los clips montados con la version anterior.
# 4 (2026-10-08): sin fundido de entrada y con el rango de color de la fuente
# leido del archivo en vez de asumido.
# 5 (2026-11-08): el cierre pide comentar la palabra del llamado en vez de un
# numero por clip, y la cola con la miniatura va solo en el clip que la pide.
# 6 (2026-11-10): el titulo se ve entero desde el cuadro 0, sin fundido de
# entrada, para que quede en la portada.
# La edicion liviana (2026-11-12: la pantalla de la horizontal, la marca de
# agua, el texto del cierre, las correcciones de un clip, las tarjetas y la
# musica) no sube el motor: cada cosa entra a la huella solo en el clip que la
# lleva, asi un clip sin edicion conserva la huella y la aprobacion de antes.
# El catalogo de llamados (2026-11-13: la caja en vez del panel, la palabra del
# catalogo y la marca de agua por defecto) tampoco: la caja y su frase entran
# en el cierre de la huella, y un clip ya montado con el panel conserva lo que
# tiene quemado mientras su plan no cambie (ver huella_anterior_al_catalogo).
# La Dopaminica (2026-11-15, dopaminica.py) tampoco: entra en `ajustes.dopaminica`
# solo en el clip con `estilo: "dopaminica"` (lo prueba test_dopaminica.py).
MOTOR = 6

# Cuadros por segundo de la salida.
FPS = 30

# Tope de `retraso_imagen`, en segundos. Mas que medio segundo no es un
# desfase de la grabacion: casi seguro es un valor escrito en milisegundos.
RETRASO_MAXIMO = 0.5

# Donde termina el panel de la pantalla en la escena vertical de OBS, cuando
# pantalla.py no lo midio: medido en las verticales de esta PC (fila 813).
# Solo ubica la marca de agua.
PANEL_POR_DEFECTO = 813

# El texto propio del cierre (`cierre_texto` del momento): una linea debajo
# de la palabra del llamado, en el mismo panel. La caja del catalogo no lo
# dibuja (la frase del momento, `frase`, es lo que lo reemplaza); queda para
# calcular la huella de los clips montados con el panel.
LARGO_CIERRE_TEXTO = 90

# Como cerraban los clips entre el 2026-11-08 y el 2026-11-13: un panel que
# tapaba la mitad de arriba con la unica palabra, NEGOCIO, durante los ultimos
# 5 s de la voz, y sin marca de agua salvo `marca_agua: true`. No se vuelve a
# montar asi: sirve para reconocer un clip montado con ese cierre y no
# rehacerlo mientras su plan no cambie.
LLAMADO_ANTERIOR = 'NEGOCIO'
CTA_SEGUNDOS_ANTERIOR = 5.0


def slug(texto, largo=60):
    """Nombre de archivo ASCII. Los acentos se transliteran, no se conservan.

    `cortar.py` usa isalnum(), que en Python 3 acepta 'é', y produce archivos
    que el panel lista pero no puede reproducir: su validacion de ruta es
    ASCII. Trabajando en espanol eso pasa el primer dia.
    """
    plano = unicodedata.normalize('NFKD', texto).encode('ascii', 'ignore').decode('ascii')
    limpio = re.sub(r'[^a-zA-Z0-9]+', '-', plano).strip('-').lower()
    return (limpio or 'clip')[:largo].strip('-')


def ruta_de_filtro(ruta, desde):
    """Una ruta como la lee libavfilter: relativa a `desde`, sin dos puntos.

    Verificado corriendo ffmpeg: el `fontsdir` del filtro `ass` NO acepta una
    ruta absoluta de Windows con ningun escapado — ni con una barra invertida,
    ni con dos, ni entre comillas. Los dos puntos son el separador de opciones
    del filtro y el parseo muere con un error que ni menciona la ruta. Una ruta
    relativa no tiene dos puntos, y por eso anda. Es la misma razon por la que
    el .ass se nombra relativo y ffmpeg se corre parado en la carpeta.
    """
    return Path(os.path.relpath(str(ruta), str(desde))).as_posix()


def correr(comando, cwd=None):
    return subprocess.run(comando, cwd=cwd, capture_output=True, text=True, encoding='utf-8', errors='replace')


def guardar_montaje(ruta, video, pista, montados):
    """Escribe montaje.json entero y de una vez: a un .tmp y despues reemplaza.

    Se llama despues de cada clip y no una sola vez al final. Si la corrida se
    cae en el tercero, los dos primeros quedan registrados con su huella y la
    corrida siguiente no los rehace.
    """
    temporal = ruta.with_name(ruta.name + '.tmp')
    temporal.write_text(
        json.dumps(
            {'video': str(video), 'pista_audio': pista, 'clips': [montados[n] for n in sorted(montados)]},
            ensure_ascii=False,
            indent=2,
        ),
        encoding='utf-8',
    )
    reemplazar(temporal, ruta)


def duracion_de(video):
    salida = correr(
        ['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(video)],
    )
    try:
        return float(salida.stdout.strip())
    except ValueError:
        return None


def elegir_pista(video):
    """Devuelve el indice de la pista de audio con voz.

    OBS graba micro y escritorio en pistas separadas y deja muda la que no se
    uso. ffmpeg, sin -map, elige por cantidad de canales: con dos pistas
    estereo iguales puede quedarse con la vacia y el clip sale sin audio.
    """
    sonda = correr(
        [
            'ffprobe', '-v', 'error', '-select_streams', 'a',
            '-show_entries', 'stream=index', '-of', 'csv=p=0', str(video),
        ],
    )
    pistas = [linea for linea in sonda.stdout.split() if linea.strip()]
    if len(pistas) <= 1:
        return 0, []

    medidas = []
    for indice in range(len(pistas)):
        medida = correr(
            [
                'ffmpeg', '-hide_banner', '-ss', '600', '-t', '45', '-i', str(video),
                '-map', f'0:a:{indice}', '-af', 'volumedetect', '-f', 'null', '-',
            ],
        )
        encontrado = re.search(r'mean_volume:\s*(-?\d+(?:\.\d+)?) dB', medida.stderr)
        medidas.append(float(encontrado.group(1)) if encontrado else -99.0)

    mejor = max(range(len(medidas)), key=lambda i: medidas[i])
    return mejor, medidas


def aplicar_correcciones(palabras, mapa):
    """Reescribe terminos que el modelo escribe mal: las correcciones del video y las del clip.

    Ultima red antes de quemar el texto en el video. Es la misma funcion con la
    que se aplica el glosario al transcribir (`glosario.apply`, en
    tools/transcribir/): una sola forma de buscar una frase o una palabra. Aca
    se aplican solo las de este video (`correcciones.json`) y las de este clip
    (`correcciones` del momento); el glosario ya esta en las palabras de la
    transcripcion.
    """
    return glosario.apply(palabras, mapa)


def resolver(nombre, del_plan, de_la_linea, defecto):
    """Precedencia: lo que se paso a mano gana, despues el plan, despues el default.

    Existe porque el panel no le pasa las opciones como flags: lo corre con
    `--plan`, `--palabras` y `--salida` y nada mas
    (`panel/lib/modulos/clips.pipeline.ts`). Las opciones que se tocan desde la
    pantalla viajan en el propio `momentos.json`, que si es determinista. La linea de comandos sigue mandando para poder probar algo
    sin escribir el plan.
    """
    if de_la_linea is not None:
        return de_la_linea
    valor = del_plan.get(nombre)
    return defecto if valor is None else valor


# La velocidad de un clip cuando ni el flag, ni el clip, ni el plan la dicen
# (valor de partida, 2026-11-10). Antes era 1. Un plan anterior que no la decia
# tiene escrita la suya desde ese dia, asi que no cambia.
VELOCIDAD_POR_DEFECTO = 1.1

# El rango de la saturacion de un clip (`momento.saturacion`, 1 es la del
# original). Lo mismo valida el panel (`SaturacionSchema` en clips.ts).
SATURACION_MINIMA = 0.5
SATURACION_MAXIMA = 2.0


def velocidad_de(momento, de_la_linea, del_plan):
    """La velocidad de un clip: el flag, despues el clip, despues el plan, despues el default.

    Es `resolver()` con un escalon mas. La velocidad del video es un default:
    un clip que la necesita distinta la lleva en su propio momento, y cambiar
    la del video no lo toca.
    """
    for valor in (de_la_linea, momento.get('velocidad'), del_plan.get('velocidad')):
        if valor is not None:
            return valor
    return VELOCIDAD_POR_DEFECTO


def _numero_valido(valor):
    return isinstance(valor, int) and not isinstance(valor, bool) and valor > 0


def identidad(momento):
    """El numero con el que el panel registra la publicacion del clip, para montaje.json.

    Es `cta_numero`, que lo asigna el panel desde su registro (clips.cta) y lo
    escribe en el plan; este script solo lo copia. Hasta el 2026-11-08 era
    tambien el numero que el cierre pedia comentar. Ya no se quema en el video:
    queda como la identidad del clip para publicarlo una sola vez.
    """
    valor = momento.get('cta_numero')
    return {'cta_numero': valor} if _numero_valido(valor) else {}


def miniatura_del_video(video_youtube, carpeta):
    """La miniatura del video completo para la cola del cierre, o por que no se puede montar.

    Devuelve ({ruta, id, huella}, None) o (None, que falta y como se arregla).
    Se pide solo cuando algun clip de la corrida lleva `miniatura: true`. Se
    niega en vez de sacar ese clip sin la miniatura, o con la de otro video:
    es una promesa que se descubre rota recien publicada.
    """
    if not video_youtube:
        return None, (
            'Un clip de esta corrida lleva la miniatura del video completo (`miniatura: true`) y el '
            'plan no tiene el link del video (`opciones.video_youtube`). Se carga en el panel, en los '
            'valores del video, o se le saca la miniatura al clip.'
        )
    id_video = id_de_youtube(video_youtube)
    if id_video is None:
        return None, (
            f'`opciones.video_youtube` no es un link de un video de YouTube: {video_youtube}\n'
            f'Tiene que ser youtu.be/<id>, youtube.com/watch?v=<id> o youtube.com/shorts/<id>. '
            f'Se corrige en el panel, en los valores del video.'
        )

    imagen = carpeta / MINIATURA_IMAGEN
    datos = leer_miniatura(carpeta)
    bajar = (
        f'Se baja con:\n'
        f'  python tools/clips/miniatura.py "{video_youtube}" "{carpeta}"'
    )
    if not imagen.exists() or datos is None:
        return None, f'Falta la miniatura del video completo ({MINIATURA_IMAGEN} y {MINIATURA_DATOS}).\n{bajar}'
    if datos.get('id') != id_video:
        return None, (
            f'La miniatura de la carpeta es del video {datos.get("id")}, pero el link del plan es del '
            f'video {id_video}. Hay que bajar la del link del plan.\n{bajar} --rehacer'
        )

    contenido = hashlib.sha256(imagen.read_bytes()).hexdigest()[:16]
    return {'ruta': imagen, 'id': id_video, 'huella': contenido}, None


def describir_cierre(palabra, con_cola, con_marca):
    """El cierre de un clip en pocas palabras, para lo que se imprime."""
    partes = [f'llamado {palabra}' if palabra else 'sin llamado']
    if con_cola:
        partes.append('con miniatura')
    if con_marca:
        partes.append('con marca de agua')
    return ', '.join(partes)


def con_marca_de_agua(momento):
    """Si el clip lleva la marca de agua: todos, salvo `marca_agua: false` (desde el 2026-11-13)."""
    return momento.get('marca_agua') is not False


def llamado_explicito(momento):
    """Si el momento dice su llamado como se escribe desde el catalogo: una palabra o una frase propia.

    Un momento asi nunca se monto con el panel de antes, o se lo cambio a
    proposito: no se lo compara con la huella de antes del catalogo.
    """
    return isinstance(momento.get('llamado'), str) or momento.get('frase') is not None


def cierre_anterior_al_catalogo(momento, sin_cierre, cta_segundos, par_pantalla, panel_alto, cierre_cola):
    """El cierre de la huella como lo calculaba el montaje del panel (2026-11-08 a 2026-11-13).

    `cierre_cola` es lo que el cierre de hoy dice de la miniatura ({miniatura,
    placa_segundos}), o None: no cambio con el catalogo.
    """
    con_llamado = not sin_cierre and momento.get('llamado') is not False
    if not con_llamado and not cierre_cola:
        return None
    cierre = {'llamado': LLAMADO_ANTERIOR if con_llamado else None}
    if con_llamado:
        cierre['cta_segundos'] = cta_segundos
        texto = str(momento.get('cierre_texto') or '').strip()[:LARGO_CIERRE_TEXTO]
        if texto:
            cierre['texto'] = texto
        if par_pantalla:
            cierre['panel'] = panel_alto
    if cierre_cola:
        cierre.update(cierre_cola)
    return cierre


def huella(titulo, tramos, palabras, velocidad, retraso, cta, ajustes):
    """Que produjo este clip, resumido. Si no cambio, no hay nada que rehacer.

    Cambiar el titulo de un clip no deberia obligar a renderizar los otros. Con
    esto el montaje es idempotente: se vuelve a correr entero y solo se rehace
    lo que cambio. Es preferible a un `--momento N` porque no deja estado
    prendido que despues nadie se acuerda de apagar.

    Se calcula con lo que efectivamente se va a renderizar, no con lo que lo
    pidio: los tramos ya ajustados, las palabras ya corregidas, la velocidad y
    el cierre ya resueltos. Asi un cambio que no mueve el resultado (la fecha
    de la transcripcion, una correccion que no aparece en este clip, la
    velocidad del video en un clip que tiene la suya) no rehace el clip ni le
    borra el veredicto.
    """
    material = json.dumps(
        {
            'motor': MOTOR,
            'titulo': titulo,
            'tramos': [[round(a, 3), round(b, 3)] for a, b in tramos],
            'palabras': [[round(p['inicio'], 3), round(p['fin'], 3), p['texto']] for p in palabras],
            'velocidad': float(velocidad),
            'retraso_imagen': float(retraso),
            'cta': cta,
            'ajustes': ajustes,
        },
        sort_keys=True,
        ensure_ascii=False,
    )
    return hashlib.sha256(material.encode('utf-8')).hexdigest()[:16]


def cargar_palabras(ruta):
    """Aplana el JSON de transcribir.py --palabras a una sola lista."""
    datos = json.loads(Path(ruta).read_text(encoding='utf-8'))
    palabras = []
    for segmento in datos.get('segmentos', []):
        for palabra in segmento.get('palabras', []):
            if palabra.get('texto'):
                palabras.append(palabra)
    return palabras


def ajustar_limites(palabras, inicio, fin):
    """Mueve los bordes del momento a limites de palabra, prefiriendo frases.

    Los bordes que llegan del plan no caen sobre una palabra: el modelo eligio
    leyendo una transcripcion y el montaje usa otra, mas fina, cuyos tiempos no
    coinciden al milisegundo. Y un borde puede caer directamente en un silencio
    —el modelo pide hasta el segundo 300 y el habla termino en el 295—, que es
    lo normal cuando cierra una idea.

    Por eso la tolerancia es una preferencia y no un requisito: si no hay
    ninguna palabra cerca del borde, se toma la ultima que entra en el rango.
    Exigirla descartaba el momento entero por unos segundos de silencio.
    """
    candidatos_inicio = [
        i for i, p in enumerate(palabras)
        if inicio - TOLERANCIA <= p['inicio'] <= inicio + TOLERANCIA
    ]
    if not candidatos_inicio:
        # La primera palabra que arranca dentro del momento.
        candidatos_inicio = [i for i, p in enumerate(palabras) if p['inicio'] >= inicio - TOLERANCIA][:1]

    candidatos_fin = [
        i for i, p in enumerate(palabras)
        if fin - TOLERANCIA <= p['fin'] <= fin + TOLERANCIA
    ]
    if not candidatos_fin:
        # La ultima que termina antes del borde: el resto era silencio.
        candidatos_fin = [i for i, p in enumerate(palabras) if p['fin'] <= fin + TOLERANCIA][-1:]

    if not candidatos_inicio or not candidatos_fin:
        return None

    # Arrancar despues de un punto es lo que hace que el clip no suene como si
    # ya hubiera empezado.
    arranques = [i for i in candidatos_inicio if i == 0 or palabras[i - 1]['texto'][-1:] in FIN_DE_FRASE]
    desde = min(arranques or candidatos_inicio, key=lambda i: abs(palabras[i]['inicio'] - inicio))

    cierres = [i for i in candidatos_fin if palabras[i]['texto'][-1:] in FIN_DE_FRASE and i >= desde]
    hasta = min(cierres or [i for i in candidatos_fin if i >= desde] or [candidatos_fin[-1]],
                key=lambda i: abs(palabras[i]['fin'] - fin))
    if hasta < desde:
        return None
    return desde, hasta


def armar_tramos(palabras, desde, hasta, silencio, deja, hueco_maximo=HUECO_MAXIMO):
    """Parte el rango en tramos, salteando los huecos largos.

    Devuelve (tramos, cortado_en): `cortado_en` avisa que el clip termino antes
    de lo pedido porque se topo con un hueco demasiado grande.
    """
    borde_inicial = max(0.0, palabras[desde]['inicio'] - AIRE_ANTES)

    tramos = []
    abre = borde_inicial
    cortado_en = None
    ultimo = hasta
    for k in range(desde, hasta):
        hueco = palabras[k + 1]['inicio'] - palabras[k]['fin']
        if hueco > hueco_maximo:
            cortado_en = round(palabras[k]['fin'], 1)
            ultimo = k
            break
        if hueco > silencio:
            tramos.append((abre, palabras[k]['fin'] + deja / 2))
            abre = palabras[k + 1]['inicio'] - deja / 2
    tramos.append((abre, palabras[ultimo]['fin'] + AIRE_DESPUES))
    return [(a, b) for a, b in tramos if b - a > 0.15], cortado_en, ultimo


def remapear(palabras, desde, hasta, tramos, solape=SOLAPE):
    """Pasa el tiempo de cada palabra a la linea de tiempo del clip montado.

    Es el caso de un solo rango contiguo de palabras. Se conserva con esta
    firma porque otros motores la llaman asi; el trabajo lo hace
    remapear_elegidas().
    """
    return remapear_elegidas(palabras[desde:hasta + 1], tramos, solape)


def remapear_elegidas(elegidas, tramos, solape=SOLAPE):
    """Pasa el tiempo de cada palabra a la linea de tiempo del clip montado.

    Cada encadenado solapa `solape` segundos, asi que el tramo i arranca
    `i * solape` antes de lo que sugeriria sumar duraciones. Sin restarlo, los
    subtitulos se corren un cuarto de segundo por cada costura.

    Se recorre tramo por tramo y no palabra por palabra: cuando los tramos se
    pegan fuera del orden cronologico (el remate primero), las palabras tienen
    que salir en el orden del clip y no en el del video, porque subtitular.py
    las agrupa en ese orden. Con tramos en orden, el resultado es el mismo.
    """
    desplazamientos = []
    acumulado = 0.0
    for indice, (a, b) in enumerate(tramos):
        desplazamientos.append(acumulado - indice * solape)
        acumulado += b - a
    acumulado -= max(0, len(tramos) - 1) * solape

    nuevas = []
    for indice, (a, b) in enumerate(tramos):
        base = desplazamientos[indice] - a
        for palabra in elegidas:
            medio = (palabra['inicio'] + palabra['fin']) / 2
            if a <= medio <= b:
                nuevas.append(
                    {
                        'inicio': max(desplazamientos[indice], palabra['inicio'] + base),
                        'fin': min(desplazamientos[indice] + (b - a), palabra['fin'] + base),
                        'texto': palabra['texto'],
                    },
                )
    return nuevas, acumulado


def rangos_de(momento):
    """Los rangos del video original que forman el momento, en orden de pegado.

    Sin `tramos`, el rango es `inicio`-`fin`, como siempre. Con `tramos`, cada
    par es un rango y el orden de la lista se respeta: no se ordena, porque
    poner el remate antes que el planteo es justamente para lo que existe.
    Devuelve (rangos, None) o (None, por que no sirve).
    """
    crudos = momento.get('tramos')
    if not crudos:
        return [(float(momento['inicio']), float(momento['fin']))], None
    if not isinstance(crudos, list):
        return None, '`tramos` tiene que ser una lista de pares [inicio, fin]'
    rangos = []
    for posicion, par in enumerate(crudos, start=1):
        try:
            a, b = (float(valor) for valor in par)
        except (TypeError, ValueError):
            return None, f'el tramo {posicion} no es un par [inicio, fin] de numeros: {par!r}'
        if a < 0 or b <= a:
            return None, f'el tramo {posicion} ({a}-{b}) tiene que terminar despues de empezar'
        rangos.append((a, b))
    return rangos, None


def cuadros_de(video):
    """Cuadros por segundo del video original, o None si ffprobe no lo sabe."""
    salida = correr(
        [
            'ffprobe', '-v', 'error', '-select_streams', 'v:0',
            '-show_entries', 'stream=avg_frame_rate,r_frame_rate', '-of', 'json', str(video),
        ],
    )
    try:
        stream = json.loads(salida.stdout)['streams'][0]
    except (json.JSONDecodeError, KeyError, IndexError):
        return None
    for clave in ('avg_frame_rate', 'r_frame_rate'):
        try:
            num, den = (float(parte) for parte in stream.get(clave, '').split('/'))
            valor = num / den
        except (ValueError, ZeroDivisionError):
            continue
        if 1 <= valor <= 240:
            return valor
    return None


def rango_de(video):
    """El rango de color de la imagen del original: ('full' | 'limited', motivo).

    El escalado tiene que saber en que rango vienen las muestras: si lee una
    fuente de rango limitado como completa, la vuelve a comprimir al pasarla a
    limitado y el clip sale lavado (negro en 30 en vez de 16). La salida
    vertical de OBS venia en rango completo hasta septiembre (yuvj420p, `pc`);
    las verticales del 2026-10-07 vienen en limitado (yuv420p, `tv`), y el
    render del motor de edicion (editar.py render) tambien. Por eso se lee del archivo en vez de
    asumirse.

    `motivo` es None cuando el archivo lo declara. Si no lo declara, se decide
    como ffmpeg y los reproductores: yuvj* es completo, el resto de YUV es
    limitado; y se devuelve por que, para decirlo en la salida.
    """
    salida = correr(
        [
            'ffprobe', '-v', 'error', '-select_streams', 'v:0',
            '-show_entries', 'stream=color_range,pix_fmt', '-of', 'json', str(video),
        ],
    )
    try:
        stream = json.loads(salida.stdout)['streams'][0]
    except (json.JSONDecodeError, KeyError, IndexError):
        return 'limited', 'ffprobe no pudo leerlo; sin dato, YUV es de rango limitado'
    declarado = stream.get('color_range')
    if declarado == 'pc':
        return 'full', None
    if declarado == 'tv':
        return 'limited', None
    if str(stream.get('pix_fmt') or '').startswith('yuvj'):
        return 'full', f'el archivo no lo declara; {stream["pix_fmt"]} es de rango completo'
    return 'limited', 'el archivo no lo declara; sin declararlo, YUV es de rango limitado'


def encuadre_de(video):
    """El recorte que lleva la fuente a 9:16, o None si ya es vertical: (recorte, aviso).

    La salida es siempre ANCHOxALTO. Una fuente vertical se escala entera, como
    siempre, y el filtro y la huella quedan identicos. Una que no es 9:16 -- un
    archivo horizontal, un video bajado de YouTube -- se recorta al centro a la
    franja 9:16 mas grande que entra (`franja_vertical`, la misma de
    `cortar.py --vertical`) y despues se escala. Sin el recorte, el escalado la
    aplastaba a lo ancho y el archivo salia con pixeles no cuadrados, que los
    reproductores muestran horizontal y con el texto estirado.

    Mide lo que se ve: un video de celular guardado en 1920x1080 con una
    rotacion de 90 grados se decodifica parado, y es vertical.

    Si ffprobe no puede medirla, se monta como antes, sin recorte, y se avisa.
    """
    salida = correr(
        [
            'ffprobe', '-v', 'error', '-select_streams', 'v:0',
            '-show_entries', 'stream=width,height:stream_side_data=rotation:stream_tags=rotate',
            '-of', 'json', str(video),
        ],
    )
    try:
        stream = json.loads(salida.stdout)['streams'][0]
        ancho, alto = int(stream['width']), int(stream['height'])
    except (json.JSONDecodeError, KeyError, IndexError, TypeError, ValueError):
        return None, 'No pude medir el video: se monta sin recortar a 9:16.'
    rotaciones = [lado.get('rotation') for lado in stream.get('side_data_list') or [] if 'rotation' in lado]
    rotaciones.append((stream.get('tags') or {}).get('rotate'))
    for rotacion in rotaciones:
        try:
            if round(float(rotacion)) % 180 != 0:
                ancho, alto = alto, ancho
            break
        except (TypeError, ValueError):
            continue
    if ancho <= 0 or alto <= 0:
        return None, f'ffprobe dio medidas imposibles ({ancho}x{alto}): se monta sin recortar a 9:16.'
    if abs(ancho / alto - ANCHO / ALTO) <= TOLERANCIA_VERTICAL * ANCHO / ALTO:
        return None, None
    franja_ancho, franja_alto = franja_vertical(ancho, alto)
    # Al centro, en pares: el recorte cae sobre la grilla del croma.
    x = (ancho - franja_ancho) // 2 // 2 * 2
    y = (alto - franja_alto) // 2 // 2 * 2
    return (
        f'crop={franja_ancho}:{franja_alto}:{x}:{y}',
        f'El video es {ancho}x{alto} y no vertical: cada clip se recorta al centro a '
        f'{franja_ancho}x{franja_alto} (9:16) y se lleva a {ANCHO}x{ALTO}.',
    )


def medidas_de_video(video):
    """{ancho, alto} de la imagen del original, o las de la salida si ffprobe no puede leerlo."""
    salida = correr(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height',
                     '-of', 'json', str(video)])
    try:
        stream = json.loads(salida.stdout)['streams'][0]
        return {'ancho': int(stream['width']), 'alto': int(stream['height'])}
    except (json.JSONDecodeError, KeyError, IndexError, TypeError, ValueError):
        return {'ancho': ANCHO, 'alto': ALTO}


def cuadro_mas_cercano(segundos, fps=FPS):
    """El instante del cuadro de salida en el que xfade engancha un offset.

    xfade pasa el offset a la base de tiempo del cuadro con av_rescale_q, que
    redondea al mas cercano y el medio hacia arriba. Se calcula en
    microsegundos enteros, como ffmpeg, para que un 7.45 de coma flotante no
    redondee distinto.
    """
    micro = round(segundos * 1_000_000)
    return ((micro * fps + 500_000) // 1_000_000) / fps


def filtro(tramos, origen, duracion, ass, fundido, solape=SOLAPE, fontsdir=None, carpeta=None,
           velocidad=1.0, entradas=None, pista=0, retraso=0.0, fps_fuente=None, cola=None, rango='full',
           recorte=None, saturacion=1.0, compuesto=None, marca=None, tapados=None, caja=None, zooms=None):
    """Arma el filter_complex: recorta, encadena, subtitula y funde la salida.

    `zooms` son los de la Dopaminica (dopaminica.preparar): [{desde, hasta,
    crop}] por cuadro de la imagen ya encadenada, antes del cambio de
    velocidad. Van despues del encadenado y antes de quemar el texto: cada
    tramo se recorta (`crop`, o nada en 1,0) y se lleva al cuadro entero, asi el
    titulo, los subtitulos, la marca y la caja quedan donde van. En la
    Dopaminica, `marca` lleva ademas `hasta` (se apaga cuando entro la caja) y
    `caja` lleva `y_cola` (en la cola de la miniatura vuelve a su lugar). Sin
    nada de eso, el filtro es el de siempre.

    `caja` es la caja del llamado (llamados.py): {entrada, entrada_cola, x, y,
    desde}, con `x` e `y` la esquina del PNG (la caja mas su margen) y `desde`
    el segundo de la voz, antes del cambio de velocidad, en que aparece. Entra
    con un fundido y subiendo un poco, y se queda hasta el final de la voz; va
    encima de la imagen ya subtitulada y de la marca de agua. Si el clip lleva
    la cola de la miniatura, la misma caja va quieta sobre la cola, por el
    input `entrada_cola`, en el mismo lugar.

    `compuesto` pone en el panel de la pantalla la ventana de la grabacion
    horizontal que eligio pantalla.py: {par, clip, entradas_h, rango_h,
    fps_h}, con `entradas_h` como `entradas` pero de los inputs de la
    horizontal, que arrancan corridos el desfase entre las dos grabaciones.
    Sin el, la imagen de cada tramo es exactamente la de siempre.

    `marca` es la marca de agua: {entrada, x, y, ancho, opacidad}. Va encima de
    la imagen ya subtitulada y antes del cambio de velocidad; no pasa a la cola
    de la miniatura.

    `tapados` son los parches de la edicion del video largo que la vertical
    muestra (pantalla.tapados_en_vertical): se tapan igual, en su zona y su
    tiempo, sobre la imagen de la vertical. Con `compuesto`, los tapa la
    cadena de la horizontal (estan en su clip de pantalla.json).

    `saturacion` distinta de 1 pasa la imagen por `eq=saturation` antes de
    quemar el texto, asi el titulo y los subtitulos conservan sus colores.

    No funde la entrada: el cuadro 0 es la portada del clip y tiene que
    mostrar la imagen (ver FUNDIDO).

    `recorte` es el `crop=` que devuelve encuadre_de() para una fuente que no
    es vertical, o None. Va antes del escalado, que con recorte usa lanczos
    (agranda la franja) y deja los pixeles cuadrados. Sin recorte, la cadena
    de cada tramo es exactamente la de siempre.

    `rango` es el rango de color del original, el que devuelve rango_de():
    'full' o 'limited'. El escalado lo lee asi y entrega siempre limitado, que
    es lo que esperan Reels, Shorts y TikTok. El default es 'full' porque es lo
    que este filtro asumia antes de leerlo del archivo.

    `cola` es la cola quieta con la miniatura del video completo, solo en el
    clip que la lleva: {entrada, placa}. Se pega despues de la voz y despues
    del cambio de velocidad, asi que dura `placa` segundos a cualquier
    velocidad. Es un fondo negro con la miniatura, que llega por el input
    `entrada`, y el texto del llamado, si el clip lo lleva, que esta en el
    mismo .ass despues de `duracion` (ver subtitular.construir()). Entra con un
    encadenado de FUNDIDO que se pisa con el final de la voz, y va en silencio.

    `entradas` dice, por tramo, de que input de ffmpeg sale y en que segundo
    del video original arranca ese input: [(indice, origen), ...]. Sin eso,
    todos salen del input 0, que arranca en `origen`, que es el caso de un
    momento de un solo rango.

    `pista` es la pista de audio con voz que eligio elegir_pista(). Se nombra
    en cada input: `[k:a]` deja que ffmpeg tome la primera, que en una
    grabacion de OBS puede ser la muda.

    `retraso` es cuanto llega tarde la imagen respecto de la voz en la
    grabacion, en segundos. La imagen de cada tramo se recorta `retraso` mas
    tarde que el audio; el audio no se mueve, y con el no se mueven los
    subtitulos. Quien llama se asegura de que cada input arranque antes que el
    primer recorte de imagen que se le pide.

    Cada cuadro de la salida muestra el cuadro del original mas cercano al
    instante que suena. Hacen falta tres cosas, medidas contra un video
    sintetico que tiene el numero de cuadro en la imagen:

      - `trim` corta sobre los cuadros del original, antes de `fps`, medio
        cuadro del original antes del instante pedido (`fps_fuente`): se queda
        con el primer cuadro desde el corte, y asi ese es el mas cercano.
        Cortar despues de `fps=30` dejaba la imagen de cada tramo hasta un
        cuadro de salida corrida, segun donde cayera el corte.
      - Antes de `fps` los tiempos se corren un cuarto de cuadro de salida.
        Los tiempos de OBS van en milisegundos (16, 17, 17 ms entre cuadros a
        60), y sin ese corrimiento el cuadro impar cae a veces de un lado y a
        veces del otro del redondeo: la imagen temblaba entre 0 y 16 ms.
      - La imagen de cada tramo que entra por una costura se corre lo que la
        corre xfade, que la engancha en el cuadro mas cercano a su offset
        mientras acrossfade pega el audio justo en el offset.

    Un momento de varios rangos usa un input por rango, y no uno solo largo,
    por dos razones: no decodifica los minutos que hay entre un rango y otro, y
    cuando los rangos van fuera de orden no obliga a ffmpeg a guardar en
    memoria todo el rango de atras mientras encadena el de adelante.
    """
    cantidad = len(tramos)
    if entradas is None:
        entradas = [(0, origen)] * cantidad
    # Que tramos salen de cada input, en el orden en que aparecen.
    por_input = {}
    for posicion, (indice, _) in enumerate(entradas):
        por_input.setdefault(indice, []).append(posicion)
    partes = [
        f'[{indice}:v]split={len(posiciones)}' + ''.join(f'[sv{i}]' for i in posiciones)
        for indice, posiciones in por_input.items()
    ] + [
        f'[{indice}:a:{pista}]asplit={len(posiciones)}' + ''.join(f'[sa{i}]' for i in posiciones)
        for indice, posiciones in por_input.items()
    ]
    if compuesto:
        por_input_h = {}
        for posicion, (indice, _) in enumerate(compuesto['entradas_h']):
            por_input_h.setdefault(indice, []).append(posicion)
        partes += [
            f'[{indice}:v]split={len(posiciones)}' + ''.join(f'[sh{i}]' for i in posiciones)
            for indice, posiciones in por_input_h.items()
        ]
    # Offset de cada costura, tal como se le escribe a xfade, y cuanto corre
    # xfade el tramo entrante al engancharlo en un cuadro.
    offsets = []
    desplazamientos = [0.0]
    largo = tramos[0][1] - tramos[0][0]
    for i in range(1, cantidad):
        offset = round(max(0.0, largo - solape), 3)
        offsets.append(offset)
        desplazamientos.append(cuadro_mas_cercano(offset) - offset)
        largo += (tramos[i][1] - tramos[i][0]) - solape

    medio_cuadro = 0.5 / fps_fuente if fps_fuente else 0.0
    cuarto_de_salida = 0.25 / FPS
    if recorte:
        escala = (f'{recorte},scale={ANCHO}:{ALTO}:flags=lanczos:in_range={rango}:out_range=limited,'
                  f'setsar=1,format=yuv420p')
    else:
        escala = f'scale={ANCHO}:{ALTO}:in_range={rango}:out_range=limited,format=yuv420p'
    for i, (a, b) in enumerate(tramos):
        desde_input = entradas[i][1]
        arranca, termina = a - desde_input, b - desde_input
        # La imagen, corrida el retraso, lo que la corre xfade y medio cuadro
        # del original. Un corte que cae antes del arranque del input se queda
        # en el primer cuadro, que es el mas cercano que hay.
        corrimiento = retraso + desplazamientos[i] - medio_cuadro
        arranca_v = max(0.0, arranca + corrimiento)
        termina_v = termina + corrimiento
        if compuesto:
            # La horizontal: los mismos segundos dentro de su input (que ya
            # arranca corrido el desfase), con lo que corre xfade y medio cuadro
            # de la horizontal, sin el retraso de imagen, que es de la vertical.
            desde_h = compuesto['entradas_h'][i][1]
            medio_h = 0.5 / compuesto['fps_h'] if compuesto.get('fps_h') else 0.0
            corrimiento_h = desplazamientos[i] - medio_h
            arranca_h = (a - desde_h) + corrimiento_h
            termina_h = (b - desde_h) + corrimiento_h
            cadena, _etiqueta = pantalla.cadena_compuesta(
                i, f'sv{i}', f'sh{i}', arranca_v, termina_v, arranca_h, termina_h, cuarto_de_salida, FPS, escala,
                compuesto['rango_h'], compuesto, inicio_h=a + float(compuesto['par']['desfase']), largo=b - a,
            )
            partes += cadena
        elif tapados:
            partes.append(
                f'[sv{i}]trim={arranca_v:.4f}:{termina_v:.4f},'
                f'setpts=PTS-STARTPTS+{cuarto_de_salida:.6f}/TB,fps={FPS},setpts=PTS-STARTPTS,'
                f'{escala}[vx{i}]',
            )
            partes += pantalla.cadena_tapados(f'vx{i}', f'v{i}', tapados, a, b - a, f'q{i}')
        else:
            partes.append(
                f'[sv{i}]trim={arranca_v:.4f}:{termina_v:.4f},'
                f'setpts=PTS-STARTPTS+{cuarto_de_salida:.6f}/TB,fps={FPS},setpts=PTS-STARTPTS,'
                f'{escala}[v{i}]',
            )
        partes.append(f'[sa{i}]atrim={arranca:.3f}:{termina:.3f},asetpts=PTS-STARTPTS[a{i}]')

    if cantidad == 1:
        partes.append('[v0]null[vc]')
        partes.append('[a0]anull[ac]')
    else:
        # xfade y acrossfade se encadenan de a dos. El offset de cada uno es el
        # largo de lo que ya se pego menos el solape, porque el tramo entrante
        # empieza a aparecer antes de que el saliente termine.
        vprev, aprev = 'v0', 'a0'
        for i in range(1, cantidad):
            vsig, asig = (f'vc{i}', f'ac{i}') if i < cantidad - 1 else ('vc', 'ac')
            partes.append(
                f'[{vprev}][v{i}]xfade=transition=fade:duration={solape}:'
                f'offset={offsets[i - 1]:.3f}[{vsig}]',
            )
            partes.append(f'[{aprev}][a{i}]acrossfade=d={solape}:c1=tri:c2=tri[{asig}]')
            vprev, aprev = vsig, asig
    # fontsdir deja usar una tipografia versionada en el repo sin instalarla en
    # el sistema: sin esto libass cae a otra fuente y no avisa.
    opciones = f':fontsdir={ruta_de_filtro(fontsdir, carpeta)}' if fontsdir else ''
    voz = 'vc'
    if cola:
        # Con cola, la imagen de la voz termina justo en `duracion`: el texto de
        # la cola arranca ahi en el mismo .ass, y un cuadro de mas lo mostraria
        # sobre la voz.
        partes.append(f'[vc]trim=duration={duracion:.4f}[vv]')
        voz = 'vv'
    if zooms:
        partes.append(f'[{voz}]split={len(zooms)}' + ''.join(f'[zs{i}]' for i in range(len(zooms))))
        for i, tramo in enumerate(zooms):
            corte = f'trim=start_frame={tramo["desde"]}' + (f':end_frame={tramo["hasta"]}' if tramo['hasta'] is not None else '')
            cadena = f'[zs{i}]{corte},setpts=PTS-STARTPTS'
            if tramo.get('crop'):
                cadena += f',{tramo["crop"]},scale={ANCHO}:{ALTO}:flags=lanczos'
            partes.append(cadena + f',setsar=1,format=yuv420p[zc{i}]')
        # concat leaves the frames in microseconds; the closing tail's xfade needs the 1/FPS of the rest.
        partes.append(''.join(f'[zc{i}]' for i in range(len(zooms))) + f'concat=n={len(zooms)}:v=1:a=0,settb=1/{FPS}[vz]')
        voz = 'vz'
    if saturacion != 1.0:
        partes.append(f'[{voz}]eq=saturation={saturacion:.3f}[vs]')
        voz = 'vs'
    # El texto, y encima la marca de agua y la caja del llamado. El ultimo paso
    # de la cadena es el que se llama `vt`: un clip sin marca ni caja tiene el
    # mismo filtro de siempre.
    capas = []
    if marca:
        # In the dopamine edit the watermark sits where the box goes, and leaves once the box is in.
        hasta_marca = f":enable='lt(t,{marca['hasta']:.3f})'" if marca.get('hasta') is not None else ''
        capas.append(lambda entra, sale: [
            f"[{marca['entrada']}:v]scale={marca['ancho']}:-2:flags=lanczos,format=rgba,"
            f"colorchannelmixer=aa={marca['opacidad']:.2f}[marca]",
            f"[{entra}][marca]overlay=x={marca['x']}:y={marca['y']}{hasta_marca}:format=auto,format=yuv420p[{sale}]",
        ])
    if caja:
        # El fundido y la subida duran ENTRADA en el clip terminado: aca, antes
        # del cambio de velocidad, duran eso por la velocidad.
        entrada_caja = llamados.ENTRADA * velocidad
        desde = caja['desde']
        capas.append(lambda entra, sale: [
            f"[{caja['entrada']}:v]format=rgba,fade=t=in:st={desde:.3f}:d={entrada_caja:.3f}:alpha=1[caja]",
            f"[{entra}][caja]overlay=x={caja['x']}:"
            f"y='{caja['y']}+{llamados.SUBE}*max(0,1-(t-{desde:.3f})/{entrada_caja:.3f})':"
            f"enable='gte(t,{desde:.3f})':eval=frame:format=auto,format=yuv420p[{sale}c]",
            # El PNG en bucle dura un segundo mas que la voz, y el overlay
            # estira la imagen hasta que el PNG se termina: se corta en la voz.
            # Con `shortest=1` el overlay se comia el ultimo cuadro, o dos.
            f"[{sale}c]trim=duration={duracion:.4f}[{sale}]",
        ])
    partes.append(f"[{voz}]ass='{ass}'{opciones}[{f'vt{len(capas)}' if capas else 'vt'}]")
    for posicion, capa in enumerate(capas):
        entra = f'vt{len(capas) - posicion}'
        sale = 'vt' if posicion == len(capas) - 1 else f'vt{len(capas) - posicion - 1}'
        partes += capa(entra, sale)

    # La duracion real del archivo despues de acelerar. Es la que mandan los
    # fundidos de salida: con la de antes se dispararian fuera del clip.
    final = duracion / velocidad

    ultimo_video = 'vt'
    if velocidad != 1.0:
        # El cambio de velocidad va DESPUES de quemar el texto, no antes. Asi el
        # subtitulo ya dibujado se comprime junto con la imagen y queda en
        # sincro solo, sin recalcular un tiempo del .ass. Antes del `ass`
        # habria que dividir cada tiempo del archivo por la velocidad.
        # El `fps` de vuelta a 30 evita emitir a 33 cuadros por segundo.
        partes.append(f'[vt]setpts=PTS/{velocidad},fps={FPS}[vr]')
        ultimo_video = 'vr'

    total = final
    if cola:
        # La cola dura `placa` mas el encadenado, que se pisa con el final de
        # la voz: el archivo dura la voz mas `placa`, justo. El .ass se quema
        # corrido a `duracion`, que es donde empieza su texto, y se vuelve a 0
        # para encadenar.
        largo = cola['placa'] + fundido
        partes.append(f'color=c=black:s={ANCHO}x{ALTO}:r={FPS}:d={largo:.3f},format=yuv420p[fondo]')
        partes.append(
            f"[{cola['entrada']}:v]scale={subtitular.COLA_MINIATURA_ANCHO}:-2:flags=lanczos:out_range=limited,"
            f'format=yuv420p[mini]',
        )
        partes.append(f'[fondo][mini]overlay=x=(W-w)/2:y={subtitular.COLA_MINIATURA_ARRIBA}[cola0]')
        fondo_cola = 'cola0'
        if caja:
            # La caja sigue quieta, en el mismo lugar: el encadenado cambia lo que la rodea, no a ella.
            partes.append(f"[{caja['entrada_cola']}:v]format=rgba[cajacola]")
            partes.append(f"[cola0][cajacola]overlay=x={caja['x']}:y={caja.get('y_cola', caja['y'])}:shortest=1:"
                          f"format=auto,format=yuv420p[cola1]")
            fondo_cola = 'cola1'
        partes.append(
            f"[{fondo_cola}]setpts=PTS+{duracion:.4f}/TB,ass='{ass}'{opciones},setpts=PTS-STARTPTS[cola]",
        )
        partes.append(
            f'[{ultimo_video}][cola]xfade=transition=fade:duration={fundido}:'
            f'offset={max(0.0, final - fundido):.3f}[vj]',
        )
        ultimo_video = 'vj'
        total = final + cola['placa']

    # Solo fundido de salida. Uno de entrada dejaba el cuadro 0 en negro, y ese
    # cuadro es la portada del clip, con el titulo ya visible encima.
    partes.append(
        f'[{ultimo_video}]fade=t=out:st={max(0.0, total - fundido):.3f}:d={fundido}[vout]',
    )
    # `atempo` estira el tiempo sin tocar el tono: la voz no queda de ardilla.
    # Va antes de `loudnorm` para que la normalizacion mida el programa final.
    tempo = f'atempo={velocidad},' if velocidad != 1.0 else ''
    voz_audio = 'avoz' if cola else 'aout'
    partes.append(
        f'[ac]{tempo}loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000,'
        f'afade=t=in:st=0:d=0.12,'
        f'afade=t=out:st={max(0.0, final - 0.25):.3f}:d=0.25[{voz_audio}]',
    )
    if cola:
        # La cola va en silencio, con el mismo formato que la voz para que
        # `concat` las pueda pegar.
        formato = 'aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo'
        partes.append(f'[avoz]{formato}[avoz1]')
        partes.append(f"anullsrc=r=48000:cl=stereo,atrim=duration={cola['placa']:.3f},{formato}[silencio]")
        partes.append('[avoz1][silencio]concat=n=2:v=0:a=1[aout]')
    return ';'.join(partes)


def terminar_edicion(video, trabajo, palabras, tarjetas, problema_tarjetas, tema, lu, cola, entrada, avisar, limite=None):
    """La musica y las tarjetas sobre el clip montado: el archivo final, y en `entrada` lo que se hizo.

    Cada paso que no sale deja el clip como estaba antes de ese paso y un
    aviso en la entrada del montaje: un clip sin tarjetas o sin musica sigue
    siendo un clip; uno que no sale, no. La musica va primero, sobre el clip
    tal como lo monto ffmpeg: reel.py musica verifica la sincronia contra su
    entrada, y la imagen de HyperFrames le corre esa medida (ver
    edicion.aplicar_tarjetas). Las tarjetas toman despues el sonido ya mezclado.
    """
    actual = Path(video)
    avisos = list(entrada.get('avisos') or [])
    if tema:
        avisar('mezclando la musica')
        try:
            actual = edicion.aplicar_musica(actual, tema, lu, cola, trabajo)
            entrada['musica'] = {'tema': tema, 'lu_bajo_la_voz': lu, 'aplicada': True}
        except (edicion.EdicionFallida, subprocess.TimeoutExpired) as error:
            print(f'     sin musica: {error}', file=sys.stderr)
            avisos.append(f'sin musica: {str(error)[:300]}')
            entrada['musica'] = {'tema': tema, 'lu_bajo_la_voz': lu, 'aplicada': False}
    if problema_tarjetas:
        avisos.append(f'sin tarjetas: {problema_tarjetas}')
    if tarjetas:
        avisar('dibujando las tarjetas')
        try:
            render, _detalle = edicion.aplicar_tarjetas(actual, palabras, tarjetas, trabajo, limite)
            actual = Path(render)
            entrada['tarjetas'] = {'pedidas': len(tarjetas), 'aplicadas': True}
        except (edicion.EdicionFallida, subprocess.TimeoutExpired) as error:
            print(f'     sin tarjetas: {error}', file=sys.stderr)
            avisos.append(f'sin tarjetas: {str(error)[:300]}')
            entrada['tarjetas'] = {'pedidas': len(tarjetas), 'aplicadas': False}
    if avisos:
        entrada['avisos'] = avisos
    return actual


def terminar_dopaminica(video, trabajo, palabras, plan, tema, lu, cola, entrada, avisar, limite, destino, numero):
    """La Dopaminica sobre el clip montado: el archivo final, en `destino`, y en `entrada` lo que se hizo.

    Es edicion.aplicar_dopaminica: los graficos de su plan con sus efectos de
    sonido, el sonido nivelado y la musica, que baja en cada pantalla completa.
    Un paso que no sale deja el clip como estaba antes de ese paso y un aviso,
    como en la edicion liviana. `trabajo` puede estar en otro disco
    (CLIPS_TRABAJO_DIR): el archivo final se copia al lado del clip antes del
    reemplazo, que no cruza discos.
    """
    final, hecho, avisos = edicion.aplicar_dopaminica(video, palabras, plan, trabajo, limite, tema, lu, cola, avisar)
    entrada['dopaminica'] = {**(entrada.get('dopaminica') or {}),
                             'graficos': hecho['graficos'] if plan is not None else None}
    if tema:
        entrada['musica'] = {'tema': tema, 'lu_bajo_la_voz': lu, 'aplicada': hecho['musica']}
    for aviso in avisos:
        print(f'     {aviso}', file=sys.stderr)
    if avisos:
        entrada['avisos'] = [*(entrada.get('avisos') or []), *avisos]
    final = Path(final)
    if final.resolve().parent != Path(destino).resolve():
        copia = Path(destino) / f'.montando-{numero:02d}-final.tmp'
        shutil.copyfile(final, copia)
        final = copia
    return final


def main():
    parser = argparse.ArgumentParser(description='Monta clips verticales con subtitulos y titulo.')
    parser.add_argument('--plan', required=True, help='momentos.json')
    parser.add_argument('--salida', required=True, help='Carpeta donde dejar los .mp4')
    parser.add_argument('--palabras', default=None, help='JSON de transcribir.py --palabras (default: palabras.json junto al plan)')
    parser.add_argument('--solo', type=int, default=None, help='Monta solo los primeros N momentos')
    parser.add_argument('--silencio', type=float, default=SILENCIO_MAXIMO, help=f'Hueco que se considera silencio (default: {SILENCIO_MAXIMO})')
    parser.add_argument('--deja', type=float, default=SILENCIO_QUE_QUEDA, help=f'Aire que queda en la costura (default: {SILENCIO_QUE_QUEDA})')
    parser.add_argument('--correcciones', default=None,
                        help='JSON {mal: bien} para terminos que el modelo escribe mal '
                             '(default: correcciones.json junto al plan, si existe)')
    parser.add_argument('--hueco-maximo', type=float, default=HUECO_MAXIMO,
                        help=f'Hueco que se considera cambio de escena y corta el clip (default: {HUECO_MAXIMO})')
    parser.add_argument('--titulo-segundos', type=float, default=10.0)
    parser.add_argument('--velocidad', type=float, default=None,
                        help='Multiplicador de velocidad horneado en el archivo. Pisa la del plan y la '
                             f'de cada clip (default: la del clip, despues la del plan, despues {VELOCIDAD_POR_DEFECTO})')
    parser.add_argument('--retraso-imagen', type=float, default=None,
                        help='Cuanto llega tarde la imagen respecto de la voz en la grabacion, en '
                             f'segundos, entre -{RETRASO_MAXIMO} y {RETRASO_MAXIMO} (default: 0)')
    parser.add_argument('--cta-segundos', type=float, default=None,
                        help='Cuanto dura la caja del llamado al final de la voz '
                             f'(default: {subtitular.CTA_PLACA_SEGUNDOS})')
    parser.add_argument('--placa-segundos', type=float, default=None,
                        help='Cuanto dura la cola con la miniatura, despues de la voz, en los clips que la '
                             f'llevan (default: {subtitular.PLACA_SEGUNDOS})')
    parser.add_argument('--sin-cierre', action='store_true',
                        help='Monta sin cierre: ni llamado ni miniatura. Para renders de prueba')
    parser.add_argument('--sin-edicion', action='store_true',
                        help='Monta solo la pasada de ffmpeg: sin tarjetas, sin musica y sin los graficos de la '
                             'Dopaminica (sus zooms si van). La huella lo dice. Es la base de dopaminica.py previa')
    parser.add_argument('--titulo-arriba', type=int, default=None,
                        help=f'Distancia del titulo al borde de arriba (default: {subtitular.MARGEN_ARRIBA})')
    parser.add_argument('--rehacer', action='store_true',
                        help='Rehace todos los clips aunque no hayan cambiado')
    parser.add_argument('--momento', type=int, action='append', default=None,
                        help='Monta solo estos momentos, por numero. Repetible')
    parser.add_argument('--fuente', default=subtitular.FUENTE,
                        help=f'Tipografia de titulo y subtitulo (default: {subtitular.FUENTE})')
    parser.add_argument('--cuerpo', type=int, default=78, help='Tamano del subtitulo')
    parser.add_argument('--margen-abajo', type=int, default=MARGEN_ABAJO,
                        help=f'Altura del subtitulo, desde el borde de abajo (default: {MARGEN_ABAJO})')
    parser.add_argument('--fontsdir', default=None,
                        help=f'Carpeta con tipografias no instaladas (default: la de fonts.display_file, {ASSETS})')
    parser.add_argument('--crf', type=int, default=19)
    parser.add_argument('--dry-run', action='store_true', help='Dice que haria, sin renderizar')
    parser.add_argument('--solo-palabras', action='store_true',
                        help='Como --dry-run, pero deja las palabras de cada clip en su linea de tiempo final '
                             '(.edicion/NN/palabras.json): lo que lee la edicion liviana para decidir las tarjetas')
    args = parser.parse_args()
    if args.solo_palabras:
        args.dry_run = True

    plan_ruta = Path(args.plan)
    if not plan_ruta.exists():
        print(f'No existe el plan: {plan_ruta}', file=sys.stderr)
        return 1
    plan = json.loads(plan_ruta.read_text(encoding='utf-8'))
    carpeta = plan_ruta.parent

    palabras_ruta = Path(args.palabras) if args.palabras else carpeta / 'palabras.json'
    if not palabras_ruta.exists():
        print(
            f'Falta {palabras_ruta}. Se genera con:\n'
            f'  python tools/transcribir/transcribir.py <audio> --palabras --json {palabras_ruta}',
            file=sys.stderr,
        )
        return 1
    palabras = cargar_palabras(palabras_ruta)
    if not palabras:
        print('El JSON no trae tiempos por palabra. Falta correr transcribir.py con --palabras.', file=sys.stderr)
        return 1

    video = Path(plan.get('video', ''))
    if not video.exists():
        print(f'El plan apunta a un video que no existe: {video}', file=sys.stderr)
        return 1

    todos = plan.get('momentos', [])
    momentos = todos[:args.solo] if args.solo else todos
    if not momentos:
        print('El plan no tiene momentos.', file=sys.stderr)
        return 1

    if not args.dry_run and shutil.which('ffmpeg') is None:
        print('No encontre `ffmpeg`. En Windows: winget install Gyan.FFmpeg', file=sys.stderr)
        return 1

    pista, medidas = elegir_pista(video)
    if medidas:
        detalle = ', '.join(f'a:{i} {v:.1f}dB' for i, v in enumerate(medidas))
        print(f'{len(medidas)} pistas de audio ({detalle}). Uso a:{pista}.', file=sys.stderr)
    fps_fuente = cuadros_de(video)
    if fps_fuente is None:
        print('No pude leer los cuadros por segundo del video: la imagen puede quedar hasta un '
              'cuadro corrida respecto de la voz.', file=sys.stderr)
    rango, motivo_rango = rango_de(video)
    if motivo_rango:
        print(f'Rango de color de la imagen: {rango} ({motivo_rango}).', file=sys.stderr)
    elif rango == 'limited':
        print('La imagen viene en rango limitado: se monta sin expandirla.', file=sys.stderr)
    recorte, aviso_encuadre = encuadre_de(video)
    if aviso_encuadre:
        print(aviso_encuadre, file=sys.stderr)

    correcciones_ruta = Path(args.correcciones) if args.correcciones else carpeta / 'correcciones.json'
    correcciones = {}
    if correcciones_ruta.exists():
        correcciones = json.loads(correcciones_ruta.read_text(encoding='utf-8'))
        print(f'{len(correcciones)} correccion(es) de {correcciones_ruta.name}.', file=sys.stderr)

    carpeta_fuentes = Path(args.fontsdir).resolve() if args.fontsdir else ASSETS
    if not carpeta_fuentes.is_dir():
        if args.fontsdir:
            print(f'No existe la carpeta de tipografias: {carpeta_fuentes}', file=sys.stderr)
            return 1
        # Sin assets/, libass elige otra tipografia y no lo dice. Se prefiere
        # avisarlo y seguir antes que sacar un clip que no parece nuestro sin
        # que nadie se entere de por que.
        print(
            f'No encontre {carpeta_fuentes}: el texto va a salir con otra tipografia.',
            file=sys.stderr,
        )
        carpeta_fuentes = None
    fontsdir = str(carpeta_fuentes) if carpeta_fuentes else None

    # Opciones del plan. Es el unico canal por el que el panel puede pedir algo:
    # no ejecuta este script, le manda un prompt a un agente.
    del_plan = plan.get('opciones') or {}
    velocidad_video = float(resolver('velocidad', del_plan, args.velocidad, VELOCIDAD_POR_DEFECTO))

    # El cierre de cada clip: la caja que pide comentar la palabra del llamado
    # mientras habla, salvo `llamado: false` en el momento, y la cola con la
    # miniatura del video completo solo con `miniatura: true`. --sin-cierre
    # saca los dos. El catalogo y la miniatura se piden solo si algun clip de
    # esta corrida (los incluidos, o los de --momento) los usa, y la palabra y
    # la frase de cada clip se validan antes de montar ninguno.
    video_youtube = str(del_plan.get('video_youtube') or '').strip()
    de_la_corrida = [
        (numero, momento) for numero, momento in enumerate(momentos, start=1)
        if momento.get('incluido') is not False and (not args.momento or numero in args.momento)
    ]
    cierres = {}
    miniatura = None
    if not args.sin_cierre:
        piden = [(numero, momento) for numero, momento in de_la_corrida if momento.get('llamado') is not False]
        if piden:
            try:
                catalogo = llamados.leer()
            except llamados.LlamadoInvalido as error:
                print(error, file=sys.stderr)
                return 1
            problemas = []
            for numero, momento in piden:
                try:
                    cierres[numero] = llamados.llamado_de(momento, catalogo)
                except llamados.LlamadoInvalido as error:
                    problemas.append(f'  [{numero}] "{momento.get("titulo", "")}": {error}')
            if problemas:
                print('No se monta nada: el llamado de estos clips no sirve.\n' + '\n'.join(problemas), file=sys.stderr)
                return 1
            if any(str(momento.get('cierre_texto') or '').strip() for _, momento in piden):
                print('`cierre_texto` ya no se dibuja: la caja muestra la frase del llamado. Para otra frase, '
                      '`frase` en el momento (tiene que nombrar la palabra).', file=sys.stderr)
        if any(m.get('miniatura') is True for _, m in de_la_corrida):
            miniatura, problema = miniatura_del_video(video_youtube, carpeta)
            if problema:
                print(problema, file=sys.stderr)
                return 1
        if del_plan.get('cta') is not None or any(m.get('cta') is not None for _, m in de_la_corrida):
            print('El `cta` de texto libre ya no se usa: cada clip cierra con el llamado o sin llamado '
                  '(`llamado: false` en el momento).', file=sys.stderr)
    cta_segundos = float(resolver('cta_segundos', del_plan, args.cta_segundos, subtitular.CTA_PLACA_SEGUNDOS))
    placa_segundos = float(resolver('placa_segundos', del_plan, args.placa_segundos, subtitular.PLACA_SEGUNDOS))
    # Con lo que se calculaba la huella de un clip montado con el panel de antes (ver LLAMADO_ANTERIOR).
    cta_segundos_anterior = float(resolver('cta_segundos', del_plan, args.cta_segundos, CTA_SEGUNDOS_ANTERIOR))
    if (cierres and cta_segundos <= 0) or (miniatura is not None and placa_segundos <= 0):
        print(f'`cta_segundos` ({cta_segundos}) y `placa_segundos` ({placa_segundos}) tienen que ser '
              f'mayores que cero.', file=sys.stderr)
        return 1
    titulo_arriba = int(resolver('titulo_arriba', del_plan, args.titulo_arriba, subtitular.MARGEN_ARRIBA))
    # El titulo franja (subtitular.TITULO_FRANJA): sin caja, blanco y amarillo,
    # para una fuente con la camara entre franjas negras. Sin la opcion, el
    # titulo de siempre.
    titulo_estilo = del_plan.get('titulo_estilo')
    if titulo_estilo not in (None, subtitular.TITULO_FRANJA):
        print(f'`titulo_estilo` invalido: {titulo_estilo!r}. Va "{subtitular.TITULO_FRANJA}" o nada.', file=sys.stderr)
        return 1
    retraso = float(resolver('retraso_imagen', del_plan, args.retraso_imagen, 0.0))
    if velocidad_video <= 0:
        print(f'Velocidad invalida: {velocidad_video}', file=sys.stderr)
        return 1
    if velocidad_video != 1.0:
        print(f'Velocidad {velocidad_video}x, horneada en el archivo.', file=sys.stderr)
    if abs(retraso) > RETRASO_MAXIMO:
        print(
            f'`retraso_imagen` fuera de rango: {retraso}. Va en segundos, entre -{RETRASO_MAXIMO} y '
            f'{RETRASO_MAXIMO}: 50 ms se escribe 0.05.',
            file=sys.stderr,
        )
        return 1
    if retraso:
        print(f'Imagen corrida {retraso * 1000:+.0f} ms respecto de la voz.', file=sys.stderr)

    # Lo que, si cambia, obliga a rehacer un clip y no queda a la vista en lo
    # que huella() ya recibe (tramos, palabras, velocidad, retraso y cierre de
    # cada clip). El silencio, las correcciones y la transcripcion no van: su
    # efecto esta en los tramos y en las palabras finales. Por eso una
    # transcripcion nueva rehace solo los clips cuyo texto cambio. La duracion
    # del panel tampoco: va en el cierre de cada clip, porque un clip sin
    # llamado no la usa.
    ajustes = {
        'titulo_arriba': titulo_arriba,
        'titulo_segundos': args.titulo_segundos,
        'fuente': args.fuente,
        'tipografias': fontsdir is not None,
        'cuerpo': args.cuerpo,
        'crf': args.crf,
        'pista': pista,
        'margen_abajo': args.margen_abajo,
        # El mismo plan sobre un original re-encodeado en otro rango da otra
        # imagen: el clip se rehace.
        'rango': rango,
    }
    # Solo cuando hay recorte: una fuente vertical conserva la huella de antes,
    # y con ella la aprobacion de cada clip. Un clip de una fuente horizontal
    # montado antes de que existiera el recorte (aplastado) se rehace.
    if recorte:
        ajustes['recorte'] = recorte
    # Como el recorte: solo en el plan que lo pide, para no rehacer los demas.
    if titulo_estilo:
        ajustes['titulo_estilo'] = titulo_estilo
    # Los colores de brand/brand.json que quema el montaje (el subtitulo, el
    # titulo y la caja del llamado): solo cuando no son los del tema de
    # partida, asi cambiar un color rehace los clips y la paleta de partida
    # conserva la huella de siempre.
    colores = colores_de_marca()
    if colores != colores_de_marca(partida=True):
        ajustes['colores'] = colores

    destino = Path(args.salida)
    if not args.dry_run:
        destino.mkdir(parents=True, exist_ok=True)
        # Temporales de una corrida que se mato a mitad de un render. No son
        # clips y nadie los va a terminar.
        for huerfano in destino.glob('.montando-*.tmp'):
            huerfano.unlink()

    # Lo que quedo del montaje anterior. Se lee siempre, tambien con --rehacer:
    # sirve para no rehacer lo que no cambio, y ademas es lo que conservan los
    # clips que esta corrida no toca.
    anteriores = {}
    montaje_ruta = carpeta / 'montaje.json'
    if montaje_ruta.exists():
        try:
            for clip in json.loads(montaje_ruta.read_text(encoding='utf-8')).get('clips', []):
                anteriores[clip['numero']] = clip
        except (json.JSONDecodeError, OSError, KeyError, TypeError, AttributeError):
            # Un montaje.json roto no es motivo para no montar: se rehace todo.
            anteriores = {}
    previos = {} if args.rehacer else {n: c for n, c in anteriores.items() if c.get('huella')}

    # Lo que va a quedar en montaje.json, por numero de clip. Arranca con lo
    # anterior: un clip que esta corrida no procesa (fuera de --momento o de
    # --solo) conserva su entrada. Antes se reescribia solo con lo procesado y
    # `--momento 3` borraba del registro a los otros tres, que seguian en disco.
    # Se descarta lo que ya no esta en el plan.
    montados = {n: c for n, c in anteriores.items() if isinstance(n, int) and 1 <= n <= len(todos)}

    def registrar():
        if not args.dry_run:
            guardar_montaje(montaje_ruta, video, pista, montados)

    # Los clips de esta corrida: todos, o los de --momento que el plan tiene.
    # El progreso cuenta solo esos. Con `--momento 3` sobre un plan de cuatro,
    # decia "1 de 4, 3 salteados", y los otros tres no se saltearon: no eran de
    # esta corrida.
    en_la_corrida = (
        {n for n in args.momento if 1 <= n <= len(momentos)} if args.momento
        else set(range(1, len(momentos) + 1))
    )

    def descartar(numero):
        # Un clip que esta corrida si procesa y que el plan ya no produce
        # (excluido, o con un problema que lo saltea) sale del registro, como
        # siempre: su .mp4 viejo queda en disco y se nombra como sobrante.
        montados.pop(numero, None)
        registrar()
        if numero in en_la_corrida:
            progreso.salteado()

    informe = []
    progreso = Progreso(carpeta, plan.get('slug', carpeta.name), len(en_la_corrida), activo=not args.dry_run)

    # La edicion liviana. La pantalla de la horizontal, si pantalla.py la
    # analizo; la marca de agua, que llevan todos los clips salvo `marca_agua:
    # false` (si no se puede armar, esos clips salen sin ella y lo dicen).
    datos_pantalla = pantalla.leer(carpeta)
    medidas_h = {}
    # Las medidas del video, solo si un clip lleva la Dopaminica (la caja de la camara viene en sus pixeles).
    medidas_fuente = None
    par_pantalla = (datos_pantalla or {}).get('par') or None
    panel_alto = int(par_pantalla.get('panel_alto') or PANEL_POR_DEFECTO) if par_pantalla else PANEL_POR_DEFECTO
    marca_info, marca_problema = None, None
    if any(con_marca_de_agua(m) for n, m in enumerate(momentos, start=1) if n in en_la_corrida):
        try:
            marca_info = edicion.marca_de_agua(carpeta)
        except edicion.EdicionFallida as error:
            marca_problema = str(error)
            print(f'La marca de agua no se puede armar: {error}. Los clips que la piden salen sin ella.',
                  file=sys.stderr)

    for numero, momento in enumerate(momentos, start=1):
        titulo = momento.get('titulo', f'clip {numero}')
        # Un momento marcado `incluido: false` se saltea, pero se sigue contando:
        # el numero de archivo sale de la posicion en el plan, y filtrar la lista
        # antes desalinearia el mapeo nombre->momento que usa la curacion. Sale
        # del registro aunque este fuera de --momento; en el progreso cuenta
        # como salteado solo si era de esta corrida.
        if momento.get('incluido') is False:
            print(f'[{numero}] "{titulo}": excluido desde el panel. Salteado.', file=sys.stderr)
            descartar(numero)
            continue
        if numero not in en_la_corrida:
            # Fuera de esta corrida: conserva lo que tenia en `montados`, y el
            # progreso no lo cuenta.
            continue

        # La velocidad de este clip. Se valida aca y no al principio porque
        # puede venir del propio momento.
        try:
            velocidad = float(velocidad_de(momento, args.velocidad, del_plan))
        except (TypeError, ValueError):
            velocidad = 0.0
        if velocidad <= 0:
            print(f'[{numero}] "{titulo}": velocidad invalida ({momento.get("velocidad")!r}). Salteado.',
                  file=sys.stderr)
            descartar(numero)
            continue

        # La saturacion de este clip: 1 es la del original. Un remix la sube un
        # poco para que cuente como otro video (panel, «Publicar como otro video»).
        try:
            saturacion = float(momento.get('saturacion') or 1.0)
        except (TypeError, ValueError):
            saturacion = 0.0
        if not SATURACION_MINIMA <= saturacion <= SATURACION_MAXIMA:
            print(f'[{numero}] "{titulo}": saturacion invalida ({momento.get("saturacion")!r}), va entre '
                  f'{SATURACION_MINIMA} y {SATURACION_MAXIMA}. Salteado.', file=sys.stderr)
            descartar(numero)
            continue

        progreso.escribir(actual=titulo)
        rangos, problema = rangos_de(momento)
        if problema:
            print(f'[{numero}] "{titulo}": {problema}. Salteado.', file=sys.stderr)
            descartar(numero)
            continue

        # Cada rango se ajusta y se limpia de silencios por separado: un rango
        # es un pedazo continuo del video, y lo que hay entre dos rangos no es
        # un silencio sino material que se decidio no usar.
        grupos = []
        elegidas = {}
        faltante = None
        for a, b in rangos:
            limites = ajustar_limites(palabras, a, b)
            if limites is None:
                faltante = (a, b)
                break
            desde, hasta = limites
            tramos_rango, cortado_rango, hasta = armar_tramos(
                palabras, desde, hasta, args.silencio, args.deja, args.hueco_maximo,
            )
            if not tramos_rango:
                continue
            grupos.append((tramos_rango, cortado_rango))
            # Por indice, para que dos rangos que se pisan no dupliquen una
            # palabra en la lista: si el video la muestra dos veces, el remapeo
            # ya la emite una vez por cada tramo que la contiene.
            for k in range(desde, hasta + 1):
                elegidas[k] = palabras[k]
        if faltante is not None or not grupos:
            a, b = faltante or rangos[0]
            # Pasa cuando se eligen momentos nuevos y la transcripcion fina solo
            # cubre los tramos viejos. El remedio concreto vale mas que el
            # diagnostico: sin esto uno mira el rango y no entiende que falta.
            print(
                f'[{numero}] "{titulo}": no hay palabras transcritas entre '
                f'{a:.0f}s y {b:.0f}s. Salteado.\n'
                f'     Falta transcribir ese tramo:\n'
                f'     python tools/transcribir/transcribir.py <recorte.wav> '
                f'--modelo medium --idioma es --palabras --desfase {a:.0f} '
                f'--json {palabras_ruta}',
                file=sys.stderr,
            )
            descartar(numero)
            continue

        tramos = [tramo for tramos_rango, _ in grupos for tramo in tramos_rango]
        cortes = [cortado for _, cortado in grupos if cortado is not None]
        cortado_en = cortes[0] if cortes else None
        # xfade necesita que cada tramo dure mas que el solape: si no, el offset
        # se va a negativo y ffmpeg falla con un error que no dice esto.
        solape = min(SOLAPE, min(b - a for a, b in tramos) / 2) if len(tramos) > 1 else 0.0
        for cortado in cortes:
            print(
                f'[{numero}] "{titulo}": hay un hueco de mas de {args.hueco_maximo}s en {cortado}s. '
                f'Ahi cambia la escena, asi que el clip termina antes.',
                file=sys.stderr,
            )
        nuevas, duracion = remapear_elegidas(list(elegidas.values()), tramos, solape)
        # Las correcciones del video y, encima, las de este clip (`correcciones`
        # del momento, lo que deja un rehacer con nota): un clip puede pedir
        # "Claude Code" donde el modelo escribio "clau" sin tocar los demas.
        correcciones_clip = momento.get('correcciones') if isinstance(momento.get('correcciones'), dict) else {}
        nuevas = aplicar_correcciones(nuevas, {**correcciones, **correcciones_clip})
        # Lo que ocupaban los rangos en el video original. Se suma por rango: el
        # hueco entre dos rangos no es silencio sacado sino material descartado,
        # y contarlo inflaria el numero.
        crudo = sum(tramos_rango[-1][1] - tramos_rango[0][0] for tramos_rango, _ in grupos)
        recortado = crudo - duracion
        envolvente = (min(a for a, _ in tramos), max(b for _, b in tramos))

        # El cierre de este clip. `cierres` y `miniatura` solo tienen algo si
        # algun clip de la corrida los usa y no se paso --sin-cierre.
        palabra, frase = cierres.get(numero, (None, None))
        con_llamado = palabra is not None
        con_cola = miniatura is not None and momento.get('miniatura') is True

        # El tope se mide sobre la duracion FINAL: un clip de 190s a 1.1x da
        # 172s y entra, y saltearlo por la duracion previa seria mentir. La
        # cola del cierre cuenta: es parte del archivo que se sube.
        final = duracion / velocidad + (placa_segundos if con_cola else 0.0)
        if final < DURACION_MINIMA or final > DURACION_MAXIMA:
            print(f'[{numero}] "{titulo}": {final:.1f}s queda fuera de {DURACION_MINIMA}-{DURACION_MAXIMA}s. Salteado.', file=sys.stderr)
            descartar(numero)
            continue

        # Lo que entra en la huella es lo que se ve: la palabra, la frase, la
        # caja (su version y donde va) y cuanto dura, y el contenido de la
        # miniatura y cuanto dura su cola. La caja va centrada en la pantalla
        # compartida, debajo de la franja de Instagram: con la costura medida
        # (pantalla.py), hasta la costura; sin medirla, hasta PANEL_POR_DEFECTO.
        cierre = None
        cierre_cola = {'miniatura': miniatura['huella'], 'placa_segundos': placa_segundos} if con_cola else None
        caja_arriba = None
        if con_llamado:
            alto_caja = llamados.medidas_de_caja(frase, palabra)['alto']
            caja_arriba = llamados.arriba_de_caja(alto_caja, panel_alto, titulo_arriba)
        if con_llamado or con_cola:
            cierre = {'llamado': palabra if con_llamado else None}
            if con_llamado:
                cierre['cta_segundos'] = cta_segundos
                cierre['frase'] = frase
                cierre['caja'] = {'version': llamados.VERSION_CAJA, 'arriba': caja_arriba}
            if cierre_cola:
                cierre.update(cierre_cola)

        # La edicion liviana de este clip: la pantalla de la horizontal, la
        # marca de agua, las tarjetas y la musica. Cada una entra a la huella
        # solo si el clip la lleva.
        compuesto, motivo_pantalla = pantalla.para_el_clip(datos_pantalla, numero, rangos)
        tapados_v = [] if compuesto else pantalla.tapados_para_vertical(datos_pantalla, numero, rangos)
        tapados_h = (compuesto['clip'].get('tapados') or []) if compuesto else []
        con_marca = con_marca_de_agua(momento) and marca_info is not None
        tarjetas, problema_tarjetas = edicion.tarjetas_validas(momento.get('tarjetas'))
        tema, lu_musica = edicion.musica_pedida(momento, del_plan)
        if tema is None:
            lu_musica = None
        # La Dopaminica (estilo "dopaminica" del momento, dopaminica.py): la
        # camara a cuadro lleno, los zooms, la marca y la caja debajo del
        # menton, y despues de ffmpeg los graficos de su plan en lugar de las
        # tarjetas. Un clip sin el estilo no pasa por aca.
        dopa = None
        if momento.get('estilo') == ESTILO_DOPAMINICA and dopaminica is None:
            print(f'Aviso: el clip {numero:02d} pide la Dopaminica, que no esta en esta version: '
                  'se monta con la edicion liviana.', file=sys.stderr)
        elif momento.get('estilo') == ESTILO_DOPAMINICA:
            if medidas_fuente is None:
                medidas_fuente = medidas_de_video(video)
            dopa = dopaminica.preparar(
                momento, numero, rangos, datos_pantalla, nuevas, velocidad, duracion, medidas_fuente,
                ALTO - args.margen_abajo - args.cuerpo,
                caja=({'alto': alto_caja, 'arriba': caja_arriba,
                       'desde': desde_de_caja(duracion, velocidad, cta_segundos, args.titulo_segundos)}
                      if con_llamado else None),
                marca=({'ancho': marca_info[2], 'alto': edicion.alto_de_marca(marca_info[0], marca_info[2])}
                       if con_marca else None),
                recorte_fuente=recorte, con_compuesto=compuesto is not None, con_cola=con_cola,
                sin_edicion=args.sin_edicion)
            if tarjetas or problema_tarjetas:
                dopa['avisos'].append('las tarjetas no van en la Dopamínica: los gráficos son los de su plan')
            tarjetas, problema_tarjetas = [], None
            if tema and dopa['lu'] is not None:
                lu_musica = dopa['lu']
            if dopa['marca_fuera']:
                con_marca = False
            if dopa['caja']:
                caja_arriba = dopa['caja']['arriba']
                cierre['caja']['arriba'] = caja_arriba
                if dopa['caja']['arriba_cola'] is not None:
                    cierre['caja']['arriba_cola'] = dopa['caja']['arriba_cola']
        if args.sin_edicion:
            tarjetas, problema_tarjetas, tema, lu_musica = [], None, None, None
        extra = {}
        if compuesto:
            extra['pantalla'] = {
                'horizontal': compuesto['par']['huella_horizontal'],
                'desfase': compuesto['par']['desfase'],
                'ventana': compuesto['clip']['ventana'],
                'parches': compuesto['clip'].get('parches') or [],
                'tapas': compuesto['clip'].get('tapas') or [],
            }
        if con_marca:
            extra['marca'] = {'imagen': marca_info[1], 'ancho': marca_info[2], 'opacidad': marca_info[3],
                              'panel': panel_alto}
        if tapados_v or tapados_h:
            extra['tapados'] = pantalla.firma_de(tapados_v or tapados_h)
        if tarjetas:
            extra['tarjetas'] = edicion.huella_de({'plan': edicion.PLAN_TARJETAS, 'overlays': tarjetas})
        if tema:
            extra['musica'] = {'tema': tema, 'lu': lu_musica}

        # Un clip que arranca a menos de `retraso` del principio del video no
        # tiene imagen anterior de donde tomar: se corre lo que se puede.
        retraso_clip = max(retraso, -envolvente[0])
        if retraso_clip != retraso:
            print(f'[{numero}] "{titulo}": arranca en {envolvente[0]:.2f}s, la imagen se corre '
                  f'{retraso_clip * 1000:+.0f} ms y no {retraso * 1000:+.0f}.', file=sys.stderr)

        # De que plan salio el clip, tal como estaba escrito. El panel la compara
        # con el plan de ahora para marcar un clip desactualizado. Lleva escritos
        # los valores del video que se usaron, aunque el plan no los dijera: asi
        # la comparacion no depende de cual era el default el dia del render.
        foto = {
            'momento': momento,
            'opciones': {
                **del_plan,
                'velocidad': velocidad_video,
                'cta_segundos': cta_segundos,
                'placa_segundos': placa_segundos,
            },
        }

        # Si nada de lo que produjo este clip cambio y el archivo sigue en
        # disco, no hay nada que rehacer. Es lo que permite corregir un titulo
        # sin volver a renderizar los otros.
        # La saturacion entra a la huella solo si no es la del original: asi un
        # clip sin ella conserva la huella de antes y no se vuelve a montar.
        ajustes_clip = ajustes if saturacion == 1.0 else {**ajustes, 'saturacion': saturacion}
        titulo_resaltar = (momento.get('titulo_resaltar') or None) if titulo_estilo else None
        if titulo_resaltar:
            if titulo_resaltar.upper() not in titulo.upper():
                print(f'[{numero}] "{titulo}": `titulo_resaltar` ({titulo_resaltar!r}) no esta en el titulo; '
                      f'sale entero en blanco.', file=sys.stderr)
            ajustes_clip = {**ajustes_clip, 'titulo_resaltar': titulo_resaltar}
        if extra:
            ajustes_clip = {**ajustes_clip, 'edicion': extra}
        # Como cada agregado: solo en el clip que lleva el estilo.
        if dopa:
            ajustes_clip = {**ajustes_clip, 'dopaminica': dopa['firma']}
        actual = huella(titulo, tramos, nuevas, velocidad, retraso_clip, cierre, ajustes_clip)
        # Un clip montado con el panel de antes del catalogo (NEGOCIO, sin marca
        # de agua por defecto) conserva lo que tiene quemado mientras su plan no
        # cambie: se compara tambien con la huella que le daba ese montaje. Si
        # el plan cambio, se rehace con la caja, como cualquier otro. Una
        # Dopaminica nunca se monto con ese panel.
        anterior = None
        if not llamado_explicito(momento) and dopa is None:
            extra_anterior = {clave: valor for clave, valor in extra.items() if clave != 'marca'}
            if momento.get('marca_agua') is True and 'marca' in extra:
                extra_anterior['marca'] = extra['marca']
            ajustes_anterior = ajustes if saturacion == 1.0 else {**ajustes, 'saturacion': saturacion}
            if extra_anterior:
                ajustes_anterior = {**ajustes_anterior, 'edicion': extra_anterior}
            cierre_anterior = cierre_anterior_al_catalogo(momento, args.sin_cierre, cta_segundos_anterior, par_pantalla,
                                                          panel_alto, cierre_cola)
            anterior = huella(titulo, tramos, nuevas, velocidad, retraso_clip, cierre_anterior, ajustes_anterior)
        previo = previos.get(numero)
        if (previo and previo.get('huella') in (actual, anterior) and previo.get('huella') is not None
                and (destino / previo['archivo']).exists()):
            if previo.get('huella') == actual:
                print(f'[{numero}] "{titulo}": sin cambios, ya esta montado.', file=sys.stderr)
            else:
                print(f'[{numero}] "{titulo}": sin cambios, ya esta montado; conserva el cierre que tiene quemado '
                      f'(de antes del catalogo de llamados).', file=sys.stderr)
            # La foto se refresca aunque no se renderice: el clip sigue siendo
            # lo que este plan produce, y sin esto el panel lo marcaria
            # desactualizado por un cambio que no lo toca. El numero de
            # registro tambien: no se ve en el video, y el panel puede haberlo
            # asignado despues de montar (al cargar el link del video). Una
            # corrida --sin-cierre no lo toca (ver mas abajo).
            if args.sin_cierre:
                montados[numero] = {**previo, 'origen': foto}
            else:
                sin_numero = {clave: valor for clave, valor in previo.items() if clave != 'cta_numero'}
                montados[numero] = {**sin_numero, 'origen': foto, **identidad(momento)}
            informe.append(montados[numero])
            registrar()
            progreso.hecho()
            continue

        nombre = f'{numero:02d}-{slug(titulo)}.mp4'
        print(
            f'[{numero}] "{titulo}"\n'
            f'     {envolvente[0]:.1f}s -> {envolvente[1]:.1f}s | '
            f'{f"{len(grupos)} rangos | " if len(grupos) > 1 else ""}{len(tramos)} tramo(s) | '
            f'{f"{velocidad}x | " if velocidad != 1.0 else ""}'
            f'{final:.1f}s finales (-{recortado:.1f}s de silencio) | {len(nuevas)} palabras | '
            f'{"sin cierre" if args.sin_cierre else describir_cierre(palabra, con_cola, con_marca)}\n'
            f'     {nombre}',
            file=sys.stderr,
        )
        if dopa:
            for linea in dopa['lineas'] + [f'AVISO: {aviso}' for aviso in dopa['avisos']]:
                print(f'     Dopamínica, {linea}' if not linea.startswith('AVISO') else f'     {linea}', file=sys.stderr)
        entrada_montaje = {
            'numero': numero,
            'titulo': titulo,
            'archivo': nombre,
            'inicio': round(envolvente[0], 2),
            'fin': round(envolvente[1], 2),
            'duracion': round(final, 2),
            'velocidad': velocidad,
            **({'saturacion': saturacion} if saturacion != 1.0 else {}),
            'retraso_imagen': retraso_clip,
            'silencio_sacado': round(recortado, 2),
            'cortado_por_hueco': cortado_en,
            'huella': actual,
            'tramos': [[round(a, 2), round(b, 2)] for a, b in tramos],
            # Que pide el cierre: 'llamado' (la palabra va en `llamado` y la
            # frase de la caja en `frase`) o None. Los montajes de antes del
            # 2026-11-08 dicen 'numero' o 'texto'; los del panel de antes del
            # catalogo (2026-11-08 a 2026-11-13), 'llamado' sin `frase`.
            'cierre': 'llamado' if con_llamado else None,
            'origen': foto,
        }
        if con_llamado:
            entrada_montaje['llamado'] = palabra
            entrada_montaje['frase'] = frase
        if con_cola:
            entrada_montaje['miniatura'] = True
        if recorte:
            entrada_montaje['recorte'] = recorte
        # Lo que la edicion liviana hizo con este clip, para la pantalla y los chequeos.
        entrada_montaje['pantalla'] = (
            {'modo': 'pantalla', 'motivo': compuesto['clip'].get('motivo'), 'ventana': compuesto['clip']['ventana']}
            if compuesto else {'modo': 'vertical', 'motivo': motivo_pantalla}
        )
        if correcciones_clip:
            entrada_montaje['correcciones'] = len(correcciones_clip)
        if tapados_v or tapados_h:
            # Lo que la edicion del video largo tapo, tapado igual en el clip.
            entrada_montaje['tapados'] = len(tapados_v or tapados_h)
        if con_marca_de_agua(momento):
            entrada_montaje['marca_agua'] = con_marca
            if not con_marca and not (dopa and dopa['marca_fuera']):
                entrada_montaje['avisos'] = [f'sin marca de agua: {marca_problema}']
        if dopa:
            # Lo que la Dopaminica decidio, para la pantalla y la previa: `limite` es donde terminan sus graficos.
            entrada_montaje['dopaminica'] = {**dopa['resumen'],
                                             'limite': round(duracion / velocidad - (cta_segundos if con_llamado else 0.0), 3)}
            if dopa['avisos']:
                entrada_montaje['avisos'] = [*(entrada_montaje.get('avisos') or []), *dopa['avisos']]
        # Un render de prueba (--sin-cierre) no lleva el numero de registro:
        # sin el, el panel se niega a publicarlo, aunque el
        # plan pida un cierre que el archivo no tiene.
        if not args.sin_cierre:
            entrada_montaje.update(identidad(momento))
        informe.append(entrada_montaje)
        if args.solo_palabras:
            edicion.escribir_palabras(nuevas, velocidad, edicion.trabajo_de(carpeta, numero) / 'palabras.json', final)
            continue
        if args.dry_run:
            continue

        ass = carpeta / f'{numero:02d}.ass'
        ass.write_text(
            subtitular.construir(
                nuevas,
                titulo=titulo,
                duracion=duracion,
                titulo_segundos=args.titulo_segundos * velocidad,
                fuente=args.fuente,
                cuerpo=args.cuerpo,
                margen_abajo=args.margen_abajo,
                margen_arriba=titulo_arriba,
                cierre={'cola': placa_segundos + FUNDIDO} if con_cola else None,
                titulo_estilo=titulo_estilo,
                titulo_resaltar=titulo_resaltar,
                # El titulo franja se apaga cuando entra la caja del llamado,
                # que va en la misma mitad de arriba. En segundos del .ass,
                # que son los del clip antes de acelerar.
                titulo_fin=(duracion - (cta_segundos * velocidad if con_llamado else 0.0)) if titulo_estilo else None,
            ),
            encoding='utf-8',
        )
        # Las palabras del clip en su linea de tiempo final: las anclas de las tarjetas.
        trabajo = edicion.trabajo_de(carpeta, numero)
        palabras_clip = edicion.escribir_palabras(nuevas, velocidad, trabajo / 'palabras.json', final)

        # Un input por rango, cada uno con su propio -ss: ver filtro(). Un
        # momento de un solo rango es el caso de un solo input. `-ss` y `-t` van
        # ANTES de `-i`, como opciones del input: despues de `-i` el `-t` limita
        # la SALIDA, que a velocidad menor que 1 dura mas que el tramo y se
        # cortaba antes de terminar.
        origen = tramos[0][0]
        entrada = []
        entradas = []
        for indice, (tramos_rango, _) in enumerate(grupos):
            # Con la imagen corrida hacia atras el input arranca antes, para que
            # haya de donde tomarla; hacia adelante, termina despues. Un cuadro
            # mas de margen deja lugar al cuadro anterior al corte, que puede
            # ser el mas cercano (ver filtro()). El audio se recorta igual,
            # relativo a este arranque.
            desde_rango = max(0.0, round(tramos_rango[0][0] + min(0.0, retraso_clip) - 1 / FPS, 3))
            hasta_rango = max(b for _, b in tramos_rango) + max(0.0, retraso_clip)
            entrada += [
                '-ss', f'{desde_rango:.3f}',
                '-t', f'{hasta_rango - desde_rango + 1.0:.3f}',
                '-i', str(video.resolve()),
            ]
            entradas += [(indice, desde_rango)] * len(tramos_rango)
        siguiente_input = len(grupos)
        # La pantalla de la horizontal: un input por rango, como la vertical,
        # abierto corrido el desfase entre las dos grabaciones.
        con_pantalla = None
        if compuesto:
            horizontal = Path(compuesto['par']['horizontal'])
            if horizontal not in medidas_h:
                medidas_h[horizontal] = (rango_de(horizontal)[0], cuadros_de(horizontal))
            rango_h, fps_h = medidas_h[horizontal]
            desfase = float(compuesto['par']['desfase'])
            entradas_h = []
            for indice, (tramos_rango, _) in enumerate(grupos):
                desde_rango = entradas[sum(len(g[0]) for g in grupos[:indice])][1]
                hasta_rango = max(b for _, b in tramos_rango)
                entrada += [
                    '-ss', f'{max(0.0, desde_rango + desfase):.3f}',
                    '-t', f'{hasta_rango - desde_rango + 1.0:.3f}',
                    '-i', str(horizontal.resolve()),
                ]
                entradas_h += [(siguiente_input, desde_rango)] * len(tramos_rango)
                siguiente_input += 1
            con_pantalla = {**compuesto, 'entradas_h': entradas_h, 'rango_h': rango_h, 'fps_h': fps_h}
        # La miniatura entra como un input mas, con su ruta como argumento de la
        # linea de comandos y no dentro del filtro: asi no pasa por el escapado
        # de libavfilter, que no acepta los dos puntos de una ruta de Windows.
        cola = None
        if con_cola:
            entrada += ['-i', str(miniatura['ruta'].resolve())]
            cola = {'entrada': siguiente_input, 'placa': placa_segundos}
            siguiente_input += 1
        con_marca_filtro = None
        if con_marca:
            entrada += ['-i', str(Path(marca_info[0]).resolve())]
            x_marca, y_marca = edicion.posicion_de_marca(panel_alto, marca_info[2])
            con_marca_filtro = {'entrada': siguiente_input, 'x': x_marca, 'y': y_marca, 'ancho': marca_info[2],
                                'opacidad': marca_info[3]}
            if dopa and dopa['marca']:
                con_marca_filtro.update(dopa['marca'])
            siguiente_input += 1
        # La caja del llamado: el mismo PNG dos veces, uno para la voz (con su
        # entrada) y otro quieto para la cola de la miniatura, si la hay. Entra
        # los ultimos `cta_segundos` de la voz, nunca antes de que se apague el
        # titulo, como el panel de antes.
        con_caja = None
        if con_llamado:
            png_caja, _alto, _firma = llamados.caja_para(frase, palabra, carpeta)
            desde_caja = desde_de_caja(duracion, velocidad, cta_segundos, args.titulo_segundos)
            entrada += ['-loop', '1', '-framerate', str(FPS), '-t', f'{duracion + 1.0:.3f}', '-i', str(png_caja.resolve())]
            con_caja = {'entrada': siguiente_input, 'x': llamados.CAJA_X - llamados.MARGEN,
                        'y': caja_arriba - llamados.MARGEN, 'desde': desde_caja}
            siguiente_input += 1
            if con_cola:
                entrada += ['-loop', '1', '-framerate', str(FPS), '-t', f'{placa_segundos + FUNDIDO + 1.0:.3f}',
                            '-i', str(png_caja.resolve())]
                con_caja['entrada_cola'] = siguiente_input
                siguiente_input += 1
                if dopa and dopa['caja'] and dopa['caja']['arriba_cola'] is not None:
                    con_caja['y_cola'] = dopa['caja']['arriba_cola'] - llamados.MARGEN

        # Se renderiza a un temporal y se reemplaza al final. Si el render se
        # corta a la mitad, el clip anterior sigue entero y reproducible. El
        # nombre no es de clip (`NN-...mp4`) para que ni el panel ni la cuenta
        # de sobrantes lo tomen por uno, y por eso el formato va explicito.
        salida = destino / nombre
        temporal = destino / f'.montando-{numero:02d}.tmp'
        comando = [
            'ffmpeg', '-hide_banner', '-v', 'error', '-stats', '-y',
            *entrada,
            '-filter_complex', filtro(tramos, origen, duracion, ass.name, FUNDIDO, solape, fontsdir, carpeta,
                                      velocidad, entradas, pista, retraso_clip, fps_fuente, cola, rango,
                                      recorte or (dopa['recorte'] if dopa else None),
                                      saturacion=saturacion, compuesto=con_pantalla, marca=con_marca_filtro,
                                      tapados=tapados_v, caja=con_caja, zooms=dopa['zooms'] if dopa else None),
            '-map', '[vout]', '-map', '[aout]',
            '-c:v', 'libx264', '-preset', 'medium', '-crf', str(args.crf),
            '-profile:v', 'high', '-pix_fmt', 'yuv420p',
            '-c:a', 'aac', '-b:a', '192k', '-ar', '48000',
            '-movflags', '+faststart',
            '-f', 'mp4', str(temporal.resolve()),
        ]
        try:
            # El filtro nombra el .ass sin ruta a proposito: en Windows la ruta
            # absoluta lleva dos puntos y libavfilter la parte como separador de
            # opciones. Correr parado en la carpeta evita todo ese escapado.
            resultado = correr(comando, cwd=str(carpeta))
            if resultado.returncode != 0:
                # La entrada anterior de este clip queda como estaba: describe
                # el .mp4 viejo, que no se toco.
                print(f'     ffmpeg fallo:\n{resultado.stderr[-1500:]}', file=sys.stderr)
                progreso.cerrar('fallo', f'ffmpeg fallo en "{titulo}":\n{resultado.stderr[-800:]}')
                return 1
            # La edicion liviana sobre el clip montado: las tarjetas y la
            # musica. Si una no sale, el clip se entrega sin ella y lo dice.
            # Las tarjetas terminan antes de la caja del llamado (o de la cola de la miniatura).
            limite_tarjetas = duracion / velocidad - (cta_segundos if con_llamado else 0.0)
            avisar = lambda texto: progreso.escribir(actual=f'{titulo}: {texto}')  # noqa: E731
            if dopa and not args.sin_edicion:
                # La Dopaminica: sus graficos con sonido, el nivelado y la musica, en ese orden.
                terminado = terminar_dopaminica(temporal, dopaminica.trabajo_de(carpeta, plan.get('slug', carpeta.name),
                                                                                numero),
                                                palabras_clip, dopa['plan'], tema, lu_musica,
                                                placa_segundos if con_cola else 0.0, entrada_montaje, avisar,
                                                limite_tarjetas, destino, numero)
            else:
                terminado = terminar_edicion(temporal, trabajo, palabras_clip, tarjetas, problema_tarjetas, tema,
                                             lu_musica, placa_segundos if con_cola else 0.0, entrada_montaje, avisar,
                                             limite_tarjetas)
            try:
                reemplazar(terminado, salida)
            except OSError as error:
                print(f'     no pude reemplazar {salida}: {error}', file=sys.stderr)
                progreso.cerrar('fallo', f'No se pudo reemplazar {salida.name}: {error}')
                return 1
        finally:
            if temporal.exists():
                temporal.unlink()
        montados[numero] = entrada_montaje
        registrar()
        print(f'     listo: {salida}', file=sys.stderr)
        progreso.hecho()

    registrar()
    # Clips de una corrida anterior que este plan ya no produce. Pasa cuando se
    # vuelve a elegir momentos: cambian los titulos y la numeracion, y los .mp4
    # viejos quedan. No se borran solos —son archivos que alguien puede estar
    # por subir— pero se nombran, porque si no la pantalla de curacion muestra
    # clips que no estan en el plan y nadie entiende de donde salieron.
    if not args.dry_run and not args.momento:
        esperados = {clip.get('archivo') for clip in montados.values()}
        sobrantes = sorted(
            archivo.name for archivo in destino.glob('*.mp4')
            if re.match(r'^\d{2}-.+\.mp4$', archivo.name, re.IGNORECASE) and archivo.name not in esperados
        )
        if sobrantes:
            print(
                f'\nQuedaron {len(sobrantes)} clip(s) de una corrida anterior que este plan ya no '
                f'produce. Revisarlos antes de borrarlos:',
                file=sys.stderr,
            )
            for archivo in sobrantes:
                print(f'  {destino / archivo}', file=sys.stderr)

    # Siempre se cierra, aunque no haya salido ningun clip: un progreso que
    # queda en `corriendo` para siempre es peor que uno que dice que termino
    # sin nada.
    progreso.cerrar('termino')
    if args.solo_palabras:
        print(f'\n{len(informe)} clip(s): solo las palabras de cada uno, en .edicion/NN/palabras.json.', file=sys.stderr)
    elif args.dry_run:
        print(f'\n{len(informe)} clip(s). Dry run: no se escribio nada.', file=sys.stderr)
    else:
        print(f'\n{len(montados)} clip(s) en el registro. Detalle en {montaje_ruta}', file=sys.stderr)
    return 0


if __name__ == '__main__':
    sys.exit(main())
