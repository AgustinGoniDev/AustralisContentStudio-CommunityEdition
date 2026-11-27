---
name: armar-presentacion-canvas
description: "Trigger: armá el canvas del video, armá el tablero del video, mapa de la presentación, presentación en canvas, canvas YT, /armar-presentacion-canvas. Genera el tablero HTML de un solo archivo de un video, con los colores, las tipografías y el isotipo de brand/brand.json: un plano infinito con tarjetas posicionadas a mano, anotaciones y flechas, con cámara libre y un recorrido con las flechas del teclado, para mostrar en cámara cuando la idea tiene forma de grafo (paso 8 de method/producir-video-youtube.md). Lo deja como CANVAS-<slug>.html, con su archivo de datos, en la carpeta del video. NO es un deck lineal de slides (armar-presentacion-yt), ni un carrusel de Instagram (armar-carrusel)."
license: MIT
metadata:
  author: australis-ai
  version: "1.0"
---

# Armar el tablero de un video

Genera un **tablero**: un plano infinito en un solo archivo HTML, con tarjetas puestas en
coordenadas absolutas, anotaciones a mano alzada y flechas dibujadas entre puntos. Se muestra en
cámara detrás de quien presenta, igual que el deck, y en la escena vertical de OBS con la misma
ventana.

**No escribís HTML.** Escribís un archivo de datos con tarjetas, anotaciones y flechas; el builder
valida, resuelve los íconos y ensambla el archivo.

**No hay layout automático.** El motor no decide dónde va nada: cada pieza lleva su `en: [x, y]`.
Las posiciones del archivo son un punto de partida; el acomodado fino se hace arrastrando en el
browser y se guarda exportando con `E`.

**La marca sale de `brand/brand.json`.** El builder le pide a `tools/theme/theme.py` el bloque del
tema (las tipografías y los colores como variables CSS) y el isotipo, y los pega en el HTML; los
íconos y los logos son los de `brand/assets/`. Ningún color ni tipografía se escribe a mano en los
datos ni en el motor. Con la marca sin completar, el tablero sale con el tema de partida y sin
isotipo.

**La cámara es libre.** Arrastrar mueve, la rueda hace zoom, `0` encuadra todo. Además, `→` va a
la tarjeta siguiente y la encuadra sola: es un atajo arriba de la cámara libre, no un guion de
cámara. Entre paso y paso, quien presenta navega el plano mientras habla.

## Cuándo tablero y cuándo deck

Esta capacidad NO reemplaza a `armar-presentacion-yt`. Son dos formatos y se elige uno por video.

| La idea es… | Formato |
|---|---|
| Un sistema con partes conectadas, un flujo que se ramifica, una comparación de caminos | **tablero** |
| Una secuencia de afirmaciones, una lista de conceptos, un argumento lineal | **deck** (`armar-presentacion-yt`) |
| Necesita escenas animadas (ciclo, pipeline, contador, antes/después) | **deck**: el tablero no tiene la biblioteca de escenas |
| El video tiene 2-4 minutos con estructura y el resto es pantalla real | **tablero** solo para ese tramo |

Regla corta: **¿el contenido tiene forma de grafo? tablero. ¿es una secuencia? deck.**

## Qué necesita

- Node 22 (el builder) y el Python del estudio (el tema de la marca, por `tools/theme/theme.py`): el
  builder lo busca como el panel, primero `STUDIO_PYTHON`, después `.venv/`, `python3`, `python` y
  `py`.
- Un navegador para abrirlo. Las tipografías del tema de partida y la letra a mano de las
  anotaciones (Caveat) las baja de Google Fonts: el tablero las muestra con red. Una tipografía
  propia con su archivo en `brand/fonts/` viaja embebida.

## Antes de empezar

Leé `brand/reglas.md`: las reglas marcadas `[youtube]` o `[todo]` valen para esta capacidad, y si una
choca con lo que dice esta skill, gana la regla. Leé `brand/voz.md`.

## El archivo de datos

Un `.js` que exporta un objeto con cuatro claves, más dos opcionales. Esto es lo único que el motor
entiende.

```js
module.exports = {
  slug: 'llm-wiki',                    // nombra el archivo de salida y la clave de localStorage
  titulo: 'El LLM Wiki: una sola estructura',   // va al <title>

  tarjetas: [ /* … */ ],
  anotaciones: [ /* … */ ],
  flechas: [ /* … */ ],

  recorrido: [ /* ids de tarjeta */ ],  // opcional: el orden de las flechas del teclado
  area_segura: { /* … */ },             // opcional: dónde encuadra cada paso
  trazo_minimo: 3,                      // opcional: el grosor mínimo de las flechas al alejar
};
```

### `tarjetas`

| Campo | Obligatorio | Qué hace |
|---|---|---|
| `id` | **Sí** | Único en todo el tablero (comparte espacio con los de `anotaciones`). Es la clave con la que el motor guarda la posición |
| `en: [x, y]` | **Sí** | Coordenada absoluta en píxeles de mundo, esquina superior izquierda |
| `ancho` | No | Píxeles. Default `1400` |
| `superficie` | No | `'desnuda'` (sin fondo ni borde, para una apertura) o `'crema'` (fondo claro, texto oscuro). Sin valor, es la tarjeta oscura normal |
| `clase` | No | Una clase CSS extra, si hace falta algo puntual |
| `bloques` | No, pero una tarjeta vacía no muestra nada | La lista de bloques, en orden |

### Los bloques

Hay dieciocho: ocho de texto, ocho visuales y dos de medios (`imagen` y `video`). Cualquier otro
`tipo` corta el build con `bloque desconocido: "<tipo>"`.

**De texto.** Sin validación de campos, salvo el `icono` de `grilla`: si falta uno, el elemento sale
vacío.

