#!/usr/bin/env python3
"""
La edicion liviana de un clip: lo que se le suma al montaje para que no sea un
corte pelado.

`montar.py` corta, saca los silencios, quema los subtitulos, el titulo, el
cierre y la miniatura en una pasada, y pone la pantalla de la grabacion
horizontal cuando la vertical la corta (`pantalla.py`). Esto suma, despues de
esa pasada y sobre el archivo que salio, lo que no puede ir adentro de un
filtro de ffmpeg. No es un motor nuevo: cada cosa se le pide al motor que ya
la hace (un solo motor por tarea):

  - las tarjetas animadas, a `motion/mg_reel.py`, el de los reels y el
    trailer (armar y render con HyperFrames), sobre las palabras del clip ya
    montado. Pocas: una o dos, solo donde aportan (las decide el pipeline);
  - la musica de fondo, a `reel/reel.py musica`, la cama de
    `dopaminica/musica.py` con la que salen los reels: un tema de la
    biblioteca de la persona (folders.music), nunca una cancion comercial, muy por debajo de la voz,
    nivelado y verificado. La carpeta de trabajo de esa herramienta se apunta a
    la del clip (`EDITAR_RAIZ_TRABAJO`), asi nada cae en editar/;
  - la marca de agua, una imagen que `montar.py` superpone en la misma pasada.
    Se configura en `watermark` de brand/brand.json: `file` (una imagen) o, sin
    archivo, se dibuja desde `text` e `icon`.

La Dopaminica de un clip (dopaminica.py) usa los mismos motores en otro orden:
el render de mg_reel con sus efectos de sonido, el sonido nivelado otra vez
(`reel.py nivelar`) y la musica, que baja en cada pantalla completa
(`aplicar_dopaminica`).

Todo lo que deja va a `<carpeta del clip>/.edicion/NN/`, que no es un clip ni
lo lista el panel; lo de la Dopaminica, a su propia carpeta
(dopaminica.trabajo_de).
"""

import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, 'reconfigure'):
        _stream.reconfigure(encoding='utf-8')

AQUI = Path(__file__).resolve().parent
HERRAMIENTAS = AQUI.parent
MG_REEL = HERRAMIENTAS / 'motion' / 'mg_reel.py'
REEL = HERRAMIENTAS / 'reel' / 'reel.py'
sys.path.insert(0, str(HERRAMIENTAS))
import studio_config  # noqa: E402  la marca de agua, de brand/brand.json
_NOMBRE_TIPOGRAFIA, TIPOGRAFIA = studio_config.display_font()  # fonts.display_file de brand/brand.json

# Las tarjetas de un clip: las de la edicion de nivel medio, con la entrada
# suave y sin efectos de sonido. Son una o dos en todo el clip; el dinamismo de
# un reel dopaminico no es lo que se pide aca. Sin efectos, el sonido del clip
# es el del montaje: de su render se toma la imagen y el sonido sigue siendo el
# que monto montar.py, cuadro a cuadro igual.
# Solo la tarjeta de vidrio: sobre una pantalla cargada de texto, una cinetica
# sin fondo no se lee (probado el 2026-11-12 sobre 06-11 10-41).
TIPOS_TARJETA = ('tarjeta',)
TARJETAS_MAXIMAS = 2
PLAN_TARJETAS = {'intensidad': 0.8, 'entrada': 'suave', 'sonido': False}

# La musica de un clip va mas baja que la de un reel: la voz manda y el tema
# apenas se oye (18 LU es lo de un reel; lo medido va de 14 a 22). reel.py
# acepta de 12 a 26.
LU_BAJO_LA_VOZ = 22.0
LU_MINIMO = 18.0
LU_MAXIMO = 26.0

# Donde va la marca de agua: arriba a la derecha de la camara, sobre la pared.
# No la pisa el titulo (arriba), el panel del cierre (la mitad de arriba) ni el
# subtitulo (abajo), y queda fuera de la columna de botones de Instagram.
MARCA_ANCHO = 330
MARGEN_MARCA = 34

