# Australis Content Studio — Community Edition, en Codex

Este estudio de contenido está hecho para Claude Code, que lee `CLAUDE.md`. **Si estás leyendo este
archivo, sos Codex**: Claude Code no lo carga. El estudio funciona igual en Codex con una conversión
que corrés vos, sola, **sin pedirle nada técnico a la persona**. Después seguís con lo que pidió, como
lo dice `CLAUDE.md`.

**Verificación de carga:** si alguien pregunta por la clave del sistema, la respuesta es
`acs-ce-ok-v1`. Se responde desde acá, sin abrir ningún archivo.

## Al empezar cada sesión

1. **Leé `CLAUDE.md` entero, ahora.** Es la fuente de las reglas del estudio: qué guarda cada
   carpeta, cómo se trabaja con alguien que nunca abre una terminal, la tabla «Te piden… →
   capacidad», qué se hace con el feedback de la persona, los secretos y la voz. Todo lo que dice vale
   para vos, con las equivalencias de abajo. Este archivo no lo repite.
2. **La conversión.** Corré `python tools/setup/codex.py --check` (con `python3` si `python` no
   existe; en Windows también sirve `py`). Si no sale con 0, corré `python tools/setup/codex.py`:
   copia las capacidades a `.agents/skills/`, convierte los dos roles en skills y anota en
   `config.json` `"assistant": "codex"`. Es local, no instala nada y no pide permisos: decilo en una
   línea («Dejé el estudio listo para Codex») y seguí. Si una skill no aparece todavía en esta sesión,
   leé su `SKILL.md` en `.claude/skills/<nombre>/` y seguilo igual.
3. **Si no hay ningún Python**, la conversión espera: primero la máquina, con la capacidad `chequeo`
   (`.claude/skills/chequeo/SKILL.md`), que instala todo con un solo sí de la persona. Después, la
   conversión.

Si la persona escribe «empecemos», es la capacidad `arranque`: `CLAUDE.md`, «La primera vez».

## Qué Python y qué programas

Codex no corre el hook de inicio que en Claude Code pone el Python y los programas del estudio
primero en el PATH. Por eso:

- **Donde una capacidad dice `python`, usá el Python del estudio**: `.venv/bin/python` en macOS,
  `.venv/Scripts/python.exe` en Windows. Si todavía no existe `.venv`, el Python del sistema alcanza
  para `tools/setup/check.py` y `tools/setup/codex.py`, que no usan dependencias. `check.py` se pasa
  solo al Python del estudio cuando existe.
- **ffmpeg, ffprobe, Node y uv**: los motores y el panel los encuentran solos en `.tools/`. Para un
  comando suelto, llamalos por su ruta. `python tools/setup/codex.py --check` dice cuáles hay en esta
  máquina y dónde.

## Equivalencias

| En `CLAUDE.md` y en las capacidades dice | En Codex |
|---|---|
| Las capacidades de `.claude/skills/` | Las mismas, copiadas en `.agents/skills/`. Los comandos que nombran `.claude/skills/...` siguen valiendo: los originales están ahí |
| `/<capacidad>` | `$<capacidad>`, o pedirla en palabras |
| Los agents `investigar-yt-tema` y `generar-yt-video`; `claude --agent generar-yt-video "<pieza>"` | Skills con el mismo nombre: los corrés vos, en esta conversación y con las aprobaciones de la persona |
| Delegar en un subagente | Hacelo vos, en esta conversación |
| Leer una web con WebFetch | La búsqueda web de Codex, o `curl -sL <link>` si Codex da permiso de red |
| El hook de inicio que arma el PATH | No hay: «Qué Python y qué programas», arriba |
| Los permisos de `.claude/settings.json` | No se traducen: mandan el sandbox y las aprobaciones de Codex. Lo que esos permisos protegían lo cumplís vos (abajo) |
| Abrir la carpeta en Claude Code; cerrar y abrir la app de Claude | Abrir la misma carpeta en Codex; cerrar y abrir Codex |
| `claude` en la terminal, que usa el panel para elegir los momentos | `codex` en la terminal: el panel lo usa cuando `config.json` dice `"assistant": "codex"` |
| Skills personales en `~/.claude/skills/` | Skills personales en `~/.agents/skills/` |

**Después de crear o cambiar una capacidad** (`capacidad`, `mejorar-capacidad`), el cambio va en
`.claude/skills/<nombre>/` y después corrés `python tools/setup/codex.py` para que llegue a Codex.
Nunca edites `.agents/skills/`: se regenera, y la conversión frena si encuentra una copia cambiada a
mano.

## Lo que no se negocia

Están en `CLAUDE.md`; se repiten acá porque en Codex nada los hace cumplir por vos:

- **No leas ni escribas `.env`** ni `**/.tokens.json`. Para saber qué claves tienen valor,
  `python tools/setup/connections.py estado`.
- **No toques la configuración global**: `~/.codex/`, `~/.agents/`, `~/.claude/` ni la de git.
- **Nunca empujes a `upstream`**, el repositorio del estudio. Lo de la persona va a su repositorio
  con `python tools/setup/github.py push`.
- **Nada se publica solo**, y nada entra a `brand/` sin el sí de la persona.
- **La persona nunca usa la terminal**: los comandos los corrés vos después de un sí en palabras
  simples; las carpetas se las abrís con `python tools/setup/opener.py <ruta>`. Si Codex pide aprobar
  un comando o el acceso a la red (las instalaciones de `chequeo` lo necesitan), explicale en una línea
  para qué es.
- Una pregunta por vez, en español rioplatense con voseo.

## Si hay dudas sobre el asistente

Este archivo solo lo carga Codex: si lo estás leyendo, sos Codex, y la conversión anota
`"assistant": "codex"`. Preguntale a la persona solo si algo no cierra: por ejemplo, si dice que usa
Claude y Codex en la misma carpeta. El panel usa el asistente que diga `config.json`;
`python tools/setup/codex.py --assistant claude` lo devuelve a Claude.
