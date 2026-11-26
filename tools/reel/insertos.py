#!/usr/bin/env python3
"""
Video inserts baked into a reel's framed clip: a stretch of another recording shown as a card
over the reel, for the recipe of a body (issue #98).

mg_reel.py has no overlay for an external video, so lote 1 and lote 2 each baked their own with a
hand-written insertos.py, before the graphics were built. This is lote 2's, the one
approved on 12/11/2026, driven by the recipe instead of written per batch: each insert is a crop
of its recording, scaled to its box on the 1080x1920 frame, with rounded corners and a short fade
in, sped up when its stretch is longer than its window, and optionally with the live video blurred
and darkened behind it. Lote 1's «move the video up» effect is not ported: it was rejected on
11/11 («sin franja negra y sin desenfocar la cara»). Every window comes already resolved from the
recipe's anchors (receta.resolver_insertos), so this module only composes.

It keeps baking with ffmpeg, as both batches did: one encode over the framed clip, with the
clip's sound copied and its frame count checked.
"""

import shutil
import subprocess
from pathlib import Path

FPS = 30


class ErrorDeInserto(RuntimeError):
    """An insert that could not be baked, with the reason for the person."""


def _ffmpeg(comando, que):
    resultado = subprocess.run(comando, capture_output=True, text=True, encoding='utf-8', errors='replace')
    if resultado.returncode != 0:
        raise ErrorDeInserto(f'ffmpeg no pudo {que}:\n{resultado.stderr[-2500:]}')
    return resultado


def cuadros_de(ruta):
    resultado = _ffmpeg(['ffprobe', '-v', 'error', '-count_packets', '-select_streams', 'v:0', '-show_entries',
                         'stream=nb_read_packets', '-of', 'csv=p=0', str(ruta)], f'contar los cuadros de {Path(ruta).name}')
    return int(resultado.stdout.strip())


def mascara(carpeta, ancho, alto, radio):
    """The rounded-corner mask of a card, as a gray PNG, made once per size."""
    ruta = Path(carpeta) / f'mascara-{ancho}x{alto}-r{radio}.png'
    if not ruta.exists():
        expresion = (f"if(gt(abs(X-{ancho}/2),{ancho}/2-{radio})*gt(abs(Y-{alto}/2),{alto}/2-{radio}),"
                     f"if(lte(hypot(abs(X-{ancho}/2)-({ancho}/2-{radio}),abs(Y-{alto}/2)-({alto}/2-{radio})),{radio}),255,0),255)")
        _ffmpeg(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', f'color=black:s={ancho}x{alto}:d=1',
                 '-vf', f"format=gray,geq=lum='{expresion}'", '-frames:v', '1', str(ruta)], 'dibujar la máscara de un inserto')
    return ruta


