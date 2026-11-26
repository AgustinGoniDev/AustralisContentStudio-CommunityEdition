---
name: editar-reel-low
description: "Trigger: editá el reel, editame este reel, sacale los silencios al reel, subtitulá el reel, limpiá el audio del reel, edición simple del reel, /editar-reel-low. Edita un reel nativo de Instagram grabado en vertical con la edición simple, de nivel bajo —solo cortes, audio y subtítulos—: lo lleva a 1080x1920 a 30 fps con la cámara a cuadro lleno, saca los silencios con empalmes refinados y un ritmo más seco que el de YouTube, corta los falsos arranques, las tomas repetidas y la cola leyendo la transcripción, limpia y nivela el audio a -14 LUFS y quema los subtítulos de la marca. Deja el reel en su carpeta (workspace/instagram/<fecha>-<slug>/) y no lo publica. NO es un video de YouTube (editar-yt-low) ni los clips de un video largo (sacar-clips y armar-clips)."
license: MIT
metadata:
  author: australis-ai
  version: "1.0"
---

# Editar un reel, nivel bajo

Toma la grabación vertical de un reel nativo y entrega el reel editado, 1080x1920 a 30 fps, en la
carpeta del reel. Es la edición simple, y hace tres cosas:

- **El corte:** silencios, ruidos sin palabras, marcas habladas y los cortes de contenido que decide
  Claude leyendo la transcripción (falsos arranques, tomas repetidas, la cola), con empalmes
  refinados y el margen apretado de los primeros 60 segundos, que en un reel es todo el reel.
- **El audio:** limpio (pasa-altos y RNNoise) y nivelado a -14 LUFS y -1,5 dBTP, el nivel de los
  clips verticales.
- **Los subtítulos:** los de la marca (la tipografía de `brand/brand.json`, en el color de
  `subtitles.text`, sombra suave de tres capas, sin contorno duro), en la entrada 9:16 de
  `tools/subs/`: al tamaño y en el lugar de los subtítulos verticales de `armar-clips`, abajo, debajo
  del mentón y encima de la interfaz de Instagram, de a 3 palabras o 18 caracteres.

Nada más: sin tarjetas ni gráficos, sin cambios de encuadre, sin aceleración y con los colores de la
cámara.

**La música de fondo** es opcional: un tema de la biblioteca de la persona (`folders.music` de
`config.json`) debajo de la voz, mezclado al final (paso 8, "La música"). Nunca una canción
comercial: la biblioteca de Instagram es para uso personal y un tema comercial metido en el archivo
se silencia o se bloquea. Los temas los trae la persona, de una biblioteca con licencia para los
canales de su negocio.

**El texto del gancho y la placa `COMENTÁ <PALABRA>` no los dibuja este nivel.** Se agregan al subir
el reel desde la app, y se le dice a la persona al entregar.

El corte es el motor de la edición de YouTube (`tools/editar/`), los subtítulos son `tools/subs/` y
el formato del reel lo pone `tools/reel/reel.py`: la grabación como fuente de 1080x1920 a 30 fps y
el ensamblado a la medida y el nivel del reel. El porqué de cada valor está en los docstrings de
`reel.py` (el formato) y de `subs.py` (`FORMATOS`, la entrada 9:16). Todo lo que se produce queda en
`workspace/editar/<slug>/`, que no viaja con el repositorio; la única escritura fuera es la copia
final a la carpeta del reel, que nunca reemplaza un archivo.

## Cuándo se usa

| Material | Capacidad |
|---|---|
| Un reel nativo grabado en vertical, para sacarle los silencios, limpiar el audio y subtitularlo | Esta |
| Un video horizontal de YouTube | `editar-yt-low` |
| Momentos de un video largo, con el llamado de cierre | `sacar-clips` → `armar-clips` |

## Qué necesita

- `ffmpeg` y `ffprobe` con `arnndn`, `loudnorm`, `alimiter` y `overlay`. El modelo de RNNoise viaja
  en `tools/editar/modelos/`.
- `faster-whisper`, numpy y OpenCV con el modelo YuNet de `tools/animar/modelos/` (sin él, el
  recorte va al medio de la imagen y el mentón no se mide).
- Playwright para Python con su Chromium (`playwright install chromium`): dibuja los subtítulos.
- El encoder por GPU de la plataforma (VideoToolbox en macOS, NVENC con una placa NVIDIA), probado
  con un encode real; sin ninguno, todo cae a libx264.

