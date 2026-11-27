---
name: armar-clips
description: "Trigger: montá los clips, armá los clips de este video, renderizá los momentos que ya elegimos, /armar-clips. Monta los clips verticales a partir de un momentos.json ya escrito: saca los silencios, quema los subtítulos, pone el título de apertura, la marca de agua del canal y el cierre en una caja flotante que pide comentar una palabra del catálogo de llamados (o ninguna), con la miniatura del video completo solo en el clip que la pide. Su sección «Edición liviana» es el estilo de la edición de los clips."
license: MIT
metadata:
  author: australis-ai
  version: "1.4"
---

# Montar los clips de un plan ya elegido

Esta es la **segunda mitad** de sacar clips. La primera —transcribir y elegir los momentos— la hace
`sacar-clips` y termina dejando un `momentos.json`. Esta capacidad lo toma y renderiza.

## Por qué son dos capacidades y no una

Se parten en el punto donde una persona decide.

El `momentos.json` existe para que alguien lo lea y lo corrija antes de que se renderice nada: es
la única parte del pipeline con criterio, y es la única que conviene revisar. Cortar ahí también
resuelve un problema práctico: transcribir cuarenta y siete minutos tarda unos diez, y renderizar
tarda unos dos. Juntos no entran cómodos en la ventana de una sola corrida.

**No reescribas el plan acá.** Si los momentos están mal, eso se arregla en `sacar-clips` o
editando el archivo. Esta capacidad ejecuta.

## Antes de empezar

Leé `brand/reglas.md`. Las reglas marcadas `[clips]` o `[todo]` valen para esta capacidad. **Si una
regla choca con lo que dice esta skill, gana la regla**; si choca con un pedido puntual de la persona
para este clip, gana el pedido. Una corrida no escribe reglas.

## Cómo se corre

```bash
python tools/clips/montar.py --plan workspace/clips/<slug>/momentos.json --palabras workspace/clips/<slug>/palabras_medium.json --salida workspace/clips/<slug>/
```

**`--palabras` va siempre, apuntando a `palabras_medium.json`.** `sacar-clips` deja dos
transcripciones: la rápida del video entero (`palabras.json`), que alcanza para elegir momentos,
y la fina de los tramos elegidos (`palabras_medium.json`, la que escribe `afinar.py`), que es la
que sirve para un subtítulo que se quema en el video. Sin la bandera, `montar.py` lee la rápida por
defecto y no avisa: los subtítulos salen con los errores que la fina ya había corregido.

**El `--salida` va adentro de la carpeta del slug**, y conviene dejarlo así: todo lo de un video
queda junto. Copiarlos después a donde se suben es un paso aparte.

Si algún clip lleva la miniatura del video completo (`miniatura: true`), antes de montar hace falta
esa miniatura en la carpeta del slug (necesita el extra `full`, que trae `yt-dlp`):

```bash
python tools/clips/miniatura.py <link-de-youtube> workspace/clips/<slug>/
```

Antes de renderizar, para ver qué tramos quedarían y cuánto silencio se saca:

```bash
python tools/clips/montar.py --plan ... --palabras ... --salida ... --dry-run
```

`--dry-run` no escribe nada: ni clips, ni `montaje.json`, ni `progreso.json`.

## Qué necesita

- **`ffmpeg`.** Si no está, el script lo dice y sale — no lo instales sin preguntar.
- **`palabras.json`** al lado del plan, o `--palabras <ruta>`. Es el tiempo de cada palabra, y sin
  eso no hay forma de saber dónde termina una frase ni dónde hay silencio. Lo genera
  `transcribir.py --palabras`, en el paso 1 de `sacar-clips`.
- **El catálogo de llamados**, en `brand/llamados.json` (ver "El cierre").
- **La marca de agua**, en `watermark` de `brand/brand.json` (ver "Edición liviana"). Vacía, los
  clips salen sin marca y `montar.py` lo avisa.
- **Los colores y la tipografía de la marca**, en `brand/brand.json`: los del subtítulo y el título
  en `subtitles`, los de la caja del llamado en `colors`. Cambiar un color rehace los clips en el
  montaje siguiente.
