#!/usr/bin/env python3
"""
Detecta los silencios de un video por NIVEL DE AUDIO, sobre el archivo entero.

Es lo que permite editar un video largo sin transcribirlo: ffmpeg decodifica el
audio una vez y reporta cada tramo que se queda por debajo del umbral. Para un
video de veinticinco minutos ese es el camino barato; exigir una transcripcion
con tiempos por palabra antes de poder sacar una pausa seria cambiarlo por el
caro.

No se pisa con clips/montar.py, que tambien saca silencios. Ahi el silencio se
mide como HUECO ENTRE PALABRAS de la transcripcion, porque un clip vertical ya
viene transcrito para subtitularlo. Son dos formas distintas de medir la misma
palabra, no una capacidad duplicada.

Este modulo detecta y aplica el padding. No decide nada mas: fusionar estos
tramos con los cortes que alguien marco a mano, y calcular que queda, es trabajo
de editar.py, que es el unico que ve las dos cosas juntas.

Uso como CLI (depuracion; no escribe nada si no se le pide):
    python silencios.py <video>
    python silencios.py <video> --json silencios.json
    python silencios.py <video> --umbral-db -28 --minimo 0.25 --pad 0.05
"""

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, 'reconfigure'):
        _stream.reconfigure(encoding='utf-8')

# El tool es una carpeta plana: con esto `config` se resuelve igual corriendo
# este archivo suelto que importandolo desde editar.py.
sys.path.insert(0, str(Path(__file__).resolve().parent))

try:
    import config  # noqa: E402
except ModuleNotFoundError as fallo:
    raise ModuleNotFoundError(
        f'Falta config.py en {Path(__file__).resolve().parent}. Tiene que definir '
        'UMBRAL_DB, DURACION_MINIMA, PAD, PAD_PRIMER_MINUTO y ZONA_PRIMER_MINUTO.',
    ) from fallo

_FALTAN = [nombre for nombre in ('UMBRAL_DB', 'DURACION_MINIMA', 'PAD', 'PAD_PRIMER_MINUTO',
                                 'ZONA_PRIMER_MINUTO', 'exigir_ffmpeg')
           if not hasattr(config, nombre)]
if _FALTAN:
    raise ImportError(
        f'config.py no define {", ".join(_FALTAN)}. Esos son los nombres que este modulo '
        'espera; si cambiaron, se cambian en los dos lados.',
    )

# Los umbrales no se redefinen aca: se leen. Un numero de criterio tiene un solo
# lugar donde se toca, y es config.py.
UMBRAL_DB = config.UMBRAL_DB
DURACION_MINIMA = config.DURACION_MINIMA
PAD = config.PAD
PAD_PRIMER_MINUTO = config.PAD_PRIMER_MINUTO
ZONA_PRIMER_MINUTO = config.ZONA_PRIMER_MINUTO


def _correr(comando):
    return subprocess.run(comando, capture_output=True, text=True, encoding='utf-8', errors='replace')


def duracion_de(video):
    """Duracion del contenedor, en segundos.

    Chequea el returncode y nombra el archivo: sin eso, cuando ffprobe falla,
    el json.loads que viene despues revienta con un error que no dice cual de
    los archivos de la linea de comandos era.
    """
    config.exigir_ffmpeg()
    salida = _correr([
        config.FFPROBE, '-v', 'error', '-show_entries', 'format=duration',
        '-of', 'csv=p=0', str(video),
    ])
    if salida.returncode != 0:
        raise RuntimeError(f'ffprobe no pudo leer {video}:\n{(salida.stderr or "").strip()[-500:]}')
    try:
        return float(salida.stdout.strip())
    except ValueError:
        raise RuntimeError(
            f'ffprobe no devolvio una duracion para {video}. El contenedor puede estar '
            'incompleto: se puede revisar a mano con `ffprobe <archivo>`.',
        ) from None


