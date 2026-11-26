#!/usr/bin/env python3
"""
Ensambla el video que se sube a YouTube: la presentacion adelante y el cuerpo
editado detras, en UN archivo, y lo deja en EDITADOS_DIR.

Es el ultimo paso de editar-yt-low, despues de `editar.py render --verify`.
Hace todo el ensamblado de entrega en un comando:

  1. Toma el cuerpo (<slug>.mp4, el render) y comprueba que tenga los cuadros
     que da cortes.json: si no, es un render viejo. Si cortes.json declara
     parches, comprueba ademas que ese render los lleve y los haya verificado
     (parches_del_cuerpo): un parche agregado despues del render no cambia la
     cantidad de cuadros.
  2. Lleva las dos partes al mismo formato: 2560x1440 (config.RESOLUCION_ENTREGA)
     reescalado con la placa (scale_cuda, lanczos), el mismo fps y audio a
     48 kHz estereo, con cada pista de audio del largo exacto de su imagen. Si
     el fps difiere, no une: lo dice y corta.
  3. Limpia el audio del cuerpo (pasa-altos y reduccion de ruido), mide cada
     parte sola y lleva la presentacion al nivel del cuerpo, y recien entonces
     nivela todo junto con una sola ganancia: limitador y loudnorm de dos
     pasadas en modo lineal a -17 LUFS / -1,5 dBTP (ver mas abajo). Igualar
     antes es lo que hace que las dos partes terminen sonando al mismo nivel:
     una sola ganancia conserva la diferencia con la que entraron.
  4. Encodea una sola vez con NVENC (p5, CQ 17, audio AAC 256k), en la carpeta
     de trabajo. Con --subtitulos, los del cuerpo van en este mismo encode
     (ver SUBTITULOS, mas abajo).
  5. Verifica el archivo terminado: cuadros (presentacion + cuerpo), tamano y
     fps, duraciones de audio y video, sincronia del audio medida por
     correlacion, sonoridad y pico real, y, con --subtitulos, que esten en el
     cuerpo. Si algo no cierra, no copia. Muestra ademas, como dato, el nivel
     de cada parte adentro del archivo.
  6. Copia a EDITADOS_DIR como "<DD-MM> <tema> - youtube.mp4". Nunca reemplaza
     un archivo que ya este ahi ni un original.

EL AUDIO, PASO POR PASO, y por que en este orden:

  - Pasa-altos (config.FILTRO_PASA_ALTOS): atenua el golpe grave que entra por
    la mesa. Un golpe que cae sobre la voz se atenua, no se borra.
  - Reduccion de ruido (config.REDUCCION_RUIDO): RNNoise con el modelo std.rnnn,
    elegida de oido el 08/10/2026. Estos filtros atrasan el audio y no lo compensan (medido el
    08/10/2026: afftdn 25 ms, arnndn 10 ms), asi que el atraso se MIDE en cada
    corrida, por correlacion contra el audio sin limpiar, y se descuenta.
  - El nivel de cada parte: la presentacion llega de editar-yt-mid ya en -17
    LUFS y el cuerpo viene como se grabo, mas abajo. Se mide cada una sola,
    como entra a la union, y a la presentacion se le suma la diferencia para
    que entren iguales (audio_de_entrega, con lo que se midio el 13/10/2026).
  - Limitador, solo si hace falta: las grabaciones vienen entre -22 y -24 LUFS
    con picos de -0,4 a -1,5 dBFS, y subirlas a -17 con una sola ganancia pasa
    el techo de -1,5 dBTP. Va con latency=true, que compensa su propio retardo
    (medido: 0 ms), a TRUE_PEAK_MAXIMO - ganancia - config.MARGEN_LIMITADOR.
  - loudnorm de dos pasadas con linear=true: una sola ganancia para todo el
    video. Si aun asi cayera a modo dinamico, se avisa y no se entrega.

La limpieza se aplica a cada parte antes de unirlas, para poder descontar el
atraso en cada una. Por defecto va solo al cuerpo: la presentacion de
editar-yt-mid ya viene limpia (la limpio este mismo comando, con
--base-animar, antes de animarla), y limpiarla dos veces con filtros distintos
le cambia el timbre (decision de partida, 08/10/2026).
--limpiar-presentacion la limpia igual, para una presentacion que no paso por
ahi. La ganancia final se aplica siempre sobre todo junto, despues de igualar
las dos partes.

SUBTITULOS. Con --subtitulos, los subtitulos que dejo subs.py capturar en
subs/png/ se superponen al cuerpo en este mismo encode: no cuestan una
generacion de video de mas, que es lo que costaria quemarlos antes sobre el
render (CQ 15) o despues sobre la entrega (CQ 17 sobre CQ 17). Solo el cuerpo
los lleva: la presentacion de editar-yt-mid trae los suyos. Es el superpuesto
de subs.py quemar (la lista de ffconcat, fps, rgba y overlay con
eof_action=pass), que es como se quemaron los subtitulos aprobados, con una
diferencia: overlay va con format=yuv420. Con format=auto, que es lo que usaba
quemar hasta el 06/11/2026 (ahora usa yuv420), ffmpeg 9.0.1 negocia RGBA para el cuadro entero y lo lleva de YUV a RGB
y de vuelta, tenga subtitulo o no: medido el 05/11/2026 sobre el cuerpo de
"construis con IA", 47 dB de PSNR en la luma antes de encodear, y despues del
encode el cuerpo fuera de la franja quedaba a 50,5 dB del render en vez de
55,7. Con yuv420 el PNG pasa a yuva420p, lo que no tiene subtitulo sale
identico cuadro por cuadro antes de encodear (PSNR infinito), la entrega queda
a 55,7 dB del render, igual que sin subtitulos, y el subtitulo se ve igual. Con la placa,
la imagen escalada baja a memoria (hwdownload) para superponerla ahi, y las dos
partes la siguen igual, porque concat pide el mismo formato; no cuesta tiempo
(44 s con subtitulos y 48 sin ellos para los mismos 97 s). overlay_cuda se
probo el mismo dia y no se usa: sobre 8 s del cuerpo, 3 de 480 cuadros cambiaban
de subtitulo uno o dos cuadros antes o despues que con overlay (18 dB de PSNR
en la franja de esos cuadros). Sin --subtitulos el grafo es el de siempre, letra
por letra. Antes de encodear se comprueba que los subtitulos sean del corte
actual (subtitulos_del_cuerpo); despues, que esten en el cuerpo
(verificar_subtitulos).

SIN COPIA Y BASE PARA ANIMAR. Con --sin-copia hace todo lo de arriba menos el
paso 6: el archivo verificado queda en la carpeta de trabajo y EDITADOS_DIR no
se lee ni se toca. Es lo que necesita editar-yt-mid, que entrega mas adelante
el video animado y no este. --base-animar (que implica --sin-copia y pide
--sin-presentacion) suma despues un paso sin encodear: la imagen del render
(<slug>.mp4) con el audio limpio y nivelado de <slug>-youtube.mp4, copiados
tal cual, en <slug>-base-animar.mp4. Es la entrada de animar_video.py: ahorra
una generacion de video, porque la imagen del ensamblado ya es un encode mas
que la del render, y el audio es el mismo cuadro a cuadro (los dos archivos
tienen los mismos cuadros, y la sincronia del audio ya se verifico). Asi se
armo la intro animada de "construis con IA" aprobada el 03/11/2026.

Uso:
    python ensamblar.py --slug <slug> --buscar
    python ensamblar.py --slug <slug> --presentacion "<ruta>" --tema "sistema operativo IA" --subtitulos
    python ensamblar.py --slug <slug> --presentacion "<ruta>" --tema "sistema operativo IA"
    python ensamblar.py --slug <slug> --sin-presentacion --tema "sistema operativo IA"
    python ensamblar.py --slug <slug> --sin-presentacion --sin-copia
    python ensamblar.py --slug <slug> --sin-presentacion --base-animar

Nada se sube ni se publica: el archivo queda en EDITADOS_DIR y ahi termina.
"""

import argparse
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, 'reconfigure'):
        _stream.reconfigure(encoding='utf-8')

sys.path.insert(0, str(Path(__file__).resolve().parent))

import config  # noqa: E402
import editar  # noqa: E402
import parches  # noqa: E402
import pegar  # noqa: E402

FRECUENCIA = 48000
"""Hz del audio de entrega. La de las grabaciones de OBS y la que usa pegar.py."""

PROHIBIDOS = re.compile(r'[<>:"/\\|?*]')

TRAMO_RETARDO = 20.0
"""Segundos de audio con que se mide el atraso de la limpieza. Alcanza para que
la correlacion tenga un pico claro con voz; mas solo tarda mas."""

CORRELACION_MINIMA = 0.5
"""Correlacion normalizada por debajo de la cual una medicion de atraso no se
cree. Elegido el 08/10/2026, no medido como umbral: con afftdn y arnndn sobre
voz el pico es claro y un valor bajo quiere decir que el tramo elegido no tiene
voz o que el filtro cambia demasiado la senal para medirla asi."""

SUBTITULOS_MUESTRAS = 5
"""Subtitulos, repartidos por el cuerpo, cuyo cuadro del medio se compara
despues del encode. Los mismos que mira subs.py quemar (STRIP_SAMPLES)."""


class Parar(RuntimeError):
    """Un problema que corta el ensamblado con un mensaje para la persona."""


