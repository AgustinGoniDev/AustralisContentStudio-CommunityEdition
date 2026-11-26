#!/usr/bin/env python3
"""
The source of each variant of a reel batch: the hook take joined to the body take.

A batch of native reels is recorded in one OBS session. For each idea there is
ONE body take and several short hook takes, each announced with a spoken slate
(«idea uno, gancho A»). The batch plan crosses ideas x hooks x edit levels into
12-15 variants. editar-reel-low, -mid and -full edit ONE recording, so this
tool builds that recording for each variant: the hook take and the body take
named by the plan, each cut to its voice, joined in one file. Claude decides
which takes go together and where each one is in its file (armar-variantes-reel);
this tool measures, cuts, joins and checks.

  armar   the plan -> for each variant, workspace/editar/<lote>/variantes/<v>/:
          fuente.mp4 (the joined source), empalme.jpg (the two frames before
          and after the join) and variante.json (the takes, the offsets, the
          hash, and the edit settings that the panel mode of editar-reel-* reads)
  titulo  the hook text Claude proposed in panel mode, for a loose reel or for a
          batch variant whose hook was left without one (decisions 54 and 75),
          written into its variante.json (ajustes.texto_gancho and
          texto_gancho_propuesto)

A LOOSE REEL ("reel suelto", decision 54 of docs/ARQUITECTURA.md) is one
recording edited on its own from the panel, with no batch, idea or hook in the
Hub API. It goes through this same tool as a variant of the pseudo-batch
`sueltos` (workspace/editar/sueltos/variantes/<id>/), so the panel mode of
editar-reel-* edits it unchanged. Its plan entry carries ONE take, `toma`,
instead of `toma_gancho` and `toma_cuerpo`, and no `idea` or `gancho`: the take
is cut to its voice like any other and encoded alone with the same frame-exact
render, so there is no join, no empalme.jpg and `fuente.union` is null. A redo
may change its level, which a batch variant never does (its code carries it).

HOW A TAKE IS CUT. Each take keeps its voice and REFINAR_AIRE seconds of quiet
on each side: the air the refined splices of the editing engine leave around a
cut (editar/empalmes.py, rules 1 and 2). Those rules refine the cuts BETWEEN
kept segments and leave the outer edges alone; the edges of a take are exactly
those, so this module applies the same rules there, with the same signal and
the same numbers of editar/config.py:
  1. The coarse voice. A silence found by silencios.detectar (below UMBRAL_DB
     for at least DURACION_MINIMA) that covers an edge of the take moves that
     edge to where the voice starts or stops.
  2. The fine edge. From there, the first and the last 10 ms block above
     REFINAR_SONIDO_DB (empalmes.nivel_por_bloque). A breath or a tail that is
     less than REFINAR_AIRE of quiet away from the voice stays with it, looking
     up to REFINAR_BUSCA_ARRANQUE before the voice and REFINAR_BUSCA_COLA after.
  3. The cut. REFINAR_AIRE before the first sound and after the last one,
     never outside the take as the plan gives it: the plan is Claude's decision
     about what belongs to the take (the slate does not), and this tool only
     trims inward. A take that starts or ends on sound is reported, not widened.
So the hook starts on its first word, the body starts on its first word, and
the pause at the join is two airs (0.24 s), the median pause that the rhythm
of editar-reel-low left in its test (its SKILL.md, "El ritmo").

HOW THE JOIN IS MADE. With the frame-exact render of the engine
(editar.cuantizar, armar_filtergraph and renderizar): each cut goes to the frame
grid of its file, its audio is derived from the same frames, and both parts are
concatenated in one encode at CALIDAD_MEZZANINE, because `reel.py fuente`
encodes the source again. Each part is its own input, even when both takes are
in the same file: a hook recorded after the body is then never held in memory
while the body decodes. The output keeps the format of the body take:
resolution, frame rate, sample rate and channels. A hook with another frame
rate, sample rate, channel count or size (with the same aspect ratio) is first
conformed to the body's format in one mezzanine encode of its cut, because the
engine refuses to join parts with different formats (editar.py render). A hook
with another aspect ratio is refused: fitting it would crop or pad the picture,
and that is a decision for the person.

THE CHECKS, after the join: the frames and the audio of the output against the
frames of the two cuts (editar.verificar_salida). A variant that fails them is
not given as built. The join is also measured the way the engine measures a
splice (empalmes.pausas_en_empalmes): the pause it leaves and whether a 10 ms
block next to the cut sounds. That one is reported, as in the engine, not
enforced.

variante.json is the state of the variant, with the fields that §5 of
docs/ARQUITECTURA.md asks of every state file (tipo, titulo, estado "borrador",
creado_en). This tool writes `fuente` and `ajustes`: the edit settings, with
the documented defaults of the panel mode (AJUSTES_POR_DEFECTO) where the plan
says nothing. Among them the variant's sello (sello.py): it does not change the
source this tool builds, it is applied by `reel.py fuente`, and once a variant
has one it keeps it when the plan brings none (conservar_sello). Its music bed
(`ajustes.musica`) travels the same way and is kept the same way; it is mixed
by `reel.py musica` at the end of the edit. The editing capability writes `edicion`, through
`reel.py entregar --variante` or `reel.py fallo`, with registrar_edicion(). A render from the recipe
of the variant's body (`reel.py variante --entregar`) that cannot come out alone writes `receta_fallo`
instead, with registrar_fallo_receta(), and leaves `edicion` as it was.
Approving or rejecting a variant is a person's, never a tool's.

Nothing is uploaded or published. Everything lands in
workspace/editar/<lote>/ (config.carpeta_trabajo), which git ignores.

Usage, from the repository root:
  python tools/reel/variantes.py armar --plan <plan.json> [--lote-dir <takes folder>]
         [--variante 1B·T ...] [--rehacer]
  python tools/reel/variantes.py titulo --variante <variante.json> --texto "<texto>"
"""

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import unicodedata
from datetime import datetime
from pathlib import Path

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, 'reconfigure'):
        _stream.reconfigure(encoding='utf-8')

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
sys.path.insert(0, str(TOOLS))
import studio_config  # noqa: E402  the root and workspace/ of the studio

RAIZ = studio_config.ROOT

sys.path.insert(0, str(TOOLS / 'presentacion'))
import config  # noqa: E402  presentacion/config.py: loads the editing engine by path (load_assembler)

