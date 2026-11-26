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

### Cambiado

- `config.json`: `utm` pasa a tener `destinations` y `own_domains` (sale `base_url`, que nada usaba),
  y se suman `outliers`, `reels` y `reading_days`.
- `brand/canales.md`: el formato de cada ángulo (palabra, idea, video de destino) y la sección de los
  bloques fijos de las descripciones de YouTube. `brand/reglas.md` suma los destinos `[email]` y
  `[linkedin]`.
