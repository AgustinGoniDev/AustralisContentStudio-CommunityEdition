# Cambios

Este archivo registra los cambios de cada versión. El formato sigue
[Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) y las versiones siguen
[Semantic Versioning](https://semver.org/lang/es/).

## [Sin publicar]

### Agregado

- Esqueleto del repositorio: estructura de carpetas, `CLAUDE.md`, configuración (`config.json`,
  `.env.example`), permisos de Claude Code y dependencias de Python.
- Capa de configuración (`tools/studio_config.py`): la raíz por el marcador `.studio-root`,
  `config.json`, `.env` y `brand/brand.json`.
- Marca de la persona en `brand/`: `brand.json` (con una paleta de partida),
  `llamados.json`, `glosario.json` y `reglas.md`.
- Motores de clips, edición, subtítulos y reels en `tools/`, con el encoder elegido por plataforma
  (VideoToolbox en macOS, NVENC en Windows, libx264 de respaldo) y el idioma de `config.json`.
- Capacidades `sacar-clips`, `armar-clips` (nivel simple), `editar-yt-low` y `editar-reel-low`.
- Onboarding: `chequeo` (prueba real del entorno en macOS y Windows, con el estado LISTO, CON
  AVISOS o BLOQUEADO), `arranque` (la entrevista de marca en seis áreas, que retoma desde
  `workspace/arranque.md` y cierra con los clips de un video propio) y `conectar` (YouTube,
  GoHighLevel y OpenAI por bloques, con la guía del cliente OAuth de Google Cloud).
- Herramientas del arranque en `tools/setup/`: `check.py` (el chequeo), `brand_check.py` (revisa
  `brand.json` y arma una paleta a partir de los colores base) y `connections.py` (qué claves tienen
  valor, sin mostrarlas, y la prueba de OpenAI).
- Plantillas de `brand/`: `perfil.md`, `avatar.md`, `voz.md`, `temas.md` y `canales.md`, con su
  estado en el encabezado (`status: template | draft | complete`).
- El método de producción en `method/`: un video de YouTube en dos ramas, outlier y servicio
  (`producir-video-youtube.md`), los reels nativos (`producir-reels.md`) y el email de cada video
  (`compartir-video-por-email.md` y `email.md`). La cadencia, los umbrales, los canales y las
  herramientas se leen de `brand/canales.md` y `config.json`.
- Investigación de YouTube: el agent `investigar-yt-tema`, con el motor de outliers
  (`tools/outliers/`, búsqueda en 15 idiomas sin API, con la vara en `config.json`) y la extensión de
  Chrome Radar (`tools/radar/`).
- Producción de YouTube: `planificar-semana-youtube` y el agent `generar-yt-video` (ángulo,
  packaging, guion, chequeos que frenan y brief de slides, con aprobación en cada paso).
- Publicación en YouTube: `publicar-yt-video`, con el generador local de links con UTM
  (`tools/utm/utm.py`, configurado en `config.json`) y la herramienta del canal propio
  (`tools/youtube-channel-admin/`: autorización OAuth, métricas, transcripción y aplicación de la
  publicación por partes, que simula por defecto).
- Capacidades de YouTube: `analizar-yt-video`, `youtube-transcript`, `obtener-transcript-canal-youtube`
  y `operar-auth-youtube`.
- Distribución y contenido: `generar-ig-reel`, `escribir-email`, `crear-post-linkedin`,
  `generar-yt-guia`, `capturar-observaciones` y `generar-imagen` (opcional, con la API de OpenAI).
- Las piezas y el inventario como archivos de `workspace/` (`piezas.json`, `inventario.json`), con
  su formato en `docs/workspace.md` y su herramienta, `tools/content/records.py`; además, el
  calendario de la semana (`semana.py`) y el largo de un reel (`duracion.py`).
- `brand/casos.md`, la plantilla de los casos de clientes para los videos de servicio, sin nombres.
- Dependencias: `youtube-transcript-api`, y el extra `images` (`openai`) para generar imágenes.
- El panel local (`panel/`, Next.js): la pantalla Clips corre los pasos de `sacar-clips` y
  `armar-clips` sobre una grabación de las carpetas de `config.json`, con los criterios de la skill y
  las reglas de `brand/reglas.md`; el editor de cada video corrige título, velocidad, llamado, marca
  de agua y valores del video, rehace un clip o todos, y aprueba o descarta cada clip atado a la
  huella de su render; Publicar programa o publica los clips aprobados en TikTok, YouTube Shorts e
  Instagram por GoHighLevel (Instagram sin probar con una cuenta real), con ensayo antes de cada
  envío y una reserva por red; Calendario muestra lo programado por semana o en lista. Guarda sus
  datos en SQLite (`workspace/panel.db`), escucha solo en `127.0.0.1` y corre en macOS y Windows.
  Cómo se usa: `panel/LEEME.md`.
- La herramienta de GoHighLevel (`tools/ghl/ghl.py`): `probar`, `social cuentas | listar |
  programados | publicar` y `media subir`, con ensayo por defecto y los códigos de salida 0, 1, 2, 3
  y 4. La zona horaria sale de `config.json`. Pruebas sin red en `tools/ghl/test_ghl.py`.
- Edición con tarjetas (nivel `mid`): `editar-yt-mid` (la presentación de un video, o un video con
  tarjetas, que después pega `editar-yt-low`) y `editar-reel-mid` (el reel con tarjetas, el texto del
  gancho y la placa final), con los motores `tools/motion/` (las tarjetas de los reels, con sus
  efectos de sonido CC0), el resto de `tools/animar/` (tarjetas, escenas y movimientos de cámara, con
  GSAP local) y de `tools/presentacion/`. Dibujan con HyperFrames (por `npx`, versión fijada) y el
  Chrome del sistema, que se busca según la plataforma.
- Piezas con diseño: `armar-presentacion-yt` (el deck HTML para mostrar en cámara, con su
  verificador opcional), `armar-presentacion-canvas` (el tablero) y `armar-carrusel` (nueve láminas
  exportadas a PNG, sin publicar).
- El tema visual de la marca (`tools/theme/theme.py`): convierte `brand/brand.json` en variables CSS
  (colores, ternas para transparencias, tonos derivados y familias) y en las tipografías de cada
  pieza; `apply` actualiza una pieza ya hecha cuando cambia la marca.
- `brand/fonts/` con su guía para sumar una tipografía propia, `brand/assets/iconos.svg` (íconos de
  trazo) y `brand/assets/logos.svg`, la biblioteca de logos que arranca vacía y llena a pedido
  `traer-logos.js`.

### Cambiado

- Las tipografías de `brand.json` llegan a los motores: `fonts.display_file` a los subtítulos, el
  título y la caja del llamado de los clips y la marca de agua; `fonts.titles`, `body`, `emphasis` y
  `mono` (con `fonts.files` para las propias) a las tarjetas, las presentaciones, el tablero y el
  carrusel. `logo` e `isotype` llegan a las piezas con diseño, que funcionan sin ellos.
  `watermark.icon` acepta `youtube`, `isotype`, `none` o una imagen. Con el tema de partida, la
  salida y las huellas de los clips no cambian.
- `/chequeo` dice con qué Chrome dibuja HyperFrames y prueba los subtítulos con la tipografía de la
  marca; `brand_check.py` revisa las tipografías, el ícono de la marca de agua y que el nombre de
  `fonts.display` coincida con su archivo.

- `config.json`: `utm` pasa a tener `destinations` y `own_domains` (sale `base_url`, que nada usaba),
  y se suman `outliers`, `reels` y `reading_days`.
- Dependencias: `requests` (GoHighLevel) y `tzdata` en Windows (la zona horaria de `config.json`).
- `/chequeo` avisa si falta `requests` y si Node es anterior a 22.13 (el panel).
- `brand/canales.md`: el formato de cada ángulo (palabra, idea, video de destino) y la sección de los
  bloques fijos de las descripciones de YouTube. `brand/reglas.md` suma los destinos `[email]` y
  `[linkedin]`.
