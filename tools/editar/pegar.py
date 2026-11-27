#!/usr/bin/env python3
"""
Pega la INTRO ya montada delante del CUERPO ya editado y deja UN archivo listo
para subir. Es el ultimo paso del motor: el que convierte dos piezas en una
entrega.

Tres decisiones adentro, y las tres tienen razon:

  1. Se usa el filtro `concat` y no `concat` con -c copy. Las dos partes salen
     de encoders distintos, con cabeceras distintas; copiando, el empalme puede
     saltar o el audio quedar corrido. Con el filtro, los tiempos se renumeran
     y las dos partes salen con el mismo formato.
  2. El cuerpo se nivela con loudnorm de DOS PASADAS: primero se mide, despues
     se aplica lo medido con linear=true. La intro ya viene nivelada y el
     cuerpo sale del render crudo; sin esto hay un escalon de volumen justo en
     la costura. Una sola pasada nivelaria bombeando, que se escucha peor.
  3. La aceleracion y la escala se aplican ACA y no en un paso previo: cada
     encode intermedio pierde. El cuerpo entra casi sin perdida y sale
     acelerado, nivelado, escalado y pegado en un solo encode.

Al final verifica lo que hizo —duracion contra la esperada, fotogramas y
desfase entre video y audio— y avisa si algo no cierra. Los dos originales
quedan intactos.

La salida tiene que caer dentro de la carpeta de trabajo de un video
(config.carpeta_trabajo, workspace/editar/<slug>/): cualquier otra ruta
se rechaza antes de encodear. Asi la entrega nunca queda al lado del original
ni suelta en otra carpeta.

Uso:
    python pegar.py intro.mp4 cuerpo.mp4 workspace/editar/<slug>/<slug>-final.mp4
    python pegar.py intro.mp4 cuerpo.mp4 workspace/editar/<slug>/<slug>-final.mp4 \
        --vel-cuerpo 1.15 --tamano 2560x1440
    python pegar.py intro.mp4 cuerpo.mp4 workspace/editar/<slug>/<slug>-final.mp4 --cpu

Los umbrales, el encoder y el nivel de audio salen de config.py.
"""

import argparse
import json
import math
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config  # noqa: E402

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, 'reconfigure'):
        _stream.reconfigure(encoding='utf-8')

# Cuanto se permite que la salida se aparte de lo esperado antes de avisar. Un
# empalme corrido medio segundo no se ve mirando el archivo por arriba, pero
# desacomoda todo lo que venga despues, asi que se mide fino.
#
# Los dos son valores de partida, hasta medir con material propio
# ("> 0.2 or > 0.15"). No hay escrito de donde salen.
#
# Por que aca se tolera mas desfase que en `editar.py render`, que corta en
# ~17 ms (medio fotograma a 30 fps): parte tiene razon y parte no.
#   - La parte con razon: en render el audio sale de los mismos cortes que la
#     imagen y el desfase entre pistas es solo redondeo del contenedor. Aca el
#     audio del cuerpo pasa por atempo, que no entrega exactamente
#     duracion / velocidad (trabaja por ventanas), y por el entramado de 1024
#     muestras del AAC; ademas el audio del cuerpo no se recorta al largo de su
#     imagen, como si se hace con la intro. En una prueba sintetica con el
#     cuerpo a 1.1x, un empalme correcto (marcas de imagen y sonido alineadas a
#     menos de 15 ms de punta a punta) dio 26 ms de diferencia entre las
#     duraciones de las pistas: mas que los 17 ms de render sin que nada este
#     mal.
#   - La parte sin razon: que el techo sea 150 ms y no 40 o 60. Pendiente:
#     medir sobre entregas propias cuanto da un empalme bueno y ajustar.
# Ojo con lo que esta verificacion NO ve: compara duraciones totales, asi que
# un corrimiento interno que no cambie el largo del archivo pasa igual. La
# prueba que si lo ve es medir marcas (destello y pitido) en la salida.
DESVIO_DURACION = 0.2
DESVIO_AV = 0.15

# atempo acepta un factor entre 0.5 y 100 por instancia. Fuera de ese rango hay
# que encadenar varios y este script no lo hace: avisa y corta.
VELOCIDAD_MINIMA = 0.5
VELOCIDAD_MAXIMA = 100.0