sys.path.insert(0, str(HERE))
import sello  # noqa: E402  reel/sello.py: the sello of a batch variant (decision 52)

VERSION = 1
"""Version of the cut and the join. It enters the signature of a built source:
raise it when a change here would build a different file from the same takes."""

NIVELES = ('low', 'mid', 'full')
LLAMADOS = ('ninguno', 'palabra', 'unico')
"""The call to action of a reel: none, the angle's word, or the single call
that sends the playlist of the main video (both with their word in `palabra`)."""

VELOCIDAD_POR_NIVEL = {'low': 1.0, 'mid': 1.0, 'full': 1.1}
"""The speed each level edits at: low and mid do not speed up, full goes at
1.1x, the trailer's (editar-reel-full, step 1)."""

VELOCIDAD_MINIMA, VELOCIDAD_MAXIMA = 1.0, 1.3
"""The range reel.py fuente accepts."""

AJUSTES_POR_DEFECTO = {
    'velocidad': None,
    'llamado': 'ninguno',
    'palabra': None,
    'miniatura': False,
    'texto_gancho': None,
    'texto_dato': None,
    'reel': None,
    'sello': None,
    'musica': None,
}
"""What editar-reel-* uses in panel mode when the plan says nothing. The speed
is the level's (VELOCIDAD_POR_NIVEL). No call to action and no thumbnail at the
end: the reels go without a word by default and the closing thumbnail is an
option for a specific case (issue #1, decisions of 2026-11-08). No on-screen
hook text or anchor text: they come from the plan or from the reel's folder,
and are never invented. No sello: the panel assigns one to every variant of a
batch it sends to production (sello.py, decision 52); a plan written by hand
may leave it out, and the variant is edited with the camera's look. No music:
the panel gives each variant a track of MUSICA_DIR when the machine has one
(decision 53), and without it the reel goes without music, as before. The full
table lives in editar-reel-low, "Modo panel"."""

GANCHO_VOZ_MAXIMA = 3.0
"""Seconds of voice a hook should take: «se dice en tres segundos o menos»
(sop-producir-reels-de-instagram, step 5). Longer is reported, not cut: it may
carry the slate or a second take, and that is for Claude to read."""


class Parar(RuntimeError):
    """A problem that stops a variant with a message for the person."""


# ---------------------------------------------------------------- helpers

def asm():
    """ensamblar.py of the editing engine; its `editar`, `pegar` and `config` are the engine's."""
    return config.load_assembler()


def motor():
    """editar.py, the engine: probes, frame-exact cuts and the render."""
    return asm().editar


def ahora():
    return datetime.now().astimezone().isoformat(timespec='seconds')


CARPETAS_DE_VIDEO = ('clips', 'editar', 'remixes')
"""The folders of the renders under workspace/. Each one may be a link to another drive, made by the person: a path
resolved through it is no longer under RAIZ."""


def ruta_para_json(ruta):
    """Repository-relative with forward slashes when inside the repository; absolute otherwise.

    By its letters first (os.path.abspath does not follow links); a path already resolved through the link of a
    workspace folder gets its repository path back, so no JSON stores the other drive for a file of the repo."""
    try:
        return Path(os.path.abspath(ruta)).relative_to(RAIZ).as_posix()
    except ValueError:
        pass
    real = Path(ruta).resolve()
    for nombre in CARPETAS_DE_VIDEO:
        carpeta = RAIZ / 'workspace' / nombre
        if not carpeta.exists():
            continue
        try:
            resto = real.relative_to(carpeta.resolve())
        except ValueError:
            continue
        return Path('workspace', nombre, resto).as_posix()
    return real.as_posix()


def ruta_desde_json(texto):
    ruta = Path(texto)
    return ruta if ruta.is_absolute() else RAIZ / ruta


def huella_de(ruta):
    """sha256 of a file, read in blocks: a source or a reel weighs hundreds of MB."""
    h = hashlib.sha256()
    with open(ruta, 'rb') as archivo:
        for bloque in iter(lambda: archivo.read(1 << 20), b''):
            h.update(bloque)
    return h.hexdigest()


def slug_de(texto):
    """'1B·T' -> '1b-t': a folder name from a variant id."""
    plano = ''.join(c for c in unicodedata.normalize('NFKD', str(texto)) if not unicodedata.combining(c))
    slug = re.sub(r'[^A-Za-z0-9]+', '-', plano).strip('-').lower()
    if not slug:
        raise Parar(f'El id {texto!r} no deja un nombre de carpeta: necesita letras o números.')
    return slug


def leer_variante(ruta):
    ruta = Path(ruta)
    if not ruta.is_file():
        raise Parar(f'No existe {ruta}: la variante se arma antes con variantes.py armar.')
    datos = json.loads(ruta.read_text(encoding='utf-8'))
    if datos.get('tipo') != 'variante-reel':
        raise Parar(f'{ruta} no es el estado de una variante (tipo {datos.get("tipo")!r}).')
    return datos


