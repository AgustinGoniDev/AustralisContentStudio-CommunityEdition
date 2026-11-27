# El estilo de los gráficos

**Es un punto de partida: ajustalo a tu gusto.** Lo que está acá es criterio, no código: qué se
anima, cuánto, con qué tipo, el ritmo de la cámara y de los sonidos. Si querés más gráficos, menos
movimiento, otros sonidos o la tesis más larga, se cambia en este archivo y la edición siguiente lo
toma. Los colores y las tipografías no se cambian acá: salen de `brand/brand.json`.

Se lee entero antes de escribir un plan (el formato está en [`plan.md`](plan.md)). El código hace
cumplir lo mecánico (que una palabra exista, que la cámara no corte a la persona, que nada se pise
con la ventana); lo que está acá es lo que el código no puede decidir: qué se anima, cuánto y con qué
intención.

El lenguaje es el de los reels (`tools/motion/mg_reel.py`), llevado a 16:9.

## Representación, no subtítulo

Es la regla que va antes que todas. **Antes de escribir un gráfico se decide qué objeto o qué escena
representa la idea.** Si la animación es texto que repite lo que la persona está diciendo, no es una
animación: es un subtítulo, y se reescribe. El texto en pantalla queda como etiqueta de pocas palabras
o como el dato que no se dice (una unidad, una fuente).

La pregunta es qué forma tiene la idea:

| La idea es… | Se representa con… |
|---|---|
| Un proceso, algo que se transforma en otra cosa | Una `escena`: los objetos de cada paso y lo que viaja entre ellos (un navegador que suelta cuadros que vuelan a un archivo). `recorrido` si los pasos se nombran uno por uno |
| Un número, una cantidad | `contador`, o una `escena` donde la cantidad se ve: una `pila` que crece mientras un `numero` cuenta, una `grilla` que se marca |
| Una comparación | `versus` o `barras` |
| Un umbral (a partir de cuántos conviene) | Una `escena` con `persona`s que se encienden de a una y la que cruza el umbral, que dispara |
| Algo técnico por dentro | `ascii` (la imagen hecha de su código) o `wireframe` (el objeto dibujado en líneas) |
| Una herramienta o una marca | `logos`, a color si está en `brand/assets/logos.svg`; si no, con su nombre |
| Quién habla | `zocalo` |
| La tesis del video | `cinetica` sobre `malla` |

**La tipografía cinética a pantalla completa es para la tesis**: una vez por video, como mucho dos.
**Dura un segundo, más o menos, y dice la frase literal** que se escucha en ese momento, en tres a
cinco palabras: nunca un resumen ni una paráfrasis (una tesis larga con un texto que no es la frase
se lee como un cartel, no como un énfasis). `texto` y `pantalla` quedan para la frase que no tiene
objeto; si se puede dibujar, se dibuja.

## Los cuatro estilos

Todos usan la paleta y las tipografías de la marca, los logos a color, y comparten las curvas y los
tiempos de abajo.

- **Wireframe 3D** (`escena`, `wireframe`). Objetos dibujados en líneas de acento con brillo, que
  entran girando en 3D mientras el trazo se dibuja: un navegador, una pila de cuadros, una placa, una
  grilla, una hoja con lupa, un archivo, una tira de película. Es el estilo de lo técnico y de los
  procesos. Con `"piso": true` la escena se apoya en una grilla en perspectiva.
- **Tipografía cinética** (`cinetica`). Palabras que golpean, suben de su máscara, se barren o se
  deforman, cada una cuando se dice, con una palabra de énfasis que late y estalla. Solo para la tesis.
- **Gradient mesh** (`malla`, y de fondo en `cinetica` y en `inserto`). Manchas de la marca que se
  mueven despacio sobre el fondo profundo, nunca un degradado plano. Para pantallas completas, para
  abrir un bloque y como transición.
- **ASCII** (`ascii`). Una imagen que se arma con caracteres: por defecto, líneas reales del código
  que escribe esta herramienta, así "es código, no video" es literal. La fuente puede ser una figura,
  una imagen, un tramo del propio video o una frase que se desarma en sus letras y se rearma como otra
  hecha de código. Todo se calcula antes, en Python.

Densidad de cada uno: una escena tiene como máximo cuatro objetos en pantalla a la vez; un ASCII,
un bloque; la malla nunca se queda más de cuatro segundos sin algo encima.

## Las reglas de oficio

Vienen de motion-architect (MIT; ver `tools/motion/THIRD_PARTY.md`):

- **Las entradas desaceleran.** Lo que entra llega rápido y frena (curva `entra`). Lo que se mueve en
  pantalla acelera y frena (`mueve`). Lo que sale acelera al irse (`sale`). Nunca una salida que
  frena ni una entrada lineal.
- **Nada escala desde 0.** Lo mínimo es 0,6 y casi siempre va con opacidad y desenfoque: un objeto que
  nace de un punto se ve como un error de render.