def correr(comando):
    return subprocess.run(comando, capture_output=True, text=True, encoding='utf-8', errors='replace')


def validar_salida(salida):
    """Devuelve un mensaje de error si la salida no cae en la carpeta de un video.

    La regla del estudio es que todo lo que produce el motor va a la carpeta de
    trabajo del video (config.RAIZ_TRABAJO/<slug>/), nunca al lado del original.
    Se exige al menos un nivel de carpeta debajo de la raiz: un archivo suelto
    en la raiz no pertenece a ningun video. La misma validacion vive en
    sincronizar.py.
    """
    raiz = config.RAIZ_TRABAJO.resolve()
    destino = salida.resolve()
    try:
        relativa = destino.relative_to(raiz)
    except ValueError:
        relativa = None
    if relativa is None or len(relativa.parts) < 2:
        return (
            f'La salida tiene que quedar dentro de la carpeta de trabajo de un video: '
            f'{raiz / "<slug>"}. Vino: {destino}'
        )
    return None


def _fraccion(texto):
    """"30000/1001" -> 29.97. Devuelve None si no se puede leer."""
    try:
        numerador, _, denominador = str(texto).partition('/')
        valor = float(numerador) / float(denominador or 1)
    except (TypeError, ValueError, ZeroDivisionError):
        return None
    return valor if valor > 0 else None


def sondear(archivo):
    """Duracion, fps y pistas de un archivo, sin depender del contenedor.

    La duracion sale de `format`, no del stream. Verificado con ffprobe en esta
    maquina: el mismo contenido en .mp4 declara `duration` y `nb_frames` por
    stream, y remuxeado a .mkv no declara ninguno de los dos. Leerlos del stream
    revienta con un KeyError ante cualquier .mkv, que es justo lo que graba
    OBS. Los fotogramas, cuando el contenedor no los
    declara, se calculan con duracion y fps en vez de contarlos: contarlos
    obliga a decodificar el archivo entero.
    """
    resultado = correr([
        config.FFPROBE, '-v', 'error',
        '-show_entries', 'format=duration:stream=codec_type,duration,nb_frames,avg_frame_rate,r_frame_rate',
        '-of', 'json', str(archivo),
    ])
    if resultado.returncode != 0:
        raise RuntimeError(f'ffprobe no pudo leer {archivo}:\n{resultado.stderr[-400:]}')
    datos = json.loads(resultado.stdout or '{}')
    streams = datos.get('streams', [])

    try:
        duracion_contenedor = float(datos.get('format', {}).get('duration'))
    except (TypeError, ValueError):
        duracion_contenedor = None

    video = next((s for s in streams if s.get('codec_type') == 'video'), None)
    if video is None:
        raise RuntimeError(f'{archivo} no tiene pista de video.')

    fps = _fraccion(video.get('avg_frame_rate')) or _fraccion(video.get('r_frame_rate'))
    try:
        duracion = float(video.get('duration'))
    except (TypeError, ValueError):
        duracion = duracion_contenedor
    if duracion is None and fps:
        duracion = _duracion_contando(archivo, fps)
    if duracion is None:
        raise RuntimeError(f'No se pudo averiguar cuanto dura {archivo}.')

    try:
        frames = int(video.get('nb_frames'))
    except (TypeError, ValueError):
        frames = round(duracion * fps) if fps else None

    audio = next((s for s in streams if s.get('codec_type') == 'audio'), None)
    try:
        duracion_audio = float(audio.get('duration')) if audio else None
    except (TypeError, ValueError):
        duracion_audio = duracion_contenedor

    return {
        'duracion': duracion,
        'duracion_audio': duracion_audio,
        'fps': fps,
        'frames': frames,
        'tiene_audio': audio is not None,
    }


