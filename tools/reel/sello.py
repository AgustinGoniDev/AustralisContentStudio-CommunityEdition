#!/usr/bin/env python3
"""
The sello of a batch variant: what makes each variant of a reel batch a different video.

A batch crosses hooks with bodies, so one body take goes into several variants and a
hook recorded once goes into several more. On 2026-11-11 the six variants of lote-01
went out as trial reels, one per hour, all at the same speed and with the same look,
and Instagram took them as the same video: about 30 views each. It was decided that
every variant of a batch comes out as a different video, built into the edit itself
and not added afterwards as a remix (docs/ARQUITECTURA.md, decision 52). The panel
assigns each variant its sello when the batch goes to production (panel/lib/reels/
sello.ts) and carries it in the batch's plan.json into the variant's variante.json:

  ajustes.velocidad   its own speed, in steps of 0.02 around the variant's base
                      speed, applied by `reel.py fuente`. It changes the audio and the
                      duration: Instagram groups pieces whose audio is identical, and
                      a small atempo is not noticeable in a voice (trial-reels/
                      variaciones.py, sellar()). Always atempo, never asetrate.
  ajustes.sello       its number in the batch and its look: the saturation, a slight
                      warm or cool shift and a base zoom towards the face, applied by
                      `reel.py fuente` in the same encode. Subtle on purpose: it has
                      to look like the same camera.
  ajustes.musica      its music bed: one track of MUSICA_DIR, chosen by the panel so
                      that two variants of a batch do not share it while there are
                      enough tracks (panel/lib/reels/musica.ts), mixed under the voice
                      by `reel.py musica` at the end of the edit. A different track
                      also separates the audio of two variants with the same body.
                      False when the person turned the music off; None when nobody
                      chose one (no MUSICA_DIR when the batch went to production, or a
                      plan written by hand), and the reel goes without music.

This module holds what the tools share about the sello: the check of a sello as the
plan gives it (variantes.py), the colour filter (reel.py fuente, and remix.py for its
saturation step), the crop of the base zoom (reel.py fuente), the check that an
edit's source carries what the variant asked for (reel.py entregar --variante), and
the same two checks for the music bed (validar_musica, musica_no_aplicada).
Standard library only, so remix.py, variantes.py and reel.py can all import it.
"""

CLAVES = ('numero', 'saturacion', 'temperatura', 'zoom')
"""The keys of `ajustes.sello`. The speed is not one of them: it is `ajustes.velocidad`,
the variant's own field in the API (`speed`), so a change in Revisión reaches it."""

SATURACION = (1.0, 1.2)
"""The saturation a sello may ask for. The panel uses 1.00 to 1.15; 1.15 is also the
remix's (remix.py, SATURACION), the most that still reads as the same camera."""

TEMPERATURA_NEUTRA = 6500
"""colortemperature's default, in Kelvin. At this value no filter is written: the
filter is not the identity there (measured on b1.mp4 of lote-01 on 2026-11-11, with
pl=1 the blue channel drops 1.7 levels)."""

TEMPERATURA = (5800, 7200)
"""The colour temperature a sello may ask for. The panel uses 6100 (warm) and 6900
(cool). With pl=1 (lightness kept), on b1.mp4: 6100 moves the mean red up 3.3 levels
and the blue down 4.4; 6900 moves the red down 2.4 and the blue up 1.9."""

ZOOM = (1.0, 1.1)
"""The base zoom a sello may ask for. The panel uses 1.00 to 1.08, the range of the
reframes of editar-reel-mid. On top of it the zooms of `reel.py encuadrar` keep the
1.3 ceiling over the person (trailer.ZOOM_MAXIMO) for the product of both."""


def _numero(valor, nombre, minimo, maximo):
    if isinstance(valor, bool) or not isinstance(valor, (int, float)):
        raise ValueError(f'"{nombre}" del sello es un número; vino {valor!r}.')
    if not minimo <= valor <= maximo:
        raise ValueError(f'"{nombre}" del sello vale {valor:g}: va entre {minimo:g} y {maximo:g}.')
    return float(valor)


def valores(saturacion=1.0, temperatura=TEMPERATURA_NEUTRA, zoom=1.0):
    """A look checked against the ranges: {'saturacion', 'temperatura', 'zoom'}. ValueError if not."""
    return {
        'saturacion': round(_numero(saturacion, 'saturacion', *SATURACION), 3),
        'temperatura': int(round(_numero(temperatura, 'temperatura', *TEMPERATURA))),
        'zoom': round(_numero(zoom, 'zoom', *ZOOM), 3),
    }


