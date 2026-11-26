#!/usr/bin/env python3
"""
Los ruidos sin palabras: golpes en la mesa, clics, un ruido suelto.

El detector de silencios corta por nivel de audio. Un golpe o un clic pasan el
umbral (-30 dB) y no son silencio, asi que entre dos silencios largos quedan
como destellos de 0,1 a 0,3 s que sobreviven al corte. En el video del
07/10/2026 se cortaron a mano siete de esos en la segunda tanda.

Este modulo los encuentra y los confirma. No decide nada de contenido: un ruido
confirmado es sonido sin una sola palabra, y cortarlo no se lleva nada dicho.

DOS PASOS, Y EL SEGUNDO NO ES OPCIONAL:

1. Candidatos. Cada tramo con sonido (lo que queda entre dos silencios) donde
   la transcripcion no ubica ninguna palabra.
2. Confirmacion. Cada candidato se vuelve a transcribir SOLO, con un margen
   chico (config.MARGEN_RUIDO). Es ruido recien si ahi no aparece ninguna
   palabra.

El paso 2 existe porque Whisper a veces corre el tiempo de una palabra cerca de
un segundo. Medido el 07/10/2026: en la segunda tanda, "Despues," figuraba en
478,6 s y el sonido real estaba en 477,37-477,80. Por los tiempos de Whisper
ese tramo era "sonido sin palabras", y cortarlo se hubiera llevado la palabra.
Transcribiendo el recorte solo, la palabra aparece y el candidato se descarta.

Los recortes se transcriben todos juntos en un solo WAV, separados por
SEPARACION segundos de silencio digital: cargar el modelo una vez por candidato
costaria mas que la transcripcion entera. La transcripcion la hace el unico
transcriptor del sistema (tools/transcribir/), invocado como subproceso.

Que el corte de un ruido se lleve tambien los silencios de al lado lo resuelve
cortes_de_ruido(): el ruido y sus dos silencios salen como un solo corte, con
el margen de siempre junto a la palabra de cada lado.

Lo usa editar.py: `analyze --ruidos` detecta y confirma (es el paso caro, una
vez) y `build` corta lo confirmado, igual que los silencios.
"""

import json
import subprocess
import sys
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import config  # noqa: E402

FRECUENCIA_RECORTES = 16000
"""Hz del WAV de recortes. Es la frecuencia con la que trabaja Whisper: darle
otra solo agrega una conversion."""

SEPARACION = 3.0
"""Segundos de silencio digital entre dos recortes del WAV.

Valor elegido el 08/10/2026, no medido como umbral. Tiene que superar dos
cosas: el corrimiento de ~1 s que se vio en los tiempos de Whisper (una palabra
corrida no puede caer mas cerca del recorte vecino que del suyo) y los 2 s de
silencio minimo con que el filtro de voz de faster-whisper separa un fragmento
del siguiente. Con 3 s cada recorte es un fragmento propio y una palabra se
asigna al recorte mas cercano sin ambiguedad.
"""


def _correr(comando):
    return subprocess.run(comando, capture_output=True)


def candidatos(silencios, palabras, duracion):
    """Los tramos con sonido donde la transcripcion no ubica ninguna palabra.

    El sonido es el complemento de los silencios sobre [0, duracion]. Un tramo
    es candidato si ninguna palabra lo toca, sin tolerancia: agregar una seria
    inventar un numero, y el que se equivoca de mas lo atrapa la confirmacion.

    Devuelve [{inicio, fin, duracion}] ordenados.
    """
    sonidos = []
    cursor = 0.0
    for silencio in sorted(silencios, key=lambda s: s['inicio']):
        if silencio['inicio'] > cursor:
            sonidos.append((cursor, silencio['inicio']))
        cursor = max(cursor, silencio['fin'])
    if cursor < duracion:
        sonidos.append((cursor, duracion))

    encontrados = []
    for inicio, fin in sonidos:
        if fin - inicio <= 0:
            continue
        tocado = any(p['inicio'] < fin and p['fin'] > inicio for p in palabras)
        if not tocado:
            encontrados.append({
                'inicio': round(inicio, 3),
                'fin': round(fin, 3),
                'duracion': round(fin - inicio, 3),
            })
    return encontrados