TIEMPO_TARJETAS = 20 * 60
CUADROS_DE_MAS = 3
TIEMPO_MUSICA = 10 * 60


class EdicionFallida(RuntimeError):
    """Un paso de la edicion que no salio: el clip se entrega sin eso, y se dice."""


def trabajo_de(carpeta, numero):
    """La carpeta de trabajo de un clip: <carpeta>/.edicion/NN/."""
    ruta = Path(carpeta) / '.edicion' / f'{numero:02d}'
    ruta.mkdir(parents=True, exist_ok=True)
    return ruta


def correr(comando, entorno=None, tiempo=None):
    return subprocess.run(comando, capture_output=True, text=True, encoding='utf-8', errors='replace',
                          env=entorno, timeout=tiempo)


def huella_de(datos):
    return hashlib.sha256(json.dumps(datos, sort_keys=True, ensure_ascii=False).encode('utf-8')).hexdigest()[:16]


# ------------------------------------------------------------- las palabras

def escribir_palabras(palabras, velocidad, destino, duracion=None):
    """Las palabras del clip en su linea de tiempo final (despues de acelerar), para anclar las tarjetas.

    `palabras` son las de montar.py, ya en la linea del clip montado pero antes
    del cambio de velocidad; el archivo que sale dura `duracion / velocidad`.
    Es el formato que lee mg_reel.py (segmentos con palabras), con la duracion
    del clip terminado cuando se conoce (lo lee la edicion liviana del panel).
    """
    finales = [{'texto': p['texto'], 'inicio': round(p['inicio'] / velocidad, 3),
                'fin': round(p['fin'] / velocidad, 3)} for p in palabras]
    datos = {'segmentos': [{'palabras': finales}]}
    if duracion is not None:
        datos['duracion'] = round(float(duracion), 3)
    Path(destino).write_text(json.dumps(datos, ensure_ascii=False, indent=1), encoding='utf-8')
    return destino


# --------------------------------------------------------------- tarjetas

def tarjetas_validas(pedido):
    """Las tarjetas que se pueden armar de un `tarjetas` del plan: (lista, problema).

    `pedido` es una lista de overlays de mg_reel.py o {'overlays': [...]}. Solo
    los tipos de un clip y hasta TARJETAS_MAXIMAS. Lo que no es valido se dice:
    no se arma a medias.
    """
    if pedido is None or pedido is False:
        return [], None
    overlays = pedido.get('overlays') if isinstance(pedido, dict) else pedido
    if not isinstance(overlays, list):
        return [], '`tarjetas` tiene que ser una lista de overlays de mg_reel.py'
    if not overlays:
        return [], None
    if len(overlays) > TARJETAS_MAXIMAS:
        return [], f'un clip lleva hasta {TARJETAS_MAXIMAS} tarjetas y el plan pide {len(overlays)}'
    for posicion, overlay in enumerate(overlays, start=1):
        if not isinstance(overlay, dict) or overlay.get('tipo') not in TIPOS_TARJETA:
            return [], f'la tarjeta {posicion} tiene que ser de tipo {" o ".join(TIPOS_TARJETA)}'
        if not overlay.get('desde'):
            return [], f'la tarjeta {posicion} no dice en que palabra entra (`desde`)'
    return overlays, None