- **Para la miniatura al cierre**, solo si algún clip la lleva: `video_youtube` en el plan, y
  `miniatura.jpg` y `miniatura.json` en la carpeta del slug, del mismo video que el link. Los deja
  `miniatura.py`.

## Lo que decide solo, y lo dice

- **El título se ve entero desde el primer cuadro.** Ese cuadro es la portada del reel, y la portada
  tiene que mostrar el título: no hay fundido de entrada ni para la imagen ni para el título, que
  solo se apaga con fundido al final de sus `--titulo-segundos` (10 s, o menos en un clip corto).
- **Dónde va el subtítulo: siempre abajo**, a `--margen-abajo` (340) del borde, justo encima de la
  franja que tapa la interfaz de Reels. No se ubica sobre la cara detectada: en los últimos
  segundos la caja del llamado flota sobre la pantalla compartida, y el subtítulo sigue debajo de
  la cara. La detección de caras sigue en `reencuadre.py`, que la usa `cortar.py` para el recorte
  9:16.
- **Cómo encuadra una fuente que no es vertical.** La salida es siempre 1080x1920. Una fuente que
  se aparta más del 2 % de 9:16 —un archivo horizontal, un video bajado de YouTube— se recorta al
  centro a la franja 9:16 más grande que entra (la misma de `cortar.py --vertical`) y se lleva a
  1080x1920; lo dice al arrancar y lo anota en `recorte` de cada clip del montaje. El recorte es
  fijo y al centro: si la persona no está centrada, o el video es una pantalla compartida, el clip
  la corta. Y la caja del llamado va en la mitad de arriba en sus últimos segundos, que en un plano
  de cara puede ser la frente.
- **Dónde termina el clip.** Un hueco de más de `--hueco-maximo` segundos no es una pausa, es un
  cambio de escena. El clip termina ahí en vez de puentearlo.
- **Cuánto silencio saca.** Los huecos de más de `--silencio` se recortan a `--deja`, con un
  encadenado en cada costura para que no quede un corte seco.
- **Qué cuadro va con cada sonido.** Cada cuadro del clip muestra el cuadro del original más
  cercano al instante que suena, también después de cada costura. Si la grabación trae la imagen
  corrida respecto de la voz, eso se corrige con `retraso_imagen` (ver "La sincronía").

## Edición liviana

Un clip no sale como un corte pelado: lleva una pequeña edición. Esta sección es el estilo de esa
edición, y vive acá para mejorarse: cambiarla acá cambia la edición siguiente. Lo mecánico —el
catálogo de temas, la forma de la caja, la validación— vive en el código.

Esta versión monta el nivel **Simple**: corte, subtítulos, título, música, marca de agua y caja del
llamado. El nivel **Tarjetas** (tarjetas animadas sobre la pantalla) usa el motor de gráficos
(`tools/motion/`), que ya viaja, pero este nivel todavía no se probó en esta versión: no se ofrece.

### Música

- Un tema de la biblioteca de la persona (`folders.music` en `config.json`) muy por debajo de la voz
  (22 LU), o ninguno. Va casi siempre que haya biblioteca.
- Se elige por el tono del clip: charla calma, enérgica o reflexiva. `python tools/reel/reel.py
  temas` lista los temas con sus etiquetas de ánimo y su licencia.
- Un clip con un tema delicado o muy denso puede ir sin música.
- Dos clips seguidos del mismo video no llevan el mismo tema.
- Nunca una canción comercial ni un tema que no esté en la biblioteca: los temas los trae la persona,
  con su licencia. Sin biblioteca, los clips salen sin música y se dice al entregar.

### Marca de agua

- Todos los clips de un video llevan la marca de agua del canal, arriba a la derecha de la cámara:
  `watermark` de `brand/brand.json`, con `file` (una imagen con transparencia) o, sin archivo, el
  ícono (`icon`) con el nombre del canal (`text`). Un clip la saca solo con `marca_agua: false`, si
  lo pide una persona.
- No la decide la edición: la pone `montar.py`.

### La caja del llamado