# ---------------------------------------------------------------------------
# Probar las partes
# ---------------------------------------------------------------------------

def _correr(comando):
    return subprocess.run(comando, capture_output=True, text=True,
                          encoding='utf-8', errors='replace')


def probar(ruta):
    """Lo que hace falta saber de una parte: imagen, audio y cuadros reales.

    Los cuadros se cuentan por paquetes (-count_packets), no se leen de
    nb_frames: un MKV no los declara y un mp4 puede declarar otra cosa.
    """
    salida = _correr([
        config.FFPROBE, '-v', 'error', '-count_packets',
        '-show_entries',
        'stream=codec_type,codec_name,width,height,r_frame_rate,pix_fmt,start_time,'
        'duration,nb_read_packets,sample_rate,channels',
        '-show_entries', 'format=duration', '-of', 'json', str(ruta),
    ])
    if salida.returncode != 0:
        raise Parar(f'ffprobe no pudo leer {ruta}:\n{(salida.stderr or "").strip()[-400:]}')
    datos = json.loads(salida.stdout or '{}')
    streams = datos.get('streams') or []
    video = next((s for s in streams if s.get('codec_type') == 'video'), None)
    audio = next((s for s in streams if s.get('codec_type') == 'audio'), None)
    if video is None:
        raise Parar(f'{ruta} no tiene pista de video.')
    if audio is None:
        raise Parar(f'{ruta} no tiene pista de audio: la entrega necesita sonido en las dos partes.')
    num, den = (int(x) for x in video['r_frame_rate'].split('/'))
    return {
        'ruta': Path(ruta),
        'ancho': int(video['width']),
        'alto': int(video['height']),
        'fps_num': num,
        'fps_den': den,
        'cuadros': int(video['nb_read_packets']),
        'inicio_video': float(video.get('start_time') or 0.0),
        'inicio_audio': float(audio.get('start_time') or 0.0),
        'duracion_video': float(video.get('duration') or 0.0),
        'duracion_audio': float(audio.get('duration') or 0.0),
        'canales': int(audio.get('channels') or 2),
        'frecuencia': int(audio.get('sample_rate') or FRECUENCIA),
    }


def _tramos_resueltos(carpeta):
    """(archivos de trabajo.json, cortes.json, {indice: tramos resueltos en segundos})."""
    trabajo = json.loads((carpeta / 'trabajo.json').read_text(encoding='utf-8'))
    cortes = json.loads((carpeta / 'cortes.json').read_text(encoding='utf-8'))
    archivos = trabajo.get('archivos') or []
    if 'tramos_por_archivo' in cortes:
        por_archivo = {int(k): v for k, v in cortes['tramos_por_archivo'].items()}
    elif cortes.get('tramos') and len(archivos) == 1:
        por_archivo = {0: cortes['tramos']}
    else:
        raise Parar(
            f'{carpeta / "cortes.json"} no tiene los tramos resueltos. Correr '
            'editar.py build y render antes de ensamblar.',
        )
    return archivos, cortes, por_archivo


def _cuantizados(archivo, tramos):
    """Los tramos de un archivo en cuadros de su grilla, con editar.cuantizar, como el render."""
    info = archivo['info']
    frecuencia = int((archivo.get('audio') or {}).get('frecuencia') or FRECUENCIA)
    return editar.cuantizar([(float(a), float(b)) for a, b in tramos], info['fps_num'], info['fps_den'], frecuencia)


def cuadros_segun_cortes(carpeta):
    """Los cuadros que tiene que tener el cuerpo segun cortes.json.

    Misma cuenta que hace el render: cada tramo resuelto, cuantizado a la grilla
    de su archivo con editar.cuantizar.
    """
    archivos, _, por_archivo = _tramos_resueltos(carpeta)
    total = 0
    for indice, tramos in por_archivo.items():
        segmentos = _cuantizados(archivos[indice], tramos)
        total += sum(fin - inicio for inicio, fin, _, _ in segmentos)
    return total, [Path(a['ruta']) for a in archivos]


def tramos_del_corte(carpeta):
    """Los tramos del cuerpo en el orden de la linea de tiempo: [(indice, desde, hasta)].

    En segundos del original, ya llevados a la grilla de cuadros de su archivo
    (cuadro * den / num), que es como los escribe subs.py palabras. El orden es
    "orden" de cortes.json, o el de los archivos.
    """
    archivos, cortes, por_archivo = _tramos_resueltos(carpeta)
    orden = cortes.get('orden') if isinstance(cortes.get('orden'), list) else sorted(por_archivo)
    salida = []
    for indice in orden:
        info = archivos[indice]['info']
        for inicio, fin, _, _ in _cuantizados(archivos[indice], por_archivo.get(indice) or []):
            salida.append((indice, inicio * info['fps_den'] / info['fps_num'], fin * info['fps_den'] / info['fps_num']))
    return salida


def _huella(ruta):
    """sha1 de un archivo, o None si no existe. La misma cuenta que subs.py capturar deja en meta.json."""
    return hashlib.sha1(ruta.read_bytes()).hexdigest() if ruta.exists() else None


def subtitulos_del_cuerpo(carpeta, cuerpo, ancho, alto):
    """Los subtitulos que dejo subs.py para el cuerpo, comprobados contra el corte actual.

    Se quema solo lo que corresponde al cuerpo que se entrega, y se comprueba
    en tres pasos, antes de encodear:

      - la captura es para el tamano de entrega: la franja se superpone despues
        de llevar el cuerpo a 2560x1440, asi que un cuerpo de 1080p pide
        capturar con --ancho 2560;
      - la captura es de las palabras de hoy: meta.json guarda la huella de
        palabras.json y de palabras-corregidas.json, y volver a correr palabras
        o alinear sin volver a capturar deja una lista vieja;
      - las palabras son del corte de hoy: palabras.json guarda cada tramo que
        transcribio, y tienen que ser los de cortes.json, cuadro por cuadro. Un
        tramo cambiado despues de transcribir correria cada subtitulo que viene
        detras.

    Devuelve {pngs, lista, y, cues, formato}.
    """
    subs = carpeta / 'subs'
    pngs = subs / 'png'
    rutas = {nombre: pngs / nombre for nombre in ('meta.json', 'lista.txt', 'cues.json')}
    faltan = [nombre for nombre, ruta in rutas.items() if not ruta.exists()]
    if faltan:
        raise Parar(
            f'--subtitulos: faltan {", ".join(faltan)} en {pngs}. Correr antes subs.py palabras, alinear y '
            f'capturar --slug {carpeta.name}, o entregar sin subtitulos (sin --subtitulos) si la persona lo pidio.',
        )
    meta = json.loads(rutas['meta.json'].read_text(encoding='utf-8'))
    if (meta.get('ancho'), meta.get('alto')) != (ancho, alto):
        raise Parar(
            f'Los subtitulos se capturaron para {meta.get("ancho")}x{meta.get("alto")} y el video se entrega en '
            f'{ancho}x{alto}: volver a correr subs.py capturar --slug {carpeta.name} --ancho {ancho}.',
        )
    if 'palabras_sha1' not in meta:
        raise Parar('Los subtitulos se capturaron con una version de subs.py que no deja la huella de las palabras: '
                    f'volver a correr subs.py capturar --slug {carpeta.name}.')
    if (_huella(subs / 'palabras.json') != meta['palabras_sha1']
            or _huella(subs / 'palabras-corregidas.json') != meta.get('corregidas_sha1')):
        raise Parar('Las palabras cambiaron despues de capturar los subtitulos (se volvio a correr palabras o '
                    f'alinear): volver a correr subs.py capturar --slug {carpeta.name}.')
    palabras = json.loads((subs / 'palabras.json').read_text(encoding='utf-8'))
    if 'corte' not in (palabras.get('fuente') or {}):
        raise Parar('subs/palabras.json se hizo sobre un video entero (--video), no sobre el corte: los tiempos no '
                    f'son los del cuerpo. Correr subs.py palabras --slug {carpeta.name}, sin --video.')
    esperados = tramos_del_corte(carpeta)
    transcriptos = [(int(t['archivo']), float(t['desde_original']), float(t['hasta_original']))
                    for t in palabras.get('tramos') or []]
    distintos = len(esperados) != len(transcriptos) or any(
        a[0] != b[0] or abs(a[1] - b[1]) > 1e-6 or abs(a[2] - b[2]) > 1e-6 for a, b in zip(esperados, transcriptos)
    )
    if distintos:
        raise Parar(
            f'subs/palabras.json transcribio {len(transcriptos)} tramos y cortes.json hoy da {len(esperados)}, o '
            'alguno cambio de borde: los subtitulos no son de este corte. Volver a correr subs.py palabras, '
            'alinear y capturar.',
        )
    cues = json.loads(rutas['cues.json'].read_text(encoding='utf-8'))
    duracion = cuerpo['cuadros'] * cuerpo['fps_den'] / cuerpo['fps_num']
    fuera = [cue for cue in cues if float(cue['a']) >= duracion]
    if fuera:
        raise Parar(f'{len(fuera)} subtitulos empiezan despues del final del cuerpo ({duracion:.2f} s): '
                    'no son de este render.')
    return {'pngs': pngs, 'lista': rutas['lista.txt'], 'y': int(meta['y']), 'cues': cues,
            'formato': meta.get('formato')}


