---
name: chequeo
description: "Trigger: /chequeo, revisá mi máquina, qué me falta, esto anda, revisá el setup, por qué no corre, o cuando una capacidad falla porque falta un programa, una dependencia o una carpeta. Prueba de verdad que esta máquina pueda correr el estudio —Python y sus dependencias, ffmpeg con los filtros que usan los motores, el encoder de video, la GPU, Node, Playwright con Chromium y git— y avisa de los riesgos que rompen en silencio: el remoto original, skills personales con el mismo nombre, el repositorio dentro de una carpeta sincronizada y carpetas de config.json que faltan. Responde LISTO, CON AVISOS o BLOQUEADO, y separa lo que se arregla con un comando de lo que necesita a la persona."
license: MIT
metadata:
  author: australis-ai
  version: "1.0"
---

# Chequeo del entorno

## Por qué existe

Un checklist guardado en un repositorio viaja con sus casillas ya tildadas. Esas tildes dicen lo que
alguien hizo en otra máquina, no en esta. Un sistema que las lee como el estado actual arranca un
render de veinte minutos y se cae a la mitad porque a ffmpeg le faltaba un filtro.

**Nunca reportes el estado del entorno leyéndolo de un documento. Probalo.**

## Paso 1 — Correr la prueba

```bash
python tools/setup/check.py
```

Con `uv`, `uv run python tools/setup/check.py`. En una Mac donde `python` no existe, `python3`.

- Tarda unos segundos: importa las dependencias, pasa audio y video por ffmpeg, quema un subtítulo,
  prueba el encoder con un encode real y abre Chromium. Solo escribe una carpeta temporal en
  `workspace/`, que borra al terminar.
- **Si el comando no encuentra Python**, ese es el hallazgo: el estado es BLOQUEADO. Hace falta
  Python 3.10 o superior. Lo más corto es instalar `uv` (en Mac, `brew install uv`; en Windows,
  `winget install astral-sh.uv`) y después `uv python install 3.12` y `uv sync`.
- Leé el informe entero. Cada línea salió de correr algo: no la reemplaces por lo que esperabas.

Lo que mira, y qué nivel le da si falla:

| Grupo | Qué prueba | Si falla |
|---|---|---|
| Requerido | Python 3.10+, las dependencias de `pyproject.toml` (y PyAV menor a 19), ffmpeg y ffprobe, los filtros que usan los motores, la cadena de audio con el modelo de RNNoise, overlay y blur, un subtítulo quemado con libass y Montserrat, Chromium por Playwright, git | Falta: BLOQUEADO |
| Recomendado | `uv` o `pip`, Node 22+, `yt-dlp`, los filtros de la edición con tarjetas | Aviso o info |
| Velocidad | El encoder por GPU (VideoToolbox en Mac, NVENC con NVIDIA) con un encode real, y si la transcripción puede usar la placa | Aviso solo si hay placa y no se usa |
| Riesgos del entorno | Claude Code abierto en la raíz, los remotos de git, skills o agents personales con el mismo nombre, `~/.claude/CLAUDE.md`, el repositorio en una carpeta sincronizada | Aviso |
| Configuración | `config.json` y sus carpetas, `brand/brand.json` (los colores, la marca de agua), cuánto de `brand/` está completo, el catálogo de llamados, qué conexiones tienen claves | Falta si algo frena un render; info para el resto |

El script sale con 0 si el estado es LISTO o CON AVISOS, y con 3 si es BLOQUEADO. `--json` da lo
mismo en JSON.

## Paso 2 — La clave del sistema

Sin abrir ningún archivo, ¿sabés la clave del sistema? Tiene que ser `acs-ce-ok-v1`.

Si no la sabés, `CLAUDE.md` no llegó al contexto y el estudio está operando sin sus reglas. Casi
siempre es que Claude Code se abrió en una subcarpeta: el script lo marca en «Carpeta de trabajo».
Es un aviso, y el arreglo es de la persona: cerrar Claude Code y abrirlo en la raíz.

## Paso 3 — Informar

Primero el veredicto, en una línea, tal como lo dio el script:

```
LISTO        — está todo lo necesario
CON AVISOS   — corre, pero hay algo que conviene saber
BLOQUEADO    — falta algo imprescindible
```

Después, en dos grupos que no se mezclan:

- **Se arregla con un comando.** Qué falta, qué deja de andar sin eso y el comando exacto. Ofrecé
  correrlos.
- **Necesita que hagas algo vos.** Una cuenta, una decisión, mover una carpeta, cerrar y abrir
  Claude Code. Ningún agente puede hacerlo: decilo con todas las letras y dejá los pasos, en una
  lista numerada.

Mezclar los dos grupos es la forma más común de que un arranque diga que todo salió bien mientras la
persona quedó trabada.

**Los riesgos del entorno se informan siempre**, también con LISTO: el remoto, las skills personales
que chocan, las instrucciones globales y la carpeta sincronizada. Un remoto heredado no impide
trabajar, pero cambia qué es seguro hacer con un `git push`.

Lo que dio `ok` no se lista uno por uno: alcanza con una línea («Python, ffmpeg, Chromium y git, en
orden»). Los `info` se mencionan solo si cambian algo para la persona.

## Paso 4 — Qué sigue

- **BLOQUEADO:** ofrecé correr los comandos de a uno, con el sí de la persona. Al terminar, corré
  el chequeo de nuevo: un arreglo no está hecho hasta que la prueba pasa. Si lo que falta es de la
  persona, frená ahí.
- **LISTO o CON AVISOS, y `brand/` sin completar:** sugerí `/arranque`. La entrevista no necesita
  ffmpeg; los clips del final, sí.
- **LISTO y `brand/` completo:** decilo y frená. No inventes trabajo.

Las conexiones (YouTube, GoHighLevel, OpenAI) no entran en el veredicto: son opcionales. Si la
persona quiere publicar o medir desde acá, es `/conectar`.

## Reglas

- Probá, no supongas. Una casilla tildada en un documento no es evidencia.
- Una prueba que no se pudo correr es un hallazgo, no un error para tapar.
- Un programa opcional que falta es normal, no un problema.
- No instales nada sin preguntar antes.
- **Nunca escribas en `~/.claude/`.** Las skills personales que chocan se nombran; no se tocan.
- **Nunca leas `.env`.** El script dice qué claves tienen valor, sin mostrarlas.
- El informe va en español y con voseo.
