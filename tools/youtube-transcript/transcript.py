#!/usr/bin/env python3
"""
La transcripción de cualquier video público de YouTube, sin credenciales (con
youtube-transcript-api). Para un video privado del canal propio está
tools/youtube-channel-admin/fetch-transcript.js, que usa OAuth.

Uso, desde la raíz del repositorio:
    python tools/youtube-transcript/transcript.py "<link o id>" [--lang es,en] [--output workspace/transcripts/<archivo>.txt] [--segmentos]

Imprime JSON a stdout (`success`, el idioma, si es automática, el texto y los
segmentos con sus tiempos). Sale con 1 si no se pudo.
"""

import sys
import json
import argparse
from urllib.parse import urlparse, parse_qs

# Windows consoles default to a legacy codepage (cp1252) that cannot encode
# most transcripts. Force UTF-8 on stdout/stderr so output is identical on
# every platform.
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, 'reconfigure'):
        _stream.reconfigure(encoding='utf-8')


def extract_video_id(url: str) -> str | None:
    """Extrae el video ID de una URL de YouTube o retorna None si no puede."""
    if not url or not url.strip():
        return None

    url = url.strip()

    # Formato: youtu.be/VIDEO_ID
    if 'youtu.be/' in url:
        part = url.split('youtu.be/')[-1].split('?')[0].split('&')[0].strip()
        return part if part else None

    # Formato: youtube.com/watch?v=VIDEO_ID
    if 'youtube.com' in url:
        parsed = urlparse(url)
        vid = parse_qs(parsed.query).get('v', [None])[0]
        return vid if vid else None

    # Formato: youtube.com/shorts/VIDEO_ID
    if '/shorts/' in url:
        part = url.split('/shorts/')[-1].split('?')[0].strip()
        return part if part else None

    # Asumir que es un video ID directo (11 caracteres alfanuméricos + - _)
    if len(url) == 11 and all(c.isalnum() or c in '-_' for c in url):
        return url

    return None


def get_available_languages(video_id: str) -> list:
    """Retorna lista de idiomas disponibles para el video."""
    try:
        from youtube_transcript_api import YouTubeTranscriptApi
        api = YouTubeTranscriptApi()
        transcripts = api.list(video_id)
        return [t.language_code for t in transcripts]
    except Exception:
        return []


def get_transcript(video_id: str, languages: list = None) -> dict:
    """Obtiene la transcripción de un video."""
    try:
        from youtube_transcript_api import YouTubeTranscriptApi
    except ImportError:
        return {
            'success': False,
            'error': 'Falta la dependencia youtube-transcript-api: `uv sync` o `pip install -e .` desde la raíz (/chequeo lo revisa).'
        }

    if languages is None:
        languages = ['es', 'en']

    try:
        api = YouTubeTranscriptApi()
        transcript = api.fetch(video_id, languages=languages)

        full_text = ' '.join([item.text for item in transcript.snippets])

        return {
            'success': True,
            'video_id': transcript.video_id,
            'language': transcript.language,
            'language_code': transcript.language_code,
            'is_generated': transcript.is_generated,
            'text': full_text,
            'word_count': len(full_text.split()),
            'length': len(full_text),
            'segments': [
                {'start': round(item.start, 2),
                 'end': round(item.start + item.duration, 2),
                 'text': item.text}
                for item in transcript.snippets
            ]
        }

    except Exception as e:
        error_msg = str(e)

        # Errores específicos más legibles
        if 'No transcripts were found' in error_msg or 'Could not retrieve' in error_msg:
            available = get_available_languages(video_id)
            if available:
                return {
                    'success': False,
                    'error': f'No hay transcripción en los idiomas solicitados ({", ".join(languages)}). Idiomas disponibles: {", ".join(available)}'
                }
            else:
                return {
                    'success': False,
                    'error': 'Este video no tiene transcripciones disponibles (captions desactivados o video privado)'
                }
        elif 'VideoUnavailable' in error_msg or '404' in error_msg:
            return {
                'success': False,
                'error': f'Video no encontrado o no disponible: {video_id}'
            }
        elif 'TranscriptsDisabled' in error_msg:
            return {
                'success': False,
                'error': 'Las transcripciones están desactivadas para este video'
            }
        else:
            return {
                'success': False,
                'error': error_msg
            }


def main():
    parser = argparse.ArgumentParser(
        description='Obtener transcripción de video de YouTube',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''
Ejemplos:
  python tools/youtube-transcript/transcript.py "https://youtu.be/VIDEO_ID"
  python tools/youtube-transcript/transcript.py "VIDEO_ID" --lang es
  python tools/youtube-transcript/transcript.py "https://www.youtube.com/watch?v=VIDEO_ID" --lang es,en,pt
  python tools/youtube-transcript/transcript.py "https://youtu.be/VIDEO_ID" --output workspace/transcripts/video.txt
        '''
    )

    parser.add_argument('url', help='URL de YouTube o Video ID')
    parser.add_argument(
        '--lang',
        default='es,en',
        help='Idiomas a intentar (por prioridad): es,en,pt (default: es,en)'
    )
    parser.add_argument(
        '--output',
        help='Ruta donde guardar la transcripción como archivo de texto plano'
    )
    parser.add_argument(
        '--segmentos',
        action='store_true',
        help=('Emite lineas "[inicio -> fin] texto" en vez del JSON. Es el insumo del '
              'pipeline de clips: un texto con tiempos que el modelo puede leer para '
              'elegir momentos, y que una persona puede corregir a mano.')
    )

    args = parser.parse_args()

    # Extraer video ID
    video_id = extract_video_id(args.url)

    if not video_id:
        result = {
            'success': False,
            'error': f'No se pudo extraer el video ID de: "{args.url}". Formatos válidos: URL completa, youtu.be/ID, o ID de 11 caracteres.'
        }
        print(json.dumps(result, ensure_ascii=False))
        sys.exit(1)

    # Parsear idiomas
    languages = [lang.strip() for lang in args.lang.split(',') if lang.strip()]

    # Obtener transcripción
    result = get_transcript(video_id, languages)

    # Guardar a archivo si se solicitó y la transcripción fue exitosa
    if args.output and result.get('success'):
        try:
            import os
            os.makedirs(os.path.dirname(os.path.abspath(args.output)), exist_ok=True)
            with open(args.output, 'w', encoding='utf-8') as f:
                f.write(f"Video ID: {result['video_id']}\n")
                f.write(f"Idioma: {result['language']} ({result['language_code']})\n")
                f.write(f"Auto-generado: {'Sí' if result['is_generated'] else 'No'}\n")
                f.write(f"Palabras: {result['word_count']}\n")
                f.write("-" * 60 + "\n\n")
                f.write(result['text'])
            result['saved_to'] = args.output
        except Exception as e:
            result['save_error'] = f'No se pudo guardar el archivo: {str(e)}'

    if args.segmentos and result.get('success'):
        # El formato que lee el modelo para elegir momentos: una linea por
        # segmento con los tiempos adelante, para que pueda citarlos exactos.
        # Es tambien el paso que una persona puede corregir a mano antes de cortar.
        for seg in result['segments']:
            print(f"[{seg['start']:.1f}s -> {seg['end']:.1f}s] {seg['text']}")
        return

    print(json.dumps(result, ensure_ascii=False))
    if not result.get('success'):
        sys.exit(1)


if __name__ == '__main__':
    main()
