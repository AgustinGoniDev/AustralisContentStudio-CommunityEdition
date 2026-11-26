#!/usr/bin/env python3
"""
Los numeros y las rutas del motor de edicion del video largo.

Estan en un archivo aparte por una razon concreta: son criterio, no
implementacion. Un umbral de silencio se cambia despues de mirar diez videos,
no despues de leer el codigo que lo usa. Tenerlos juntos y anotados con su
origen permite discutir el criterio sin abrir el motor, y permite que la
proxima persona sepa cual valor esta medido y cual es de partida.

Casi todo lo de aca esta marcado como "valor de partida". Eso significa: es un
numero que ya funciono durante meses, pero NO se midio con material
propio. Arrancar de un numero validado es mejor que arrancar de uno
inventado, y se reemplaza en cuanto haya medicion propia.

Cada umbral se puede pisar con una variable de entorno, sin tocar el archivo.
Eso es lo que permite una corrida agresiva puntual sin ensuciar el default.

Lo importan: silencios.py, ruidos.py, parches.py, empalmes.py, editar.py, pegar.py, ensamblar.py,
ritmo.py.
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import studio_config  # noqa: E402  la raiz, config.json y las carpetas de esta maquina


def _entorno_float(nombre, default):
    """Lee un umbral del entorno, o devuelve el default si no esta o es basura.

    Nunca falla: un valor mal escrito en el entorno vuelve al default en vez de
    tumbar el motor a mitad de un render. El costo de esa decision es que un
    typo pasa desapercibido, y por eso `resumen_de_umbrales()` imprime los
    valores efectivos: es ahi donde se ve si el override tomo o no.
    """
    crudo = os.environ.get(nombre)
    if crudo in (None, ''):
        return default
    try:
        return float(crudo)
    except ValueError:
        return default


# ---------------------------------------------------------------------------
# Silencios
# ---------------------------------------------------------------------------
# Los cuatro numeros que gobiernan todo el motor.
#
# TRAMPA, y es la que mas confunde: el silencio minimo que se recorta NO es
# DURACION_MINIMA. Lo que se saca es el silencio menos el margen de los dos
# lados, o sea DURACION_MINIMA - 2 * PAD. Con los defaults de abajo
# queda 0.4 - 0.24 = 0.16 s en el cuerpo, y 0.4 - 0.10 = 0.30 s en la zona de
# margen apretado. Consecuencia contraintuitiva: donde el margen es mas chico
# se recorta MAS, no menos. Un silencio mas corto que dos margenes se descarta
# entero.

UMBRAL_DB = _entorno_float('EDITAR_SILENCIO_DB', -30.0)
"""dB por debajo de los cuales silencedetect considera que no hay voz.

Valor de partida, hasta medir con material propio. Venia de -35 y se bajo a -30,
que es mas agresivo: a -35 pasaban por silencio solo los tramos muy limpios.
"""

DURACION_MINIMA = _entorno_float('EDITAR_SILENCIO_MIN', 0.4)
"""Segundos que tiene que durar un hueco para contar como silencio.

Valor de partida, hasta medir con material propio, y el unico que trae
historial completo: 0.7 -> 0.4 (14/04/2026, agresivo) -> 0.5 (27/06/2026) ->
0.4 (26/07/2026, revertido). Se volvio a 0.4 porque con 0.5 quedaba mucho
espacio y se escuchaba la respiracion. No se midio sobre material
propio: el numero queda abierto, pero el camino ya recorrido dice que el
rango util esta entre 0.4 y 0.5, no mas arriba.
"""

PAD = _entorno_float('EDITAR_SILENCIO_MARGEN', 0.12)
"""Segundos que se dejan de aire a cada lado del silencio recortado.

Valor de partida, hasta medir con material propio. Sin margen, el corte come el
final de la palabra anterior: el tiempo que reporta silencedetect es donde deja
de haber energia, no donde termina el sonido.
"""

PAD_PRIMER_MINUTO = _entorno_float('EDITAR_SILENCIO_MARGEN_INTRO', 0.05)
"""Margen apretado para la zona donde el ritmo tiene que ser mas seco.

Valor de partida, hasta medir con material propio. Ver la trampa de arriba: margen
mas chico significa recorte MAS agresivo en esa zona.
"""

ZONA_PRIMER_MINUTO = _entorno_float('EDITAR_INTRO_DURACION', 60.0)
"""Hasta que segundo se aplica el margen apretado.

Valor de partida, hasta medir con material propio, y el mas discutible de los
cinco. Tomada literal, la regla "los primeros 60 segundos DEL ARCHIVO" tiene
dos agujeros: en un timeline de varios archivos, el primer minuto de
CADA archivo recibe el margen apretado aunque ese archivo sea el cuerpo o el
cierre; y si la intro se grabo larga dentro del mismo archivo, lo que pasa del
minuto 1 ya recibe margen normal aunque siga siendo intro.