def parches_del_cuerpo(carpeta, cuerpo_ruta):
    """Los parches que lleva el cuerpo, o Parar si no son los de cortes.json.

    La cuenta de cuadros no alcanza para esto: declarar un parche, o cambiarle
    la zona, deja el cuerpo con los mismos cuadros. Lo que dice que parches
    lleva un cuerpo es el registro que escribe render cuando su verificacion
    pasa (parches-aplicados.json), atado al archivo por tamano y fecha.

    Se compara la huella de lo que cortes.json declara hoy contra la del
    registro, y cualquier diferencia corta, en los dos sentidos: un parche
    declarado que el cuerpo no tiene es un dato a la vista, y un parche que el
    cuerpo tiene y ya nadie declara es un video que no corresponde a la
    decision escrita. Sin parches declarados y sin registro no hay nada que
    comprobar y devuelve una lista vacia, que es el caso de siempre.

    Devuelve (parches del registro, fps del cuerpo como (num, den)).
    """
    trabajo = json.loads((carpeta / 'trabajo.json').read_text(encoding='utf-8'))
    _, por_archivo, _ = editar.leer_cortes(carpeta, len(trabajo.get('archivos') or []))
    declarados = parches.huella(editar.parches_declarados(trabajo, por_archivo))
    registro = parches.registro_vigente(carpeta, cuerpo_ruta)
    if registro is None:
        if not declarados:
            return [], None
        raise Parar(
            f'cortes.json declara {len(declarados)} parche(s) y {cuerpo_ruta.name} no tiene el '
            'registro de un render verificado con ellos: se renderizo antes de declararlos, o la '
            'verificacion no paso, o el archivo se cambio despues. Entregarlo asi dejaria el dato '
            f'a la vista. Correr editar.py render --slug {carpeta.name} --verify.',
        )
    if registro.get('huella') != declarados:
        aplicados = len(registro.get('huella') or [])
        diferencia = (
            f'se renderizo con {aplicados} parche(s) y cortes.json hoy declara {len(declarados)}'
            if aplicados != len(declarados)
            else 'se renderizo con otros parches que los de cortes.json: cambio una zona, un '
                 'rango o un tipo despues del render'
        )
        raise Parar(
            f'{cuerpo_ruta.name} {diferencia}. El cuerpo no corresponde a la decision escrita. '
            'Volver a correr editar.py build y render --verify.',
        )
    return registro.get('parches') or [], tuple(registro.get('fps') or ())


# ---------------------------------------------------------------------------
# La presentacion y el nombre
# ---------------------------------------------------------------------------

def fecha_del_slug(slug):
    """'2026-10-07-soia-video' -> '07-10', como nombra OBS sus grabaciones."""
    hallazgo = re.match(r'^(\d{4})-(\d{2})-(\d{2})-', slug)
    if not hallazgo:
        raise Parar(f'El slug tiene que empezar con la fecha (AAAA-MM-DD-<tema>), y es "{slug}".')
    return f'{hallazgo.group(3)}-{hallazgo.group(2)}'


PATRON_PRESENTACION = re.compile(r'^(\d{2}-\d{2}) presentacion .+ - (editado|animado)[^\\/]*\.mp4$',
                                 re.IGNORECASE)
"""Como se llama una presentacion entregada en EDITADOS_DIR.

editar-yt-mid entrega la presentacion como "<DD-MM> presentacion <tema> -
animado.mp4". Las anteriores, de la capacidad que editaba la presentacion antes
de editar-yt-mid, se llaman "- editado.mp4" y siguen valiendo. Las dos a veces
llevan algo mas antes de la extension ("- editado (2K).mp4", el 08/10/2026). Lo
usa tambien quien entrega una presentacion (subs.py quemar --entregar), para
que --buscar la encuentre."""


def presentaciones_candidatas(slug):
    """Las presentaciones de EDITADOS_DIR, la mas probable primero.

    Las que siguen PATRON_PRESENTACION. Primero van las de la misma fecha que el
    slug y, entre ellas y entre las demas, la mas reciente: si una presentacion
    se volvio a entregar animada, la animada es la mas nueva.
    """
    carpeta = config.carpeta_editados()
    fecha = fecha_del_slug(slug)
    encontradas = []
    for archivo in carpeta.iterdir():
        hallazgo = PATRON_PRESENTACION.match(archivo.name)
        if archivo.is_file() and hallazgo:
            encontradas.append((hallazgo.group(1) == fecha, archivo.stat().st_mtime, archivo))
    encontradas.sort(key=lambda x: (not x[0], -x[1]))
    return [(misma, archivo) for misma, _, archivo in encontradas]


def nombre_final(slug, tema, nombre):
    """'<DD-MM> <tema> - youtube.mp4', o el nombre que se pida con --nombre."""
    if nombre:
        nombre = nombre.strip()
        if not nombre.lower().endswith('.mp4') or PROHIBIDOS.search(nombre):
            raise Parar(f'--nombre tiene que terminar en .mp4 y no llevar < > : " / \\ | ? *: "{nombre}".')
        return nombre
    if not tema:
        tema = re.sub(r'^\d{4}-\d{2}-\d{2}-', '', slug).replace('-', ' ')
    tema = ' '.join(tema.split())
    if not tema or PROHIBIDOS.search(tema):
        raise Parar(f'El tema "{tema}" no sirve para un nombre de archivo (sin < > : " / \\ | ? *).')
    return f'{fecha_del_slug(slug)} {tema} - youtube.mp4'


# ---------------------------------------------------------------------------
# Audio
# ---------------------------------------------------------------------------

def cadena_de_limpieza():
    """Pasa-altos y reduccion de ruido de config.py, como un tramo de filtergraph.

    Si el filtro de reduccion lleva {modelo}, se reemplaza por MODELO_RUIDO
    escrito como lo entiende un filtergraph en Windows: entre comillas simples y
    con los dos puntos de la unidad escapados ('C\\:/ruta/modelo.rnnn').
    """
    partes = [config.FILTRO_PASA_ALTOS.strip()] if config.FILTRO_PASA_ALTOS.strip() else []
    reduccion = config.REDUCCION_RUIDO.strip()
    if reduccion:
        if '{modelo}' in reduccion:
            modelo = Path(config.MODELO_RUIDO) if config.MODELO_RUIDO else None
            if modelo is None or not modelo.is_file():
                raise Parar(
                    f'REDUCCION_RUIDO ({reduccion}) usa un modelo y MODELO_RUIDO '
                    f'({config.MODELO_RUIDO or "vacio"}) no apunta a un archivo. Ver config.py.',
                )
            escrito = str(modelo.resolve()).replace('\\', '/').replace(':', '\\:')
            reduccion = reduccion.replace('{modelo}', f"'{escrito}'")
        partes.append(reduccion)
    return ','.join(partes)


def _pcm_mono(ruta, inicio, duracion, cadena):
    """Un tramo del audio como muestras float32 mono, con `cadena` aplicada."""
    import numpy as np

    filtro = f'aresample={FRECUENCIA},aformat=sample_fmts=fltp:channel_layouts=stereo'
    if cadena:
        filtro += f',{cadena}'
    filtro += ',aformat=channel_layouts=mono'
    resultado = subprocess.run([
        config.FFMPEG, '-v', 'error', '-ss', f'{inicio:.3f}', '-t', f'{duracion:.3f}',
        '-i', str(ruta), '-map', '0:a:0', '-af', filtro, '-f', 'f32le', '-',
    ], capture_output=True)
    if resultado.returncode != 0:
        detalle = resultado.stderr.decode('utf-8', 'replace').strip()[-500:]
        raise Parar(f'ffmpeg no pudo leer el audio de {ruta} para medir el atraso:\n{detalle}')
    return np.frombuffer(resultado.stdout, dtype=np.float32)


def desfase_por_correlacion(referencia, otra, maximo):
    """Cuantas muestras va atrasada `otra` respecto de `referencia`, y con que confianza.

    Correlacion cruzada por FFT, buscando en +-`maximo` muestras. Devuelve
    (atraso, correlacion normalizada en ese atraso).
    """
    import numpy as np

    largo = min(len(referencia), len(otra))
    a = referencia[:largo].astype(np.float64)
    b = otra[:largo].astype(np.float64)
    n = 1 << (2 * largo - 1).bit_length()
    cruzada = np.fft.irfft(np.fft.rfft(b, n) * np.conj(np.fft.rfft(a, n)), n)
    ventana = np.concatenate([cruzada[-maximo:], cruzada[:maximo + 1]])
    atraso = int(np.argmax(ventana)) - maximo
    energia = math.sqrt(float(np.dot(a, a)) * float(np.dot(b, b))) or 1.0
    return atraso, float(ventana[atraso + maximo]) / energia