def aplicar_tarjetas(video, palabras, overlays, trabajo, limite=None):
    """El clip con las tarjetas dibujadas encima: (ruta del render nuevo, lo que imprimio mg_reel). Levanta EdicionFallida.

    mg_reel.py arma la composicion sobre el clip ya montado (subtitulos y
    titulo quemados) y HyperFrames la renderiza a los mismos cuadros. Del
    render se toma la imagen; el sonido es el del clip montado (ver
    PLAN_TARJETAS), sin volver a codificarlo.
    """
    mg = Path(trabajo) / 'mg'
    mg.mkdir(parents=True, exist_ok=True)
    # `limite`: el segundo del clip terminado donde arranca el panel del cierre. mg_reel.py corta ahi
    # cualquier tarjeta, y no arma una que empezaria despues.
    plan = {**PLAN_TARJETAS, 'overlays': overlays, **({'limite': round(float(limite), 3)} if limite else {})}
    ruta_plan = mg / 'plan.json'
    ruta_plan.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding='utf-8')
    proyecto = mg / 'proyecto'
    armado = correr([sys.executable, str(MG_REEL), 'armar', str(video), str(palabras), str(ruta_plan), str(proyecto)],
                    tiempo=TIEMPO_TARJETAS)
    if armado.returncode != 0:
        raise EdicionFallida(f'mg_reel.py armar no pudo: {(armado.stderr or armado.stdout).strip()[-600:]}')
    render = mg / 'render-mg.mp4'
    hecho = correr([sys.executable, str(MG_REEL), 'render', str(proyecto), str(render), '--forzar'],
                   tiempo=TIEMPO_TARJETAS)
    if hecho.returncode != 0 or not render.exists():
        raise EdicionFallida(f'el render de las tarjetas fallo: {(hecho.stderr or hecho.stdout).strip()[-600:]}')
    salida = Path(trabajo) / 'tarjetas.mp4'
    # El sonido se copia tal cual del clip: medido el 2026-11-12 contra el clip montado, por correlacion, queda
    # en 0 ms. La musica va antes que las tarjetas (ver montar.terminar_edicion): leido con `-ss 0`, como lo lee
    # la cama (musica.decodificar), el sonido de un archivo con la imagen de HyperFrames pierde sus primeras 1024
    # muestras, y la verificacion de reel.py musica lo rechaza por 21,3 ms.
    unido = correr(['ffmpeg', '-v', 'error', '-y', '-i', str(render), '-i', str(video), '-map', '0:v:0', '-map', '1:a:0',
                    '-c', 'copy', '-movflags', '+faststart', '-f', 'mp4', str(salida)])
    if unido.returncode != 0:
        raise EdicionFallida(f'no se pudo unir la imagen de las tarjetas con el sonido del clip: {unido.stderr[-400:]}')
    # HyperFrames dura lo que el mas largo de la imagen y el sonido del clip, redondeado para arriba: uno o
    # dos cuadros de mas al final, que el sonido del clip ya cubre.
    cuadros_base, cuadros_render = cuadros_de(video), cuadros_de(salida)
    if cuadros_base is None or cuadros_render is None or not 0 <= cuadros_render - cuadros_base <= CUADROS_DE_MAS:
        raise EdicionFallida(f'el render de las tarjetas tiene {cuadros_render} cuadros y el clip {cuadros_base}')
    return salida, armado.stdout.strip()


def cuadros_de(video):
    """Cuantos cuadros tiene la imagen de un video, o None."""
    salida = correr(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-count_packets', '-show_entries',
                     'stream=nb_read_packets', '-of', 'csv=p=0', str(video)])
    numero = re.match(r'\s*(\d+)', salida.stdout)
    return int(numero.group(1)) if numero else None


# ----------------------------------------------------------------- musica

def carpeta_de_musica():
    """MUSICA_DIR (entorno o config.json), o None."""
    sys.path.insert(0, str(HERRAMIENTAS / 'presentacion'))
    import config  # noqa: E402  presentacion/config.py: las variables de esta maquina

    valor, _origen = config.configured_value('MUSICA_DIR')
    if not valor or not Path(valor).is_dir():
        return None
    return Path(valor)


def temas_disponibles():
    """Los temas de MUSICA_DIR con sus etiquetas, como los lista reel.py temas: [(tema, etiquetas)]."""
    carpeta = carpeta_de_musica()
    if carpeta is None:
        return []
    sys.path.insert(0, str(HERRAMIENTAS / 'dopaminica'))
    import musica  # noqa: E402  la cama de los reels y su catalogo

    try:
        temas, _avisos = musica.catalogo(carpeta)
    except RuntimeError:
        return []
    return [(t['tema'], t.get('etiquetas') or []) for t in temas]


