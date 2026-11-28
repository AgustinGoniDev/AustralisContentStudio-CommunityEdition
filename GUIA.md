# Guía del estudio

Cómo está armado el estudio, cómo se usa de punta a punta, dónde se cambia cada cosa y cómo se
instala a mano. No hace falta leerla entera: buscá la sección de lo que querés hacer. Para arrancar
por primera vez, el [README](README.md): ahí no hay ningún comando, porque los corre Claude.

Casi todo se puede pedir en palabras dentro de Claude Code («cambiá el color de los subtítulos»,
«sumá una regla para los clips»). Esta guía dice qué archivo toca cada pedido, para que sepas qué
mirar y qué versionar.

---

## 1. Cómo está armado

```
method/            CÓMO se trabaja: los procesos de producción, paso a paso
   │  lo citan
   ▼
.claude/skills/    QUÉ hace Claude en cada paso: una capacidad por tarea
.claude/agents/    los roles largos (investigar outliers, producir un video)
   │  corren
   ▼
tools/             los MOTORES: transcribir, cortar, montar, dibujar, publicar
   │  los usa también
   ▼
panel/             la PANTALLA para revisar, aprobar y programar los clips

brand/ + config.json   lo TUYO: tu marca, tu voz, tus reglas, tus carpetas. Lo leen todos
workspace/             donde ATERRIZA lo que se produce. No se versiona
.tools/                los programas que instaló el estudio sin contraseña. No se versiona
```

- **`method/`** guarda los procesos genéricos: [producir un video de YouTube](method/producir-video-youtube.md),
  [producir reels](method/producir-reels.md) y [el email de cada video](method/compartir-video-por-email.md).
  Las capacidades citan sus pasos por número. Lo que es tuyo (cada cuánto publicás, desde qué número
  algo funcionó) no está acá: está en `brand/` y en `config.json`.
- **Las capacidades** (`.claude/skills/<nombre>/SKILL.md`) son instrucciones en español que Claude
  sigue. Claude Code las carga al arrancar y elige cuál usar por lo que pedís; también se llaman con
  `/<nombre>`. La tabla «Te piden… → capacidad» de [`CLAUDE.md`](CLAUDE.md) es el índice.
- **Los motores** (`tools/`) hacen el trabajo pesado y siempre igual: no tienen criterio. El
  criterio (qué momento sirve, qué se corta) está en las capacidades, en un solo lugar.
- **El panel** ([`panel/LEEME.md`](panel/LEEME.md)) corre los mismos motores con los mismos archivos:
  un clip sale igual desde el panel que desde Claude Code.
- **`workspace/`** tiene una carpeta por tipo de pieza (`clips/`, `videos/`, `instagram/`,
  `emails/`…). El mapa completo y la forma de cada archivo están en [`docs/workspace.md`](docs/workspace.md).

**Siempre se trabaja desde la raíz del repositorio**, en Claude Code y en el panel. Abierto en una
subcarpeta, Claude no carga las reglas ni los permisos del estudio.

---

## 2. De punta a punta

El recorrido completo de un video de YouTube y lo que sale de él. Cada paso se puede hacer suelto:
si tenés una grabación, podés empezar directo por editar o por los clips.