- El cierre es una caja de vidrio que flota sobre la pantalla durante los últimos segundos de la voz
  (3,5 s por defecto) y muestra la frase del llamado con la palabra resaltada en el color de acento
  de la marca (ver "El cierre"). La cámara y el subtítulo siguen a la vista.
- No la decide la edición: la pone `montar.py` con la palabra y la frase de cada clip.

## Lo que suma montar.py

Además del corte, los subtítulos, el título y el cierre, `montar.py` suma:

- **La pantalla arreglada.** Si la grabación vertical muestra un recorte fijo de la pantalla y la
  grabación horizontal gemela está al lado (`<nombre>.mkv` junto a `Vertical/<nombre>-vertical.mkv`,
  o en la misma carpeta), `tools/clips/pantalla.py` mide las dos, elige para cada clip la ventana de
  la horizontal que muestra el contenido sin partir texto y deja `pantalla.json`; `montar.py` la
  pone en el panel de arriba (la cámara de abajo sigue siendo la vertical). El registro entre las dos
  grabaciones se mide, no se escribe a mano. Si la vertical no corta nada, o no hay horizontal, el
  clip queda como siempre. `python tools/clips/pantalla.py --plan <momentos.json> --hoja` deja además
  `pantalla-NN.jpg` con la vertical y el arreglo lado a lado.
- **La escena de cada clip.** `pantalla.py` mide también qué muestra la vertical dentro de los tramos
  de cada clip y la deja en `pantalla.json`: `camara` (la cámara sola), `pantalla` (la pantalla
  arriba y la cámara abajo) o `null` cuando no se puede saber. `montar.py` no la lee y no entra en
  ninguna huella.
- **La música muy baja**, la **marca de agua** y las **correcciones del subtítulo** de cada clip,
  por los campos del momento (tabla de abajo). La música va después de la pasada de ffmpeg, en
  `.edicion/NN/` (la carpeta de trabajo del clip), con `reel.py musica`, el mismo motor de los reels.

Cada cosa entra a la huella solo en el clip que la lleva: un clip sin edición conserva la huella de
antes. Si la música no sale, el clip se entrega sin ella y `montaje.json` lo dice en `avisos`.

## Las opciones del video

Van en la clave `opciones` de `momentos.json`, no en la línea de comandos, así el plan dice con qué
se hizo.

```json
{
  "video": "...", "slug": "...",
  "opciones": {
    "velocidad": 1.1,
    "retraso_imagen": 0.05,
    "video_youtube": "https://youtu.be/<id>",
    "titulo_arriba": 300
  },
  "momentos": [ { "...": "...", "velocidad": 1.25, "miniatura": true } ]
}
```

| Opción del video | Qué hace |
|---|---|
| `velocidad` | Multiplicador horneado en el archivo, para todos los clips. `1.1` acelera sin cambiar el tono de la voz. Default: 1.1 |
| `retraso_imagen` | Cuánto llega tarde la imagen respecto de la voz en la grabación, en segundos, entre -0.5 y 0.5. Ver "La sincronía" |
| `video_youtube` | El link del video completo. Hace falta para la miniatura del clip que la lleva |
| `cta_segundos` | Cuánto dura la caja del llamado al final de la voz, en segundos del clip terminado (default: 3,5) |
| `placa_segundos` | Cuánto dura la cola con la miniatura, después de la voz, en los clips que la llevan (default: 3). No cambia con la velocidad |
| `titulo_arriba` | Distancia del título al borde, para respetar la interfaz de Instagram |
| `titulo_estilo` | `"franja"`: el título va sin caja, en el color de texto del subtítulo con el `titulo_resaltar` de cada momento en el color de resaltado (`subtitles.highlight` de `brand/brand.json`), desde el cuadro 0 hasta que entra la caja del llamado. Es para una fuente con la imagen entre franjas negras, donde el título va sobre la franja de arriba. Sin la clave, el título en caja clara. Entra en la huella solo en el plan que lo pide |