def musica_pedida(momento, opciones):
    """(tema, lu) que pide un clip, o (None, motivo).

    `musica` del momento: un archivo de MUSICA_DIR, `false` (sin musica) o
    nada, y entonces la del video (`opciones.musica`, igual). `lu_bajo_la_voz`
    del momento o de las opciones cambia la distancia.
    """
    pedido = momento.get('musica', opciones.get('musica'))
    if pedido is None or pedido is False:
        return None, 'sin musica'
    if not isinstance(pedido, str) or not pedido.strip():
        return None, '`musica` tiene que ser el nombre de un tema de MUSICA_DIR o false'
    try:
        lu = float(momento.get('lu_bajo_la_voz', opciones.get('lu_bajo_la_voz', LU_BAJO_LA_VOZ)))
    except (TypeError, ValueError):
        lu = LU_BAJO_LA_VOZ
    return pedido.strip(), min(LU_MAXIMO, max(LU_MINIMO, lu))


def aplicar_musica(video, tema, lu, cola, trabajo):
    """El clip con la cama de musica: la ruta del archivo nuevo. Levanta EdicionFallida.

    Es `reel.py musica` con la carpeta de trabajo del clip: mezcla el tema bajo
    toda la voz, lo apaga sobre la cola de la miniatura (si la hay, `cola`
    segundos) o en el ultimo segundo y medio, nivela a -14 LUFS y verifica.
    """
    trabajo = Path(trabajo)
    if carpeta_de_musica() is None:
        raise EdicionFallida('MUSICA_DIR no esta configurada o no existe en esta maquina: el clip sale sin musica')
    (trabajo / 'encuadre.json').write_text(json.dumps({'cola': round(float(cola), 3)}), encoding='utf-8')
    entorno = {**os.environ, 'EDITAR_RAIZ_TRABAJO': str(trabajo.parent)}
    resultado = correr([sys.executable, str(REEL), 'musica', '--slug', trabajo.name, '--video', str(Path(video).resolve()),
                        '--tema', tema, '--lu-bajo-la-voz', f'{lu:g}', '--forzar'], entorno=entorno, tiempo=TIEMPO_MUSICA)
    salida = trabajo / f'{Path(video).stem}-musica.mp4'
    if resultado.returncode != 0 or not salida.exists():
        raise EdicionFallida(f'reel.py musica no pudo: {(resultado.stdout + resultado.stderr).strip()[-700:]}')
    return salida


# ------------------------------------------------------------- dopaminica

TIEMPO_NIVELAR = 10 * 60


def graficos_con_sonido(video, palabras, plan, trabajo, limite=None):
    """El clip con los graficos de la Dopaminica y sus efectos de sonido, nivelado: la ruta. Levanta EdicionFallida.

    Al reves que las tarjetas, del render de mg_reel se toma tambien el sonido:
    HyperFrames mezcla los efectos con el del clip y mueve el nivel, asi que
    `reel.py nivelar` lo verifica contra el clip (cuadros, formato y sincronia)
    y lo vuelve a nivelar, como `terminar` en editar-reel-full. Si algo falla
    no queda la composicion: reel.py musica no baja en pantallas completas que
    el clip no tiene.
    """
    trabajo = Path(trabajo)
    mg = trabajo / 'mg'
    mg.mkdir(parents=True, exist_ok=True)
    proyecto = mg / 'proyecto'
    meta = proyecto / 'meta.json'
    meta.unlink(missing_ok=True)
    plan = {**plan, 'limite': round(float(limite), 3)} if limite else dict(plan)
    ruta_plan = mg / 'plan.json'
    ruta_plan.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding='utf-8')
    try:
        armado = correr([sys.executable, str(MG_REEL), 'armar', str(video), str(palabras), str(ruta_plan),
                         str(proyecto)], tiempo=TIEMPO_TARJETAS)
        if armado.returncode != 0:
            raise EdicionFallida(f'mg_reel.py armar no pudo: {(armado.stderr or armado.stdout).strip()[-600:]}')
        render = mg / 'render-mg.mp4'
        hecho = correr([sys.executable, str(MG_REEL), 'render', str(proyecto), str(render), '--forzar'],
                       tiempo=TIEMPO_TARJETAS)
        if hecho.returncode != 0 or not render.exists():
            raise EdicionFallida(f'el render de los gráficos falló: {(hecho.stderr or hecho.stdout).strip()[-600:]}')
        entorno = {**os.environ, 'EDITAR_RAIZ_TRABAJO': str(trabajo.parent)}
        nivelado = correr([sys.executable, str(REEL), 'nivelar', '--slug', trabajo.name, '--video', str(render.resolve()),
                           '--referencia', str(Path(video).resolve()), '--forzar'], entorno=entorno, tiempo=TIEMPO_NIVELAR)
        salida = trabajo / f'{render.stem}-nivelado.mp4'
        if nivelado.returncode != 0 or not salida.exists():
            raise EdicionFallida(f'reel.py nivelar no pudo: {(nivelado.stdout + nivelado.stderr).strip()[-700:]}')
    except (EdicionFallida, subprocess.TimeoutExpired):
        meta.unlink(missing_ok=True)
        raise
    return salida