No hace falta ninguna carpeta configurada: la grabación se pasa por ruta y la entrega va a la carpeta
del reel, adentro de `workspace/`. La única opcional es `folders.music`; sin ella el reel sale sin
música.

## Antes de empezar

Leé `brand/reglas.md`. Las reglas marcadas `[reels]` o `[todo]` valen para esta capacidad, y **si
una regla choca con lo que dice esta skill, gana la regla**; si choca con un pedido puntual de la
persona para este reel, gana el pedido.

## Con qué se arranca

Tres cosas, y se pregunta solo lo que falte, de a una:

1. **La grabación vertical**, por ruta. Suele estar en `folders.recordings` (o en su subcarpeta
   `Vertical/`). Si la tanda tiene varios reels en un solo archivo, se pide además dónde empieza y
   dónde termina este (`--desde` y `--hasta`, en segundos).
2. **La carpeta del reel**, `workspace/instagram/<AAAA-MM-DD>-<slug>/`. Si tiene un `reel.md` (el
   guion), se lee, para saber qué toma es la buena. Si el reel no tiene carpeta, se crea con la fecha
   prevista y el slug.
3. **La música**, solo si `folders.music` tiene temas: `python tools/reel/reel.py temas` los lista
   con sus etiquetas de ánimo y su licencia. Se propone uno que vaya con el tono del reel (o ninguno)
   y la persona elige. Sin biblioteca, el reel sale sin música y se dice al entregar.

El slug de trabajo es `<AAAA-MM-DD>-<slug>-reel-low`, con la fecha y el slug de la carpeta del reel.

## Lo que tarda

Medido sobre 44 segundos de una grabación vertical (31 s de corte, Ryzen 5 3600 y RTX 3080):
`fuente` 28 s (la mitad es buscar la cara en toda la grabación), `analyze` 16 s, `subs.py palabras`
8 s, `render --verify` 13 s, `reel.py ensamblar` 15 s. Menos de dos minutos en total, sin contar la
lectura. Sin placa tarda más.

## Pasos

Todos los comandos se corren desde la raíz del repositorio.

**1. La fuente.**

```bash
python tools/reel/reel.py fuente --slug <slug> --video "<grabación vertical>"
```

Mide dónde está la imagen de la cámara (una escena vertical puede traerla en 4:5 entre franjas
negras), ubica la cara y el mentón, y deja `<slug>-fuente.mp4`: la cámara recortada a 9:16 centrada
en la cara y llevada a 1080x1920 con un solo reescalado, a 30 fps. Si la imagen ya ocupa el cuadro
(la escena con la pantalla arriba y la cámara abajo), queda como está. Deja también `encuadre.json`
(las medidas) y `hoja-fuente.jpg`, **que se mira con Read**: la cara entera y centrada, sin franjas.
Si la cámara no se detectó bien, se pasa a mano con `--imagen x,y,ancho,alto` (y `--rehacer`). Si
imprime un `AVISO` de que el mentón cae debajo del subtítulo, no se sigue hasta corregir el
encuadre.

**2. Analizar.**

```bash
python tools/editar/editar.py analyze --slug <slug> workspace/editar/<slug>/<slug>-fuente.mp4 --transcribe all --ruidos --marcas
```

**3. Decidir los cortes de contenido.** Se lee `transcripcion.txt` entera, con el guion del reel al
lado si lo hay. En un reel se corta:

- **Lo que hay antes del gancho** ("listo, arranco", una prueba de voz): el reel empieza en la
  primera palabra del gancho.
- **Las tomas repetidas:** una frase dicha dos veces queda una vez, **la última toma buena**. El
  gancho suele estar grabado más de una vez.
- **Los falsos arranques** y las muletillas sueltas, con el criterio de la edición simple de YouTube
  (`editar-yt-low`, "El criterio de corte").
- **La cola** después del cierre.

El borde exacto sale de `editar.py words --slug <slug> --desde <s> --hasta <s>` (imprime los
segmentos enteros que tocan ese rango) y de los silencios de `trabajo.json`. Se escribe
`workspace/editar/<slug>/cortes.json`:

```json
{"archivos": [{"sacar": [[0, 3.4], [42.0, "fin"]]}], "refinar": true}
```

**`"refinar": true` no se omite y `"zona_apretada"` no se escribe**: el motor usa el margen apretado
de los primeros 60 segundos (0,05 s, el valor de partida para el arranque de un video, donde el ritmo
tiene que ser más seco) y el refinado deja entera la cola y el arranque de cada palabra, con 0,12 s
de quietud de cada lado. Ver "El ritmo".