class Grafo:
    """The ffmpeg graph: a chain of overlays over the framed clip (input 0)."""

    def __init__(self, base, carpeta):
        self.carpeta = Path(carpeta)
        self.entradas = ['-i', str(base)]
        self.n = 1
        self.filtros = []
        self.ultimo = '0:v'
        self.k = 0
        self.fuentes = {}
        self.mascaras = {}

    def entrada(self, ruta):
        ruta = str(ruta)
        if ruta not in self.fuentes:
            self.entradas += ['-i', ruta]
            self.fuentes[ruta] = self.n
            self.n += 1
        return self.fuentes[ruta]

    def entrada_mascara(self, ancho, alto, radio):
        clave = (ancho, alto, radio)
        if clave not in self.mascaras:
            ruta = mascara(self.carpeta, ancho, alto, radio)
            self.entradas += ['-loop', '1', '-framerate', str(FPS), '-t', '600', '-i', str(ruta)]
            self.mascaras[clave] = self.n
            self.n += 1
        return self.mascaras[clave]

    def desenfocar(self, ventanas):
        """The live video blurred and darkened behind the cards, inside their windows."""
        self.filtros.append(f'[{self.ultimo}]split=2[b0][b1]')
        self.filtros.append('[b1]boxblur=luma_radius=22:luma_power=2,eq=brightness=-0.20:saturation=0.85[borroso]')
        condicion = '+'.join(f'between(t,{a:.3f},{b:.3f})' for a, b in ventanas) or '0'
        self.filtros.append(f"[b0][borroso]overlay=0:0:enable='{condicion}'[f0]")
        self.ultimo = 'f0'

    def tarjeta(self, ruta, a, b, t0, t1, caja, recorte, radio):
        """One card: seconds a..b of `ruta`, cropped and scaled to `caja`, shown from t0 to t1, sped up
        to fit when the stretch is longer than the window. Returns the speed it took."""
        x, y, ancho, alto = (int(v) for v in caja)
        rw, rh, rx, ry = (int(v) for v in recorte)
        i = self.entrada(ruta)
        m = self.entrada_mascara(ancho, alto, int(radio))
        velocidad = max(1.0, (b - a) / max(0.1, t1 - t0))
        self.k += 1
        k = self.k
        tiempo = f'(PTS-STARTPTS)/{velocidad:.4f}+{t0:.3f}/TB'
        self.filtros.append(f'[{i}:v]trim={a:.3f}:{b:.3f},crop={rw}:{rh}:{rx}:{ry},scale={ancho}:{alto}:flags=lanczos,'
                            f'setpts={tiempo},fps={FPS},format=yuva420p[c{k}]')
        self.filtros.append(f'[{m}:v]format=gray[m{k}]')
        self.filtros.append(f'[c{k}][m{k}]alphamerge,fade=t=in:st={t0:.3f}:d=0.15:alpha=1[a{k}]')
        self.filtros.append(f"[{self.ultimo}][a{k}]overlay={x}:{y}:enable='between(t,{t0:.3f},{t1:.3f})'[v{k}]")
        self.ultimo = f'v{k}'
        return velocidad

    def correr(self, salida, cuadros):
        comando = (['ffmpeg', '-v', 'error', '-y'] + self.entradas
                   + ['-filter_complex', ';'.join(self.filtros), '-map', f'[{self.ultimo}]', '-map', '0:a',
                      '-c:v', 'libx264', '-preset', 'fast', '-crf', '14', '-pix_fmt', 'yuv420p', '-r', str(FPS),
                      '-frames:v', str(cuadros), '-color_range', 'tv', '-colorspace', 'bt709', '-color_primaries', 'bt709',
                      '-color_trc', 'bt709', '-c:a', 'copy', '-movflags', '+faststart', str(salida)])
        _ffmpeg(comando, 'componer los insertos sobre el clip')


def hornear(limpio, salida, insertos, carpeta):
    """The framed clip `limpio` with the resolved inserts baked in, written to `salida`.

    Each insert carries the recipe's fields and its window on this variant's cut (t0, t1). Without
    inserts the clip is copied as it is. Returns one line per insert, for the person."""
    limpio, salida, carpeta = Path(limpio), Path(salida), Path(carpeta)
    if not insertos:
        shutil.copyfile(limpio, salida)
        return []
    carpeta.mkdir(parents=True, exist_ok=True)
    grafo = Grafo(limpio, carpeta)
    ventanas = [(ins['t0'], ins['t1']) for ins in insertos if ins.get('desenfocar')]
    if ventanas:
        grafo.desenfocar(ventanas)
    lineas = []
    for ins in insertos:
        archivo = Path(ins['archivo'])
        if not archivo.is_file():
            raise ErrorDeInserto(f'No existe la grabación del inserto «{ins["nombre"]}»: {archivo}')
        a, b = (float(x) for x in ins['tramo'])
        velocidad = grafo.tarjeta(archivo, a, b, float(ins['t0']), float(ins['t1']), ins['caja'], ins['recorte'],
                                  ins.get('radio', 28))
        lineas.append(f'  inserto «{ins["nombre"]}»: {a:.1f}-{b:.1f} s de {archivo.name}, de {ins["t0"]:.2f} a '
                      f'{ins["t1"]:.2f} s, a {velocidad:.2f}x')
    temporal = carpeta / 'con-insertos.mp4'
    cuadros = cuadros_de(limpio)
    grafo.correr(temporal, cuadros)
    hechos = cuadros_de(temporal)
    if hechos != cuadros:
        raise ErrorDeInserto(f'La composición con los insertos tiene {hechos} cuadros y el clip {cuadros}.')
    shutil.copyfile(temporal, salida)
    return lineas
