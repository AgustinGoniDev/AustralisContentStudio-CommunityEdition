# Cambios

Este archivo registra los cambios de cada versión. El formato sigue
[Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) y las versiones siguen
[Semantic Versioning](https://semver.org/lang/es/).

## [0.2.0] - 2026-11-28

Cero fricción para quien no usa nunca una terminal: todo pasa en la app de Claude (o en la de
Codex), y el asistente hace los pasos técnicos con un sí de la persona. Probado en Windows; ver «Sin
probar», sobre todo Codex, que no se probó con Codex real.

### Agregado

- **Instalación sin contraseña** (`chequeo`, con un solo sí): `tools/setup/bootstrap.sh` deja uv, un
  Python 3.12 propio y las dependencias; `tools/setup/install.py` agrega ffmpeg y ffprobe estáticos
  con libass, Node.js y la GitHub CLI en `.tools/`, el Chromium de Playwright, git (la ventana de
  Apple en Mac, winget en el usuario en Windows) y, a pedido, Claude Code en la terminal y las
  librerías de CUDA. Versión fija y sha256 verificado en cada descarga (`tools/setup/downloads.json`).
- **El PATH del estudio**: un hook de inicio de sesión pone `.venv` y `.tools/` primero en los
  comandos que corre Claude; `studio_config.py` y el panel buscan primero en `.tools/`.
- **El arranque aprende de los archivos de la persona**: le abre `brand/sources/` en el Finder o el
  Explorador, lee lo que suelta y los links que pega, escribe borradores, muestra un resumen corto y
  pregunta solo lo que falta. Nada entra a `brand/` sin su sí. La entrevista queda para cuando no hay
  archivos.
- **Su propio repositorio** (`tools/setup/github.py`): el repositorio del estudio pasa a `upstream` sin
  push; una copia bajada como ZIP se convierte en repositorio; el login de GitHub por el navegador con
  un código de un solo uso, en segundo plano; el repositorio privado de la persona como `origin`; y un
  `push` que se niega a empujar al estudio.
- `tools/setup/opener.py` abre carpetas, archivos y links con la app del sistema;
  `tools/setup/panel.py` levanta el panel en segundo plano y abre el navegador.
- `docs/bienvenida.md`, el mensaje para quien recibe el estudio, y `docs/para-quien-comparte.md`, el
  riesgo del permiso de escritura de un colaborador y cómo cerrarlo.
- **El feedback de la persona sobre cualquier pieza.** Lo que dice en el chat de una edición, un reel,
  un guion, un email o un carrusel («el subtítulo es muy grande») queda al lado de la pieza
  (`feedback.jsonl`, con la forma de `docs/workspace.md`), la pieza se rehace con ese cambio y, si se
  repite o la persona lo pide, el sistema ofrece volverlo una regla de `brand/reglas.md` o un cambio de
  la capacidad con `mejorar-capacidad`, que se aplica solo con su sí. `CLAUDE.md` le dice que lo haga
  sin que se lo pidan. `tools/content/feedback.py` suma `anotar`, `actualizar` y `piezas`.
- **Codex.** `AGENTS.md` en la raíz: si lo lee Codex, prepara el estudio solo y sigue con el arranque
  como lo dice `CLAUDE.md`, con las equivalencias de lo que cambia. `tools/setup/codex.py` copia las
  capacidades a `.agents/skills/` con el frontmatter que pide Codex, convierte los dos agents en skills
  y anota `"assistant": "codex"` en `config.json`; es idempotente, pone al día las copias después de una
  actualización, no toca skills que no generó, frena ante una copia editada a mano y tiene `--check`,
  que `/chequeo` informa. Corrido desde Claude Code no cambia el asistente.
- **El panel elige los momentos con el asistente de `config.json`** (`panel/lib/asistente.ts`):
  `claude`, la llamada sellada de siempre, o `codex`, con `codex exec` en solo lectura, sin ejecutar
  comandos ni buscar en la web, sin la configuración del usuario y con la entrada por stdin. Los dos
  devuelven el mismo texto y fallan con el mismo error; la construcción de los argumentos de los dos
  tiene pruebas, y una corrida de punta a punta contra un CLI simulado (por un `.cmd` en Windows).

### Cambiado

- El README no tiene comandos: los de instalación a mano pasaron a `GUIA.md`, sección 4.
- `/chequeo` da como arreglo el instalador, no comandos de Homebrew o winget, y en Mac revisa git sin
  abrir la ventana de Apple.
- `pyproject.toml` fija en `[tool.uv]` que el extra `gpu` resuelva versiones con ruedas de Windows.
- **La nota de un clip ya no se pierde**: el veredicto que se reemplaza (al rehacer el clip o al
  cambiar de opinión) pasa al historial del clip con su nota, y `feedback.py clips` y
  `mejorar-capacidad` lo leen.
- `/chequeo` se pasa solo al Python de `.venv` cuando lo corre otro (Codex, una terminal propia) e
  informa el CLI del asistente que usa el panel (`claude` o `codex`) y el estado de las skills de
  Codex. Si no encuentra `claude` en el PATH, el panel lo busca donde lo deja el instalador oficial.
- Los textos del panel ya no mandan a «Claude Code»: dicen qué pedir en el chat del estudio.

### Sin probar

- macOS: el instalador entero (uv, el ffmpeg de Martin Riedl, Node, la ventana de las herramientas de
  Apple), el hook de inicio en zsh y el login de GitHub con la persona.
- Windows sin Git for Windows (la app con PowerShell) y la instalación de Git for Windows con winget.
- Crear un repositorio real en GitHub y el primer push (probado con un `gh` falso y repositorios
  locales).
- **Codex: sin probar con Codex real.** No estaba instalado en la máquina de prueba. La conversión se
  verificó contra la documentación oficial de Codex (dónde busca las skills de un repositorio, el
  frontmatter, `AGENTS.md`, `codex exec` y sus banderas, los hooks) y de forma estructural: las 29
  skills generadas se leen como YAML válido con solo `name` y `description`, y sus archivos coinciden
  byte a byte con los originales. `codex exec` desde el panel se probó contra un CLI simulado. Falta:
  que Codex cargue las skills de `.agents/skills/`, una corrida real de `codex exec` con una cuenta, el
  arranque entero en la app de Codex y Codex en macOS.
- Una sesión real en la que la persona da feedback sobre una pieza y el sistema lo registra, la
  rehace y ofrece la regla: se probaron las herramientas, no la conversación.

## [0.1.0] - 2026-11-27

La primera versión. Probada en Windows con una placa NVIDIA; ver «Sin probar» antes de usarla en una
Mac o contra una cuenta real.

### Agregado

**Puesta en marcha**
- `chequeo`: prueba real del entorno en macOS y Windows (Python y sus dependencias, ffmpeg con los
  filtros que usan los motores, el encoder por plataforma, la GPU, Node, Playwright con Chromium, el
  Chrome de las ediciones con tarjetas y git) y de los riesgos que rompen en silencio (el remoto
  original, skills personales con el mismo nombre, una carpeta sincronizada, Claude Code abierto
  fuera de la raíz). Responde LISTO, CON AVISOS o BLOQUEADO.
- `arranque`: la entrevista de marca en seis áreas, de a una pregunta, que retoma desde
  `workspace/arranque.md` y cierra con los clips de un video propio.
- `conectar`: YouTube (con la guía del cliente OAuth de Google Cloud), GoHighLevel y OpenAI, por
  bloques y con una prueba real cada uno. Las claves viven en `.env`, que Claude no lee.
- `tools/setup/`: el chequeo (`check.py`), la revisión de la marca y la paleta desde tres o cuatro
  colores (`brand_check.py`) y el estado de las conexiones sin mostrar valores (`connections.py`).

**La marca de la persona**
- `brand/`: `brand.json` (nombre, colores, subtítulos, tipografías, logo, isotipo, marca de agua y
  vocabulario, con la paleta de Australis como tema de partida), `llamados.json`, `glosario.json`,
  `reglas.md` y las plantillas de `perfil.md`, `avatar.md`, `voz.md`, `temas.md`, `canales.md` y
  `casos.md`, con su estado en el encabezado.
- El tema visual (`tools/theme/theme.py`): `brand.json` en variables CSS y tipografías para todas las
  piezas en HTML; `apply` actualiza una pieza ya hecha. `brand/fonts/` para las tipografías propias.
- `config.json` para lo que no es secreto (idioma, zona horaria, carpetas, UTM, la vara de los
  outliers, el largo de los reels, los días de lectura) y `tools/studio_config.py`, el único lugar
  que lo lee.

**Clips y edición**
- `sacar-clips` y `armar-clips`: los momentos que se sostienen solos, con criterios escritos, y el
  montaje vertical con subtítulos, título, marca de agua y la caja del llamado.
- `editar-yt-low` y `editar-reel-low`: cortes, audio limpio y nivelado y subtítulos.
- `editar-yt-mid` y `editar-reel-mid`: además, tarjetas y gráficos animados con la marca, anclados a
  las palabras (HyperFrames, con GSAP local y efectos de sonido CC0).
- `armar-presentacion-yt` (el deck para mostrar en cámara), `armar-presentacion-canvas` (el tablero)
  y `armar-carrusel` (nueve láminas en PNG).
- El encoder elegido por plataforma (VideoToolbox en macOS, NVENC con NVIDIA, libx264 de respaldo) y
  la transcripción con faster-whisper (CUDA opcional, CPU con int8).

**YouTube y distribución**
- El método de producción en `method/`: el video de YouTube en dos ramas (outlier y servicio), los
  reels nativos y el email de cada video.
- El agente `investigar-yt-tema` con el motor de outliers (15 idiomas, sin API) y la extensión de
  Chrome Radar; `planificar-semana-youtube`; el agente `generar-yt-video` (ángulo, packaging, guion y
  chequeos, con aprobación en cada paso).
- `publicar-yt-video` con el generador local de links con UTM y `tools/youtube-channel-admin/`
  (OAuth, métricas, transcripción y publicación por partes, que simula por defecto);
  `analizar-yt-video`, `youtube-transcript`, `obtener-transcript-canal-youtube` y
  `operar-auth-youtube`.
- `generar-ig-reel`, `escribir-email`, `crear-post-linkedin`, `generar-yt-guia`,
  `capturar-observaciones` y `generar-imagen` (opcional, con la API de OpenAI).
- Las piezas y el inventario como archivos de `workspace/`, con su formato en `docs/workspace.md` y
  su herramienta, `tools/content/records.py`.

**El panel**
- `panel/` (Next.js, SQLite en `workspace/panel.db`, solo en `127.0.0.1`): Clips corre los pasos de
  `sacar-clips` y `armar-clips` sobre una grabación, con la skill entera y las reglas `[clips]`;
  el editor corrige, rehace y aprueba o descarta cada clip atado a su render; Publicar programa los
  aprobados en TikTok, YouTube Shorts e Instagram por GoHighLevel, con ensayo y una reserva por red;
  Calendario muestra lo programado. Si la elección no encuentra momentos, el editor dice por qué.
- `tools/ghl/ghl.py`: `probar`, `social cuentas | listar | programados | publicar` y `media subir`,
  con ensayo por defecto.

**Para modificarlo**
- `GUIA.md`: cómo está armado, el recorrido de punta a punta, dónde se cambia cada cosa, cómo se
  traen las actualizaciones y qué hacer si algo falla.
- `capacidad`: baja el proceso real de la persona y genera una capacidad nueva, con la nota del
  proceso en `method/capacidades/`.
- `mejorar-capacidad`: propone un cambio a una skill o una regla de `brand/reglas.md` con la
  evidencia de su uso; `tools/content/feedback.py` lee los veredictos del panel y los momentos
  sacados del plan.
- `agregar-conexion`: suma un servicio por el camino más barato (CLI, script o MCP), con la clave en
  `.env`, su bloque en `/conectar` y su estado en `/chequeo`.

### Sin probar

- **macOS entero.** VideoToolbox (la prueba, la calidad, que se pasa de la escala de CRF sin medir, y
  la caída en una Mac Intel), la transcripción por CPU, Playwright y HyperFrames, la búsqueda de
  Chrome en `/Applications`, `node:sqlite` y los grupos de procesos del panel, `python3`, la
  detección de iCloud, si el ffmpeg de Homebrew trae libass y las reglas de permiso.
- **GoHighLevel con una cuenta real.** Ninguna publicación real desde el panel, en ninguna red.
  Instagram por GoHighLevel (`--tipo reel`) nunca se confirmó; `social listar` y `media subir`
  tampoco corrieron contra una cuenta.
- **YouTube con OAuth real.** La autorización con un cliente propio, `fetch-metrics.js` y
  `fetch-transcript.js` contra un canal, y una publicación real (`--apply`).
- **La entrevista de `/arranque` con una persona.** Se probaron sus herramientas, no la
  conversación.
- Además: aprobar cortes de palabras con `borrador.py`, `entregar.py`, `huecos.py` y `animar.py` de
  `tools/presentacion/`; un zócalo con isotipo en video; el tablero con video o imagen; cancelar una
  corrida del panel.

### Próximo

- `armar-trailer-yt`, el tráiler de un video de YouTube para Instagram. El motor (`tools/trailer/`)
  ya viaja porque lo usa la edición de reels.
- El nivel Tarjetas de `armar-clips`: el motor (`tools/clips/edicion.py`) está, falta probarlo y que
  la huella de un clip sume las tipografías y el color `danger`.
- Las ediciones de nivel `full` (dopamínica).
- Dibujar sin red: empaquetar las cuatro familias del tema de partida y usar GSAP local en
  `tools/presentacion/catalogo.py`.
- Que `brand_check.py` avise cuando se cambia el acento y sus tonos derivados quedan del tema de
  partida.
