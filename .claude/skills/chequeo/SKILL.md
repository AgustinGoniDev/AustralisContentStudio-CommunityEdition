---
name: chequeo
description: "Trigger: /chequeo, revisá mi máquina, qué me falta, esto anda, revisá el setup, por qué no corre, instalá lo que falta, o cuando una capacidad falla porque falta un programa, una dependencia o una carpeta. Prueba de verdad que esta máquina pueda correr el estudio —Python y sus dependencias, ffmpeg con los filtros que usan los motores, el encoder de video, la GPU, Node, Playwright con Chromium y git— y avisa de los riesgos que rompen en silencio: el remoto original, skills personales con el mismo nombre, el repositorio dentro de una carpeta sincronizada y carpetas de config.json que faltan. Responde LISTO, CON AVISOS o BLOQUEADO y, con un solo sí de la persona, instala todo lo que falta sin contraseña ni administrador (uv, Python, ffmpeg, Node, Chromium, git) y vuelve a probar."
license: MIT
metadata:
  author: australis-ai
  version: "2.0"
---

# Chequeo del entorno

## Por qué existe

Un checklist guardado en un repositorio viaja con sus casillas ya tildadas. Esas tildes dicen lo que
alguien hizo en otra máquina, no en esta. Un sistema que las lee como el estado actual arranca un
render de veinte minutos y se cae a la mitad porque a ffmpeg le faltaba un filtro.

**Nunca reportes el estado del entorno leyéndolo de un documento. Probalo.**

Quien usa el estudio puede no haber abierto nunca una terminal. Lo que falta **lo instalás vos**,
con su sí; a ella solo le toca lo que ningún programa puede hacer por ella.

## Paso 1 — Correr la prueba

```bash
python tools/setup/check.py
```

- Tarda unos segundos: importa las dependencias, pasa audio y video por ffmpeg, quema un subtítulo,
  prueba el encoder con un encode real y abre Chromium. Solo escribe una carpeta temporal en
  `workspace/`, que borra al terminar.
- El estudio pone su propio Python (`.venv`) y sus programas (`.tools/`) primero en el PATH de cada
  sesión (el hook de inicio de `.claude/settings.json`). Por eso `python` es el del estudio en cuanto
  existe. En Codex no hay hook: el chequeo se pasa solo al Python de `.venv` si existe, y
  `AGENTS.md` dice cómo se llaman los demás programas.
- **Si el comando no encuentra Python, o le faltan las dependencias**, ese es el hallazgo: el estado
  es BLOQUEADO y el arreglo es la instalación del paso 4 (empieza por uv y Python).
- Leé el informe entero. Cada línea salió de correr algo: no la reemplaces por lo que esperabas.

Lo que mira, y qué nivel le da si falla:

| Grupo | Qué prueba | Si falla |
|---|---|---|
| Requerido | Python 3.10+, las dependencias de `pyproject.toml` (y PyAV menor a 19), ffmpeg y ffprobe, los filtros que usan los motores, la cadena de audio con el modelo de RNNoise, overlay y blur, un subtítulo quemado con libass y Montserrat, Chromium por Playwright, git | Falta: BLOQUEADO |
| Recomendado | `uv` o `pip`, Node 22.13+, `yt-dlp`, Claude Code en la terminal (o Codex, si `config.json` dice `"assistant": "codex"`: lo usa el panel), los filtros de la edición con tarjetas | Aviso o info |
| Velocidad | El encoder por GPU (VideoToolbox en Mac, NVENC con NVIDIA) con un encode real, y si la transcripción puede usar la placa | Aviso solo si hay placa y no se usa |
| Riesgos del entorno | Claude Code abierto en la raíz, `.tools/` en el PATH de la sesión, los remotos de git, skills o agents personales con el mismo nombre, `~/.claude/CLAUDE.md`, el repositorio en una carpeta sincronizada | Aviso |
| Configuración | `config.json` y sus carpetas, `brand/brand.json` (los colores, la marca de agua), cuánto de `brand/` está completo, el catálogo de llamados, qué conexiones tienen claves y, si el estudio se usa con Codex, que sus skills de `.agents/skills/` estén al día (`tools/setup/codex.py --check`) | Falta si algo frena un render; info para el resto |

El script sale con 0 si el estado es LISTO o CON AVISOS, y con 3 si es BLOQUEADO. `--json` da lo
mismo en JSON.

## Paso 2 — La clave del sistema

Sin abrir ningún archivo, ¿sabés la clave del sistema? Tiene que ser `acs-ce-ok-v1`.

Si no la sabés, `CLAUDE.md` no llegó al contexto y el estudio está operando sin sus reglas. Casi
siempre es que la carpeta abierta en la app es una subcarpeta: el script lo marca en «Carpeta de
trabajo». Es un aviso, y el arreglo es de la persona: abrir en la app la carpeta del estudio (la que
tiene `CLAUDE.md`). En Codex la clave viene de `AGENTS.md`, que también está en esa carpeta.

## Paso 3 — Informar, en palabras simples

Primero el veredicto, en una línea, tal como lo dio el script:

```
LISTO        — está todo lo necesario
CON AVISOS   — corre, pero hay algo que conviene saber
BLOQUEADO    — falta algo imprescindible
```

Después, en dos grupos que no se mezclan:

- **Lo instalo yo.** Lo que tiene un arreglo de tipo comando: qué falta, dicho sin jerga («lo que
  hace falta para editar video», «el navegador con que se dibujan los subtítulos»), y qué deja de
  andar sin eso.