| Paso | Qué pedís | Capacidad o agente | Qué queda |
|---|---|---|---|
| Investigar | «buscá los outliers de la semana» | agente `investigar-yt-tema` | fichas en `workspace/research/` y en `workspace/inventario.json` |
| Planificar | «planificá la semana de YouTube» | `planificar-semana-youtube` | las piezas en `workspace/piezas.json` y una carpeta por video en `workspace/videos/` |
| Guion | ángulo, título, miniatura, guion y chequeos | agente `generar-yt-video`, en el hilo principal: `claude --agent generar-yt-video "<pieza>"` | `video.md` del video, aprobado paso a paso |
| Miniatura | «armá la miniatura» (con costo, pide OpenAI) | `generar-imagen` | `workspace/imagenes/` |
| Presentación | «armá la presentación del video» | `armar-presentacion-yt` (deck) o `armar-presentacion-canvas` (tablero) | un HTML para mostrar en cámara |
| Grabar | — | vos | la grabación, en `folders.recordings` de `config.json` |
| Editar | «editá la presentación», después «editá el video» | `editar-yt-mid` (la presentación, con tarjetas) → `editar-yt-low` (el cuerpo: cortes, audio, subtítulos, con la presentación adelante) | el video terminado en `folders.edited` |
| Publicar | «ya subí el video en privado» | `publicar-yt-video` | descripción, links con UTM, capítulos y comentario fijado, aplicados con tu sí |
| Clips | «sacá clips de este video» | `sacar-clips` → `armar-clips`, o el panel | `workspace/clips/<slug>/` |
| Revisar y programar | — | el panel: Clips, Publicar, Calendario | veredictos y publicaciones en `workspace/panel.db` |
| Distribuir | «escribí el mail del video», «pasá este video a un post», «armá un carrusel» | `escribir-email`, `crear-post-linkedin`, `armar-carrusel`, `generar-yt-guia` | borradores en `workspace/` |
| Medir | «cómo viene el canal» | `analizar-yt-video` (pide YouTube conectado) | un informe; la lectura de cada pieza va a `piezas.json` |

Los reels nativos tienen su propio recorrido ([`method/producir-reels.md`](method/producir-reels.md)):
`generar-ig-reel` escribe los guiones → grabás en vertical → `editar-reel-low` (cortes, audio y
subtítulos) o `editar-reel-mid` (además, tarjetas, el texto del gancho y la placa final).

Fuera de la cadena: `capturar-observaciones` anota lo que ves en tu trabajo antes de que se pierda
(lo usa la investigación), y `youtube-transcript` trae el texto de cualquier video público.

**Nada se publica solo.** Las capacidades redactan, editan y dejan archivos; lo que sale a una
plataforma sale con tu confirmación.

---

## 3. Dónde se cambia cada cosa

### Tu marca visual: `brand/brand.json`

Lo más simple es pedirlo («cambiá el acento a naranja») o rehacer el área 5 de `/arranque`. A mano:

| Clave | Qué cambia |
|---|---|
| `name` | El nombre de la marca: la firma del carrusel, el email |
| `colors` | Los colores de las tarjetas, las presentaciones, el tablero y el carrusel (`accent`, `deep`, `cream`, `text`…) |
| `subtitles` | Los subtítulos y el título de los clips y los videos: `text`, `outline`, `highlight` (la palabra resaltada), `title_text` y `title_box` |
| `fonts` | `display` y `display_file` (subtítulos, título de los clips, caja del llamado, marca de agua); `titles`, `body`, `emphasis` y `mono` (las piezas en HTML); `files` para las tuyas. Cómo sumar una: [`brand/fonts/LEEME.md`](brand/fonts/LEEME.md) |
| `logo`, `isotype` | Rutas a tus archivos en `brand/assets/`. Los usan las presentaciones, el tablero, el carrusel y las tarjetas; sin ellos, salen sin imagen de marca |
| `watermark` | La marca de agua de los clips: `text` o `file` (una imagen), `icon` (`youtube`, `isotype`, `none` o un PNG), `width`, `opacity` |
| `vocabulary` | Los nombres propios y términos que la transcripción tiene que escribir bien |

- **Cambiar un solo color no alcanza.** Los tonos intermedios (degradados, el acento sobre fondo
  claro) salen de colores como `accent_deep` y `accent_dim`. Para rehacer la paleta entera desde tres
  o cuatro colores: `python tools/setup/brand_check.py paleta --fondo "#101418" --acento "#FF5A36"`
  (muestra la propuesta; `--escribir` la guarda).
- **Después de cambiarla**: `python tools/setup/brand_check.py` revisa que todo se pueda dibujar, y
  `python tools/theme/theme.py check` dice qué tipografía no se va a ver como pediste.
- **Una pieza ya hecha** (una presentación, un tablero) toma la marca nueva con
  `python tools/theme/theme.py apply <archivo.html>`. Para los clips, volvé a correr `armar-clips` (o
  «rehacer» en el panel): rehace solo los que cambian.
