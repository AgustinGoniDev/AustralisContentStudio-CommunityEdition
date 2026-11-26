# youtube-channel-admin

Las herramientas del canal **propio** de YouTube: autorizarlo, leer sus métricas, bajar la
transcripción de un video (también de uno privado) y aplicar la publicación de un video ya subido.
Hablan con la Data API y la Analytics API con el cliente OAuth de Google Cloud de la persona: el
estudio no trae credenciales propias.

Para la transcripción de un video público de cualquier canal está `tools/youtube-transcript/`, que
no pide credenciales.

| Archivo | Qué hace |
|---|---|
| `setup-auth.js` | Autoriza el canal en esta máquina (OAuth 2.0) y deja `.tokens.json` en esta carpeta |
| `fetch-metrics.js` | Las métricas del canal y de sus videos recientes, en JSON. Solo lee |
| `fetch-transcript.js` | La transcripción de un video del canal, por la API de captions. Solo lee |
| `aplicar-publicacion.js` | Lleva a YouTube el borrador `publicacion.md` de `publicar-yt-video`, por partes. Simula por defecto |
| `publicacion.js` | Las funciones puras de `aplicar-publicacion.js`: leer el borrador, validar límites, capítulos y links, armar el snippet. Sus pruebas: `publicacion.test.js` |
| `helpers.js` | Lo compartido: la raíz del estudio, `.env`, `config.json`, los pedidos HTTP y el refresco del token |

## La configuración

- **La raíz** es la carpeta con el marcador `.studio-root`, la misma que usa `tools/studio_config.py`.
  Los scripts se pueden correr desde cualquier carpeta.
- **Las claves** las leen los scripts de `.env`, en la raíz, y nunca las imprimen:
  `YOUTUBE_CLIENT_ID` y `YOUTUBE_CLIENT_SECRET` (o `GOOGLE_CLIENT_ID` y `GOOGLE_CLIENT_SECRET`), y
  opcionalmente `YOUTUBE_REDIRECT_PORT` (el puerto de la vuelta de Google; por defecto, 3005). Una
  variable de entorno con el mismo nombre gana sobre `.env`.
- **`config.json`** da el idioma del canal (`language`) y los links de la persona (`utm`): los
  destinos, `utm_source`, `utm_medium` y los dominios propios.
- **Los tokens** (`.tokens.json`) quedan en esta carpeta, son de esta máquina y **nunca se
  commitean** (`.gitignore`). Si se cambia de máquina, o se revoca o vence la autorización, se corre
  `setup-auth.js` otra vez.

## La primera vez

Lo guía `/conectar`, bloque YouTube, con el paso a paso del cliente de Google Cloud:

```bash
python tools/setup/connections.py abrir                               # se pegan las claves en .env
node tools/youtube-channel-admin/setup-auth.js                        # abre el navegador y autoriza
node tools/youtube-channel-admin/fetch-metrics.js --dias 7 --videos 1 # la prueba: una lectura real
```

## Códigos de salida

| Código | Qué significa |
|---|---|
| 0 | Bien (también una simulación con partes bloqueadas) |
| 1 | Error: de la API, de red o de un dato de entrada |
| 2 | Falta autorizar el canal: no hay `.tokens.json` (stderr empieza con `NO_TOKENS`) |
| 3 | Falta configurar: no están las credenciales de Google en `.env` |
| 4 | `fetch-transcript.js`: el video no tiene captions. `aplicar-publicacion.js`: una parte está bloqueada y no se escribió, o los links de `enlaces.json` no sirven |

## `aplicar-publicacion.js`

```
node tools/youtube-channel-admin/aplicar-publicacion.js <videoId|URL> --leer
node tools/youtube-channel-admin/aplicar-publicacion.js <videoId|URL> --verificar-enlaces <enlaces.json>
node tools/youtube-channel-admin/aplicar-publicacion.js --tarjetas <transcripcion-render.json>
node tools/youtube-channel-admin/aplicar-publicacion.js <videoId|URL> --publicacion <md> [--enlaces <json>] [--solo <parte>]
node tools/youtube-channel-admin/aplicar-publicacion.js <videoId|URL> --publicacion <md> --apply --solo metadatos|miniatura|comentario
```

| Modo | Qué hace |
|---|---|
| `--leer` | Imprime en JSON el título, la privacidad, el estado de la subida, la duración y, si ya no es privado, el momento en que se hizo público (`publicado`). No escribe |
| `--verificar-enlaces` | Valida `enlaces.json`, el que deja `python tools/utm/utm.py video <videoId> --salida …`, contra `config.json`: los 4 UTM, `utm_campaign` igual al videoId, un link por destino, cada uno con su llamado. Imprime las líneas de links de la descripción. No usa YouTube ni tokens |
| `--tarjetas <json>` | Lista los tramos de la transcripción (`transcribir.py --json`) en que el video nombra otro video, con su minuto. La Data API no pone tarjetas ni pantallas finales: se ponen a mano en Studio. Las frases que busca son en español (`MENCIONES_VIDEO` en `publicacion.js`) |
| `--publicacion` | La simulación: valida el borrador, muestra qué cambia y qué bloquea en cada parte, y deja `publicacion-preview.txt` al lado del borrador. No escribe en YouTube |
| `--apply --solo <parte>` | Escribe una parte. Vuelve a validar antes, guarda `publicacion-backup-<ts>.json` al lado del borrador y deja constancia en `video.json` (`publicacion.aplicado.<parte>`), si existe |

**Las partes.** Cada una se aplica por separado y queda `listo`, `sin cambios`, `bloqueado` o
`no aplica`:

- `metadatos`: la descripción y, si el borrador los trae, el título y las etiquetas, con
  `videos.update` (`part=snippet`). Sin `## Título`, reenvía el título que tenga el video al
  aplicar. Reenvía también `categoryId`, las etiquetas y los idiomas, y deja `defaultLanguage` y
  `defaultAudioLanguage` en el idioma del video (el de `config.json` si no tiene). Nunca usa
  `part=status`: la privacidad no se toca.
- `miniatura`: convierte la imagen de `## Miniatura` a JPEG 1280x720 de menos de 2 MB con ffmpeg
  (`miniatura-youtube.jpg`, recortando al centro si no es 16:9) y la sube con `thumbnails.set`.
- `comentario`: `commentThreads.insert`, solo si el video es `public` o `unlisted`. No lo repite si el
  canal ya publicó uno con el mismo texto. Fijarlo es a mano.

**Lo que bloquea una parte:** un `[PENDIENTE`, un `<` o un `>`; el título de más de 100 caracteres,
la descripción de más de 5000 bytes o las etiquetas de más de 500 caracteres (con las comillas de las
que tienen espacio y las comas); capítulos que no cumplen las reglas de YouTube (el primero en 0:00,
3 como mínimo, en orden, de 10 segundos o más, y el último dentro del video); y un link propio (de
un dominio propio o con UTM) que no sea exactamente uno de los de `enlaces.json`. Con destinos en
`config.json` y sin `enlaces.json`, los metadatos y el comentario quedan bloqueados.

El permiso `youtube.force-ssl` de `setup-auth.js` cubre las tres escrituras. Cuota: `videos.update`
cuesta 50 unidades, `thumbnails.set` unas 50 y `commentThreads.insert` 50.

**Nunca sube un video.** Un video subido por API desde un proyecto de Google sin auditar queda
bloqueado en privado: la subida es a mano, desde YouTube Studio.

## Pruebas

```bash
node --test tools/youtube-channel-admin/publicacion.test.js
```
