#!/usr/bin/env python3
"""
Deduce que se corto al editar, comparando el crudo con el video ya entregado.

Existe para tener un numero propio. La vara de partida es un porcentaje de
recorte que no se midio sobre material propio ni sobre su forma de
hablar. Esto la reemplaza midiendo lo propio, y de paso deja por escrito QUE se corta, que es lo que
despues permite proponer cortes parecidos en vez de adivinarlos.

Como funciona: transcribe los dos archivos con el mismo tool, normaliza las
palabras (minusculas, sin tildes, sin puntuacion), las alinea con difflib y
trata como corte todo bloque que esta en el crudo y no aparece en el entregado.
Cada corte sale con su segundo exacto sobre el crudo, su texto, cuanta pausa
solapa, y dos etiquetas: una de confianza y una de tipo.

Lo que NO hace: tocar los originales, y escribir criterio en ningun lado. El
informe se imprime y el detalle queda en la carpeta de trabajo del video. Que
se aprende de eso lo decide una persona y se guarda en brand/; un perfil
de edicion en un archivo suelto envejece sin que nadie se entere.

Limite conocido: esto es alineamiento de TEXTO. Si quien edito movio un bloque
de lugar —se llevo el remate al principio— aca se lee como un corte grande mas
un agregado, no como un movimiento. Ese caso lo distingue comparar.py.

Uso:
    python aprender.py --crudo "crudos/charla.mkv" --editado "export/charla.mp4"
    python aprender.py --crudo ... --editado ... --slug charla --modelo medium
"""

import argparse
import json
import os
import re
import subprocess
import sys
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, 'reconfigure'):
        _stream.reconfigure(encoding='utf-8')

# El tool es una carpeta plana: con esto `config` y `silencios` se resuelven
# igual corriendo este archivo suelto que importandolo desde editar.py.
sys.path.insert(0, str(Path(__file__).resolve().parent))

try:
    import config  # noqa: E402
    import silencios  # noqa: E402
except ModuleNotFoundError as fallo:
    raise ModuleNotFoundError(
        f'Falta config.py o silencios.py en {Path(__file__).resolve().parent}.',
    ) from fallo

_FALTAN = (
    [f'config.{n}' for n in ('DURACION_MINIMA', 'IDIOMA_TRANSCRIPCION', 'carpeta_trabajo')
     if not hasattr(config, n)]
    + [f'silencios.{n}' for n in ('duracion_de',) if not hasattr(silencios, n)]
)
if _FALTAN:
    raise ImportError(
        f'config.py no define {", ".join(_FALTAN)}. Esos son los nombres que este modulo '
        'espera; si cambiaron, se cambian en los dos lados.',
    )

# El tool que transcribe. Se invoca como subproceso y no se importa: es un CLI
# de otra carpeta, que carga las DLL de CUDA al importarse y elige el modelo
# segun la maquina. Una capacidad vive en un solo lugar.
TRANSCRIBIR = Path(__file__).resolve().parents[1] / 'transcribir' / 'transcribir.py'

# Hueco entre palabras que ya cuenta como pausa. Es el mismo umbral con el que
# silencios.py decide que sacar, pero medido sobre los tiempos de palabra en
# vez de sobre dB: los tiempos ya estan sobre la mesa y evitan una pasada
# entera de ffmpeg sobre un archivo de una hora. Aca no decide ningun corte,
# solo separa "corto aire" de "corto texto".
PAUSA_MINIMA = config.DURACION_MINIMA

# Umbrales de confianza. Un corte es de fiar si dura lo suficiente, si se lleva
# varias palabras, si hay pausa alrededor, o si lo que se fue se repite justo
# despues. Uno de una sola palabra corta y sin pausa suele ser la misma palabra
# reconocida distinto en cada pasada del modelo, no algo que alguien corto.
# Valores de partida, hasta medir con material propio.
CORTE_LARGO = 1.0
CORTE_MUCHAS_PALABRAS = 4
CORTE_CON_PAUSA = 0.4
RUIDO_CORTO = 0.5

# Etiquetas de tipo, para leer el informe de un vistazo. Valores de partida.
TANGENTE = 6.0
MULETILLA = 3