Por eso quien consuma esto decide la zona por ROL EXPLICITO del archivo, y usa
este numero solo como default cuando el rol no se declaro.
"""


# ---------------------------------------------------------------------------
# Empalmes refinados (empalmes.py)
# ---------------------------------------------------------------------------
# No son el default del motor: se piden por archivo en cortes.json con
# "refinar" (ver empalmes.py y editar.py, resolver_tramos). Sin esa clave el
# motor corta como siempre, con PAD. Los niveles de edicion de YouTube los piden
# explicitamente; el resto de los consumidores del motor no cambia.
#
# Todos medidos el 02/11/2026 sobre dos grabaciones propias del mismo dia, el
# cuerpo y la intro de "construis con IA" (2560x1440 a 60 fps, OBS). Con el PAD
# de 0,12 la pausa que quedaba en cada empalme era de 0,17 s, mas corta que sus
# pausas naturales, y los cortes le sonaban bruscos ("cortes no bruscos" fue su
# pedido). Con 0,20 y el refinado la pausa mediana quedo en unos 0,33 s y
# ningun corte cayo sobre sonido. Las dos entregas las aprobo.

MARGEN_REFINADO = _entorno_float('EDITAR_SILENCIO_MARGEN_REFINADO', 0.20)
"""Margen de silencio cuando cortes.json pide "refinar" y no dice "margen".

Medido el 02/11/2026 (ver arriba): reemplaza a PAD solo en esos archivos. Es el
EDITAR_SILENCIO_MARGEN=0.20 con que se cortaron el cuerpo y la intro aprobados.
"""

REFINAR_SONIDO_DB = _entorno_float('EDITAR_REFINAR_SONIDO_DB', -48.0)
"""dBFS (RMS en bloques de 10 ms) por encima de los cuales un bloque suena.

Mas bajo que UMBRAL_DB a proposito: un empalme se escucha brusco por lo que
queda despues de limpiar el audio (la cola de una palabra, un respiro), no por
la voz plena. Medido el 02/11/2026 sobre el piso de esas grabaciones.
"""

REFINAR_AIRE = _entorno_float('EDITAR_REFINAR_AIRE', 0.12)
"""Segundos de quietud que quedan entre un corte y el sonido mas cercano, de cada lado."""

REFINAR_CORTE_MINIMO = _entorno_float('EDITAR_REFINAR_CORTE_MINIMO', 0.20)
"""Un corte de silencio que queda mas corto que esto no se hace: seria un salto
visible a cambio de nada. En la intro aprobada se descartaron 30 de esos."""

REFINAR_BUSCA_COLA = _entorno_float('EDITAR_REFINAR_BUSCA_COLA', 0.40)
"""Cuanto puede correrse hacia adelante el inicio de un corte para dejar la cola entera."""

REFINAR_BUSCA_ARRANQUE = _entorno_float('EDITAR_REFINAR_BUSCA_ARRANQUE', 0.45)
"""Cuanto puede correrse hacia atras el final de un corte para dejar el arranque
entero (un respiro antes de hablar cuenta como sonido y queda)."""

REFINAR_MOVIMIENTO_UMBRAL = _entorno_float('EDITAR_REFINAR_MOVIMIENTO_UMBRAL', 1.2)
"""Diferencia media por cuadro (0-255, en una copia gris de 256x144) en la zona
de pantalla declarada que cuenta como movimiento: un paneo del canvas. Medido el
02/11/2026 sobre el cuerpo de "construis con IA". Solo aplica si "refinar"
declara "pantalla"."""

REFINAR_MOVIMIENTO_JUNTAR = int(_entorno_float('EDITAR_REFINAR_MOVIMIENTO_JUNTAR', 6))
"""Cuadros: dos tramos de movimiento mas cerca que esto son el mismo movimiento."""

REFINAR_MOVIMIENTO_MINIMO = int(_entorno_float('EDITAR_REFINAR_MOVIMIENTO_MINIMO', 4))
"""Cuadros: un cambio mas corto (un cambio de diapositiva, un clic) no es un movimiento."""


# ---------------------------------------------------------------------------
# Calidad de encode
# ---------------------------------------------------------------------------
# TRAMPA: UN SOLO flag --crf para los dos encoders no sirve. CRF de x264 y
# CQ de NVENC son escalas distintas y no comparables, asi que el mismo numero
# da dos calidades y dos pesos distintos. Aca van separados para que cada uno se
# pueda ajustar sin tocar el otro.
#
# Los dos arrancan en el mismo valor de partida porque NO existe una medicion
# de equivalencia entre las dos escalas. No se invento un numero para NVENC:
# queda el de partida, marcado como pendiente de medir.

CALIDAD_X264 = int(_entorno_float('EDITAR_CALIDAD_X264', 15))
"""CRF de libx264 para la entrega. Valor de partida ("visualmente identico")."""

CALIDAD_NVENC = int(_entorno_float('EDITAR_CALIDAD_NVENC', 15))
"""CQ de h264_nvenc para la entrega. Valor de partida, en otra escala que CRF.

Pendiente: medir a que CRF de x264 equivale este CQ sobre material propio.
Hasta entonces el numero es de partida, no equivalente.
"""

CALIDAD_MEZZANINE = int(_entorno_float('EDITAR_CALIDAD_MEZZANINE', 10))
"""Calidad de un encode intermedio, cuando despues viene otro.

