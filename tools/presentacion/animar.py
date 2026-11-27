#!/usr/bin/env python3
"""
Builds the HyperFrames project that animates a presentation, from a plan.json.

This is the previous path of the presentation, which editar-yt-mid replaced
(editar-yt-mid animates with animar/animar_video.py, and speeds a presentation
up with `animar_video.py acelerar`). No capability runs `preparar` any more;
the module stays because animar_video.py uses its HyperFrames calls and frame
counts.

The cut comes from editar.py (analyze, build, render --verify --mezzanine).
`preparar` turns it into the body of the composition: sped up once by
VELOCIDAD_INTRO (editar/config.py, 1.1x), with the noise cleaned, leveled with
pegar.py's two-pass loudnorm and scaled to 2560x1440, in one encode. Then the
plan's anchors (each overlay is placed by a word, never by a raw second) are
resolved on that sped-up timeline and the project is written: index.html,
hyperframes.json, package.json (HyperFrames pinned) and meta.json.

    preparar   the body: speed, noise cleaning, leveling, 2K, one encode (cuerpo.mp4)
    palabras   the heard words with their time in the prepared body
    catalogo   the overlay types and their fields
    validar    checks the plan and prints the resolved times; writes nothing
    armar      validates and writes the composition (default folder: hf/)
    fotograma  a still of the cut, to see which side of the frame is free
    lint       npx hyperframes lint, on the project
    snapshot   contact sheet at the plan's moments, without rendering
    render     the final render, to the work folder, with its log in a file
    progreso   how far the render is and how long it has really been running

Every HyperFrames call goes through here so the known traps are code, not
memory: no spaces in any argument (the npx.cmd shim on Windows breaks them),
the log goes to a file, telemetry is off, and `hyperframes skills` is never
run (it writes into the global ~/.claude).

Usage:
    python tools/presentacion/animar.py preparar --slug <slug>
    python tools/presentacion/animar.py validar --slug <slug>
    python tools/presentacion/animar.py armar --slug <slug>
    python tools/presentacion/animar.py snapshot --slug <slug>
"""

import argparse
import hashlib
import json
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, 'reconfigure'):
        _stream.reconfigure(encoding='utf-8')

sys.path.insert(0, str(Path(__file__).resolve().parent))

import catalogo  # noqa: E402
import config  # noqa: E402
import medir  # noqa: E402
import tiempos  # noqa: E402

GENERATOR = 'animar.py'
HYPERFRAMES_JSON = {
    '$schema': 'https://hyperframes.heygen.com/schema/hyperframes.json',
    'registry': 'https://raw.githubusercontent.com/heygen-com/hyperframes/main/registry',
    'paths': {'blocks': 'compositions', 'components': 'compositions/components', 'assets': 'assets'},
    'media': {'autoProxy': True},
}
FOLDER_NAME = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_-]*$')


class Stop(RuntimeError):
    """A problem that ends the command with a message for the person."""


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------

def work(slug):
    if ' ' in slug:
        raise Stop('El slug no puede tener espacios: termina en rutas que HyperFrames recibe por cmd.')
    return config.work_folder(slug)


def project_folder(folder, name):
    if not FOLDER_NAME.match(name):
        raise Stop(f'--salida es un nombre de carpeta simple (sin barras ni espacios), no "{name}".')
    return folder / name


def cut_video(folder, slug):
    path = folder / f'{slug}.mp4'
    if not path.exists():
        raise Stop(
            f'Falta {path}, el corte renderizado. Correr antes:\n'
            f'    python tools/editar/editar.py render --slug {slug} --verify --mezzanine'
        )
    return path


def fps_text(info):
    return f'{info["fps_num"]}' if info['fps_den'] == 1 else f'{info["fps_num"]}/{info["fps_den"]}'