- **Logos de otras marcas** en las tarjetas y presentaciones: `brand/assets/logos.svg` arranca vacío y
  se llena con `node .claude/skills/armar-presentacion-yt/assets/traer-logos.js <marca>`. El uso de
  una marca ajena es tu responsabilidad.

Cómo llega la marca a cada pieza: `tools/studio_config.py` la lee y `tools/theme/theme.py` la
convierte en variables CSS para todo lo que se dibuja en HTML.

### Tu voz, tu público y tus temas

| Archivo | Qué guarda | Quién lo lee |
|---|---|---|
| [`brand/perfil.md`](brand/perfil.md) | Quién sos, qué vendés, lo que repetís siempre | Guiones, posts, emails |
| [`brand/avatar.md`](brand/avatar.md) | A quién le hablás: su dolor, sus objeciones, su jerga | Todo lo que escribe por vos |
| [`brand/voz.md`](brand/voz.md) | Cómo hablás, palabras prohibidas, líneas rojas | Todo lo que escribe por vos |
| [`brand/temas.md`](brand/temas.md) | Tus temas con sus claves de búsqueda, los vetos, tu canal | La investigación de outliers |
| [`brand/casos.md`](brand/casos.md) | Casos de tus clientes, sin nombres | Los videos de servicio |

Se rehacen con `/arranque` (pedí el área que querés rehacer) o a mano. El encabezado de cada uno
(`status: template | draft | complete`) le dice al estudio si está completo: si lo completás a mano,
cambialo a `complete`.

### Las reglas: `brand/reglas.md`

Una preferencia que tiene que valer siempre, en una línea, con su destino:

```
- [clips] El título nunca pasa de seis palabras.
- [todo] Nunca nombrar a un cliente sin su permiso.
```

Destinos: `[clips]`, `[reels]`, `[youtube]`, `[carrusel]`, `[email]`, `[linkedin]` y `[todo]`. **Una
regla gana sobre lo que dice la capacidad.** La elección de momentos del panel también lee las
`[clips]` y `[todo]`.

### Lo que no te gustó de una pieza

Decilo en el chat, con tus palabras: «el subtítulo es muy grande», «cortaste muy seco», «el mail es
muy largo». El estudio lo anota al lado de la pieza (`feedback.jsonl` de su carpeta en `workspace/`,
con la forma de [`docs/workspace.md`](docs/workspace.md)), la rehace con ese cambio y, si ya lo
habías dicho antes de la misma capacidad o pedís que sea siempre así, te ofrece volverlo una regla
de `brand/reglas.md` o un cambio de la capacidad. Nada de eso se aplica sin tu sí. La nota que dejás
en el panel al aprobar o descartar un clip cuenta igual, y no se pierde si después rehacés el clip.

### Qué momento sirve para un clip

Los criterios viven en un solo lugar: [`.claude/skills/sacar-clips/SKILL.md`](.claude/skills/sacar-clips/SKILL.md),
de «Qué se aprueba» a «Sé duro». El panel lee esa skill entera en cada corrida, así que un cambio ahí
vale para los dos. Para un ajuste chico, una regla `[clips]`; para cambiar la vara, la skill.

Un video de menos de ocho o diez minutos suele no dar ningún clip: los criterios esperan uno cada
tres minutos y no se aflojan. No es una falla; el panel y Claude dicen por qué.

### El estilo de cada edición

| Edición | Dónde está el estilo |
|---|---|
| Clips | `armar-clips`, sección «Edición liviana» (música, marca de agua, caja del llamado) y «Las opciones del video» (velocidad, duraciones) |
| Video de YouTube, simple | `editar-yt-low`: «El criterio de corte» y «Dónde van los subtítulos» |
| Video de YouTube, con tarjetas | [`editar-yt-mid/references/estilo.md`](.claude/skills/editar-yt-mid/references/estilo.md) |
| Reel, simple | `editar-reel-low`: «El ritmo» |
| Reel, con tarjetas | [`editar-reel-mid/references/estilo.md`](.claude/skills/editar-reel-mid/references/estilo.md) |

Los `estilo.md` son un punto de partida: cuánto se anima, qué tarjetas, qué sonidos. Cambialos con tu
criterio, o pedí `/mejorar-capacidad` con piezas que no te gustaron.

