#!/usr/bin/env python3
"""
Alinea la IMAGEN de una camara con el AUDIO de OBS: la misma toma, grabada por
dos aparatos que arrancaron en momentos distintos.

Es el paso previo a todo lo demas. El motor de edicion asume un archivo = video
mas su audio bueno, asi que esto corre antes de analizar nada.

Lo que hace:

  1. Mide el desfase REAL por correlacion cruzada (FFT) de las envolventes de
     energia de los dos audios a 8 kHz. No lo estima: lo mide, y dice con que
     confianza. Correlaciona la ENERGIA del habla y no la onda cruda a
     proposito: dos microfonos distintos tienen fase y timbre distintos, la
     forma de onda no coincide nunca, la envolvente si.
  2. Si se le pide una salida, muxea el video de la camara con el audio de OBS
     desplazado ese desfase.
  3. Vuelve a medir sobre el archivo ya escrito, contra el audio de la camara,
     e informa el residual. Esa re-medicion es lo que hace confiable al paso:
     sin ella el resultado es una promesa.

Medir es barato y muxear es caro, asi que sin --salida solo mide. Los dos
originales quedan intactos siempre.

La imagen se copia tal cual salvo que se pida --normalizar, que lleva a
1920x1080 @ 30 fps CFR porque el fcpxml toma resolucion y fps del PRIMER
archivo de la timeline (`editar.py build` arma el formato del fcpxml con el
primer archivo). Si la camara viene con otro fps
o resolucion que el resto de las partes (una intro en 4K/29,97 y un cuerpo en
1080p30, por ejemplo), hay que usar --normalizar para que todas coincidan; si
no, el editor reinterpreta las que no coinciden y el desfase se acumula.

La --salida tiene que caer dentro de la carpeta de trabajo de un video
(config.RAIZ_TRABAJO/<slug>/): cualquier otra ruta se rechaza antes de escribir.

Uso:
    python sincronizar.py --camara DJI_0001.MP4 --audio "2026-09-20 20-20-52.mkv"
    python sincronizar.py --camara DJI_0001.MP4 --audio obs.mkv \
        --salida workspace/editar/<slug>/<slug>-sync.mkv
    python sincronizar.py --camara DJI_0001.MP4 --audio obs.mkv \
        --salida workspace/editar/<slug>/<slug>-sync.mkv --normalizar

Necesita ffmpeg, ffprobe y numpy. Imprime la ultima linea como DESFASE_MS=<n>,
para que la lea un script.
"""

import argparse
import subprocess
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config  # noqa: E402

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, 'reconfigure'):
        _stream.reconfigure(encoding='utf-8')

# Valores de partida, hasta medir con material propio. Son criterio tecnico y no
# marca: 8 kHz alcanza de sobra para seguir la energia del habla, 1 ms es la
# resolucion del desfase que se informa, y 60 s es el desfase maximo que se
# busca, pensado para dos aparatos que alguien prendio a mano uno despues del
# otro.
SR_ANALISIS = 8000
HOP_MS = 1.0
VENTANA_MS = 20.0
BUSQUEDA_MAX_S = 60.0

# A este rate se lleva el audio antes de desplazarlo, y es el mismo en el que
# se cuentan las muestras del desplazamiento. Ver armar_filtro_audio.
RATE_TRABAJO = 48000

# Debajo de esta confianza el pico de correlacion no se distingue del ruido de
# fondo de la correlacion misma. Tiene nombre porque es un criterio y se va a
# querer ajustar.
CONFIANZA_MINIMA = 2.0

# Cuanto puede quedar corrido el archivo ya muxeado para darlo por bueno. Un
# fotograma a 30 fps son 33 ms: 10 ms es un tercio de eso.
# Valor de partida, hasta medir con material propio.
RESIDUAL_MAXIMO = 0.010


def correr(comando, binario=False):
    if binario:
        return subprocess.run(comando, capture_output=True)
    return subprocess.run(comando, capture_output=True, text=True, encoding='utf-8', errors='replace')


