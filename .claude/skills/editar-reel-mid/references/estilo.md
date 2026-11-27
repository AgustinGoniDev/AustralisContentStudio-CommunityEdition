# Los gráficos de un reel

**Es un punto de partida: ajustalo a tu gusto.** Lo que está acá es criterio, no código: cuántos
gráficos van por minuto, qué tipo va con cada momento, el ritmo de la cámara y de los sonidos. Si
querés más gráficos, menos movimiento o una placa distinta, se cambia en este archivo y la edición
siguiente lo toma. Los colores y las tipografías no se cambian acá: salen de `brand/brand.json`.

Se lee entero antes de escribir `mg/plan.json`. Los campos de cada tipo están en el docstring de
`tools/motion/mg_reel.py`.

## Representación, no subtítulo

Es la regla que va antes que todas. **Antes de escribir un gráfico se decide qué objeto o qué escena
representa la idea.** Si la animación es texto que repite lo que la persona está diciendo, no es una
animación: es un subtítulo, y se reescribe. El texto en pantalla queda como etiqueta de pocas palabras
o como el dato que no se dice.

## Lo que el método pide en pantalla

El paso 9 de `method/producir-reels.md` pide dos textos en todo reel nativo. Salen de la carpeta del
reel, nunca se inventan:

| Del reel | En el plan |
|---|---|
| `TEXTO 1` de `reel.md`: el gancho escrito, 6 palabras como máximo, sin repetir textual lo que se dice | `titulo` con `"desde": 0`, `"top": 180` y `"paralelo": true`, hasta el final del gancho dicho |
| `TEXTO 2` de `reel.md`: el dato o la frase que ancla, 8 palabras como máximo | Una `tarjeta` o una `cinetica` en el desarrollo, anclada a la palabra que lo dice |
| `PLACA FINAL`: `COMENTÁ <PALABRA>`, con la `palabra` de `reel.json` | Un `impacto` desde la palabra del pedido dicho (o la última palabra, en un documentado) con `"duracion": 10`: cubre la cola congelada que suma `reel.py encuadrar`, y `mg_reel` lo corta en el final |

La palabra es la del ángulo, tal cual está en `brand/canales.md`: es la que escucha la respuesta
automática del mensaje directo.

## Qué gráfico para qué momento

| Momento | Tipo de `mg_reel` |
|---|---|
| El gancho, al arrancar | `titulo` con `paralelo`, `top: 180` |
| Una duda o un problema | `cinetica` con un ícono en `var(--danger)` |
| Algo que cambia de estado, o una herramienta que se nombra | `tarjeta` con pasos (un ícono, o un logo si está en `brand/assets/logos.svg`) |
| Pedirle algo a una IA o escribir un comando | `tipeo`, que escribe mientras se dice |
| Una respuesta, un mensaje, el resultado a gusto de la persona | `burbuja` |
| Dos cosas que se juntan | `union` |
| Un antes y un después | `versus` |
| El pedido final | `impacto` (la placa) |

## Las zonas de la pantalla (1080x1920)

| Zona | Dónde | Qué va |
|---|---|---|
| Arriba de todo | 0 a 270 px | La interfaz de Instagram. Solo el texto del gancho, en `top: 180` |
| La cara | de unos 260 px al mentón | Nada, salvo la placa a pantalla completa |
| El pecho | del mentón más 55 px hasta y=1490 | Los gráficos chicos: `cinetica`, `tarjeta`, `tipeo`, `burbuja`, `union` |
| El subtítulo | la línea de y=1513 a 1569 (la entrada 9:16 de `subs.py`) | Nada |
| El riel derecho | x mayor que 980 | Los botones de Instagram: mejor no pasarse |

- **El `top` de un gráfico del pecho sale del mentón** que imprime `reel.py encuadrar` para cada
  encuadre: entre 55 y 100 px debajo. En una prueba con el mentón en 1133 a zoom 1,00 y en 1201 a
  1,06, las tarjetas con `"top"` entre 1240 y 1300 quedaron entre la cara y el subtítulo.
- **El zoom baja el mentón** (mentón × zoom). Un tramo con un gráfico en el pecho lleva poco zoom; los
  encuadres cerrados van donde no hay gráfico.
- **En una pantalla completa no hay subtítulo**: `reel.py armar` imprime los rangos para
  `subs.py capturar --ocultar`.

## El nivel medio

Los gráficos acompañan, no empujan.

- **Densidad:** como máximo 4 gráficos por minuto (en un reel de 30 a 45 segundos, 2 o 3), uno a la
  vez, más el gancho y la placa. Ninguna pantalla completa salvo la placa.
- **Nada queda quieto:** un gráfico entra, dice lo suyo y se va; no pasa más de unos 8 segundos en
  pantalla sin una acción nueva.
- **Cámara:** sin golpes. Los movimientos son reencuadres en `encuadre.json`, **solo en una costura**
  (donde un corte deja un salto de imagen) y alternando entre 1,00 y 1,08: como máximo 3 por minuto.
- **Sonido:** solo el que trae cada tipo al entrar, con `"volumen_sfx": 0.8`. Sin `sfx` sueltos ni
  barridos. `"sonido": false` apaga todos; `"sonido": {"pop": null}` apaga uno.
- **Opciones globales:** `"intensidad": 1.0` y `"entrada": "suave"`. Sin `golpes_en_pasos`,
  `estallidos_en_pasos`, `brillo_en_entradas`, `letras` ni `sacudida_glitch`.

## El movimiento

- **Las entradas desaceleran** (curva `entra`), lo que se mueve en pantalla acelera y frena (`mueve`),
  lo que sale acelera al irse (`sale`). Nunca una salida que frena ni una entrada lineal.
- **Nada escala desde 0**: lo mínimo es 0,6, casi siempre con opacidad y desenfoque.
- **Una sola cosa grande a la vez.**
- **El ancla es la palabra.** Un gráfico entra un poco antes de su palabra de `desde` y se va antes de
  la de `hasta`; cada palabra de un texto cinético entra cuando se dice. Nunca se ubica nada por
  segundo.

## Los colores y las letras en el plan

Los tipos ya traen la marca: el acento para las palabras con `*asterisco*`, el fondo profundo y el de
las tarjetas, el de peligro para lo que sale mal. Cuando un campo del plan pide un color (el de un
ícono, el de unas partículas), va con las variables de la marca, nunca con un hex:

| Variable | Para qué |
|---|---|
| `var(--accent)` | lo que se resalta, lo que sale bien |
| `var(--danger)` | una duda, un error, el lado malo de una comparación |
| `var(--text)` | texto sobre el fondo oscuro |
| `var(--accent-light)` | brillos y bajadas |

Las letras son las cuatro de `fonts` en `brand/brand.json`: `titles` para lo que se lee de un golpe,
`emphasis` en itálica para la palabra que importa, `mono` en mayúsculas para los chips y `body` para
lo demás.

Los logos van **a color**, como están en `brand/assets/logos.svg`: nunca se recolorean.

## Efectos de sonido

Cada tipo trae los suyos (tabla `SONIDOS` de `mg_reel.py`):

| Sonido | Cuándo |
|---|---|
| `whoosh` | lo grande que entra o barre: la placa |
| `whoosh_corto` | un bloque que entra o sale |
| `pop`, `pop2` | una tarjeta o una burbuja que aparece |
| `campana` | un número que llega |
| `switch` | una ficha que gira |
| `tecla`, `click` | el tipeo |
| `glitch` | el glitch |

Van entre 0,25 y 0,7 de volumen y se mezclan sobre la voz sin tocarla; `volumen_sfx` del plan los
escala a todos.