| Campo de cada momento | Qué hace |
|---|---|
| `velocidad` | La velocidad de ese clip. Pisa la del video: cambiar la del video no toca un clip que tiene la suya |
| `saturacion` | La saturación de ese clip, entre 0.5 y 2; sin la clave, 1, la del original. Se aplica con `eq=saturation` antes de quemar el texto, así el título y los subtítulos conservan sus colores |
| `llamado` | La palabra del catálogo que pide comentar, o `false`: cierra **sin** llamado. Sin el campo, la palabra por defecto de los clips (`por_defecto.clips` del catálogo). Una palabra que no está en el catálogo frena el montaje |
| `frase` | Una frase propia para la caja, en vez de la de su palabra en el catálogo. Nombra la palabra tal cual, en mayúsculas, sin comillas y en hasta 90 caracteres |
| `miniatura` | `true`: el clip termina con la cola de la miniatura del video completo. Sin el campo, no la lleva |
| `incluido` | `false` lo saltea sin cambiar la numeración |
| `correcciones` | Las correcciones del subtítulo de ese clip, `{"lo que dice mal": "cómo va"}`, encima de `correcciones.json` |
| `marca_agua` | `false`: el clip sale **sin** marca de agua. Sin el campo (o `true`), la lleva |
| `musica` | Un tema de la biblioteca debajo de la voz, muy bajo (22 LU por defecto, `lu_bajo_la_voz` lo cambia), o `false`. Lo mezcla `reel.py musica` |
| `encuadre` | `"vertical"` (la vertical tal cual) o `"pantalla"` (la ventana de la grabación horizontal) aunque `pantalla.py` decida otra cosa. Sin la clave, decide `pantalla.py` |
| `titulo_resaltar` | Con `titulo_estilo: "franja"`, el pedazo del título que va resaltado, tal como está escrito en `titulo` (sin importar mayúsculas). Si no está en el título, el título sale entero sin resaltar y `montar.py` lo avisa |
| `tipo_momento`, `pruebas` | El tipo de momento (tesis, escena, afirmación, dato) y las pruebas que pasa, como los dejó la elección. `montar.py` no los lee |

Un flag pasado a mano gana sobre el plan, y el plan sobre el default. Eso deja probar algo sin
escribir el archivo:

| Flag | Qué hace |
|---|---|
| `--velocidad X` | Pisa la velocidad del video y la de cada clip |
| `--retraso-imagen S` | Pisa `retraso_imagen` |
| `--cta-segundos S`, `--placa-segundos S` | Pisan la duración de la caja y de la cola |
| `--sin-cierre` | Monta sin cierre: ni llamado ni miniatura. Para renders de prueba |
| `--sin-edicion` | Monta solo la pasada de ffmpeg: sin música. La huella lo refleja |
| `--margen-abajo N` | Altura del subtítulo (default: 340) |

## El cierre: el catálogo de llamados

Un clip de un video largo cierra pidiendo comentar **una palabra del catálogo de llamados**, o sin
llamado. A quien la comenta le contesta una respuesta automática armada para esa palabra, en todos
los posts: nunca hay una respuesta armada por video ni por clip. La palabra es fija para su
respuesta; la frase que invita a comentarla puede cambiar por clip.

- **El catálogo vive en un solo lugar:** `brand/llamados.json`. Cada entrada dice la `palabra`, la
  `frase` por defecto (la de la caja), qué `recibe` quien la comenta y una nota sobre su `flujo`.
  `por_defecto` dice la palabra de los clips (`clips`) y la de los reels sueltos (`sueltos`).
  `montar.py` lee la palabra y la frase de cada clip de ahí (`llamados.py`), las quema y las anota en
  `montaje.json`. Sumar una palabra es sumarla al archivo **después** de que su respuesta exista: una
  palabra que nadie contesta es una promesa rota. **Con la lista `llamados` vacía, ningún clip lleva
  llamado.** `python tools/clips/llamados.py` lista el catálogo y lo valida.
- **Por clip:** `llamado: "<PALABRA>"` o `llamado: false` en el momento, y si hace falta, `frase`
  con una frase propia que nombre la palabra.
- **La miniatura del video completo es la excepción**, para un clip puntual: `miniatura: true` en
  el momento. Pide `video_youtube`.
