# Australis Content Studio — Community Edition

> Borrador. Se completa en cada fase de construcción.

Un estudio de contenido que corre adentro de Claude Code. Le pasás la grabación de un video largo y
te devuelve los clips verticales con subtítulos, título y cierre; te edita el video de YouTube y los
reels con el audio limpio y nivelado; y deja cada pieza en una carpeta para que decidas qué sale.
Todo con tu marca: tus colores, tu tipografía, tu voz.

## Qué necesitás

- [Claude Code](https://claude.com/claude-code)
- Python 3.10 o superior, y [`uv`](https://docs.astral.sh/uv/) (recomendado) o `pip`
- `ffmpeg` y `ffprobe` (en Mac, `brew install ffmpeg`; en Windows, `winget install Gyan.FFmpeg`)
- git

Funciona en macOS (la plataforma principal, Apple Silicon) y en Windows. Con una placa NVIDIA en
Windows, el video se codifica por GPU; en Mac, con VideoToolbox. Sin ninguna de las dos, cae a
`libx264`, que tarda más y da el mismo resultado.

## Cómo arrancar

```bash
git clone <url-de-este-repositorio> content-studio
cd content-studio
git remote rename origin upstream   # así podés traer actualizaciones más adelante
```

Instalá las dependencias de Python, con `uv`:

```bash
uv sync
uv run playwright install chromium
```

o con `venv` y `pip`:

```bash
python -m venv .venv
source .venv/bin/activate           # en Windows: .venv\Scripts\activate
pip install -e .
playwright install chromium
```

Con una placa NVIDIA en Windows, para transcribir por GPU: `pip install -e ".[gpu]"`. Para bajar
videos de YouTube: `pip install -e ".[full]"`.

Después abrí Claude Code en la raíz del repositorio:

```bash
claude
```

## Configuración

- **`config.json`** guarda lo que no es secreto: el idioma (`language`), la zona horaria
  (`timezone`), las carpetas de esta máquina (`folders`) y los UTM (`utm`). Las rutas relativas se
  resuelven desde la raíz del repositorio.
  - `folders.recordings`: donde tu programa de grabación deja los videos.
  - `folders.edited`: donde se entrega el video de YouTube terminado.
  - `folders.music`: tu biblioteca de música con licencia, para los reels y los clips (opcional).
  - `folders.clips_source`: donde están las grabaciones verticales de las que salen los clips
    (opcional).
  - `layout.camera_column`: la columna de la cámara en la escena dividida, en píxeles de un cuadro
    del ancho indicado (`[desde, ancho]`). La usan los subtítulos en formato `16:9-columna`.
- **`.env`** guarda las claves. Copiá `.env.example` como `.env` y completá solo lo que uses.
- **`brand/brand.json`** guarda tu marca. Arranca con la paleta de Australis como tema de partida.

## Créditos

Australis Content Studio es un sistema de Australis AI, creado por
Agustín Goni. Licencia MIT: ver `LICENSE`.

Usa software y modelos de terceros con sus propias licencias; cada carpeta que los trae tiene su
`THIRD_PARTY.md` o su `LEEME.md` con el origen y la licencia.