def _duracion_contando(archivo, fps):
    """Ultimo recurso: cuenta los fotogramas y divide por el fps.

    Decodifica el archivo entero, asi que tarda. Solo se llega aca con un
    contenedor que no declara duracion en ningun lado.
    """
    resultado = correr([
        config.FFPROBE, '-v', 'error', '-count_frames', '-select_streams', 'v:0',
        '-show_entries', 'stream=nb_read_frames', '-of', 'csv=p=0', str(archivo),
    ])
    try:
        return int(resultado.stdout.strip().strip(',')) / fps
    except (TypeError, ValueError, ZeroDivisionError):
        return None


def _numero(valor):
    """El valor que devolvio loudnorm como float, o None si vino '-inf'."""
    try:
        numero = float(valor)
    except (TypeError, ValueError):
        return None
    return numero if math.isfinite(numero) else None


def medir_loudnorm(archivo, lufs, velocidad=1.0):
    """Primera pasada: mide el nivel del cuerpo tal como va a entrar al encode.

    Se mide con la aceleracion ya aplicada porque es lo que despues se nivela:
    atempo casi no mueve el nivel, pero medir sobre exactamente la misma cadena
    evita tener que confiar en eso.

    Devuelve None si el material no tiene nivel medible: una pista muda da
    -inf, y con eso la segunda pasada no arranca.
    """
    previo = f'atempo={velocidad},' if velocidad != 1.0 else ''
    resultado = correr([
        config.FFMPEG, '-hide_banner', '-nostats', '-i', str(archivo), '-af',
        f'{previo}loudnorm=I={lufs}:TP={config.TRUE_PEAK_MAXIMO}:LRA={config.RANGO_DINAMICO}:'
        f'print_format=json',
        '-f', 'null', '-',
    ])
    texto = resultado.stderr or ''
    abre, cierra = texto.rfind('{'), texto.rfind('}')
    if abre == -1 or cierra < abre:
        raise RuntimeError(f'loudnorm no devolvio la medicion de {archivo}:\n{texto[-600:]}')
    medido = json.loads(texto[abre:cierra + 1])
    claves = ('input_i', 'input_tp', 'input_lra', 'input_thresh', 'target_offset')
    if any(_numero(medido.get(clave)) is None for clave in claves):
        return None
    return {clave: medido[clave] for clave in claves}


def filtro_loudnorm(lufs, medido):
    """Segunda pasada: aplica lo medido en modo lineal.

    linear=true es lo que hace que la nivelacion sea una sola ganancia para
    todo el cuerpo. Sin eso loudnorm trabaja dinamicamente —sube los silencios,
    baja los picos— y una voz nivelada asi se escucha respirando.

    linear=true es un pedido, no una garantia: si la ganancia necesaria llevaria
    el pico por encima de TRUE_PEAK_MAXIMO, loudnorm vuelve al modo dinamico sin
    avisar. Ver lineal_posible().
    """
    return (
        f"loudnorm=I={lufs}:TP={config.TRUE_PEAK_MAXIMO}:LRA={config.RANGO_DINAMICO}:"
        f"measured_I={medido['input_i']}:measured_TP={medido['input_tp']}:"
        f"measured_LRA={medido['input_lra']}:measured_thresh={medido['input_thresh']}:"
        f"offset={medido['target_offset']}:linear=true"
    )


def lineal_posible(lufs, medido):
    """True si loudnorm va a poder aplicar lo medido como una sola ganancia.

    Es la misma cuenta que hace el filtro: pico medido mas la ganancia que hace
    falta para llegar al objetivo, contra el pico maximo. Si no entra, loudnorm
    nivela en modo dinamico, que es el caso en el que deja el salto de tiempos
    que corrige armar_filtro.
    """
    ganancia = lufs - float(medido['input_i'])
    return float(medido['input_tp']) + ganancia <= config.TRUE_PEAK_MAXIMO


def calidad_por_defecto(encoder):
    """La calidad de la entrega de pegar, en la escala del encoder que toque.

    Con NVENC es config.CALIDAD_ENTREGA_PEGAR, el CQ 17 de partida. Ese numero
    es solo para NVENC, asi que no hay uno para libx264: con --cpu se usa
    config.CALIDAD_X264, el CRF de partida para el render. No se reusa el 17
    como CRF porque CQ y CRF son escalas distintas (ver config.py).
    """
    if encoder == 'h264_nvenc':
        return config.CALIDAD_ENTREGA_PEGAR
    return config.calidad_de(encoder)