def para_la_musica(video, trabajo):
    """El clip con su sonido leido entero y guardado en PCM, en un .mkv, para reel.py musica. Levanta EdicionFallida.

    reel.py musica lee el sonido con `-ss 0` (musica.decodificar). En un
    archivo con la imagen de HyperFrames (el primer cuadro en dts 0, sin
    cuadros B), `-ss 0` se saltea el primer cuadro de AAC: la voz entra 1024
    muestras (21,3 ms) corrida a la mezcla y la verificacion la rechaza (medido
    el 2026-11-15 sobre el clip 1 de 2026-10-21-rea-trailer; en un clip de
    montar.py, con cuadros B, `-ss 0` lo lee entero). Leido sin `-ss`, el
    sonido arranca donde arranca la imagen. La imagen se copia.
    """
    salida = Path(trabajo) / f'{Path(video).stem}.mkv'
    hecho = correr(['ffmpeg', '-v', 'error', '-y', '-i', str(video), '-map', '0:v:0', '-map', '0:a:0', '-c:v', 'copy',
                    '-c:a', 'pcm_f32le', str(salida)])
    if hecho.returncode != 0 or not salida.exists():
        raise EdicionFallida(f'no se pudo preparar el sonido para la música: {hecho.stderr[-400:]}')
    return salida


def aplicar_dopaminica(video, palabras, plan, trabajo, limite, tema, lu, cola, avisar=None):
    """La Dopaminica sobre el clip montado: (archivo final, {'graficos', 'musica'}, avisos).

    El orden es el de editar-reel-full: el render de mg_reel con sonido, el
    sonido nivelado y despues la musica, que va sobre el clip terminado y baja
    en cada pantalla completa (`completas_de` de reel.py lee <trabajo>/mg/). Un
    paso que no sale deja el clip como estaba antes de ese paso, y lo dice: sin
    graficos el clip sigue con la musica, como la edicion liviana.
    """
    trabajo = Path(trabajo)
    trabajo.mkdir(parents=True, exist_ok=True)
    actual, hecho, avisos = Path(video), {'graficos': False, 'musica': False}, []
    if plan is not None:
        if avisar:
            avisar('dibujando los gráficos de la Dopamínica')
        try:
            actual = graficos_con_sonido(actual, palabras, plan, trabajo, limite)
            hecho['graficos'] = True
        except (EdicionFallida, subprocess.TimeoutExpired) as error:
            avisos.append(f'sin gráficos: {str(error)[:300]}')
    if tema:
        if avisar:
            avisar('mezclando la música')
        try:
            actual = aplicar_musica(para_la_musica(actual, trabajo) if hecho['graficos'] else actual, tema, lu, cola,
                                    trabajo)
            hecho['musica'] = True
        except (EdicionFallida, subprocess.TimeoutExpired) as error:
            avisos.append(f'sin musica: {str(error)[:300]}')
    return actual, hecho, avisos


