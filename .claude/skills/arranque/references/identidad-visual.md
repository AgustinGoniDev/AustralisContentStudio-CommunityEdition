# Área 5 — Identidad visual → `brand/brand.json`

`brand/brand.json` es el único archivo de marca que leen los motores. Arranca con el tema de
partida; esta área lo reemplaza por lo de la persona y termina con una validación que tiene que
pasar.

## Qué lee cada motor, en esta versión

Decíselo a la persona con estas palabras: que no espere ver en los clips algo que todavía no llega.

| Clave | Quién la usa hoy |
|---|---|
| `subtitles` (los siete colores) | Los subtítulos y el título quemados en los clips, y los subtítulos de la edición de YouTube y de los reels |
| `colors.deep`, `accent`, `text`, `overlay_text_soft` | La caja del llamado al final de cada clip: el fondo, la palabra en su pastilla y la frase |
| El resto de `colors` | Las piezas con diseño (presentaciones, tarjetas, carruseles), que llegan en una próxima versión |
| `watermark` | La marca de agua de los clips, arriba a la derecha de la cámara |
| `vocabulary` | La transcripción fina de los tramos elegidos (la escribe el área 3) |
| `fonts`, `logo`, `isotype` | Quedan registrados para las piezas con diseño. **Los clips y los subtítulos usan Montserrat ExtraBold**, la tipografía que viaja con el repositorio |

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
4. **La tipografía.** ¿Usás una tipografía de marca? Si tenés el archivo (`.ttf` u `.otf`), dejalo
   en `brand/assets/`. Recordale que queda registrada y que los clips siguen con Montserrat.
5. **El logo y el isotipo.** Si los tenés en PNG con fondo transparente, dejalos en `brand/assets/`.
6. **La marca de agua de los clips.** Va arriba a la derecha de la cámara: el nombre del canal junto
   al ícono de YouTube, o una imagen tuya con fondo transparente. ¿Qué texto, o qué imagen?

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
- `fonts.display` y `fonts.display_file`, `logo` e `isotype`, si los hay, con rutas relativas a la
  raíz (`brand/assets/...`).
- `vocabulary`, si no se escribió en el área 3.

## La validación

```bash
python tools/setup/brand_check.py
```

Tiene que terminar en `brand.json: sirve`. Un `[error]` frena un render (un color que no se lee,
una imagen de marca de agua que no existe): se corrige y se vuelve a correr. Un `[aviso]` (una
clave mal escrita, poco contraste en el título) se le muestra a la persona y decide ella.

Con la validación pasada, el área está cerrada: decilo, marcá el área 5 en
`workspace/arranque.md` y seguí. Los colores se ven de verdad en los clips de la fase 2.
