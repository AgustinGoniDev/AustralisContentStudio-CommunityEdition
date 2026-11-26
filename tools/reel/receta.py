#!/usr/bin/env python3
"""
The recipe of a body (receta del cuerpo): what the edit of one body decided once, for every
variant of that body in one level.

WHY. A batch crosses hooks with bodies: one body take goes into several variants, each with
its own hook, speed, look and music (decision 52). Until lote 2 every variant paid its own
Claude session, although the variants of a body share the same cuts, the same cards and the
same corrected text: lote 2's hand-written producir.py held those decisions once per body, in
seconds of the take, and converted them for each variant. This module is that script turned
into a tool (issue #98, decision 80 of docs/ARQUITECTURA.md). One Claude session per body and
level edits the PILOT and writes the recipe; every variant of the body, the pilot included, is
rendered from it by `reel.py variante`, the one render function.

THE COORDINATES do not depend on the speed or the hook of a variant:
  - cuts in seconds of the body take (the file the body was recorded in), and the hooks' own
    cuts and words in seconds of each hook take;
  - anchors counted from the body's first word, never from the reel's start: a hook that says
    a word of the body does not shift the cards (`ocurrencia_absoluta`);
  - zooms anchored to the word they land before, on the variant's last seam (`resolver_zooms`);
  - the corrected text as words in seconds of the takes, transplanted into each variant by time
    (`trasplantar`), so every variant shows the same subtitles.
A variant's joined source (variantes.py armar) is the hook cut [g0, g1] of its hook take and
then the body cut [c0, c1] of the body take, joined at `union`; `reel.py fuente` speeds it by
`vel` before the cut. So, in the variant's sped-up source:
    body-take second t   ->  s = (t - c0 + union) / vel
    hook-take second t   ->  s = (t - g0) / vel
which is exactly what lote 2's producir.py did ((a + union - inicio_cuerpo) / vel).

THE PILOT is the longest variant of the body: the largest source duration over its speed
(ties: the lower speed, then the code). The definition calls it «el gancho más largo a la
velocidad más baja»; when those are two variants, the longest is the worst combination, which
is what the pilot is for (`elegir_piloto`).

THE FINGERPRINTS are sha256 over canonical JSON (sorted keys, numbers rounded to 3 decimals):
the recipe's (`huella_receta`, over what renders: same decisions, same hash), and one per stage
of a variant's render (`huellas_de_etapas`), chained, so a stage runs again only when what it
reads changed (`etapas_a_correr`).

THE SISTERS (issue #99). Every variant of the body, the pilot included, is delivered by the same
function from a closed version, and the delivery records the fingerprint of all it was made from
(`huella_de_entrada`): delivering again with nothing changed renders nothing (`sin_cambios`). A
variant the recipe cannot render alone (`NoSaleSola`) gets its own copy of the recipe
(`copia_propia`), which the worker hands to a Claude edit of that variant only: the other variants
are not held back.

Files, in the batch folder (workspace/editar/<lote>/recetas/<idea>-<nivel>/):
  receta.json            the current recipe: "abierta" during a body edit, "cerrada" after it
  historial/<h16>.json   every closed version, never rewritten; renders read one by hash
  analisis/              the body's words at 1.0x in seconds of the take (cuerpo.txt, cuerpo.json)
                         and each hook's Whisper words (gancho-<L>.json)
  variantes/<slug>.json  a variant's own recipe, copied from a closed version of the body's; its
                         closed versions also go to historial/
Pure functions only, apart from reading and writing the recipe itself: reel.py runs the tools.
"""

import copy
import difflib
import hashlib
import json
import math
import os
import re
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent

sys.path.insert(0, str(HERE))
import sello  # noqa: E402  reel/sello.py: the crop of a sello's base zoom, for the chin of another variant

RECETA_VERSION = 1
"""The version of the recipe format and of the way a variant is rendered from it. It enters the
recipe's fingerprint and the first stage's: raise it when either changes."""

TIPO = 'receta-cuerpo'
NIVELES = ('mid',)
"""The levels a recipe exists for. It starts with Tarjetas (supuesto 5 of the epic #77, the level
of both real batches); Simple and Dopamínica come later."""

TOPE_S = 60
"""The longest a reel may last, in seconds: REEL_CAP_S of panel/lib/reels/duration.ts. The worker
passes that value; this is the terminal's default, and test_receta.py fails when they differ."""

TITULO_MAX_LINEAS = 2
TITULO_MAX_LINEA = 24
"""The hook's title on top: two lines at most, 24 characters each. Montserrat 800 at 52 px in
capitals, without wrapping (mg_reel.py «titulo»): a line of 24 W, the widest letter, fits in the
1080 px of the frame."""

ZOOM_COSTURA_MAXIMA = 3.0
"""A zoom lands on the variant's last seam before its anchor word, at most this many seconds
before it: further away, the zoom would land on another sentence."""

COLA_DE_AIRE = 0.06
"""The last seconds of a variant's source cut away: trailing air after the last word. Lote 2 cut
it in every variant (producir.py); variantes.py leaves 0.12 s after the voice, so a longer cut
would clip the last word. Since #95 the source's sound already ends with its image
(reel.py conformar_sonido): this keeps a recipe's render as long as the 12/11 version."""

TOPE_PECHO = 1490
"""The lowest a chest graphic may reach, in pixels of the 1080x1920 frame: the subtitle line
starts at about 1513 (reel.py linea_de_subtitulos) and the skill keeps the graphics above 1490."""

MARGEN_MENTON = 20
"""Pixels a chest graphic keeps below the chin, so it never covers the face."""

TIPOS_PECHO = ('tarjeta', 'cinetica', 'palabra', 'lista', 'versus', 'tipeo', 'burbuja', 'union', 'onda')
"""The mg_reel overlays drawn over the chest. The title, the closing plate (impacto) and the
full-screen grid are not chest graphics: they are measured by other rules or cover by design."""

CLAVES_ANCLA = ('desde', 'hasta', 'en', 'tachar')
"""The keys of an mg_reel plan that hold an anchor."""

MARCADORES = ('{titulo}', '{palabra}')
"""The only placeholders a recipe's plan may carry: each variant fills them with its own hook's
title and its call word."""

ETAPAS = ('fuente', 'corte', 'texto', 'encuadre', 'insertos', 'graficos', 'musica')
"""The stages of a variant's render, in order (`reel.py variante`)."""

TEXTO_PARECIDO_MINIMO = 0.6
"""The least similarity (difflib, over normalized words) between what a variant's Whisper heard
in a tramo and the recipe's words placed there, when both have three words or more. Measured on
lote 2's six variants rendered from their 12/11 recipes (issue #99): the lowest tramo was 0.8
(1A·T, 1B·T and 1C·T; 0.94 to 1 in body 2), so it stays at 0.6, the lower of 0.6 and that
minimum less 0.1."""

TEXTO_PERDIDAS_CADA = 50
"""Recipe words a variant may lose outside the recipe's own cuts: one every this many."""

CLAVES = ('tipo', 'version', 'estado', 'lote', 'idea', 'nivel', 'huella', 'base', 'cerrada_en', 'cuerpo', 'ganchos',
          'piloto', 'cortes', 'texto', 'zooms', 'insertos', 'plan', 'geometria', 'estimacion', 'decisiones', 'avisos',
          'nota', 'reglas', 'variante')
"""`variante` is set only in a variant's own recipe (issue #99): the id of the one variant it renders. A body's
recipe has none, or null."""
CLAVES_CUERPO = ('archivo', 'corte', 'firma')
CLAVES_GANCHO = ('archivo', 'corte', 'texto', 'palabras', 'titulo', 'cortes')
CLAVES_TITULO = ('texto', 'de', 'origen')
ORIGENES_TITULO = ('campo', 'propuesto')
CLAVES_CORTE = ('desde', 'hasta', 'origen', 'texto')
ORIGENES_CORTE = ('contenido', 'ruido', 'marca')
CLAVES_PALABRA = ('texto', 'inicio', 'fin')
CLAVES_ZOOM = ('costura_antes_de', 'zoom')
CLAVES_INSERTO = ('nombre', 'archivo', 'recorte', 'tramo', 'desde', 'hasta', 'caja', 'radio', 'desenfocar')
CLAVES_PILOTO = ('id', 'slug', 'velocidad', 'motivo')
CLAVES_GEOMETRIA = ('zoom_sello_maximo', 'cajas', 'medida_en')
CLAVES_ESTIMACION = ('piloto_s', 'tope_s', 'medida_s', 'hermanas_s', 'aviso')

NOMBRES_DE_TIPO = {'tarjeta': 'la tarjeta', 'cinetica': 'el texto cinético', 'titulo': 'el título', 'impacto': 'la placa',
                   'palabra': 'la palabra', 'lista': 'la lista', 'versus': 'el versus', 'tipeo': 'el tipeo',
                   'burbuja': 'la burbuja', 'union': 'la unión', 'onda': 'la onda', 'grilla': 'la grilla'}