### Los llamados de cierre de los clips: `brand/llamados.json`

La palabra que cada clip pide comentar («Comentá VIDEO y te paso el video completo»). Cada llamado
tiene `palabra`, `frase`, `recibe` (qué le llega a quien comenta) y `flujo` (la respuesta automática
que lo cumple); `por_defecto.clips` es la que usan los clips si no se dice otra. **Sumá una palabra
recién cuando su respuesta automática existe** en tu herramienta de mensajes. Con la lista vacía,
los clips cierran sin llamado.

### Umbrales, cadencia y medición

| Qué | Dónde |
|---|---|
| Qué cuenta como outlier (vistas mínimas, minutos, mediana del canal, múltiplo) | `config.json`, `outliers` ([`tools/outliers/LEEME.md`](tools/outliers/LEEME.md)). La extensión Radar tiene su propia vara en el código: `VARA` en `tools/radar/radar.js` |
| Cuántos videos por semana, de qué rama y qué días | [`brand/canales.md`](brand/canales.md), «Los canales». Sin eso, de cada tres, dos outliers y uno de servicio |
| Desde qué número una pieza funcionó | `brand/canales.md`, «Cómo medís». Sin eso, los puntos de partida del método |
| A cuántos días se lee cada pieza | `config.json`, `reading_days` |
| El largo de un reel y del gancho, el ritmo de habla | `config.json`, `reels` |
| Los ángulos de los reels y su palabra | `brand/canales.md`, «Ángulos» |

### Lo de esta máquina: `config.json`

Lo que no es secreto. Las rutas relativas se cuentan desde la raíz del repositorio; el arranque
completa lo que haga falta.

- `assistant`: con qué asistente usás el estudio, `claude` (el de partida) o `codex`. Lo cambia
  `tools/setup/codex.py` (sección 7); el panel corre el CLI de ese asistente para elegir los momentos.
- `language` y `timezone`: el idioma de la transcripción y de los textos, y la hora de lo que se
  programa.
- `folders.recordings`: donde tu programa de grabación deja los videos.
- `folders.clips_source`: donde están las grabaciones verticales de las que salen los clips
  (opcional).
- `folders.edited`: donde se entrega el video de YouTube terminado.
- `folders.music`: tu biblioteca de música con licencia, para los reels y los clips (opcional).
- `layout.camera_column`: la columna de la cámara en la escena dividida, en píxeles de un cuadro del
  ancho indicado (`[desde, ancho]`). La usan los subtítulos en formato `16:9-columna`.
- `utm`: los links de tus videos. `destinations` lleva un destino por cada lugar al que llevás a la
  gente (tu web, tu recurso), con su link y su llamado; `source` y `medium` son los UTM fijos.
  `publicar-yt-video` te los pide la primera vez.
- `outliers`: la vara de un video de referencia (vistas, minutos, mediana del canal, múltiplo).
- `reels`: el ritmo de habla y el largo de un reel nativo.
- `reading_days`: a cuántos días de publicada se lee cada pieza.

Las claves de las conexiones van en `.env` (no se versiona): la crea `/conectar` desde
`.env.example`, y Claude nunca la lee.

### Un nivel de edición nuevo

Las ediciones se nombran por formato y nivel: `editar-<yt|reel>-<nivel>`. Hoy hay `low` y `mid`.

1. **Si es otro estilo con los mismos motores** (más o menos tarjetas, otro ritmo, sin sonidos), no
   hace falta un nivel nuevo: es un cambio de `estilo.md`.
2. **Si es otra forma de editar**, armalo con `/capacidad` partiendo del nivel más parecido: copia
   `.claude/skills/editar-reel-mid/` (por ejemplo) a `.claude/skills/editar-reel-<nivel>/`, cambiá
   `name` y la `description` (con sus disparadores y qué nivel **no** es), y escribí su
   `references/estilo.md` con dos o tres videos tuyos de referencia.
3. Sumalo a la tabla de `CLAUDE.md` y corregí el «NO es» de los niveles vecinos para que Claude no
   los confunda.
4. Probalo con una grabación real. Si el nivel necesita un efecto que los motores no tienen
   (`tools/animar/`, `tools/motion/`), eso ya es desarrollo.