Valor de partida ("mezzanine cq 10"), hasta medir con material propio. La
idea: un paso intermedio que sale con calidad de
entrega y despues se vuelve a encodear paga dos perdidas encadenadas, asi que
el intermedio va casi sin perdida. Se aplica en la escala del encoder que
toque (CRF en libx264, CQ en NVENC).

Quien la usa hoy: `editar.py render --mezzanine`, que es como pedia el corte
la capacidad que editaba la presentacion antes de editar-yt-mid (ese corte ya
no la pide: editar-yt-mid renderiza con la calidad de entrega, como
editar-yt-low); `presentacion/animar.py preparar`, para el cuerpo de la
composicion de ese camino anterior; `sincronizar.py --normalizar`; y las
variaciones de trial-reels. Con la placa rinde casi igual que la calidad de
entrega: NVENC con -cq y -b:v 0 tiene un techo de bitrate propio, y por eso la
ayuda de `render --mezzanine` dice que un mezzanine de verdad va con --cpu.

editar-yt-low NO la usa. Su render del cuerpo va con la calidad de entrega
(CALIDAD_NVENC, o CALIDAD_X264 sin la placa) y despues ensamblar.py lo vuelve
a encodear (CALIDAD_ENTREGA_PEGAR): son las dos perdidas encadenadas que este
numero existe para evitar. Esta asi desde que la entrega paso de pegar.py a
ensamblar.py, y no esta medido cuanto se pierde por ese camino ni cuanto se
ganaria renderizando el cuerpo con --mezzanine, que con la placa casi no cambia
el archivo. Hasta medirlo, el render del cuerpo no se toca. Los subtitulos de
editar-yt-low no suman una tercera: van en el encode de ensamblar.py.
"""

PRESET_X264 = os.environ.get('EDITAR_PRESET_X264') or 'slow'
"""Preset de libx264. Valor de partida."""

PRESET_NVENC = os.environ.get('EDITAR_PRESET_NVENC') or 'p7'
"""Preset de h264_nvenc. Valor de partida.

No es intercambiable con el de x264: son dos vocabularios distintos. Si el flag
--preset de x264 se le pasa a NVENC, NVENC lo ignora en silencio, y a nadie le
consta que el preset que cree estar usando no se esta aplicando.
"""

BITRATE_AUDIO = os.environ.get('EDITAR_BITRATE_AUDIO') or '320k'
"""Bitrate del AAC de salida del render. Valor de partida."""

CALIDAD_ENTREGA_PEGAR = int(_entorno_float('EDITAR_CALIDAD_PEGAR', 17))
"""CQ de la entrega que arma pegar.py (intro + cuerpo en un solo encode).