def validar(dato):
    """`ajustes.sello` as the plan gives it, checked: a dict with its four keys, or None.

    Raises ValueError with the reason, in Spanish, for the variant's state."""
    if dato is None:
        return None
    if not isinstance(dato, dict):
        raise ValueError(f'"sello" es un objeto con {", ".join(CLAVES)}; vino {dato!r}.')
    sobran = sorted(set(dato) - set(CLAVES))
    faltan = sorted(set(CLAVES) - set(dato))
    if sobran or faltan:
        raise ValueError(f'"sello" lleva {", ".join(CLAVES)}'
                         + (f'; sobran {sobran}' if sobran else '') + (f'; faltan {faltan}' if faltan else '') + '.')
    numero = dato['numero']
    if isinstance(numero, bool) or not isinstance(numero, int) or numero < 1:
        raise ValueError(f'"numero" del sello es un entero desde 1; vino {numero!r}.')
    return {'numero': numero, **valores(dato['saturacion'], dato['temperatura'], dato['zoom'])}


def filtro_color(saturacion=1.0, temperatura=TEMPERATURA_NEUTRA):
    """The ffmpeg filters of a change of colour, or None when there is none.

    `eq` works on the YUV planes as they come. `colortemperature` works in RGB, so
    ffmpeg converts around it (with the frame's own matrix and range); it is written
    only when the temperature moves, with pl=1 so the image keeps its lightness.
    """
    partes = []
    if abs(float(saturacion) - 1.0) > 1e-9:
        partes.append(f'eq=saturation={float(saturacion):g}')
    if temperatura is not None and int(round(temperatura)) != TEMPERATURA_NEUTRA:
        partes.append(f'colortemperature=temperature={int(round(temperatura))}:pl=1')
    return ','.join(partes) or None


def tono(temperatura):
    """How a person reads the temperature: «neutro», «cálido» or «frío»."""
    if temperatura is None or int(round(temperatura)) == TEMPERATURA_NEUTRA:
        return 'neutro'
    return 'cálido' if temperatura < TEMPERATURA_NEUTRA else 'frío'


def recorte_con_zoom(caja, cara_x, menton_y, zoom):
    """The crop of the base zoom inside `caja`, the box fuente crops anyway: (w, h, x, y).

    The box shrinks by `zoom`, keeping its proportion with even sizes, and is placed so
    that the centre of the face keeps its x and the chin keeps its y in the frame: the
    face grows from the chin up, and what is cut falls at the bottom and at the sides.
    The chin stays where fuente measured it, so the rule of the subtitle line (the chin
    above it) holds after the zoom as it held before. Everything in pixels of the
    recording; the result is clamped inside the box.
    """
    ancho, alto, x, y = caja
    if zoom <= 1.0:
        return tuple(caja)
    nuevo_alto = max(2, int(round(alto / zoom / 2)) * 2)
    nuevo_ancho = max(2, int(round(nuevo_alto * ancho / alto / 2)) * 2)
    nx = x + (cara_x - x) * (1 - nuevo_ancho / ancho)
    ny = y + (menton_y - y) * (1 - nuevo_alto / alto)
    nx = int(round(min(max(nx, x), x + ancho - nuevo_ancho)))
    ny = int(round(min(max(ny, y), y + alto - nuevo_alto)))
    return nuevo_ancho, nuevo_alto, nx, ny


def no_aplicado(ajustes, encuadre):
    """What of the variant's speed and sello the edit's source does not carry: a list of reasons.

    `ajustes` is the variant's (variante.json), `encuadre` the encuadre.json `reel.py
    fuente` wrote in the work folder. Empty when the source is the one the variant asks
    for. A requested zoom that fuente could not apply (no face model, or the chin
    already under the subtitle line) counts as carried: fuente said why in its AVISO.
    """
    motivos = []
    velocidad = (ajustes or {}).get('velocidad')
    hecha = (encuadre or {}).get('velocidad')
    if velocidad is not None and (hecha is None or abs(float(hecha) - float(velocidad)) > 1e-6):
        motivos.append(f'la fuente se hizo a {hecha}x y la variante pide {velocidad:g}x')
    pedido = (ajustes or {}).get('sello')
    if pedido:
        hecho = (encuadre or {}).get('sello') or {}
        comparar = (('saturacion', 'saturacion'), ('temperatura', 'temperatura'), ('zoom', 'zoom_pedido'))
        for clave, clave_hecha in comparar:
            valor = hecho.get(clave_hecha)
            if valor is None or abs(float(valor) - float(pedido[clave])) > 1e-6:
                motivos.append(f'el sello pide {clave} {pedido[clave]:g} y la fuente tiene {valor}')
    return motivos