class NoSaleSola(RuntimeError):
    """A variant that the recipe cannot render without Claude, with the reason for the person.

    `codigo` is one of texto_no_coincide, ancla_no_encontrada, encuadre_rechazado, geometria and
    titulo_no_entra; `etapa` is the stage that found it."""

    def __init__(self, codigo, motivo, etapa):
        super().__init__(motivo)
        self.codigo, self.motivo, self.etapa = codigo, motivo, etapa


class SinCambios(RuntimeError):
    """A delivery asked for with nothing new to render: the variant's current reel already came out of the same
    recipe version, source and settings (`sin_cambios`), and its file is still the one delivered."""


# ---------------------------------------------------------------- helpers

def ahora():
    return datetime.now().astimezone().isoformat(timespec='seconds')


def segundos(valor, decimales=1):
    """A number of seconds as the person reads it: «63,4»."""
    return f'{valor:.{decimales}f}'.replace('.', ',')


def numero(valor):
    """A number as the person reads it, without trailing zeros: «1,08», «1»."""
    return f'{valor:g}'.replace('.', ',')


def es_numero(valor):
    return isinstance(valor, (int, float)) and not isinstance(valor, bool) and math.isfinite(valor)


def _mg():
    """mg_reel.py, for its word normalization and its word loading: imported, never copied (one engine per job)."""
    carpeta = str(TOOLS / 'motion')
    if carpeta not in sys.path:
        sys.path.insert(0, carpeta)
    import mg_reel  # noqa: PLC0415
    return mg_reel


def leer_receta(ruta):
    ruta = Path(ruta)
    if not ruta.is_file():
        raise ValueError(f'No existe la receta {ruta}: la deja reel.py receta preparar.')
    try:
        datos = json.loads(ruta.read_text(encoding='utf-8'))
    except json.JSONDecodeError as error:
        raise ValueError(f'{ruta} no es un JSON válido: {error}') from error
    if not isinstance(datos, dict) or datos.get('tipo') != TIPO:
        raise ValueError(f'{ruta} no es la receta de un cuerpo (tipo {TIPO!r}).')
    return datos