Valor de partida, hasta medir con material propio: CQ 17 ("17 = invisible;
14 = entrega"). Es CQ de NVENC, el encoder de ese paso.
"""

BITRATE_AUDIO_PEGAR = os.environ.get('EDITAR_BITRATE_AUDIO_PEGAR') or '256k'
"""Bitrate del AAC de la entrega de pegar.py.

Valor de partida, hasta medir con material propio: el audio va con -b:a 256k,
distinto de los 320k del render. Queda asi en vez de unificarlo, porque
unificar seria elegir un numero.
"""

PSNR_MINIMO = _entorno_float('EDITAR_PSNR_MINIMO', 45.0)
"""dB de PSNR por debajo de los cuales el render NO se da por bueno.

Valor de partida como criterio ("mas de 45 dB, diferencia invisible"). Un
numero que solo se imprime nadie lo mira: aca existe para que la verificacion
falle sola: una verificacion que no corta la entrega no verifica
nada.
"""


# ---------------------------------------------------------------------------
# Parches
# ---------------------------------------------------------------------------

PARCHE_SIGMA = _entorno_float('EDITAR_PARCHE_SIGMA', 24.0)
"""Sigma, en pixeles del original, del desenfoque de un parche de tipo "blur".

Medido el 13/10/2026 sobre una grabacion de OBS de 2560x1440, en una barra
lateral con nombres escritos en letra de 17 px. Con 4 los nombres se leen. Con
8 no se distinguen las letras, pero se ve el largo de cada palabra, y con 12 y
16 todavia queda una mancha por palabra. Con 24 no queda ninguna forma. Con 40
tampoco, y no agrega nada.

Es una medida sobre una letra de ese tamano. Un texto mas grande (un titulo,
una terminal con zoom) puede pedir mas, y por eso render deja una captura de
cada parche para mirarla. El desenfoque tapa a la vista; no es una garantia
para una credencial: para eso esta el tipo "opaco" (ver parches.py).
"""


# ---------------------------------------------------------------------------
# Ritmo y nivel de audio
# ---------------------------------------------------------------------------
# Todos valores de partida, hasta medir con material propio. Estan escritos con
# la evidencia al lado, que es lo que los hace utiles.

VELOCIDAD_CUERPO = _entorno_float('EDITAR_VELOCIDAD_CUERPO', 1.10)
"""Aceleracion del cuerpo del video. Valor de partida.

REGLA DURA: nunca una aceleracion arriba de otra. Un video salio a 314
palabras por minuto por acelerar dos veces y junto seis quejas.
"""

VELOCIDAD_INTRO = _entorno_float('EDITAR_VELOCIDAD_INTRO', 1.10)
"""Aceleracion de la intro en el camino anterior de la presentacion.

Decisión de partida (2026-10-08): las presentaciones iban a 1.1x. Reemplazo el
1.15 de partida.

Ya no la usa ninguna capacidad: editar-yt-mid, que edita hoy la presentacion,
no acelera (la intro aprobada el 03/11/2026 va a la velocidad en que se
grabo). Queda porque la sigue leyendo presentacion/animar.py preparar
(presentacion/config.py, speed()), el motor de la capacidad anterior, que
sigue en el repositorio porque animar_video.py usa sus llamadas a HyperFrames.
ensamblar.py, que une la presentacion con el cuerpo, no acelera nada. pegar.py,
el camino anterior de la entrega, tampoco: --vel-cuerpo toca solo el cuerpo.
Vale la regla dura de arriba, nunca una aceleracion arriba de otra.
"""

# El objetivo de palabras por minuto NO esta aca: lo define ritmo.py, que es el
# unico que lo usa y que ademas guarda de donde salio. Ponerlo tambien aca
# crearia dos numeros para una sola cosa, y dentro de seis meses nadie sabria
# cual manda. El chequeo, para el que lo necesite: el
# cuerpo SIN acelerar tiene que dar alrededor de 215 p/min, y si el video
# entregado pasa de 260 es que algo se acelero dos veces o que los silencios se
# cortaron al maximo.

LUFS_OBJETIVO = _entorno_float('EDITAR_LUFS', -17.0)
"""Sonoridad integrada de la entrega. Valor de partida."""

TRUE_PEAK_MAXIMO = _entorno_float('EDITAR_TRUE_PEAK', -1.5)
"""Pico real maximo, en dBTP. Valor de partida."""

RANGO_DINAMICO = _entorno_float('EDITAR_LRA', 11.0)
"""LRA objetivo de loudnorm. Valor de partida."""


# ---------------------------------------------------------------------------
# Entrega a YouTube (ensamblar.py)
# ---------------------------------------------------------------------------
# El ultimo paso de editar-yt-low: la presentacion adelante, el cuerpo editado
# detras (con sus subtitulos, si se piden), todo a 2560x1440 y con el audio
# limpio y nivelado, en un solo archivo. editar-yt-mid lo usa sin copiar, para
# limpiar y nivelar el audio antes de animar.
# La calidad (CALIDAD_ENTREGA_PEGAR, CQ 17) y el audio (BITRATE_AUDIO_PEGAR,
# 256k) son los de entrega de partida, los mismos que usa pegar.py.

RESOLUCION_ENTREGA = os.environ.get('EDITAR_RESOLUCION_ENTREGA') or '2560x1440'
"""Tamano del video que se sube. Decision de partida (08/10/2026).

OBS graba en 2560x1440 desde el 08/10/2026; las grabaciones anteriores son
1920x1080 y se reescalan con la placa (scale_cuda, lanczos).
"""

PRESET_NVENC_ENTREGA = os.environ.get('EDITAR_PRESET_NVENC_ENTREGA') or 'p5'
"""Preset de NVENC para el encode de entrega. Medido el 07/10/2026.

Sobre el video de ese dia escalado a 2560x1440 con CQ 17, p5 dio la misma
calidad que p7 en la mitad del tiempo: 48,8 contra 48,9 dB de PSNR al bajarlo a
1080p y compararlo con el original. El render del cuerpo sigue en PRESET_NVENC
(p7, de partida), que no se midio contra p5.
"""

FILTRO_PASA_ALTOS = os.environ.get('EDITAR_PASA_ALTOS') or 'highpass=f=80'
"""Filtro pasa-altos del audio de entrega. Provisorio.

Atenua el golpe grave que entra por la mesa. Un golpe que cae sobre la voz se
atenua, no se borra: comparte frecuencias con ella. Los 80 Hz son los de las
muestras de reduccion de ruido que se armaron para escuchar el 08/10/2026, no
una medicion. Vacio lo apaga.
"""

REDUCCION_RUIDO = (
    os.environ.get('EDITAR_REDUCCION_RUIDO') or 'asetnsamples=n=480:p=1,arnndn=m={modelo}'
)
"""Filtro de ffmpeg que reduce el ruido de fondo del audio de entrega.

RNNoise (arnndn) con el modelo std.rnnn. Se eligio de oido el
08/10/2026 entre tres opciones sobre la grabacion del 07/10/2026: sin limpieza,
afftdn (nr=10, nf=-60, tn=1) y este. Las muestras de esa prueba no se
conservaron. El filtro lleva {modelo} donde
va la ruta, que sale de MODELO_RUIDO. Vacio lo apaga.

POR QUE LLEVA asetnsamples ADELANTE. arnndn trabaja de a 480 muestras, y en
ffmpeg 9.0.1 no maneja bien el final del audio cuando le llega en bloques de
otro tamano. Medido el 13/10/2026, sin ese filtro adelante:

  - Las ultimas 480 muestras que entrega (10 ms) no son audio: son NaN. Paso
    igual en un recorte de 7 s y en el cuerpo entero del 12/10/2026. Despues
    del limitador y de la ganancia eso sale como un golpe al nivel del techo
    en los ultimos 20 ms del video: esta en los dos videos entregados el
    12/10/2026 (pico de 0,70 en los ultimos 20 ms, despues de 80 ms por debajo
    de 0,03).
  - ffmpeg se cae cada tanto, sin mensaje (codigo 3221225477, acceso
    invalido): 13 de 100 corridas sobre el recorte, 4 de 66 sobre el cuerpo
    entero. Una entrega pasa el audio por arnndn varias veces.
  - Con un recorte mas corto que el tramo con que se mide el atraso, esos NaN
    entraban en la correlacion y la medicion daba "adelanta 24000 muestras".

asetnsamples=n=480:p=1 le entrega bloques de 480 justos y completa el ultimo
con silencio. Con eso: 0 caidas en 300 corridas sobre el mismo recorte y 0 en
40 sobre el cuerpo entero, ningun NaN, y el resto del audio sale identico
muestra por muestra (comparado sobre las 30.335.520 muestras del cuerpo del
12/10/2026: solo cambian las ultimas 480). No cambia como suena la limpieza.

Medido el 08/10/2026 con ffmpeg 9.0.1: afftdn atrasa el audio 25 ms y arnndn
10 ms, y ninguno lo compensa. ensamblar.py mide ese atraso en cada corrida y
lo descuenta. anlmdn se cae (segmentation fault) con sus valores por defecto
en esta maquina.
"""

MODELO_RUIDO = os.environ.get('EDITAR_MODELO_RUIDO') or str(Path(__file__).resolve().parent / 'modelos' / 'std.rnnn')
"""Ruta del modelo que usa REDUCCION_RUIDO, si lleva {modelo}.

Por defecto, el std.rnnn que viaja con el repositorio en modelos/ (de donde
sale y su licencia, en modelos/LEEME.md). ensamblar.py falla antes de encodear
si el filtro la pide y el archivo no esta.
"""

MARGEN_LIMITADOR = _entorno_float('EDITAR_MARGEN_LIMITADOR', 1.0)
"""dB que el limitador deja por debajo del techo de pico. Medido el 13/10/2026.

Para que sirve el limitador, medido el 07/10/2026: las grabaciones de ese dia
venian en -22 LUFS con picos de -0,4 dBFS, y llevarlas a -17 con una sola
ganancia pasaba el techo de -1,5 dBTP y loudnorm caia a modo dinamico. Un
limitador antes de la ganancia, puesto en TRUE_PEAK_MAXIMO - ganancia - este
margen, lo resolvio: toco el 1,2 % de las ventanas de 10 ms, con una mediana
de 1,1 dB.

Que tiene que cubrir el margen. El limitador mira el pico de muestra, y el
techo se verifica sobre el pico real del archivo ya encodeado. Ademas el
limitador baja un poco la sonoridad: la segunda medicion pide entre 0,2 y 0,4
dB mas de ganancia, y el techo del limitador se habia calculado con la primera.

EL VALOR SE QUEDA EN 1,0, Y ESTA MEDIDO. El 12/10 y el 13/10/2026 el pico real
no paso el techo con 1,0 (-0,8 dBTP) y un video se entrego corriendo con 2,0
(-2,1). Parecia que el margen era corto, y no era eso: era el golpe que
arnndn dejaba en los ultimos 20 ms del cuerpo (ver REDUCCION_RUIDO), que salia
al nivel del techo y con mas de 1 dB de pico real por encima. Medido el
13/10/2026 sobre la presentacion y el cuerpo del 12/10/2026 (11 min 41 s, el
cuerpo en -24,0 LUFS con picos de -1,5 dBFS), con las dos partes entrando al
mismo nivel y sin encodear video, pico real del archivo con el AAC de 256k:

    margen   limitador      con el golpe del final   con la limpieza corregida
    1,0      -9,5 dBFS      -1,0 dBTP (no pasa)      -1,9 dBTP (pasa por 0,4)
    1,5      -10,0 dBFS     -1,6 dBTP                (no se midio)
    2,0      -10,5 dBFS     -2,0 dBTP                -2,9 dBTP (pasa por 1,4)

Con la limpieza corregida, el pico real queda 0,2 dB arriba del pico de
muestra antes del codec y entre 0,2 y 0,4 despues. Un segundo material, el
otro video del 12/10/2026 (17 min 43 s, el cuerpo en -23,7 LUFS), dio -2,0
dBTP con 1,0. Subir el margen a 2,0 no hace falta y cuesta 1 dB mas de
limitador sobre los picos.

Son dos grabaciones del mismo dia. Si otra no pasa el techo, lo que hay que
volver a medir es la ultima columna, y antes de tocar este numero conviene
mirar los ultimos 100 ms del archivo.
"""

LIMITADOR_ATAQUE_MS = _entorno_float('EDITAR_LIMITADOR_ATAQUE', 5.0)
"""Ataque del limitador, en ms. El que se uso el 07/10/2026 (ver MARGEN_LIMITADOR)."""

LIMITADOR_LIBERACION_MS = _entorno_float('EDITAR_LIMITADOR_LIBERACION', 50.0)
"""Liberacion del limitador, en ms. El que se uso el 07/10/2026 (ver MARGEN_LIMITADOR)."""

TOLERANCIA_LUFS = _entorno_float('EDITAR_TOLERANCIA_LUFS', 0.5)
"""Cuanto se acepta que la sonoridad del archivo terminado se aparte de
LUFS_OBJETIVO. Criterio de partida para la prueba del 08/10/2026, no medido."""


# ---------------------------------------------------------------------------
# Transcripcion
# ---------------------------------------------------------------------------

IDIOMA_TRANSCRIPCION = os.environ.get('EDITAR_IDIOMA') or studio_config.language()
"""Idioma fijo que se le pasa al transcriptor: `language` de config.json.

Se fija en vez de dejar que whisper lo detecte porque la deteccion mira los
primeros segundos, y una intro llena de terminos en ingles puede hacerle elegir
mal el idioma: ahi se arruinan el texto y los tiempos por palabra de todo el
archivo. Para un video en otro idioma, EDITAR_IDIOMA pisa el de config.json en
una sola corrida.
"""

MARGEN_RUIDO = _entorno_float('EDITAR_RUIDO_MARGEN', 0.12)
"""Segundos de cada lado con que se recorta un ruido candidato para
transcribirlo solo (ruidos.py). Medido el 08/10/2026.

Sobre los 25 candidatos del video del 07/10/2026, 0,12 y 0,25 s dieron la
misma clasificacion: 22 ruidos (entre ellos los siete que se habian cortado a
mano) y 3 con palabras, entre ellas "Despues," en 477,37 s, que Whisper habia
ubicado un segundo despues. Se eligio el chico, que es el mismo aire que deja
el corte de silencios (PAD).
"""


# ---------------------------------------------------------------------------
# Binarios externos
# ---------------------------------------------------------------------------
# Se invocan pelados, igual que en clips/ (cortar.py:78, montar.py). No se
# resuelve la ruta absoluta a mano: tener dos formas de encontrar ffmpeg en el
# mismo repositorio garantiza que un dia una ande y la otra no.
#
# Devolver el nombre pelado igual cuando no se lo encuentra mueve el
# fallo a media hora despues, dentro de un subprocess, con un FileNotFoundError
# que no nombra ni el binario ni que hay que instalar. Aca se falla antes de
# empezar y con instrucciones.

FFMPEG = 'ffmpeg'
FFPROBE = 'ffprobe'


def exigir_ffmpeg():
    """Corta antes de empezar si ffmpeg o ffprobe no estan al alcance.

    El mensaje menciona el PATH heredado a proposito. En esta maquina (20/09/2026)
    ffmpeg ESTA instalado y esta en el PATH de usuario, pero un proceso que se
    lanzo antes de esa instalacion — una terminal vieja, el panel arrancado hace
    rato — sigue corriendo con el PATH de antes y no lo ve. El sintoma es
    identico al de "no esta instalado" y la solucion no: hay que abrir una
    terminal nueva, no instalar nada de nuevo.
    """
    faltan = [nombre for nombre in (FFMPEG, FFPROBE) if shutil.which(nombre) is None]
    if not faltan:
        return
    raise RuntimeError(
        f'No se encontro {" ni ".join(faltan)} en el PATH.\n'
        'Si ya esta instalado, abrir una terminal nueva: un proceso que arranco antes de la\n'
        'instalacion sigue con el PATH viejo y no lo ve.\n'
        + ('Si no, instalarlo con: brew install ffmpeg' if sys.platform == 'darwin'
           else 'Si no, instalarlo con: winget install Gyan.FFmpeg (en Linux, el paquete ffmpeg de la distribucion)')
    )


# ---------------------------------------------------------------------------
# Encoder de video
# ---------------------------------------------------------------------------
# La placa por defecto, tambien en `editar.py render`. El encoder por GPU de
# cada sistema (studio_config.encoder_candidates: VideoToolbox en macOS, NVENC
# en Windows y Linux) se prueba con un encode real y, si no responde, se cae a
# libx264 (CRF 15, preset slow, valores de partida). `render --cpu` fuerza
# libx264. Con libx264 por defecto, un render de 24 minutos de video tardo 16
# minutos contra pocos minutos con NVENC (medido con una RTX 3080).
#
# El parametro `gpu` de encoder_de_video() sigue con default True, que es lo
# que esperan pegar.py y sincronizar.py. Con gpu=False devuelve
# ENCODER_POR_DEFECTO sin probar nada: es lo que pide `render --cpu`.

ENCODER_POR_DEFECTO = 'libx264'
"""Encoder cuando no se usa la placa (--cpu, o la placa no responde). Valor de partida."""

VIDEOTOOLBOX = 'h264_videotoolbox'
"""El encoder por hardware de macOS. Calidad constante (-q:v) solo en Apple Silicon."""


def calidad_videotoolbox(calidad):
    """Un numero de la escala de CRF/CQ (menos es mejor) llevado al -q:v de VideoToolbox (1 a 100, mas es mejor).

    Traduccion de partida, SIN MEDIR y sin probar en una Mac: CRF 10 -> 85,
    CRF 15 -> 75, CQ 17 -> 71. Existe para que todo el que pasa una calidad en
    la escala de siempre (la de entrega, la de mezzanine) reciba un numero con
    sentido en la de VideoToolbox. Se reemplaza cuando se mida sobre material
    propio, comparando PSNR contra libx264 con la calidad de partida.
    """
    return max(1, min(100, round(105 - 2 * float(calidad))))


def argumentos_videotoolbox(calidad):
    """Las banderas de h264_videotoolbox para una calidad de la escala de CRF/CQ."""
    return ['-c:v', VIDEOTOOLBOX, '-q:v', str(calidad_videotoolbox(calidad)), '-profile:v', 'high']


def _argumentos_de_prueba(encoder):
    """Las banderas con que se prueba cada encoder: las mismas que va a recibir en el render."""
    if encoder == VIDEOTOOLBOX:
        return argumentos_videotoolbox(CALIDAD_X264)
    return ['-c:v', encoder]


_encoder_elegido = None


def encoder_de_video(forzar=None, gpu=True):
    """El encoder a usar: el de la placa de este sistema si se pide y responde, o 'libx264'.

    En macOS la placa es VideoToolbox ('h264_videotoolbox'); en Windows y Linux,
    NVENC ('h264_nvenc'), que solo responde con una placa NVIDIA y su driver.

    Con gpu=False devuelve ENCODER_POR_DEFECTO sin probar nada. Con gpu=True
    prueba la placa y, si no puede, cae a libx264.

    Se prueba con un encode REAL de dos decimas. `ffmpeg -encoders` no sirve:
    lista h264_nvenc porque esta compilado, no porque el driver este, la placa
    exista o haya sesion de NVENC libre. Un fallback que consulta esa lista
    miente, y el render se pierde entero media hora despues.

    Por eso queda solo la version honesta, la que prueba de verdad.

    Los 256x256 no son decorativos: NVENC tiene un tamano minimo de frame.
    Verificado el 20/09/2026: con 128x128 el encoder rechaza con "Frame
    Dimension less than the minimum supported value" en una maquina donde NVENC
    anda perfecto, o sea que un test mas chico da un falso negativo.

    VideoToolbox se prueba con su -q:v: una Mac con Intel no acepta la calidad
    constante, y con la prueba falla ahi y no a mitad del render. Esa rama no
    se probo en una Mac.

    El resultado se cachea en memoria del proceso: la prueba es barata pero se
    consultaria una vez por archivo y por segmento.
    """
    global _encoder_elegido

    if forzar:
        return forzar
    pedido = os.environ.get('EDITAR_ENCODER')
    if pedido:
        # Escotilla para forzar libx264 y comparar, o para descartar la GPU
        # cuando se sospecha de ella. No se cachea: es una decision, no una
        # deteccion.
        return pedido
    if not gpu:
        return ENCODER_POR_DEFECTO
    if _encoder_elegido is not None:
        return _encoder_elegido

    _encoder_elegido = 'libx264'
    for candidato in studio_config.encoder_candidates():
        try:
            prueba = subprocess.run(
                [
                    FFMPEG, '-v', 'error',
                    '-f', 'lavfi', '-i', 'color=black:s=256x256:r=30:d=0.2',
                    *_argumentos_de_prueba(candidato), '-pix_fmt', 'yuv420p', '-f', 'null', '-',
                ],
                capture_output=True,
                timeout=60,
            )
        except (OSError, subprocess.SubprocessError):
            # Sin ffmpeg, o con ffmpeg colgado: se cae a libx264 y el que falta se
            # reporta despues en exigir_ffmpeg(), que sabe explicarlo.
            break
        if prueba.returncode == 0:
            _encoder_elegido = candidato
            break
    return _encoder_elegido


def calidad_de(encoder):
    """El numero de calidad que le corresponde a ese encoder, en SU escala.

    VideoToolbox recibe el de libx264 (escala de CRF): argumentos_videotoolbox lo traduce.
    """
    return CALIDAD_NVENC if encoder == 'h264_nvenc' else CALIDAD_X264


def preset_de(encoder):
    """El preset que le corresponde a ese encoder, en SU vocabulario. VideoToolbox no tiene."""
    if encoder == VIDEOTOOLBOX:
        return '(sin preset)'
    return PRESET_NVENC if encoder == 'h264_nvenc' else PRESET_X264


# ---------------------------------------------------------------------------
# Carpeta de trabajo
# ---------------------------------------------------------------------------
# Un video = un slug = una carpeta, con todo lo suyo adentro: el analisis, la
# transcripcion, la decision de cortes, el progreso y la salida. El original
# nunca se toca ni se escribe al lado.
#
# La raiz sale de studio_config (el marcador del repositorio) y no del
# directorio actual. El estudio se trabaja parado en la raiz, pero este motor
# tambien lo lanza el panel como subproceso, y atarse al cwd significa que el
# dia que alguien lo invoque de otra forma los archivos aparecen en otro lado
# sin aviso.

RAIZ_TRABAJO = Path(
    os.environ.get('EDITAR_RAIZ_TRABAJO')
    or studio_config.WORKSPACE / 'editar'
)


def carpeta_trabajo(slug, crear=True):
    """La carpeta de ese video: workspace/editar/<slug>/.

    El slug se valida en vez de sanearse. Sanearlo en silencio significa que
    quien escribio mal el nombre trabaja media hora contra una carpeta que no
    es la que cree, y despues no encuentra su archivo.
    """
    limpio = (slug or '').strip()
    if not limpio:
        raise ValueError('Falta el slug: es el nombre de la carpeta del video.')
    if limpio in ('.', '..') or '/' in limpio or '\\' in limpio or ':' in limpio:
        raise ValueError(
            f'Slug invalido: {slug!r}. Es un nombre de carpeta, no una ruta: '
            'sin barras, sin dos puntos, sin "..".'
        )
    carpeta = RAIZ_TRABAJO / limpio
    if crear:
        carpeta.mkdir(parents=True, exist_ok=True)
    return carpeta


GATILLOS = Path(__file__).resolve().parent / 'gatillos.json'
"""Los gatillos hablados viven en un JSON al lado, no en el codigo.

Son datos que cambian cada vez que se mide un video, y cambiarlos no tiene por
que implicar tocar un archivo .py ni entender Python.
"""

def carpeta_editados():
    """EDITADOS_DIR: la carpeta donde se deja el video terminado, listo para subir.

    Es una ruta de esta maquina, asi que no esta escrita en el codigo: sale de
    "folders.edited" en config.json, o de la variable de entorno EDITADOS_DIR
    para una sola corrida (studio_config). Es la misma regla que usa
    tools/presentacion/config.py.

    Puede ser la UNICA escritura del motor fuera del repositorio: la copia final
    de ensamblar.py, que nunca reemplaza un archivo que ya este ahi.
    """
    try:
        return studio_config.folder('EDITADOS_DIR', 'la carpeta donde se deja el video terminado')
    except studio_config.ConfigError as fallo:
        raise RuntimeError(str(fallo)) from fallo


def resumen_de_umbrales():
    """Los valores efectivos, para que el reporte de una corrida los deje escritos.

    Existe porque un override por entorno es invisible: sin esto, dos corridas
    con resultados distintos sobre el mismo material no se pueden explicar seis
    meses despues.
    """
    return {
        # Las claves se llaman como las constantes a proposito: el reporte tiene
        # que decir cual perilla mover, no un sinonimo de ella.
        'UMBRAL_DB': UMBRAL_DB,
        'DURACION_MINIMA': DURACION_MINIMA,
        'PAD': PAD,
        'PAD_PRIMER_MINUTO': PAD_PRIMER_MINUTO,
        'ZONA_PRIMER_MINUTO': ZONA_PRIMER_MINUTO,
        'recorte_efectivo_cuerpo': round(DURACION_MINIMA - 2 * PAD, 3),
        'recorte_efectivo_primer_minuto': round(DURACION_MINIMA - 2 * PAD_PRIMER_MINUTO, 3),
        'MARGEN_REFINADO': MARGEN_REFINADO,
        'REFINAR_SONIDO_DB': REFINAR_SONIDO_DB,
        'REFINAR_AIRE': REFINAR_AIRE,
        'REFINAR_CORTE_MINIMO': REFINAR_CORTE_MINIMO,
        'MARGEN_RUIDO': MARGEN_RUIDO,
        'PARCHE_SIGMA': PARCHE_SIGMA,
        # La placa es el default del render; este es el encoder cuando no
        # responde o se pide --cpu. Probar la placa aca costaria un encode.
        'encoder_sin_placa': ENCODER_POR_DEFECTO,
    }


if __name__ == '__main__':
    # `python config.py` imprime la configuracion efectiva de esta maquina.
    # Es el chequeo mas barato de que el entorno esta como uno cree.
    import json

    for _flujo in (sys.stdout, sys.stderr):
        if hasattr(_flujo, 'reconfigure'):
            _flujo.reconfigure(encoding='utf-8')

    try:
        exigir_ffmpeg()
    except RuntimeError as error:
        print(error, file=sys.stderr)

    print(json.dumps(resumen_de_umbrales(), ensure_ascii=False, indent=2))
    print(f'raiz de trabajo: {RAIZ_TRABAJO}')
    print(f'encoder del render: {encoder_de_video()} (probado con un encode real)')
    print(f'entrega: {RESOLUCION_ENTREGA}, NVENC {PRESET_NVENC_ENTREGA} CQ {CALIDAD_ENTREGA_PEGAR} '
          f'(VideoToolbox -q:v {calidad_videotoolbox(CALIDAD_ENTREGA_PEGAR)}, libx264 CRF {CALIDAD_X264}), '
          f'audio {BITRATE_AUDIO_PEGAR}, {LUFS_OBJETIVO} LUFS / {TRUE_PEAK_MAXIMO} dBTP')
    print(f'limpieza: {FILTRO_PASA_ALTOS or "(sin pasa-altos)"} | '
          f'{REDUCCION_RUIDO or "(sin reduccion de ruido)"}'
          + (f' | modelo {MODELO_RUIDO}' if MODELO_RUIDO else ''))
    try:
        print(f'EDITADOS_DIR: {carpeta_editados()}')
    except RuntimeError as error:
        print(error, file=sys.stderr)
