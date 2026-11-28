# Área 5 — Identidad visual → `brand/brand.json`

`brand/brand.json` es el único archivo de marca que leen los motores. Arranca con el tema de
partida; esta área lo reemplaza por lo de la persona y termina con una validación que tiene que
pasar.

## Qué lee cada motor

Contáselo a la persona en una frase: todo lo que se diseña sale de este archivo.

| Clave | Quién la usa |
|---|---|
| `subtitles` (los siete colores) | Los subtítulos y el título quemados en los clips, y los subtítulos de la edición de YouTube y de los reels |
| `colors` (los trece) | La caja del llamado de los clips, las tarjetas animadas de `editar-yt-mid` y `editar-reel-mid`, las presentaciones, el tablero y el carrusel. Los tonos intermedios que usan esas piezas salen de estos colores (`tools/studio_config.py`, `DERIVED_COLORS`) |
| `fonts.display` y `fonts.display_file` | Los subtítulos, el título de los clips, la caja del llamado y la marca de agua dibujada: un solo peso, en un archivo |
| `fonts.titles`, `body`, `emphasis`, `mono` y `files` | Las tarjetas animadas, las presentaciones, el tablero y el carrusel. Una familia que no es del tema de partida necesita su archivo en `files` (`brand/fonts/LEEME.md`) |
| `logo` e `isotype` | Las presentaciones, el tablero, el carrusel, el zócalo y el cierre de las tarjetas. Sin ellos, esas piezas salen sin imagen de marca |
| `watermark` | La marca de agua de los clips, arriba a la derecha de la cámara. `icon` vale `youtube`, `isotype`, `none` o la ruta de una imagen PNG |
| `vocabulary` | La transcripción fina de los tramos elegidos (la escribe el área 3) |

## Si hay archivos

Si en `brand/sources/` hay un logo, un manual de marca o capturas de sus piezas, miralos con Read
antes de preguntar y **proponé**: los colores en hexadecimal (fondo, acento, texto), la tipografía que
nombre el manual y el logo para `brand/assets/`. La propuesta va en la línea «Tu identidad» del
resumen de la fase 2 y entra con ese sí, sin una segunda aprobación de la paleta; después se pregunta
solo lo que no salió de ahí. Una tipografía nombrada sin su archivo se anota en «Abierto» (las piezas
siguen con la de partida hasta que esté el archivo, `brand/fonts/LEEME.md`). Un logo que sirva (PNG con fondo
transparente o SVG) se copia a `brand/assets/` con su sí: la persona no mueve archivos.

## Las preguntas, de a una

1. **El nombre.** ¿Cómo se llama tu marca, o tu canal? → `name`.
2. **Los colores.** ¿Tenés colores de marca? Si los tenés en hexadecimal (`#RRGGBB`), pasámelos.
   Hacen falta tres: el **fondo** (oscuro o claro), el **acento** y el color del **texto** sobre el
   fondo.
   - Si los describe («un verde oscuro y un naranja»), o pasa su logo, proponé los valores
     hexadecimales: mirá la imagen con Read si la hay. **Son una propuesta**: los confirma antes de
     escribirlos.
   - Si no tiene colores y no quiere definirlos ahora, se queda el tema de partida y va a «Abierto»
     en `workspace/arranque.md`. Los clips salen igual.
3. **El resaltado de los subtítulos.** En los subtítulos, la palabra importante va en otro color.
   ¿Querés el acento, u otro color que se lea bien sobre cualquier video?
4. **La tipografía.** ¿Usás una tipografía de marca? Si tenés los archivos (`.ttf`, `.otf`, `.woff2`),
   abrile `brand/fonts/` con `python tools/setup/opener.py brand/fonts`, que los suelte ahí, y seguí
   `brand/fonts/LEEME.md`: una para los títulos (`titles`), y si
   quiere, otra para el texto (`body`); y un archivo de un solo peso para los subtítulos
   (`display_file`). Si es de Google Fonts, se baja de ahí con su licencia. Sin archivo, se queda el
   tema de partida.
5. **El logo y el isotipo.** Si los tenés en PNG con fondo transparente (o SVG), abrile
   `brand/assets/` con `opener.py` para que los suelte ahí. El isotipo es el símbolo solo, sin el nombre: es el que va en las piezas chicas.
6. **La marca de agua de los clips.** Va arriba a la derecha de la cámara: el nombre del canal junto
   a un ícono (el de YouTube, tu isotipo o ninguno), o una imagen tuya con fondo transparente. ¿Qué
   texto e ícono, o qué imagen?

## La paleta

Con los colores confirmados, armá la paleta entera. Primero la propuesta, que no escribe nada:

```bash
python tools/setup/brand_check.py paleta --fondo "#101418" --acento "#FF5A36" --texto "#FFFFFF" --resaltado "#FFD60A"
```

`--texto` es blanco por defecto y `--resaltado`, el acento. `--claro` y `--peligro` son opcionales.
El script completa los trece colores de `colors` y los siete de `subtitles` mezclando los colores
base en proporciones fijas: los subtítulos quedan en blanco con contorno negro, que se leen sobre
cualquier video, y la letra de las cajas claras es el más oscuro entre el fondo y el texto.

Mostrale a la persona los colores base y los que se completaron, en una tabla corta. Si quiere
cambiar alguno, se vuelve a correr con ese cambio. Con su sí:

```bash
python tools/setup/brand_check.py paleta --fondo "#101418" --acento "#FF5A36" --texto "#FFFFFF" --resaltado "#FFD60A" --escribir
```

`--escribir` guarda `colors` y `subtitles` en `brand/brand.json` sin tocar el resto, y revisa.

## El resto del archivo

Con Edit sobre `brand/brand.json`, cuidando que siga siendo JSON válido:

- `name`: el nombre de la marca.
- `theme`: el nombre de la marca, en vez de «tema de partida», si cambiaron los colores.
- `watermark.text`: el texto de la marca de agua. O `watermark.file` con la ruta de la imagen
  (`brand/assets/marca-agua.png`); con archivo, el texto no se usa.
- `watermark.icon`: `youtube` (el de partida), `isotype`, `none` o la ruta de una imagen PNG.
- `fonts`: los papeles y `files`, como dice `brand/fonts/LEEME.md`; `logo` e `isotype`, si los hay,
  con rutas relativas a la raíz (`brand/assets/...`). `python tools/theme/theme.py check` dice si las
  tipografías se pueden dibujar.
- `vocabulary`, si no se escribió en el área 3.

## La validación

```bash
python tools/setup/brand_check.py
```

Tiene que terminar en `brand.json: sirve`. Un `[error]` frena un render (un color que no se lee,
una imagen de marca de agua que no existe): se corrige y se vuelve a correr. Un `[aviso]` (una
clave mal escrita, poco contraste en el título) se le muestra a la persona y decide ella.

Con la validación pasada, el área está cerrada: decilo, anotá `brand.json` en «Borradores» de
`workspace/arranque.md` y seguí. Los colores se ven de verdad en los clips de la fase 3. Una
presentación o un tablero ya hechos toman la marca nueva con
`python tools/theme/theme.py apply <archivo.html>`.