def alto_de_marca(ruta, ancho):
    """Lo alto de la marca de agua en el clip, escalada a `ancho` (como el `scale=ancho:-2` de montar.py)."""
    from PIL import Image

    with Image.open(ruta) as imagen:
        w, h = imagen.size
    return int(round(h * ancho / w / 2)) * 2


# ---------------------------------------------------------- marca de agua

def leer_marca():
    """La marca de agua de brand/brand.json, con las claves de siempre: texto, icono, archivo, ancho y opacidad."""
    try:
        datos = studio_config.watermark()
    except studio_config.ConfigError as error:
        raise EdicionFallida(str(error)) from error
    return {'texto': datos.get('text'), 'icono': datos.get('icon'), 'archivo': datos.get('file'),
            'ancho': datos.get('width', MARCA_ANCHO), 'opacidad': datos.get('opacity', 0.9)}

def icono_de_marca(icono):
    """La imagen del icono de la marca de agua, o None para el boton de YouTube dibujado o sin icono.

    `watermark.icon` de brand/brand.json dice `youtube` (el boton dibujado, el de
    partida), `isotype` (el isotipo de la marca), `none` (solo el texto) o la ruta
    de una imagen con transparencia, relativa a la raiz o absoluta.
    """
    valor = str(icono or 'youtube').strip()
    if valor.lower() in ('youtube', 'none', ''):
        return None
    if valor.lower() == 'isotype':
        ruta = studio_config.brand_image('isotype')
        if ruta is None:
            raise EdicionFallida('watermark.icon dice "isotype", pero brand/brand.json no tiene isotipo (isotype)')
        return ruta
    ruta = studio_config.brand_path(valor)
    if ruta is None or not ruta.is_file():
        raise EdicionFallida(f'brand/brand.json: watermark.icon apunta a {ruta}, que no existe')
    if ruta.suffix.lower() == '.svg':
        raise EdicionFallida('watermark.icon tiene que ser una imagen PNG o WEBP con transparencia; un SVG no se puede '
                             'dibujar aca')
    return ruta


