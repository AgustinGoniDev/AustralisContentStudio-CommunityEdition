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
