# Australis Content Studio — Community Edition

Un estudio de contenido que corre adentro de Claude Code. Le pasás la grabación de un video largo y
te devuelve los clips verticales con subtítulos, título y cierre; te edita el video de YouTube y los
reels con el audio limpio y nivelado; te ayuda a investigar, planificar y guionar la semana; y deja
cada pieza en una carpeta para que decidas qué sale. Todo con tu marca: tus colores, tu voz, tus
temas.

## Qué trae

- **Clips de un video largo.** Elige los momentos que se sostienen solos, con criterios escritos y
  revisables, y los monta en vertical con subtítulos, título, marca de agua y un llamado a comentar.
- **Edición de video.** El video de YouTube y los reels, en dos niveles: el simple (cortes, audio
  limpio y nivelado, subtítulos) y el de tarjetas (además, gráficos animados con tu marca, anclados a
  lo que decís).
- **La semana de YouTube.** Busca videos que le ganaron a su canal sobre tus temas (en 15 idiomas y
  sin API), planifica, produce el guion paso a paso con tu aprobación, arma la presentación que
  mostrás en cámara y prepara la publicación con links con UTM y capítulos.
- **Distribución.** El email de cada video, posts de LinkedIn, carruseles de Instagram, guiones de
  reels y guías descargables, como borradores.
- **Un panel local** para revisar los clips en una pantalla, aprobarlos o descartarlos y programarlos
  en TikTok, YouTube Shorts e Instagram con GoHighLevel (opcional).
- **Tu marca en el repositorio.** Una entrevista escribe tu perfil, tu público, tu voz, tus temas y
  tu identidad visual en `brand/`, y todo lo que se produce sale de ahí.
- **Herramientas para hacerlo tuyo.** `/capacidad` convierte un proceso que hacés a mano en una
  capacidad nueva; `/mejorar-capacidad` ajusta una con la evidencia de su uso; `/agregar-conexion`
  suma un servicio.

Nada se publica solo: las capacidades redactan, editan y dejan archivos; qué sale y cuándo lo decidís
vos.

## Qué necesitás