- **Va en dos tiempos:**
  1. **Mientras la persona habla, los últimos `cta_segundos`** (3,5 s del clip terminado, a
     cualquier velocidad), si el clip lleva llamado. Una caja de vidrio con los colores de la marca
     flota sobre la pantalla, centrada entre la franja de Instagram y la costura con la cámara. A la
     izquierda, el cuadro con un globo de comentario; a la derecha, la frase en dos tiempos: hasta
     la palabra, grande, con la palabra en una pastilla del color de acento; lo que sigue, más chico.
     La palabra va sin comillas, para que nadie las copie en el comentario. Entra en 0,35 s, con un
     fundido y subiendo un poco, y se queda hasta el final de la voz. Nunca arranca antes de que se
     apague el título: en un clip corto se acorta la caja, no el título.

     **Por qué 3,5 s.** Una frase de largo normal se lee en unos 2,5 s después de que la caja
     entra; 3,5 s dejan margen para una frase propia y son un cuarto de un clip de 15 s.
  2. **Solo si el clip lleva la miniatura, cuando termina de hablar, una cola de
     `placa_segundos`** (3 s), en silencio: fondo negro, la misma caja en el mismo lugar, quieta, y
     la miniatura del video completo debajo. Entra con un encadenado corto y cuenta en la duración
     del clip. Sin miniatura no hay cola: el clip termina con la voz.

### Se niega a montar si falta algo

Antes de renderizar nada, `montar.py` revisa que el cierre de los clips de la corrida se pueda
armar. Si no, sale sin tocar ningún clip y dice cómo arreglarlo:

| Falta | Cómo se arregla |
|---|---|
| `llamados.json` no se puede leer, o una palabra no es de 2 a 12 letras en mayúsculas, o su frase no la nombra, o la palabra por defecto no está en el catálogo | Se corrige el archivo |
| Un clip pide una palabra que no está en el catálogo | Se corrige el momento, o se suma la palabra al catálogo cuando su respuesta ya existe |
| La `frase` de un clip no nombra su palabra tal cual, tiene comillas o pasa los 90 caracteres | Se corrige la frase del momento |
| Un clip lleva la miniatura y el plan no tiene `video_youtube` | Se carga el link en `opciones`, o se le saca la miniatura al clip |
| El link no es de un video de YouTube | Se corrige en `opciones` |
| `miniatura.jpg` o `miniatura.json` | `miniatura.py <link> <carpeta>` |
| La miniatura es de otro video | `miniatura.py <link> <carpeta> --rehacer` |

Un clip que sale con la miniatura de otro video es una promesa rota que se descubre recién
publicada; por eso se niega en vez de seguir. Para un render de prueba, `--sin-cierre` saca el
cierre y no pide nada de esto.

## La sincronía

`retraso_imagen` corrige una grabación que trae la imagen corrida respecto de la voz. La imagen se
recorta ese tanto más tarde que el audio; el audio no se mueve, y con él no se mueven los
subtítulos. Un valor negativo corre la imagen para el otro lado. Se mide contra una versión de
referencia (por ejemplo, la publicada en YouTube) y, si el valor se mantiene en todo el video, se
escribe una vez en `opciones`.

El valor va en segundos: `0.05`, no `50`. Fuera de -0.5 a 0.5, `montar.py` sale con un error, porque
casi seguro es un valor escrito en milisegundos.

## No rehace lo que no cambió

Cada clip guarda en `montaje.json` una **huella** de lo que lo produjo. Al volver a montar, el que
no cambió se saltea y lo dice. Cambiar un título rehace ese clip y sólo ese.

La huella sale de lo que efectivamente se renderiza, no de lo que se pidió:

- el título, los tramos ya ajustados y las palabras ya corregidas;
- la velocidad del clip y `retraso_imagen`;
- el cierre: la palabra, la frase, la caja (su versión, `VERSION_CAJA` en `llamados.py`, y dónde
  va) y `cta_segundos`, si lleva llamado; el contenido de la miniatura y `placa_segundos`, si la
  lleva;
- la marca de agua (su imagen, tamaño y lugar), si la lleva;
- los colores de la marca, cuando no son los del tema de partida;
- los ajustes de render (tipografía, tamaños, calidad);
- la versión del montaje (`MOTOR` en `montar.py`), que sube cuando un cambio del script cambia lo
  que sale del mismo plan.