### Una conexión nueva

`/agregar-conexion`. Elige el camino más barato (una CLI, un script o un MCP) y lo deja como las
conexiones que ya existen: la clave en `.env` (con su línea en `.env.example`), un bloque en
`tools/setup/connections.py` que `/chequeo` muestra solo, y una sección en `/conectar` con su
prueba real.

### Una capacidad nueva, o mejorar una

- **`/capacidad`**: te entrevista sobre el último caso real de algo que hacés a mano, con dos o tres
  ejemplos tuyos, y deja la nota del proceso en `method/capacidades/<slug>.md` y la skill en
  `.claude/skills/<slug>/`.
- **`/mejorar-capacidad`**: junta lo que pasó cuando se usó una capacidad (los clips aprobados y
  rechazados en el panel, con tus notas; lo que dijiste de cada pieza en el chat; lo que corregiste a
  mano) y propone un cambio a su skill o una regla en `brand/reglas.md`. Aplica solo lo que aprobás.
  Para que tenga evidencia, decí qué no te gustó de una pieza (queda anotado) o dejá una nota cuando
  rechazás un clip en el panel.

---

## 4. Instalar a mano

Lo normal es que lo haga Claude: `/chequeo` prueba la máquina y, con un sí, instala lo que falta.
Esto es para quien prefiere la terminal (en Windows, Git Bash).

```bash
git clone <url-de-este-repositorio> content-studio
cd content-studio
python tools/setup/github.py upstream     # el repositorio del estudio pasa a ser upstream, sin push
sh tools/setup/bootstrap.sh               # uv, Python, dependencias, ffmpeg, Node, Chromium y git
python tools/setup/check.py               # el chequeo: LISTO, CON AVISOS o BLOQUEADO
```

Si todavía no hay Python, el primer paso se hace después del segundo, o con
`git remote rename origin upstream`.

### Qué instala y dónde

| Qué | Dónde | De dónde |
|---|---|---|
| uv | `.tools/bin/` | Los releases oficiales de Astral en GitHub |
| Python 3.12 | La carpeta de usuario de uv (`uv python install`); no toca el Python del sistema | Las compilaciones que usa uv |
| Las dependencias de Python | `.venv/` (`uv sync`) | PyPI |
| ffmpeg y ffprobe, con libass | `.tools/bin/` | Martin Riedl en macOS y Linux; gyan.dev en Windows |
| Node.js | `.tools/node/` | nodejs.org |
| La GitHub CLI (solo para crear tu repositorio) | `.tools/bin/` | Los releases oficiales de GitHub |
| El Chromium de Playwright | La carpeta de usuario de Playwright | Playwright |
| git | macOS: las herramientas de desarrollo de Apple (abre su ventana); Windows: Git for Windows en tu usuario, con winget | Apple; Git for Windows |
| Claude Code en la terminal (opcional, lo usa el panel) | `~/.local/bin` | El instalador oficial de Anthropic |

Nada pide contraseña ni permisos de administrador. Las versiones y los sha256 de cada descarga están
en [`tools/setup/downloads.json`](tools/setup/downloads.json) (uv, también en `bootstrap.sh`, que corre
antes de que haya Python); una descarga que no coincide se borra sin instalarse. Para subir una
versión, se cambian la url y el sha256 juntos, con el sha256 que publica la fuente, y se corre
`tools/setup/test_install.py`.

- `python tools/setup/install.py plan` dice qué falta y cómo se instalaría, sin cambiar nada.
- `python tools/setup/install.py run [--only ffmpeg,node,gh,chromium,git,gpu,claude] [--dry-run]`
  instala. Sin `--only`: git, ffmpeg, Node, Chromium y, con una placa NVIDIA sin sus librerías,
  las de CUDA.
- `sh tools/setup/bootstrap.sh --dry-run` dice qué haría el camino entero.

**El PATH.** Los motores (`tools/studio_config.py`) y el panel buscan primero en `.tools/`. Para los
comandos que corre Claude, el hook de inicio de sesión (`.claude/hooks/tools-path.sh`, en
`.claude/settings.json`) pone `.venv` y `.tools/` primero en el PATH: `python` es el del estudio. En
una terminal propia, usá `uv run python …` o sumalos vos al PATH.

