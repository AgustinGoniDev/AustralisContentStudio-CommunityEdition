#!/usr/bin/env python3
"""
Cuanto acelerar un tramo para que salga a un ritmo dado, en palabras por minuto.

Aritmetica, no criterio: cuenta las palabras de la transcripcion, las divide
por lo que dura el tramo YA CORTADO y SIN acelerar, y devuelve la velocidad que
lleva ese ritmo al objetivo.

Existe porque acelerar a un porcentaje fijo es incorrecto. El ritmo del crudo
cambia de video a video: a uno al que ya se le sacaron los silencios le puede
faltar un 2% y al de al lado un 15%. El porcentaje no se adivina, se calcula.

El numero delicado es la duracion. Tiene que ser la del tramo ya sin silencios
y sin acelerar: si se pasa la del crudo, el ritmo medido sale bajo y se acelera
de mas. Con --tramos la duracion se calcula sola a partir de la decision de
corte, y ese camino no se puede equivocar.

No toca ningun archivo: lee un JSON e imprime numeros.

Uso:
    python ritmo.py transcripcion.json 412.5
    python ritmo.py transcripcion.json --tramos "12.4-30.1,95.0-103.2"
    python ritmo.py transcripcion.json 412.5 --objetivo 240 --tope 1.15

Imprime tres lineas. La ultima es VEL=x.xxx, para que la lea un script.
"""

import argparse
import json
import sys
from pathlib import Path

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, 'reconfigure'):
        _stream.reconfigure(encoding='utf-8')

# Valor de partida, hasta medir con material propio. 240 palabras/minuto es el
# promedio de tres videos de referencia (226, 228 y 270 p/min, medidos sobre los
# subtitulos de YouTube). No es el ritmo de la voz ni del publico propio:
# no significa nada hasta medirlo sobre material propio. Por eso el
# script dice de donde sale el numero cada vez que usa este default.
OBJETIVO = 240.0
OBJETIVO_ORIGEN = 'promedio de tres videos de referencia, sin medir sobre material propio'

# Tope de aceleracion. Valor de partida, hasta medir con material propio. No es
# una ley acustica: es un criterio ("nunca mas del 15%") que no se midio sobre
# la voz ni el publico propio. La idea de fondo sirve
# —pasado cierto punto se escucha como una grabacion apurada y no como alguien
# que habla rapido—, pero donde cae ese punto para material propio no esta medido.
TOPE = 1.15
TOPE_ORIGEN = 'criterio de partida, sin medir sobre material propio'


def parsear_tramos(texto):
    """"12.4-30.1,95.0-103.2" -> [(12.4, 30.1), (95.0, 103.2)].

    Los tramos pueden venir desordenados —el plan de corte puede mover un
    bloque— y eso no cambia ni la duracion total ni el conteo de palabras, asi
    que se aceptan como estan.
    """
    tramos = []
    for pedazo in texto.split(','):
        pedazo = pedazo.strip()
        if not pedazo:
            continue
        if '-' not in pedazo:
            raise ValueError(f'"{pedazo}" no es un tramo. Se escriben inicio-fin, separados por coma.')
        crudo_inicio, crudo_fin = pedazo.split('-', 1)
        try:
            inicio, fin = float(crudo_inicio), float(crudo_fin)
        except ValueError:
            raise ValueError(f'"{pedazo}" no es un tramo: los dos lados tienen que ser segundos.') from None
        if fin <= inicio:
            raise ValueError(f'El tramo "{pedazo}" termina antes de empezar.')
        tramos.append((inicio, fin))
    if not tramos:
        raise ValueError('--tramos vino vacio.')
    return tramos


def cargar_segmentos(ruta):
    """Los segmentos del JSON de transcribir.py, o un error que dice que falta.

    Solo se acepta la forma de tools/transcribir/. Otras formas ({"segments":[{"words":...}]}
    o una lista plana) no aparecen nunca por aca, y aceptarlas
    seria mantener dos formatos para siempre por un caso que no existe.
    """
    datos = json.loads(Path(ruta).read_text(encoding='utf-8'))
    if not isinstance(datos, dict) or 'segmentos' not in datos:
        raise ValueError(
            'El JSON no tiene "segmentos". Se espera el que escribe '
            'tools/transcribir/transcribir.py --json (idealmente con --palabras).'
        )
    return datos['segmentos']


def contar_palabras(segmentos, tramos=None):
    """Cuenta palabras y devuelve (cantidad, metodo).

    El metodo importa y por eso se devuelve: contar palabras con tiempo propio
    y contar partiendo el texto en espacios dan numeros distintos. Dos videos
    medidos por caminos distintos no se comparan entre si.

    Con tramos, una palabra cuenta si su punto medio cae adentro de alguno. Se
    usa el punto medio y no el inicio para que la palabra que el corte parte al
    medio no se cuente dos veces ni se pierda.
    """
    total = 0
    con_tiempos = 0
    sin_tiempos = 0
    for segmento in segmentos:
        palabras = [p for p in (segmento.get('palabras') or []) if str(p.get('texto', '')).strip()]
        if palabras:
            con_tiempos += len(palabras)
            if tramos is None:
                total += len(palabras)
            else:
                for palabra in palabras:
                    medio = (float(palabra['inicio']) + float(palabra['fin'])) / 2
                    if any(inicio <= medio < fin for inicio, fin in tramos):
                        total += 1
            continue
        sueltas = len(str(segmento.get('texto', '')).split())
        if not sueltas:
            continue
        sin_tiempos += sueltas
        if tramos is None:
            total += sueltas
        else:
            # Sin tiempo por palabra no hay forma de saber cuales quedaron
            # adentro del tramo: se cuenta el segmento entero si solapa. Es una
            # aproximacion y se avisa.
            fin_segmento = float(segmento.get('fin', 0.0))
            inicio_segmento = float(segmento.get('inicio', 0.0))
            if any(inicio < fin_segmento and inicio_segmento < fin for inicio, fin in tramos):
                total += sueltas
    if not sin_tiempos:
        return total, 'tiempo por palabra'
    if not con_tiempos:
        return total, 'texto partido en espacios'
    return total, 'mezcla: hay segmentos con tiempo por palabra y otros sin el'