No entra la fecha de `palabras_medium.json`: volver a transcribir rehace sólo los clips cuyo texto
cambió. Tampoco la velocidad del video para un clip que tiene la suya.

Cada entrada de `montaje.json` guarda además una **foto del plan** del que salió el clip,
`origen: {momento, opciones}`, para saber si un clip quedó desactualizado respecto del plan.

`--rehacer` fuerza todos. `--momento N` (repetible) monta sólo esos, para probar uno; los demás
conservan su entrada en `montaje.json`. `--solo N` monta los primeros N y también conserva el
resto.

Cada clip se renderiza a un temporal, `.montando-NN.tmp`, y recién al terminar reemplaza al
`.mp4`: si el render se corta, el clip anterior sigue entero. `montaje.json` se escribe después de
cada clip.

## Si el modelo escribió mal un término

Un `correcciones.json` al lado del plan reemplaza texto antes de quemarlo. Acepta palabras sueltas
y frases enteras:

```json
{
  "menichat": "ManyChat",
  "anda": "andá",
  "y vender auditoría": "ni vender la auditoría"
}
```

Las frases hacen falta cuando el error no es una palabra sino una construcción: cambiar `y` por
`ni` palabra por palabra rompería todos los demás `y` del clip. Un término que Whisper escribe mal
en todos los videos va al glosario de la persona, `brand/glosario.json`, y se corrige solo desde la
transcripción.

**Esto corrige cómo el modelo escribió algo, no lo que la persona dijo.** Si hay duda sobre un dato
—un precio, un número—, se resuelve mirando el video, no eligiendo la transcripción que suena
mejor.

## Qué deja

En `workspace/clips/<slug>/`:

| Archivo | Qué es |
|---|---|
| `NN-<titulo>.mp4` | Los clips, 1080x1920 a 30 fps. El número es la posición en el plan |
| `montaje.json` | Qué se montó: tramos, velocidad, si se cortó por un hueco, la huella y la foto del plan, y el cierre: `cierre` (`llamado` o `null`), la palabra en `llamado`, la frase de la caja en `frase`, `miniatura` y `marca_agua` |
| `progreso.json` | Por dónde va, mientras corre |
| `NN.ass` | Los subtítulos y el título de cada clip, por si hay que revisarlos |
| `.edicion/llamado-<huella>.png` | La caja del llamado de cada frase, la que superpone el montaje |
| `.montando-NN.tmp` | El clip que se está renderizando. Desaparece al terminar |

Un momento marcado `"incluido": false` se saltea **pero se sigue contando**: excluir el segundo de
tres deja `01` y `03`. El número está atado a la posición en el plan, y renumerar desalinearía lo
que ya se haya decidido sobre cada clip.

## La entrega

Se informa la ruta de cada clip, su duración, la palabra del llamado, si lleva música (y cuál, con
su licencia) y los avisos de `montaje.json`. Se miran con Read dos cuadros de cada clip, uno del
título y uno de la caja del llamado, sacados con
`ffmpeg -ss <segundo> -i "<clip>.mp4" -frames:v 1 cuadro-<segundo>.png` en la carpeta de trabajo:
que el título y el subtítulo se lean y la caja no tape la cara.

## Qué NO hace

- **No publica.** Los clips quedan en disco esperando que una persona decida qué sale.
- **No arma las respuestas automáticas.** Cada palabra del catálogo la contesta una respuesta que la
  persona arma una vez, antes de usar la palabra.
- **No elige momentos.** Eso es `sacar-clips`, y el criterio vive en un solo lugar.
- **No inventa lo que se dijo.**
- **No sigue la cara al recortar.** El recorte de una fuente que no es vertical es fijo y al
  centro (ver "Lo que decide solo").
- **No saca subtítulos que ya vienen quemados.** El `video` del plan tiene que venir sin ellos: la
  grabación vertical, la original o el cuerpo sin subtítulos de `editar-yt-low`, nunca el video
  entregado (ver `sacar-clips`, "De qué archivo se sacan"). Si `momentos.json` apunta a uno de
  esos, se dice y no se monta.