```bash
python tools/editar/editar.py build --slug <slug>
```

Se lee `cortes-aplicados.txt` entero. **`build` tiene que decir 0 cortes con sonido en el borde.** Si
un corte de contenido cae sobre sonido es porque ahí se habla de corrido, sin pausa, o porque el
borde quedó pegado al final de una palabra: el refinado no lo puede arreglar (lo dice en
`refinar-informe.txt`, "no hay 0.12 s quietos a mano"). Se mueve el borde adentro de la pausa, o no
se corta. Una muletilla entre dos silencios se corta con los bordes adentro de esos silencios.

**4. Las palabras y las repeticiones.**

```bash
python tools/subs/subs.py palabras --slug <slug>
```

Se lee `subs/repeticiones.txt`: una frase dicha dos veces seguidas es una toma repetida, se suma a
`"sacar"` y se vuelve al paso 3. Una repetición retórica se queda.

**5. Renderizar el corte.**

```bash
python tools/editar/editar.py render --slug <slug> --verify
```

Si la verificación no pasa, no se sigue.

**6. Los subtítulos.** Se copia `subs/texto.json` a `subs/texto-corregido.json` y se corrige lo que
Whisper escribió mal (nombres propios, el voseo, "IA"), un texto por tramo. **No se agrega nada que
no se diga.** Después:

```bash
python tools/subs/subs.py alinear --slug <slug>
python tools/subs/subs.py capturar --slug <slug> --formato 9:16
```

Se lee `subs/png/cues.json` entero.

**7. Ensamblar.**

```bash
python tools/reel/reel.py ensamblar --slug <slug> --subtitulos
```

Es `ensamblar.py` con la medida y el nivel del reel: limpia el audio, lo nivela a -14 LUFS con
loudnorm de dos pasadas en modo lineal (con un limitador antes si la ganancia lo pide), superpone los
subtítulos en el mismo encode y verifica cuadros, formato, duraciones, la sincronía por correlación,
que loudnorm haya quedado lineal, la sonoridad (±0,5 LU), el pico real y que los subtítulos estén.
El archivo verificado queda como `<slug>-youtube.mp4` (es el nombre que le pone `ensamblar.py`); no
se copia a ningún lado todavía.

**8. La música**, si la persona eligió un tema:

```bash
python tools/reel/reel.py musica --slug <slug> --video <slug>-youtube.mp4 --tema "<archivo de la biblioteca>"
```

Mezcla el tema debajo de toda la voz con la cama de `tools/dopaminica/musica.py`: a 18 LU de la voz
en sonoridad momentánea, sin ducking, con una curva lenta que lo mantiene parejo, repetido si es
corto. Entra con un fundido de 0,3 s y se apaga hasta el silencio al final. La imagen se copia: los
cuadros y la sincronía no cambian. Nivela de nuevo a -14 LUFS y verifica cuadros, duraciones,
sincronía, sonoridad, pico real y la distancia bajo la voz. Deja `<slug>-youtube-musica.mp4`,
`mezcla.json` (el tema, su licencia y las medidas) y `musica-cama.wav` (la música sola, para
escucharla). `--inicio <s>` arranca el tema en otro segundo y `--lu-bajo-la-voz` cambia la distancia
(de 12 a 26; lo medido va de 14 a 22). Si una línea dice `FALLA`, no se entrega. Sin tema, este paso
no se corre y se entrega `<slug>-youtube.mp4`.

**9. Entregar.**

```bash
python tools/reel/reel.py entregar --slug <slug> --video <slug>-youtube-musica.mp4 --nivel low --reel workspace/instagram/<AAAA-MM-DD>-<slug-del-reel>
```

(`<slug>-youtube.mp4` si va sin música.)

Copia a la carpeta del reel como `reel-low-v1.mp4` (o la versión siguiente: nunca reemplaza).

**10. La entrega.** Se informa la ruta, la duración, lo que imprimió `build` (tramos, la pausa
mediana y los cortes sobre sonido), la lista de cortes de contenido con el texto que se fue (de
`cortes-aplicados.txt`), cuántos subtítulos se quemaron, los números de la verificación y la música:
el tema, su biblioteca y su licencia (de `mezcla.json`), o que va sin música. Se le recuerda a la
persona que este nivel no lleva el texto del gancho ni la placa `COMENTÁ <PALABRA>`. Nada se
publica.

## El ritmo

Un reel se corta más seco que un video de YouTube. Con el mismo refinado, en una prueba sobre 44
segundos de grabación:

| `cortes.json` | Margen | Cortes de silencio | Pausa mediana en los empalmes |
|---|---|---|---|
| Sin `"zona_apretada"` (el de los reels) | 0,05 s, el valor de partida para el arranque de un video | 5 | 0,24 s |
| `"zona_apretada": 0` (el de YouTube) | 0,20 s | 2 | 0,32 s |

Las dos dieron 0 cortes sobre sonido. Los clips de `armar-clips` usan otra regla, la de `montar.py`:
dejan las pausas de menos de 0,85 s y llevan las más largas a 0,36 s. **El margen apretado es de
partida**: si suena brusco, `"zona_apretada": 0` vuelve al ritmo de YouTube.

## Dónde se decide

| Qué | Quién lo decide |
|---|---|
| Dónde está la cámara y la cara | El script (`fuente`); la persona o Claude corrigen con `--imagen` mirando la hoja |
| Dónde hay silencio y dónde cae cada empalme | El script |
| Qué toma queda, qué falso arranque y qué cola se van | Claude, leyendo la transcripción con el guion al lado |
| Si un corte aplicado se revierte | La persona, con la lista de cortes |
| Cómo se escribe cada palabra del subtítulo | Claude, sin agregar nada que no se diga |
| El nivel de audio y la medida | Fijos: los del reel (`reel.py`) |
| El tema de música | La persona |
| Dónde entra y se apaga la música, y su nivel | El script (`reel.py musica`, con la cama de `musica.py`) |
| Qué se publica y cuándo | La persona |

Los cortes que sacan palabras no piden aprobación previa, como en la edición simple de YouTube: se
muestran todos al entregar, con el texto que se fue, para revertir lo que no cierre.

## Antes de entregar

- **`hoja-fuente.jpg` se miró**, y la cara está entera y centrada.
- **`build` dice 0 cortes sobre sonido**, y `repeticiones.txt` se leyó entero.
- **`render --verify` pasó** (cuadros, desfase y PSNR contra la fuente, mínimo 45 dB).
- **`cues.json` se leyó entero.**
- **`reel.py ensamblar` verificó.** Si una línea dice `FALLA`, no hay entrega.
- **Con música, `reel.py musica` verificó** (sonoridad, pico, sincronía y la distancia bajo la voz), y
  se entrega su salida, no el archivo sin música.
- **Se miraron con Read tres cuadros del reel**, el del gancho, uno del medio y uno del final: que el
  subtítulo se lea y no toque el mentón. Se sacan con
  `ffmpeg -ss <segundo> -i "<slug>-youtube.mp4" -frames:v 1 cuadro-<segundo>.png`, en la carpeta de
  trabajo.
- Se entrega la ruta y la lista de cortes aplicados.

## Lo que todavía no está verificado

- **El encoder por plataforma en una Mac** (VideoToolbox) y la transcripción por CPU en una Mac no se
  probaron. En Windows se probaron NVENC y la caída a libx264.
- **Estos subtítulos en vertical no los aprobó nadie todavía.** El look es el de YouTube; el tamaño y
  el lugar son los de los clips. Sin contorno negro, sobre una ropa clara la letra se lee menos
  marcada.
- **El ritmo** (ver "El ritmo").
- **La escena con la pantalla arriba y la cámara abajo** (`"escena": "completa"` en `encuadre.json`)
  no se probó: las pruebas fueron con la cámara entre franjas.
- **-14 LUFS es el nivel de los clips** (`montar.py`), no una medición sobre Instagram. Las
  grabaciones verticales suelen venir bajas (-25 a -28 LUFS): llegar a -14 pide un limitador.
- **La música no la aprobó nadie de oído** (ni los 18 LU ni los fundidos).

## Nunca

- **Sobreescribir la grabación ni un reel entregado.** Todo se renderiza en la carpeta de trabajo y la
  copia a la carpeta del reel no reemplaza nada.
- **Entregar si una verificación no pasó.**
- **Entregar sin mostrar la lista de cortes aplicados.**
- **Poner en un subtítulo una palabra que no se dijo.**
- **Dejar un corte sobre sonido.**
- **Sumarle gráficos, zooms o aceleración.** Este nivel es corte, audio y subtítulos.
- **Poner una canción comercial, o un tema que no esté en la biblioteca.** Ni bajar música de ningún
  lado: los temas los trae la persona, con su licencia.
- **Publicar ni subir nada.** Qué sale y cuándo lo decide una persona.