def argumentos_de_video(encoder, calidad):
    """Los parametros del encode de entrega.

    El encoder, su preset y su numero de calidad salen de config.py, cada uno
    en la escala que le corresponde. Con h264_nvenc escrito a mano y sin
    alternativa, sin una placa NVIDIA no correria.
    """
    preset = config.preset_de(encoder)
    if encoder == config.VIDEOTOOLBOX:
        return config.argumentos_videotoolbox(calidad)
    if encoder.endswith('_nvenc'):
        argumentos = [
            '-c:v', encoder, '-preset', preset, '-tune', 'hq',
            '-rc', 'vbr', '-cq', str(calidad), '-b:v', '0',
            '-multipass', 'fullres', '-spatial-aq', '1', '-temporal-aq', '1',
            '-rc-lookahead', '32',
        ]
    else:
        argumentos = ['-c:v', encoder, '-preset', preset, '-crf', str(calidad)]
    if 'h264' in encoder or encoder == 'libx264':
        # El perfil `high` es de H.264: un encoder HEVC lo rechaza.
        argumentos += ['-profile:v', 'high']
    return argumentos


def armar_filtro(duracion_intro, fps, escala, velocidad, loudnorm):
    """El filtergraph completo: las dos partes al mismo formato, y concat.

    Dos detalles que parecen de mas y no lo son:

    - La intro se recorta y se rellena al largo EXACTO de su pista de video.
      Los renders dejan el audio unos milisegundos mas corto o mas largo que la
      imagen, y sin esto ese corrimiento se arrastra a todo el cuerpo.
    - El `fps=` explicito va aunque la salida ya lleve -r. Con setpts y sin el,
      el archivo sale a una tasa que no es la pedida.
    - El audio del cuerpo termina en asetpts=N/SR/TB y no en PTS-STARTPTS.
      Cuando atempo y loudnorm van juntos y loudnorm cae a modo dinamico, al
      vaciar su buffer final (unos 3 s antes del final) emite un cuadro con la
      marca de tiempo corrida entre 60 y 90 ms, aunque las muestras sigan
      siendo contiguas. PTS-STARTPTS solo resta el inicio y deja ese salto
      adentro; N/SR/TB renumera por muestras y lo borra. Medido en esta maquina
      con ffmpeg 9.0.1: con PTS-STARTPTS, un salto de 62 a 90 ms segun la
      velocidad; con N/SR/TB, ninguno.
    """
    acelerar_video = f'setpts=PTS/{velocidad},' if velocidad != 1.0 else ''
    acelerar_audio = f'atempo={velocidad},' if velocidad != 1.0 else ''
    nivelar = f'{loudnorm},aresample=48000,' if loudnorm else ''
    return (
        f'[0:v]fps={fps},{escala}setsar=1,trim=duration={duracion_intro:.3f},setpts=PTS-STARTPTS[v0];'
        f'[0:a]aresample=48000,apad=whole_dur={duracion_intro:.3f},atrim=0:{duracion_intro:.3f},'
        f'asetpts=PTS-STARTPTS[a0];'
        f'[1:v]{acelerar_video}fps={fps},{escala}setsar=1,setpts=PTS-STARTPTS[v1];'
        f'[1:a]aresample=48000,{acelerar_audio}{nivelar}asetpts=N/SR/TB[a1];'
        f'[v0][a0][v1][a1]concat=n=2:v=1:a=1[v][a]'
    )