# Un bloque 'replace' cuenta como corte solo si el crudo trae al menos estas
# palabras de mas que el entregado. Si los dos lados traen mas o menos la misma
# cantidad, es la misma frase reconocida distinto, no algo que se corto.
DIFERENCIA_MINIMA = 2

# Cuantas palabras despues del corte se miran para ver si lo cortado se repite.
VENTANA_REPETICION = 5


def normalizar(texto):
    """Token comparable: sin tildes, sin puntuacion, en minusculas.

    Las dos transcripciones salen de dos pasadas distintas del modelo sobre dos
    archivos distintos. La puntuacion y las tildes cambian entre pasadas aunque
    la palabra sea la misma, y cada diferencia de esas contaria como un corte.
    """
    plano = unicodedata.normalize('NFD', (texto or '').lower())
    sin_tildes = ''.join(c for c in plano if unicodedata.category(c) != 'Mn')
    return re.sub(r'[^a-z0-9]', '', sin_tildes)


def nombre_de_carpeta(texto, largo=60):
    """Nombre de carpeta ASCII que sale del nombre del archivo.

    Solo elige un default para --slug: no es un identificador que viaje a
    ningun lado. Por eso aca si se sanea, y se imprime cual quedo.
    """
    plano = unicodedata.normalize('NFKD', texto).encode('ascii', 'ignore').decode('ascii')
    limpio = re.sub(r'[^a-zA-Z0-9]+', '-', plano).strip('-').lower()
    return (limpio or 'video')[:largo].strip('-')


def mmss(segundos):
    segundos = max(0.0, float(segundos))
    return f'{int(segundos // 60)}:{int(segundos % 60):02d}'


def solapamiento(a0, a1, b0, b1):
    """Segundos en comun entre dos rangos. 0 si no se tocan."""
    return max(0.0, min(a1, b1) - max(a0, b0))


def transcribir(archivo, destino, modelo=None):
    """Corre el tool de transcripcion del estudio sobre un archivo.

    La salida de texto del hijo se descarta —imprime la transcripcion entera y
    taparia el informe— pero su stderr se deja pasar, que es por donde dice que
    modelo eligio y por donde se ve que avanza durante los minutos que tarda.
    """
    if not TRANSCRIBIR.exists():
        raise SystemExit(f'No encontre el tool de transcripcion en {TRANSCRIBIR}')
    # El idioma va fijo y no se deja a la deteccion de whisper: ver
    # config.IDIOMA_TRANSCRIPCION. Las dos transcripciones que se comparan
    # tienen que salir con el mismo, o las diferencias se leen como cortes.
    comando = [
        sys.executable, str(TRANSCRIBIR), str(archivo), '--palabras', '--json', str(destino),
        '--idioma', config.IDIOMA_TRANSCRIPCION,
    ]
    if modelo:
        comando += ['--modelo', modelo]
    destino.parent.mkdir(parents=True, exist_ok=True)
    resultado = subprocess.run(comando, stdout=subprocess.DEVNULL)
    if resultado.returncode != 0 or not destino.exists():
        raise SystemExit(
            f'No pude transcribir {archivo}. El detalle esta arriba, en lo que imprimio transcribir.py.',
        )


def mismo_archivo(a, b):
    """Si dos rutas nombran el mismo archivo. En Windows, sin mirar mayusculas."""
    return os.path.normcase(str(Path(a).resolve())) == os.path.normcase(str(Path(b).resolve()))