def escribir_variante(ruta, datos):
    """variante.json, written whole or not at all: the panel may read it at any moment."""
    ruta = Path(ruta)
    parcial = ruta.with_name(ruta.name + '.parcial')
    parcial.write_text(json.dumps(datos, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    os.replace(parcial, ruta)


def ruta_de_variante(texto):
    """The variante.json named by --variante, checked to live in a batch of the work folder.

    The loose reels' pseudo-batch is one more folder of that shape: sueltos/variantes/<id>/."""
    ruta = ruta_desde_json(texto).resolve()
    raiz = Path(asm().config.RAIZ_TRABAJO).resolve()
    try:
        partes = ruta.relative_to(raiz).parts
    except ValueError:
        partes = ()
    if ruta.name != 'variante.json' or len(partes) != 4 or partes[1] != 'variantes':
        raise Parar(f'{texto} no es el variante.json de una variante: va '
                    f'{ruta_para_json(raiz)}/<lote>/variantes/<variante>/variante.json.')
    return ruta


def registrar_edicion(ruta, edicion):
    """Writes the result of an edit in variante.json, keeping a line for each earlier one.

    A redo replaces `edicion`; the earlier result moves to `anteriores`, with its
    version and its hash, because a verdict given in the panel is tied to a hash."""
    datos = leer_variante(ruta)
    previa = datos.get('edicion') or {}
    anteriores = list(previa.get('anteriores') or [])
    if previa.get('estado') in ('lista', 'error'):
        entrega = previa.get('entrega') or {}
        anteriores.append({'estado': previa.get('estado'), 'terminado_en': previa.get('terminado_en'),
                           'version': entrega.get('version'), 'sha256': entrega.get('sha256'),
                           'motivo': previa.get('motivo')})
    edicion['anteriores'] = anteriores
    datos['edicion'] = edicion
    datos['actualizado_en'] = ahora()
    escribir_variante(ruta, datos)
    return datos


def registrar_fallo_receta(ruta, fallo):
    """Writes why the recipe of its body could not render the variant alone (`receta_fallo`, issue #99).

    A top-level key, next to `edicion` and never inside it: the variant's last delivery, its files and its
    verdict stay as they were. The worker then edits the variant with Claude on its own copy of the recipe,
    and the card says why."""
    datos = leer_variante(ruta)
    datos['receta_fallo'] = fallo
    datos['actualizado_en'] = ahora()
    escribir_variante(ruta, datos)
    return datos


def limpiar_fallo_receta(ruta):
    """Takes `receta_fallo` away once the body's recipe renders the variant alone again."""
    datos = leer_variante(ruta)
    if 'receta_fallo' not in datos:
        return datos
    del datos['receta_fallo']
    datos['actualizado_en'] = ahora()
    escribir_variante(ruta, datos)
    return datos


# ---------------------------------------------------------------- the plan

def nivel_de(valor):
    texto = str(valor or '').strip().lower()
    if texto.startswith('editar-reel-'):
        texto = texto[len('editar-reel-'):]
    if texto not in NIVELES:
        raise Parar(f'"edicion" vale low, mid o full (o editar-reel-<nivel>); vino {valor!r}.')
    return texto


def ajustes_de(pedidos, nivel):
    """(settings, keys that took the default) for a variant: the plan's, or the panel-mode defaults."""
    if not isinstance(pedidos, dict):
        raise Parar('"ajustes" es un objeto.')
    sobran = sorted(set(pedidos) - set(AJUSTES_POR_DEFECTO))
    if sobran:
        raise Parar(f'"ajustes" no lleva {sobran}. Lleva {sorted(AJUSTES_POR_DEFECTO)}.')
    defecto = dict(AJUSTES_POR_DEFECTO, velocidad=VELOCIDAD_POR_NIVEL[nivel])
    ajustes = {clave: (pedidos[clave] if pedidos.get(clave) is not None else valor)
               for clave, valor in defecto.items()}
    por_defecto = sorted(clave for clave in defecto if pedidos.get(clave) is None)
    try:
        ajustes['velocidad'] = float(ajustes['velocidad'])
    except (TypeError, ValueError) as error:
        raise Parar(f'"velocidad" es un número; vino {ajustes["velocidad"]!r}.') from error
    if not VELOCIDAD_MINIMA <= ajustes['velocidad'] <= VELOCIDAD_MAXIMA:
        raise Parar(f'"velocidad" {ajustes["velocidad"]:g}: va entre {VELOCIDAD_MINIMA} y {VELOCIDAD_MAXIMA}.')
    if ajustes['llamado'] not in LLAMADOS:
        raise Parar(f'"llamado" vale {", ".join(LLAMADOS)}; vino {ajustes["llamado"]!r}.')
    if ajustes['llamado'] != 'ninguno' and not str(ajustes['palabra'] or '').strip():
        raise Parar(f'Con "llamado": "{ajustes["llamado"]}" va la palabra que se comenta, en "palabra".')
    if not isinstance(ajustes['miniatura'], bool):
        raise Parar('"miniatura" es true o false.')
    for clave in ('palabra', 'texto_gancho', 'texto_dato'):
        if ajustes[clave] is not None and not isinstance(ajustes[clave], str):
            raise Parar(f'"{clave}" es un texto.')
    if ajustes['reel'] is not None:
        carpeta = ruta_desde_json(ajustes['reel'])
        if not carpeta.is_dir():
            raise Parar(f'"reel" apunta a {ajustes["reel"]}, que no es una carpeta.')
        ajustes['reel'] = ruta_para_json(carpeta)
    try:
        ajustes['sello'] = sello.validar(ajustes['sello'])
        ajustes['musica'] = sello.validar_musica(ajustes['musica'])
    except ValueError as error:
        raise Parar(str(error)) from error
    return ajustes, por_defecto


def conservar_sello(ajustes, por_defecto, previo):
    """(settings, defaults) with the sello and the music the variant already has, when the plan brings none.

    Once a variant is built its sello lives in its variante.json (decision 52): a redo,
    a re-render or a plan rewritten without it keeps it, so the variant does not change
    its look between versions. Its track (or the music turned off, False) is kept the
    same way, so a «Rehacer» mixes the same bed (decision 53). A plan that brings another
    sello or another track replaces it, like any other setting, and the edit is to be
    redone."""
    previos = previo.get('ajustes') or {}
    for clave, validar, que in (('sello', sello.validar, 'El sello que ya tiene la variante en variante.json no es válido'),
                                ('musica', sello.validar_musica,
                                 'La música que ya tiene la variante en variante.json no es válida')):
        anterior = previos.get(clave)
        if ajustes.get(clave) is not None or anterior is None:
            continue
        try:
            guardado = validar(anterior)
        except ValueError as error:
            raise Parar(f'{que}: {error}') from error
        ajustes = dict(ajustes, **{clave: guardado})
        por_defecto = [c for c in por_defecto if c != clave]
    return ajustes, por_defecto


def resolver_toma(rol, toma, carpeta_tomas):
    """A take of the plan, found on disk and probed: {'rol', 'ruta', 'pedido', 'info', ...}."""
    if isinstance(toma, str):
        toma = {'archivo': toma}
    if not isinstance(toma, dict) or not toma.get('archivo'):
        raise Parar(f'"toma_{rol}" lleva "archivo" y, si el archivo tiene más de una toma, "desde" y "hasta".')
    ruta = Path(toma['archivo'])
    if not ruta.is_absolute():
        if carpeta_tomas is None:
            raise Parar(f'La toma del {rol} ({toma["archivo"]}) es relativa y no hay carpeta del lote: '
                        'va "carpeta" en el plan o --lote-dir.')
        ruta = carpeta_tomas / ruta
    if not ruta.is_file():
        raise Parar(f'No existe la toma del {rol}: {ruta}')
    m = motor()
    info = m.info_de_video(ruta)
    frecuencia, canales = m.info_de_audio(ruta)
    duracion = info['duracion_video'] or info['duracion_contenedor']
    if info['alto'] <= info['ancho']:
        raise Parar(f'La toma del {rol} es {info["ancho"]}x{info["alto"]}: un reel sale de la grabación vertical.')
    try:
        desde = float(toma.get('desde') or 0.0)
        hasta = float(toma['hasta']) if toma.get('hasta') is not None else duracion
    except (TypeError, ValueError) as error:
        raise Parar(f'"desde" y "hasta" de la toma del {rol} son segundos.') from error
    if not 0 <= desde < hasta <= duracion + 0.01:
        raise Parar(f'La toma del {rol} pide {desde:g}-{hasta:g} s y {ruta.name} dura {duracion:.2f} s.')
    estado = ruta.stat()
    return {'rol': rol, 'ruta': ruta.resolve(), 'pedido': [round(desde, 3), round(min(hasta, duracion), 3)],
            'info': info, 'frecuencia': frecuencia, 'canales': canales, 'duracion': duracion,
            'tamano': estado.st_size, 'modificado': int(estado.st_mtime)}


def firma_de(tomas):
    """What the source is made of. The same signature builds the same file."""
    c = asm().config
    material = {'version': VERSION,
                'tomas': [[str(t['ruta']), t['tamano'], t['modificado'], *t['pedido']] for t in tomas],
                'reglas': [c.UMBRAL_DB, c.DURACION_MINIMA, c.REFINAR_SONIDO_DB, c.REFINAR_AIRE,
                           c.REFINAR_BUSCA_ARRANQUE, c.REFINAR_BUSCA_COLA, c.CALIDAD_MEZZANINE]}
    return hashlib.sha256(json.dumps(material, sort_keys=True).encode('utf-8')).hexdigest()[:16]


# ---------------------------------------------------------------- the cut of a take

def senales(toma, carpeta_cache, cache):
    """(dB per 10 ms block, silences) of the take's file, measured once per file and run."""
    clave = str(toma['ruta'])
    if clave not in cache:
        m = motor()
        archivo = {'ruta': clave, 'tamano': toma['tamano'], 'modificado': toma['modificado']}
        indice = 'toma-' + hashlib.sha1(clave.encode('utf-8')).hexdigest()[:10]
        db = m.empalmes.nivel_por_bloque(archivo, carpeta_cache, indice)
        cache[clave] = (db, m.silencios.detectar(clave, avisar=False))
    return cache[clave]


def bordes_de_voz(db, silencios_, desde, hasta):
    """Where to cut a take so it starts and ends on its voice: (cut, voice, warnings).

    The edge counterpart of empalmes.refinar, rules 1 and 2 (see the module
    docstring). `db` is the level of each 10 ms block of the whole file, and
    `silencios_` its silences; `desde` and `hasta` are the take in the plan.
    """
    c = asm().config
    por_segundo = motor().empalmes.BLOQUES_POR_SEGUNDO
    aire = c.REFINAR_AIRE
    sonido = db > c.REFINAR_SONIDO_DB
    nb = len(sonido)
    avisos = []

    def bloque(t):
        return min(nb, max(0, int(round(t * por_segundo))))

    def quieto(t0, t1):
        a, b = bloque(t0), bloque(t1)
        return b <= a or not sonido[a:b].any()

    # 1. The coarse voice: a silence that covers an edge moves it.
    v0, v1 = desde, hasta
    for silencio in sorted(silencios_, key=lambda s: s['inicio']):
        if silencio['inicio'] <= v0 + 0.001 < silencio['fin']:
            v0 = silencio['fin']
        if silencio['inicio'] < v1 - 0.001 <= silencio['fin']:
            v1 = silencio['inicio']
    k_desde, k_hasta = bloque(desde), bloque(hasta)
    if v1 - v0 < 1 / por_segundo or not sonido[k_desde:k_hasta].any():
        raise Parar(f'Entre {desde:g} y {hasta:g} s no hay voz: la toma es silencio.')

    # 2. The fine start: the sound at v0, or the first one after it, inside the
    # take. It looks back no further than the engine's search window: in a room
    # whose floor is above REFINAR_SONIDO_DB everything "sounds", and walking
    # back without a limit would keep the whole leading silence.
    limite = max(desde, v0 - c.REFINAR_BUSCA_ARRANQUE)
    k_limite = bloque(limite)
    k = min(bloque(v0), k_hasta - 1)
    if sonido[k]:
        while k - 1 >= k_limite and sonido[k - 1]:
            k -= 1
    else:
        while k < k_hasta and not sonido[k]:
            k += 1
    inicio = k / por_segundo
    while inicio - aire >= limite and not quieto(inicio - aire, inicio):
        j = bloque(inicio) - 1
        while j >= k_desde and not sonido[j]:
            j -= 1
        while j >= k_desde and sonido[j]:
            j -= 1
        inicio = (j + 1) / por_segundo

    # The fine end: the sound just before v1, or the last one before it, inside
    # the take, looking forward no further than the engine's search window.
    limite = min(hasta, v1 + c.REFINAR_BUSCA_COLA)
    k_limite = bloque(limite)
    k = max(bloque(v1) - 1, bloque(inicio))
    if sonido[k]:
        while k + 1 < k_limite and sonido[k + 1]:
            k += 1
    else:
        while k > bloque(inicio) and not sonido[k]:
            k -= 1
    fin = (k + 1) / por_segundo
    while fin + aire <= limite and not quieto(fin, fin + aire):
        j = bloque(fin)
        while j < k_hasta and not sonido[j]:
            j += 1
        while j < k_hasta and sonido[j]:
            j += 1
        fin = j / por_segundo

    # 3. The cut: the air on each side, inside the take.
    corte = [max(desde, inicio - aire), min(hasta, fin + aire)]
    if sonido[k_desde]:
        avisos.append(f'arranca sobre sonido en {desde:.2f} s: puede cortar una palabra (se corrige "desde" en el plan)')
    elif inicio - corte[0] < aire - 0.005:
        avisos.append(f'deja {inicio - corte[0]:.2f} s antes de la voz y no {aire:g}: "desde" está pegado a la voz')
    if sonido[max(k_desde, k_hasta - 1)]:
        avisos.append(f'termina sobre sonido en {hasta:.2f} s: puede cortar una palabra (se corrige "hasta" en el plan)')
    elif corte[1] - fin < aire - 0.005:
        avisos.append(f'deja {corte[1] - fin:.2f} s después de la voz y no {aire:g}: "hasta" está pegado a la voz')
    return [round(corte[0], 3), round(corte[1], 3)], [round(inicio, 3), round(fin, 3)], avisos


# ---------------------------------------------------------------- the join

def formato_de(toma):
    info = toma['info']
    return (info['ancho'], info['alto'], info['fps_num'], info['fps_den'], toma['frecuencia'], toma['canales'])


def conformar(toma, corte, formato, salida):
    """The cut of a take in another format, taken to the body's: (path, frames). One mezzanine encode."""
    ancho, alto, num, den, frecuencia, canales = formato
    info = toma['info']
    if abs(info['ancho'] * alto - info['alto'] * ancho) > 0.01 * info['alto'] * ancho:
        raise Parar(f'La toma del {toma["rol"]} es {info["ancho"]}x{info["alto"]} y el cuerpo {ancho}x{alto}: '
                    'otra proporción. Unirlas pide recortar o agregar franjas, y eso lo decide la persona.')
    if canales not in (1, 2):
        raise Parar(f'El cuerpo tiene {canales} canales de audio: se unen tomas mono o estéreo.')
    c, m = asm().config, motor()
    fps = num / den
    # The quarter-frame shift before fps= is montar.py's (montar.filtro, reel.py
    # CUARTO_DE_CUADRO): OBS writes times in whole milliseconds, and without it
    # the frame that fps keeps jumps from one side of the rounding to the other.
    filtro = (f'[0:v:0]setpts=PTS+{0.25 / fps:.6f}/TB,fps={num}/{den},'
              f'scale={ancho}:{alto}:flags=lanczos,setsar=1[v];'
              f'[0:a:0]aresample={frecuencia},aformat=channel_layouts={"mono" if canales == 1 else "stereo"}[a]')
    encoder = c.encoder_de_video()
    comando = [c.FFMPEG, '-v', 'error', '-y', '-ss', f'{corte[0]:.3f}', '-to', f'{corte[1]:.3f}',
               '-i', str(toma['ruta']), '-filter_complex', filtro, '-map', '[v]', '-map', '[a]',
               *asm().pegar.argumentos_de_video(encoder, c.CALIDAD_MEZZANINE),
               '-pix_fmt', 'yuv420p', *m.etiquetas_de_color(toma['ruta']),
               '-fps_mode', 'cfr', '-r', f'{num}/{den}',
               '-c:a', 'aac', '-b:a', c.BITRATE_AUDIO, '-ar', str(frecuencia), '-ac', str(canales),
               '-movflags', '+faststart', str(salida)]
    resultado = subprocess.run(comando, capture_output=True, text=True, encoding='utf-8', errors='replace')
    if resultado.returncode != 0:
        raise Parar(f'ffmpeg no pudo llevar la toma del {toma["rol"]} al formato del cuerpo:\n'
                    f'{resultado.stderr[-1200:]}')
    return salida, asm().probar(salida)['cuadros']


def unir(partes, carpeta, destino):
    """The parts (take, cut) joined in one frame-exact encode. Returns (segments, frames, conformed)."""
    m, c = motor(), asm().config
    cuerpo = partes[-1][0]
    formato = formato_de(cuerpo)
    _, _, num, den, frecuencia, canales = formato
    entradas, segmentos, rejilla, conformadas = [], [], [], []
    for toma, corte in partes:
        ruta = toma['ruta']
        tramo = tuple(corte)
        if formato_de(toma) != formato:
            ruta, cuadros = conformar(toma, corte, formato, carpeta / f'conformada-{toma["rol"]}.mp4')
            tramo = (0.0, cuadros * den / num)
            conformadas.append(toma['rol'])
        segmento = m.cuantizar([tramo], num, den, frecuencia)
        if not segmento:
            raise Parar(f'El corte de la toma del {toma["rol"]} es más corto que un cuadro.')
        se_puede, _ = m.renumerable(m.huecos_de_cuadros(ruta, num, den), segmento)
        rejilla.append((num, den) if se_puede else None)
        entradas.append(ruta)
        segmentos.append(segmento)
    m.renderizar(entradas, segmentos, destino, num, den, frecuencia, canales, c.encoder_de_video(),
                 m.etiquetas_de_color(cuerpo['ruta']), carpeta / 'filtergraph.txt',
                 calidad=c.CALIDAD_MEZZANINE, rejilla=rejilla)
    cuadros = sum(fin - inicio for segmento in segmentos for inicio, fin, _, _ in segmento)
    return segmentos, cuadros, conformadas


def foto_del_empalme(fuente, segundo, fps, salida):
    """empalme.jpg: the two frames before the join and the two after, side by side."""
    comando = [asm().config.FFMPEG, '-v', 'error', '-y', '-ss', f'{max(0.0, segundo - 2 / fps):.4f}',
               '-i', str(fuente), '-frames:v', '4', '-vf', 'scale=270:-2,tile=4x1', str(salida)]
    subprocess.run(comando, capture_output=True, check=False)


# ---------------------------------------------------------------- armar

def armar_variante(entrada, contexto):
    """Builds one variant. Returns (state, printed lines). Raises Parar with the reason.

    An entry with `toma` is a loose reel: one take, no join (see the module docstring)."""
    una = entrada.get('toma') is not None
    if una and (entrada.get('toma_gancho') is not None or entrada.get('toma_cuerpo') is not None):
        raise Parar('La variante lleva "toma" (una sola grabación) o "toma_gancho" y "toma_cuerpo", no las dos cosas.')
    requeridas = ('id', 'edicion', 'toma') if una else ('id', 'idea', 'gancho', 'edicion', 'toma_gancho', 'toma_cuerpo')
    for clave in requeridas:
        if entrada.get(clave) in (None, ''):
            raise Parar(f'A la variante le falta "{clave}".')
    nivel = nivel_de(entrada['edicion'])
    ajustes, por_defecto = ajustes_de(entrada.get('ajustes') or {}, nivel)
    vslug = slug_de(entrada['id'])
    carpeta = contexto['lote_dir'] / 'variantes' / vslug
    ruta_estado = carpeta / 'variante.json'
    previo = leer_variante(ruta_estado) if ruta_estado.exists() else {}
    ajustes, por_defecto = conservar_sello(ajustes, por_defecto, previo)
    fuente = carpeta / 'fuente.mp4'
    lote = contexto['lote']

    if una:
        tomas = [resolver_toma('reel', entrada['toma'], contexto['carpeta_tomas'])]
    else:
        tomas = [resolver_toma('gancho', entrada['toma_gancho'], contexto['carpeta_tomas']),
                 resolver_toma('cuerpo', entrada['toma_cuerpo'], contexto['carpeta_tomas'])]
    firma = firma_de(tomas)
    base = {
        'tipo': 'variante-reel',
        'titulo': f'{lote} · {entrada["id"]}',
        'estado': previo.get('estado') or 'borrador',
        'creado_en': previo.get('creado_en') or ahora(),
        'actualizado_en': ahora(),
        'lote': lote,
        'id': entrada['id'],
        'slug': vslug,
        'idea': entrada.get('idea'),
        'gancho': entrada.get('gancho'),
        'nivel': nivel,
        'capacidad': f'editar-reel-{nivel}',
        'slug_edicion': f'{lote}-{vslug}-reel-{nivel}',
        'plan': ruta_para_json(contexto['plan']),
        'ajustes': ajustes,
        'por_defecto': por_defecto,
    }

    hecha = previo.get('fuente') or {}
    if hecha.get('estado') == 'lista' and fuente.exists() and not contexto['rehacer']:
        if hecha.get('firma') != firma:
            raise Parar('Ya tiene una fuente armada con otras tomas o con otro tramo. --rehacer la reemplaza, '
                        'y la edición que se haya hecho sobre la anterior queda para rehacer.')
        if huella_de(fuente) != hecha.get('sha256'):
            raise Parar(f'{ruta_para_json(fuente)} no es el que se armó (otra huella): --rehacer lo vuelve a armar.')
        lineas = ['  ya armada con las mismas tomas: no se toca']
        cambio_nivel = previo.get('nivel') != nivel
        if previo.get('ajustes') != ajustes or cambio_nivel:
            lineas.append('  los ajustes del plan cambiaron: se actualizan en variante.json'
                          + (f' (el nivel pasa de {previo.get("nivel")} a {nivel})' if cambio_nivel else ''))
            if (previo.get('edicion') or {}).get('estado') == 'lista':
                lineas.append('  AVISO la edición se hizo con los ajustes anteriores: hay que rehacerla')
        # The level only changes for a loose reel; a batch variant's code carries it, so these stay equal.
        estado = dict(previo, **{k: base[k] for k in ('actualizado_en', 'ajustes', 'por_defecto', 'plan',
                                                      'nivel', 'capacidad', 'slug_edicion')})
        return estado, lineas

    carpeta.mkdir(parents=True, exist_ok=True)
    cortes, lineas = [], []
    for toma in tomas:
        db, silencios_ = senales(toma, contexto['carpeta_cache'], contexto['cache'])
        corte, voz, avisos = bordes_de_voz(db, silencios_, *toma['pedido'])
        if toma['rol'] == 'gancho' and voz[1] - voz[0] > GANCHO_VOZ_MAXIMA:
            avisos.append(f'la voz dura {voz[1] - voz[0]:.1f} s y un gancho se dice en {GANCHO_VOZ_MAXIMA:g} s o '
                          'menos: puede traer la claqueta u otra toma')
        toma.update(corte=corte, voz=voz, avisos=avisos)
        cortes.append(corte)
    mismo = not una and tomas[0]['ruta'] == tomas[1]['ruta']
    if mismo and not (cortes[0][1] <= cortes[1][0] or cortes[1][1] <= cortes[0][0]):
        raise Parar('El gancho y el cuerpo se pisan en el mismo archivo: los tramos del plan se superponen.')

    temporal = carpeta / 'fuente.parcial.mp4'
    segmentos, cuadros, conformadas = unir([(t, c) for t, c in zip(tomas, cortes)], carpeta, temporal)
    m = motor()
    _, problemas = m.verificar_salida(temporal, cuadros, len(tomas))
    info = asm().probar(temporal)
    num, den = info['fps_num'], info['fps_den']
    largos = [(fin - inicio) * den / num for segmento in segmentos for inicio, fin, _, _ in segmento]
    # One take has no join to measure: its edges were cut with the same rules as a take's.
    union, empalme = None, None
    if not una:
        union = largos[0]
        estado_archivo = temporal.stat()
        db_fuente = m.empalmes.nivel_por_bloque(
            {'ruta': str(temporal), 'tamano': estado_archivo.st_size, 'modificado': int(estado_archivo.st_mtime)},
            carpeta, 'fuente')
        empalme = m.empalmes.pausas_en_empalmes([[0.0, union], [union, union + largos[1]]], db_fuente, num / den)
    if info['cuadros'] != cuadros:
        problemas.append(f'la fuente tiene {info["cuadros"]} cuadros y los cortes suman {cuadros}')
    if empalme and empalme['sobre_sonido']:
        # Reported, as the engine reports it (pausas_en_empalmes "se informa, no
        # frena nada"): in a room whose floor is above REFINAR_SONIDO_DB every
        # cut touches sound, and that is noise, not a word.
        tomas[0]['avisos'].append('el empalme corta sobre sonido: un bloque de 10 ms pegado al corte suena '
                                  '(se escucha el empalme antes de editar)')
    if problemas:
        raise Parar('La fuente no pasó la verificación: ' + '; '.join(problemas) + f'. Quedó en {temporal}.')
    os.replace(temporal, fuente)
    for sobra in carpeta.glob('empalmes-fuente-audio.npz'):
        sobra.unlink()
    if union is not None:
        foto_del_empalme(fuente, union, num / den, carpeta / 'empalme.jpg')

    tomas_json, t = [], 0.0
    for toma, segmento, largo in zip(tomas, segmentos, largos):
        inicio, fin = segmento[0][0], segmento[0][1]
        conformada = toma['rol'] in conformadas
        corte = toma['corte'] if conformada else [round(inicio * den / num, 3), round(fin * den / num, 3)]
        tomas_json.append({
            'rol': toma['rol'],
            'archivo': ruta_para_json(toma['ruta']),
            'bytes': toma['tamano'],
            'modificado': datetime.fromtimestamp(toma['modificado']).astimezone().isoformat(timespec='seconds'),
            'formato': {'ancho': toma['info']['ancho'], 'alto': toma['info']['alto'],
                        'fps': f'{toma["info"]["fps_num"]}/{toma["info"]["fps_den"]}',
                        'frecuencia': toma['frecuencia'], 'canales': toma['canales']},
            'pedido': toma['pedido'],
            'voz': toma['voz'],
            'corte': corte,
            'recorte': [round(corte[0] - toma['pedido'][0], 3), round(toma['pedido'][1] - corte[1], 3)],
            'en_fuente': [round(t, 3), round(t + largo, 3)],
            'conformada': conformada,
            'avisos': toma['avisos'],
        })
        t += largo
    hecha = {
        'estado': 'lista',
        'archivo': ruta_para_json(fuente),
        'sha256': huella_de(fuente),
        'bytes': fuente.stat().st_size,
        'duracion': round(cuadros * den / num, 3),
        'cuadros': cuadros,
        'formato': {'ancho': info['ancho'], 'alto': info['alto'], 'fps': f'{num}/{den}',
                    'frecuencia': info['frecuencia'], 'canales': info['canales']},
        'union': None if union is None else {
            'segundo': round(union, 3), 'pausa': round(empalme['mediana'], 3) if empalme else None,
            'sobre_sonido': empalme['sobre_sonido'] if empalme else 0},
        'tomas': tomas_json,
        'firma': firma,
        'armada_en': ahora(),
    }
    edicion = previo.get('edicion') or {}
    if edicion.get('estado') in ('lista', 'error'):
        edicion = {'estado': 'pendiente', 'anteriores': list(edicion.get('anteriores') or []) + [
            {'estado': edicion.get('estado'), 'terminado_en': edicion.get('terminado_en'),
             'version': (edicion.get('entrega') or {}).get('version'),
             'sha256': (edicion.get('entrega') or {}).get('sha256'),
             'motivo': 'la fuente se volvió a armar'}]}
    estado = dict(base, fuente=hecha, edicion=edicion or {'estado': 'pendiente'})

    for toma in tomas_json:
        nombre = Path(toma['archivo']).name
        lineas.append(f'  {toma["rol"]:6s} {nombre}: pedido {toma["pedido"][0]:.2f}-{toma["pedido"][1]:.2f} s -> '
                      f'corte {toma["corte"][0]:.3f}-{toma["corte"][1]:.3f} s (voz {toma["voz"][0]:.2f}-'
                      f'{toma["voz"][1]:.2f}; recorta {toma["recorte"][0]:.2f} s al arranque y '
                      f'{toma["recorte"][1]:.2f} s al final)' + ('; conformada al formato del cuerpo'
                                                                   if toma['conformada'] else ''))
        lineas += [f'  AVISO {toma["rol"]}: {aviso}' for aviso in toma['avisos']]
    formato = hecha['formato']
    partes = 'una sola toma' if una else f'gancho {largos[0]:.3f} + cuerpo {largos[1]:.3f}'
    lineas.append(f'  fuente: {hecha["archivo"]}: {formato["ancho"]}x{formato["alto"]} a {formato["fps"]} fps, '
                  f'{formato["frecuencia"]} Hz x {formato["canales"]}, {hecha["duracion"]:.3f} s '
                  f'({partes}), {cuadros} cuadros')
    if empalme:
        lineas.append(f'  empalme en {union:.3f} s: pausa {empalme["mediana"]:.2f} s, '
                      f'{empalme["sobre_sonido"]} cortes con sonido en el borde')
    lineas.append(f'  sha256 {hecha["sha256"][:16]}...'
                  + ('' if una else f'  ·  {ruta_para_json(carpeta / "empalme.jpg")}'))
    return estado, lineas


def cmd_armar(args):
    plan_ruta = Path(args.plan)
    if not plan_ruta.is_file():
        raise Parar(f'No existe el plan {plan_ruta}.')
    plan = json.loads(plan_ruta.read_text(encoding='utf-8'))
    lote = str(plan.get('lote') or '').strip()
    if not re.fullmatch(r'[a-z0-9][a-z0-9-]*', lote):
        raise Parar(f'"lote" es el nombre de la carpeta del lote, en minúsculas, números y guiones '
                    f'(por ejemplo 2026-11-10-lote-03); vino {lote!r}.')
    variantes = plan.get('variantes')
    if not isinstance(variantes, list) or not variantes:
        raise Parar('El plan no tiene "variantes".')
    carpeta_tomas = args.lote_dir or plan.get('carpeta')
    carpeta_tomas = Path(carpeta_tomas) if carpeta_tomas else None
    if carpeta_tomas is not None and not carpeta_tomas.is_dir():
        raise Parar(f'La carpeta de las tomas no existe: {carpeta_tomas}')
    vistos = {}
    for entrada in variantes:
        slug = slug_de(entrada.get('id') or '')
        if slug in vistos:
            raise Parar(f'Las variantes {vistos[slug]!r} y {entrada.get("id")!r} dan la misma carpeta ({slug}).')
        vistos[slug] = entrada.get('id')
    elegidas = variantes
    if args.variante:
        pedidas = {slug_de(v) for v in args.variante}
        elegidas = [v for v in variantes if slug_de(v.get('id')) in pedidas]
        faltan = pedidas - {slug_de(v.get('id')) for v in elegidas}
        if faltan:
            raise Parar(f'El plan no tiene las variantes {sorted(faltan)}.')

    asm().config.exigir_ffmpeg()
    lote_dir = asm().config.carpeta_trabajo(lote, crear=True)
    contexto = {'lote': lote, 'lote_dir': lote_dir, 'plan': plan_ruta.resolve(), 'carpeta_tomas': carpeta_tomas,
                'carpeta_cache': lote_dir / 'senales', 'cache': {}, 'rehacer': args.rehacer}
    contexto['carpeta_cache'].mkdir(exist_ok=True)
    print(f'Lote {lote}: {len(elegidas)} variante(s) -> {ruta_para_json(lote_dir / "variantes")}/\n')
    fallidas, conservadas = [], []
    for entrada in elegidas:
        vid = entrada.get('id')
        de_que = ('reel suelto, una sola toma' if entrada.get('toma') is not None
                  else f'gancho {entrada.get("gancho")} de la idea {entrada.get("idea")}')
        print(f'== {vid} ({de_que}, edición {entrada.get("edicion")}) ==', flush=True)
        ruta_estado = lote_dir / 'variantes' / slug_de(vid) / 'variante.json'
        try:
            estado, lineas = armar_variante(entrada, contexto)
        except (Parar, RuntimeError, ValueError) as problema:
            fallidas.append(vid)
            print(f'  FALLA {problema}\n', flush=True)
            ruta_estado.parent.mkdir(parents=True, exist_ok=True)
            previo = json.loads(ruta_estado.read_text(encoding='utf-8')) if ruta_estado.exists() else {}
            if (previo.get('fuente') or {}).get('estado') == 'lista' and (ruta_estado.parent / 'fuente.mp4').exists():
                # A source already built stays valid: a failed rebuild leaves it as it was.
                conservadas.append(vid)
                continue
            fuente = dict(previo.get('fuente') or {}, estado='error', motivo=str(problema), armada_en=ahora())
            escribir_variante(ruta_estado, dict(previo, **{
                'tipo': 'variante-reel', 'titulo': f'{lote} · {vid}', 'estado': previo.get('estado') or 'borrador',
                'creado_en': previo.get('creado_en') or ahora(), 'actualizado_en': ahora(), 'lote': lote,
                'id': vid, 'slug': slug_de(vid), 'fuente': fuente,
                'edicion': previo.get('edicion') or {'estado': 'pendiente'}}))
            continue
        escribir_variante(ruta_estado, estado)
        print('\n'.join(lineas) + f'\n  estado: {ruta_para_json(ruta_estado)}\n', flush=True)
    hechas = len(elegidas) - len(fallidas)
    nuevas = [v for v in fallidas if v not in conservadas]
    print(f'{hechas} de {len(elegidas)} variantes con su fuente lista.'
          + (f' Fallaron: {", ".join(str(v) for v in nuevas)} (el motivo quedó en su variante.json).'
             if nuevas else '')
          + (f' No se rearmaron: {", ".join(str(v) for v in conservadas)} (sigue la fuente armada antes).'
             if conservadas else '')
          + ' Nada se publicó.')
    return 1 if fallidas else 0


# ---------------------------------------------------------------- titulo

TITULO_MAXIMO = 120
"""Characters of a proposed hook text: three short lines with room to spare. The rule
for its words is TEXTO 1 of generar-ig-reel (six words at most); this only guards the file."""


def titulo_limpio(texto):
    """The hook text as the edit draws it: blanks collapsed, lines (split with «|») trimmed."""
    lineas = [' '.join(linea.split()) for linea in str(texto or '').split('|')]
    limpio = '|'.join(linea for linea in lineas if linea)
    if not limpio:
        raise Parar('--texto está vacío: el texto del gancho necesita palabras.')
    if len(limpio) > TITULO_MAXIMO:
        raise Parar(f'--texto tiene {len(limpio)} caracteres y el texto del gancho va hasta {TITULO_MAXIMO}.')
    return limpio


def proponer_titulo(datos, texto):
    """The state with Claude's hook text in ajustes.texto_gancho and a note that it was proposed.

    Only for a level that draws it (mid, full), and never over a text a person wrote: one that
    Claude proposed before (a retried edit) is replaced. The note, `texto_gancho_propuesto`,
    lives outside `ajustes`, so the panel's review says who wrote the title."""
    if datos.get('nivel') not in ('mid', 'full'):
        raise Parar(f'El nivel {datos.get("nivel")} no dibuja el texto del gancho: no hay título que proponer.')
    ajustes = dict(datos.get('ajustes') or {})
    actual = str(ajustes.get('texto_gancho') or '').strip()
    propuesto = (datos.get('texto_gancho_propuesto') or {}).get('texto')
    if actual and actual != propuesto:
        raise Parar('La variante ya tiene un texto de gancho escrito por la persona: no se reemplaza.')
    limpio = titulo_limpio(texto)
    ajustes['texto_gancho'] = limpio
    return dict(datos, ajustes=ajustes, texto_gancho_propuesto={'texto': limpio, 'propuesto_en': ahora()},
                actualizado_en=ahora())


def cmd_titulo(args):
    ruta = ruta_de_variante(args.variante)
    datos = proponer_titulo(leer_variante(ruta), args.texto)
    escribir_variante(ruta, datos)
    print(f'Texto del gancho propuesto: «{datos["ajustes"]["texto_gancho"]}». Quedó en {ruta_para_json(ruta)} '
          '(ajustes.texto_gancho y texto_gancho_propuesto). Nada se publicó.')
    return 0


# ---------------------------------------------------------------- CLI

def main():
    parser = argparse.ArgumentParser(description='La fuente de cada variante de un lote de reels: gancho + cuerpo.')
    sub = parser.add_subparsers(dest='comando', required=True)
    c = sub.add_parser('armar', help='une la toma del gancho con la del cuerpo de cada variante del plan')
    c.add_argument('--plan', required=True, help='el plan del lote (JSON con "lote" y "variantes")')
    c.add_argument('--lote-dir', default=None, help='la carpeta de las tomas; si no, la "carpeta" del plan')
    c.add_argument('--variante', action='append', default=None,
                   help='solo esta variante (su id); se repite para varias')
    c.add_argument('--rehacer', action='store_true',
                   help='vuelve a armar una fuente ya armada (su edición queda para rehacer)')
    c.set_defaults(func=cmd_armar)
    t = sub.add_parser('titulo', help='modo panel: escribe el texto del gancho que propuso Claude (un reel suelto, '
                                       'o una variante cuyo gancho no tiene texto)')
    t.add_argument('--variante', required=True, help='el variante.json del reel suelto o de la variante')
    t.add_argument('--texto', required=True, help='el texto del gancho; las líneas se separan con «|»')
    t.set_defaults(func=cmd_titulo)
    args = parser.parse_args()
    try:
        return args.func(args)
    except (Parar, config.ConfigError, RuntimeError, ValueError) as problema:
        print(problema, file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print('\nCortado a mano.', file=sys.stderr)
        return 130


if __name__ == '__main__':
    sys.exit(main())