def pistas_de_audio(video):
    """Indices de las pistas de audio del archivo.

    Sirve para avisar temprano que un archivo mudo no va a tener silencios que
    detectar: sin esto, "sin audio" y "sin pausas" se ven exactamente igual.
    Cual de varias pistas trae la voz lo decide `elegir_pista` de
    clips/montar.py, que lo mide por volumen; aca no se reimplementa.
    """
    config.exigir_ffmpeg()
    salida = _correr([
        config.FFPROBE, '-v', 'error', '-select_streams', 'a',
        '-show_entries', 'stream=index', '-of', 'csv=p=0', str(video),
    ])
    if salida.returncode != 0:
        raise RuntimeError(
            f'ffprobe no pudo leer las pistas de {video}:\n{(salida.stderr or "").strip()[-500:]}',
        )
    return [linea.strip() for linea in salida.stdout.split() if linea.strip()]


def detectar(video, umbral_db=UMBRAL_DB, duracion_minima=DURACION_MINIMA, pista=None, avisar=True):
    """Los silencios del archivo entero, como [{inicio, fin, duracion}] en segundos.

    Es un pase completo de decodificacion de audio: en un video largo es el
    gasto mas caro del analisis, y por eso editar.py lo corre una vez y guarda
    el resultado en el workfile.

    Dos cosas que parecen detalle y no lo son:

    1. El parseo va EN ORDEN DE APARICION (start -> end), no juntando dos listas
       por indice. Si el audio arranca en silencio, ffmpeg reporta
       `silence_start: -0.017`, NEGATIVO; un regex de solo digitos lo perdia,
       todos los pares se corrian un lugar y los silencios salian invertidos
       (fin antes que inicio). El motor los descartaba por invalidos y el
       archivo quedaba sin un solo corte, sin aviso. Pasa en cualquier archivo
       remuxeado con delay de audio.
    2. Un `start` sin su `end` se descarta: es un silencio abierto, del que no
       se sabe donde termina. Cuidado con la conclusion facil de que "la cola
       muerta del final no se corta por esta via": medido el 20/09/2026 con
       ffmpeg 9.0.1, el silencio final SI se cierra con un `silence_end` en el
       ultimo instante del archivo, asi que la cola vuelve como un silencio mas
       y se recorta. El descarte queda como red para el caso en que no cierre.
    """
    config.exigir_ffmpeg()
    if not pistas_de_audio(video):
        raise RuntimeError(
            f'{video} no tiene pista de audio: no hay silencios que detectar. '
            'Si el audio quedo en otro archivo, sincronizarlo primero.',
        )

    # -v info y no -v error como en el resto del estudio: silencedetect escribe sus
    # marcas en el log de nivel info. Bajarlo devuelve cero silencios siempre, y
    # eso se lee igual que un archivo sin pausas.
    comando = [config.FFMPEG, '-hide_banner', '-nostats', '-v', 'info', '-vn', '-i', str(video)]
    if pista is not None:
        comando += ['-map', f'0:a:{pista}']
    comando += [
        '-af', f'silencedetect=noise={umbral_db}dB:d={duracion_minima}',
        '-f', 'null', '-',
    ]
    salida = _correr(comando)
    if salida.returncode != 0:
        raise RuntimeError(
            f'ffmpeg fallo detectando silencios en {video}:\n{(salida.stderr or "").strip()[-800:]}',
        )

    eventos = re.findall(r'silence_(start|end):\s*(-?[\d.]+)', salida.stderr or '')

    silencios = []
    inicio = None
    for tipo, valor in eventos:
        # El clampeo a cero es lo que deja entrar el silencio inicial negativo
        # en vez de descartarlo.
        instante = max(0.0, float(valor))
        if tipo == 'start':
            inicio = instante
        else:
            if inicio is None:
                inicio = 0.0  # el audio ya venia en silencio desde el arranque
            if instante > inicio:
                silencios.append({
                    'inicio': inicio,
                    'fin': instante,
                    'duracion': instante - inicio,
                })
            inicio = None

    if avisar and not silencios:
        # Cero silencios y un log que cambio de formato se ven identicos desde
        # aca, asi que se dice en voz alta en vez de devolver una lista vacia
        # como si fuera un resultado cualquiera.
        print(
            f'Cero silencios en {video} con noise={umbral_db}dB:d={duracion_minima}. '
            'Puede ser material sin pausas, un umbral demasiado bajo para el ruido de fondo, '
            'o que ffmpeg haya cambiado el formato de su log. Para verlo a mano:\n'
            f'  ffmpeg -vn -i "{video}" -af silencedetect=noise={umbral_db}dB:d={duracion_minima} -f null -',
            file=sys.stderr,
        )
    return silencios


