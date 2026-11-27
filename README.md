# Australis Content Studio — Community Edition

> Borrador. Se completa en cada fase de construcción.

Un estudio de contenido que corre adentro de Claude Code. Le pasás la grabación de un video largo y
te devuelve los clips verticales con subtítulos, título y cierre; te edita el video de YouTube y los
reels con el audio limpio y nivelado; y deja cada pieza en una carpeta para que decidas qué sale.
Todo con tu marca: tus colores, tu voz, tus temas.

## Qué necesitás

- [Claude Code](https://claude.com/claude-code)
- Python 3.10 o superior, y [`uv`](https://docs.astral.sh/uv/) (recomendado) o `pip`
- `ffmpeg` y `ffprobe`, compilados con libass (en Mac, `brew install ffmpeg`; en Windows,
  `winget install Gyan.FFmpeg`). Si `/chequeo` dice que a tu ffmpeg le faltan filtros, te dice
  también cómo conseguir una compilación completa.
- git
- Node.js 22.13 o superior, para conectar YouTube, el panel, las ediciones con tarjetas y el tablero
- Google Chrome, para las ediciones con tarjetas (si no está, se baja un navegador propio la primera
  vez)

Funciona en macOS (la plataforma principal, Apple Silicon) y en Windows. Con una placa NVIDIA en
Windows, el video se codifica por GPU; en Mac, con VideoToolbox. Sin ninguna de las dos, cae a
`libx264`, que tarda más y da el mismo resultado.

## Cómo arrancar, en tres pasos

**1. Cloná el repositorio e instalá las dependencias.**

```bash
git clone <url-de-este-repositorio> content-studio
cd content-studio
git remote rename origin upstream   # así no empujás tu trabajo acá, y podés traer actualizaciones
```

Con `uv`:

```bash
uv sync
uv run playwright install chromium
```

O con `venv` y `pip`:

```bash
python -m venv .venv
source .venv/bin/activate           # en Windows: .venv\Scripts\activate
pip install -e .
playwright install chromium
```

Con una placa NVIDIA en Windows, para transcribir por GPU: `uv sync --extra gpu` o
`pip install -e ".[gpu]"`. Para bajar videos de YouTube: `--extra full` o `".[full]"`. Para
generar imágenes con OpenAI: `--extra images` o `".[images]"`.

**2. Abrí Claude Code en la raíz del repositorio.** Siempre ahí: los permisos y las reglas del
estudio son de esta carpeta. Con `venv`, desde la terminal donde lo activaste.

```bash
claude
```

**3. Corré `/chequeo` y después `/arranque`.**

```
/chequeo     revisa tu máquina de verdad y te dice qué falta, y si se arregla con un comando
/arranque    la entrevista de marca, y tus primeros clips
```

## Qué pasa en el arranque

Alrededor de una hora, en una sentada o en varias. **Podés cortar cuando quieras**: el estudio
anota dónde quedaste y, la próxima vez que corrés `/arranque`, retoma ahí sin repetir nada.

**Te entrevista sobre tu marca**, una pregunta por vez, como una conversación: quién sos y qué
vendés, a quién le hablás, cómo hablás, de qué temas, tu identidad visual y tus canales. Lo que no
sepas se anota como pendiente; nada se inventa. Al cerrar cada tema, ves el archivo que se escribió.

**Termina con tus primeros clips**, de un video tuyo, con tus colores y tu marca de agua. Antes de
renderizar te muestra qué momentos eligió y por qué, para que decidas.

Lo que queda:

```
brand/
├── perfil.md       quién sos, qué vendés, qué defendés
├── avatar.md       a quién le hablás: su dolor, sus objeciones, cómo habla
├── voz.md          cómo hablás, y lo que nunca
├── temas.md        tus temas, con las claves para buscar videos de referencia
├── canales.md      dónde publicás, cada cuánto y qué le pedís a quien te ve
├── brand.json      tus colores, tu tipografía, tu logo y tu marca de agua
├── llamados.json   la palabra que pide comentar cada clip
├── glosario.json   lo que la transcripción escribe mal, corregido
├── reglas.md       las reglas que fijás para tu contenido
└── casos.md        los casos de tus clientes, sin nombres (lo completás cuando tengas uno)
```

Todo es texto en tu repositorio: se lee sin este sistema y es tuyo.

## Después del arranque: la semana de YouTube

El estudio trae el método completo para producir videos de YouTube (`method/`), con capacidades
para cada paso: buscar videos que le ganaron a su canal sobre tus temas (`investigar-yt-tema`, en 15
idiomas y sin API), planificar la semana (`planificar-semana-youtube`), producir el guion paso a paso
con tu aprobación (`claude --agent generar-yt-video`), armar la presentación que mostrás en cámara
(`armar-presentacion-yt` o, como tablero, `armar-presentacion-canvas`), editar (`editar-yt-mid` para
la presentación, con tarjetas animadas; `editar-yt-low` para el cuerpo) y publicar la descripción, los links con UTM y los capítulos en tu canal (`publicar-yt-video`). Después, el
email, el post de LinkedIn, los clips, los reels (`editar-reel-low`, o `editar-reel-mid` con
tarjetas, el texto del gancho y la placa final) y los carruseles (`armar-carrusel`). Las piezas de la semana quedan en
`workspace/piezas.json`; nada se publica sin tu sí.

**El panel**, para revisar los clips en una pantalla, aprobarlos y programarlos: `npm --prefix panel install`
y `npm --prefix panel run build` la primera vez, `npm --prefix panel run start` después, y abrís
`http://127.0.0.1:3000` (detalle en `panel/LEEME.md`).

## Conexiones (opcionales)

`/conectar` conecta, de a una y con una prueba real cada una:

- **YouTube**, con un cliente OAuth tuyo de Google Cloud (te guía paso a paso): para publicar y
  medir los videos de tu canal.
- **GoHighLevel**: para publicar o programar los clips en TikTok, YouTube Shorts e Instagram desde el
  panel.
- **OpenAI**: para generar imágenes, con costo por uso.

Sin ninguna, los clips y la edición andan igual. Las claves van en `.env`, que pegás vos en el editor:
el estudio nunca te las pide en el chat ni las lee.

## Configuración

- **`config.json`** guarda lo que no es secreto: el idioma (`language`), la zona horaria
  (`timezone`), las carpetas de esta máquina (`folders`) y los UTM (`utm`). Las rutas relativas se
  resuelven desde la raíz del repositorio. El arranque completa lo que haga falta.
  - `folders.recordings`: donde tu programa de grabación deja los videos.
  - `folders.edited`: donde se entrega el video de YouTube terminado.
  - `folders.music`: tu biblioteca de música con licencia, para los reels y los clips (opcional).
  - `folders.clips_source`: donde están las grabaciones verticales de las que salen los clips
    (opcional).
  - `layout.camera_column`: la columna de la cámara en la escena dividida, en píxeles de un cuadro
    del ancho indicado (`[desde, ancho]`). La usan los subtítulos en formato `16:9-columna`.
  - `utm`: los links de tus videos. `destinations` lleva un destino por cada lugar al que llevás a
    la gente (tu web, tu recurso), con su link y su llamado; `source` y `medium` son los UTM fijos.
    `publicar-yt-video` te los pide la primera vez.
  - `outliers`: la vara de un video de referencia (vistas, minutos, mediana del canal, múltiplo).
  - `reels`: el ritmo de habla y el largo de un reel nativo.
  - `reading_days`: a cuántos días de publicada se lee cada pieza.
- **`.env`** guarda las claves. `/conectar` lo crea desde `.env.example`; completá solo lo que uses.
- **`brand/brand.json`** guarda tu marca. Arranca con la paleta de Australis como tema de partida, y
  el arranque la reemplaza por la tuya. Todo lo que se diseña sale de ahí: los subtítulos, las
  tarjetas animadas, las presentaciones, el tablero y el carrusel toman tus colores, tus tipografías
  y tu logo. Para sumar una tipografía propia, `brand/fonts/LEEME.md`.

No guardes el repositorio en una carpeta sincronizada (OneDrive, iCloud, Dropbox, Google Drive): los
videos y los renders pesan gigas. `/chequeo` te avisa si lo está.

## Si algo falla

Corré `/chequeo`. Prueba la máquina de verdad y te dice qué falta.

## Créditos

Australis Content Studio es un sistema de Australis AI, creado por
Agustín Goni. Licencia MIT: ver `LICENSE`.

Usa software y modelos de terceros con sus propias licencias; cada carpeta que los trae tiene su
`THIRD_PARTY.md` o su `LEEME.md` con el origen y la licencia.
