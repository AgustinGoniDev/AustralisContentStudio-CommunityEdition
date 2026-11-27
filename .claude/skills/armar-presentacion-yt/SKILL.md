---
name: armar-presentacion-yt
description: "Trigger: armá la presentación del video, slides para el video de YouTube, presentación YT, el deck del video, /armar-presentacion-yt. Genera el deck HTML de un solo archivo, con los colores, las tipografías y el isotipo de brand/brand.json, para mostrar en cámara detrás de quien presenta (paso 8 de method/producir-video-youtube.md), desde el `## Brief de slides` del video.md del video. Lo deja como YT-<slug>.html en la carpeta del video. NO es el tablero de un video con forma de grafo (armar-presentacion-canvas), ni un carrusel de Instagram (armar-carrusel), ni la edición de la presentación grabada (editar-yt-mid)."
license: MIT
metadata:
  author: australis-ai
  version: "1.0"
---

# Armar la presentación de un video

Genera un deck HTML de un solo archivo, de layout fluido, para mostrar en cámara detrás de quien
presenta y en la escena vertical de OBS con la misma ventana. **Solo las slides que aparecen en
cámara**: nada de portadas de índice, checklists, cierres ni pedidos.

Es el paso 8 de `method/producir-video-youtube.md`. El brief lo deja `generar-yt-video` en el
`video.md` del video, sección `## Brief de slides`. En un video de servicio, ese brief ya pasó la
búsqueda de anonimato del paso 7: por eso el texto va literal y no se suma nada que no esté en él.

**La marca sale de `brand/brand.json`.** El deck lleva en el `<head>` el bloque del tema (las
tipografías y los colores como variables CSS) y el isotipo como data URI; los pega
`assets/sincronizar-motor.py`. Ningún color ni tipografía se escribe a mano en el deck. Con la marca
sin completar, el deck sale con el tema de partida y sin isotipo.

## Cuándo se usa

| La idea es… | Capacidad |
|---|---|
| Una secuencia de afirmaciones, una lista de conceptos, un argumento lineal; o necesita escenas animadas | Esta |
| Un sistema con partes conectadas, un flujo que se ramifica, una comparación de caminos | `armar-presentacion-canvas` |
| Nueve láminas para Instagram | `armar-carrusel` |

## Qué necesita

Nada para armarlo: Python (para `sincronizar-motor.py`) y un navegador para abrirlo. Las tipografías
del tema de partida las baja el navegador de Google Fonts, así que el deck las muestra con red; una
tipografía propia con su archivo en `brand/fonts/` viaja embebida y no la necesita. El verificador
opcional (`assets/verificar.py`) usa Playwright con su Chromium. Traer un logo
(`assets/traer-logos.js`) usa Node y red.

## Antes de empezar

Leé `brand/reglas.md`: las reglas marcadas `[youtube]` o `[todo]` valen para esta capacidad, y si una
choca con lo que dice esta skill, gana la regla. Leé `brand/voz.md` (las palabras prohibidas también
valen en una slide).

## Reglas duras

- **Layout fluido: la slide ocupa la ventana entera.** Todo en `clamp(min, Nvw, max)`. Prohibidos los
  px absolutos y cualquier canvas fijo escalado por `transform`.
- **Padding simétrico siempre.** Un contenedor que centra con padding distinto arriba y abajo deja el
  contenido descentrado, y mirando cuesta darse cuenta.
- **Toda columna se centra con `max-width` + `margin auto`**, incluidos los paneles de una slide
  partida. Si un bloque no lo tiene, queda pegado a la izquierda.
- **Paneles lado a lado: alinean arriba.** Apilados: centra cada uno.
- **Nunca regenerar un deck existente.** Se edita en el lugar, y el motor y la marca se actualizan con
  `assets/sincronizar-motor.py`, que preserva las slides y aborta si detecta que las tocó.
- **Ningún color ni familia escritos a mano.** En el CSS propio del deck, `var(--accent)`,
  `rgba(var(--accent-rgb), a)` y `var(--f-titles)`. El sistema y sus variables están en
  `references/sistema-visual.md`.
- **Íconos SVG de trazo, nunca emoji.** Excepción única: cuando el emoji ES el contenido.
- **Logos de herramientas siempre a color**, nunca recoloreados ni repetidos dos veces en la misma
  slide.