def padding_de(inicio, zona_apretada=ZONA_PRIMER_MINUTO, pad=PAD, pad_apretado=PAD_PRIMER_MINUTO):
    """Cuanto aire se le deja a un silencio, segun donde arranca en el archivo.

    El padding apretado recorta MAS, no menos: de cada silencio se saca
    `duracion - 2 * padding`. Con los valores de partida, un silencio de 0.4 s
    pierde 0.16 s en el cuerpo y 0.30 s en la zona apretada.

    La zona es un parametro y no "los primeros 60 segundos de cualquier cosa":
    asi la regla se aplicaria al primer minuto de CADA archivo del timeline,
    aunque ese archivo fuera el cuerpo o el cierre. Quien sabe que
    rol cumple cada archivo es editar.py, asi que lo pasa; con `zona_apretada=0`
    la regla queda apagada y todo el archivo usa el padding normal.
    """
    return pad_apretado if inicio < zona_apretada else pad


def tramos_a_cortar(silencios, duracion, zona_apretada=ZONA_PRIMER_MINUTO, pad=PAD,
                    pad_apretado=PAD_PRIMER_MINUTO):
    """Los silencios convertidos en rangos [inicio, fin] a sacar, ya con padding.

    Devuelve los rangos ordenados y acotados a [0, duracion]. No los fusiona ni
    los mezcla con cortes manuales: eso lo hace editar.py, que es el unico que
    ve las dos listas y el que decide que queda.

    Un silencio mas corto que el doble del padding desaparece entero aca. Ese, y
    no DURACION_MINIMA, es el minimo efectivo que termina recortandose.

    Contra el borde del archivo no se deja aire. El margen existe para no comer
    el final o el arranque de la palabra de al lado, y entre el borde y un
    silencio que arranca (o termina) a menos de un margen de el no hay palabra
    que proteger. Antes ese aire quedaba como un tramo suelto: en el video del
    07/10/2026, un silencio que arrancaba en 0,0 dejo 0,12 s al principio de la
    tanda.
    """
    cortes = []
    for silencio in sorted(silencios, key=lambda s: s['inicio']):
        aire = padding_de(silencio['inicio'], zona_apretada, pad, pad_apretado)
        desde = max(0.0, silencio['inicio'] + aire)
        hasta = min(duracion, silencio['fin'] - aire)
        if silencio['inicio'] <= aire:
            desde = 0.0
        if silencio['fin'] >= duracion - aire:
            hasta = duracion
        if hasta > desde:
            cortes.append([round(desde, 3), round(hasta, 3)])
    return cortes


def formato_corto(segundos):
    """M:SS, que es como se lee un tiempo en un reporte."""
    return f'{int(segundos // 60)}:{int(segundos % 60):02d}'