def main():
    parser = argparse.ArgumentParser(
        description='Pega intro y cuerpo en un solo encode, nivelando el cuerpo.',
    )
    parser.add_argument('intro', help='La intro ya montada')
    parser.add_argument('cuerpo', help='El cuerpo ya editado')
    parser.add_argument(
        'salida',
        help='El archivo a entregar (.mp4), dentro de la carpeta de trabajo del video '
             '(workspace/editar/<slug>/)',
    )
    parser.add_argument(
        '--lufs', type=float, default=None,
        help=f'Nivel al que se lleva el cuerpo. Sin esto, el de config.py ({config.LUFS_OBJETIVO:.0f})',
    )
    parser.add_argument(
        '--cq', type=int, default=None,
        help=f'Calidad del encode. Sin esto, CQ {config.CALIDAD_ENTREGA_PEGAR} con NVENC o '
             f'CRF {config.CALIDAD_X264} con libx264 (config.py)',
    )
    parser.add_argument(
        '--vel-cuerpo', type=float, default=1.0, dest='velocidad',
        help='Acelera el cuerpo en este mismo encode. El numero lo calcula ritmo.py',
    )
    parser.add_argument(
        '--tamano', default='',
        help='ANCHOxALTO de salida, por ejemplo 2560x1440. Sin esto, el de las entradas',
    )
    parser.add_argument(
        '--fps', type=float, default=None,
        help='Fotogramas por segundo de salida. Sin esto, el del cuerpo',
    )
    parser.add_argument('--cpu', action='store_true', help='Fuerza libx264 en vez del encoder de config.py')
    parser.add_argument('--forzar', action='store_true', help='Pisa la salida si ya existe')
    args = parser.parse_args()

    intro, cuerpo, salida = Path(args.intro), Path(args.cuerpo), Path(args.salida)
    for etiqueta, archivo in (('intro', intro), ('cuerpo', cuerpo)):
        if not archivo.exists():
            print(f'No existe el archivo de {etiqueta}: {archivo}', file=sys.stderr)
            return 1
    try:
        config.exigir_ffmpeg()
    except RuntimeError as error:
        print(str(error), file=sys.stderr)
        return 1
    fuera = validar_salida(salida)
    if fuera:
        print(fuera, file=sys.stderr)
        return 1
    # Los originales no se pisan nunca, ni por un error de tipeo.
    for archivo in (intro, cuerpo):
        if salida.resolve() == archivo.resolve():
            print(f'La salida es uno de los originales: {archivo}', file=sys.stderr)
            return 1
    if salida.exists() and not args.forzar:
        print(f'Ya existe {salida}. Borrarlo o usar --forzar.', file=sys.stderr)
        return 1

    velocidad = args.velocidad
    if not VELOCIDAD_MINIMA <= velocidad <= VELOCIDAD_MAXIMA:
        print(
            f'Velocidad {velocidad}: atempo acepta entre {VELOCIDAD_MINIMA} y '
            f'{VELOCIDAD_MAXIMA} en un solo paso.',
            file=sys.stderr,
        )
        return 1

    escala = ''
    if args.tamano:
        try:
            ancho, alto = (int(valor) for valor in args.tamano.lower().split('x', 1))
        except ValueError:
            print(
                f'--tamano se escribe ANCHOxALTO, por ejemplo 2560x1440. Vino: {args.tamano}',
                file=sys.stderr,
            )
            return 1
        escala = f'scale={ancho}:{alto}:flags=lanczos,'

    lufs = args.lufs if args.lufs is not None else config.LUFS_OBJETIVO

    try:
        datos_intro = sondear(intro)
        datos_cuerpo = sondear(cuerpo)
    except RuntimeError as error:
        print(str(error), file=sys.stderr)
        return 1
    for etiqueta, datos in (('intro', datos_intro), ('cuerpo', datos_cuerpo)):
        if not datos['tiene_audio']:
            print(
                f'El archivo de {etiqueta} no tiene pista de audio: el empalme necesita las dos.',
                file=sys.stderr,
            )
            return 1

    fps = args.fps or datos_cuerpo['fps'] or datos_intro['fps']
    if not fps:
        print('No se pudo leer el fps de ninguna de las dos partes. Indicarlo con --fps.', file=sys.stderr)
        return 1
    fps = round(fps, 3)
    if datos_intro['fps'] and abs(datos_intro['fps'] - fps) > 0.01:
        # Convertir los fps esta bien; hacerlo en silencio, no.
        print(f'La intro viene a {datos_intro["fps"]:.3f} fps y la salida va a {fps:.3f}.', file=sys.stderr)

    duracion_intro = datos_intro['duracion']
    duracion_cuerpo = datos_cuerpo['duracion'] / velocidad
    print(
        f'intro {duracion_intro:.3f} s · cuerpo {datos_cuerpo["duracion"]:.3f} s'
        + (f' -> {duracion_cuerpo:.3f} s a {velocidad}x' if velocidad != 1.0 else ''),
        file=sys.stderr,
    )

    try:
        medido = medir_loudnorm(cuerpo, lufs, velocidad)
    except RuntimeError as error:
        print(str(error), file=sys.stderr)
        return 1
    if medido is None:
        # Se sigue igual: un cuerpo sin voz puede ser correcto, pero nadie se
        # tiene que enterar despues de que no se nivelo nada.
        print('El cuerpo no tiene nivel medible: no se nivela.', file=sys.stderr)
        loudnorm = ''
    else:
        print(f'cuerpo medido: {medido} -> {lufs:.0f} LUFS', file=sys.stderr)
        if not lineal_posible(lufs, medido):
            print(
                f'Con el pico medido, llegar a {lufs:.0f} LUFS pasaria de '
                f'{config.TRUE_PEAK_MAXIMO} dBTP: loudnorm va a nivelar en modo dinamico, '
                'no con una sola ganancia.',
                file=sys.stderr,
            )
        loudnorm = filtro_loudnorm(lufs, medido)

    encoder = config.encoder_de_video(forzar='libx264' if args.cpu else None)
    calidad = args.cq if args.cq is not None else calidad_por_defecto(encoder)
    salida.parent.mkdir(parents=True, exist_ok=True)
    comando = [
        config.FFMPEG, '-y', '-hide_banner', '-v', 'error', '-stats',
        '-i', str(intro), '-i', str(cuerpo),
        '-filter_complex', armar_filtro(duracion_intro, fps, escala, velocidad, loudnorm),
        '-map', '[v]', '-map', '[a]',
        *argumentos_de_video(encoder, calidad),
        '-pix_fmt', 'yuv420p',
        '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709',
        '-color_range', 'tv', '-r', str(fps),
        '-c:a', 'aac', '-b:a', config.BITRATE_AUDIO_PEGAR, '-ar', '48000', '-ac', '2',
        '-movflags', '+faststart', str(salida),
    ]
    print(f'pegando con {encoder} (calidad {calidad}, preset {config.preset_de(encoder)}) ...', file=sys.stderr)
    resultado = correr(comando)
    if resultado.returncode != 0:
        print(f'ffmpeg fallo:\n{resultado.stderr[-1500:]}', file=sys.stderr)
        return 1

    # Verificar es parte del paso y no un lujo: un empalme corrido no se ve
    # hasta que alguien mira el video entero, que es despues de publicarlo.
    try:
        datos_salida = sondear(salida)
    except RuntimeError as error:
        print(str(error), file=sys.stderr)
        return 1
    esperada = duracion_intro + duracion_cuerpo
    frames_esperados = round(duracion_intro * fps) + round(duracion_cuerpo * fps)
    desfase_av = None
    if datos_salida['duracion_audio'] is not None:
        desfase_av = abs(datos_salida['duracion'] - datos_salida['duracion_audio'])
    print(
        f'salida {datos_salida["duracion"]:.3f} s (esperado {esperada:.3f}) · '
        f'{datos_salida["frames"]} fotogramas (esperados ~{frames_esperados}) · '
        + (f'desfase video/audio {desfase_av * 1000:.0f} ms · ' if desfase_av is not None else '')
        + f'{salida.stat().st_size / 1e6:.0f} MB'
    )

    problemas = []
    desvio = abs(datos_salida['duracion'] - esperada)
    if desvio > DESVIO_DURACION:
        problemas.append(f'la duracion se aparta {desvio:.2f} s de lo esperado')
    if desfase_av is not None and desfase_av > DESVIO_AV:
        problemas.append(f'el video y el audio quedaron corridos {desfase_av * 1000:.0f} ms')
    if problemas:
        print(
            'No cierra: ' + '; '.join(problemas) + '.\n'
            'El archivo quedo escrito, pero hay que revisarlo antes de subirlo: mirar el empalme '
            'entre la intro y el cuerpo, que es donde aparece este problema.',
            file=sys.stderr,
        )
        return 1

    print(f'salida: {salida}', file=sys.stderr)
    return 0


if __name__ == '__main__':
    sys.exit(main())