def escribir_receta(ruta, datos):
    """The recipe written whole or not at all: a render may read it at any moment."""
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    parcial = ruta.with_name(ruta.name + '.parcial')
    parcial.write_text(json.dumps(datos, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    os.replace(parcial, ruta)


def carpeta_de_recetas(lote_dir, idea, nivel):
    return Path(lote_dir) / 'recetas' / f'{idea}-{nivel}'


def ruta_de_receta(lote_dir, idea, nivel):
    return carpeta_de_recetas(lote_dir, idea, nivel) / 'receta.json'


def ruta_de_version(carpeta, huella):
    return Path(carpeta) / 'historial' / f'{huella[:16]}.json'


def ruta_propia(carpeta, slug):
    """A variant's own recipe, in its body's recipe folder."""
    return Path(carpeta) / 'variantes' / f'{slug}.json'


# ---------------------------------------------------------------- fingerprints

def _canonico(valor):
    """The value as it is hashed: every number a float rounded to 3 decimals, so 1 and 1.0, or
    46.913 and 46.9130000001, give the same hash."""
    if valor is None or isinstance(valor, (bool, str)):
        return valor
    if es_numero(valor):
        redondeado = round(float(valor), 3)
        return 0.0 if redondeado == 0 else redondeado
    if isinstance(valor, dict):
        return {str(clave): _canonico(sub) for clave, sub in valor.items()}
    if isinstance(valor, (list, tuple)):
        return [_canonico(sub) for sub in valor]
    raise TypeError(f'No se puede tomar la huella de {type(valor).__name__}.')


def huella_de(valor):
    """sha256 of the canonical JSON of a value: sorted keys, no spaces, numbers rounded."""
    texto = json.dumps(_canonico(valor), sort_keys=True, separators=(',', ':'), ensure_ascii=False)
    return hashlib.sha256(texto.encode('utf-8')).hexdigest()


def _tramos(cortes):
    return [[c.get('desde'), c.get('hasta')] for c in cortes or [] if isinstance(c, dict)]


def _cortes_que_renderizan(cortes):
    """The cuts as they render: their seconds and whether each is a noise cut, whose edges the engine refines (issue
    #99), or one that takes words out and stays where it was written."""
    return [[c.get('desde'), c.get('hasta'), c.get('origen') == 'ruido'] for c in cortes or [] if isinstance(c, dict)]


def material_de_huella(receta):
    """What a recipe's fingerprint covers: what renders a variant. Not the state, the pilot, the
    measures, the decisions written for the person, the warnings, the note or the rules."""
    ganchos = {}
    for letra, gancho in (receta.get('ganchos') or {}).items():
        gancho = gancho if isinstance(gancho, dict) else {}
        ganchos[letra] = {'archivo': gancho.get('archivo'), 'corte': gancho.get('corte'),
                          'palabras': gancho.get('palabras') or [],
                          'titulo': (gancho.get('titulo') or {}).get('texto'), 'cortes': _tramos(gancho.get('cortes'))}
    return {'version': receta.get('version'), 'nivel': receta.get('nivel'), 'cuerpo': receta.get('cuerpo'),
            'ganchos': ganchos, 'cortes': _cortes_que_renderizan(receta.get('cortes')), 'texto': receta.get('texto'),
            'zooms': receta.get('zooms') or [], 'insertos': receta.get('insertos') or [], 'plan': receta.get('plan')}


def huella_receta(receta):
    return huella_de(material_de_huella(receta))


CLAVES_DE_ENTRADA = ('velocidad', 'sello', 'musica', 'llamado', 'palabra', 'texto_gancho')
"""The variant settings that change a reel rendered from a recipe: they enter its input fingerprint."""


def huella_de_entrada(receta, variante, titulo):
    """The fingerprint of everything a delivered render of one variant is made from (issue #99): the recipe version,
    the variant's source, its level, the settings that change the reel, the title it draws and the version of the
    tool. The delivery records it (`edicion.entrega.huella_entrada`); the same fingerprint, with the delivered file
    still intact, is «sin cambios» (`sin_cambios`). The title is the one the variant draws (`titulo_de_variante`), so a
    new version that only changes where a title came from still renders again."""
    ajustes = variante.get('ajustes') or {}
    return huella_de({'receta': receta.get('huella'), 'fuente': (variante.get('fuente') or {}).get('sha256'),
                      'nivel': variante.get('nivel'), 'ajustes': {clave: ajustes.get(clave) for clave in CLAVES_DE_ENTRADA},
                      'titulo': titulo, 'herramienta': RECETA_VERSION})


def sin_cambios(edicion, huella_entrada, sha256_actual):
    """Whether delivering again would make nothing new: the variant's current delivery came out of this same input
    fingerprint and its file still hashes to what was delivered (`sha256_actual`: the file's hash now, None when the
    file is gone). A retried job, a pilot delivered twice or a variant processed again with nothing changed then
    renders nothing and writes nothing (#101 criterion 2)."""
    edicion = edicion if isinstance(edicion, dict) else {}
    entrega = edicion.get('entrega') if isinstance(edicion.get('entrega'), dict) else {}
    return (edicion.get('estado') == 'lista' and bool(huella_entrada) and entrega.get('huella_entrada') == huella_entrada
            and sha256_actual is not None and sha256_actual == entrega.get('sha256'))


def es_propia(receta):
    """Whether a recipe is a variant's own copy (`receta copiar`), not its body's."""
    return isinstance(receta.get('variante'), str) and bool(receta['variante'].strip())


# ---------------------------------------------------------------- the person's rules, answered (issue #104)

AVISO_SIN_RESPUESTA = 'La edición no dijo qué hizo con la regla'
"""The start of the warning for a rule an edit did not answer: the panel reads it (`reglas-aplicadas.ts`)."""

ENV_REGLAS = 'HUB_REGLAS_ENVIADAS'
"""The rules the worker sent to a reel's edit, as JSON `[{"id", "texto"}]`: set in the environment of the Claude
session (and so of the commands it runs) and of the `receta cerrar` that closes a body's session. Outside the worker
it is not set, and the answers are kept as the session wrote them."""


def reglas_enviadas(crudo):
    """The list of HUB_REGLAS_ENVIADAS, [{id, texto}], or None when it is not set or does not have that shape."""
    if crudo is None or not crudo.strip():
        return None
    try:
        datos = json.loads(crudo)
    except ValueError:
        print(f'AVISO: {ENV_REGLAS} no es JSON: las respuestas a las reglas quedan como las escribió la edición.')
        return None
    if not isinstance(datos, list) or not all(isinstance(r, dict) and 'id' in r and isinstance(r.get('texto'), str)
                                              for r in datos):
        print(f'AVISO: {ENV_REGLAS} no es una lista de reglas: las respuestas quedan como las escribió la edición.')
        return None
    return datos


def _id_de_regla(valor):
    """A rule's id as text, whether the answer wrote 12, "12" or "[12]"; None when there is none."""
    if valor is None or isinstance(valor, bool):
        return None
    texto = str(valor).strip().strip('[]').strip()
    return texto or None


def reglas_respondidas(enviadas, respuestas):
    """(reglas, avisos): what the edit did with each rule it was sent, in the order sent, each with the rule's text
    as it was sent, and a warning for each rule it did not answer. An answer to a rule it was not sent is left out.
    Without the list sent (None), the answers as they are, and no warning."""
    lista = [r for r in (respuestas or []) if isinstance(r, dict)]
    if enviadas is None:
        return lista, []
    por_id = {}
    for respuesta in lista:
        clave = _id_de_regla(respuesta.get('id'))
        if clave is not None and clave not in por_id:
            por_id[clave] = respuesta
    reglas, avisos = [], []
    for regla in enviadas:
        respuesta = por_id.get(_id_de_regla(regla['id']))
        if respuesta is None:
            avisos.append(f'{AVISO_SIN_RESPUESTA} «{regla["texto"]}».')
        else:
            reglas.append(dict(respuesta, id=regla['id'], texto=regla['texto']))
    return reglas, avisos


def con_reglas_respondidas(datos, enviadas):
    """`datos` (a recipe, or what an edit decided) with its `reglas` checked against the rules sent, and in its
    `avisos` a warning for each one without an answer. The warnings of an earlier check go (a recipe reopened for a
    fix keeps its avisos), so a rule answered now is not said to be missing."""
    reglas, faltan = reglas_respondidas(enviadas, datos.get('reglas'))
    if enviadas is None:
        return dict(datos, reglas=reglas)
    avisos = [a for a in (datos.get('avisos') or []) if not (isinstance(a, str) and a.startswith(AVISO_SIN_RESPUESTA))]
    return dict(datos, reglas=reglas, avisos=avisos + faltan)


def copia_propia(receta, variante_id):
    """A variant's own recipe: an open copy of the body's closed version that renders only that variant (issue #99).

    The body's decisions, warnings and rules travel with it, so the card still says what was decided for the body;
    `base` is the body version it copied, which a later edit of the copy keeps (`reabrir`)."""
    if receta.get('estado') != 'cerrada' or not receta.get('huella'):
        raise ValueError('Se copia una versión cerrada de la receta del cuerpo (historial/<huella>.json).')
    if es_propia(receta):
        raise ValueError(f'Esa es la receta propia de {receta["variante"]}, no la del cuerpo.')
    copia = copy.deepcopy(receta)
    copia.update(estado='abierta', base=receta['huella'], huella=None, cerrada_en=None, variante=variante_id, nota=None)
    return copia


def _sin_marcas(texto):
    """A title as it reads, without its line breaks (|) and its accent (*)."""
    return ' '.join(str(texto or '').replace('|', ' ').replace('*', '').split())


def partir_titulo(texto):
    """A title written in a hook field, as the variant draws it: without an accent, with the person's own line break
    when the field has one (|), and otherwise split at the space nearest its middle when it does not fit one line."""
    lineas = [' '.join(linea.replace('*', '').split()) for linea in str(texto or '').split('|')]
    lineas = [linea for linea in lineas if linea]
    if len(lineas) != 1 or len(lineas[0]) <= TITULO_MAX_LINEA:
        return '|'.join(lineas)
    plano = lineas[0]
    espacios = [i for i, c in enumerate(plano) if c == ' ']
    if not espacios:
        return plano
    medio = min(espacios, key=lambda i: (abs(i - len(plano) / 2), i))
    return f'{plano[:medio]}|{plano[medio + 1:]}'


def titulo_de_variante(receta, letra, texto_gancho):
    """(the title a variant draws on top, a warning or None).

    The recipe's title, with its line break and its accent, while the variant's hook field is empty or still says
    what the title was made from (`titulo.de`, or the title itself). When the person changed the field after the
    body edit, the field's text, split near the middle when it does not fit one line and without an accent, with a
    warning that says so (§6.3 of the design): a written title is the person's and is never replaced. Never
    invented and never the request in its place: the panel writes an empty field for it (decision 75)."""
    titulo = ((receta.get('ganchos') or {}).get(letra) or {}).get('titulo') or {}
    de_la_receta = titulo.get('texto')
    campo = ' '.join(str(texto_gancho or '').split())
    if not campo:
        return de_la_receta, None
    norm = _mg().norm
    if norm(_sin_marcas(campo)) in (norm(_sin_marcas(titulo.get('de'))), norm(_sin_marcas(de_la_receta))):
        return de_la_receta, None
    texto = partir_titulo(campo)
    return texto, (f'El título del gancho {letra} cambió en su campo después de la edición del cuerpo: sale '
                   f'«{texto.replace("|", " / ")}», como está escrito, sin el acento de la edición.')


# ---------------------------------------------------------------- a variant's coordinates

def tomas_de(variante):
    return {t.get('rol'): t for t in (variante.get('fuente') or {}).get('tomas') or []}


def mapa_de_variante(variante):
    """Where a variant's hook and body sit in its sped-up source: union, speed and both take cuts."""
    fuente = variante.get('fuente') or {}
    tomas = tomas_de(variante)
    if fuente.get('estado') != 'lista' or 'gancho' not in tomas or 'cuerpo' not in tomas or not fuente.get('union'):
        raise ValueError(f'La variante {variante.get("id")} no tiene su fuente de gancho y cuerpo armada '
                         '(variantes.py armar).')
    return {'id': variante.get('id'), 'slug': variante.get('slug'), 'letra': variante.get('gancho'),
            'union': float(fuente['union']['segundo']), 'vel': float((variante.get('ajustes') or {}).get('velocidad') or 1.0),
            'gancho': [float(x) for x in tomas['gancho']['corte']], 'cuerpo': [float(x) for x in tomas['cuerpo']['corte']],
            'duracion': float(fuente.get('duracion') or 0.0)}


def a_fuente(segundo, mapa, rol='cuerpo'):
    """A second of the body take (or of the hook take) as a second of the variant's sped-up source."""
    if rol == 'gancho':
        return (segundo - mapa['gancho'][0]) / mapa['vel']
    return (segundo - mapa['cuerpo'][0] + mapa['union']) / mapa['vel']


def a_toma_en(segundo, mapa, rol):
    """A second of the variant's sped-up source as a second of the given take."""
    j = segundo * mapa['vel']
    if rol == 'gancho':
        return mapa['gancho'][0] + j
    return j - mapa['union'] + mapa['cuerpo'][0]


def a_toma(segundo, mapa):
    """A second of the variant's sped-up source as (rol, second of its take): before the union, the hook."""
    rol = 'gancho' if segundo * mapa['vel'] < mapa['union'] else 'cuerpo'
    return rol, a_toma_en(segundo, mapa, rol)


def firma_del_cuerpo(variante):
    """The identity of the body take a variant was built from: file, size, date and cut."""
    toma = tomas_de(variante).get('cuerpo') or {}
    material = [toma.get('archivo'), toma.get('bytes'), toma.get('modificado'), toma.get('corte')]
    return hashlib.sha256(json.dumps(material, sort_keys=True).encode('utf-8')).hexdigest()[:16]


def gancho_de(variante):
    """(file, cut) of a variant's hook take: what a recipe's hook must be the same as."""
    toma = tomas_de(variante).get('gancho') or {}
    return toma.get('archivo'), [round(float(x), 3) for x in toma.get('corte') or []]


def elegir_piloto(variantes):
    """(pilot, why): the longest variant of a body, its source over its speed; ties go to the lower
    speed, then to the code."""
    if not variantes:
        raise ValueError('El cuerpo no tiene variantes con la fuente armada.')

    def largo(v):
        return float(v['fuente']['duracion']) / float(v['ajustes']['velocidad'])

    piloto = sorted(variantes, key=lambda v: (-round(largo(v), 3), float(v['ajustes']['velocidad']), str(v.get('id'))))[0]
    fuente, vel = float(piloto['fuente']['duracion']), float(piloto['ajustes']['velocidad'])
    return piloto, (f'la que más dura: {segundos(fuente)} s de fuente a {numero(vel)}× = {segundos(fuente / vel)} s')


# ---------------------------------------------------------------- the shape

def _palabras_validas(palabras, donde):
    problemas = []
    if not isinstance(palabras, list):
        return [f'{donde} es una lista de palabras']
    for i, p in enumerate(palabras):
        if not isinstance(p, dict) or set(p) != set(CLAVES_PALABRA):
            problemas.append(f'{donde}[{i}] lleva texto, inicio y fin')
            continue
        if not isinstance(p['texto'], str) or not p['texto'].strip():
            problemas.append(f'{donde}[{i}] no tiene texto')
        if not (es_numero(p['inicio']) and es_numero(p['fin']) and p['inicio'] <= p['fin']):
            problemas.append(f'{donde}[{i}] («{p.get("texto")}») tiene los tiempos al revés o sin número')
    return problemas


def _cortes_validos(cortes, limites, donde):
    problemas = []
    if not isinstance(cortes, list):
        return [f'{donde} es una lista']
    previo = None
    for i, corte in enumerate(cortes):
        if not isinstance(corte, dict):
            problemas.append(f'{donde}[{i}] es un objeto con desde, hasta, origen y texto')
            continue
        sobran = sorted(set(corte) - set(CLAVES_CORTE))
        if sobran:
            problemas.append(f'{donde}[{i}] no lleva {sobran}')
        desde, hasta = corte.get('desde'), corte.get('hasta')
        if not (es_numero(desde) and es_numero(hasta) and desde < hasta):
            problemas.append(f'{donde}[{i}] va de un segundo a otro mayor; vino {desde}-{hasta}')
            continue
        if corte.get('origen') not in ORIGENES_CORTE:
            problemas.append(f'{donde}[{i}]: "origen" vale {", ".join(ORIGENES_CORTE)}')
        if limites and (desde < limites[0] - 1e-3 or hasta > limites[1] + 1e-3):
            problemas.append(f'{donde}[{i}] ({desde}-{hasta}) cae fuera de la toma ({limites[0]}-{limites[1]} s)')
        if previo is not None and desde < previo - 1e-6:
            problemas.append(f'{donde}[{i}] empieza antes de que termine el anterior: van ordenados y sin pisarse')
        previo = hasta
    return problemas


def es_ancla(valor):
    return isinstance(valor, dict) and (isinstance(valor.get('palabra'), str) or isinstance(valor.get('frase'), str))


def _ancla_valida(ancla, donde):
    problemas = []
    if 'palabra' in ancla and 'frase' in ancla:
        problemas.append(f'{donde}: un ancla lleva "palabra" o "frase", no las dos')
    if isinstance(ancla.get('palabra'), str) and len(ancla['palabra'].split()) != 1:
        problemas.append(f'{donde}: "palabra" es una sola palabra («{ancla["palabra"]}»); para varias va "frase"')
    texto = ancla.get('frase') if isinstance(ancla.get('frase'), str) else ancla.get('palabra')
    if not str(texto or '').strip():
        problemas.append(f'{donde}: el ancla no tiene palabras')
    ocurrencia = ancla.get('ocurrencia', 1)
    if isinstance(ocurrencia, bool) or not isinstance(ocurrencia, int) or ocurrencia < 1:
        problemas.append(f'{donde}: "ocurrencia" es un entero desde 1, contado desde la primera palabra del cuerpo')
    if 'desfase' in ancla and not es_numero(ancla['desfase']):
        problemas.append(f'{donde}: "desfase" son segundos')
    return problemas


def _recorrer(valor, ruta, visitar):
    """Every anchor under `valor`, depth first, as visitar(anchor, where)."""
    if isinstance(valor, dict):
        if es_ancla(valor):
            visitar(valor, ruta)
            return
        for clave, sub in valor.items():
            _recorrer(sub, f'{ruta}.{clave}', visitar)
    elif isinstance(valor, list):
        for i, sub in enumerate(valor):
            _recorrer(sub, f'{ruta}[{i}]', visitar)


def nombre_de_overlay(overlay, k=0):
    return overlay.get('nombre') or overlay.get('chip') or overlay.get('tipo') or f'gráfico {k + 1}'


def nombre_de_ventana(overlay):
    """The name mg_reel gives an overlay's window in meta.json: its "nombre" for the newer types, its "chip" for the
    cards of the REA reels, else its type. A chest graphic's box is kept under it."""
    if overlay.get('tipo') in _mg().TIPOS_NUEVOS:
        return overlay.get('nombre') or overlay['tipo']
    return overlay.get('chip') or overlay['tipo']


def cargar_palabras(ruta):
    """A variant's corrected words as mg_reel's anchors see them (mg_reel.cargar_palabras)."""
    return _mg().cargar_palabras(ruta)


def anclas_del_plan(plan):
    """(where, overlay, anchor) for every anchor of an mg_reel plan, in order; overlay is None for
    the plan-level effects (zoom, sfx, emojis...)."""
    salida = []
    for k, overlay in enumerate(plan.get('overlays') or []):
        if isinstance(overlay, dict):
            _recorrer(overlay, f'plan.overlays[{k}]', lambda a, r, o=overlay: salida.append((r, o, a)))
    for clave, sub in plan.items():
        if clave != 'overlays':
            _recorrer(sub, f'plan.{clave}', lambda a, r: salida.append((r, None, a)))
    return salida


def _valores_sueltos(valor, ruta, problemas):
    """Anchors written as a bare word or a second: a word may repeat in the hook, a second changes
    with the speed and the hook. Only 0 (the reel's start) is allowed, as a "desde"."""
    if isinstance(valor, dict):
        for clave, sub in valor.items():
            if clave in CLAVES_ANCLA and not isinstance(sub, (dict, list)):
                if isinstance(sub, str):
                    problemas.append(f'{ruta}.{clave}: el ancla «{sub}» va como {{"palabra": "{sub}", "ocurrencia": n}}, '
                                     'contada desde la primera palabra del cuerpo')
                elif es_numero(sub) and not (clave == 'desde' and sub == 0):
                    problemas.append(f'{ruta}.{clave}: un segundo fijo ({sub}) cambia con la velocidad y el gancho de cada '
                                     'variante; va anclado a una palabra')
            _valores_sueltos(sub, f'{ruta}.{clave}', problemas)
    elif isinstance(valor, list):
        for i, sub in enumerate(valor):
            _valores_sueltos(sub, f'{ruta}[{i}]', problemas)


def _textos(valor):
    if isinstance(valor, str):
        yield valor
    elif isinstance(valor, dict):
        for sub in valor.values():
            yield from _textos(sub)
    elif isinstance(valor, list):
        for sub in valor:
            yield from _textos(sub)


def problemas_del_plan(plan):
    """What is wrong with a recipe's mg_reel plan, before resolving it on any variant."""
    if not isinstance(plan, dict) or not isinstance(plan.get('overlays'), list):
        return ['"plan" es el plan de mg_reel, con "overlays"']
    problemas = []
    _valores_sueltos(plan, 'plan', problemas)
    for i, z in enumerate(plan.get('zoom') or []):
        if not es_ancla(z):
            problemas.append(f'plan.zoom[{i}] va como {{"palabra": ..., "ocurrencia": n}}, contada desde el cuerpo')
    for donde, _overlay, ancla in anclas_del_plan(plan):
        problemas += _ancla_valida(ancla, donde)
    for texto in _textos(plan):
        for marca in re.findall(r'\{[^{}]*\}', texto):
            if marca not in MARCADORES:
                problemas.append(f'el plan lleva «{marca}»: los únicos marcadores son {" y ".join(MARCADORES)}')
    nombres = {}
    for k, overlay in enumerate(plan['overlays']):
        if not isinstance(overlay, dict) or not overlay.get('tipo'):
            problemas.append(f'plan.overlays[{k}] es un gráfico de mg_reel, con "tipo"')
            continue
        con_llamado = overlay.get('con_llamado', False)
        if not isinstance(con_llamado, bool):
            problemas.append(f'plan.overlays[{k}]: "con_llamado" es true o false')
        if not con_llamado and any('{palabra}' in texto for texto in _textos(overlay)):
            problemas.append(f'«{nombre_de_overlay(overlay, k)}» usa {{palabra}}: va con "con_llamado": true, así una '
                             'variante sin llamado no la dibuja')
        if overlay['tipo'] in TIPOS_PECHO:
            nombre = nombre_de_ventana(overlay)
            if nombre in nombres:
                problemas.append(f'dos gráficos del pecho se llaman «{nombre}»: cada uno lleva su "nombre", que es como '
                                 'se mide su caja')
            nombres[nombre] = k
    return problemas


def validar_forma(receta):
    """What is wrong with the shape of a recipe: unknown keys, wrong types, cuts out of the takes.

    It holds for an open recipe too: what may still be empty while the body is edited (the text,
    the titles, the plan) is checked by `problemas_para_cerrar`."""
    if not isinstance(receta, dict):
        return ['la receta es un objeto']
    problemas = [f'"{clave}" no es una clave de la receta' for clave in sorted(set(receta) - set(CLAVES))]
    if receta.get('tipo') != TIPO:
        problemas.append(f'"tipo" es {TIPO!r}')
    if receta.get('version') != RECETA_VERSION:
        problemas.append(f'"version" es {RECETA_VERSION}: esta herramienta no sabe leer otra')
    if receta.get('estado') not in ('abierta', 'cerrada'):
        problemas.append('"estado" es "abierta" o "cerrada"')
    if receta.get('nivel') not in NIVELES:
        problemas.append(f'"nivel" es {" o ".join(NIVELES)}: la receta empieza por Tarjetas')
    propia = receta.get('variante')
    if propia is not None and (not isinstance(propia, str) or not propia.strip()):
        problemas.append('"variante" es el id de la variante de una receta propia, o null en la receta del cuerpo')
    cuerpo = receta.get('cuerpo')
    limites = None
    if not isinstance(cuerpo, dict) or set(cuerpo) != set(CLAVES_CUERPO):
        problemas.append(f'"cuerpo" lleva {", ".join(CLAVES_CUERPO)}: lo escribe reel.py receta preparar')
    else:
        corte = cuerpo.get('corte')
        if isinstance(corte, list) and len(corte) == 2 and all(es_numero(x) for x in corte) and corte[0] < corte[1]:
            limites = corte
        else:
            problemas.append('"cuerpo.corte" son dos segundos de la toma del cuerpo')
    ganchos = receta.get('ganchos')
    if not isinstance(ganchos, dict):
        problemas.append('"ganchos" es un objeto, una entrada por letra de gancho')
        ganchos = {}
    for letra, gancho in ganchos.items():
        donde = f'ganchos.{letra}'
        if not isinstance(gancho, dict):
            problemas.append(f'{donde} es un objeto')
            continue
        sobran = sorted(set(gancho) - set(CLAVES_GANCHO))
        faltan = sorted(set(CLAVES_GANCHO) - set(gancho))
        if sobran or faltan:
            problemas.append(f'{donde} lleva {", ".join(CLAVES_GANCHO)}'
                             + (f'; sobran {sobran}' if sobran else '') + (f'; faltan {faltan}' if faltan else ''))
            continue
        corte_g = gancho['corte']
        if not (isinstance(corte_g, list) and len(corte_g) == 2 and all(es_numero(x) for x in corte_g)):
            problemas.append(f'{donde}.corte son dos segundos de la toma del gancho')
            corte_g = None
        if gancho['texto'] is not None and not isinstance(gancho['texto'], str):
            problemas.append(f'{donde}.texto es un texto')
        problemas += _palabras_validas(gancho['palabras'], f'{donde}.palabras')
        problemas += _cortes_validos(gancho['cortes'], corte_g, f'{donde}.cortes')
        titulo = gancho['titulo']
        if not isinstance(titulo, dict) or set(titulo) != set(CLAVES_TITULO):
            problemas.append(f'{donde}.titulo lleva {", ".join(CLAVES_TITULO)}')
        else:
            if titulo['texto'] is not None and not isinstance(titulo['texto'], str):
                problemas.append(f'{donde}.titulo.texto es un texto, con | para cortar la línea y *palabra* para el acento')
            if titulo['origen'] not in ORIGENES_TITULO:
                problemas.append(f'{donde}.titulo.origen vale {" o ".join(ORIGENES_TITULO)}')
    piloto = receta.get('piloto')
    if piloto is not None and (not isinstance(piloto, dict) or set(piloto) != set(CLAVES_PILOTO)):
        problemas.append(f'"piloto" lleva {", ".join(CLAVES_PILOTO)}: lo escribe reel.py receta preparar')
    problemas += _cortes_validos(receta.get('cortes'), limites, 'cortes')
    texto = receta.get('texto')
    if not isinstance(texto, dict) or set(texto) != {'palabras'}:
        problemas.append('"texto" es {"palabras": [...]}, las del cuerpo en segundos de su toma')
    else:
        problemas += _palabras_validas(texto['palabras'], 'texto.palabras')
        if limites and any(p['inicio'] < limites[0] - 0.2 or p['fin'] > limites[1] + 0.2
                           for p in texto['palabras'] if isinstance(p, dict) and es_numero(p.get('inicio'))
                           and es_numero(p.get('fin'))):
            problemas.append('texto.palabras tiene palabras fuera del corte del cuerpo')
    zooms = receta.get('zooms')
    if not isinstance(zooms, list):
        problemas.append('"zooms" es una lista')
        zooms = []
    for i, z in enumerate(zooms):
        if not isinstance(z, dict) or set(z) != set(CLAVES_ZOOM):
            problemas.append(f'zooms[{i}] es {{"costura_antes_de": <ancla>, "zoom": z}}')
            continue
        if not es_ancla(z['costura_antes_de']):
            problemas.append(f'zooms[{i}].costura_antes_de es un ancla: {{"palabra"|"frase": ..., "ocurrencia": n}}')
        else:
            problemas += _ancla_valida(z['costura_antes_de'], f'zooms[{i}].costura_antes_de')
        if not (es_numero(z['zoom']) and 1.0 <= z['zoom'] <= 1.3):
            problemas.append(f'zooms[{i}].zoom va entre 1 y 1,3')
    insertos = receta.get('insertos')
    if not isinstance(insertos, list):
        problemas.append('"insertos" es una lista')
        insertos = []
    for i, ins in enumerate(insertos):
        donde = f'insertos[{i}]'
        if not isinstance(ins, dict):
            problemas.append(f'{donde} es un objeto')
            continue
        sobran = sorted(set(ins) - set(CLAVES_INSERTO))
        faltan = sorted({'nombre', 'archivo', 'recorte', 'tramo', 'desde', 'hasta', 'caja'} - set(ins))
        if sobran or faltan:
            problemas.append(f'{donde} lleva {", ".join(CLAVES_INSERTO)}'
                             + (f'; sobran {sobran}' if sobran else '') + (f'; faltan {faltan}' if faltan else ''))
            continue
        for clave, largo in (('recorte', 4), ('caja', 4), ('tramo', 2)):
            valor = ins[clave]
            if not (isinstance(valor, list) and len(valor) == largo and all(es_numero(x) for x in valor)):
                problemas.append(f'{donde}.{clave} son {largo} números')
        for clave in ('desde', 'hasta'):
            if not es_ancla(ins[clave]):
                problemas.append(f'{donde}.{clave} es un ancla, con "desfase" si hace falta')
            else:
                problemas += _ancla_valida(ins[clave], f'{donde}.{clave}')
    problemas += problemas_del_plan(receta.get('plan'))
    for clave in ('decisiones', 'avisos', 'reglas'):
        if not isinstance(receta.get(clave), list):
            problemas.append(f'"{clave}" es una lista')
    if isinstance(receta.get('decisiones'), list) and not all(isinstance(d, dict) for d in receta['decisiones']):
        problemas.append('cada decisión es un objeto con "que", "decision" y "motivo"')
    if isinstance(receta.get('avisos'), list) and not all(isinstance(a, str) for a in receta['avisos']):
        problemas.append('cada aviso es un texto')
    return problemas


def problemas_de_titulo(texto, letra):
    """Why a hook's title would not fit on top: two lines at most, 24 characters each, none empty."""
    if not isinstance(texto, str) or not texto.replace('|', '').replace('*', '').strip():
        return [f'el gancho {letra} no tiene título']
    lineas = [linea.strip() for linea in texto.split('|')]
    problemas = []
    if len(lineas) > TITULO_MAX_LINEAS:
        problemas.append(f'el título del gancho {letra} tiene {len(lineas)} líneas: van hasta {TITULO_MAX_LINEAS}')
    for linea in lineas:
        visible = linea.replace('*', '').strip()
        if not visible:
            problemas.append(f'el título del gancho {letra} tiene una línea vacía')
        elif len(visible) > TITULO_MAX_LINEA:
            problemas.append(f'el título del gancho {letra} tiene {len(visible)} letras en una línea («{visible}»): '
                             f'entran {TITULO_MAX_LINEA}')
    return problemas


# ---------------------------------------------------------------- anchors

def objetivo(ancla):
    """The normalized words an anchor matches, the way mg_reel.hallar reads it."""
    norm = _mg().norm
    if isinstance(ancla.get('frase'), str):
        return norm(ancla['frase']).split()
    return [norm(ancla.get('palabra') or '')]


def coincidencias(buscadas, tokens):
    largo = len(buscadas)
    if not largo or not all(buscadas):
        return []
    return [i for i in range(len(tokens) - largo + 1) if tokens[i:i + largo] == buscadas]


def ocurrencia_absoluta(ancla, tokens, inicio_cuerpo):
    """(the occurrence mg_reel expects, index of the anchored word) for an anchor counted from the
    body's first word (token `inicio_cuerpo`), or None when the body does not say it that many times."""
    hallados = coincidencias(objetivo(ancla), tokens)
    n = int(ancla.get('ocurrencia', 1))
    antes = sum(1 for i in hallados if i < inicio_cuerpo)
    del_cuerpo = [i for i in hallados if i >= inicio_cuerpo]
    if len(del_cuerpo) < n:
        return None
    return antes + n, del_cuerpo[n - 1]


def describir_ancla(ancla):
    texto = ancla.get('frase') if isinstance(ancla.get('frase'), str) else ancla.get('palabra')
    n = int(ancla.get('ocurrencia', 1))
    return f'«{texto}»' + (f' (la {n}.ª vez que se dice en el cuerpo)' if n > 1 else '')


def quien(overlay):
    if overlay is None:
        return 'un efecto del plan'
    return f'{NOMBRES_DE_TIPO.get(overlay.get("tipo"), "el gráfico")} «{nombre_de_overlay(overlay)}»'


def _queda(palabra, cortes):
    medio = (palabra['inicio'] + palabra['fin']) / 2
    return not any(a <= medio < b for a, b in cortes)


def secuencia_de_variante(receta, letra):
    """(tokens, index of the body's first token) of a variant of the body, as the recipe says it:
    its hook's words, then the body's, without what the recipe cuts. Matches use mg_reel's norm."""
    norm = _mg().norm
    gancho = receta['ganchos'][letra]
    cortes_g = _tramos(gancho.get('cortes'))
    cortes_c = _tramos(receta.get('cortes'))
    del_gancho = [norm(p['texto']) for p in gancho.get('palabras') or [] if _queda(p, cortes_g)]
    del_cuerpo = [norm(p['texto']) for p in (receta.get('texto') or {}).get('palabras') or [] if _queda(p, cortes_c)]
    del_gancho = [t for t in del_gancho if t]
    del_cuerpo = [t for t in del_cuerpo if t]
    return del_gancho + del_cuerpo, len(del_gancho)


def anclas_de_la_receta(receta):
    """(who, anchor) for every anchor of the recipe: the plan's, the zooms' and the inserts'."""
    salida = [(quien(overlay), ancla) for _donde, overlay, ancla in anclas_del_plan(receta.get('plan') or {})]
    for z in receta.get('zooms') or []:
        if es_ancla(z.get('costura_antes_de')):
            salida.append((f'el zoom {numero(z.get("zoom", 1))}', z['costura_antes_de']))
    for ins in receta.get('insertos') or []:
        for clave in ('desde', 'hasta'):
            if es_ancla(ins.get(clave)):
                salida.append((f'el inserto «{ins.get("nombre")}»', ins[clave]))
    return salida


def segundo_del_corte(segundo_fuente, tramos):
    """A second of a variant's sped-up source as a second of its cut (subs/palabras.json "tramos").

    A second that the cut took out lands on the start of the next kept tramo."""
    total = 0.0
    for tramo in tramos:
        a, b, d = float(tramo['desde_original']), float(tramo['hasta_original']), float(tramo['desde'])
        if segundo_fuente < a:
            return d
        if segundo_fuente < b:
            return d + (segundo_fuente - a)
        total = d + float(tramo['duracion'])
    return total


def segundo_de_la_fuente(segundo_corte, tramos):
    """A second of a variant's cut as a second of its sped-up source, or None past the last tramo."""
    for tramo in tramos:
        d, largo = float(tramo['desde']), float(tramo['duracion'])
        if d <= segundo_corte < d + largo:
            return float(tramo['desde_original']) + (segundo_corte - d)
    return None


def inicio_del_cuerpo(palabras, tramos, mapa):
    """The index of the body's first word in a variant's words (as mg_reel loads them): the first
    whose middle falls after the union, measured on the variant's cut."""
    t_union = segundo_del_corte(mapa['union'] / mapa['vel'], tramos)
    return next((i for i, p in enumerate(palabras) if (p['inicio'] + p['fin']) / 2 >= t_union), len(palabras))


def _reemplazar(valor, cambios):
    if isinstance(valor, str):
        for marca, texto in cambios.items():
            valor = valor.replace(marca, texto)
        return valor
    if isinstance(valor, dict):
        return {clave: _reemplazar(sub, cambios) for clave, sub in valor.items()}
    if isinstance(valor, list):
        return [_reemplazar(sub, cambios) for sub in valor]
    return valor


def resolver_plan(plan, palabras, inicio, *, titulo, palabra, llamado):
    """The recipe's plan as mg_reel reads it on one variant: its title and call word in place of the
    placeholders, no "con_llamado" overlay without a call, every occurrence counted from the reel's
    start. Raises NoSaleSola when an anchor is not said in this variant."""
    tokens = [p['t'] for p in palabras]
    resuelto = copy.deepcopy(plan)
    overlays = []
    for overlay in resuelto.get('overlays') or []:
        con_llamado = overlay.pop('con_llamado', False)
        if con_llamado and llamado == 'ninguno':
            continue
        overlays.append(overlay)
    resuelto['overlays'] = overlays
    resuelto = _reemplazar(resuelto, {'{titulo}': titulo or '', '{palabra}': palabra or ''})
    for _donde, overlay, ancla in anclas_del_plan(resuelto):
        hallado = ocurrencia_absoluta(ancla, tokens, inicio)
        if hallado is None:
            raise NoSaleSola('ancla_no_encontrada', f'{quien(overlay)} se ancla en {describir_ancla(ancla)}, que en esta '
                                                    'variante no está', 'graficos')
        ancla['ocurrencia'] = hallado[0]
    return resuelto


def resolver_zooms(zooms, palabras, inicio, tramos):
    """encuadre.json's [second, zoom] changes on one variant: each recipe zoom on the last seam before its word,
    which is the start of the tramo the word is said in (subs/palabras.json "tramos"), when that tramo is not the
    first and the word comes at most ZOOM_COSTURA_MAXIMA after it.

    The tramo is found by the word's middle: a word that opens its tramo starts on the seam, and its stored time,
    rounded to the millisecond, can fall a fraction before the seam's exact frame time."""
    tokens = [p['t'] for p in palabras]
    cambios = {}
    for z in zooms or []:
        ancla = z['costura_antes_de']
        hallado = ocurrencia_absoluta(ancla, tokens, inicio)
        if hallado is None:
            raise NoSaleSola('ancla_no_encontrada', f'el zoom {numero(z["zoom"])} se ancla en {describir_ancla(ancla)}, '
                                                    'que en esta variante no está', 'encuadre')
        palabra = palabras[hallado[1]]
        medio = (palabra['inicio'] + palabra['fin']) / 2
        k = next((k for k, t in enumerate(tramos)
                  if float(t['desde']) <= medio < float(t['desde']) + float(t['duracion'])), None)
        if k is None or k == 0 or palabra['inicio'] - float(tramos[k]['desde']) > ZOOM_COSTURA_MAXIMA:
            raise NoSaleSola('ancla_no_encontrada', f'el zoom {numero(z["zoom"])} antes de {describir_ancla(ancla)} no '
                                                    f'tiene una costura en los {numero(ZOOM_COSTURA_MAXIMA)} s antes de la '
                                                    'palabra en esta variante', 'encuadre')
        costura = round(float(tramos[k]['desde']), 4)
        if costura in cambios and cambios[costura] != float(z['zoom']):
            raise NoSaleSola('encuadre_rechazado', f'dos zooms caen en la misma costura ({segundos(costura, 2)} s) en esta '
                                                   'variante', 'encuadre')
        cambios[costura] = float(z['zoom'])
    return [[0, 1.0]] + [[c, cambios[c]] for c in sorted(cambios) if c > 0]


def resolver_insertos(insertos, palabras, inicio):
    """The recipe's inserts on one variant, each with its window [t0, t1] on the variant's cut: the
    anchor word's start plus its "desfase" (lote 2's insertos.py, without mg_reel's lead)."""
    tokens = [p['t'] for p in palabras]
    salida = []
    for ins in insertos or []:
        tiempos = {}
        for clave in ('desde', 'hasta'):
            ancla = ins[clave]
            hallado = ocurrencia_absoluta(ancla, tokens, inicio)
            if hallado is None:
                raise NoSaleSola('ancla_no_encontrada', f'el inserto «{ins["nombre"]}» se ancla en {describir_ancla(ancla)}, '
                                                        'que en esta variante no está', 'insertos')
            tiempos[clave] = palabras[hallado[1]]['inicio'] + float(ancla.get('desfase', 0.0))
        if tiempos['hasta'] - tiempos['desde'] < 0.3:
            raise NoSaleSola('ancla_no_encontrada', f'el inserto «{ins["nombre"]}» dura '
                                                    f'{segundos(tiempos["hasta"] - tiempos["desde"], 2)} s en esta variante',
                             'insertos')
        salida.append(dict(ins, t0=round(tiempos['desde'], 3), t1=round(tiempos['hasta'], 3)))
    return salida


# ---------------------------------------------------------------- the cut

def _dentro_y_unidos(rangos, duracion):
    dentro = sorted([max(0.0, a), min(duracion, b)] for a, b in rangos if min(duracion, b) - max(0.0, a) > 1e-3)
    unidos = []
    for a, b in dentro:
        if unidos and a <= unidos[-1][1] + 1e-6:
            unidos[-1][1] = max(unidos[-1][1], b)
        else:
            unidos.append([a, b])
    return [[round(a, 3), round(b, 3)] for a, b in unidos]


def cortes_de_variante(receta, mapa, duracion):
    """cortes.json's "sacar" for one variant, in seconds of its sped-up source: the recipe's body cuts that take
    words out (content and marks), its hook's own cuts and the trailing air, clipped to the source and merged.
    The noise cuts go apart (`ruidos_de_variante`)."""
    sacar = [[a_fuente(c['desde'], mapa), a_fuente(c['hasta'], mapa)] for c in receta.get('cortes') or []
             if c.get('origen') != 'ruido']
    gancho = (receta.get('ganchos') or {}).get(mapa['letra']) or {}
    sacar += [[a_fuente(c['desde'], mapa, 'gancho'), a_fuente(c['hasta'], mapa, 'gancho')] for c in gancho.get('cortes') or []]
    sacar.append([duracion - COLA_DE_AIRE, duracion])
    return _dentro_y_unidos(sacar, duracion)


def ruidos_de_variante(receta, mapa, duracion):
    """cortes.json's "ruidos_decididos" for one variant (issue #99): the recipe's noise cuts, decided once at 1.0x, in
    seconds of its sped-up source. The engine treats them as the noise it finds itself: the refine adjusts their
    edges, which a content cut in "sacar" never gets. Lote 2's 1B·T lost 0.2 s of air around its noise cut as a
    "sacar" against its approved 12/11 version, whose noise was found by the engine."""
    return _dentro_y_unidos([[a_fuente(c['desde'], mapa), a_fuente(c['hasta'], mapa)]
                             for c in receta.get('cortes') or [] if c.get('origen') == 'ruido'], duracion)


# ---------------------------------------------------------------- the text

def importar_texto(corregidas, palabras_json, mapa):
    """(hook words, body words), in seconds of their takes, from a variant previewed from the recipe:
    its corrected subtitles (subs/palabras-corregidas.json, one segment per tramo, times on the cut)
    taken back to its source with each tramo's start, then to the takes."""
    tramos = palabras_json['tramos']
    segmentos = corregidas.get('segmentos') or []
    if len(segmentos) > len(tramos):
        raise ValueError(f'palabras-corregidas.json trae {len(segmentos)} tramos y el corte tiene {len(tramos)}: '
                         'no son del mismo corte. Se vuelve a correr subs.py alinear.')
    gancho, cuerpo = [], []
    for tramo, segmento in zip(tramos, segmentos):
        base, desde = float(tramo['desde_original']), float(tramo['desde'])
        for p in segmento.get('palabras') or []:
            s0 = base + (float(p['inicio']) - desde)
            s1 = base + (float(p['fin']) - desde)
            rol, _ = a_toma((s0 + s1) / 2, mapa)
            palabra = {'texto': str(p['texto']), 'inicio': round(a_toma_en(s0, mapa, rol), 3),
                       'fin': round(a_toma_en(s1, mapa, rol), 3)}
            (gancho if rol == 'gancho' else cuerpo).append(palabra)
    return gancho, cuerpo


def trasplantar(receta, mapa, palabras_json, normalizar):
    """The recipe's corrected words placed on one variant's tramos, by time.

    Returns (one text per tramo of the variant's cut, problem or None, lowest similarity seen). The
    problem is why the recipe's text does not match what this variant's Whisper heard: a tramo that
    says words with none placed (or the reverse), a tramo whose words differ too much, or recipe words
    lost outside the recipe's own cuts."""
    tramos = palabras_json['tramos']
    gancho = receta['ganchos'][mapa['letra']]
    por_tramo = [[] for _ in tramos]
    perdidas, esperadas = [], 0
    grupos = (('gancho', gancho.get('palabras') or [], _tramos(gancho.get('cortes'))),
              ('cuerpo', (receta.get('texto') or {}).get('palabras') or [], _tramos(receta.get('cortes'))))
    for rol, palabras, cortes in grupos:
        for p in palabras:
            cortada = not _queda(p, cortes)
            esperadas += 0 if cortada else 1
            s = a_fuente((p['inicio'] + p['fin']) / 2, mapa, rol)
            k = next((k for k, t in enumerate(tramos) if float(t['desde_original']) <= s < float(t['hasta_original'])), None)
            if k is not None:
                por_tramo[k].append((s, p['texto']))
            elif not cortada:
                perdidas.append(p['texto'])
    textos = [' '.join(texto for _s, texto in sorted(lista, key=lambda x: x[0])) for lista in por_tramo]
    oidas_por_tramo = [[] for _ in tramos]
    for w in palabras_json.get('palabras') or []:
        if 0 <= int(w['tramo']) < len(tramos):
            oidas_por_tramo[int(w['tramo'])].append(w['texto'])
    minimo = 1.0
    problema = None
    for k, tramo in enumerate(tramos):
        oidas = [t for t in (normalizar(x) for x in oidas_por_tramo[k]) if t]
        puestas = [t for t in (normalizar(x) for x in textos[k].split()) if t]
        desde = float(tramo['desde'])
        hasta = desde + float(tramo['duracion'])
        donde = f'entre {segundos(desde)} y {segundos(hasta)} s'
        if (len(oidas) >= 2 and not puestas) or (len(puestas) >= 2 and not oidas):
            problema = problema or f'el texto de la receta no coincide con lo que se oye {donde}'
            continue
        if len(oidas) >= 3 and len(puestas) >= 3:
            parecido = difflib.SequenceMatcher(a=oidas, b=puestas, autojunk=False).ratio()
            minimo = min(minimo, parecido)
            if parecido < TEXTO_PARECIDO_MINIMO:
                problema = problema or (f'el texto de la receta no coincide con lo que se oye {donde} '
                                        f'(parecido {numero(round(parecido, 2))})')
    permitidas = max(1, round(esperadas / TEXTO_PERDIDAS_CADA))
    if len(perdidas) > permitidas:
        problema = problema or (f'el corte de esta variante deja afuera {len(perdidas)} palabras que la receta conserva '
                                f'(«{" ".join(perdidas[:8])}»)')
    return textos, problema, round(minimo, 3)


# ---------------------------------------------------------------- geometry

def zoom_en(ventana, zooms):
    """The largest reframe on screen inside a window [t0, t1], from encuadre.json's [second, zoom] changes."""
    t0, t1 = ventana
    cambios = sorted((float(s), float(z)) for s, z in (zooms or []))
    if not cambios or cambios[0][0] > 0:
        cambios.insert(0, (0.0, 1.0))
    activos = []
    for i, (s, z) in enumerate(cambios):
        fin = cambios[i + 1][0] if i + 1 < len(cambios) else math.inf
        if s < t1 and fin > t0:
            activos.append(z)
    return max(activos) if activos else 1.0


def menton_con_sello(encuadre, zoom, ancho_cuadro=1080, alto_cuadro=1920):
    """Where the chin of a variant with another sello zoom would be, from one variant's encuadre.json.

    fuente's own math (sello.recorte_con_zoom): the face and the box before the sello's zoom are taken
    back from that variant's crop, and the other zoom is applied to them. None without a chin."""
    menton, recorte = encuadre.get('menton_y'), encuadre.get('recorte')
    if menton is None or not recorte:
        return None
    cw, ch, cx, cy = (float(x) for x in recorte)
    hecho = float((encuadre.get('sello') or {}).get('zoom') or 1.0)
    cara_y = cy + float(menton) * ch / alto_cuadro
    cara_x = cx + float(encuadre.get('cara_x') or ancho_cuadro / 2) * cw / ancho_cuadro
    alto, ancho = ch * hecho, cw * hecho
    r = ch / alto
    y0 = (cy - cara_y * (1 - r)) / r
    x0 = (cx - cara_x * (1 - r)) / r
    caja = (int(round(ancho)), int(round(alto)), int(round(x0)), int(round(y0)))
    _w, h2, _x, y2 = sello.recorte_con_zoom(caja, cara_x, cara_y, zoom)
    return int(round((cara_y - y2) * alto_cuadro / h2))


def problemas_de_geometria(*, cajas, ventanas, menton, zooms, insertos, linea, zoom_sello=1.0, zoom_maximo=1.3,
                           tope_pecho=TOPE_PECHO):
    """Why a variant's graphics would cover the face or the subtitle: [(codigo, motivo)].

    `cajas` are the chest graphics' boxes [x0, y0, x1, y1] by name, `ventanas` their windows by name,
    `menton` the chin's y without reframes, `zooms` encuadre.json's reframes, `insertos` the recipe's
    inserts (their "caja" is x, y, w, h), `linea` the top of the subtitle line and `zoom_sello` the
    sello's base zoom the reframes go on top of."""
    problemas = []
    for _s, z in zooms or []:
        if float(z) * zoom_sello > zoom_maximo + 1e-9:
            problemas.append(('encuadre_rechazado', f'el zoom {numero(float(z))} sobre el {numero(zoom_sello)} del sello pasa '
                                                    f'{numero(zoom_maximo)} sobre la persona'))
    for nombre, caja in cajas.items():
        _x0, y0, _x1, y1 = caja
        z = zoom_en(ventanas.get(nombre) or (0, math.inf), zooms)
        if menton is not None:
            baja = int(round(menton * z))
            if baja >= linea:
                problemas.append(('geometria', f'con el zoom {numero(z)} el mentón baja a y={baja} y el subtítulo arranca '
                                               f'en y={linea:.0f}'))
            if y0 < baja + MARGEN_MENTON:
                problemas.append(('geometria', f'«{nombre}» arranca en y={y0} y tapa el mentón (y={baja})'))
        if y1 > tope_pecho:
            problemas.append(('geometria', f'«{nombre}» baja hasta y={y1}; el subtítulo arranca en {tope_pecho}'))
    for ins in insertos or []:
        _x, y, _w, h = ins['caja']
        if y + h > tope_pecho:
            problemas.append(('geometria', f'el inserto «{ins["nombre"]}» baja hasta y={y + h}; el subtítulo arranca en '
                                           f'{tope_pecho}'))
    return problemas


SOMBRA_DISPERSION = 0.15
"""How far apart the three channels' factors may be for a change to count as a shadow (see caja_de_diferencia)."""
SOMBRA_FACTOR_MINIMO = 0.4
"""The darkest a shadow leaves a pixel, as a factor of what it was: mg_reel's shadows are black at 45-55 %
alpha. A pixel darker than this is under something opaque, like a card's body."""


def caja_de_diferencia(antes, despues, umbral=18, y_desde=600, y_hasta=1700, area_minima=400):
    """[x0, y0, x1, y1] of what a graphic drew on a frame, from the frame without it (`antes`) and with it
    (`despues`), H x W x 3 RGB uint8 arrays; None when nothing was drawn.

    A drawn pixel changed its luma by more than `umbral` and is not a shadow. mg_reel's cards and words
    cast soft black shadows (a card's box-shadow reaches 124 px below it), and a black shadow composited in
    sRGB scales the three channels by the same factor; the card's body, its words and its icons do not.
    So a change that darkens every channel by one factor, no lower than SOMBRA_FACTOR_MINIMO, is a shadow
    and does not count. The drawn pixels inside rows y_desde-y_hasta are opened with a 5x5 square (it
    drops grain and the edges the video's compression blurs), and the box covers every region of at
    least `area_minima` pixels, so a graphic drawn in pieces (a tile and its words) is measured whole.
    Measured on lote 2's cards: x 70-1010 and y 1270-1456, the card's box in mg_reel's CSS, where the
    luma change alone reached y=1536 with the shadow."""
    import cv2  # noqa: PLC0415
    import numpy as np  # noqa: PLC0415
    a = antes.astype(np.float32)
    b = despues.astype(np.float32)
    luma = np.array([0.299, 0.587, 0.114], dtype=np.float32)
    cambio = np.abs(b @ luma - a @ luma) > umbral
    factor = (b + 1.0) / (a + 1.0)
    sombra = ((factor.max(axis=2) <= 1.03) & (factor.max(axis=2) - factor.min(axis=2) <= SOMBRA_DISPERSION)
              & (factor.min(axis=2) >= SOMBRA_FACTOR_MINIMO))
    dibujado = cambio & ~sombra
    mascara = np.zeros(dibujado.shape, dtype=np.uint8)
    mascara[y_desde:y_hasta] = dibujado[y_desde:y_hasta].astype(np.uint8) * 255
    abierta = cv2.morphologyEx(mascara, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    cantidad, _etiquetas, medidas, _centros = cv2.connectedComponentsWithStats(abierta, connectivity=8)
    regiones = [medidas[k] for k in range(1, cantidad) if medidas[k][cv2.CC_STAT_AREA] >= area_minima]
    if not regiones:
        return None
    x0 = min(int(r[cv2.CC_STAT_LEFT]) for r in regiones)
    y0 = min(int(r[cv2.CC_STAT_TOP]) for r in regiones)
    x1 = max(int(r[cv2.CC_STAT_LEFT] + r[cv2.CC_STAT_WIDTH]) for r in regiones)
    y1 = max(int(r[cv2.CC_STAT_TOP] + r[cv2.CC_STAT_HEIGHT]) for r in regiones)
    return [x0, y0, x1, y1]


# ---------------------------------------------------------------- the render stages

def huellas_de_etapas(receta, variante, letra):
    """The fingerprint of each stage of a variant's render, chained: each covers what its stage reads
    and the stage before, so a change reruns its stage and every later one, and nothing else."""
    ajustes = variante.get('ajustes') or {}
    fuente = variante.get('fuente') or {}
    gancho = (receta.get('ganchos') or {}).get(letra) or {}
    material = (
        ('fuente', {'version': RECETA_VERSION, 'fuente': fuente.get('sha256'), 'velocidad': ajustes.get('velocidad'),
                    'sello': ajustes.get('sello')}),
        ('corte', {'cortes': _cortes_que_renderizan(receta.get('cortes')), 'cortes_gancho': _tramos(gancho.get('cortes')),
                   'cuerpo': (receta.get('cuerpo') or {}).get('corte'), 'gancho': gancho.get('corte'),
                   'union': (fuente.get('union') or {}).get('segundo'), 'cola_de_aire': COLA_DE_AIRE}),
        ('texto', {'texto': receta.get('texto'), 'palabras_gancho': gancho.get('palabras'),
                   'parecido': TEXTO_PARECIDO_MINIMO}),
        ('encuadre', {'zooms': receta.get('zooms'), 'llamado': ajustes.get('llamado')}),
        ('insertos', {'insertos': receta.get('insertos')}),
        ('graficos', {'plan': receta.get('plan'), 'titulo': titulo_de_variante(receta, letra, ajustes.get('texto_gancho'))[0],
                      'palabra': ajustes.get('palabra'), 'llamado': ajustes.get('llamado')}),
        ('musica', {'musica': ajustes.get('musica')}),
    )
    huellas, previa = {}, None
    for etapa, datos in material:
        previa = huella_de({'etapa': etapa, 'previa': previa, **datos})
        huellas[etapa] = previa
    return huellas


def etapas_a_correr(nuevas, guardadas, faltan=(), forzar=False, hasta=None):
    """The stages a render runs, in order: from the first whose fingerprint changed (or whose outputs
    are missing, or all with `forzar`) to the last one, or to `hasta`."""
    orden = list(ETAPAS)
    ultima = orden.index(hasta) if hasta else len(orden) - 1
    for i, etapa in enumerate(orden[:ultima + 1]):
        if forzar or etapa in faltan or (guardadas.get(etapa) or {}).get('huella') != nuevas[etapa]:
            return orden[i:ultima + 1]
    return []


# ---------------------------------------------------------------- the recipe's life

def receta_nueva(lote, idea, nivel, cuerpo):
    return {'tipo': TIPO, 'version': RECETA_VERSION, 'estado': 'abierta', 'lote': lote, 'idea': idea, 'nivel': nivel,
            'huella': None, 'base': None, 'cerrada_en': None, 'cuerpo': cuerpo, 'ganchos': {}, 'piloto': None,
            'cortes': [], 'texto': {'palabras': []}, 'zooms': [], 'insertos': [], 'plan': {'overlays': []},
            'geometria': {'zoom_sello_maximo': 1.0, 'cajas': {}, 'medida_en': None},
            'estimacion': {'piloto_s': None, 'tope_s': TOPE_S, 'medida_s': None, 'hermanas_s': {}, 'aviso': None},
            'decisiones': [], 'avisos': [], 'nota': None, 'reglas': [], 'variante': None}


def reabrir(receta):
    """A closed recipe opened for a new edit: its decisions kept. A body's records the version it starts from in
    `base`; a variant's own recipe keeps `base` as the body version it was copied from."""
    if receta.get('estado') != 'cerrada':
        return receta
    base = receta.get('base') if es_propia(receta) else receta.get('huella')
    return dict(receta, estado='abierta', base=base, huella=None, cerrada_en=None)


def cerrada(receta):
    """The recipe closed: its fingerprint, when, and the state."""
    return dict(receta, huella=huella_receta(receta), cerrada_en=ahora(), estado='cerrada')


def prediccion_de_duraciones(duracion_piloto, mapa_piloto, mapas, cola):
    """How long each variant of the body would last, from the pilot's measured length: the same body
    cut, each with its hook and its speed. An estimate: silences fall a little differently at each speed."""
    cuerpo = (duracion_piloto - cola) * mapa_piloto['vel'] - mapa_piloto['union']
    return {m['id']: round((m['union'] + cuerpo) / m['vel'] + cola, 1) for m in mapas}