# ---------------------------------------------------------------- the music bed

MUSICA_CLAVES = ('tema', 'biblioteca', 'licencia', 'url', 'inicio')
"""The keys of a track in `ajustes.musica`. Only "tema" is required: the file name in
MUSICA_DIR. The library and the licence are a copy of what the folder's musica.json
said when the batch went to production, because a subscription library (Epidemic Sound,
Artlist) only clears what is published while the subscription is active. "url" is
where the track came from, and "inicio" the second of the track where the bed starts
(None: at its first sound). The same keys as MusicaSchema in panel/lib/reels/musica.ts."""


def _texto_o_none(valor, nombre):
    if valor is None:
        return None
    if not isinstance(valor, str):
        raise ValueError(f'"{nombre}" de la música es un texto; vino {valor!r}.')
    return valor.strip() or None


def validar_musica(dato):
    """`ajustes.musica` as the plan gives it, checked: None, False or a track with its five keys.

    None: nobody chose a track, the reel goes without music. False: the person turned
    it off. A dict: the track, with the keys it does not bring as None. Raises
    ValueError with the reason, in Spanish, for the variant's state. The file itself is
    looked for when the bed is mixed (reel.py musica), where MUSICA_DIR is read."""
    if dato is None or dato is False:
        return dato
    if not isinstance(dato, dict):
        raise ValueError(f'"musica" es false, null o un objeto con {", ".join(MUSICA_CLAVES)}; vino {dato!r}.')
    sobran = sorted(set(dato) - set(MUSICA_CLAVES))
    if sobran:
        raise ValueError(f'"musica" lleva {", ".join(MUSICA_CLAVES)}; sobran {sobran}.')
    tema = dato.get('tema')
    if not isinstance(tema, str) or not tema.strip():
        raise ValueError(f'"tema" de la música es el nombre de un archivo de MUSICA_DIR; vino {tema!r}.')
    tema = tema.strip()
    if any(c in tema for c in '/\\') or tema in ('.', '..'):
        raise ValueError(f'"tema" de la música es un nombre de archivo, sin carpetas; vino {tema!r}.')
    inicio = dato.get('inicio')
    if inicio is not None:
        if isinstance(inicio, bool) or not isinstance(inicio, (int, float)) or inicio < 0:
            raise ValueError(f'"inicio" de la música son segundos desde 0; vino {inicio!r}.')
        inicio = round(float(inicio), 3)
    return {'tema': tema, 'biblioteca': _texto_o_none(dato.get('biblioteca'), 'biblioteca'),
            'licencia': _texto_o_none(dato.get('licencia'), 'licencia'), 'url': _texto_o_none(dato.get('url'), 'url'),
            'inicio': inicio}


def musica_no_aplicada(ajustes, mezcla, huella_del_reel):
    """What of the variant's music the reel to deliver does not carry: a list of reasons.

    `mezcla` is the mezcla.json `reel.py musica` wrote in the work folder (or None), and
    `huella_del_reel` the sha256 of the file being delivered. A variant with a track is
    delivered only as the output of that mix, with that track; a variant without music
    (None or False) never as a mixed one. Empty when the reel is the one the variant asks for.
    """
    pedido = (ajustes or {}).get('musica')
    mezclado = bool(mezcla) and mezcla.get('salida_sha256') == huella_del_reel
    if isinstance(pedido, dict):
        if not mezclado:
            return [f'la variante lleva el tema {pedido["tema"]} y el reel que se entrega no es la salida de reel.py musica']
        if mezcla.get('tema') != pedido['tema']:
            return [f'la variante lleva el tema {pedido["tema"]} y el reel se mezcló con {mezcla.get("tema")}']
        return []
    if mezclado:
        cual = 'la apagó la persona' if pedido is False else 'no tiene tema elegido'
        return [f'la variante va sin música ({cual}) y el reel que se entrega lleva {mezcla.get("tema")}']
    return []