def velocidad(ritmo_actual, objetivo=OBJETIVO, tope=TOPE):
    """La velocidad que lleva `ritmo_actual` al objetivo, acotada a [1, tope].

    Nunca desacelera: si el material ya viene mas rapido que el objetivo
    devuelve 1.0 y quien llama decide que hacer. Bajarle la velocidad a una voz
    grabada se escucha peor que dejarla como esta.
    """
    if ritmo_actual <= 0:
        return 1.0
    return max(1.0, min(tope, objetivo / ritmo_actual))


def main():
    parser = argparse.ArgumentParser(
        description='Palabras por minuto de un tramo y la velocidad que lo lleva al objetivo.',
    )
    parser.add_argument('transcripcion', help='JSON de transcribir.py --json --palabras')
    parser.add_argument(
        'duracion', type=float, nargs='?',
        help='Segundos del tramo YA CORTADO y SIN acelerar. Sin esto hace falta --tramos',
    )
    parser.add_argument(
        '--tramos',
        help='Tramos que quedan, "inicio-fin" separados por coma. La duracion sale de la suma '
             'y se cuentan solo las palabras de adentro',
    )
    parser.add_argument(
        '--objetivo', type=float, default=None,
        help=f'Palabras por minuto de salida. Sin esto, {OBJETIVO:.0f}',
    )
    parser.add_argument('--tope', type=float, default=None,
                        help=f'Aceleracion maxima. Sin esto, {TOPE} ({TOPE_ORIGEN})')
    args = parser.parse_args()

    ruta = Path(args.transcripcion)
    if not ruta.exists():
        print(f'No existe: {ruta}', file=sys.stderr)
        return 1

    try:
        segmentos = cargar_segmentos(ruta)
    except (ValueError, json.JSONDecodeError) as error:
        print(f'No pude leer la transcripcion: {error}', file=sys.stderr)
        return 1

    tramos = None
    duracion = args.duracion
    if args.tramos:
        try:
            tramos = parsear_tramos(args.tramos)
        except ValueError as error:
            print(str(error), file=sys.stderr)
            return 1
        duracion_tramos = sum(fin - inicio for inicio, fin in tramos)
        if duracion is not None and abs(duracion - duracion_tramos) > 0.5:
            # Los dos numeros tendrian que ser el mismo. Que no lo sean casi
            # siempre significa que la duracion que se paso es la del crudo.
            print(
                f'Aviso: se indicaron {duracion:.1f} s y los tramos suman {duracion_tramos:.1f} s. '
                f'Se usa la suma de los tramos.',
                file=sys.stderr,
            )
        duracion = duracion_tramos
    if duracion is None:
        print(
            'Falta la duracion del tramo. Indicarla como segundo argumento, o usar --tramos '
            'para que se calcule sola.',
            file=sys.stderr,
        )
        return 1
    if duracion <= 0:
        print(f'La duracion tiene que ser mayor que cero: {duracion}', file=sys.stderr)
        return 1
    if args.tope is None:
        args.tope = TOPE
        print(f'Tope {TOPE}x ({TOPE_ORIGEN}).', file=sys.stderr)
    if args.tope < 1.0:
        print(f'El tope no puede ser menor que 1.0: {args.tope}', file=sys.stderr)
        return 1

    objetivo = args.objetivo
    if objetivo is None:
        objetivo = OBJETIVO
        print(f'Objetivo {OBJETIVO:.0f} p/min ({OBJETIVO_ORIGEN}).', file=sys.stderr)
    if objetivo <= 0:
        print(f'El objetivo tiene que ser mayor que cero: {objetivo}', file=sys.stderr)
        return 1

    cantidad, metodo = contar_palabras(segmentos, tramos)
    if not cantidad:
        print('La transcripcion no tiene palabras en ese tramo.', file=sys.stderr)
        return 1
    if metodo != 'tiempo por palabra':
        print(
            f'Conteo por {metodo}. Ese numero no se compara con uno medido sobre tiempos por '
            f'palabra: para comparar videos, volver a transcribir con --palabras.',
            file=sys.stderr,
        )

    actual = cantidad / (duracion / 60.0)
    vel = velocidad(actual, objetivo, args.tope)
    resultante = actual * vel

    print(f'palabras {cantidad} · {duracion:.1f} s sin acelerar · ritmo actual {actual:.0f} p/min')
    aviso = ''
    if actual >= objetivo:
        aviso = f'  (no hace falta acelerar: ya viene a {actual:.0f} p/min)'
    elif vel >= args.tope - 1e-9:
        aviso = f'  (tope: no se pasa de {args.tope:.2f}x, queda debajo del objetivo)'
    print(f'para salir a {objetivo:.0f} p/min: velocidad {vel:.3f}x -> {resultante:.0f} p/min{aviso}')
    print(f'VEL={vel:.3f}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
