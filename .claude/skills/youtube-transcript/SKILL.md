---
name: youtube-transcript
description: "Trigger: traeme la transcripción de este video, obtené la transcripción de YouTube, transcribí este video de YouTube, necesito el transcript de <url>, o cuando la persona pega una URL pública de YouTube y pide su texto. Obtiene la transcripción de cualquier video público de YouTube, propio o ajeno, sin credenciales. Para un video privado o no listado del canal propio está obtener-transcript-canal-youtube."
license: MIT
metadata:
  author: australis-ai
  version: "1.0"
---

# Transcripción de YouTube (cualquier video público)

Obtené la transcripción de cualquier video público de YouTube, propio o de otro canal, sin
credenciales. Usa `youtube-transcript-api` por debajo.

**No confundir con `tools/youtube-channel-admin/`**: esas herramientas son del canal propio, con
OAuth, y sirven también para los videos no públicos (`obtener-transcript-canal-youtube`). Esta skill
es para cualquier video público, sin autorización.

## Paso 1 — Detectar el video

Sacá la URL o el id del mensaje de la persona. Formatos válidos:

- `https://youtu.be/VIDEO_ID`
- `https://www.youtube.com/watch?v=VIDEO_ID`
- `https://www.youtube.com/shorts/VIDEO_ID`
- El id directo (11 caracteres, letras, números, `-` y `_`)

Si no hay una URL o un id claro en el mensaje, preguntá cuál es el video antes de seguir.

## Paso 2 — Correr el script

```bash
python tools/youtube-transcript/transcript.py "<url-o-id>" --lang es,en [--output workspace/transcripts/<archivo>.txt] [--segmentos]
```

- `--lang`: los idiomas a intentar, en orden. Por defecto, el del canal (`language` de `config.json`)
  y después inglés. Si la persona pide un idioma, ese primero (por ejemplo `--lang en,es`).
- `--output`: opcional, la ruta donde guardar la transcripción en texto plano, con cuatro líneas de
  encabezado (el video, el idioma, si es automática y cuántas palabras tiene). Se usa si la persona
  pidió guardarla o si la va a leer otra capacidad: va en `workspace/transcripts/`, con el id del
  video en el nombre.
- `--segmentos`: en vez del JSON, una línea por segmento con sus tiempos (`[12.3s -> 15.8s] texto`),
  para citar un momento exacto.

## Paso 3 — Leer el resultado

El script imprime JSON a stdout:

- `success: true` → trae `video_id`, `language`, `language_code`, `is_generated`, `text`,
  `word_count`, `length`, `segments` (y `saved_to` si se usó `--output`). Sale con 0.
- `success: false` → trae `error` con el motivo (sin transcripción, video no encontrado, idioma no
  disponible, transcripciones desactivadas). Sale con 1.

## Paso 4 — Informar

- Si salió bien: el id del video, el idioma, si es automática o no (cambia la confianza en el texto),
  cuántas palabras, y el texto o la ruta donde quedó.
- Si falló: el `error` tal cual lo da el script, sin inventar una causa distinta.

## Reglas duras

- Nunca reimplementar la extracción: siempre se corre `transcript.py`.
- Si el error dice qué idiomas hay, se ofrece reintentar con `--lang` en esos idiomas.
- Si el error es de la dependencia (`youtube-transcript-api`), es del entorno: se instala con
  `uv sync` o `pip install -e .` desde la raíz, y `/chequeo` lo revisa.
- Una transcripción automática puede escribir mal nombres y términos: si va a citarse textual, se
  dice que es automática.