def origen_de(ruta_json):
    """El archivo del que salio una transcripcion, segun su campo 'archivo'.

    Lo escribe transcribir.py al lado de los segmentos. None si el JSON no se
    puede leer o no lo trae: en ese caso no hay forma de saber de que video es,
    y no se supone.
    """
    try:
        datos = json.loads(Path(ruta_json).read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(datos, dict) or not datos.get('archivo'):
        return None
    return str(datos['archivo'])


def transcripcion_de(archivo, cache, modelo=None, rehacer=False, ajena=False):
    """Transcribe, o reusa la transcripcion que ya esta en la carpeta de trabajo.

    Transcribir dos videos largos cuesta minutos de GPU y esta comparacion se
    corre varias veces sobre el mismo material mientras se lee el informe. La
    cache se invalida por fecha: si el archivo fuente quedo mas nuevo que su
    transcripcion, se rehace. Una cache sin invalidar, al reexportar el video
    con el mismo nombre, compara contra la transcripcion vieja sin avisar nada.

    La fecha sola no alcanza: tambien se compara el campo 'archivo' que
    transcribir.py guarda adentro. Con un analisis de varias partes,
    transcripcion.json es la del archivo 0 —por ejemplo la intro— y reusarla
    para otro archivo compara contra el video equivocado sin avisar. Si no
    coincide, una cache propia se rehace; una `ajena` (la escribio editar.py
    para otro archivo, y pisarla le rompe el analisis) aborta.

    Devuelve (datos, venia_de_cache). Lo segundo importa: el JSON no guarda con
    que modelo se hizo, y dos modelos distintos producen diferencias de
    reconocimiento que este script leeria como cortes.
    """
    cache = Path(cache)
    origen = Path(archivo)
    if not origen.exists():
        raise SystemExit(f'No existe: {origen}')
    de_cache = False
    if cache.exists():
        registrado = origen_de(cache)
        coincide = registrado is not None and mismo_archivo(registrado, origen)
        if not coincide:
            de_quien = (f'la transcripcion de {registrado}' if registrado
                        else 'una transcripcion sin archivo de origen registrado')
            if ajena:
                raise SystemExit(
                    f'{cache} es {de_quien}, no de {origen}. No se reemplaza porque es parte '
                    'del analisis de editar.py. Usar otra carpeta de trabajo (--carpeta o --slug).',
                )
            if not rehacer:
                print(f'{cache.name} es {de_quien}, no de {origen.name}: se rehace.', file=sys.stderr)
        elif not rehacer:
            if cache.stat().st_mtime >= origen.stat().st_mtime:
                de_cache = True
            else:
                print(f'{cache.name} quedo mas viejo que {origen.name}: se rehace.', file=sys.stderr)
    if not de_cache:
        transcribir(origen, cache, modelo)
    try:
        datos = json.loads(cache.read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError) as fallo:
        raise SystemExit(f'No pude leer {cache}: {fallo}') from fallo
    return datos, de_cache


def cache_del_crudo(carpeta, crudo):
    """Donde leer o escribir la transcripcion del crudo en la carpeta de trabajo.

    Si editar.py ya transcribio este archivo —como transcripcion.json o, en un
    analisis de varias partes, como transcripcion-<i>.json— se reusa esa: cual
    es la de este crudo lo dice el campo 'archivo', no el nombre. Si
    transcripcion.json existe pero es de otro archivo, no se pisa: el crudo va
    a transcripcion-crudo.json, que es de este script.

    Devuelve (ruta, ajena).
    """
    carpeta = Path(carpeta)
    principal = carpeta / 'transcripcion.json'
    partes = sorted(
        (r for r in carpeta.glob('transcripcion-*.json') if r.stem.split('-', 1)[1].isdigit()),
        key=lambda r: int(r.stem.split('-', 1)[1]),
    )
    for ruta in [principal] + partes:
        if ruta.exists():
            registrado = origen_de(ruta)
            if registrado and mismo_archivo(registrado, crudo):
                return ruta, True
    if not principal.exists():
        return principal, False
    propia = carpeta / 'transcripcion-crudo.json'
    print(
        f'{principal.name} es de {origen_de(principal) or "un archivo no registrado"}, no de '
        f'{Path(crudo).name}: el crudo se transcribe aparte, en {propia.name}.',
        file=sys.stderr,
    )
    return propia, False


def leer_palabras(datos, etiqueta):
    """Aplana la transcripcion del estudio a una lista de palabras con tiempo.

    Es el unico lugar que conoce el shape de `transcribir.py --palabras --json`:
    {'segmentos': [{'inicio','fin','texto','palabras':[{'inicio','fin','texto'}]}]}.

    Un segmento sin 'palabras' se saltea y se cuenta. Repartir el tiempo del
    segmento entre sus palabras seria inventarlo, y un corte con un tiempo
    inventado manda a mirar el minuto equivocado.
    """
    if not isinstance(datos, dict) or 'segmentos' not in datos:
        raise SystemExit(
            f'La transcripcion {etiqueta} no tiene "segmentos". Se espera el JSON que escribe '
            'tools/transcribir/transcribir.py --palabras --json.',
        )
    palabras = []
    sin_tiempos = 0
    for segmento in datos['segmentos']:
        crudas = segmento.get('palabras') or []
        if not crudas:
            sin_tiempos += 1
            continue
        for palabra in crudas:
            texto = str(palabra.get('texto', '')).strip()
            if not texto or not normalizar(texto):
                continue
            palabras.append({
                'inicio': float(palabra['inicio']),
                'fin': float(palabra['fin']),
                'texto': texto,
            })
    if not palabras:
        raise SystemExit(
            f'La transcripcion {etiqueta} no trae el tiempo de cada palabra, y sin eso no hay '
            'nada que alinear.\n'
            'Para rehacerla: python transcribir.py <archivo> --palabras --json <salida>',
        )
    if sin_tiempos:
        print(f'Transcripcion {etiqueta}: {sin_tiempos} segmentos sin tiempo de palabra, salteados.', file=sys.stderr)
    return palabras


def es_repeticion(tokens, i1, i2):
    """Si lo que se fue entre i1 e i2 vuelve a decirse pegado, antes o despues.

    Es el caso de arrancar una frase, no gustar como salio y decirla de nuevo:
    queda una sola de las dos.

    Mirar solo hacia adelante deja afuera la mitad de los casos.
    Verificado con dos transcripciones fabricadas: cuando una frase esta dos
    veces, difflib puede quedarse con la primera copia y borrar la segunda, y
    ahi la repeticion esta ATRAS del corte. Cual de las dos borra depende del
    texto que las rodea, asi que hay que mirar para los dos lados.
    """
    del_corte = tokens[i1:i2]
    if len(del_corte) < 2:
        return False
    ventana = len(del_corte) + VENTANA_REPETICION
    vecinos = (tokens[i2:i2 + ventana], tokens[max(0, i1 - ventana):i1])
    unicos = set(del_corte)
    minimo = max(2, round(0.6 * len(unicos)))
    return any(len(unicos & set(lado)) >= minimo for lado in vecinos)


def pausas_de(palabras, minimo=PAUSA_MINIMA):
    """Los huecos entre palabras que ya cuentan como pausa.

    No ve el aire del principio ni el del final del archivo, y eso esta bien:
    lo unico que se le pide es saber si un corte se llevo tambien silencio.
    """
    huecos = []
    for anterior, siguiente in zip(palabras, palabras[1:]):
        if siguiente['inicio'] - anterior['fin'] >= minimo:
            huecos.append((anterior['fin'], siguiente['inicio']))
    return huecos


def alinear(palabras_crudo, palabras_entregado, pausas):
    """Los bloques que estan en el crudo y no sobrevivieron en el entregado.

    `autojunk=False` no es decorativo: con listas largas difflib descarta por su
    cuenta los tokens que se repiten mucho —que en habla son justamente los mas
    frecuentes— y el alineamiento sale distinto segun el largo del material.

    Ojo con el costo: SequenceMatcher sobre dos listas de diez mil tokens (una
    hora de habla) es lento y crece mal. Para varias horas hay que trocear.
    """
    tokens_crudo = [normalizar(p['texto']) for p in palabras_crudo]
    tokens_entregado = [normalizar(p['texto']) for p in palabras_entregado]
    comparador = SequenceMatcher(None, tokens_crudo, tokens_entregado, autojunk=False)

    cortes = []
    for etiqueta, i1, i2, j1, j2 in comparador.get_opcodes():
        if etiqueta in ('equal', 'insert'):
            continue
        if etiqueta == 'replace' and (i2 - i1) - (j2 - j1) < DIFERENCIA_MINIMA:
            continue
        bloque = palabras_crudo[i1:i2]
        if not bloque:
            continue
        inicio = float(bloque[0]['inicio'])
        fin = float(bloque[-1]['fin'])
        texto = re.sub(r'\s+', ' ', ' '.join(p['texto'] for p in bloque)).strip()
        pausa = sum(solapamiento(inicio, fin, a, b) for a, b in pausas)
        duracion = fin - inicio
        cantidad = i2 - i1

        repeticion = es_repeticion(tokens_crudo, i1, i2)

        if (duracion >= CORTE_LARGO or cantidad >= CORTE_MUCHAS_PALABRAS
                or pausa >= CORTE_CON_PAUSA or repeticion):
            confianza = 'alta'
        elif cantidad == 1 and duracion < RUIDO_CORTO:
            confianza = 'baja'
        else:
            confianza = 'media'

        cortes.append({
            'inicio': round(inicio, 2),
            'fin': round(fin, 2),
            'duracion': round(duracion, 2),
            'palabras': cantidad,
            'texto': texto,
            'bloque': etiqueta,
            'pausa_solapada': round(pausa, 2),
            'repeticion': repeticion,
            'confianza': confianza,
        })
    return cortes


def clasificar(corte):
    """Etiqueta para leer el informe de un vistazo. La lectura fina es humana."""
    if corte['confianza'] == 'baja':
        return 'ruido (revisar)'
    if corte['repeticion']:
        return 'repeticion'
    if corte['duracion'] >= TANGENTE:
        return 'tangente larga'
    if corte['palabras'] <= MULETILLA:
        return 'falso arranque o muletilla'
    return 'frase cortada'


def segmentos_planos(datos):
    """Los segmentos sin las palabras: el texto de los dos videos, para releer."""
    return [
        {
            'inicio': round(float(segmento.get('inicio', 0.0)), 2),
            'fin': round(float(segmento.get('fin', 0.0)), 2),
            'texto': str(segmento.get('texto', '')).strip(),
        }
        for segmento in datos.get('segmentos', [])
    ]


def armar_resumen(crudo, entregado, palabras_crudo, palabras_entregado, cortes, pausas,
                  duracion_crudo, duracion_entregado, pausa_minima, modelo, de_cache):
    """Los numeros del informe, incluido el que la version anterior no tenia.

    El recorte va en dos medidas porque miden cosas distintas: sobre la duracion
    entra tambien el aire que se saco, y sobre las palabras queda solo el
    contenido que se fue. Un video con 30% de recorte por duracion y 5% por
    palabras es uno al que le sacaron silencios; al reves no existe.
    """
    reales = [c for c in cortes if c['confianza'] != 'baja']
    segundos_cortados = sum(c['duracion'] for c in reales)
    pausa_total = sum(b - a for a, b in pausas)

    # Control de coherencia: el entregado deberia medir lo que mide el crudo,
    # menos lo que se corto, menos el aire que se saco. Las pausas que caen
    # ADENTRO de un corte ya estan contadas en el corte, asi que se restan una
    # sola vez. Restar los dos totales enteros se va de largo justo en el
    # material donde mas pausas hay.
    pausa_fuera = sum(
        max(0.0, (b - a) - sum(solapamiento(a, b, c['inicio'], c['fin']) for c in reales))
        for a, b in pausas
    )
    estimado = duracion_crudo - segundos_cortados - pausa_fuera if duracion_crudo else None
    desvio = estimado - duracion_entregado if (estimado is not None and duracion_entregado) else None

    return {
        'crudo': str(crudo),
        'entregado': str(entregado),
        'duracion_crudo_s': round(duracion_crudo, 1) if duracion_crudo else None,
        'duracion_entregado_s': round(duracion_entregado, 1) if duracion_entregado else None,
        'recorte_duracion_pct': (
            round((duracion_crudo - duracion_entregado) / duracion_crudo * 100, 1)
            if duracion_crudo and duracion_entregado else None
        ),
        'recorte_palabras_pct': round((1 - len(palabras_entregado) / len(palabras_crudo)) * 100, 1),
        'palabras_crudo': len(palabras_crudo),
        'palabras_entregado': len(palabras_entregado),
        'n_cortes': len(cortes),
        'n_cortes_de_texto': len(reales),
        'n_repeticiones': sum(1 for c in reales if c['repeticion']),
        'n_ruido_descartado': len(cortes) - len(reales),
        'segundos_cortados_s': round(segundos_cortados, 1),
        'pausa_total_crudo_s': round(pausa_total, 1),
        'pausa_fuera_de_cortes_s': round(pausa_fuera, 1),
        'n_pausas': len(pausas),
        'pausa_minima_s': pausa_minima,
        'modelo_pedido': modelo,
        'transcripcion_crudo_de_cache': de_cache[0],
        'transcripcion_entregado_de_cache': de_cache[1],
        'estimado_entregado_s': round(estimado, 1) if estimado is not None else None,
        'desvio_control_s': round(desvio, 1) if desvio is not None else None,
    }


def informe(resumen, reales, ruido):
    """El informe legible. Va a stdout; el ruido de proceso va a stderr."""
    print('\n========== RESUMEN ==========')
    duracion_crudo = resumen['duracion_crudo_s']
    duracion_entregado = resumen['duracion_entregado_s']
    print(f'Crudo:     {mmss(duracion_crudo)} ({duracion_crudo:.0f}s)' if duracion_crudo
          else 'Crudo:     duracion no medida')
    print(f'Entregado: {mmss(duracion_entregado)} ({duracion_entregado:.0f}s)' if duracion_entregado
          else 'Entregado: duracion no medida')
    if resumen['recorte_duracion_pct'] is not None:
        print(f'Recorte sobre la duracion: {resumen["recorte_duracion_pct"]:.1f}%  '
              '(incluye el aire que se saco)')
    print(f'Recorte sobre el habla:    {resumen["recorte_palabras_pct"]:.1f}%  '
          f'({resumen["palabras_crudo"]} palabras -> {resumen["palabras_entregado"]})')
    print(f'Pausas en el crudo: {resumen["pausa_total_crudo_s"]:.0f}s en {resumen["n_pausas"]} huecos '
          f'(hueco minimo {resumen["pausa_minima_s"]}s)')
    print(f'Cortes de texto: {resumen["n_cortes_de_texto"]} ({resumen["segundos_cortados_s"]:.0f}s)  |  '
          f'repeticiones: {resumen["n_repeticiones"]}  |  descartados como ruido: '
          f'{resumen["n_ruido_descartado"]}')
    if resumen['desvio_control_s'] is not None:
        print(f'Control: crudo menos cortes menos pausas da {resumen["estimado_entregado_s"]:.0f}s, '
              f'y el entregado mide {duracion_entregado:.0f}s '
              f'(desvio {resumen["desvio_control_s"]:+.0f}s)')

    print('\n========== CORTES (por tiempo del crudo) ==========')
    if not reales:
        print('Ninguno: el alineamiento no encontro texto que este en el crudo y falte en el entregado.')
    for corte in sorted(reales, key=lambda c: c['inicio']):
        marca = '  [con pausa]' if corte['pausa_solapada'] >= CORTE_CON_PAUSA else ''
        print(f'[{mmss(corte["inicio"])}-{mmss(corte["fin"])}] {corte["duracion"]:>5.1f}s  '
              f'{corte["tipo"]:<28}{marca}  "{corte["texto"][:140]}"')

    if ruido:
        print('\n---------- descartados: probable ruido de reconocimiento ----------')
        for corte in sorted(ruido, key=lambda c: c['inicio']):
            print(f'[{mmss(corte["inicio"])}] {corte["duracion"]:>5.1f}s  "{corte["texto"][:80]}"')


def main():
    parser = argparse.ArgumentParser(
        description='Compara un video crudo con su version ya editada y reporta que se corto.',
    )
    parser.add_argument('--crudo', required=True, help='El archivo como salio de la camara')
    parser.add_argument('--editado', required=True,
                        help='El video ya editado o publicado. Es la unica fuente exacta de lo que se corto')
    parser.add_argument('--slug', default=None,
                        help='Carpeta de trabajo del video. Sin esto, se deriva del nombre del crudo')
    parser.add_argument('--carpeta', default=None,
                        help='Carpeta de trabajo por ruta, cuando no esta bajo workspace/editar/')
    parser.add_argument('--salida', default=None,
                        help='JSON de salida. Sin esto: <carpeta>/aprendizaje.json')
    parser.add_argument('--modelo', default=None,
                        help='Modelo de Whisper para las dos transcripciones. Tiene que ser el MISMO '
                             'en las dos: con modelos distintos, las diferencias de reconocimiento se '
                             'cuentan como cortes')
    parser.add_argument('--pausa', type=float, default=PAUSA_MINIMA,
                        help=f'Hueco entre palabras que cuenta como pausa (por defecto {PAUSA_MINIMA}s)')
    parser.add_argument('--rehacer', action='store_true',
                        help='Vuelve a transcribir aunque haya transcripcion en la carpeta')
    args = parser.parse_args()

    crudo = Path(args.crudo)
    entregado = Path(args.editado)
    if args.carpeta:
        carpeta = Path(args.carpeta)
        carpeta.mkdir(parents=True, exist_ok=True)
    else:
        carpeta = config.carpeta_trabajo(args.slug or nombre_de_carpeta(crudo.stem))
    salida = Path(args.salida) if args.salida else carpeta / 'aprendizaje.json'
    print(f'Carpeta de trabajo: {carpeta}', file=sys.stderr)

    # Las duraciones primero: son baratas y son lo que hace fallar temprano si
    # falta ffprobe. Descubrirlo despues de transcribir dos videos largos seria
    # tirar media hora de GPU.
    try:
        duracion_crudo = silencios.duracion_de(crudo)
        duracion_entregado = silencios.duracion_de(entregado)
    except RuntimeError as fallo:
        print(fallo, file=sys.stderr)
        return 1

    # El crudo comparte transcripcion con el resto del motor: si editar.py ya la
    # escribio en esta carpeta, esto no vuelve a gastar GPU. Cual de sus
    # transcripciones es la de este crudo lo dice el campo 'archivo', no el nombre.
    print('[1/3] Transcripcion del crudo...', file=sys.stderr)
    cache_crudo, crudo_ajena = cache_del_crudo(carpeta, crudo)
    datos_crudo, crudo_de_cache = transcripcion_de(
        crudo, cache_crudo, args.modelo, args.rehacer, ajena=crudo_ajena)
    print('[2/3] Transcripcion del entregado...', file=sys.stderr)
    datos_entregado, entregado_de_cache = transcripcion_de(
        entregado, carpeta / 'transcripcion-entregado.json', args.modelo, args.rehacer)

    if crudo_de_cache != entregado_de_cache and not args.modelo:
        # El JSON de transcripcion no guarda con que modelo se hizo, asi que
        # esto es lo mas que se puede afirmar sin inventar.
        print(
            'Aviso: una de las dos transcripciones venia de la carpeta y la otra se hizo ahora. Si no '
            'salieron del mismo modelo, parte de lo que aparece como corte es diferencia de '
            'reconocimiento. Para descartarlo: --rehacer, o --modelo <nombre> en las dos.',
            file=sys.stderr,
        )

    palabras_crudo = leer_palabras(datos_crudo, 'del crudo')
    palabras_entregado = leer_palabras(datos_entregado, 'del entregado')

    print('[3/3] Alineando...', file=sys.stderr)
    pausas = pausas_de(palabras_crudo, args.pausa)
    cortes = alinear(palabras_crudo, palabras_entregado, pausas)
    for corte in cortes:
        corte['tipo'] = clasificar(corte)

    resumen = armar_resumen(
        crudo, entregado, palabras_crudo, palabras_entregado, cortes, pausas,
        duracion_crudo, duracion_entregado, args.pausa, args.modelo,
        (crudo_de_cache, entregado_de_cache),
    )

    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_text(
        json.dumps(
            {
                'resumen': resumen,
                'cortes': cortes,
                'transcripcion_crudo': segmentos_planos(datos_crudo),
                'transcripcion_entregado': segmentos_planos(datos_entregado),
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding='utf-8',
    )

    informe(resumen,
            [c for c in cortes if c['confianza'] != 'baja'],
            [c for c in cortes if c['confianza'] == 'baja'])
    print(f'\nDetalle completo en {salida}')
    print('Lo que se aprenda de esto lo consolida una persona: el sistema no escribe criterio solo.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