**Con tus propias herramientas.** Si ya tenés todo, también sirve `uv sync`, o `python -m venv .venv`
y `pip install -e .`, y `python -m playwright install chromium`. ffmpeg tiene que traer libass: el de
Homebrew no la trae, y `/chequeo` lo detecta (si falta, el de `.tools/bin` le gana en el PATH).
Extras: `--extra gpu` (transcribir por GPU con NVIDIA), `full` (bajar videos de YouTube con yt-dlp),
`images` (generar imágenes con OpenAI).

### El panel a mano

`python tools/setup/panel.py start` instala sus dependencias si faltan, lo compila si cambió, lo
arranca en segundo plano en `127.0.0.1:3000` y abre el navegador; `estado` y `stop`. O, a la vieja
usanza: `npm --prefix panel install`, `npm --prefix panel run build` y `npm --prefix panel run start`
([`panel/LEEME.md`](panel/LEEME.md)).

### Tu repositorio a mano

[`tools/setup/github.py`](tools/setup/github.py): `upstream` (el estudio como upstream; una copia
bajada como ZIP se convierte en repositorio), `login start` y `login wait` (el login de GitHub por el
navegador con un código de un solo uso, en segundo plano), `crear <nombre>` (repositorio privado en tu
cuenta, como origin, con las credenciales de git solo para esta carpeta) y `push`, que se niega a
empujar al repositorio del estudio. `estado` resume todo.

---

## 5. Traer las actualizaciones

El arranque deja el repositorio original como el remoto `upstream` (sin push: un `git push upstream`
falla a propósito). Para traer lo nuevo:

```bash
git status                                  # lo tuyo, commiteado antes de empezar
git fetch upstream
git log --oneline HEAD..upstream/main       # qué trae
git merge upstream/main
```

Antes del merge, leé el `CHANGELOG.md` de la versión nueva (`git show upstream/main:CHANGELOG.md`).

**Qué es tuyo y qué es del estudio:**

| Tuyo: si hay conflicto, gana tu versión | Del estudio: tomá la nueva |
|---|---|
| `brand/` entero, `config.json` | `tools/`, `panel/`, `method/*.md`, `docs/` |
| Tus capacidades y `method/capacidades/` | Las capacidades que trae el estudio |
| `.mcp.json`, si armaste uno | `CLAUDE.md`, `README.md`, `GUIA.md`, `CHANGELOG.md`, `.env.example`, `pyproject.toml` |
| `.env` y `workspace/` | — (no se versionan: el merge no los toca) |

- **Conflicto en lo tuyo** (durante el merge, «ours» es tu versión):
  `git checkout --ours -- brand config.json`, `git add brand config.json` y `git commit`.
- **Claves nuevas en `config.json`**: mirá `git diff HEAD upstream/main -- config.json` y sumá a mano
  las que falten. Lo mismo con secciones nuevas en las plantillas de `brand/`.
- **Si cambiaste una capacidad del estudio** (con `/mejorar-capacidad`), un conflicto ahí es
  esperable: pedile a Claude «resolvé el conflicto de `<archivo>` conservando mi cambio y sumando lo
  nuevo».
- **Después del merge**: `uv sync --inexact` (o `pip install -e .`) si cambió `pyproject.toml`;
  `npm --prefix panel ci` y `npm --prefix panel run build` si cambió el panel (o pedile a Claude «abrí
  el panel», que lo recompila solo); si usás Codex, `python tools/setup/codex.py`, que pone al día
  sus copias de las capacidades; y `/chequeo`. Para subir lo tuyo: `python tools/setup/github.py
  push`.
- **Si tu copia vino de un ZIP** y el arranque no la pudo enganchar con la historia del estudio (lo
  dice al crear el repositorio), la primera actualización es `git merge upstream/main
  --allow-unrelated-histories`.

---

## 6. Si algo falla

**Primero, `/chequeo`.** Prueba la máquina de verdad (ffmpeg y sus filtros, el encoder, Python y sus
dependencias, Chromium, Node) y separa lo que se arregla con un comando de lo que te necesita.

