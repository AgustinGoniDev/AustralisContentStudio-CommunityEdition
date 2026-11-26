---
name: obtener-transcript-canal-youtube
description: "Trigger: traeme la transcripción de este video del canal, transcribí un video propio de YouTube, bajá el transcript de un video no público, necesito el texto de un video privado del canal, /obtener-transcript-canal-youtube. Trae la transcripción de un video del canal propio por OAuth, incluidos los privados y no listados. Para un video público de cualquier canal se usa youtube-transcript, que no pide credenciales."
license: MIT
metadata:
  author: australis-ai
  version: "1.0"
---

# Bajar la transcripción de un video del canal propio

Trae la transcripción de un video del canal de la persona, incluidos los privados o no listados, por
OAuth y la API de captions.

**Antes de usar esta capacidad:** si el video es público, preferí `youtube-transcript`, que no pide
autorización y es más simple. Esta se usa cuando el video es del canal propio y no es público, o
cuando hace falta el dato del caption (el idioma, si es subido o automático).

## Con qué se arranca

El id del video o su URL. El script acepta las dos formas, y también `youtu.be/<id>` y el link de
edición de YouTube Studio. Si no llega nada, preguntá una sola cosa: «¿de qué video querés la
transcripción?» y esperá.

## Paso 1 — Ejecutar

```bash
node tools/youtube-channel-admin/fetch-transcript.js <video-id-o-url> [--lang es]
```

Desde la raíz del repositorio. `--lang` es opcional; sin él, el script prioriza el idioma del canal
(`language` de `config.json`), después inglés, y dentro de cada idioma prefiere el track subido al
automático. El script lee las credenciales de `.env` por su cuenta: no hace falta, ni corresponde,
abrir `.env` ni `.tokens.json`.

## Paso 2 — Interpretar la salida

| Código | Qué pasó | Qué hacer |
|---|---|---|
| 0 | JSON con `titulo`, `canal`, `publicado`, `caption` (idioma y tipo) y `transcripcion` | Seguir al paso 3 |
| 1 | Error de la API, de red, o el permiso `youtube.force-ssl` no está en la autorización | Mostrar el error. Si habla del permiso, correr `operar-auth-youtube` de nuevo |
| 2 | Falta autorizar el canal en esta máquina (`NO_TOKENS`) | Correr `operar-auth-youtube` |
| 3 | Falta configurar: no están las credenciales de Google en `.env` | `/conectar`, bloque YouTube |
| 4 | El video no tiene captions | Decirlo. No hay transcripción que traer; si el video es propio y reciente, puede que YouTube todavía no los haya generado. Con el archivo del video en disco, `python tools/transcribir/transcribir.py` lo transcribe local |

## Paso 3 — Entregar

Mostrar el título del video, el idioma y el tipo del caption elegido (subido o automático, porque
cambia la confianza en el texto), y la transcripción. Si va a alimentar otra capacidad, guardarla en
`workspace/transcripts/` con el id del video en el nombre (`<AAAA-MM-DD>-<videoId>.txt`).

## Qué nunca hace

- **No modifica el video.** Es de solo lectura sobre la API.
- **No inventa una transcripción.** Si el video no tiene captions, se dice; no se transcribe de oído
  ni se resume desde el título.
- **No lee ni muestra credenciales**: ni `.env` ni `.tokens.json`.