- **Una sola cosa grande a la vez.** Si entra algo grande, lo anterior se apaga o se va. Dos titulares
  compitiendo no se leen.
- **Toda curva tiene un motivo.** El rebote (`back.out`) es para lo que tiene que sentirse físico (una
  ficha, un número que llega); la inercia (`power2.inOut`) es para la cámara; el seno es para lo que
  respira (una deriva, un vaivén).

## El sistema de movimiento

| Qué | Curva | Duración |
|---|---|---|
| Palabra que sube de su máscara | `entra` | 0,52 s, empieza 0,12 s antes de que se diga |
| Palabra que se va | `sale` | 0,24 s |
| Tarjeta que sale de la profundidad (3D) | `back.out(1.25)` | 0,66 s, desde 58° en X, −320 en Z y 10 px de desenfoque |
| Ficha que gira | `back.out(1.5)` | 0,6 s; cada paso gira 180° en 0,55 s con `mueve` |
| Número que llega | `back.out(2)` sobre un golpe de escala 1,22 → 1 | 0,5 s, en la palabra del número |
| Partículas | `power3.out` | 0,65 a 1 s, en el mismo cuadro que el golpe |
| Trazo a mano | `mueve` | 0,4 a 0,55 s, en la palabra que lo pide |
| Salida de cualquier bloque | `sale` | 0,26 a 0,3 s, con desenfoque de 12 px |
| Golpe de cámara | `power2.out` al ir, `sine.inOut` al volver | 0,09 s y 0,55 s |
| Viaje de cámara (zona, reencuadre) | `power2.inOut` | 0,6 a 0,7 s de ida y de vuelta |
| Acercamiento lento y deriva | `sine.inOut` | todo el tramo, y 0,8 s de vuelta |

**El ancla es la palabra.** Un gráfico entra 0,2 s antes de su palabra de `desde` y se va 0,2 s antes
de la de `hasta`; cada palabra de un texto cinético entra cuando se dice, buscada hacia adelante desde
el ancla. Nunca se ubica nada por segundo.

## La cámara

La cámara es lo primero, y es lo que más cambia la sensación del video. Se mueve poco y con motivo:

- **Acercar**: un zoom lento sobre la persona mientras desarrolla una idea. Entre 1,08 y 1,15.
- **Golpe**: un zoom de 0,09 s en la palabra que importa (una cifra, un "esto cambia todo"). 1,05 a
  1,08, con sacudida solo si el momento lo pide. Los contadores y la pantalla completa ya traen el suyo.
- **Reencuadre**: la persona se corre hacia un costado y le deja lugar a lo que entra del otro lado.
  Va siempre junto con un gráfico grande del lado libre.
- **Deriva**: un movimiento casi imperceptible (1,03 a 1,05) para que un tramo largo sin gráficos no
  quede plano.
- **Zona**: un zoom a una parte de la pantalla grabada para que se lea (un botón, un número, una línea
  de código). Es el único movimiento que puede dejar a la persona fuera de cuadro.

Los topes de zoom están medidos sobre una grabación de 2560x1440: sobre la persona, **1,4** (la imagen
de una webcam es más blanda que sus píxeles y aguanta ese zoom sin perder detalle visible); sobre la
pantalla, **1,6** (el texto de pantalla es nítido a tamaño nativo y cualquier zoom lo ablanda; 1,6 es
el punto en que un texto de interfaz de 17 px se lee a 1080p sin volverse una mancha). Están en
`tools/animar/camara.py`, con su medición.

**A cámara completa el tope práctico es 1,3**: en un recorte a tamaño real, 1,2 y 1,3 se ven igual de
nítidos que 1,0 y 1,5 ya se ve más blando. Un reencuadre va de 1,15 a 1,25. Es una medición sobre una
sola cámara: con otra, se mira en la hoja de contacto.

**Lo que se protege es de la frente al mentón**, no el pelo: un plano cerrado que recorta la parte de
arriba del pelo es un encuadre normal, y protegerlo prohibiría cualquier zoom en un plano cerrado.

**A cámara completa los gráficos van del lado libre con `"velo": "corto"`**, que se termina en el 45 %
del ancho: el velo largo oscurece la cara.

**A cámara completa, un reencuadre largo puede cortar la cabeza** si la persona se mueve durante el
sostenido: el plan lleva `"persona": "union"` (ver `plan.md`). Y un `versus` con
`"lado": "izquierda"` ocupa dos tercios del cuadro y tapa la cara aun reencuadrada: ahí van
tarjetas con pasos. La tarjeta, a su vez, mide casi medio cuadro: con la persona cerca del centro
(el reencuadre no puede correrla más allá del borde de la imagen), van `lista` o `texto` con
`"velo": "corto"`, que ocupan solo lo que mide su texto.

**La cara nunca queda cortada en reposo.** En cualquier momento en que la cámara está quieta o
sostenida, la persona está entera en cuadro o entera afuera; la validación lo revisa cuadro por cuadro
y frena el plan si no. Solo durante el viaje de un zoom a una zona el borde puede cruzarla.