def hf_frame_count(duration, fps):
    """HyperFrames' durationToFrameCount (v0.8.140): nearest frame within 1e-3, else ceil."""
    raw = duration * fps
    nearest = round(raw)
    return nearest if abs(raw - nearest) <= 1e-3 else int(-(-raw // 1))


def composition_duration(frames, fps):
    """data-duration that makes HyperFrames render exactly `frames` frames.

    A duration of N/fps written with a few decimals can land a hair above N
    and be rounded up to N+1 frames; (N - 0.4)/fps is never near a boundary
    and is rounded up to N. It is the value the approved composition of
    2026-10-07 used (95.91 for 5755 frames at 60 fps).
    """
    duration = round((frames - 0.4) / fps, 4)
    if hf_frame_count(duration, fps) != frames:
        raise Stop(f'No pude calcular una duración que dé {frames} fotogramas a {fps} fps.')
    return duration


def load_timeline(folder, prepared=None):
    """The cut timeline, or the prepared body's (sped up) when `prepared` is given."""
    try:
        if prepared is None:
            return tiempos.Timeline(folder, config.load_editor())
        timeline = tiempos.Timeline(folder, config.load_editor(),
                                    speed=prepared['velocidad'], frames=prepared['fotogramas'])
    except tiempos.PlanError as problem:
        raise Stop(str(problem)) from problem
    if timeline.cut_frames != prepared['corte']['fotogramas']:
        raise Stop(
            f'cortes.json da {timeline.cut_frames} fotogramas y el cuerpo se preparó desde un corte de '
            f'{prepared["corte"]["fotogramas"]}. Volver a correr preparar.'
        )
    return timeline


def guard_project(project):
    """Refuses a project folder that animar.py did not create (a hand-made composition)."""
    index = project / 'index.html'
    if index.exists() and (read_meta(project) or {}).get('presentacion', {}).get('generador') != GENERATOR:
        raise Stop(
            f'{index} no lo armó animar.py (puede ser una composición hecha o retocada a mano). '
            'No se toca: usar --salida con otra carpeta.'
        )
    body = project / 'cuerpo.mp4'
    if body.exists() and not (project / 'cuerpo.json').exists():
        raise Stop(f'{body} no lo preparó animar.py. No se toca: usar --salida con otra carpeta.')


def load_prepared(folder, project, slug):
    """cuerpo.json of a prepared body, checked against the cut and the file on disk."""
    path = project / 'cuerpo.json'
    if not path.exists():
        raise Stop(
            f'Falta {path}: el cuerpo no está preparado. Correr antes:\n'
            f'    python tools/presentacion/animar.py preparar --slug {slug} '
            f'--salida {project.name}'
        )
    prepared = json.loads(path.read_text(encoding='utf-8'))
    cut = cut_video(folder, slug)
    stat = cut.stat()
    if (stat.st_size, int(stat.st_mtime)) != (prepared['corte']['tamano'], prepared['corte']['mtime']):
        raise Stop(f'{cut} cambió desde que se preparó el cuerpo. Volver a correr preparar.')
    body = project / 'cuerpo.mp4'
    if not body.exists() or body.stat().st_size != prepared['tamano']:
        raise Stop(f'{body} no es el que dejó preparar. Volver a correr preparar.')
    if abs(config.speed() - prepared['velocidad']) > 1e-9:
        print(f'Aviso: el cuerpo está a {prepared["velocidad"]}x y VELOCIDAD_INTRO dice {config.speed()}x. '
              'Para usar la velocidad actual, volver a correr preparar.', file=sys.stderr)
    return prepared


def load_plan(path):
    if not path.exists():
        raise Stop(f'Falta {path}. El plan se escribe a mano para cada video; sus tipos y campos los imprime '
                   '`animar.py catalogo`. Es el camino anterior de la presentación: hoy la edita editar-yt-mid.')
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except json.JSONDecodeError as error:
        raise Stop(f'{path} no es JSON válido: {error}') from error


def build(folder, plan_path, prepared):
    timeline = load_timeline(folder, prepared)
    brand = catalogo.Brand(config.BRAND_ASSETS)
    duration = composition_duration(timeline.frames, timeline.fps)
    plan = load_plan(plan_path)
    stage = (prepared['ancho'], prepared['alto'])
    try:
        doc, summary, warnings = catalogo.build_plan(plan, timeline, brand, duration, stage)
    except catalogo.PlanInvalid as invalid:
        lines = '\n'.join(f'  - {problem}' for problem in invalid.problems)
        raise Stop(f'El plan tiene {len(invalid.problems)} problema(s). No se escribió nada.\n{lines}') from invalid
    return timeline, plan, doc, summary, warnings, duration


def print_summary(summary, warnings):
    for item in summary:
        entries = ', '.join(f'{label} {t:.2f}' for label, t in item['entradas'])
        print(f'  {item["id"]:<16} {item["tipo"]:<12} {item["inicio"]:6.2f} a {item["fin"]:6.2f} s'
              f'  captura {item["captura"]:6.2f}  |  {entries}')
    for warning in warnings:
        print(f'Aviso: {warning}')


def run_hyperframes(project, arguments, log=None):
    """npx hyperframes@<pinned> <arguments>, run from inside the project.

    The project is the working directory and every path passed is relative, so
    no argument carries spaces even if the repository path does.
    """
    command = [config.npx_path(), '--yes', f'hyperframes@{config.HYPERFRAMES_VERSION}', *arguments]
    for argument in arguments:
        if ' ' in str(argument):
            raise Stop(f'El argumento "{argument}" tiene espacios: en Windows se rompe al pasar por cmd.')
    if log is None:
        return subprocess.run(command, cwd=project, env=config.hyperframes_env(),
                              capture_output=True, text=True, encoding='utf-8', errors='replace')
    with open(log, 'a', encoding='utf-8') as handle:
        return subprocess.run(command, cwd=project, env=config.hyperframes_env(),
                              stdout=handle, stderr=subprocess.STDOUT)


def read_meta(project):
    path = project / 'meta.json'
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except json.JSONDecodeError:
        return None


def require_project(project):
    meta = read_meta(project)
    if not (project / 'index.html').exists():
        raise Stop(f'No hay composición en {project}. Correr antes animar.py armar.')
    return meta or {}


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------

def run_ffmpeg(command, cwd=None, what='ffmpeg'):
    result = subprocess.run(command, cwd=cwd, capture_output=True, text=True, encoding='utf-8', errors='replace')
    if result.returncode != 0:
        raise Stop(f'{what} falló:\n{(result.stderr or "")[-1500:]}')
    return result


def cmd_preparar(args):
    """The body of the composition, in one lossy encode.

    1. The cut's audio goes through the noise cleaner and the speed-up into a
       lossless WAV. It is the exact chain that will be heard, so the
       loudness is measured on it (pegar.medir_loudnorm).
    2. One encode: the cut's video sped up with setpts, at the cut's fps,
       scaled to 2560x1440 with lanczos if it is another size, and the WAV
       with pegar.py's second loudnorm pass (linear), with the platform's encoder
       at the editor's mezzanine quality because HyperFrames and ensamblar.py
       encode again after this.

    The WAV is an intermediate, not a second lossy step, and it stays in the
    project for comparisons. Never a speed-up on top of another: the cut has
    to be exactly the frames of cortes.json, which is what editar.py render
    leaves and a sped-up file is not.
    """
    config.require_ffmpeg()
    folder = work(args.slug)
    project = project_folder(folder, args.salida)
    guard_project(project)
    source = cut_video(folder, args.slug)
    engine = config.load_editor().config
    joiner = config.load_joiner()
    timeline = load_timeline(folder)
    info = medir.video_info(source)
    if info['frames'] != timeline.cut_frames:
        raise Stop(
            f'{source} tiene {info["frames"]} fotogramas y cortes.json da {timeline.cut_frames}. '
            'No es el corte de editar.py render (o ya viene acelerado, y nunca va una aceleración '
            'arriba de otra). Volver a correr editar.py render --verify --mezzanine.'
        )
    if args.ruido in config.PENDING_NOISE_CLEANERS:
        raise Stop(config.PENDING_NOISE_CLEANERS[args.ruido])
    cleaner = config.NOISE_CLEANERS[args.ruido]
    model = config.MODELS_DIR / cleaner['model']
    if not model.exists():
        raise Stop(f'Falta el modelo de limpieza {model} (ver tools/editar/modelos/LEEME.md).')
    speed = config.speed()
    if not 1.0 <= speed <= 2.0:
        raise Stop(f'VELOCIDAD_INTRO vale {speed}: se espera entre 1 y 2.')
    width, height = config.OUTPUT_WIDTH, config.OUTPUT_HEIGHT
    if info['width'] * height != info['height'] * width:
        raise Stop(f'El corte es {info["width"]}x{info["height"]}; se espera 16:9 para llevarlo a {width}x{height}.')
    scale = '' if (info['width'], info['height']) == (width, height) else f'scale={width}:{height}:flags=lanczos,'
    fps = fps_text(info)
    project.mkdir(exist_ok=True)

    wav = project / 'audio-limpio.wav'
    # The model goes by a relative name with the models folder as the working
    # directory: a Windows path inside a filter argument needs its colon
    # escaped, and an escaping mistake there fails late and silently.
    chain = cleaner['chain'].format(model=cleaner['model'])
    print(f'Limpiando el audio ({args.ruido}) y acelerando a {speed}x...', flush=True)
    run_ffmpeg([engine.FFMPEG, '-y', '-hide_banner', '-v', 'error', '-i', str(source.resolve()), '-vn',
                '-af', f'aresample=48000,{chain},atempo={speed}', '-c:a', 'pcm_s24le', str(wav.resolve())],
               cwd=config.MODELS_DIR, what='La limpieza del audio')

    target = engine.LUFS_OBJETIVO
    before = medir.loudness(source)
    measured = joiner.medir_loudnorm(wav, target)
    if measured is None:
        raise Stop('El audio limpio no tiene nivel medible: revisar la grabación.')
    linear = joiner.lineal_posible(target, measured)
    if not linear:
        print(f'Aviso: con el pico medido, llegar a {target:.0f} LUFS pasaría de {engine.TRUE_PEAK_MAXIMO} dBTP: '
              'loudnorm va a nivelar en modo dinámico, no con una sola ganancia.', file=sys.stderr)
    loudnorm = joiner.filtro_loudnorm(target, measured)

    encoder = engine.encoder_de_video(gpu=True)
    quality = engine.CALIDAD_MEZZANINE
    body = project / 'cuerpo.mp4'
    partial = project / 'cuerpo.parcial.mp4'
    graph = (
        f'[0:v]setpts=PTS/{speed},fps={fps},{scale}setsar=1[v];'
        # N/SR/TB and not PTS-STARTPTS: see pegar.armar_filtro, a dynamic
        # loudnorm leaves a timestamp jump that only renumbering removes.
        f'[1:a]{loudnorm},aresample=48000,asetpts=N/SR/TB[a]'
    )
    print(f'Encodeando el cuerpo a {width}x{height} con {encoder} (calidad {quality}, mezzanine)...', flush=True)
    started = time.time()
    run_ffmpeg([engine.FFMPEG, '-y', '-hide_banner', '-v', 'error', '-i', str(source), '-i', str(wav),
                '-filter_complex', graph, '-map', '[v]', '-map', '[a]',
                *joiner.argumentos_de_video(encoder, quality), '-pix_fmt', 'yuv420p',
                '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-color_range', 'tv',
                '-r', fps, '-c:a', 'aac', '-b:a', engine.BITRATE_AUDIO, '-ar', '48000', '-ac', '2',
                '-movflags', '+faststart', str(partial)], what='El encode del cuerpo')
    partial.replace(body)
    encode_seconds = time.time() - started

    checks, numbers = medir.presentation_checks(body, timeline.cut_frames, speed, f'{info["fps_num"]}/{info["fps_den"]}')
    for passed, line in checks:
        print(f'  {"ok   " if passed else "FALLA"} {line}')
    if not all(passed for passed, _line in checks):
        raise Stop('El cuerpo preparado no pasó la verificación: no se arma la composición sobre él.')
    stat = source.stat()
    prepared = {
        'generador': GENERATOR,
        'creado': datetime.now(timezone.utc).isoformat(timespec='seconds'),
        'corte': {'ruta': str(source), 'tamano': stat.st_size, 'mtime': int(stat.st_mtime),
                  'fotogramas': timeline.cut_frames},
        'velocidad': speed,
        'ruido': args.ruido,
        'cadena': chain,
        'sonoridad_corte': before,
        'loudnorm': {'objetivo': target, 'medido': measured, 'lineal': linear},
        'encoder': encoder,
        'calidad': quality,
        'fps': fps,
        'ancho': width,
        'alto': height,
        'fotogramas': numbers['frames'],
        'duracion_video': numbers['video_s'],
        'duracion_audio': numbers.get('audio_s'),
        'sonoridad': numbers.get('loudness'),
        'tamano': body.stat().st_size,
        'segundos_de_encode': round(encode_seconds, 1),
    }
    (project / 'cuerpo.json').write_text(json.dumps(prepared, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    level = numbers.get('loudness') or {}
    print(f'Cuerpo preparado: {body} ({numbers["frames"]} fotogramas, {width}x{height}, {speed}x).')
    if before:
        print(f'Sonoridad: el corte {before["I"]:.1f} LUFS / {before["TP"]:.1f} dBTP; '
              f'el cuerpo {level.get("I", float("nan")):.1f} LUFS / {level.get("TP", float("nan")):.1f} dBTP.')
    if (project / 'index.html').exists():
        print('El proyecto ya tenía una composición: volver a correr armar, porque el cuerpo cambió.')


def cmd_palabras(args):
    folder = work(args.slug)
    project = project_folder(folder, args.salida)
    prepared = load_prepared(folder, project, args.slug)
    timeline = load_timeline(folder, prepared)
    destination = project / 'palabras.json'
    destination.write_text(json.dumps(timeline.as_dict(), ensure_ascii=False), encoding='utf-8')
    print(timeline.readable())
    print(f'\n{len(timeline.words)} palabras que se escuchan, de {len(timeline.all_words)} transcriptas. '
          f'Tiempos en el cuerpo a {timeline.speed}x: {timeline.duration:.3f} s ({timeline.frames} fotogramas).')
    print(f'Escrito {destination}')


def cmd_catalogo(_args):
    print(catalogo.describe())


def cmd_validar(args):
    folder = work(args.slug)
    project = project_folder(folder, args.salida)
    prepared = load_prepared(folder, project, args.slug)
    plan_path = Path(args.plan) if args.plan else folder / 'plan.json'
    timeline, _plan, _doc, summary, warnings, _duration = build(folder, plan_path, prepared)
    print(f'Plan válido: {len(summary)} overlays sobre {timeline.duration:.2f} s de video a {timeline.speed}x.')
    print_summary(summary, warnings)


def cmd_armar(args):
    config.require_ffmpeg()
    folder = work(args.slug)
    project = project_folder(folder, args.salida)
    guard_project(project)
    prepared = load_prepared(folder, project, args.slug)
    info = medir.video_info(project / 'cuerpo.mp4')
    if info['frames'] != prepared['fotogramas']:
        raise Stop(f'cuerpo.mp4 tiene {info["frames"]} fotogramas y cuerpo.json dice {prepared["fotogramas"]}. '
                   'Volver a correr preparar.')
    plan_path = Path(args.plan) if args.plan else folder / 'plan.json'
    timeline, plan, doc, summary, warnings, duration = build(folder, plan_path, prepared)

    index = project / 'index.html'
    if index.exists():
        own = (read_meta(project) or {}).get('presentacion') or {}
        if own.get('sha256') != sha256(index) and not args.forzar:
            raise Stop(
                f'{index} cambió desde que se armó, así que tiene retoques a mano. '
                'No se pisa: usar --salida con otra carpeta, o --forzar si los retoques se pueden perder.'
            )

    index.write_text(doc, encoding='utf-8')
    (project / 'hyperframes.json').write_text(json.dumps(HYPERFRAMES_JSON, indent=2) + '\n', encoding='utf-8')
    version = config.HYPERFRAMES_VERSION
    package = {
        'name': args.slug,
        'private': True,
        'type': 'module',
        'scripts': {
            'dev': f'npx --yes hyperframes@{version} preview',
            'check': f'npx --yes hyperframes@{version} check',
            'render': f'npx --yes hyperframes@{version} render',
        },
    }
    (project / 'package.json').write_text(json.dumps(package, indent=2) + '\n', encoding='utf-8')
    meta = {
        'id': args.slug,
        'name': plan.get('titulo') or args.slug,
        'createdAt': datetime.now(timezone.utc).isoformat(timespec='seconds'),
        'presentacion': {
            'generador': GENERATOR,
            'sha256': sha256(index),
            'plan': str(plan_path),
            'hyperframes': version,
            'fps': prepared['fps'],
            'ancho': prepared['ancho'],
            'alto': prepared['alto'],
            'velocidad': prepared['velocidad'],
            'fotogramas': timeline.frames,
            'fotogramas_del_corte': timeline.cut_frames,
            'duracion': duration,
            'capturas': [item['captura'] for item in summary],
            'overlays': summary,
        },
    }
    (project / 'meta.json').write_text(json.dumps(meta, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

    print(f'Armado {project} ({len(summary)} overlays, {timeline.frames} fotogramas a {prepared["fps"]} fps, '
          f'{prepared["ancho"]}x{prepared["alto"]}, cuerpo a {prepared["velocidad"]}x).')
    print_summary(summary, warnings)
    print('\nSiguiente:')
    print(f'    python tools/presentacion/animar.py lint --slug {args.slug} --salida {args.salida}')
    print(f'    python tools/presentacion/animar.py snapshot --slug {args.slug} --salida {args.salida}')


def cmd_fotograma(args):
    config.require_ffmpeg()
    folder = work(args.slug)
    source = cut_video(folder, args.slug)
    for second in args.en:
        destination = folder / f'fotograma-{catalogo.fmt(second)}.jpg'
        run_ffmpeg(['ffmpeg', '-v', 'error', '-y', '-ss', str(second), '-i', str(source),
                    '-frames:v', '1', '-vf', 'scale=960:-2', '-q:v', '3', str(destination)],
                   what=f'El fotograma en {second} s')
        print(destination)


def cmd_lint(args):
    folder = work(args.slug)
    project = project_folder(folder, args.salida)
    require_project(project)
    result = run_hyperframes(project, ['lint', '.'])
    output = (result.stdout or '') + (result.stderr or '')
    match = re.search(r'(\d+) error\(s\), (\d+) warning\(s\)', output)
    if not match:
        print(output[-3000:])
        raise Stop('No encontré el resumen de lint en la salida de HyperFrames.')
    errors, warnings = int(match.group(1)), int(match.group(2))
    codes = sorted(set(re.findall(r'[⚠✖] (?:\[[^\]]*\] )?([a-z_]+)', output)))
    print(f'lint: {errors} error(es), {warnings} aviso(s). Códigos: {", ".join(codes) or "ninguno"}.')
    if errors:
        print(output[-4000:])
        raise Stop('lint tiene que dar 0 errores antes de seguir.')
    studio_only = {'nested_structure_needs_subcomposition', 'timeline_track_too_dense', 'duplicate_media_discovery_risk'}
    others = [code for code in codes if code not in studio_only]
    if others:
        print(f'Revisar estos avisos: {", ".join(others)}. Los de estructura y densidad son del Studio y no afectan el render.')


def cmd_snapshot(args):
    folder = work(args.slug)
    project = project_folder(folder, args.salida)
    meta = require_project(project)
    if args.at:
        moments = [float(x) for x in args.at.split(',') if x.strip()]
    else:
        moments = (meta.get('presentacion') or {}).get('capturas') or []
    if not moments:
        raise Stop('No hay momentos para capturar: pasar --at o armar el proyecto con animar.py.')
    if not FOLDER_NAME.match(args.capturas):
        raise Stop('--capturas es un nombre de carpeta simple.')
    at = ','.join(catalogo.fmt(t) for t in moments)
    result = run_hyperframes(project, ['snapshot', '.', '--at', at, '--no-end', '--describe', 'false',
                                       '--timeout', '15000', '-o', args.capturas])
    # Up to nine frames come in contact-sheet.jpg; more are split into
    # contact-sheet-1.jpg, contact-sheet-2.jpg, ...
    sheets = sorted((project / args.capturas).glob('contact-sheet*.jpg'))
    if result.returncode != 0 or not sheets:
        print(((result.stdout or '') + (result.stderr or ''))[-3000:])
        raise Stop('El snapshot falló.')
    for sheet in sheets:
        print(f'Hoja de contacto: {sheet}')
    print(f'Momentos: {at}')
    print('Mirarla con Read antes de seguir: que nada se pise, se corte o quede vacío.')


def encodes_with_nvenc():
    """Whether HyperFrames renders with --gpu: only where the editing engine's real test finds NVENC.

    HyperFrames' GPU encoding was measured with NVENC only; on a Mac it encodes
    on the CPU, which is slower and gives the same picture.
    """
    try:
        return config.load_editor().config.encoder_de_video(gpu=True) == 'h264_nvenc'
    except (RuntimeError, OSError, subprocess.SubprocessError):
        return False


def render_paths(folder, slug, project):
    """The render and its log, named after the project so one never replaces another's."""
    return folder / f'{slug}-{project.name}.mp4', folder / f'render-{project.name}.log'


def cmd_render(args):
    folder = work(args.slug)
    project = project_folder(folder, args.salida)
    meta = require_project(project)
    own = meta.get('presentacion') or {}
    fps = own.get('fps')
    if not fps or not own.get('ancho'):
        raise Stop('meta.json no dice el fps o el tamaño: volver a correr animar.py armar.')
    output, log = render_paths(folder, args.slug, project)
    if output.exists() and not args.forzar:
        raise Stop(f'{output} ya existe. --forzar lo reemplaza (es un render propio, no un original).')
    quality = config.load_editor().config.CALIDAD_NVENC
    gpu = encodes_with_nvenc()
    started = datetime.now()
    with open(log, 'w', encoding='utf-8') as handle:
        handle.write(f'# inicio {started.isoformat(timespec="seconds")}\n')
        handle.write(f'# fotogramas esperados {own.get("fotogramas")}\n')
    print(f'Renderizando a {output} ({own["ancho"]}x{own["alto"]}, {fps} fps, '
          f'{"NVENC con CQ" if gpu else "por CPU con CRF"} {quality}, 4 workers).')
    print(f'Log: {log}. El avance se lee con: animar.py progreso --slug {args.slug} --salida {args.salida}')
    sys.stdout.flush()
    # --gpu encodes with NVENC; with it, --crf is the -cq that HyperFrames
    # passes to h264_nvenc (v0.8.140: effectiveQuality = crf ?? preset). The
    # number is the editor's NVENC delivery quality: measured at 2K60 it gives
    # 52 dB of PSNR, room for the encode ensamblar.py does afterwards. Without
    # NVENC (a Mac, a machine without an NVIDIA card) HyperFrames encodes on
    # the CPU with the same number as its CRF.
    result = run_hyperframes(project, ['render', '.', '-q', 'high', *(['--gpu'] if gpu else []), '--crf', str(quality),
                                       '-f', str(fps), '-w', '4', '-o', f'../{output.name}'], log=log)
    elapsed = datetime.now() - started
    with open(log, 'a', encoding='utf-8') as handle:
        handle.write(f'\n# fin {datetime.now().isoformat(timespec="seconds")} codigo {result.returncode}\n')
    minutes, seconds = divmod(int(elapsed.total_seconds()), 60)
    if result.returncode != 0 or not output.exists():
        raise Stop(f'El render falló (código {result.returncode}) después de {minutes} min {seconds} s. Ver {log}.')
    print(f'Render terminado en {minutes} min {seconds} s: {output}')
    print(f'Siguiente: python tools/presentacion/entregar.py --slug {args.slug} '
          f'--salida {args.salida} --tema "<tema>"')


def cmd_progreso(args):
    folder = work(args.slug)
    project = project_folder(folder, args.salida)
    _output, log = render_paths(folder, args.slug, project)
    if not log.exists():
        raise Stop(f'No hay {log}: el render no arrancó desde animar.py.')
    text = log.read_text(encoding='utf-8', errors='replace')
    start = re.search(r'^# inicio (\S+)', text, re.MULTILINE)
    end = re.search(r'^# fin (\S+) codigo (-?\d+)', text, re.MULTILINE)
    percents = re.findall(r'"pct":\s*(\d+)', text)
    phases = re.findall(r'"code":"([a-z_-]+)"', text)
    now = datetime.now()
    since_start = (now - datetime.fromisoformat(start.group(1))).total_seconds() if start else None
    since_write = time.time() - log.stat().st_mtime
    percent = percents[-1] if percents else '0'
    phase = phases[-1] if phases else 'arrancando'
    finished = end is not None or 'Render complete' in text
    if end:
        state = 'terminó bien' if end.group(2) == '0' else f'terminó con error (código {end.group(2)})'
        print(f'El render {state}.')
    elif finished:
        print('El render terminó (HyperFrames dice "Render complete").')
    else:
        print(f'Render al {percent}% (fase: {phase}).')
    if since_start is not None:
        minutes, seconds = divmod(int(since_start), 60)
        print(f'Pasaron {minutes} min {seconds} s desde el inicio, medidos con el reloj. '
              f'El log se escribió por última vez hace {int(since_write)} s.')
    if not finished and since_write > 180:
        print('El log no cambia hace más de 3 minutos: recién ahí vale sospechar que está trabado. '
              'La CPU de node baja no lo prueba, el trabajo lo hacen los procesos de Chrome.')


def main():
    parser = argparse.ArgumentParser(description='Animaciones de la presentación con HyperFrames.')
    sub = parser.add_subparsers(dest='comando', required=True)

    def with_slug(name, help_text, project=True):
        command = sub.add_parser(name, help=help_text)
        command.add_argument('--slug', required=True, help='la carpeta de trabajo (AAAA-MM-DD-presentacion-<tema>)')
        if project:
            command.add_argument('--salida', default='hf', help='carpeta del proyecto (default: hf)')
        return command

    command = with_slug('preparar', 'el cuerpo: velocidad, limpieza, nivel, 2K, un encode')
    command.add_argument('--ruido', default=config.DEFAULT_NOISE_CLEANER,
                         choices=sorted([*config.NOISE_CLEANERS, *config.PENDING_NOISE_CLEANERS]),
                         help=f'limpiador de ruido (default: {config.DEFAULT_NOISE_CLEANER})')
    with_slug('palabras', 'las palabras que se escuchan, con su tiempo en el cuerpo preparado')
    sub.add_parser('catalogo', help='los tipos de overlay y sus campos')
    for name, help_text in (('validar', 'revisa el plan sin escribir nada'), ('armar', 'escribe la composición')):
        command = with_slug(name, help_text)
        command.add_argument('--plan', help='ruta del plan (default: <carpeta>/plan.json)')
        if name == 'armar':
            command.add_argument('--forzar', action='store_true', help='pisa un index.html armado antes y retocado')
    command = with_slug('fotograma', 'un fotograma del corte, para elegir el lado libre', project=False)
    command.add_argument('--en', type=float, nargs='+', required=True, help='segundos del corte')
    with_slug('lint', 'lint de HyperFrames')
    command = with_slug('snapshot', 'hoja de contacto sin renderizar')
    command.add_argument('--at', help='segundos separados por coma (default: los del plan)')
    command.add_argument('--capturas', default='snaps', help='carpeta de salida dentro del proyecto')
    command = with_slug('render', 'render final, a la carpeta de trabajo')
    command.add_argument('--forzar', action='store_true', help='reemplaza un render anterior del mismo proyecto')
    with_slug('progreso', 'avance del render y tiempo real transcurrido')

    args = parser.parse_args()
    handlers = {
        'preparar': cmd_preparar, 'palabras': cmd_palabras, 'catalogo': cmd_catalogo, 'validar': cmd_validar,
        'armar': cmd_armar, 'fotograma': cmd_fotograma, 'lint': cmd_lint, 'snapshot': cmd_snapshot,
        'render': cmd_render, 'progreso': cmd_progreso,
    }
    try:
        handlers[args.comando](args)
    except (Stop, config.ConfigError, RuntimeError, ValueError) as problem:
        print(problem, file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