def medir_atraso(cuerpo, duracion, cadena):
    """Cuantas muestras atrasa la limpieza el audio. 0 si no hay limpieza.

    Se mide sobre TRAMO_RETARDO segundos del cuerpo, desde un cuarto de su
    duracion (ya editado, ahi hay voz), comparando el audio con y sin la
    limpieza. El atraso es del filtro, no del material: alcanza con medirlo una
    vez por corrida y vale para las dos partes.
    """
    if not cadena:
        return 0, None
    largo = min(TRAMO_RETARDO, duracion)
    inicio = max(0.0, min(duracion * 0.25, duracion - largo))
    crudo = _pcm_mono(cuerpo, inicio, largo, '')
    limpio = _pcm_mono(cuerpo, inicio, largo, cadena)
    atraso, confianza = desfase_por_correlacion(crudo, limpio, FRECUENCIA // 2)
    if confianza < CORRELACION_MINIMA:
        raise Parar(
            f'No pude medir con confianza cuanto atrasa la limpieza ({cadena}): la '
            f'correlacion dio {confianza:.2f} (minimo {CORRELACION_MINIMA}). Sin esa medida el '
            'audio podria quedar corrido; revisar el filtro de config.py.',
        )
    if atraso < 0:
        # El pasa-altos solo da -1 muestra (medido el 08/10/2026): es el
        # corrimiento de fase de un filtro IIR, no un adelanto. Hasta un
        # milisegundo se toma como cero; mas que eso no lo hace ningun filtro.
        if atraso >= -(FRECUENCIA // 1000):
            return 0, confianza
        raise Parar(
            f'La limpieza ({cadena}) adelanta el audio {-atraso} muestras, que no tiene sentido '
            'para un filtro. Revisar el filtro de config.py.',
        )
    return atraso, confianza


def desfase_contra(referencia, otro, duracion):
    """(desfase en ms, correlacion) del sonido de `otro` contra el de `referencia`.

    La misma medicion que medir_atraso, sobre TRAMO_RETARDO segundos desde un
    cuarto de la duracion, entre dos archivos: el render de los graficos contra
    el clip sobre el que se dibujo (reel.py terminar) o el sonido nivelado
    contra el compuesto (dopaminica.py terminar). Quien llama decide con
    CORRELACION_MINIMA y su tolerancia. Estaba copiada en las dos herramientas
    y se unio el 06/11/2026 (un solo motor por tarea).
    """
    largo = min(TRAMO_RETARDO, duracion)
    inicio = max(0.0, min(duracion * 0.25, duracion - largo))
    uno = _pcm_mono(referencia, inicio, largo, '')
    dos = _pcm_mono(otro, inicio, largo, '')
    muestras, confianza = desfase_por_correlacion(uno, dos, FRECUENCIA // 2)
    return muestras * 1000 / FRECUENCIA, confianza


def muestras_de(cuadros, num, den):
    """Las muestras de audio que corresponden a `cuadros` cuadros a num/den fps."""
    return int(round(cuadros * den * FRECUENCIA / num))


def audio_de_parte(indice, muestras, cadena, atraso, ganancia=0.0):
    """El audio de una parte: 48 kHz estereo, limpio, sin atraso y del largo exacto.

    El largo exacto (`muestras`, el de su imagen) es lo que hace que la union
    no corra nada: un render deja el audio unos milisegundos mas corto o mas
    largo que la imagen (la presentacion del 07/10/2026: 6,7 ms), y concat
    arrastraria esa diferencia a todo lo que viene despues. El atraso de la
    limpieza se descuenta sacando sus primeras muestras; el final se completa
    con silencio.

    `ganancia`, en dB, es lo que se le suma a esta parte para que entre a la
    union al nivel de la otra (ver audio_de_entrega). En cero el filtro es el
    de siempre, letra por letra.
    """
    filtro = f'[{indice}:a]aresample={FRECUENCIA},aformat=sample_fmts=fltp:channel_layouts=stereo'
    if cadena:
        filtro += f',{cadena}'
    if atraso:
        filtro += f',atrim=start_sample={atraso},asetpts=N/SR/TB'
    if ganancia:
        filtro += f',volume={ganancia:.2f}dB'
    filtro += f',apad=whole_len={muestras},atrim=end_sample={muestras},asetpts=N/SR/TB[a{indice}]'
    return filtro


def leer_json_loudnorm(texto, clave):
    """El ultimo bloque JSON que loudnorm imprimio y que trae `clave`."""
    bloques = re.findall(r'\{[^{}]*"' + re.escape(clave) + r'"[^{}]*\}', texto or '')
    return json.loads(bloques[-1]) if bloques else None


def medir_nivel(partes, audios, limitador):
    """Primera pasada de loudnorm sobre el audio unido, tal como va a entrar."""
    grafo = ';'.join(audios) + ';' + ''.join(f'[a{i}]' for i in range(len(partes)))
    grafo += f'concat=n={len(partes)}:v=0:a=1'
    if limitador:
        grafo += f',{limitador}'
    grafo += (
        f',loudnorm=I={config.LUFS_OBJETIVO}:TP={config.TRUE_PEAK_MAXIMO}:'
        f'LRA={config.RANGO_DINAMICO}:print_format=json[medido]'
    )
    comando = [config.FFMPEG, '-hide_banner', '-nostats']
    for parte in partes:
        comando += ['-i', str(parte['ruta'])]
    comando += ['-filter_complex', grafo, '-map', '[medido]', '-f', 'null', '-']
    resultado = _correr(comando)
    medido = leer_json_loudnorm(resultado.stderr, 'input_i')
    if resultado.returncode != 0 or medido is None:
        raise Parar(f'loudnorm no devolvio la medicion:\n{(resultado.stderr or "")[-800:]}')
    claves = ('input_i', 'input_tp', 'input_lra', 'input_thresh', 'target_offset')
    if any(pegar._numero(medido.get(clave)) is None for clave in claves):
        raise Parar('El audio unido no tiene nivel medible (loudnorm devolvio -inf).')
    return medido


def filtro_limitador(medido):
    """El limitador que hace entrar la ganancia lineal bajo el techo, o '' si no hace falta."""
    ganancia = config.LUFS_OBJETIVO - float(medido['input_i'])
    if float(medido['input_tp']) + ganancia <= config.TRUE_PEAK_MAXIMO:
        return '', ganancia, None
    techo_db = config.TRUE_PEAK_MAXIMO - ganancia - config.MARGEN_LIMITADOR
    techo = 10 ** (techo_db / 20)
    if techo < 0.0625:
        raise Parar(
            f'Para llegar a {config.LUFS_OBJETIVO} LUFS el limitador tendria que bajar los picos a '
            f'{techo_db:.1f} dBFS, debajo de lo que acepta alimiter (-24 dB). El audio esta '
            'demasiado bajo o demasiado picudo para nivelarlo con una sola ganancia.',
        )
    filtro = (
        f'alimiter=limit={techo:.5f}:attack={config.LIMITADOR_ATAQUE_MS:g}:'
        f'release={config.LIMITADOR_LIBERACION_MS:g}:level=false:latency=true'
    )
    return filtro, ganancia, techo_db


def nivel_de_parte(parte, muestras, cadena, atraso):
    """La sonoridad integrada de una parte sola, tal como va a entrar a la union.

    Es la misma medicion que despues se hace sobre todo junto (medir_nivel),
    con una sola parte: asi los dos numeros que se comparan salen del mismo
    instrumento y de la misma cadena que va al encode. Una parte sin nivel
    medible corta con su nombre.
    """
    try:
        medido = medir_nivel([parte], [audio_de_parte(0, muestras, cadena, atraso)], '')
    except Parar as problema:
        raise Parar(f'No pude medir el nivel de esta parte ({parte["nombre"]}): {problema}') from problema
    return float(medido['input_i'])


def nivelar_archivo(video, destino):
    """El sonido de `video` nivelado a config.LUFS_OBJETIVO, la imagen copiada. Devuelve (I, TP) medidos antes.

    Es la nivelacion de la entrega (medir_nivel, filtro_limitador y loudnorm de
    dos pasadas en modo lineal) sobre un archivo solo y sin limpiar. La usan
    reel.py terminar, a -14 porque reel.py fija EDITAR_LUFS antes de cargar el
    motor, y dopaminica.py terminar, a -17: los dos nivelan de nuevo despues de
    componer los graficos o de mezclar la musica, que mueven el nivel. Estaba
    copiada en las dos herramientas; se unio el 06/11/2026 (un solo motor
    por tarea) y las dos dan el mismo archivo que antes, byte por byte. El audio
    se completa hasta el largo exacto de la imagen: un render de HyperFrames
    puede traer un cuadro de mas (ver reel.py terminar).
    """
    lufs = config.LUFS_OBJETIVO
    parte = dict(probar(video), nombre='nivelado')
    muestras = muestras_de(parte['cuadros'], parte['fps_num'], parte['fps_den'])
    audios = [audio_de_parte(0, muestras, '', 0)]
    medido = medir_nivel([parte], audios, '')
    antes = (float(medido['input_i']), float(medido['input_tp']))
    limitador, _ganancia, techo = filtro_limitador(medido)
    if limitador:
        print(f'  el pico pasaria el techo: limitador a {techo:.2f} dBFS antes de nivelar')
        medido = medir_nivel([parte], audios, limitador)
    if not pegar.lineal_posible(lufs, medido):
        raise Parar('Aun con el limitador, la ganancia lineal pasaria el techo de pico: no se nivela sin revisarlo.')
    grafo = (audios[0] + ';[a0]' + (f'{limitador},' if limitador else '') + pegar.filtro_loudnorm(lufs, medido)
             + f',aresample={FRECUENCIA},apad=whole_len={muestras},atrim=end_sample={muestras},asetpts=N/SR/TB[aout]')
    resultado = _correr([
        config.FFMPEG, '-v', 'error', '-y', '-i', str(video), '-filter_complex', grafo,
        '-map', '0:v', '-map', '[aout]', '-c:v', 'copy', '-c:a', 'aac', '-b:a', config.BITRATE_AUDIO_PEGAR,
        '-ar', str(FRECUENCIA), '-ac', '2', '-movflags', '+faststart', str(destino),
    ])
    if resultado.returncode != 0:
        raise Parar(f'ffmpeg no pudo nivelar {Path(video).name}:\n{(resultado.stderr or "")[-1200:]}')
    return antes


def audio_de_entrega(partes, cuerpo, num, den, limpiar_presentacion=False):
    """Todo el audio de la entrega: (audios, nivel). Mide, e imprime lo que mide.

    `audios` son las lineas de filtergraph que dejan el audio de cada parte en
    [a0], [a1], ...; `nivel` es la linea que toma lo unido en [aunido] y deja
    en [aout] el audio terminado. Entre las dos va el concat, que arma quien
    llama porque ahi se junta con la imagen.

    LAS DOS PARTES ENTRAN AL MISMO NIVEL, y por que hace falta. La nivelacion
    es una sola ganancia para todo el video (loudnorm lineal): conserva la
    diferencia de nivel que haya entre las partes. La presentacion sale de
    editar-yt-mid ya en -17 LUFS y el cuerpo viene como se grabo, varios dB mas
    abajo. Medido el 13/10/2026 con la presentacion y el cuerpo del
    12/10/2026, sin encodear video: entraban en -17,0 y -24,0 LUFS, la
    ganancia unica fue de +6,0 dB y el archivo salio con la presentacion en
    -12,1 LUFS y el cuerpo en -18,1, seis LU de diferencia adentro del mismo
    video. Por eso se mide cada parte sola, como entra (el cuerpo ya limpio), y
    a la presentacion se le suma la diferencia antes de unirlas. Despues sigue
    todo igual: una medicion sobre lo unido, el limitador si hace falta y la
    ganancia unica. Sobre el mismo material, igualando: -16,8 y -17,0 LUFS.

    Igualar no es lo que arregla el pico real, que ese dia tambien fallo (-0,8
    dBTP contra un techo de -1,5): con las partes ya igualadas seguia fallando
    (-1,0). Eso venia del golpe que la limpieza dejaba en los ultimos 20 ms del
    cuerpo (config.REDUCCION_RUIDO); la medicion esta en
    config.MARGEN_LIMITADOR.

    Con las dos partes ya al mismo nivel la diferencia es cero y no se agrega
    ningun filtro. Sin presentacion no hay nada que igualar.
    """
    cadena = cadena_de_limpieza()
    atraso, confianza = medir_atraso(cuerpo['ruta'], cuerpo['duracion_video'], cadena)
    print(f'limpieza: {cadena or "(ninguna)"}'
          + (f'; atrasa {atraso} muestras ({atraso * 1000 / FRECUENCIA:.1f} ms, correlacion '
             f'{confianza:.2f}), se descuentan' if cadena else ''))
    entradas = []
    for parte in partes:
        limpiar = cadena and (parte['nombre'] != 'presentacion' or limpiar_presentacion)
        entradas.append((
            muestras_de(parte['cuadros'], num, den),
            cadena if limpiar else '', atraso if limpiar else 0,
        ))

    igualar = 0.0
    if len(partes) > 1:
        if not limpiar_presentacion:
            print('presentacion: viene limpia de editar-yt-mid, no se vuelve a limpiar.')
        niveles = [nivel_de_parte(parte, *entrada) for parte, entrada in zip(partes, entradas)]
        igualar = round(niveles[-1] - niveles[0], 2)
        print(f'nivel de cada parte, como entra: presentacion {niveles[0]:.2f} LUFS, cuerpo '
              f'{niveles[-1]:.2f} LUFS' + (' (ya limpio)' if cadena else ''))
        if igualar:
            print(f'presentacion: se {"baja" if igualar < 0 else "sube"} {abs(igualar):.2f} dB '
                  'para que las dos partes entren al mismo nivel.')
        else:
            print('presentacion: ya entra al nivel del cuerpo, no se toca.')
    audios = [
        audio_de_parte(indice, *entrada, ganancia=igualar if indice == 0 else 0.0)
        for indice, entrada in enumerate(entradas)
    ]

    medido = medir_nivel(partes, audios, '')
    limitador, ganancia, techo_db = filtro_limitador(medido)
    print(f'nivel medido: {medido["input_i"]} LUFS, pico {medido["input_tp"]} dBTP -> '
          f'ganancia {ganancia:+.2f} dB')
    if limitador:
        print(f'el pico pasaria de {config.TRUE_PEAK_MAXIMO} dBTP: limitador a {techo_db:.2f} dBFS '
              'antes de nivelar')
        medido = medir_nivel(partes, audios, limitador)
        ganancia = config.LUFS_OBJETIVO - float(medido['input_i'])
        print(f'con el limitador: {medido["input_i"]} LUFS, pico {medido["input_tp"]} dBTP -> '
              f'ganancia {ganancia:+.2f} dB')
    if not pegar.lineal_posible(config.LUFS_OBJETIVO, medido):
        raise Parar(
            'Aun con el limitador, la ganancia lineal pasaria el techo de pico: loudnorm caeria a '
            'modo dinamico. No se entrega sin revisarlo a mano.',
        )

    muestras_total = muestras_de(sum(p['cuadros'] for p in partes), num, den)
    nivel = pegar.filtro_loudnorm(config.LUFS_OBJETIVO, medido) + ':print_format=json'
    return audios, (
        '[aunido]' + (f'{limitador},' if limitador else '') + f'{nivel},aresample={FRECUENCIA},'
        f'apad=whole_len={muestras_total},atrim=end_sample={muestras_total},asetpts=N/SR/TB[aout]'
    )


# ---------------------------------------------------------------------------
# Video y encode
# ---------------------------------------------------------------------------

def video_de_parte(indice, ancho, alto, num, den, gpu, a_memoria=False, salida=None):
    """La imagen de una parte, al tamano de entrega y renumerada a la grilla.

    Con la placa, se decodifica y se escala en la placa (scale_cuda, lanczos)
    y los cuadros no bajan a memoria hasta NVENC. format=nv12 deja las dos
    partes en el mismo formato de pixel aunque una venga en 10 bits.
    Renumerar (settb, setpts=N) es lo mismo que hace el render: vale porque las
    dos partes son renders propios, sin huecos (se comprueba antes).

    `a_memoria` baja los cuadros ya escalados a memoria (hwdownload, nv12): es
    lo que piden los subtitulos, que se superponen ahi. `salida` es la etiqueta
    de la linea, [v<indice>] por defecto.
    """
    if gpu:
        escala = f'scale_cuda={ancho}:{alto}:interp_algo=lanczos:format=nv12'
        if a_memoria:
            escala += ',hwdownload,format=nv12'
    else:
        escala = f'scale={ancho}:{alto}:flags=lanczos,format=yuv420p,setsar=1'
    return f'[{indice}:v]{escala},settb={den}/{num},setpts=N[{salida or f"v{indice}"}]'


def lineas_de_video(cantidad, ancho, alto, num, den, gpu, subtitulos=None):
    """Las lineas del grafo que dejan la imagen de cada parte en [v0], [v1], ...

    Sin subtitulos son las de siempre. Con subtitulos, la ultima parte (el
    cuerpo) lleva encima la lista de PNG de subs.py, que entra como la entrada
    numero `cantidad`, superpuesta en yuv420 para que lo que no tiene subtitulo
    no pase por RGB; con la placa, todas las partes bajan a memoria para que
    concat las reciba en el mismo formato (ver SUBTITULOS en el docstring del
    modulo).
    """
    if not subtitulos:
        return [video_de_parte(i, ancho, alto, num, den, gpu) for i in range(cantidad)]
    cuerpo = cantidad - 1
    lineas = [video_de_parte(i, ancho, alto, num, den, gpu, a_memoria=True) for i in range(cuerpo)]
    lineas.append(video_de_parte(cuerpo, ancho, alto, num, den, gpu, a_memoria=True, salida='vsinsubs'))
    lineas.append(f'[{cantidad}:v]setpts=PTS-STARTPTS,fps={num}/{den},format=rgba[subs]')
    lineas.append(f'[vsinsubs][subs]overlay=0:{subtitulos["y"]}:eof_action=pass:format=yuv420,'
                  f'format={"nv12" if gpu else "yuv420p"}[v{cuerpo}]')
    return lineas


def argumentos_de_video(encoder):
    """El encode de entrega: NVENC p5 CQ 17, VideoToolbox con la calidad equivalente, o libx264 CRF 15 sin la placa."""
    if encoder == 'h264_nvenc':
        return [
            '-c:v', 'h264_nvenc', '-preset', config.PRESET_NVENC_ENTREGA, '-tune', 'hq',
            '-rc', 'vbr', '-cq', str(config.CALIDAD_ENTREGA_PEGAR), '-b:v', '0',
            '-spatial-aq', '1', '-profile:v', 'high',
        ]
    if encoder == config.VIDEOTOOLBOX:
        return config.argumentos_videotoolbox(config.CALIDAD_ENTREGA_PEGAR) + ['-pix_fmt', 'yuv420p']
    return [
        '-c:v', 'libx264', '-preset', config.PRESET_X264, '-crf', str(config.CALIDAD_X264),
        '-profile:v', 'high', '-pix_fmt', 'yuv420p',
    ]


def encodear(partes, grafo, destino, encoder, num, den, color, log, subtitulos=None):
    """Corre el encode de entrega. El log de ffmpeg queda en la carpeta de trabajo.

    Con subtitulos, su lista de ffconcat entra despues de las partes, sin la
    placa: son PNG.
    """
    ruta_grafo = destino.parent / 'filtergraph-entrega.txt'
    ruta_grafo.write_text(grafo, encoding='utf-8')
    comando = [config.FFMPEG, '-y', '-hide_banner', '-loglevel', 'info', '-stats']
    for parte in partes:
        if encoder == 'h264_nvenc':
            comando += ['-hwaccel', 'cuda', '-hwaccel_output_format', 'cuda']
        comando += ['-i', str(parte['ruta'])]
    if subtitulos:
        comando += ['-f', 'concat', '-safe', '0', '-i', str(subtitulos['lista'])]
    comando += [
        editar.bandera_de_filtergraph(), str(ruta_grafo),
        '-map', '[v]', '-map', '[aout]',
        *argumentos_de_video(encoder), *color,
        '-fps_mode', 'cfr', '-r', f'{num}/{den}',
        '-c:a', 'aac', '-b:a', config.BITRATE_AUDIO_PEGAR, '-ar', str(FRECUENCIA), '-ac', '2',
        '-movflags', '+faststart', str(destino),
    ]
    with open(log, 'w', encoding='utf-8', errors='replace') as salida:
        salida.write(f'# {datetime.now().isoformat(timespec="seconds")} {" ".join(comando)}\n')
        salida.flush()
        resultado = subprocess.run(comando, stdout=salida, stderr=subprocess.STDOUT)
    return resultado.returncode


# ---------------------------------------------------------------------------
# Verificacion
# ---------------------------------------------------------------------------

def sonoridad(ruta, desde=None, largo=None):
    """Sonoridad integrada (LUFS) y pico real (dBTP) del archivo terminado, con ebur128.

    Con `desde` y `largo`, en segundos, mide solo ese tramo: es como se mira el
    nivel de la presentacion y el del cuerpo dentro del archivo ya unido.
    """
    tramo = []
    if desde is not None:
        tramo += ['-ss', f'{desde:.3f}']
    if largo is not None:
        tramo += ['-t', f'{largo:.3f}']
    resultado = _correr([
        config.FFMPEG, '-hide_banner', '-nostats', *tramo, '-i', str(ruta), '-map', '0:a:0',
        '-af', 'ebur128=peak=true:framelog=quiet', '-f', 'null', '-',
    ])
    texto = resultado.stderr or ''
    resumen = texto[texto.rfind('Summary:'):] if 'Summary:' in texto else ''
    integrada = re.search(r'I:\s*(-?[\d.]+|-inf) LUFS', resumen)
    pico = re.search(r'True peak:\s*Peak:\s*(-?[\d.]+|-inf) dBFS', resumen)
    if not integrada or not pico:
        raise Parar(f'ebur128 no devolvio el resumen de {ruta}:\n{texto[-600:]}')

    def numero(hallazgo):
        return float('-inf') if 'inf' in hallazgo.group(1) else float(hallazgo.group(1))

    return numero(integrada), numero(pico)


def verificar(destino, cuadros_esperados, ancho, alto, num, den, cuerpo, inicio_cuerpo,
              log):
    """Todos los chequeos del archivo terminado, como (paso, linea). No corta en el primero.

    Devuelve (chequeos, salida, datos). `datos` son lineas que se muestran y no
    aprueban ni desaprueban nada: hoy, el nivel de la presentacion y el del
    cuerpo dentro del archivo. Queda como dato y no como chequeo porque no hay
    con que fijarle una tolerancia: la sonoridad integrada de un tramo no es
    la del archivo (el umbral de la medicion se calcula sobre lo que se mide),
    y son dos materiales los que se miraron. Con el archivo entero en -17,0
    LUFS, las partes dieron -16,8 y -17,0 en los dos videos del 12/10/2026
    (medido el 13/10/2026, sin encodear video), y 0,5 LU de diferencia en una
    prueba con recortes de 7 y 8 segundos. Sin igualar daban -12,1 y -18,1: eso
    es lo que este dato deja a la vista si vuelve a pasar.
    """
    chequeos = []
    salida = probar(destino)
    chequeos.append((
        salida['cuadros'] == cuadros_esperados,
        f'cuadros: {salida["cuadros"]} (esperados {cuadros_esperados})',
    ))
    chequeos.append((
        (salida['ancho'], salida['alto'], salida['fps_num'], salida['fps_den']) == (ancho, alto, num, den),
        f'formato: {salida["ancho"]}x{salida["alto"]} a {salida["fps_num"]}/{salida["fps_den"]} '
        f'(se pidio {ancho}x{alto} a {num}/{den})',
    ))
    medio_cuadro = 0.5 * den / num
    desfase = abs(salida['duracion_video'] - salida['duracion_audio'])
    chequeos.append((
        desfase <= medio_cuadro,
        f'duraciones: video {salida["duracion_video"]:.3f} s, audio {salida["duracion_audio"]:.3f} s '
        f'(diferencia {desfase * 1000:.1f} ms, tope medio cuadro: {medio_cuadro * 1000:.1f} ms)',
    ))

    # La sincronia por adentro: el audio entregado contra el audio crudo del
    # cuerpo, en un tramo del medio. Las duraciones totales no ven un
    # corrimiento interno; esto si.
    largo = min(TRAMO_RETARDO, cuerpo['duracion_video'])
    desde = max(0.0, cuerpo['duracion_video'] * 0.5 - largo / 2)
    crudo = _pcm_mono(cuerpo['ruta'], desde, largo, '')
    entregado = _pcm_mono(destino, inicio_cuerpo + desde, largo, '')
    atraso, confianza = desfase_por_correlacion(crudo, entregado, FRECUENCIA // 2)
    atraso_ms = atraso * 1000 / FRECUENCIA
    chequeos.append((
        abs(atraso_ms) <= medio_cuadro * 1000 and confianza >= CORRELACION_MINIMA,
        f'sincronia del audio, por correlacion contra el cuerpo crudo en {desde:.0f} s: '
        f'{atraso_ms:+.2f} ms (correlacion {confianza:.2f})',
    ))

    texto = Path(log).read_text(encoding='utf-8', errors='replace')
    final = leer_json_loudnorm(texto, 'normalization_type')
    modo = (final or {}).get('normalization_type')
    chequeos.append((modo == 'linear', f'loudnorm: modo {modo or "desconocido"} (tiene que ser linear)'))

    integrada, pico = sonoridad(destino)
    chequeos.append((
        abs(integrada - config.LUFS_OBJETIVO) <= config.TOLERANCIA_LUFS,
        f'sonoridad: {integrada:.1f} LUFS (objetivo {config.LUFS_OBJETIVO}, '
        f'+-{config.TOLERANCIA_LUFS})',
    ))
    chequeos.append((
        pico <= config.TRUE_PEAK_MAXIMO,
        f'pico real: {pico:.1f} dBTP (techo {config.TRUE_PEAK_MAXIMO})',
    ))

    datos = []
    if inicio_cuerpo > 0:
        presentacion, _ = sonoridad(destino, 0.0, inicio_cuerpo)
        del_cuerpo, _ = sonoridad(destino, inicio_cuerpo)
        datos.append(
            f'nivel de cada parte en el archivo: presentacion {presentacion:.1f} LUFS, cuerpo '
            f'{del_cuerpo:.1f} LUFS (diferencia {abs(presentacion - del_cuerpo):.1f} LU)',
        )
    return chequeos, salida, datos


def _franja(ruta, segundo, ancho, alto, y):
    """La franja de los subtitulos (de y hasta abajo) del cuadro de `segundo`, en RGB, a ancho x alto."""
    import numpy as np

    resultado = subprocess.run([
        config.FFMPEG, '-v', 'error', '-ss', f'{segundo:.3f}', '-i', str(ruta), '-frames:v', '1',
        '-vf', f'scale={ancho}:{alto}:flags=lanczos,crop={ancho}:{alto - y}:0:{y}',
        '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-',
    ], capture_output=True)
    if resultado.returncode != 0 or len(resultado.stdout) != ancho * (alto - y) * 3:
        raise Parar(f'No pude leer el cuadro de {segundo:.2f} s de {ruta} para verificar los subtitulos.')
    return np.frombuffer(resultado.stdout, dtype=np.uint8).reshape(alto - y, ancho, 3).astype(np.float32)


def _png_rgba(ruta, ancho, alto):
    """Un PNG de subtitulo como RGBA, por ffmpeg (no suma una dependencia)."""
    import numpy as np

    resultado = subprocess.run([config.FFMPEG, '-v', 'error', '-i', str(ruta), '-f', 'rawvideo',
                                '-pix_fmt', 'rgba', '-'], capture_output=True)
    if resultado.returncode != 0 or len(resultado.stdout) != ancho * alto * 4:
        raise Parar(f'{ruta} no es un PNG de {ancho}x{alto} con transparencia.')
    return np.frombuffer(resultado.stdout, dtype=np.uint8).reshape(alto, ancho, 4).astype(np.float32)


def verificar_subtitulos(destino, cuerpo, inicio_cuerpo, subtitulos, ancho, alto):
    """Que los subtitulos esten en el cuerpo del archivo entregado, en su cuadro. Devuelve chequeos.

    La cuenta de subs.py quemar: en SUBTITULOS_MUESTRAS subtitulos repartidos,
    la franja del cuadro del medio del archivo entregado tiene que quedar mas
    cerca del cuerpo con ese PNG encima que del cuerpo solo (diferencia media en
    niveles de 8 bits). No tiene umbral propio: un subtitulo que falta, o que
    cae en otro momento, deja la franja mas cerca del cuerpo solo. El cuerpo se
    lee del render, llevado al tamano de entrega, y el archivo entregado,
    corrido por lo que dura la presentacion.
    """
    import numpy as np

    cues, y = subtitulos['cues'], subtitulos['y']
    if not cues:
        return [(False, 'subtitulos: la lista esta vacia y se pidio --subtitulos')]
    paso = max(1, len(cues) // SUBTITULOS_MUESTRAS)
    distancias = []
    for numero, cue in list(enumerate(cues))[::paso][:SUBTITULOS_MUESTRAS]:
        segundo = (float(cue['a']) + float(cue['b'])) / 2
        solo = _franja(cuerpo['ruta'], segundo, ancho, alto, y)
        entregado = _franja(destino, inicio_cuerpo + segundo, ancho, alto, y)
        png = _png_rgba(subtitulos['pngs'] / f'{numero:04d}.png', ancho, alto - y)
        alfa = png[:, :, 3:4] / 255
        con = solo * (1 - alfa) + png[:, :, :3] * alfa
        distancias.append((float(np.abs(entregado - con).mean()), float(np.abs(entregado - solo).mean()), cue))
    justo = max(distancias, key=lambda d: d[0] - d[1])
    return [(
        all(con < sin for con, sin, _ in distancias),
        f'subtitulos en {len(distancias)} cuadros del cuerpo: la franja queda a {justo[0]:.1f} niveles del cuerpo '
        f'con el subtitulo y a {justo[1]:.1f} del cuerpo sin el, en el mas justo ("{justo[2]["txt"]}")',
    )]


def copiar_sin_pisar(origen, destino):
    """Copia a EDITADOS_DIR sin reemplazar nada.

    Primero a "<nombre>.parcial", despues se renombra: un renombre en Windows
    falla si el destino ya existe, asi que ni una carrera lo pisa.
    """
    if destino.exists():
        raise Parar(f'{destino} ya existe y no se reemplaza. Usar otro --tema o --nombre.')
    parcial = destino.with_name(destino.name + '.parcial')
    shutil.copy2(origen, parcial)
    if parcial.stat().st_size != origen.stat().st_size:
        parcial.unlink()
        raise Parar('La copia quedo incompleta y se borro. Revisar el espacio en disco.')
    if destino.exists():
        parcial.unlink()
        raise Parar(f'{destino} aparecio mientras se copiaba y no se reemplaza.')
    parcial.rename(destino)


def armar_base_animar(cuerpo_ruta, ensamblado, destino, cuadros, num, den):
    """<slug>-base-animar.mp4: la imagen del render y el audio del ensamblado, sin encodear.

    Los dos archivos tienen los mismos cuadros (el ensamblado ya lo verifico) y
    el audio del ensamblado ya esta limpio, nivelado y en sincronia con esa
    imagen. Se copian los dos flujos tal cual (-c copy) y se comprueba que la
    base tenga los cuadros del render y que el audio dure lo mismo que la
    imagen. Si existe, se reemplaza: es una salida de este comando.
    """
    parcial = destino.with_name(destino.stem + '.parcial.mp4')
    resultado = _correr([
        config.FFMPEG, '-hide_banner', '-loglevel', 'error', '-y', '-i', str(cuerpo_ruta), '-i', str(ensamblado),
        '-map', '0:v:0', '-map', '1:a:0', '-c', 'copy', '-movflags', '+faststart', str(parcial),
    ])
    if resultado.returncode != 0:
        parcial.unlink(missing_ok=True)
        raise Parar(f'ffmpeg no pudo armar la base para animar:\n{(resultado.stderr or "")[-1500:]}')
    base = probar(parcial)
    problemas = []
    if base['cuadros'] != cuadros:
        problemas.append(f'tiene {base["cuadros"]} cuadros y el render {cuadros}')
    if abs(base['duracion_audio'] - base['duracion_video']) > 0.5 * den / num:
        problemas.append(f'el audio dura {base["duracion_audio"]:.3f} s y la imagen {base["duracion_video"]:.3f} s')
    if problemas:
        parcial.unlink(missing_ok=True)
        raise Parar('La base para animar no cierra: ' + '; '.join(problemas) + '.')
    parcial.replace(destino)
    print(f'Base para animar: {destino} ({base["cuadros"]} cuadros, imagen del render y audio del ensamblado, '
          'sin encodear). Es la entrada de animar_video.py preparar.')
    return destino


# ---------------------------------------------------------------------------
# Comando
# ---------------------------------------------------------------------------

def cmd_buscar(args):
    candidatas = presentaciones_candidatas(args.slug)
    if not candidatas:
        print(f'No hay presentaciones en {config.carpeta_editados()} '
              '("<DD-MM> presentacion <tema> - animado.mp4" o "- editado.mp4"). Pedir la ruta, o '
              'entregar sin presentacion (--sin-presentacion).')
        return 0
    fecha = fecha_del_slug(args.slug)
    for posicion, (misma, archivo) in enumerate(candidatas):
        info = probar(archivo)
        marca = 'PROPUESTA ' if posicion == 0 else '          '
        print(
            f'{marca}{archivo}  ({info["ancho"]}x{info["alto"]} a {info["fps_num"]}/{info["fps_den"]}, '
            f'{info["duracion_video"]:.1f} s{", misma fecha" if misma else ""})',
        )
    if not candidatas[0][0]:
        print(f'Ninguna es del {fecha}: la propuesta es la mas reciente. Confirmar con la persona.')
    return 0


def cmd_ensamblar(args):
    config.exigir_ffmpeg()
    carpeta = config.carpeta_trabajo(args.slug, crear=False)
    if not carpeta.is_dir():
        raise Parar(f'No existe la carpeta de trabajo {carpeta}. Correr antes editar.py analyze.')
    cuerpo_ruta = carpeta / f'{args.slug}.mp4'
    if not cuerpo_ruta.exists():
        raise Parar(f'Falta {cuerpo_ruta}, el cuerpo. Correr antes editar.py render --slug {args.slug} --verify.')
    if not args.presentacion and not args.sin_presentacion:
        raise Parar(
            'Falta la presentacion: --presentacion "<ruta>" (--buscar lista las de EDITADOS_DIR), '
            'o --sin-presentacion si la persona dijo que va sin ella.',
        )

    if args.base_animar and not args.sin_presentacion:
        raise Parar('--base-animar arma la entrada de animar_video.py con la imagen del render, que es solo '
                    'el cuerpo: va con --sin-presentacion.')
    if args.base_animar and args.subtitulos:
        raise Parar('--base-animar usa la imagen del render, sin el encode de entrega, y editar-yt-mid quema sus '
                    'subtitulos despues de animar (subs.py quemar): no va con --subtitulos.')
    sin_copia = args.sin_copia or args.base_animar

    # Nombre y destino primero: si el final ya existe no tiene sentido encodear.
    final = None
    if not sin_copia:
        editados = config.carpeta_editados()
        final = editados / nombre_final(args.slug, args.tema, args.nombre)
        if final.exists():
            raise Parar(f'{final} ya existe y no se reemplaza. Usar otro --tema o --nombre.')

    esperados_cuerpo, originales = cuadros_segun_cortes(carpeta)
    cuerpo = probar(cuerpo_ruta)
    if cuerpo['cuadros'] != esperados_cuerpo:
        raise Parar(
            f'El cuerpo tiene {cuerpo["cuadros"]} cuadros y cortes.json da {esperados_cuerpo}: '
            'no corresponde a la decision de corte actual. Volver a correr editar.py build y '
            'render --verify.',
        )
    tapados, fps_parches = parches_del_cuerpo(carpeta, cuerpo_ruta)
    partes = []
    if args.presentacion:
        presentacion = Path(args.presentacion)
        if not presentacion.is_file():
            raise Parar(f'No existe la presentacion {presentacion}.')
        partes.append(dict(probar(presentacion), nombre='presentacion'))
    partes.append(dict(cuerpo, nombre='cuerpo'))

    entradas = {os.path.normcase(str(p['ruta'].resolve())) for p in partes}
    entradas |= {os.path.normcase(str(o.resolve())) for o in originales}
    salida_trabajo = carpeta / f'{args.slug}-youtube.mp4'
    base_animar = carpeta / f'{args.slug}-base-animar.mp4'
    destinos = [d for d in (final, salida_trabajo, base_animar if args.base_animar else None) if d is not None]
    for destino in destinos:
        if os.path.normcase(str(destino.resolve())) in entradas:
            raise Parar(f'{destino} es una de las entradas o un original: no se escribe ahi.')

    # Mismo fps o nada. Convertir fps a ciegas duplica o descarta cuadros y
    # mueve la imagen contra el sonido.
    num, den = cuerpo['fps_num'], cuerpo['fps_den']
    for parte in partes:
        if (parte['fps_num'], parte['fps_den']) != (num, den):
            raise Parar(
                f'La {parte["nombre"]} va a {parte["fps_num"]}/{parte["fps_den"]} fps y el cuerpo a '
                f'{num}/{den}. No se une a ciegas: hay que volver a renderizar una de las dos al fps '
                'de la otra.',
            )
        if abs(parte['inicio_video'] - parte['inicio_audio']) > 0.5 * den / num:
            raise Parar(
                f'En la {parte["nombre"]} el audio arranca en {parte["inicio_audio"]:.3f} s y la '
                f'imagen en {parte["inicio_video"]:.3f} s: unirla asi correria el sonido.',
            )
        medida = editar.huecos_de_cuadros(parte['ruta'], num, den)
        if medida['huecos']:
            raise Parar(
                f'La {parte["nombre"]} tiene {medida["huecos"]} huecos de cuadros: no es un render '
                'de tasa constante y renumerarla correria la imagen.',
            )
    ancho, alto = (int(x) for x in config.RESOLUCION_ENTREGA.lower().split('x'))
    for parte in partes:
        if parte['ancho'] * alto != parte['alto'] * ancho:
            raise Parar(
                f'La {parte["nombre"]} es {parte["ancho"]}x{parte["alto"]}, que no es 16:9 como '
                f'{ancho}x{alto}: escalarla la deformaria.',
            )
    subtitulos = subtitulos_del_cuerpo(carpeta, cuerpo, ancho, alto) if args.subtitulos else None

    encoder = config.encoder_de_video('libx264' if args.cpu else None, gpu=not args.cpu)
    gpu = encoder == 'h264_nvenc'
    if not args.cpu and encoder == config.ENCODER_POR_DEFECTO:
        print('Aviso: la placa no pudo encodear; se escala y encodea por CPU (libx264).', file=sys.stderr)
    elif not gpu:
        print(f'Se escala por CPU y se encodea con {encoder}.', file=sys.stderr)

    for parte in partes:
        cambio = '' if (parte['ancho'], parte['alto']) == (ancho, alto) else \
            f' -> {ancho}x{alto} ({"scale_cuda" if gpu else "scale"}, lanczos)'
        print(f'{parte["nombre"]}: {parte["ruta"].name}  {parte["ancho"]}x{parte["alto"]}{cambio}, '
              f'{parte["cuadros"]} cuadros a {num}/{den}')
    if tapados:
        print(f'parches: el cuerpo lleva {len(tapados)}, los que declara cortes.json, verificados '
              'por el render.')
    if subtitulos:
        print(f'subtitulos: {len(subtitulos["cues"])} sobre el cuerpo, formato {subtitulos["formato"]}, franja '
              f'desde y={subtitulos["y"]}, en este mismo encode')
    else:
        print('subtitulos: no (sin --subtitulos)')

    # Audio: limpieza, atraso, las dos partes al mismo nivel y la nivelacion.
    audios, nivel = audio_de_entrega(partes, cuerpo, num, den, args.limpiar_presentacion)

    # El grafo completo.
    cuadros_total = sum(p['cuadros'] for p in partes)
    resto = list(audios)
    resto.append(''.join(f'[v{i}][a{i}]' for i in range(len(partes)))
                 + f'concat=n={len(partes)}:v=1:a=1[v][aunido]')
    resto.append(nivel)
    grafo = ';\n'.join(lineas_de_video(len(partes), ancho, alto, num, den, gpu, subtitulos) + resto)

    log = carpeta / 'ensamblar.log'
    if salida_trabajo.exists():
        print(f'Aviso: {salida_trabajo.name} ya existe en la carpeta de trabajo y se reemplaza '
              '(es un ensamblado anterior, no un original).', file=sys.stderr)
    print(f'\nEncodeando {cuadros_total} cuadros con {encoder} -> {salida_trabajo.name}')
    print(f'El avance se ve en {log} (linea "time=").')
    sys.stdout.flush()
    inicio = datetime.now()
    codigo = encodear(partes, grafo, salida_trabajo, encoder, num, den,
                      editar.etiquetas_de_color(cuerpo['ruta']), log, subtitulos)
    if codigo != 0 and gpu:
        print(f'El encode con la placa fallo (codigo {codigo}); se reintenta por CPU. Detalle en {log}.',
              file=sys.stderr)
        encoder, gpu = 'libx264', False
        grafo = ';\n'.join(lineas_de_video(len(partes), ancho, alto, num, den, False, subtitulos) + resto)
        codigo = encodear(partes, grafo, salida_trabajo, encoder, num, den,
                          editar.etiquetas_de_color(cuerpo['ruta']), log, subtitulos)
    if codigo != 0:
        texto = log.read_text(encoding='utf-8', errors='replace')
        raise Parar(f'ffmpeg fallo ensamblando (codigo {codigo}):\n{texto[-1500:]}')
    minutos, segundos = divmod(int((datetime.now() - inicio).total_seconds()), 60)
    print(f'Encode en {minutos} min {segundos} s')

    print('\n== VERIFICACION ==')
    inicio_cuerpo = partes[0]['cuadros'] * den / num if len(partes) > 1 else 0.0
    chequeos, salida, datos = verificar(salida_trabajo, cuadros_total, ancho, alto, num, den,
                                        cuerpo, inicio_cuerpo, log)
    if subtitulos:
        chequeos += verificar_subtitulos(salida_trabajo, cuerpo, inicio_cuerpo, subtitulos, ancho, alto)
    for paso, linea in chequeos:
        print(f'  {"ok   " if paso else "FALLA"} {linea}')
    for linea in datos:
        print(f'  dato  {linea}')
    if not all(paso for paso, _ in chequeos):
        raise Parar(f'La verificacion no paso: no se copia. El archivo quedo en {salida_trabajo}.')

    if sin_copia:
        print(f'\nSin copia a EDITADOS_DIR (--sin-copia): queda en {salida_trabajo}')
        if args.base_animar:
            armar_base_animar(cuerpo_ruta, salida_trabajo, base_animar, cuerpo['cuadros'], num, den)
        print('Nada se subio ni se publico.')
        return 0

    copiar_sin_pisar(salida_trabajo, final)
    minutos, segundos = divmod(salida['duracion_video'], 60)
    print(f'\nEntregado: {final} ({int(minutos)}:{segundos:05.2f}, '
          f'{final.stat().st_size / 1e9:.2f} GB)')
    print(f'Cortes aplicados, con el texto que se fue y el empalme: {carpeta / "cortes-aplicados.txt"}')
    if subtitulos:
        print(f'Subtitulos quemados en el cuerpo: {len(subtitulos["cues"])}, el texto en '
              f'{subtitulos["pngs"] / "cues.json"}')
    if tapados:
        # Donde mirar en el archivo que se entrega: los tiempos del cuerpo,
        # corridos por lo que dura la presentacion que va adelante.
        print(f'Parches aplicados, para revisar que el dato quedo tapado: {carpeta / parches.LISTA}')
        for parche in tapados:
            if parche.get('salida'):
                donde = 'en ' + parches.donde_cae(parche, *fps_parches, corrimiento=inicio_cuerpo)
            else:
                donde = 'no aparece: su rango cae en tramos cortados'
            print(f'  [{parche["indice"]}] parche {parche["numero"]} ({parche["tipo"]}), {donde}. '
                  f'Motivo: {parche["motivo"]}')
    print('Nada se subio ni se publico.')
    return 0


def main():
    parser = argparse.ArgumentParser(
        description='Ensambla el video de YouTube: presentacion + cuerpo editado, a 2560x1440, '
                    'con el audio limpio y nivelado, y lo deja en EDITADOS_DIR.',
    )
    parser.add_argument('--slug', required=True, help='la carpeta de trabajo del video (AAAA-MM-DD-<tema>)')
    parser.add_argument('--buscar', action='store_true',
                        help='lista las presentaciones de EDITADOS_DIR, la mas probable primero, y sale')
    quien = parser.add_mutually_exclusive_group()
    quien.add_argument('--presentacion', help='el .mp4 de la presentacion, que va adelante')
    quien.add_argument('--sin-presentacion', action='store_true',
                       help='entrega solo el cuerpo, cuando la persona lo pide')
    parser.add_argument('--limpiar-presentacion', action='store_true',
                        help='limpia tambien el audio de la presentacion (pasa-altos y reduccion de '
                             'ruido), para una que no viene de editar-yt-mid. Sin esto, solo se nivela '
                             'junto con el cuerpo')
    parser.add_argument('--subtitulos', action='store_true',
                        help='quema en el cuerpo, en este mismo encode, los subtitulos de subs.py capturar '
                             '(subs/png/); la presentacion no los lleva. Comprueba que sean del corte actual')
    parser.add_argument('--tema', help='el tema para el nombre del archivo (default: el del slug)')
    parser.add_argument('--nombre', help='el nombre completo del archivo final, en vez de '
                                         '"<DD-MM> <tema> - youtube.mp4"')
    parser.add_argument('--cpu', action='store_true',
                        help='escala y encodea sin la placa (libx264, CRF 15)')
    parser.add_argument('--sin-copia', action='store_true',
                        help='hace todo (limpieza, -17 LUFS, verificacion) pero no copia a EDITADOS_DIR: '
                             'el archivo queda en la carpeta de trabajo')
    parser.add_argument('--base-animar', action='store_true',
                        help='con --sin-presentacion: ademas arma <slug>-base-animar.mp4, la imagen del render '
                             'con el audio limpio, sin encodear (la entrada de animar_video.py). Implica '
                             '--sin-copia')
    args = parser.parse_args()
    try:
        if args.buscar:
            return cmd_buscar(args)
        return cmd_ensamblar(args)
    except (Parar, RuntimeError, ValueError, OSError) as problema:
        print(problema, file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print('\nCortado a mano.', file=sys.stderr)
        return 130


if __name__ == '__main__':
    sys.exit(main())