| Lo que pasa | Por qué, y qué hacer |
|---|---|
| Claude no sabe la «clave del sistema» | Abriste Claude Code fuera de la raíz: cerralo y abrilo en la carpeta del repositorio |
| `/chequeo` avisa de una carpeta sincronizada | El repositorio está en OneDrive, iCloud, Dropbox o Google Drive: los videos pesan gigas y la sincronización traba los renders. Movelo a una carpeta común |
| Los clips o el video salen sin subtítulos, o con otra letra | A tu ffmpeg le falta libass o no encuentra la tipografía: `/chequeo` lo prueba e instala uno completo en `.tools/bin` |
| `python` no existe, o no encuentra ffmpeg después de instalar | La sesión no tiene `.venv` y `.tools/` en el PATH (el hook de inicio corre al abrir una sesión): abrí una sesión nueva de Claude. Mientras tanto, `.tools/bin/uv run python …` |
| En Windows, `sh` no existe o Claude usa PowerShell | Falta Git for Windows (trae Git Bash): `/chequeo` lo instala en tu usuario; después, cerrá la app de Claude y volvé a abrirla. Si la app no encuentra Git Bash, `CLAUDE_CODE_GIT_BASH_PATH` en la configuración de Claude Code |
| En Mac, una ventana de Apple pide instalar herramientas | Es git (las herramientas de desarrollo de Apple): tocá «Instalar», esperá y seguí |
| El login de GitHub dice que el código venció | El código dura quince minutos: `python tools/setup/github.py login start` de nuevo |
| Un `git push` a `upstream` falla | Es a propósito: tu trabajo va a tu repositorio (`github.py push`), nunca al del estudio |
| La primera transcripción tarda mucho | Baja el modelo de transcripción (cientos de megas) una sola vez. Sin placa NVIDIA, transcribe por CPU: más lento, mismo resultado para elegir |
| Ningún momento sirve para un clip | Ver «Qué momento sirve para un clip»: casi siempre es una grabación corta o muy general. Probá con una de diez minutos o más |
| `armar-clips` se niega a montar | Dice qué falta: el archivo de video, la marca de agua, o el link del video completo para la miniatura (que necesita `yt-dlp`, el extra `full`) |
| Las ediciones con tarjetas tardan o fallan al dibujar | HyperFrames usa tu Chrome o baja uno la primera vez; las tipografías del tema de partida se bajan de Google Fonts y necesitan red |
| El panel no arranca | `python tools/setup/panel.py start` dice por qué. Necesita Node 22.13 o superior (`/chequeo` lo instala en `.tools/node`). Si el puerto 3000 está ocupado, `--port 3100` ([`panel/LEEME.md`](panel/LEEME.md)) |
| El panel dice que no encuentra `claude` | La elección de momentos usa Claude Code en la terminal, que la app de escritorio no instala: `python tools/setup/install.py run --only claude` (el instalador oficial), y que tenga la sesión iniciada. Desde el chat, los clips se piden sin el panel |
| El panel dice que no encuentra `codex` | `config.json` dice `"assistant": "codex"` y la elección de momentos usa Codex en la terminal: instalalo y entrá con tu cuenta (sección 7), o pedí los clips en el chat. Si volviste a Claude: `python tools/setup/codex.py --assistant claude` |
| Codex no encuentra una capacidad, o corre una versión vieja | `python tools/setup/codex.py` vuelve a copiar las capacidades a `.agents/skills/` (sección 7) |
| YouTube: `NO_TOKENS` o `invalid_grant` | Falta autorizar, o venció la autorización (a los siete días con el cliente en modo de prueba): `/operar-auth-youtube` |
| GoHighLevel: sale con 3, o un 401/403 | Falta una clave, o el token no tiene los permisos: `/conectar`, bloque GoHighLevel |
| Claude pide permiso para un comando | Es un comando que `.claude/settings.json` no tiene permitido: leé qué hace antes de aceptar |
| Una capacidad no hace lo que dice su `SKILL.md` | Puede que tengas una skill personal con el mismo nombre en `~/.claude/skills/`: gana en silencio sobre la del estudio. `/chequeo` lo avisa |

