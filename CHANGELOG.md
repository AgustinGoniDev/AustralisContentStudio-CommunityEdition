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
