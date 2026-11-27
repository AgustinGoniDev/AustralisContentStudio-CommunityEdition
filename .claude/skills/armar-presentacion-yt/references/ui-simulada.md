# UI simulada y componentes de producto

Interfaces **reconstruidas en HTML**, no capturadas. Una conversación de mensajería o una ventana de
terminal dibujadas con CSS le ganan a un screenshot por tres razones: quedan nítidas a 1080p, toman
los colores de la marca, y **pueden animarse**. En una slide sobre "el agente responde en mensajes
cortos con espera entre uno y otro", los mensajes entrando de a uno no son decoración: son el
contenido.

Nada de esto requiere subir imágenes.

---

## 1. `ui-chat` — conversación simulada

Cada mensaje lleva `style="--m:N"`. El escalonado es de 700ms, que es lo que se lee como la espera
entre un mensaje y el siguiente.

| Clase | Rol |
|---|---|
| `.msg.sale` | lo que escribe la persona (derecha, en el acento) |
| `.msg.entra` | lo que responde el agente (izquierda, gris) |
| `.msg.crudo` | salida sin formatear, para el contraste (izquierda, rojo tenue, más chica) |
| `.msg-typing` | los tres puntitos pulsando antes de una respuesta |
| `.hora` | timestamp mono adentro de la burbuja |

```html
<div class="ui-chat">
  <div class="chat-head">
    <div class="chat-avatar"><svg class="icon icon-sm icon-accent"><use href="#i-message"/></svg></div>
    <div><p class="chat-nombre">{CANAL}</p><p class="chat-sub">{ACLARACIÓN}</p></div>
  </div>
  <div class="chat-cuerpo">
    <div class="msg sale" style="--m:0">{LO_QUE_PIDE}</div>
    <div class="msg-typing" style="--m:1"><i></i><i></i><i></i></div>
    <div class="msg entra" style="--m:2">{RESPUESTA_1}<span class="hora">10:14</span></div>
    <div class="msg entra" style="--m:3">{RESPUESTA_2}<span class="hora">10:15</span></div>
  </div>
</div>
```

**Los timestamps tienen que avanzar de forma creíble.** 10:14 / 10:14 / 10:15, no 10:14 / 11:02.
El detalle es lo que hace que se lea real.

## 2. `ui-ventana` — ventana con chrome de escritorio

Para mostrar un archivo, un comando o una configuración. Los tres puntos del semáforo y el título en
mono le dan a un bloque de texto el peso de "esto es una cosa real". El isotipo de la marca va a color
en la punta derecha de la barra: es la firma. Si `brand/brand.json` no tiene isotipo, el script del
deck saca el `<img class="ui-marca">` y la barra queda con el semáforo y el título.

```html
<div class="ui-ventana">
  <div class="ui-barra">
    <div class="ui-semaforo"><i></i><i></i><i></i></div>
    <p class="ui-titulo">{NOMBRE_DEL_ARCHIVO}</p>
    <img class="ui-marca" alt="">
  </div>
  <div class="ui-cuerpo">…</div>
</div>
```

No la sangres al borde: en la escena vertical se corta. Lo que la hace ver como una ventana de
verdad es el semáforo y el título en mono, no que toque el margen.

## 3. `tabla-def` — clave mono + hairline

**El reemplazo por defecto de las cards en cualquier lista.** Clave en mono crema a la izquierda,
explicación en sans a la derecha, filas separadas por 1px. Cero rectángulos redondeados.

```html
<div class="tabla-def">
  <div class="fila"><p class="clave">{CLAVE}</p><p class="valor">{QUÉ_ES}</p></div>
</div>
```

Las claves van en minúscula y cortas: `loop`, `agents.md`, `modo prueba`, `volver atrás`. Si una
clave necesita más de tres palabras, no es una clave: es un título y va en otro layout.

## 4. `chapa` — ubicación del espectador

Punto + píldora mono con número de bloque y nombre de sección. Ubica sin ocupar espacio. Reemplaza
al `chip` cuando el deck tiene bloques declarados.

```html
<div class="chapa reveal" style="--i:0">
  <div class="chapa-dot"></div>
  <div class="chapa-pill"><b>03</b> · {NOMBRE_DEL_BLOQUE}</div>
</div>
```

El número es el **bloque del video**, no el número de slide: el espectador sigue el bloque, no la
slide.

## 5. `marca-logo` — marca de agua del isotipo

```html
<img class="marca-logo" alt="">          <!-- abajo a la derecha, cortado por el borde -->
<img class="marca-logo izq" alt="">      <!-- abajo a la izquierda -->
```

El `src` lo pone el script del deck con el isotipo de `brand/brand.json` (data URI, para que el
archivo siga siendo autocontenido; lo escribe `sincronizar-motor.py`). Va al 5,5% de opacidad sobre
oscuro y 9% sobre crema: tiene que sentirse, no leerse. **Sin isotipo en la marca, el script saca la
imagen** y la slide queda igual, sin hueco: no hace falta otra versión del deck.

**Una sola marca de agua por slide, y nunca en una slide que ya tenga `marca-agua` de texto.**
Reservala para la apertura, los cierres de bloque y las slides con mucho aire.

---

## Reglas

- La UI simulada no compite con el titular: el titular manda, la interfaz demuestra.
- **Máximo dos ventanas o dos chats por slide.** Con tres ya no se lee ninguno.
- Los textos adentro de la UI son literales y creíbles. Nada de "Lorem" ni de "Ejemplo 1".
- Si la slide muestra el contraste entre dos salidas, las dos columnas tienen que arrancar con el
  **mismo mensaje de entrada**. Es lo que hace evidente que cambió la salida y no el pedido.