- **Slide partida: mitad y mitad, y los dos paneles alineados arriba.**
- **Nada que signifique algo toca el borde.** Solo sangra la decoración: se corta al reencuadrar.
- **Todo titular lleva un `<span class="enfasis">`** con la frase que importa. Uno por titular.
- **Toda slide tiene contraste de escala** (`.tipo-corte` o `.figure-hero` contra texto chico).
- **Listas: `tabla-def` antes que cards.** Interfaces: dibujadas, no descritas.
- **Ningún layout se repite en slides consecutivas. Máximo 2 usos del mismo layout por deck.**
- `contraste` (la comparativa de dos cards) tiene tope de **2 por deck**.
- Deck de 6+ slides: **mínimo una escena animada**. Deck de 8+: **mínimo una slide crema**.
- Texto **literal del brief**. No expandir, no interpretar, no agregar ejemplos.
- Sin timestamps del video. Sin slide de cierre ni de pedido. Sin opacidad reducida en texto.
- Prohibido el em dash dentro de oraciones.

## Dónde se decide

| Situación | Acción |
|---|---|
| La idea tiene movimiento (gira, se construye, se transforma, cuenta) | Escena de `references/escenas.md` |
| La idea es estática | Layout de `references/layouts.md` |
| El brief pide un tercer `contraste` | Reformular a `partida`, `escalera` o escena `antes-despues` |
| Dos slides seguidas caen en el mismo layout | Cambiar una de superficie o pasarla a escena |
| La slide nombra una herramienta o un producto concreto | Su logo de `brand/assets/logos.svg` (`references/logos.md`), si la persona lo confirmó |
| La slide habla del concepto, no del producto | Ícono de trazo, no logo |
| La slide muestra un chat, un archivo o una terminal | `references/ui-simulada.md`, dibujada en HTML |
| La slide sería una lista de cards | `tabla-def` (clave mono + hairline) |
| Falta un concepto en el mapa de íconos | Agregar el `<symbol>` de Lucide a `brand/assets/iconos.svg` y a `references/iconos.md` |
| Falta un logo | `node .claude/skills/armar-presentacion-yt/assets/traer-logos.js <marca>`. Nunca dibujar un logo a mano |
| Cambió la marca y el deck ya está hecho | `python tools/theme/theme.py apply <deck>` (colores y tipografías), o `sincronizar-motor.py` (además, el isotipo y el motor) |

## Pasos

Todos los comandos se corren desde la raíz del repositorio.

1. **Leer la fuente.** Con un argumento `.md`, ese archivo. Sin argumento, el `video.md` modificado
   más recientemente en `workspace/videos/`:

   ```bash
   python -c "from pathlib import Path; v = sorted(Path('workspace/videos').glob('*/video.md'), key=lambda p: p.stat().st_mtime); print(v[-1] if v else 'ninguno')"
   ```

   Decir cuál se tomó antes de seguir. De ese archivo, la sección `## Brief de slides`: el título de
   portada propuesto y una entrada por slide (`### Slide <n>`, con `Chip`, `Título`, `Cuerpo` y
   `Nota`). Si no hay ningún `video.md`, si no tiene la sección o si la sección dice «Sin slides»,
   frenar: el brief sale del paso 8 de `generar-yt-video`.

2. **Leer el sistema.** `references/sistema-visual.md` completo, después `references/layouts.md`,
   `references/escenas.md` y, si el brief nombra herramientas concretas, `references/logos.md`.

3. **Confirmar el título de portada. Preguntar siempre, una sola vez.** Proponer el del brief y
   esperar respuesta antes de seguir. El título de la portada no siempre es el del video: el del
   video optimiza clic, el de la portada tiene que funcionar detrás de quien presenta. En la misma
   pregunta, listar las herramientas del brief que irían con logo, para que se confirmen o se saquen
   (cada logo es una marca de su dueño: la persona decide si lo muestra).

4. **Diseñar la secuencia ANTES de escribir HTML.** Armar la tabla completa del deck:

   | # | Contenido del brief | Forma de la idea | Layout o escena | Superficie |
   |---|---|---|---|---|

   Verificar contra las reglas duras. Si alguna falla, rediseñar la secuencia. **No escribir una sola
   línea de HTML hasta que la tabla pase.**

5. **Traer los logos que falten y estén confirmados:**
   `node .claude/skills/armar-presentacion-yt/assets/traer-logos.js <marca> ...` (ver
   `references/logos.md`).