- [Claude Code](https://claude.com/claude-code), con tu sesión iniciada
- Python 3.10 o superior, y [`uv`](https://docs.astral.sh/uv/) (recomendado) o `pip`
- `ffmpeg` y `ffprobe`, compilados con libass (en Mac, `brew install ffmpeg`; en Windows,
  `winget install Gyan.FFmpeg`). Si `/chequeo` dice que a tu ffmpeg le faltan filtros, te dice
  también cómo conseguir una compilación completa.
- git
- Node.js 22.13 o superior, para el panel, conectar YouTube, las ediciones con tarjetas y el tablero
- Google Chrome, para las ediciones con tarjetas (si no está, se baja un navegador propio la primera
  vez)

**Funciona en macOS (Apple Silicon) y en Windows.** Con una placa NVIDIA en Windows, el video se
codifica y se transcribe por GPU; en Mac, se codifica con VideoToolbox y se transcribe por CPU. Sin
ninguna de las dos, cae a `libx264`, que tarda más y da el mismo resultado.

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

Extras opcionales: con una placa NVIDIA en Windows, para transcribir por GPU, `uv sync --extra gpu`
o `pip install -e ".[gpu]"`; para bajar videos de YouTube, `full`; para generar imágenes con OpenAI,
`images`.

No lo clones dentro de una carpeta sincronizada (OneDrive, iCloud, Dropbox, Google Drive): los videos
y los renders pesan gigas.

**2. Abrí Claude Code en la raíz del repositorio.** Siempre ahí: los permisos y las reglas del
estudio son de esta carpeta. Con `venv`, desde la terminal donde lo activaste.

```bash
claude
```

**3. Corré `/chequeo` y después `/arranque`.**

```
/chequeo     revisa tu máquina de verdad y te dice qué falta, y si se arregla con un comando
/arranque    la entrevista de marca, y tus primeros clips
/conectar    opcional: YouTube, GoHighLevel u OpenAI, uno por vez y con una prueba real
```

## Qué pasa en el arranque

Alrededor de una hora, en una sentada o en varias. **Podés cortar cuando quieras**: el estudio
anota dónde quedaste y, la próxima vez que corrés `/arranque`, retoma ahí sin repetir nada.

**Te entrevista sobre tu marca**, una pregunta por vez, como una conversación: quién sos y qué
vendés, a quién le hablás, cómo hablás, de qué temas, tu identidad visual y tus canales. Lo que no
sepas se anota como pendiente; nada se inventa. Al cerrar cada tema, ves el archivo que se escribió.

**Termina con tus primeros clips**, de un video tuyo, con tus colores y tu marca de agua. Tené a
mano una grabación de **diez minutos o más**, sin subtítulos quemados: los criterios esperan un
momento que se sostenga solo cada tres minutos, y una grabación de uno o dos minutos suele no dar
ninguno. Antes de renderizar te muestra qué momentos eligió y por qué, para que decidas.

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

## Después del arranque

Pedí lo que necesitás en palabras: «sacá clips de este video», «editá el reel», «planificá la semana
de YouTube», «escribí el mail del video». La tabla «Te piden… → capacidad» de `CLAUDE.md` dice qué
capacidad responde a cada pedido.

**[`GUIA.md`](GUIA.md)** cuenta cómo está armado el estudio, el recorrido de punta a punta (investigar,
planificar, guionar, grabar, editar, clips, publicar y medir) y dónde se cambia cada cosa: la marca,
la voz, el estilo de edición, las reglas, los umbrales, una conexión o una capacidad nueva. También,
cómo traer las actualizaciones y qué hacer si algo falla.

## El panel

Una página local para trabajar los clips sin escribir comandos: elegís una grabación, el panel saca
los clips con los mismos criterios que Claude Code, los mirás uno por uno, los aprobás o descartás y,
si conectaste GoHighLevel, los programás. Un calendario muestra lo programado.

```bash
npm --prefix panel install          # la primera vez
npm --prefix panel run build        # la primera vez, y después de cada actualización
npm --prefix panel run start
```

Abrís `http://127.0.0.1:3000`. Corre solo en tu computadora, sin cuenta ni login. El detalle de cada
pantalla, en [`panel/LEEME.md`](panel/LEEME.md).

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

- **`config.json`** guarda lo que no es secreto. Las rutas relativas se resuelven desde la raíz del
  repositorio. El arranque completa lo que haga falta.
  - `language` y `timezone`: el idioma de la transcripción y de los textos, y la hora de lo que se
    programa.
  - `folders.recordings`: donde tu programa de grabación deja los videos.
  - `folders.clips_source`: donde están las grabaciones verticales de las que salen los clips
    (opcional).
  - `folders.edited`: donde se entrega el video de YouTube terminado.
  - `folders.music`: tu biblioteca de música con licencia, para los reels y los clips (opcional).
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
  el arranque la reemplaza por la tuya. Los subtítulos, las tarjetas animadas, las presentaciones, el
  tablero y el carrusel toman tus colores, tus tipografías y tu logo.

## Si algo falla

Corré `/chequeo`. Prueba la máquina de verdad y te dice qué falta. Los problemas comunes y su arreglo
están al final de [`GUIA.md`](GUIA.md#5-si-algo-falla).

## Versión

`0.1.0`. Lo que trae cada versión y lo que todavía no está probado, en [`CHANGELOG.md`](CHANGELOG.md).

## Créditos

Australis Content Studio es un sistema de Australis AI, creado por Agustín Goni.

Usa software y modelos de terceros con sus propias licencias; cada carpeta que los trae tiene su
`THIRD_PARTY.md` o su `LEEME.md` con el origen y la licencia.

## Licencia

MIT. Ver [`LICENSE`](LICENSE).