def resumen(silencios, duracion, cortes=None):
    """El reporte legible: cuanto hay, cuanto se saca y donde estan los mas largos."""
    if not silencios:
        return 'No se detectaron silencios.'

    total = sum(silencio['duracion'] for silencio in silencios)
    lineas = [
        f'Silencios detectados: {len(silencios)}',
        f'Tiempo en silencio: {formato_corto(total)} ({total / duracion * 100:.1f}% '
        f'de {formato_corto(duracion)})',
    ]
    if cortes is not None:
        recorte = sum(fin - inicio for inicio, fin in cortes)
        lineas += [
            f'Se recorta: {formato_corto(recorte)} en {len(cortes)} tramo(s) '
            f'({recorte / duracion * 100:.1f}%)',
            f'Queda: {formato_corto(duracion - recorte)}',
        ]
    lineas += ['', 'Los 5 mas largos:']
    for silencio in sorted(silencios, key=lambda s: s['duracion'], reverse=True)[:5]:
        lineas.append(
            f'  {formato_corto(silencio["inicio"])} - {formato_corto(silencio["fin"])} '
            f'({silencio["duracion"]:.2f}s)',
        )
    return '\n'.join(lineas)


def main():
    parser = argparse.ArgumentParser(
        description='Detecta los silencios de un video por nivel de audio.',
    )
    parser.add_argument('video', help='Ruta al video o audio')
    parser.add_argument('--umbral-db', type=float, default=UMBRAL_DB,
                        help=f'dB por debajo de los cuales hay silencio (default: {UMBRAL_DB})')
    parser.add_argument('--minimo', type=float, default=DURACION_MINIMA,
                        help=f'Duracion minima para contar como silencio (default: {DURACION_MINIMA})')
    parser.add_argument('--pad', type=float, default=PAD,
                        help=f'Aire que queda a cada lado del corte (default: {PAD})')
    parser.add_argument('--pad-primer-minuto', type=float, default=PAD_PRIMER_MINUTO,
                        help=f'Aire en la zona apretada (default: {PAD_PRIMER_MINUTO})')
    parser.add_argument('--zona-apretada', type=float, default=ZONA_PRIMER_MINUTO,
                        help=f'Hasta que segundo rige el aire apretado; 0 lo apaga '
                             f'(default: {ZONA_PRIMER_MINUTO})')
    parser.add_argument('--pista', type=int, default=None,
                        help='Indice de pista de audio. Sin esto la elige ffmpeg')
    parser.add_argument('--json', dest='json_salida', default=None,
                        help='Escribe el detalle a este archivo')
    parser.add_argument('--slug', default=None,
                        help='En vez de --json, deja silencios.json en la carpeta de trabajo del video')
    args = parser.parse_args()

    video = Path(args.video)
    if not video.exists():
        print(f'No existe el archivo: {video}', file=sys.stderr)
        return 1

    try:
        duracion = duracion_de(video)
        silencios = detectar(video, args.umbral_db, args.minimo, args.pista)
    except RuntimeError as fallo:
        print(fallo, file=sys.stderr)
        return 1

    cortes = tramos_a_cortar(
        silencios, duracion, args.zona_apretada, args.pad, args.pad_primer_minuto,
    )
    print(resumen(silencios, duracion, cortes))

    destino = Path(args.json_salida) if args.json_salida else None
    if destino is None and args.slug:
        destino = Path(config.carpeta_trabajo(args.slug)) / 'silencios.json'
    if destino:
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(
            json.dumps(
                {
                    'video': str(video.resolve()),
                    'duracion': round(duracion, 3),
                    'parametros': {
                        'umbral_db': args.umbral_db,
                        'duracion_minima': args.minimo,
                        'pad': args.pad,
                        'pad_primer_minuto': args.pad_primer_minuto,
                        'zona_apretada': args.zona_apretada,
                        'pista': args.pista,
                    },
                    'silencios': [
                        {clave: round(valor, 3) for clave, valor in silencio.items()}
                        for silencio in silencios
                    ],
                    'cortes': cortes,
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding='utf-8',
        )
        print(f'\nDetalle en {destino}', file=sys.stderr)
    return 0


if __name__ == '__main__':
    sys.exit(main())