| `tipo` | Campos | Qué es |
|---|---|---|
| `chapa` | `texto` | La etiqueta chica con el punto del acento. Sirve para numerar estaciones |
| `titular` | `texto`, `escala`, `eyebrow`, `rule` | El título. `escala` es `t-display`, `t-h1` (default), `t-h2` o `t-h3`. `rule: false` saca la barrita |
| `parrafo` | `texto` | Texto corrido, tono suave |
| `destacado` | `texto`, `color` | La caja con filo de color. `color`: `coral` o `arena`; sin valor va en el acento de la marca |
| `grilla` | `items`, `columnas` | Fichas. Cada item: `titulo`, `bajada`, `num`, `foco`, `icono`. `columnas` default: 2 si hay 2 items o menos, si no 3. Sin `num` se numera solo (`01`, `02`, …). Con `icono: 'i-…'`, el ícono de trazo va arriba del título en lugar del número |
| `numeros` | `izq`, `der` | La comparación de dos cifras. Cada lado: `rotulo`, `cifra`, `pie` |
| `tabla` | `filas` | Pares clave/valor con hairline. Cada fila: `clave`, `valor` |
| `lineas` | `items`, `casillero` | Líneas en monoespaciada, una por item. Para listas de archivos, wikilinks o capas. Con `casillero: true`, cada línea lleva al lado una caja vacía, para completar ("hacé tu cuenta") |