- **Necesita que hagas algo vos.** Una cuenta, una decisión, mover una carpeta. Ningún agente puede
  hacerlo: decilo con todas las letras y dejá los pasos, en una lista numerada.

Mezclar los dos grupos es la forma más común de que un arranque diga que todo salió bien mientras la
persona quedó trabada.

**Los riesgos del entorno se informan siempre**, también con LISTO: el remoto, las skills personales
que chocan, las instrucciones globales y la carpeta sincronizada. Un remoto heredado se arregla con
`python tools/setup/github.py upstream` (lo renombra a `upstream` y le apaga el push): es local y se
corre sin preguntar dos veces, diciéndolo en una línea. Lo mismo las skills de Codex desactualizadas:
`python tools/setup/codex.py`, local, en una línea.

Si el informe dice que `config.json` tiene `"assistant": "codex"` pero la sesión es de Claude Code,
preguntá una vez si ahora usa Claude; con el sí, `python tools/setup/codex.py --assistant claude`.

Lo que dio `ok` no se lista uno por uno: alcanza con una línea («Python, ffmpeg, Chromium y git, en
orden»). Los `info` se mencionan solo si cambian algo para la persona.

## Paso 4 — Instalar, con un solo sí

Si hay algo en «Lo instalo yo», preguntá **una sola vez**, en palabras simples:

> Para editar video falta instalar algunas herramientas (unos 300 MB). Se instalan dentro de esta
> carpeta, sin contraseña y sin tocar el resto de tu computadora. ¿Las instalo?

Con el sí:

```bash
sh tools/setup/bootstrap.sh
```

con un tiempo de espera de diez minutos (la primera vez baja Python, las dependencias, ffmpeg, Node y
Chromium). Hace todo en orden:

1. **uv**, el instalador de Python: la versión fija de los releases oficiales de Astral, verificada
   con su sha256, en `.tools/bin`.
2. **Python 3.12 propio del estudio** (`uv python install`, no toca el del sistema) y `.venv` con las
   dependencias (`uv sync`).
3. **Lo demás que falte** (`tools/setup/install.py run`): ffmpeg y ffprobe estáticos con libass en
   `.tools/bin` (Martin Riedl en Mac, gyan.dev en Windows), Node.js oficial en `.tools/node`, el
   Chromium de Playwright y git. Cada descarga tiene versión fija y se verifica con el sha256 de
   `tools/setup/downloads.json`; si no coincide, se borra y no se instala.

Si hay que instalar una sola cosa y ya hay Python, alcanza con su línea del informe
(`python tools/setup/install.py run --only <componente>`). `--dry-run` en cualquiera de los dos dice
qué haría sin bajar nada.

`bootstrap.sh` sale con 0 si quedó todo, con 2 si algo espera a la persona y con 1 si algo falló.
**Al terminar, corré el chequeo de nuevo**: un arreglo no está hecho hasta que la prueba pasa.

**Cuando algo espera a la persona**, el instalador lo dice en una línea. Repetila tal cual y esperá:

| Qué | Lo que hace la persona |
|---|---|
| git en Mac | Se abre una ventana de Apple para instalar las herramientas de desarrollo: tocar «Instalar» y esperar unos minutos |
| git en Windows | Git for Windows se instala solo (winget, en su usuario, sin administrador); después, cerrar la app de Claude del todo y volver a abrirla en la carpeta del estudio |
| git en Windows sin winget, o en Linux | Instalarlo desde https://git-scm.com o con el gestor de paquetes |

**En Windows sin Git for Windows**, la app corre los comandos con PowerShell y `sh` no existe.
Primero git (`python tools/setup/install.py run --only git`, o, si tampoco hay Python,
`winget install --id Git.Git -e --source winget --scope user --silent --accept-package-agreements --accept-source-agreements`),
la persona reabre la app, y después `bootstrap.sh` desde la sesión nueva.

**Nunca uses `sudo`, `brew` ni un instalador que pida la contraseña de la computadora.** Si la persona
prefiere Homebrew y ya lo tiene, puede usarlo, pero no hace falta: el ffmpeg de Homebrew no trae
libass, y el de `.tools/bin` le gana en el PATH.

## Paso 5 — Qué sigue

- **BLOQUEADO por algo de la persona:** frená ahí, con sus pasos.
- **LISTO o CON AVISOS, y `brand/` sin completar:** sugerí `/arranque`. Leer sus archivos y la
  entrevista no necesitan nada instalado; los clips del final, sí.
- **LISTO y `brand/` completo:** decilo y frená. No inventes trabajo.

Las conexiones (YouTube, GoHighLevel, OpenAI) no entran en el veredicto: son opcionales. Si la
persona quiere publicar o medir desde acá, es `/conectar`.

## Reglas

- Probá, no supongas. Una casilla tildada en un documento no es evidencia.
- Una prueba que no se pudo correr es un hallazgo, no un error para tapar.
- Un programa opcional que falta es normal, no un problema.
- **No instales nada sin el sí de la persona.** Un sí alcanza para todo lo de «Lo instalo yo».
- Solo caminos sin contraseña: lo que pida una, lo hace la persona o no se hace.
- **Nunca escribas en `~/.claude/`.** Las skills personales que chocan se nombran; no se tocan.
- **Nunca leas `.env`.** El script dice qué claves tienen valor, sin mostrarlas.
- El informe va en español, con voseo y sin jerga.
