# Tipografías propias

Esta carpeta guarda las tipografías de tu marca que no vienen con el estudio. Lo que pongas acá
viaja con tu copia del repositorio.

## Qué usa cada pieza

`brand/brand.json`, grupo `fonts`:

| Clave | Para qué | Tema de partida |
|---|---|---|
| `display` y `display_file` | Los subtítulos, el título de los clips, la caja del llamado y la marca de agua dibujada. Es un solo peso, en un archivo TTF u OTF | Montserrat ExtraBold, en `tools/clips/assets/` |
| `titles` | Los títulos de las tarjetas animadas, las presentaciones, el tablero y el carrusel | Montserrat |
| `body` | El texto corrido de esas piezas | Inter |
| `emphasis` | La frase en itálica que resalta un título | Instrument Serif |
| `mono` | Las claves, el código y las terminales dibujadas | JetBrains Mono |
| `files` | El archivo de cada familia que no es del tema de partida | vacío |

Las cuatro familias del tema de partida son de Google Fonts, con licencia SIL OFL: el navegador las
baja al dibujar cada pieza, así que esas piezas necesitan red. Una familia con su archivo en `files`
viaja embebida en cada pieza y no necesita red.

## Cómo se suma una tipografía

1. Copiá el archivo acá (TTF, OTF, WOFF o WOFF2). Una tipografía variable trae todos los pesos en un
   solo archivo; si es estática, copiá un archivo por peso.
2. Declarala en `fonts.files` con el nombre de la familia, el mismo que escribís en el papel:

   ```json
   "titles": "Poppins",
   "files": {
     "Poppins": [
       {"file": "brand/fonts/Poppins-Bold.ttf", "weight": 700},
       {"file": "brand/fonts/Poppins-ExtraBold.ttf", "weight": 800},
       {"file": "brand/fonts/Poppins-Black.ttf", "weight": 900}
     ]
   }
   ```

   Un archivo variable alcanza con la ruta: `"Poppins": "brand/fonts/Poppins[wght].ttf"`. Los títulos
   usan los pesos 700, 800 y 900; el texto, 300 a 600.
3. Para que los subtítulos y los clips también la usen, apuntá `display_file` a un archivo de un
   solo peso (el más grueso que quieras para el subtítulo) y escribí en `display` su nombre tal como
   lo ve el sistema: la familia («Poppins») o el nombre completo («Poppins ExtraBold»).
   `python tools/setup/brand_check.py` te avisa si el nombre no coincide con el archivo.
4. Revisá con `python tools/theme/theme.py check`. Las presentaciones ya hechas toman el cambio con
   `python tools/theme/theme.py apply <archivo.html>`; los clips y las tarjetas, al volver a
   renderizarlos.

## Licencia

Usá solo tipografías cuya licencia te deje embeberlas en videos e imágenes y distribuirlas con tus
archivos. Las de Google Fonts tienen licencia SIL OFL o Apache, que lo permiten: si copiás una acá,
copiá también su licencia (`OFL.txt`) al lado. Una tipografía comprada puede no permitir que se
distribuya dentro del repositorio: si lo compartís, revisá su licencia antes.