def validar_salida(salida):
    """Devuelve un mensaje de error si la salida no cae en la carpeta de un video.

    La regla del estudio es que todo lo que produce el motor va a la carpeta de
    trabajo del video (config.RAIZ_TRABAJO/<slug>/), nunca al lado del original.
    Se exige al menos un nivel de carpeta debajo de la raiz: un archivo suelto
    en la raiz no pertenece a ningun video. La misma validacion vive en
    pegar.py.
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


def duracion_de(archivo):
    """Segundos del archivo, leidos del contenedor.

    Se lee de `format` y no del stream a proposito: en MKV —que es lo que graba
    OBS— los streams no declaran duracion.
    """
    salida = correr(
        [config.FFPROBE, '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(archivo)],
    )
    try:
        return float(salida.stdout.strip())
    except ValueError:
        return None


def leer_audio(archivo, sr=SR_ANALISIS):
    """Audio mono float32 de la primera pista, decodificado por ffmpeg.

    Se mapea 0:a:0 explicitamente: OBS graba micro y escritorio en pistas
    separadas y sin -map ffmpeg elige por cantidad de canales, que en ese caso
    puede darle la pista muda.
    """
    comando = [
        config.FFMPEG, '-v', 'error', '-i', str(archivo),
        '-map', '0:a:0', '-ac', '1', '-ar', str(sr), '-f', 's16le', '-',
    ]
    resultado = correr(comando, binario=True)
    if resultado.returncode != 0 or not resultado.stdout:
        detalle = resultado.stderr.decode('utf-8', 'replace')[-400:] if resultado.stderr else ''
        raise RuntimeError(f'No se pudo leer el audio de {archivo}. ffmpeg dijo:\n{detalle}')
    return np.frombuffer(resultado.stdout, dtype=np.int16).astype(np.float32) / 32768.0


def envolvente(muestras, sr=SR_ANALISIS, ventana_ms=VENTANA_MS, hop_ms=HOP_MS, logaritmica=False):
    """RMS por ventana deslizante, muestreada cada hop_ms.

    Es lo que si correlaciona entre dos microfonos distintos. Se calcula con
    una suma acumulada porque asi cada ventana cuesta dos restas en vez de un
    recorrido: sobre una hora de audio la diferencia es de minutos.
    """
    ventana = max(1, int(round(sr * ventana_ms / 1000.0)))
    salto = max(1, int(round(sr * hop_ms / 1000.0)))
    acumulada = np.concatenate([[0.0], np.cumsum(muestras.astype(np.float64) ** 2)])
    indices = np.arange(0, max(1, len(muestras) - ventana), salto)
    energia = np.sqrt((acumulada[indices + ventana] - acumulada[indices]) / ventana)
    if logaritmica:
        # La version logaritmica levanta el habla baja respecto de los picos.
        # Con material muy comprimido de un lado y crudo del otro suele dar un
        # pico mas limpio, por eso se prueban las dos y se elige por confianza.
        energia = np.log1p(energia * 1000.0)
    return energia.astype(np.float64)


def _correlacion(a, b, max_lag):
    """c[k] = suma a[t+k]*b[t] por FFT, con k entre -max_lag y +max_lag.

    Devuelve (lag en muestras de envolvente, pico, confianza). La confianza es
    el pico contra el percentil 99 de la correlacion: mide cuanto se despega el
    maximo del resto, que es la unica forma de distinguir un match real de la
    mejor de dos mil coincidencias malas.
    """
    a = a - a.mean()
    b = b - b.mean()
    norma_a, norma_b = np.linalg.norm(a), np.linalg.norm(b)
    if norma_a == 0 or norma_b == 0:
        raise RuntimeError(
            'Uno de los dos audios esta mudo. Revisar que el archivo tenga la pista que corresponde: '
            'OBS deja muda la pista que no se uso.'
        )
    n = 1 << int(np.ceil(np.log2(len(a) + len(b))))
    producto = np.fft.rfft(a, n) * np.conj(np.fft.rfft(b, n))
    correlacion = np.fft.irfft(producto, n) / (norma_a * norma_b)
    lags = np.concatenate([np.arange(0, max_lag + 1), np.arange(-max_lag, 0)])
    valores = np.concatenate([correlacion[:max_lag + 1], correlacion[-max_lag:]])
    i = int(np.argmax(valores))
    pico = float(valores[i])
    ruido = float(np.percentile(np.abs(valores), 99))
    confianza = pico / ruido if ruido > 0 else 0.0
    return int(lags[i]), pico, confianza


def medir_desfase(camara, audio, detalle=True):
    """Segundos que hay que RETRASAR el audio para pegarlo a la imagen.

    Positivo: la camara arranco antes, al audio le falta silencio adelante.
    Negativo: el audio arranco antes y hay que recortarle el principio.

    Corre dos veces, con envolvente RMS y logaritmica, y se queda con la de
    mayor confianza: no hay forma de saber de antemano cual de las dos va a
    separar mejor el pico y probarlas cuesta un par de FFT.
    """
    muestras_camara = leer_audio(camara)
    muestras_audio = leer_audio(audio)
    max_lag = int(round(BUSQUEDA_MAX_S * 1000.0 / HOP_MS))

    mejor = None
    for logaritmica in (False, True):
        envolvente_camara = envolvente(muestras_camara, logaritmica=logaritmica)
        envolvente_audio = envolvente(muestras_audio, logaritmica=logaritmica)
        tope = min(max_lag, len(envolvente_camara) + len(envolvente_audio) - 2)
        lag, pico, confianza = _correlacion(envolvente_camara, envolvente_audio, tope)
        if detalle:
            nombre = 'log' if logaritmica else 'rms'
            print(
                f'  correlacion ({nombre}): {lag * HOP_MS:+.0f} ms | pico {pico:.3f} | '
                f'confianza {confianza:.1f}',
                file=sys.stderr,
            )
        if mejor is None or confianza > mejor[2]:
            mejor = (lag, pico, confianza)

    lag, pico, confianza = mejor
    return lag * HOP_MS / 1000.0, pico, confianza


def argumentos_de_video(encoder):
    """Calidad de un archivo INTERMEDIO, no de una entrega.

    Lo que sale de aca se vuelve a encodear despues, al pegar y entregar, asi
    que se usa CALIDAD_MEZZANINE de config.py: lo que se busca es no perder
    nada visible, no un archivo chico. Con calidad de entrega en este paso se
    pagarian dos perdidas encadenadas.
    """
    preset = config.preset_de(encoder)
    calidad = config.CALIDAD_MEZZANINE
    if encoder == config.VIDEOTOOLBOX:
        return config.argumentos_videotoolbox(calidad)
    if encoder.endswith('_nvenc'):
        argumentos = [
            '-c:v', encoder, '-preset', preset, '-tune', 'hq',
            '-rc', 'vbr', '-cq', str(calidad), '-b:v', '0',
            '-spatial-aq', '1', '-aq-strength', '8',
        ]
    else:
        argumentos = ['-c:v', encoder, '-preset', preset, '-crf', str(calidad)]
    if 'h264' in encoder or encoder == 'libx264':
        # El perfil `high` es de H.264: un encoder HEVC lo rechaza.
        argumentos += ['-profile:v', 'high']
    return argumentos


def armar_filtro_audio(desfase_s):
    """El filtro que desplaza el audio, con el rate fijado antes de desplazar.

    Dos cosas que se midieron sobre esta maquina, con ffmpeg 9.0.1:

    1. `adelay=NS` y `atrim=start_sample=N` cuentan muestras al sample rate de
       ENTRADA del filtro, no al de salida. Calculando N contra 48000 fijo, con
       una fuente a otro rate el desplazamiento sale mal: en la prueba, un
       desfase real de -5,000 s aplicado asi sobre una pista de 44,1 kHz dejo
       el audio 465 ms corrido. Con OBS no se nota porque graba a 48 kHz. La
       solucion es `aresample` ANTES de desplazar: desde ahi las muestras que
       cuenta el filtro son las mismas que cuenta este calculo.

    2. NO se compensa el priming del encoder AAC. Restar 1024 muestras al
       desplazamiento tenia sentido cuando el encoder metia ese silencio al
       principio y el contenedor no lo declaraba. Hoy si lo declara y el
       decodificador lo saca solo, asi que restarlas mete el error en vez de
       sacarlo: medido sobre el archivo ya escrito, con el descuento el
       residual queda en +21 ms (que son esas 1024 muestras a 48 kHz) y sin el
       descuento queda en 0 ms, tanto en MKV como en MP4.
    """
    muestras = int(round(desfase_s * RATE_TRABAJO))
    if muestras > 0:
        return f'[1:a]aresample={RATE_TRABAJO},adelay=delays={muestras}S:all=1,apad[a]'
    if muestras < 0:
        return (f'[1:a]aresample={RATE_TRABAJO},atrim=start_sample={-muestras},'
                f'asetpts=PTS-STARTPTS,apad[a]')
    return f'[1:a]aresample={RATE_TRABAJO},apad[a]'


def muxear(camara, audio, salida, desfase_s, encoder, normalizar=False, ancho=1920, alto=1080, fps=30):
    """Imagen de la camara + audio desplazado, en un solo archivo.

    Sin --normalizar la imagen se COPIA: no se vuelve a encodear nada, que es
    mas rapido y no pierde un bit. Escalar siempre a 1080p30 tiene una razon: el
    fcpxml toma resolucion y fps del primer archivo de la timeline
    (`editar.py build` declara el formato del primer archivo). Por eso el
    re-encode se paga solo cuando hace falta. Si todas las partes ya
    comparten fps y resolucion, copiar da el mismo resultado sin perder nada;
    si la camara no coincide con el resto, se pide --normalizar.
    """
    filtro_audio = armar_filtro_audio(desfase_s)
    comando = [
        config.FFMPEG, '-y', '-hide_banner', '-v', 'error', '-stats',
        '-i', str(camara), '-i', str(audio),
    ]
    if normalizar:
        filtro_video = f'[0:v]scale={ancho}:{alto}:flags=lanczos,fps={fps},format=yuv420p[v]'
        comando += [
            '-filter_complex', f'{filtro_video};{filtro_audio}',
            '-map', '[v]', '-map', '[a]',
            *argumentos_de_video(encoder), '-pix_fmt', 'yuv420p',
            '-fps_mode', 'cfr', '-r', str(fps),
        ]
    else:
        comando += [
            '-filter_complex', filtro_audio,
            '-map', '0:v:0', '-map', '[a]',
            '-c:v', 'copy',
        ]
    comando += [
        '-c:a', 'aac', '-b:a', config.BITRATE_AUDIO, '-ar', str(RATE_TRABAJO), '-ac', '2',
        '-shortest', str(salida),
    ]
    resultado = correr(comando)
    if resultado.returncode != 0:
        raise RuntimeError(f'ffmpeg fallo al muxear:\n{resultado.stderr[-1500:]}')


def avisar_si_falta_audio(camara, audio, desfase_s):
    """Avisa si el audio se termina antes que la imagen.

    `apad` rellena con silencio hasta donde llegue el video y `-shortest` corta
    ahi: si el audio de OBS es mas corto que la toma de la camara, el final
    queda mudo y ffmpeg no dice una palabra. Eso se descubre mirando el archivo
    terminado, que es tarde.
    """
    largo_camara = duracion_de(camara)
    largo_audio = duracion_de(audio)
    if largo_camara is None or largo_audio is None:
        return
    sobra = largo_camara - (largo_audio + desfase_s)
    if sobra > 0.5:
        print(
            f'Ojo: el audio termina {sobra:.1f} s antes que la imagen. Ese final va a quedar '
            f'en silencio.',
            file=sys.stderr,
        )


def main():
    parser = argparse.ArgumentParser(
        description='Mide el desfase entre la imagen de una camara y el audio de OBS, y los junta.',
    )
    parser.add_argument('--camara', required=True, help='Archivo con la IMAGEN buena')
    parser.add_argument('--audio', required=True, help='Archivo con el AUDIO bueno')
    parser.add_argument(
        '--salida',
        help='Archivo a escribir (.mkv), dentro de la carpeta de trabajo del video '
             '(workspace/editar/<slug>/). Sin esto solo se mide, que es el modo barato',
    )
    parser.add_argument(
        '--solo-medir', action='store_true',
        help='Mide y no escribe nada, aunque se haya pasado --salida',
    )
    parser.add_argument(
        '--normalizar', action='store_true',
        help='Re-encodea la imagen a --ancho x --alto y fps constante. '
             'Usarlo cuando la camara tiene otro fps o resolucion que el resto de las partes: '
             'el fcpxml de editar.py build toma el formato del primer archivo. Sin esto se copia '
             'tal cual',
    )
    parser.add_argument('--ancho', type=int, default=1920, help='Ancho al normalizar. Valor de partida')
    parser.add_argument('--alto', type=int, default=1080, help='Alto al normalizar. Valor de partida')
    parser.add_argument('--fps', type=int, default=30, help='Fotogramas por segundo al normalizar. Valor de partida')
    parser.add_argument('--cpu', action='store_true', help='Fuerza libx264 al normalizar')
    parser.add_argument('--forzar', action='store_true', help='Pisa la salida si ya existe')
    args = parser.parse_args()

    camara, audio = Path(args.camara), Path(args.audio)
    for etiqueta, archivo in (('--camara', camara), ('--audio', audio)):
        if not archivo.exists():
            print(f'No existe el archivo de {etiqueta}: {archivo}', file=sys.stderr)
            return 1
    try:
        config.exigir_ffmpeg()
    except RuntimeError as error:
        print(str(error), file=sys.stderr)
        return 1

    escribir = bool(args.salida) and not args.solo_medir
    salida = Path(args.salida) if args.salida else None
    if escribir:
        fuera = validar_salida(salida)
        if fuera:
            print(fuera, file=sys.stderr)
            return 1
        # Los originales no se pisan nunca, ni por un error de tipeo.
        for archivo in (camara, audio):
            if salida.resolve() == archivo.resolve():
                print(f'La salida es uno de los originales: {archivo}', file=sys.stderr)
                return 1
        if salida.exists() and not args.forzar:
            print(f'Ya existe {salida}. Borrarlo o usar --forzar.', file=sys.stderr)
            return 1
        salida.parent.mkdir(parents=True, exist_ok=True)

    print(f'camara: {camara.name}', file=sys.stderr)
    print(f'audio : {audio.name}', file=sys.stderr)
    try:
        desfase, pico, confianza = medir_desfase(camara, audio)
    except RuntimeError as error:
        print(str(error), file=sys.stderr)
        return 1

    quien = 'la camara arranco antes' if desfase > 0 else 'el audio arranco antes'
    aviso = '' if confianza >= CONFIANZA_MINIMA else '  << match debil: revisar antes de usarlo'
    print(f'desfase {desfase * 1000:+.0f} ms ({quien}) | pico {pico:.3f} | confianza {confianza:.1f}{aviso}')

    if not escribir:
        if args.salida and args.solo_medir:
            print('--solo-medir: no se escribe nada.', file=sys.stderr)
        print(f'DESFASE_MS={desfase * 1000:+.0f}')
        return 0

    if confianza < CONFIANZA_MINIMA:
        print(
            f'La confianza es {confianza:.1f} y el minimo es {CONFIANZA_MINIMA:.1f}. Muxear con '
            f'esto deja el audio corrido: revisar que los dos archivos sean de la misma toma.',
            file=sys.stderr,
        )
        return 1

    avisar_si_falta_audio(camara, audio, desfase)
    encoder = config.encoder_de_video(forzar='libx264' if args.cpu else None) if args.normalizar else 'copy'
    if args.normalizar:
        print(f'muxeando con {encoder} a {args.ancho}x{args.alto} @ {args.fps} ...', file=sys.stderr)
    else:
        print('muxeando, copiando la imagen tal cual ...', file=sys.stderr)
    try:
        muxear(camara, audio, salida, desfase, encoder,
               args.normalizar, args.ancho, args.alto, args.fps)
    except RuntimeError as error:
        print(str(error), file=sys.stderr)
        return 1

    # La re-medicion es el paso que convierte una correccion en un hecho: se
    # mide el archivo ya escrito contra el audio de la camara, que es el que
    # viene pegado a la imagen.
    print('verificando sobre el archivo ya escrito ...', file=sys.stderr)
    residual, _, confianza_residual = medir_desfase(camara, salida, detalle=False)
    estado = 'OK' if abs(residual) <= RESIDUAL_MAXIMO else 'REVISAR'
    print(f'residual {residual * 1000:+.0f} ms (confianza {confianza_residual:.1f}) -> {estado}')
    print(f'salida: {salida}', file=sys.stderr)
    print(f'DESFASE_MS={desfase * 1000:+.0f}')
    return 0 if abs(residual) <= RESIDUAL_MAXIMO else 1


if __name__ == '__main__':
    sys.exit(main())
