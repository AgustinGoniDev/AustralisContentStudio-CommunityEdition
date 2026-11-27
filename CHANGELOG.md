# Cambios

Este archivo registra los cambios de cada versión. El formato sigue
[Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) y las versiones siguen
[Semantic Versioning](https://semver.org/lang/es/).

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