Las capacidades largas tienen su propia tabla de problemas y una sección «Lo que todavía no está
verificado»: si una falla, el mensaje casi siempre dice qué falta.

---

## 7. Codex en vez de Claude

El estudio está hecho para Claude Code, y también anda en Codex. Abrís la carpeta del estudio en
Codex y escribís «empecemos»: Codex lee [`AGENTS.md`](AGENTS.md) (Claude Code lee `CLAUDE.md`), que
le dice que primero prepare el estudio para Codex, solo y sin preguntarte nada técnico, y que después
siga con el arranque como en Claude.

### La conversión: `tools/setup/codex.py`

- **Copia cada capacidad** de `.claude/skills/` a `.agents/skills/`, donde Codex busca las skills de
  un repositorio, con el frontmatter que pide (`name` y `description`) y los demás archivos tal cual.
  Son copias y no enlaces (en Windows, un enlace pide el modo desarrollador), y no se versionan: el
  original sigue en `.claude/`.
- **Convierte los dos roles** (`investigar-yt-tema`, `generar-yt-video`) en skills con el mismo
  nombre: en Codex corren en la conversación, con tus aprobaciones.
- **Anota `"assistant": "codex"`** en `config.json`. El panel lo lee para elegir los momentos de los
  clips con Codex.

Correrla de nuevo pone al día las copias (después de traer una actualización, o de crear o cambiar una
capacidad) y borra las de capacidades que ya no existen. `--check` dice si está al día sin tocar nada,
y `/chequeo` lo informa. Nunca toca una skill de `.agents/skills/` que no generó, y frena si alguien
editó una copia a mano: los cambios van en el original (`--force` pisa la copia). Corrida desde Claude
Code, no cambia el asistente; `--assistant codex` o `--assistant claude` lo eligen a mano.

### Qué cambia en Codex

| En Claude Code | En Codex |
|---|---|
| `CLAUDE.md` | `AGENTS.md`, que le pide a Codex leer `CLAUDE.md` entero y dice qué cambia |
| `/<capacidad>` | `$<capacidad>`, o pedirla en palabras |
| Los agents (`claude --agent generar-yt-video "<pieza>"`) | Skills con el mismo nombre, en la misma conversación |
| Los permisos de `.claude/settings.json`: qué comandos corren sin preguntar, `.env` bloqueado | No se traducen. Mandan el sandbox de Codex y sus aprobaciones: Codex puede pedirte aprobar un comando o el acceso a la red (las instalaciones lo necesitan). Que no lea `.env` lo dice `AGENTS.md`; ninguna regla lo bloquea |
| El hook de inicio que pone `.venv` y `.tools/` primero en el PATH | Codex tiene hooks, pero no pueden cambiar el PATH de los comandos, y los de un proyecto piden que los apruebes antes. El estudio no los usa: los motores y el panel encuentran solos ffmpeg y Node en `.tools/`, el chequeo se pasa solo al Python de `.venv`, y `AGENTS.md` le dice a Codex que llame al Python del estudio por su ruta. `python tools/setup/codex.py --check` lista las rutas de esta máquina |
| El panel elige los momentos con `claude -p`, sellado | Con `codex exec`: solo lectura, sin ejecutar comandos ni buscar en la web, sin tu `config.toml` de Codex, en una carpeta temporal y con tu sesión guardada (`panel/lib/codex.ts`) |

### Qué hace falta

La app de Codex (o su CLI) con una cuenta que lo incluya. Para el botón «Hacer los clips» del panel,
además, el comando `codex` en la terminal con tu sesión iniciada, que se instala siguiendo la
documentación oficial de Codex; sin él, los clips se piden en el chat.

Codex acorta las descripciones de las skills cuando hay muchas: las del estudio ponen sus
disparadores al principio para que igual las encuentre. Si una no aparece, Codex lee su `SKILL.md` de
`.claude/skills/` (lo dice `AGENTS.md`).

**Para volver a Claude**, abrí la carpeta en la app de Claude y pedí que vuelva el asistente a Claude
(`python tools/setup/codex.py --assistant claude`). Las copias de `.agents/skills/` no le molestan.