Una sola cosa mueve la cámara a la vez: un movimiento tiene que haber vuelto antes de que empiece el
siguiente, y dos golpes van separados por lo menos 0,7 s.

## Densidad

De partida, **como máximo 4 gráficos y 3 movimientos de cámara por minuto**, y nunca dos gráficos
grandes seguidos sin al menos 3 segundos de video limpio entre los dos. Es un criterio de partida, no
una medición: se ajusta acá con lo que apruebes de tus primeros videos.

**Nada queda quieto.** Un gráfico entra, dice lo suyo y se va: no pasa más de unos 8 segundos en
pantalla sin una acción nueva. Si la palabra que cierra la idea llega más tarde, el gráfico se va y
vuelve a entrar en esa palabra, o la idea se parte en dos gráficos. Una escena que espera quieta su
última acción durante medio minuto se ve como un error.

Qué se anima, con la representación de la tabla de arriba:

- una cifra que se dice;
- una comparación;
- un proceso o un paso a paso que se nombra;
- un umbral;
- algo técnico que se explica por dentro;
- una herramienta o una marca que se nombra;
- una fuente que se cita (captura);
- la tesis del video (una o dos veces);
- algo en la pantalla grabada que hay que mirar (zona, trazo).

Qué no se anima: lo que ya está escrito en la diapositiva que se ve en ese momento, salvo que el
gráfico agregue algo (un número que cuenta, un énfasis); y nada en los primeros segundos de un tramo
si la presentación animada ya viene adelante.

**Los subtítulos ocupan la franja de abajo** (desde y=1160 de 1440): ningún gráfico pone texto ahí.
En las pantallas completas no hay subtítulos, y debajo del zócalo van a la derecha.

## Los colores y las letras en el plan

Los tipos ya traen la marca: el acento para las palabras con `*asterisco*`, el fondo profundo y el de
las tarjetas, el de peligro para lo que sale mal, y un acento claro (el acento mezclado hacia el
blanco) para brillos y bajadas. Cuando un campo del plan pide un color, va con las variables de la
marca, nunca con un hex:

| Variable | Para qué |
|---|---|
| `var(--accent)` | palabras con acento, nodos, barras, trazos, partículas |
| `var(--accent-soft)` | brillos, bajadas, la ficha del "vs" |
| `var(--danger)` | el lado "malo" de un versus, un trazo de advertencia (`"color": "coral"` en un `trazo`) |
| `var(--deep)`, `var(--elevated)` | velos y fondos de tarjeta |
| `var(--text)` | texto sobre el fondo oscuro |

Las letras son las cuatro de `fonts` en `brand/brand.json`:

- `titles`, en su peso más grueso, para todo lo que se lee de un golpe: palabras cinéticas, números,
  títulos.
- `emphasis` en itálica, en el color de acento, para la palabra que importa (`*así*` en el plan).
- `mono` en mayúsculas, con un punto de acento, para los chips, el ASCII y el rol del zócalo.
- `body` para filas y pies.

En el tramo de pantalla con la cara en un recuadro, los objetos van del otro lado del recuadro y
debajo de su borde; a cámara completa, del lado que deja libre el reencuadre.

Los logos van **a color**, como están en `brand/assets/logos.svg`: nunca se recolorean ni se ponen en
blanco, y van sobre el oscuro de la marca.

Todo lo que va sobre la pantalla grabada lleva un velo oscuro detrás (el velo lateral o el central),
porque la diapositiva de atrás tiene texto y dos textos encimados no se leen.

## Efectos de sonido

Son los de los reels (`tools/motion/mg_reel.py`, tabla `SONIDOS`), y cada tipo trae los suyos:

| Sonido | Cuándo |
|---|---|
| `whoosh` | lo grande que entra o barre: pantalla completa, transición, celular |
| `whoosh_corto` | un bloque que entra o sale, un trazo |
| `campana` | el número que llega |
| `switch` | una ficha que gira, una barra que crece |
| `click` | el conteo de un número, una marca sobre una captura |
| `glitch` | el glitch |
| `pop`, `pop2`, `golpe` | una fila, un nodo, un logo, un golpe de cámara: apagados de partida (abajo) |

Van entre 0,25 y 0,7 de volumen y se mezclan sobre la voz sin tocarla; `volumen_sfx` del plan los
escala a todos.

**De partida, sin impactos.** Todo plan lleva `"sin_sonidos": ["pop", "pop2", "golpe"]`: en un video
horizontal, con la voz en primer plano, esos impactos suenan como alguien golpeando el escritorio o el
micrófono. Los tipos los siguen pidiendo solos; la lista los apaga en todo el plan. Si te gustan,
sacalos de la lista acá y en el plan. La tabla `SONIDOS` de `mg_reel.py` no se toca: la comparten los
reels.