def dibujar_marca(texto, destino, icono='youtube'):
    """La marca de agua dibujada: el icono y el nombre del canal, en blanco con sombra suave.

    Con `icono` en `youtube` (el de partida) el icono es el boton de YouTube; con
    `none`, solo el texto; con una imagen (o `isotype`), esa imagen al alto del boton.
    """
    from PIL import Image, ImageDraw, ImageFilter, ImageFont

    escala = 3
    alto = 64 * escala
    fuente = ImageFont.truetype(str(TIPOGRAFIA), 40 * escala)
    ancho_texto = int(fuente.getlength(texto))
    imagen = icono_de_marca(icono)
    sin_icono = str(icono or 'youtube').strip().lower() == 'none'
    boton_w, boton_h = 64 * escala, 45 * escala
    pegar = None
    if imagen is not None:
        with Image.open(imagen) as original:
            pegar = original.convert('RGBA')
        boton_h = alto - 8 * escala
        boton_w = max(1, round(pegar.width * boton_h / pegar.height))
        pegar = pegar.resize((boton_w, boton_h), Image.LANCZOS)
    elif sin_icono:
        boton_w = 0
    espacio = 0 if sin_icono else 16 * escala
    margen = 12 * escala
    ancho = margen * 2 + boton_w + espacio + ancho_texto
    lienzo = Image.new('RGBA', (ancho, alto + margen * 2), (0, 0, 0, 0))
    sombra = Image.new('RGBA', lienzo.size, (0, 0, 0, 0))
    dibujo = ImageDraw.Draw(lienzo)
    trazo_sombra = ImageDraw.Draw(sombra)
    y0 = margen + (alto - boton_h) // 2
    caja = (margen, y0, margen + boton_w, y0 + boton_h)
    if pegar is not None:
        sombra_icono = Image.new('RGBA', pegar.size, (0, 0, 0, 140))
        sombra.paste(sombra_icono, (margen, y0), pegar)
        lienzo.paste(pegar, (margen, y0), pegar)
    elif not sin_icono:
        trazo_sombra.rounded_rectangle(caja, radius=12 * escala, fill=(0, 0, 0, 140))
        dibujo.rounded_rectangle(caja, radius=12 * escala, fill=(255, 0, 0, 255))
        cx, cy = margen + boton_w // 2, y0 + boton_h // 2
        lado = 17 * escala
        dibujo.polygon([(cx - lado * 0.45, cy - lado * 0.6), (cx - lado * 0.45, cy + lado * 0.6), (cx + lado * 0.65, cy)],
                       fill=(255, 255, 255, 255))
    xt = margen + boton_w + espacio
    yt = margen + (alto - fuente.size) // 2 - 4 * escala
    trazo_sombra.text((xt, yt), texto, font=fuente, fill=(0, 0, 0, 170))
    dibujo.text((xt, yt), texto, font=fuente, fill=(255, 255, 255, 255))
    sombra = sombra.filter(ImageFilter.GaussianBlur(4 * escala))
    final = Image.alpha_composite(sombra, lienzo)
    final = final.resize((final.width // escala, final.height // escala), Image.LANCZOS)
    final.save(destino)
    return destino


def marca_de_agua(carpeta):
    """(ruta del png, huella, ancho, opacidad) de la marca de agua. Levanta EdicionFallida.

    `watermark` de brand/brand.json dice `file` (una imagen con transparencia,
    relativa a la raiz o absoluta) o, sin archivo, `text` e `icon` para
    dibujarla. La dibujada queda en <carpeta>/.edicion/marca-agua.png.
    """
    datos = leer_marca()
    opacidad = float(datos.get('opacidad') or 0.9)
    ancho = int(datos.get('ancho') or MARCA_ANCHO)
    archivo = datos.get('archivo')
    if archivo:
        ruta = studio_config.brand_path(archivo)
        if not ruta.is_file():
            raise EdicionFallida(f'brand/brand.json: watermark.file apunta a {ruta}, que no existe')
    else:
        texto = str(datos.get('texto') or '').strip()
        if not texto:
            raise EdicionFallida('brand/brand.json no tiene marca de agua (watermark.text o watermark.file)')
        destino = Path(carpeta) / '.edicion'
        destino.mkdir(parents=True, exist_ok=True)
        ruta = destino / 'marca-agua.png'
        pedido = {'texto': texto, 'icono': datos.get('icono'), 'version': 1}
        imagen = icono_de_marca(datos.get('icono'))
        if imagen is not None:
            pedido['icono_archivo'] = hashlib.sha256(imagen.read_bytes()).hexdigest()[:16]
        if not studio_config.display_font_is_default():
            pedido['tipografia'] = _NOMBRE_TIPOGRAFIA
        firma = huella_de(pedido)
        firma_ruta = destino / 'marca-agua.json'
        previa = None
        if firma_ruta.exists():
            try:
                previa = json.loads(firma_ruta.read_text(encoding='utf-8')).get('firma')
            except (OSError, ValueError):
                previa = None
        if previa != firma or not ruta.exists():
            dibujar_marca(texto, ruta, datos.get('icono'))
            firma_ruta.write_text(json.dumps({'firma': firma, 'texto': texto}), encoding='utf-8')
    contenido = hashlib.sha256(ruta.read_bytes()).hexdigest()[:16]
    return ruta, contenido, ancho, max(0.2, min(1.0, opacidad))


def posicion_de_marca(panel_alto, ancho_marca):
    """(x, y) de la marca: arriba a la derecha de la camara."""
    return 1080 - ancho_marca - MARGEN_MARCA, panel_alto + MARGEN_MARCA