def _recorte_pcm(ruta, inicio, fin):
    """El audio de [inicio, fin] del original como PCM mono de 16 bits."""
    comando = [
        config.FFMPEG, '-v', 'error', '-ss', f'{inicio:.3f}', '-t', f'{fin - inicio:.3f}',
        '-i', str(ruta), '-vn', '-map', '0:a:0',
        '-ac', '1', '-ar', str(FRECUENCIA_RECORTES), '-f', 's16le', '-',
    ]
    resultado = _correr(comando)
    if resultado.returncode != 0:
        detalle = (resultado.stderr or b'').decode('utf-8', 'replace').strip()[-400:]
        raise RuntimeError(f'ffmpeg no pudo recortar {ruta} en [{inicio:.2f}, {fin:.2f}]:\n{detalle}')
    return resultado.stdout


def armar_wav(ruta, candidatos_, margen, destino):
    """El WAV con todos los recortes, y donde cae cada uno adentro de el.

    Cada recorte va con `margen` segundos de cada lado, acotado al archivo.
    Devuelve [(posicion_inicio, posicion_fin)] en segundos del WAV, uno por
    candidato, en el mismo orden.
    """
    silencio = b'\x00\x00' * int(SEPARACION * FRECUENCIA_RECORTES)
    posiciones = []
    cursor = SEPARACION
    with wave.open(str(destino), 'wb') as salida:
        salida.setnchannels(1)
        salida.setsampwidth(2)
        salida.setframerate(FRECUENCIA_RECORTES)
        salida.writeframes(silencio)
        for candidato in candidatos_:
            desde = max(0.0, candidato['inicio'] - margen)
            hasta = candidato['fin'] + margen
            pcm = _recorte_pcm(ruta, desde, hasta)
            largo = len(pcm) / 2 / FRECUENCIA_RECORTES
            posiciones.append((cursor, cursor + largo))
            salida.writeframes(pcm)
            salida.writeframes(silencio)
            cursor += largo + SEPARACION
    return posiciones


def transcribir_wav(transcriptor, wav, destino_json, modelo, idioma):
    """Las palabras que el transcriptor oye en el WAV de recortes.

    Corre tools/transcribir/transcribir.py. Cuando no oye nada, ese tool sale
    con codigo 1 y el mensaje "No salio texto", sin escribir el JSON: aca ese
    caso es un resultado (ningun recorte tiene palabras), no un fallo, y se
    distingue por el mensaje. Cualquier otro fallo corta con el detalle.
    """
    if Path(destino_json).exists():
        Path(destino_json).unlink()
    comando = [
        sys.executable, str(transcriptor), str(wav),
        '--palabras', '--json', str(destino_json), '--idioma', idioma,
    ]
    if modelo:
        comando += ['--modelo', modelo]
    resultado = subprocess.run(comando, capture_output=True, text=True,
                               encoding='utf-8', errors='replace')
    if resultado.returncode != 0 or not Path(destino_json).exists():
        if 'No salio texto' in (resultado.stderr or ''):
            return []
        raise RuntimeError(
            f'La transcripcion de los recortes de ruido fallo (codigo {resultado.returncode}):\n'
            f'{(resultado.stderr or "").strip()[-800:]}',
        )
    datos = json.loads(Path(destino_json).read_text(encoding='utf-8'))
    palabras = []
    for segmento in datos.get('segmentos') or []:
        for palabra in segmento.get('palabras') or []:
            texto = str(palabra.get('texto', '')).strip()
            if texto:
                palabras.append({
                    'inicio': float(palabra['inicio']),
                    'fin': float(palabra['fin']),
                    'texto': texto,
                })
    return palabras