6. **Escribir el HTML** desde `assets/base.html`, en la carpeta del video, al lado de su `video.md`:
   `workspace/videos/<AAAA-MM-DD>-<slug-del-video>/YT-<slug>.html`. Si la fuente es un `.md` fuera de
   `workspace/videos/`, va al lado de ese `.md`. Se completa:
   - `{TITULO}` en el `<title>`;
   - el CSS de los layouts y las escenas usados, después del marcador `/* ===== ESCENAS`;
   - en el sprite, los `<symbol>` usados, copiados de `brand/assets/iconos.svg` y
     `brand/assets/logos.svg`;
   - las slides, adentro de `<main>`.

   El lugar del motor, las marcas del tema y la línea `var ISOTIPO = "";` quedan como vienen.

7. **Pegar el motor y la marca:**

   ```bash
   python .claude/skills/armar-presentacion-yt/assets/sincronizar-motor.py workspace/videos/<AAAA-MM-DD>-<slug-del-video>/YT-<slug>.html
   ```

   Pega `assets/motor.css` y `assets/motor.js`, el tema de `brand/brand.json`, el isotipo (o nada, si
   la marca no tiene) y el idioma de `config.json`. Dice cuántas slides quedaron intactas y si el deck
   lleva isotipo.

8. **El verificador es opcional.** Levanta Chromium cuatro veces y tarda (unos 4 segundos por slide y
   por ventana), así que el deck se entrega sin correrlo. Conviene en un deck grande, con CSS propio
   arriesgado o antes de una grabación importante, o si la persona lo pide:

   ```bash
   python .claude/skills/armar-presentacion-yt/assets/verificar.py <deck.html> workspace/videos/<AAAA-MM-DD>-<slug-del-video>/verificacion
   ```

   Si lo corrés, mirá los PNG uno por uno, no solo el informe: el chequeo no ve jerarquía ni gusto.

## Antes de entregar

- [ ] Ningún layout repetido en slides consecutivas; ninguno usado más de 2 veces
- [ ] Al menos una escena animada (deck 6+) y una slide crema (deck 8+)
- [ ] Cero emojis usados como ícono
- [ ] Cero px absolutos en tipografía y espaciados; cero canvas fijo
- [ ] Cero colores o familias escritos a mano en el CSS propio del deck
- [ ] Todo elemento visible tiene `class="reveal*"` con `--i` correlativo desde 0
- [ ] Toda slide oscura tiene `atmos` + `grid-tex`; ninguna slide crema los tiene
- [ ] Sin timestamps, sin slide de cierre, sin pedido, sin em dash dentro de oraciones
- [ ] `R` repite la animación de la slide actual y `F` entra en pantalla completa
- [ ] Ningún logo repetido dentro de una misma slide; todos a color
- [ ] Cada titular tiene exactamente un `.enfasis`
- [ ] Cada slide tiene contraste de escala real
- [ ] Ninguna lista quedó resuelta con cards pudiendo ser `tabla-def`
- [ ] `sincronizar-motor.py` corrió y dijo las slides intactas

Entregar: la ruta del archivo, la cantidad de slides, la tabla de secuencia del paso 4 y si lleva
isotipo. Nada se publica.

## El teclado del deck

`→`, espacio o `PageDown` avanzan; `←` o `PageUp` vuelven; `1` a `9` saltan a esa slide; `Inicio` y
`Esc` vuelven a la primera; `R` repite la animación de la slide actual (para rehacer una toma); `F`
pone pantalla completa.

## Nunca

- **Regenerar un deck que ya existe.** Se edita en el lugar y se sincroniza.
- **Escribir un color, una tipografía o el isotipo a mano.** Salen de `brand/brand.json`.
- **Dibujar o recolorear un logo**, ni mostrar uno que la persona no confirmó.
- **Agregar texto que no está en el brief.**
- **Publicar nada.**

## Referencias

- `references/sistema-visual.md`: las variables de la marca, superficies, escala tipográfica,
  movimientos de firma, do y don't
- `references/layouts.md`: 16 layouts con cuándo usar cada uno
- `references/escenas.md`: 9 escenas animadas
- `references/ui-simulada.md`: chat simulado, ventana con chrome, tabla de definiciones, chapa, marca
  de agua
- `references/iconos.md`: mapa concepto → ícono (`brand/assets/iconos.svg`)
- `references/logos.md`: logos a color (`brand/assets/logos.svg`), cuándo logo y cuándo ícono
- `assets/base.html`: el molde del deck
- `assets/motor.css` · `assets/motor.js`: el motor, que pega `sincronizar-motor.py`
- `assets/sincronizar-motor.py`: pega o actualiza el motor, el tema y el isotipo SIN tocar las slides
- `assets/traer-logos.js`: baja logos a color a `brand/assets/logos.svg`
- `assets/verificar.py`: el chequeo opcional en 4 ventanas