**Visuales.** Sus campos obligatorios se validan antes de escribir nada (ver "Qué valida el
builder"). Todo `icono` es un ícono de trazo de `brand/assets/iconos.svg` (`'i-database'`); todo
logo es un `'l-…'` de `brand/assets/logos.svg`. Alcanza con nombrarlo en los datos: el builder lo copia
solo al archivo.

| `tipo` | Obligatorios | Opcionales | Qué es |
|---|---|---|---|
| `cifra` | `valor`, `rotulo` | `color` | Un número grande con su rótulo chico abajo. El contraste de escala |
| `piramide` | `capas` (2 o más; cada una con `nombre`) | `foco`, `marco`, `cima`, `compacta`, `ancho`; por capa, `num`, `bajada` e `icono` | Trapecios apilados, de la cima a la base |
| `radial` | `centro.titulo`, `nodos` (3 a 6; cada uno con `titulo`) | `centro.icono`; por nodo, `bajada`, `icono`, `foco` | Un núcleo con los nodos repartidos alrededor y unidos por líneas |
| `flujo` | `pasos` (2 a 4; cada uno con `titulo`) | `columnas`, `foco`, `compacta`; por paso, `bajada`, `icono`, `futuro` | Cajas en fila unidas por flechas |
| `convergencia` | `origenes` (2 o 3, con `titulo`), `destino.titulo` | `color`; en cada caja, `bajada` e `icono`; en los orígenes, `chips` | Dos o tres orígenes arriba, un destino abajo, flechas que convergen |
| `logos` | `items` (ids `l-…`, o un archivo `{ src, alt }`) | `pie`; en un logo de archivo, `fondo` | Una fila de logos a color, todos del mismo tamaño visual |
| `ventana` | `titulo`, `etiqueta`, `filas` (cada una con `nombre`) | por fila, `hora`, `detalle`, `estado` y `color` | Una mini ventana de app con el chrome del deck |

#### `cifra`

```js
{ tipo: 'cifra', valor: '76', rotulo: 'conversaciones leídas' }
```

La familia de títulos a 900, en el acento de la marca, a 176px. `color`: `coral`, `arena` o `ambar`. **Dos o más
`cifra` seguidas van en una sola fila**, separadas por hairlines y a 150px: es la forma de poner
"76 / 16 / 39" lado a lado. El `valor` es corto: hasta tres caracteres en una fila de tres cifras
sobre una tarjeta de 1300.

#### `piramide`

```js
{ tipo: 'piramide', cima: 'el sistema completo', marco: 'las reglas\natraviesan todas',
  capas: [
    { num: '05', nombre: 'Construir', bajada: 'lo que se suma arriba', icono: 'i-sparkles' },
    // …
    { num: '01', nombre: 'Contexto', bajada: 'lo que sabe', icono: 'i-database' },
  ] }
```

- `capas` va **de arriba hacia abajo**: la primera es la cima, la más angosta.
- `num` es opcional: sin él, la capa lleva el ícono y el nombre. Sirve cuando en la misma tarjeta
  hay otra numeración (los pasos de un método) y dos "02" se confundirían.
- `foco` es el `nombre` de una capa: esa se ilumina en el acento y las demás se apagan.
- `marco` dibuja un contorno punteado en ámbar alrededor de toda la pirámide, con ese rótulo en la
  letra de las anotaciones arriba a la derecha. `\n` parte la línea; más de dos líneas cortas no
  entran en la esquina.
- `cima` es un texto que va arriba del vértice, afuera de la pirámide, unido por una línea corta.
- `compacta: true` es la versión mini (360px de ancho) para usar como indicador "estás acá" en una
  tarjeta chica, casi siempre con `foco`. Muestra número y nombre; no dibuja `bajada`, `icono`,
  `marco` ni `cima`, y avisa si vienen.
- `ancho` cambia el ancho en px (default 940 la grande, 360 la compacta). La geometría la calcula
  el builder: la tarjeta tiene que dejar ese ancho libre, más unos 110px si lleva `marco`.
- Al abrir el archivo, las capas se arman de abajo hacia arriba, escalonadas.
- Los textos adentro de las capas son literales: acá no corre `{{…}}` ni `*…*`.

#### `radial`

```js
{ tipo: 'radial', centro: { titulo: 'El sistema', icono: 'i-cpu' },
  nodos: [
    { titulo: 'Ventas', bajada: 'sus llamadas', icono: 'i-dollar' },
    { titulo: 'Operaciones', icono: 'i-settings' },
    { titulo: 'Contenido', icono: 'i-file-text' },
    { titulo: 'El dueño', bajada: 've todo', icono: 'i-eye', foco: true },
  ] }
```

Los nodos se reparten en sentido horario. Con 3 o 5 el primero va arriba; con 4 o 6 se corre medio
paso para que no haya un nodo pegado arriba ni abajo del núcleo. El nodo con `foco: true` va en
crema, con su línea en crema. Uno solo: más de uno da aviso.

#### `flujo`

```js
{ tipo: 'flujo', pasos: [
    { titulo: 'Un módulo puntual', bajada: 'el análisis de las llamadas', icono: 'i-box' },
    { titulo: 'El sistema del dueño', icono: 'i-layers' },
    { titulo: 'El equipo se conecta', icono: 'i-users', futuro: true },
  ] }
```

Sin `icono`, el paso lleva su número (`01`, `02`, …). `futuro: true` va con borde punteado y
apagado, y la flecha que le llega también ("lo que viene"). `columnas` (de la cantidad de pasos a
4) fija cuántos lugares tiene la fila: un flujo de 2 pasos con `columnas: 4` mantiene el ancho de
caja de un flujo de 4 en otra tarjeta. Con 4 lugares la tipografía baja un escalón.

```js
{ tipo: 'flujo', compacta: true, foco: 'Ordenar', pasos: [
    { titulo: 'Análisis inicial' }, { titulo: 'Ordenar' }, { titulo: 'Construir' }, { titulo: 'Transferir' },
  ] }
```

- `foco` es el `titulo` de un paso, o una lista de títulos (`['Construir', 'Transferir']`): esos
  se iluminan en el acento y los demás se apagan, igual que en la pirámide. Un `foco` que no
  coincide con ningún paso corta el build.
- `compacta: true` es la tira "estás acá" de un método: número y título en una línea, ~50px de
  alto, a lo ancho de la tarjeta. No dibuja `bajada` ni `icono`, y avisa si vienen. Para repetirla
  en varias tarjetas, conviene una constante con los pasos arriba del archivo de datos.

#### `convergencia`

```js
{ tipo: 'convergencia', color: 'coral',
  origenes: [
    { titulo: 'Un chat para cada cosa', icono: 'i-message', chips: ['ventas', 'soporte', 'contenido'] },
    { titulo: 'Una caja negra', icono: 'i-lock', bajada: 'si se rompe, nadie sabe arreglarla' },
  ],
  destino: { titulo: 'Depende de una persona', icono: 'i-alert' } }
```

`chips` son textos cortos que se dibujan como pastillas sueltas, sin conexión entre sí: las
"islas". `color: 'coral'` tiñe el destino y las flechas; también acepta `arena`. Sin color, el
destino va en el acento de la marca. Con tres `origenes` van en tres columnas y llegan tres flechas
al destino.

#### `logos`

```js
{ tipo: 'logos', items: ['l-<slug>', 'l-<otro-slug>'], pie: 'las herramientas del sistema' }
```

Cada logo tiene que estar en `brand/assets/logos.svg`, que arranca vacía: se suma con
`node .claude/skills/armar-presentacion-yt/assets/traer-logos.js <marca>` (ver
`armar-presentacion-yt/references/logos.md`). Cada logo es una marca de su dueño: mostrarlo es
decisión y responsabilidad de la persona.

Cada logo va en una baldosa de 148px, así todos ocupan lo mismo aunque el logo sea ancho o alto.
Van con sus colores de marca, nunca recoloreados. Sobre una tarjeta crema, usar la variante
`-crema` de los logos claros (`l-<slug>-crema`).

El logo de un cliente no está en la biblioteca: va desde su archivo, relativo al archivo de datos, y
se incrusta como una `imagen`. Va solo con el permiso del cliente.

```js
{ tipo: 'logos', items: [{ src: 'media/logo-cliente.png', alt: 'Nombre de la marca', fondo: 'claro' }] }
```

- `alt` es el nombre de la marca. Va png, jpg, webp o gif; si el archivo no existe, el build frena.
- La baldosa se ensancha para el logotipo: el logo queda contenido en 300x64.
- `fondo: 'claro'` es para un logo oscuro, que sobre la baldosa oscura desaparece: cambia la
  baldosa a crema y el logo conserva sus colores.

#### `ventana`

```js
{ tipo: 'ventana', titulo: 'automatizaciones', etiqueta: 'datos de ejemplo',
  filas: [
    { hora: '07:00', nombre: 'Resumen de llamadas', detalle: 'lee las llamadas del día', estado: 'activa' },
    { hora: '12:00', nombre: 'Reporte semanal', estado: 'pausada' },
    { hora: '18:00', nombre: 'Respaldo de la base', detalle: 'la última corrida no terminó', estado: 'error' },
  ] }
```

La barra lleva los tres puntos, el `titulo` en mono, la `etiqueta` en una pastilla ámbar y el
isotipo de la marca a la derecha (sin isotipo en `brand/brand.json`, la barra va sin él). `estado` es
`activa` (el acento, con punto), `pausada` (crema) o `error` (coral).
Si ninguna fila tiene `hora`, la columna desaparece.

- Una fila sin `estado` no lleva pastilla: un mensaje, una línea de texto.
- Un estado propio (`'hecho'`, `'en curso'`) lleva su `color`: `teal`, `arena`, `coral` o
  `neutro`. Sin `color`, un estado que no es `activa`, `pausada` ni `error` corta el build: es lo
  que evita que un error de tipeo (`'activo'`) pase como estado propio.
- `hora` es solo una columna en mono a la izquierda: también sirve para numerar (`'01'`).

**De medios.** Lo real, no un dibujo: una captura de pantalla y un clip con sonido. Sus campos y
sus archivos se validan antes de escribir nada.

| `tipo` | Obligatorios | Opcionales | Qué es |
|---|---|---|---|
| `imagen` | `src`, `alt` | `etiqueta`, `pie`, `ancho` | Una captura real, incrustada en el HTML |
| `video` | `src` | `inicio`, `fin`, `pie`, `ancho` | Un clip con sonido, enlazado desde el HTML |

#### `imagen`

```js
{ tipo: 'imagen', src: 'capturas/panel-automatizaciones.png',
  alt: 'El panel con las automatizaciones de la semana',
  etiqueta: 'datos de prueba', pie: 'el panel, hoy' }
```

- `src` es relativo al archivo de datos. Va png, jpg, webp o gif. Si el archivo no existe, el build
  frena.
- El builder la incrusta como data URI: el tablero sigue siendo un solo archivo.
- `alt` es una frase que dice qué muestra la captura.
- `etiqueta` va en la misma pastilla ámbar de la `ventana`, arriba a la derecha de la captura. Si
  la captura muestra datos de prueba, va `'datos de prueba'`: una pantalla no aparenta datos
  reales.
- `pie` va abajo, en texto suave.
- Sin `ancho` ocupa el ancho de la tarjeta. Con `ancho` (px) queda más angosta y centrada. Nunca se
  pasa del ancho de la tarjeta.
- Una captura de más de 2 MB da aviso: va incrustada y el HTML crece. En JPG o WebP pesa menos.

#### `video`

```js
{ tipo: 'video', src: 'clips/testimonio.mp4', inicio: 83, fin: 112, pie: 'lo que dijo en la llamada' }
```

- `src` es relativo al archivo de datos. Va mp4 o webm. Si el archivo no existe, el build frena.
- No se incrusta, porque pesa demasiado: el HTML lo enlaza con una ruta relativa, recalculada para
  la carpeta donde cae el HTML. **El clip viaja con el HTML**: si se mueve uno, se mueve el otro.
- `inicio` y `fin` son segundos (`83` para 1:23) y recortan el tramo. Sin `inicio` arranca en 0;
  sin `fin`, sigue hasta el final del archivo.
- Sin autoplay y sin los controles del browser. Pausado, muestra el primer cuadro del tramo con un
  botón de play; sonando, solo una línea fina de progreso abajo.
- `Enter` lo reproduce o lo pausa, y un clic también. Al llegar a `fin` se para solo, y el `Enter`
  siguiente arranca de nuevo desde `inicio`. Pausado a mitad, sigue de donde estaba. Pasar a otra
  tarjeta con el recorrido lo pausa.
- Se reproduce con sonido. Antes de grabar, conviene probar una vez que OBS toma el audio del
  browser.
- `ancho`, igual que en `imagen`. Un clip vertical (9:16) a lo ancho de la tarjeta queda altísimo:
  conviene un `ancho` de 500 a 600.
- Más de un video en la misma tarjeta da aviso: `Enter` reproduce el más cercano al centro; los
  demás, con un clic.

#### Alto aproximado de los bloques visuales

Para calcular los extremos de las flechas antes de abrir el archivo. Medido en px de mundo; el alto
real depende de cuántas líneas ocupe cada texto, así que el número final se confirma en el browser.

| Bloque | Alto | Ancho |
|---|---|---|
| `cifra` | ~205; en una fila de cifras, ~190. Más ~35 por cada línea extra del rótulo | el de la tarjeta |
| `piramide` grande | `n × 148 + (n − 1) × 12`; sin bajadas, `n × 108 + (n − 1) × 12`. Suma 96 con `cima` y 76 con `marco`. 5 capas con las dos cosas: 960 | 940, o ~1050 con `marco` |
| `piramide` compacta | `n × 54 + (n − 1) × 5`. 5 capas: 290 | 360 |
| `radial` | 3 nodos: ~660 · 4: ~650 · 5: ~730 · 6 sin bajadas: ~620 | hasta 1080 con 5 o 6 nodos |
| `flujo` | ~225 a ~310 según el largo de las bajadas; la `compacta`, ~50 | el de la tarjeta |
| `convergencia` | ~650 a ~850, según el largo de las bajadas y cuántas filas de chips haya | el de la tarjeta |
| `logos` | 148, o ~210 con `pie` | una baldosa de 148 más 28 de separación por logo; la de un logo de archivo, hasta ~370 |
| `ventana` | ~90 de barra más ~115 por fila con detalle (~80 sin detalle) | el de la tarjeta |
| `imagen` | el ancho por la proporción de la captura (16:10 en una tarjeta de 1300: ~720), más ~60 con `pie` | el de la tarjeta, o `ancho` |
| `video` | el ancho por la proporción del clip (16:9 en una tarjeta de 1300: ~650), más ~60 con `pie` | el de la tarjeta, o `ancho` |

### Los nombres de color

Los colores que se eligen en los datos tienen nombres del tema de partida, pero siguen a la marca:
`teal` es el acento (`--accent`), `arena` la crema (`--cream`) y `coral` el color de señalización
(`--danger`), todos de `brand/brand.json`. `ambar` es el único fijo: el resaltador de las
anotaciones, la etiqueta de datos de ejemplo y la guía de ensayo; se cambia en `--ambar` de
`assets/motor-canvas.css`.

### El marcado dentro del texto

- `{{texto}}` — el énfasis en serif itálica. Con color: `{{texto|coral}}`, `{{texto|teal}}`,
  `{{texto|ambar}}`. Funciona en `titular`, `parrafo`, `destacado`, `tabla` (el `valor`) y en el
  `titulo` y la `bajada` de una `grilla`, un `flujo`, un `radial` y una `convergencia`.
- `*texto*` — negrita. Solo en `parrafo`, `destacado` y la `bajada` de una `grilla`, un `flujo`,
  un `radial` y una `convergencia`.
- En `cifra`, `piramide`, `logos`, `ventana`, `imagen` y `video` el texto va literal.
- `\n` en el `texto` de una anotación parte la línea.

### `anotaciones`

La letra manuscrita suelta sobre el plano, la que parece escrita al margen.

| Campo | Obligatorio | Qué hace |
|---|---|---|
| `id` | **Sí** | Único, igual que el de una tarjeta |
| `en: [x, y]` | **Sí** | Coordenada absoluta |
| `texto` | Sí en la práctica | Se escapa literal: acá no corre `{{…}}` ni `*…*`. `\n` parte la línea |
| `color` | No | `coral`, `arena` o `ambar`. Sin valor, el acento de la marca |
| `grande` | No | `true` sube el cuerpo a 68px |

### `flechas`

**Van a coordenadas absolutas, no a ids de tarjeta.** Si se acomoda una tarjeta arrastrándola, hay
que recalcular a mano los extremos de las flechas que la tocan. Es la fricción conocida del
formato.

| Campo | Qué hace |
|---|---|
| `de: [x, y]` | Punto de salida |
| `a: [x, y]` | Punto de llegada, donde va la punta |
| `curva` | Cuánto arquea, perpendicular al eje. Default `0.25`. Negativo arquea para el otro lado. `0` es recta |
| `color` | `teal` (default), `coral`, `arena` o `ambar` |

El trazo se dibuja en el browser, dos veces con las manijas apenas movidas, para que parezca hecho
a mano. Las flechas no se validan: si los extremos están mal, se ve al abrir el archivo.

### `recorrido` (opcional)

```js
recorrido: ['apertura', 'problema', 'capas', 'contexto', 'captura-panel', 'capas', 'cierre'],
```

Los ids de tarjeta en el orden en que se recorren con `→`. Sin `recorrido`, el orden es el de
declaración de `tarjetas`.

- Va de tarjeta en tarjeta: un id de anotación, o uno que no existe, corta el build.
- Una tarjeta puede aparecer más de una vez, para volver a ella más adelante en el video. Da
  aviso, no error.
- Una tarjeta que no está en la lista no se pierde: se llega con la cámara libre. Da aviso.

### `area_segura` (opcional)

La parte de la ventana que se ve en las dos salidas de OBS y que la cámara no tapa. Cada paso del
recorrido encuadra la tarjeta adentro de esa área, centrada y con un margen del 6% del lado corto.
Son márgenes en % de la ventana, desde cada borde; un lado que no se escribe es 0.

```js
area_segura: { izquierda: 15, derecha: 32, arriba: 0, abajo: 0 },
```

Ese es el valor que se usa si el tablero no trae uno. Es un punto de partida, medido en una escena
de OBS donde la salida vertical muestra la franja del 14% al 86% del ancho de la ventana, con todo el
alto, y en la horizontal la cámara tapa la esquina de abajo a la derecha, desde el 69% del ancho y
el 57% del alto. Por eso cada tarjeta queda a la izquierda del centro. Tu escena es otra: se mide con
`G` prendida y se escribe acá.

Solo aplica a una ventana apaisada. En una ventana más alta que ancha (la prueba en 1080x1920), el
área es la mitad de arriba.

### `trazo_minimo` (opcional)

Px de pantalla por debajo de los cuales las flechas no bajan cuando la cámara se aleja; la punta
crece con un borde de su color. En un tablero largo, el mapa entero (`0`) queda al 10% o menos, y
sin esto las flechas miden medio píxel: el mapa no se lee como un recorrido. De cerca no cambia
nada. Va de 1 a 12; 3 es lo que se usó en un tablero de 31 tarjetas.

## Qué valida el builder

`validar()` corre sobre tarjetas y anotaciones juntas. Cualquier error aborta y **no escribe
nada** (sale con código 1). El aviso no aborta.

| Mensaje | Qué lo causa |
|---|---|
| `hay una pieza sin id.` | Una tarjeta o anotación sin `id` |
| `id duplicado: "<id>"` | Dos piezas con el mismo `id`, tarjeta o anotación indistinto |
| `"<id>": falta `en: [x, y]`.` | Falta `en`, o no es un array de exactamente dos elementos |
| `"<id>": em dash prohibido dentro de oraciones ("…").` | Un `—` en cualquier string de la pieza, a cualquier profundidad |
| `"<id>": emoji. Va icono SVG de trazo.` | Un emoji en cualquier string de la pieza |
| `"<id>": mas de un {{enfasis}} en un titular.` | Dos o más `{{…}}` en el `texto` de un bloque `titular` |
| ``"<id>": <bloque> sin `<campo>`.`` / ``"<id>": <bloque>, <parte> N: falta `<campo>`.`` | Falta un campo obligatorio de un bloque visual (ver la tabla de bloques) |
| ``"<id>": ventana sin `etiqueta`…`` | Una `ventana` sin `etiqueta`. Una pantalla simulada no aparenta datos reales |
| ``"<id>": radial: `nodos`…`` / ``flujo: `pasos`…`` / ``convergencia: `origenes`…`` | La cantidad fuera de rango: 3 a 6 nodos, 2 a 4 pasos, 2 o 3 orígenes |
| ``"<id>": flujo: el `foco` "…" no coincide…`` | El `foco` no es el `titulo` de ningún paso |
| ``aviso  "<id>": el flujo compacto no dibuja…`` | La tira compacta trae `bajada` o `icono`, que se ignoran |
| ``"<id>": logos: el logo "…" va sin `alt`…`` / ``logos: `fondo` es claro…`` | Un logo de archivo sin el nombre de la marca, o con un `fondo` que no existe. El archivo se valida como el de una `imagen` |
| `` `trazo_minimo` es un numero de px…`` | Un `trazo_minimo` que no es un número de 1 a 12 |
| ``"<id>": flujo: `columnas` va de N…`` | `columnas` menor que la cantidad de pasos o mayor que 4 |
| ``"<id>": piramide: el `foco` "…" no coincide…`` | El `foco` no es el `nombre` de ninguna capa |
| `hay N piramides grandes (…)` | Más de una `piramide` sin `compacta` en el tablero |
| `"<id>": el logo "<l-…>" aparece dos veces en la misma tarjeta.` | Un logo repetido en la misma tarjeta, en uno o en varios bloques `logos` |
| `"<id>": logos: "<x>" no es un logo…` / ``…`icono` tiene que ser un icono de trazo…`` | Un `i-…` en una fila de logos, o un `l-…` (u otra cosa) en un `icono` |
| ``"<id>": … `estado` es activa, pausada o error…`` / `` `color` es…`` | Un valor fuera de la lista permitida. En una `ventana`, un estado propio sin su `color` |
| `aviso  "<id>": piramide, capa N: "…" ocupa unos Xpx y la capa deja Ypx.` | El nombre o la bajada estimados no entran en el trapecio. **Es aviso**: se confirma abriendo el archivo |
| `aviso  "<id>": la piramide compacta no dibuja …` | La compacta trae `marco`, `cima`, `bajada` o `icono`, que se ignoran |
| ``"<id>": imagen sin `src`.`` / ``video sin `src`.`` / ``imagen sin `alt`…`` | Falta un campo obligatorio de un bloque de medios |
| `"<id>": imagen: no existe "<src>" (se busco en …).` / `video: no existe…` | El archivo no está donde dice `src`, relativo al archivo de datos |
| ``"<id>": … `src` va relativo al archivo de datos…`` | Una ruta absoluta o una URL en `src` |
| `"<id>": … no tiene un formato que va…` | Una imagen que no es png, jpg, webp o gif; un video que no es mp4 o webm |
| ``"<id>": video: `inicio` va en segundos…`` / ``video: `fin` tiene que ser mayor…`` | El tramo mal escrito: no es un número, o termina antes de empezar |
| `recorrido, paso N: …` | Un id del `recorrido` que no es de ninguna tarjeta, o que es de una anotación |
| `area_segura: …` | Un lado que no existe, un valor fuera de 0 a 99, o márgenes que dejan menos del 20% de la ventana |
| `aviso  "<id>": imagen: "<src>" pesa X MB…` | Una captura de más de 2 MB. **Es aviso**: va incrustada y el HTML crece |
| `aviso  "<id>": N videos en la misma tarjeta…` | Más de un `video` en una tarjeta. **Es aviso** |
| `aviso  N tarjeta(s) fuera del recorrido…` / `aviso  "<id>" aparece N veces en el recorrido…` | **Son avisos**: puede ser deliberado |
| `bloque desconocido: "<tipo>"` | Un `tipo` que no es uno de los dieciocho. Lo tira el ensamblado, no `validar()` |
| `el simbolo "<id>" no esta en brand/assets/iconos.svg ni en brand/assets/logos.svg…` | Un `i-*` o `l-*` citado en los datos que no existe en la biblioteca. Un logo se suma con `traer-logos.js` |
| `no encontre Python 3…` / `tools/theme/theme.py head fallo…` | El builder no pudo leer la marca (solo al generar, no con `--check`). `brand.json` mal escrito lo dice `theme.py` |
| `aviso  "<A>" y "<B>" podrian solaparse…` | Dos tarjetas se pisan estimando el alto en 900. **Es aviso, no error**: superponer puede ser deliberado y el acomodado final se hace arrastrando |

La búsqueda de em dash y de emoji recorre **todos** los strings de la pieza, a cualquier
profundidad: `items`, `filas`, `izq` y `der`, y también `capas`, `nodos`, `centro`, `pasos`,
`origenes`, `destino` y `chips`. El error sale con el `id` de la tarjeta que lo contiene.

## Reglas duras

- **Adentro del mundo, prohibido el `vw`/`vh`.** Es la regla simétrica de la del deck (que prohíbe
  el px). Acá el px ES la unidad: la cámara hace el escalado, una sola vez, para todo a la vez.
- **Ninguna tarjeta más ancha de lo que se lee en la escena vertical.** El área segura de OBS es
  de unos 1080x960, porque la cámara tapa la franja de abajo. Una idea que no entra se parte en
  dos tarjetas unidas por flecha, que es lo que el formato hace bien.
- **Un tablero largo se recorre tarjeta por tarjeta.** Con `→`, cada paso encuadra una sola tarjeta
  dentro del área segura: lo que tiene que leerse es cada tarjeta sola, no el plano entero de un
  golpe. Con `0` el plano completo es un mapa: se ve la forma, no se lee. La legibilidad se cuida
  por tarjeta: si una no se lee encuadrada sola, se parte en dos.
- **El `{{énfasis}}` serif: uno solo por titular.** El validador lo corta en dos. Forzarlo en una
  tarjeta de dos palabras produce "El *empleado*", que es la serif gritando sobre una sola palabra.
- **Máximo 2 tarjetas crema por tablero.** La crema funciona porque es la excepción.
- **Una sola pirámide grande por tablero.** Es la imagen que resume el video; repetida pierde
  peso. En las tarjetas de cada capa va la `compacta` con `foco`, como indicador "estás acá". El
  validador corta la segunda.
- **La `ventana` lleva siempre `etiqueta`, visible en la barra** ("datos de ejemplo"). Una
  pantalla simulada no aparenta datos reales. El validador corta si falta.
- **Ningún color ni tipografía escritos a mano.** Salen de `brand/brand.json`; en los datos solo se
  eligen por nombre (ver "Los nombres de color").
- **Íconos SVG de trazo, nunca emoji. Logos de marca siempre a color, nunca recoloreados y nunca
  repetidos en la misma tarjeta.** Un ícono va en `icono`; un logo, en un bloque `logos`. No se
  mezclan.
- **Texto literal del brief.** No expandir, no interpretar, no agregar ejemplos.
- **Prohibido el em dash dentro de oraciones.** Sin tarjeta de cierre, sin pedido: eso se dice en
  cámara.

## Dónde se decide

| Situación | Qué se hace |
|---|---|
| La idea tiene forma de secuencia sin ramificaciones | Es un deck, no un tablero. Usar `armar-presentacion-yt` |
| Una tarjeta quedó demasiado alta o ancha | Partirla en dos tarjetas unidas por flecha, no achicar la tipografía |
| Dos ideas se enfrentan | Dos tarjetas a la misma altura, una flecha desde el punto donde se bifurca |
| Una idea se ramifica | Dos flechas desde la misma tarjeta, con `curva` de signo opuesto, a dos tarjetas separadas en `y` |
| La idea son capas que se apoyan una en otra | `piramide`, una sola grande. Cada capa con su tarjeta lleva la `compacta` con `foco` |
| Un centro con partes que lo rodean, o "uno ve todo" | `radial`, con `foco` en el nodo que ve todo |
| Dos a cuatro pasos dentro de una misma tarjeta, con lo que viene | `flujo`, con `futuro` en el último. Pasos que merecen tarjeta propia van como tarjetas unidas por flechas |
| Los pasos de un método recorridos tarjeta por tarjeta ("estás acá") | En cada tarjeta, `flujo` con `compacta: true` y el paso del momento en `foco` |
| El logo de un cliente, que no está en el sprite | `logos` con `{ src, alt }` desde su archivo. Si es oscuro, `fondo: 'claro'`. Nunca recolorearlo |
| Dos causas, un mismo efecto | `convergencia`. Si una causa son piezas sueltas, van como `chips` |
| Una cifra que tiene que pegar | `cifra`. Varias seguidas quedan en fila |
| Nombrar las herramientas concretas | `logos`, hasta seis. Si se habla del concepto y no del producto, va `grilla` con `icono` |
| Mostrar una pantalla del sistema | `ventana`, con `etiqueta` y textos creíbles. Nunca datos de un cliente real |
| Mostrar la pantalla real, no un dibujo | `imagen`, con `etiqueta: 'datos de prueba'` si los datos no son reales. Nunca datos de un cliente |
| Un clip con sonido (una demo grabada, un cliente que cuenta su caso) | `video`, con `inicio` y `fin` para el tramo. El clip de un cliente va solo con su permiso |
| El guion recorre las tarjetas en un orden fijo | `recorrido` con los ids en ese orden. Si el guion vuelve a una tarjeta, el id se repite |
| La cámara de OBS cambió de lugar | Medir con `G` prendida y escribir el `area_segura` del tablero |
| El aviso de que un texto no entra en una capa | Acortar el texto o subir el `ancho` de la pirámide. No achicar la tipografía |
| El aviso de solape | Mirarlo y decidir. Si el solape no es deliberado, se corrige moviendo la tarjeta en el archivo o arrastrando y exportando con `E` |
| Falta un logo | `node .claude/skills/armar-presentacion-yt/assets/traer-logos.js <slug>`. Nunca dibujar un logo a mano |
| Falta un ícono | Agregar el `<symbol>` de Lucide a `brand/assets/iconos.svg` (y al mapa de `armar-presentacion-yt/references/iconos.md`) |
| El tablero necesita una escena animada (ciclo, pipeline) | No existe en este motor. Ese tramo va en deck |
| Cambió la marca y el tablero ya está hecho | Se vuelve a generar desde el archivo de datos (paso 7): toma el tema y el isotipo nuevos. Para colores y tipografías alcanza también con `python tools/theme/theme.py apply <CANVAS-…html>` |

## Pasos

Todos los comandos se corren desde la raíz del repositorio.

1. **Leer la fuente.** Es el paso 8 de `method/producir-video-youtube.md`. Con un argumento `.md`,
   ese archivo. Sin argumento, el `video.md` modificado más recientemente en `workspace/videos/`, y
   de ese archivo, la sección `## Brief de slides`:
   ```bash
   python -c "from pathlib import Path; v = sorted(Path('workspace/videos').glob('*/video.md'), key=lambda p: p.stat().st_mtime); print(v[-1] if v else 'ninguno')"
   ```
   Decir cuál se tomó antes de seguir. Si no hay ningún `video.md`, si no tiene la sección o si la
   sección dice "Sin slides", frenar: el brief sale del paso 8 de `generar-yt-video`. En un video
   de servicio, ese brief ya pasó la búsqueda de anonimato del paso 7: no se suma nada que no esté
   en él.
2. **Confirmar el título de la tarjeta de apertura. Preguntar siempre, una sola vez.** No es el
   título del video: el del video optimiza clic, el de la apertura tiene que funcionar detrás de
   quien presenta. En la misma pregunta, listar las herramientas detectadas que irían con logo,
   para que se confirmen o se saquen.
3. **Diseñar el grafo antes de escribir datos.** Armar la tabla:
   `| id | contenido del brief | bloques que lleva | de qué tarjeta le entra una flecha |`
   Verificar contra las reglas duras. **No escribir una sola línea de datos hasta que la tabla pase.**
4. **Poner las coordenadas.** Es a mano y es parte del trabajo. Lo que ya funcionó: una espina
   horizontal con las estaciones separadas ~2600 en `x`, y las ramas desplazadas ~1500 en `y`.
   Los extremos de las flechas se calculan a partir de esas posiciones.
5. **Escribir el archivo de contenido** en la carpeta del video, al lado de su `video.md`:
   `workspace/videos/<AAAA-MM-DD>-<slug-del-video>/canvas-<slug>.js`. Si la fuente es un `.md` fuera
   de `workspace/videos/`, va al lado de ese `.md`. En los comandos que siguen,
   `<datos>` es esa ruta.
6. **Validar:** corregí todo error y mirá los avisos antes de seguir.
   ```bash
   node .claude/skills/armar-presentacion-canvas/assets/armar-canvas.js <datos> --check
   ```
7. **Generar:**
   ```bash
   node .claude/skills/armar-presentacion-canvas/assets/armar-canvas.js <datos>
   ```
   Escribe `CANVAS-<slug>.html` al lado de `<datos>`, en la misma carpeta del video, con el tema
   y el isotipo de `brand/brand.json`, y dice si llevó isotipo. Un segundo argumento libre cambia la
   ruta de salida. El `.js` de datos queda al lado: es la fuente para regenerarlo.
8. **Abrir el archivo en Chrome y recorrerlo.** Es el único test que importa: si no se puede
   seguir, no sirve. Chequear también con la ventana en vertical (1080x1920), que es donde el
   encuadre es más ajustado.
9. **Acomodar arrastrando y devolver las posiciones al archivo.** Con `E` se copian al
   portapapeles; se pegan en los `en` del `.js` y **se recalculan los extremos de las flechas**,
   que van a coordenadas. Sin este paso el acomodado vive sólo en ese browser.

## El teclado del tablero

| Tecla | Qué hace |
|---|---|
| Arrastrar el fondo | Pan. Arrastrar una pieza la mueve |
| Rueda | Zoom sobre el cursor |
| `0` | Encuadra todo con margen |
| `E` | Copia las posiciones al portapapeles y las imprime en la consola, para pegarlas en el `.js` |
| `R` | Vuelve las piezas a donde las dejó el generador (pide confirmación y recarga) |
| `F` | Pantalla completa |
| `Shift` + `1`..`9` | Guarda la vista actual. Se lee la tecla física, así anda en cualquier teclado |
| `1`..`9` | Vuelve a esa vista |
| Espacio + arrastrar | Pan aunque el cursor esté sobre una pieza |
| `→` o `PageDown` | Va a la tarjeta siguiente del recorrido y la encuadra sola, dentro del área segura. Desde la primera flecha se apagan la ayuda de la esquina y el porcentaje de zoom, para que la pantalla quede limpia en cámara |
| `←` o `PageUp` | Va a la anterior |
| `Enter` | Reproduce o pausa el video de la tarjeta encuadrada, el más cercano al centro. Si algo suena, lo pausa |
| Clic sobre un video | Lo reproduce o lo pausa. Arrastrar desde el video mueve la tarjeta, como siempre |
| `G` | Prende y apaga la guía de ensayo: el contorno del área segura y en qué paso del recorrido estás |

Las posiciones y las vistas se guardan solas en el `localStorage` del browser, con una clave por
`slug`. Es del browser, no del archivo: por eso existe `E`.

El recorrido arranca antes de la primera tarjeta: la primera `→` va a la primera. En los extremos
no da la vuelta: vuelve a encuadrar la primera o la última, que sirve para volver después de mover
la cámara a mano. Entre paso y paso la cámara sigue libre, y la flecha siguiente retoma el orden
desde la última tarjeta encuadrada. El paso no se guarda: al recargar, el recorrido vuelve a
empezar. Pasar de tarjeta pausa el video que esté sonando.

La cámara va de una tarjeta a la otra en un vuelo de 0,6 a 1,4 segundos, con zoom y pan juntos:
entre vecinas casi no se aleja, en un salto largo se aleja lo justo para que se vea por dónde pasa.
Si en medio del vuelo se arrastra, se usa la rueda o se aprieta `0` o una vista, el vuelo se corta
y gana eso. Con Alt, Ctrl o Cmd las flechas quedan para el browser, y una tecla sostenida no
recorre el tablero entero.

En pantalla no aparece nada que no sea el tablero: la guía arranca apagada y los videos no muestran
los controles del browser. La guía se prende para ensayar y se apaga antes de grabar.

## Antes de entregar

- [ ] `--check` pasa sin errores, y los avisos están mirados y decididos
- [ ] Cero emojis, cero em dash dentro de oraciones, un solo `{{énfasis}}` por titular
- [ ] Las flechas llegan donde tienen que llegar, después del último acomodado
- [ ] Probado en 1920x1080 y en 1080x1920
- [ ] `E` corrido y las posiciones pegadas de vuelta en el `.js`, con las flechas recalculadas
- [ ] Recorrido con `→` de punta a punta, con `G` prendida: cada tarjeta se lee sola dentro del
      área segura
- [ ] Cada `video` probado con `Enter`, con sonido, y su archivo en la ruta que espera el HTML

Reportar: la ruta del archivo, cuántas tarjetas, anotaciones y flechas, si lleva isotipo y la tabla del paso 3. Nada se publica.

## Nunca

- **Publicar.** El archivo queda como borrador en la carpeta; mostrarlo lo decide la persona.
- **Inventar un dato.** Todo número o caso sale del brief.
- **Escribir un color o una tipografía de la marca** en los datos o en `motor-canvas.css`: salen de
  `brand/brand.json`.
- **Dibujar o recolorear un logo**, ni mostrar uno que la persona no confirmó.
- **Escribir posiciones "a ojo" y darlas por buenas sin abrir el archivo.** El motor no calcula
  layout: si nadie lo miró, nadie sabe cómo quedó.

## Lo que comparte con el deck

El tablero y el deck (`armar-presentacion-yt`) usan la misma marca y la misma biblioteca, sin
copias: el tema y el isotipo de `brand/brand.json` (por `tools/theme/theme.py`), los íconos de
`brand/assets/iconos.svg` y los logos de `brand/assets/logos.svg`, que llena
`.claude/skills/armar-presentacion-yt/assets/traer-logos.js`. Un logo nuevo sirve a los dos formatos,
al carrusel y a las tarjetas animadas. Como la paleta tiene una sola fuente, no hay nada que pueda
divergir entre el deck y el tablero.