def asignar(palabras, posiciones):
    """Cada palabra al recorte mas cercano a su punto medio.

    Con SEPARACION segundos entre recortes, una palabra corrida hasta la mitad
    de la separacion sigue cayendo en el suyo.
    """
    oidas = [[] for _ in posiciones]
    for palabra in palabras:
        medio = (palabra['inicio'] + palabra['fin']) / 2
        distancias = [
            0.0 if desde <= medio <= hasta else min(abs(medio - desde), abs(medio - hasta))
            for desde, hasta in posiciones
        ]
        if not distancias:
            continue
        elegido = min(range(len(distancias)), key=distancias.__getitem__)
        oidas[elegido].append(palabra['texto'])
    return oidas


def confirmar(ruta, candidatos_, carpeta, sufijo, transcriptor, modelo=None,
              idioma=None, margen=None):
    """Separa los candidatos en ruidos confirmados y descartados.

    Deja en la carpeta de trabajo el WAV de recortes y su transcripcion
    (ruidos<sufijo>.wav y .json), para poder escuchar un recorte dudoso.

    Devuelve (confirmados, descartados). Un descartado lleva en "oido" lo que
    el transcriptor escucho en su recorte, para que el reporte diga por que no
    se corto.
    """
    if not candidatos_:
        return [], []
    margen = config.MARGEN_RUIDO if margen is None else margen
    idioma = idioma or config.IDIOMA_TRANSCRIPCION
    wav = Path(carpeta) / f'ruidos{sufijo}.wav'
    destino_json = Path(carpeta) / f'ruidos{sufijo}.json'
    posiciones = armar_wav(ruta, candidatos_, margen, wav)
    palabras = transcribir_wav(transcriptor, wav, destino_json, modelo, idioma)
    oidas = asignar(palabras, posiciones)

    confirmados, descartados = [], []
    for candidato, oido in zip(candidatos_, oidas):
        if oido:
            descartados.append(dict(candidato, oido=' '.join(oido)))
        else:
            confirmados.append(dict(candidato))
    return confirmados, descartados


def cortes_de_ruido(confirmados, silencios, duracion, padding_de):
    """Los rangos a sacar por cada ruido confirmado, silencios de al lado incluidos.

    Un ruido esta entre dos silencios. Cortar solo el ruido dejaria, de cada
    silencio vecino, el margen que el detector de silencios deja junto a lo que
    suena: dos pedazos de aire de 0,12 s pegados entre si. Por eso el corte va
    desde donde arranca el corte del silencio anterior hasta donde termina el
    del siguiente, y se fusiona con los dos: queda un solo corte, con el margen
    de siempre junto a la palabra de cada lado.

    Contra un borde del archivo no hay palabra que proteger, asi que ahi el
    corte llega al borde. `padding_de(inicio)` es el margen que le toca a un
    silencio segun donde arranca (silencios.padding_de con la zona del
    archivo), el mismo que usa el corte de silencios.
    """
    ordenados = sorted(silencios, key=lambda s: s['inicio'])
    rangos = []
    for ruido in confirmados:
        anterior = None
        siguiente = None
        for silencio in ordenados:
            if silencio['fin'] <= ruido['inicio'] + 1e-3:
                anterior = silencio
            elif silencio['inicio'] >= ruido['fin'] - 1e-3 and siguiente is None:
                siguiente = silencio
        if anterior is None:
            desde = 0.0
        else:
            desde = anterior['inicio'] + padding_de(anterior['inicio'])
            if anterior['inicio'] <= 1e-3:
                desde = 0.0
        if siguiente is None:
            hasta = float(duracion)
        else:
            hasta = siguiente['fin'] - padding_de(siguiente['inicio'])
            if siguiente['fin'] >= duracion - 1e-3:
                hasta = float(duracion)
        # Un silencio vecino mas corto que dos margenes deja desde > inicio:
        # en ese caso se corta al menos el ruido mismo.
        desde = min(desde, ruido['inicio'])
        hasta = max(hasta, ruido['fin'])
        rangos.append([round(desde, 3), round(hasta, 3)])
    return rangos
