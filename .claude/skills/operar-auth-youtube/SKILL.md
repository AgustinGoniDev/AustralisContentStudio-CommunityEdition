---
name: operar-auth-youtube
description: "Trigger: autorizá el canal de YouTube, corré el OAuth de YouTube, se venció el token de YouTube, hay que volver a autenticar el canal, faltan los tokens de YouTube, invalid_grant, /operar-auth-youtube. Corre la autorización OAuth 2.0 del canal propio, una vez por máquina o cuando vence, y deja los tokens locales que usan las herramientas de tools/youtube-channel-admin/. La primera conexión, con el cliente de Google Cloud, es /conectar."
license: MIT
metadata:
  author: australis-ai
  version: "1.0"
---

# Autorizar el canal de YouTube en esta máquina

Genera la autorización local que necesitan las herramientas del canal propio:
`fetch-metrics.js`, `fetch-transcript.js` y `aplicar-publicacion.js`.

Se corre una vez por máquina, y de nuevo solo si se revocan los permisos, si vence la autorización o
si se cambia de equipo. Los tokens no viajan con el repositorio.

**La primera vez es `/conectar`**, bloque YouTube: guía la creación del cliente OAuth en Google Cloud
(`.claude/skills/conectar/references/google-cloud-oauth.md`) y la carga de las claves. Esta capacidad
es para volver a autorizar cuando el cliente ya existe.

## Paso 1 — Verificar las claves

```bash
python tools/setup/connections.py estado
```

Dice si `YOUTUBE_CLIENT_ID` y `YOUTUBE_CLIENT_SECRET` (o `GOOGLE_CLIENT_ID` y `GOOGLE_CLIENT_SECRET`)
tienen valor en `.env`, sin mostrarlo, y si ya hay autorización. **No abrir `.env` ni mostrar su
contenido.** Si faltan las claves, se frena: es `/conectar`, bloque YouTube.

## Paso 2 — Ejecutar

```bash
node tools/youtube-channel-admin/setup-auth.js
```

Desde la raíz del repositorio, con un tiempo de espera de seis minutos: el script espera la vuelta
del navegador y corta solo a los cinco. Abre el navegador, la persona elige la cuenta del canal (o su
cuenta de marca) y acepta los permisos: lectura del canal, métricas, y la edición de descripciones,
miniaturas y comentarios (`youtube.readonly`, `yt-analytics.readonly` y `youtube.force-ssl`). Escribe
`tools/youtube-channel-admin/.tokens.json`.

La vuelta de Google llega a `localhost:3005` (el panel usa el 3000). Si el puerto está ocupado, el
script lo dice: se cambia con `YOUTUBE_REDIRECT_PORT` en `.env`, que la persona edita en el editor.
Con un cliente de tipo «App de escritorio», Google acepta cualquier puerto de `localhost`.

| Lo que pasa | Qué hacer |
|---|---|
| Sale con 3, «Falta configurar YouTube» | Las claves no tienen valor: `/conectar`, bloque YouTube |
| El navegador dice «Google no verificó esta app» | Es esperable con un cliente propio: «Configuración avanzada» → «Ir a …» |
| `access_denied` o «la app está en prueba» | La cuenta no está entre los usuarios de prueba del cliente: paso 5 de la guía de Google Cloud |
| `No se recibió refresh_token` | La cuenta ya había dado permiso. Revocarlo en `https://myaccount.google.com/permissions` y repetir |
| El puerto está en uso | `YOUTUBE_REDIRECT_PORT` en `.env` con otro número |
| Una herramienta falla días después con `invalid_grant` | Con el cliente en modo de prueba, Google vence la autorización a los siete días: repetir este paso, o publicar la app (paso 5 de la guía) |

## Paso 3 — Confirmar

- Probar con una lectura real, que no cambia nada:

  ```bash
  node tools/youtube-channel-admin/fetch-metrics.js --dias 7 --videos 1
  ```

  Si sale con 0 y trae el canal correcto, está autorizado. Si trae otro canal, se eligió otra cuenta:
  revocar y repetir.
- **Nunca mostrar el contenido de `.tokens.json`**: son credenciales. Es local a esta máquina, está en
  `.gitignore` y no se commitea.

## Qué nunca hace

- **No lee ni muestra credenciales**: ni las de `.env` ni las de `.tokens.json`.
- **No commitea los tokens.** Son de esta máquina.
- **No publica ni modifica nada del canal.** Acá solo se autoriza y se prueba con una lectura.
