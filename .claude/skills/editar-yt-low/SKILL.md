---
name: editar-yt-low
description: "Trigger: editá el video, editame este video, sacale los silencios, arreglá los delirios, limpiá la grabación, pegá la intro con el video, armá el video para YouTube, tapá esto en el video, poné un blur, blureá los nombres, edición simple, /editar-yt-low. Edición simple (nivel bajo) de un video largo propio de YouTube: saca silencios, ruidos y lo que encierran las marcas habladas de corte, con empalmes refinados; Claude corta falsos arranques y repeticiones leyendo la transcripción y al entregar muestra la lista de cortes para revertir; tapa con blur u opaco un dato que no puede salir; limpia y nivela el audio, quema los subtítulos de la marca en el cuerpo (salvo que se pida sin ellos) y pega la presentación adelante. Entrega el video completo en 2560x1440 en la carpeta de editados. NO es la edición con tarjetas (editar-yt-mid, que hace la presentación que esta pega adelante), ni un reel vertical (editar-reel-low), ni los clips de un video largo (sacar-clips y armar-clips)."
license: MIT
metadata:
  author: australis-ai
  version: "3.0"
---

# Editar un video de YouTube, nivel bajo

Toma la grabación cruda y entrega **un solo archivo listo para subir a YouTube**: la presentación
adelante, si hay, y el cuerpo editado detrás, en 2560x1440, en la carpeta de editados
(`folders.edited` de `config.json`). Es la edición simple, y hace tres cosas:

- **El corte:** silencios, ruidos sin palabras, marcas habladas y los cortes de contenido que decide
  Claude leyendo la transcripción, con el margen de 0,20 s y los empalmes refinados
  (`tools/editar/empalmes.py`), para que ningún corte suene brusco. Si en la pantalla se ve un dato
  que no puede salir, se tapa con un parche.
- **El audio:** limpio (pasa-altos y RNNoise) y nivelado a -17 LUFS, con la presentación al mismo
  nivel que el cuerpo.
- **Los subtítulos:** los de la marca (la tipografía de `brand/brand.json`, en el color de
  `subtitles.text`, sombra suave de tres capas, sin contorno duro), quemados en el cuerpo, ubicados
  para no tapar la pantalla grabada (`tools/subs/`). Van siempre; se sacan solo si la persona lo
  pide.

Nada más: sin tarjetas ni gráficos, sin movimientos de cámara, sin aceleración y con los colores
de la cámara.

Es el paso anterior a `sacar-clips`, que saca los clips de la grabación vertical que se hace a la
par o, si no hay, del cuerpo sin subtítulos que queda en la carpeta de trabajo (`<slug>.mp4`, con
los cortes y los parches). **Nunca del video entregado**: lleva los subtítulos, y `armar-clips`
quema los suyos encima.

El motor está en `tools/editar/` y los subtítulos en `tools/subs/`. Todo lo que producen va a
`workspace/editar/<slug>/`, que no viaja con el repositorio; la única escritura fuera de esa carpeta
es la copia final a la carpeta de editados, que nunca reemplaza un archivo. El porqué de cada
decisión técnica está en los docstrings de `editar.py`, `empalmes.py`, `ruidos.py`, `parches.py`,
`ensamblar.py`, `config.py` y `subs.py`, y `python tools/editar/config.py` imprime los valores
efectivos de esta máquina.

## Cuándo se usa

| Material | Capacidad |
|---|---|
| El cuerpo de un video largo, con la presentación adelante o sin ella | Esta |
| Solo sacar silencios, limpiar el audio y subtitular un video horizontal | Esta |
| La presentación de un video, con tarjetas y gráficos | `editar-yt-mid`: la deja en la carpeta de editados, y esta la pega adelante |
| Un video horizontal con tarjetas | `editar-yt-mid` |
| Un reel vertical | `editar-reel-low` |
| Clips de un video largo | `sacar-clips` → `armar-clips` |

## Qué necesita

- `ffmpeg` y `ffprobe` con `arnndn`, `loudnorm` y `overlay`. El modelo de RNNoise viaja en
  `tools/editar/modelos/`.
- `faster-whisper` y numpy. Con una placa NVIDIA usa el modelo `large-v3-turbo`; sin ella, por CPU.
- Playwright para Python con su Chromium (`playwright install chromium`): dibuja los subtítulos. Es
  el único navegador automatizado del sistema.
- El encoder por GPU de la plataforma, que el motor prueba con un encode real: VideoToolbox en
  macOS, NVENC en Windows con una placa NVIDIA. Sin ninguno, todo cae a `libx264`, que tarda
  bastante más y da el mismo resultado. Con NVENC, el reescalado de la presentación va también por la
  placa (`scale_cuda`).
- `folders.recordings` (las grabaciones) y `folders.edited` (la entrega) en `config.json`. Por
  defecto son `workspace/recordings` y `workspace/edited`, que se crean solas.

## Antes de empezar

Leé `brand/reglas.md`. Las reglas marcadas `[youtube]` o `[todo]` valen para esta capacidad, y **si
una regla choca con lo que dice esta skill, gana la regla**.

## Con qué se arranca

La persona indica dos cosas: **las grabaciones del cuerpo, en orden, y la presentación.** Con eso
la capacidad corre de punta a punta **sin pedir validaciones en el medio**: analiza, decide los
cortes, renderiza, subtitula, ensambla, verifica y avisa que el video está listo, con la ruta y la
lista de cortes aplicados (paso 10). La persona lo mira, y si está bien, lo sube. Solo se frena si
una verificación falla, y en ese caso no entrega y dice qué falló.

Se pregunta únicamente lo que falte, de a una cosa:

1. **Las grabaciones, en el orden de la línea de tiempo.** El orden en que se pasan a `analyze` es
   el orden del cuerpo. Las grabaciones están en `folders.recordings`.
2. **La presentación.** Si la persona pasó una ruta, se usa esa, sin preguntar nada. Si no, se busca:

   ```bash
   python tools/editar/ensamblar.py --slug <slug> --buscar
   ```

   Lista las presentaciones de la carpeta de editados (`<DD-MM> presentacion <tema> - animado.mp4`, la
   que deja `editar-yt-mid`, y `- editado.mp4`). Primero van las de la misma fecha que el slug, la más reciente arriba, marcada
   `PROPUESTA`. Se muestra esa y se pregunta una sola cosa: "¿Es esta?". Si la persona dice que el
   video va sin presentación, se entrega sin ella (paso 9).

No se pregunta:

- **El tema**, para el nombre del archivo final (`<DD-MM> <tema> - youtube.mp4`): sale del slug, o
  de la presentación si el slug no lo deja claro.
- **Si hay cámara aparte.** El paso 1 va solo si la persona dice que trae una grabación de cámara
  por separado.
- **Si lleva subtítulos.** Lleva. Si la persona dijo que va sin subtítulos, se saltea el paso 8 y
  se ensambla sin `--subtitulos`.
- **Dónde van los subtítulos.** Lo decide Claude mirando cuadros (ver "Dónde van los subtítulos").

El slug es `<AAAA-MM-DD>-<tema>`, con la fecha de la grabación, en minúsculas y con guiones.

## Lo que tarda

Medido sobre un cuerpo de 28:26 de crudo (18:47 de corte, 2560x1440 a 60 fps, Ryzen 5 3600 y RTX
3080, con NVENC):

| Paso | Tiempo |
|---|---|
| `analyze` con transcripción, ruidos y marcas | unos 4 minutos por media hora de grabación |
| `build` con el refinado, la primera vez | unos 5 minutos: mide el audio y la pantalla del original y lo guarda; después, segundos |
| `subs.py palabras` | un minuto y medio |
| `render` del cuerpo | unos 8 minutos por media hora de grabación, verificación incluida |
| `subs.py capturar` | un minuto y medio para 1115 subtítulos |
| `ensamblar.py` | unos 14 minutos para 26 minutos de video: el encode a 2560x1440 va a 2,3 veces el tiempo real |

Sin placa (libx264, o transcripción por CPU en una Mac) tarda bastante más. Los pasos que tardan se
lanzan en segundo plano.

## Pasos

Todos los comandos se corren desde la raíz del repositorio.

**1. Sincronizar cámara y audio (solo si la persona dijo que hay cámara aparte).** Primero se
mide, que es barato:

```bash
python tools/editar/sincronizar.py --camara <camara.mp4> --audio <grabacion.mkv>
```

Informa el desfase y una confianza; por debajo de 2,0 el match es débil y no se une. Si es
razonable, se escribe el archivo unido:

```bash
python tools/editar/sincronizar.py --camara <camara.mp4> --audio <grabacion.mkv> --salida workspace/editar/<slug>/<slug>-sync.mkv
```

La `--salida` tiene que caer dentro de `workspace/editar/<slug>/`: cualquier otra ruta se rechaza
antes de escribir. Si ya existe, corta; `--forzar` la pisa. Por defecto la imagen se copia tal cual.
Con `--normalizar` se re-encodea a 1920x1080 y 30 fps constantes (ajustables con `--ancho`, `--alto`
y `--fps`), para cuando la cámara tiene otro fps o resolución que las demás partes: `render` se
niega a unir partes con distinto fps, frecuencia de audio o cantidad de canales. Después de escribir,
vuelve a medir: si el residual pasa de 10 ms dice `REVISAR` y sale con error. Ese `-sync.mkv` es el
que entra al análisis en lugar de los dos originales.

**2. Analizar.** Mide cada archivo una vez, detecta los silencios, transcribe todo y confirma los
ruidos:

```bash
python tools/editar/editar.py analyze --slug <slug> <archivo0> [<archivo1> ...] --transcribe all --ruidos --marcas
```

Deja `trabajo.json`, `transcripcion.txt` y `.json`, `senales.txt` y, de los ruidos, `ruidos.wav` y
`ruidos.json`; con varios archivos, los que no son el primero llevan `-<índice>` en el nombre. La
transcripción va en el idioma de `config.json` y sale corregida con el glosario de la persona
(`brand/glosario.json`).

- **`--ruidos`** busca cada tramo con sonido donde la transcripción no ubica ninguna palabra (un
  golpe en la mesa, un clic) y lo confirma transcribiendo ese recorte solo. Es ruido recién si ahí no
  aparece ninguna palabra: Whisper a veces corre una palabra cerca de un segundo. `analyze` imprime
  los descartados con lo que se oyó; esos no se cortan.
- **`--marcas`** hace que `build` aplique las marcas habladas de corte (ver "Las marcas habladas").

Las dos banderas van siempre en esta capacidad.

**La cola suelta de OBS se resuelve acá, sola.** Las grabaciones de OBS a veces terminan con el
último cuadro suelto: le falta el anterior, o los dos anteriores. Cuando eso es lo único irregular
del archivo, `analyze` lo dice en una línea `Cola suelta` y da el archivo por terminado donde termina
la grilla continua de cuadros. Un hueco en otro lugar no es este caso: `analyze` lo avisa y no cambia
nada.

**3. Mirar las señales habladas.** `senales.txt` lista los tramos donde quien graba avisa en el audio
que algo sobra, y también las marcas. Se pueden volver a listar sin transcribir de nuevo:

```bash
python tools/editar/editar.py senales --slug <slug>
```

Los gatillos están en `tools/editar/gatillos.json`, con su precisión de partida (`inicial:`) o
medida sobre material propio (`propio:`). En la medición de partida, 14 de cada 18 bloques que se
terminaban cortando no llevaban ninguna señal: se miran primero y se lee todo igual. Un gatillo
nuevo entra recién después de aparecer en material propio, y uno que se saca pasa a `descartados`
con su número y el motivo.

**4. Decidir los cortes de contenido.** Leer `transcripcion.txt` entera, con el criterio de más
abajo. Para el segundo exacto de cada borde:

```bash
python tools/editar/editar.py words --slug <slug> --indice 1 --desde 60 --hasta 90
```

Escribir la decisión en `workspace/editar/<slug>/cortes.json`, una entrada por archivo y en el orden
del análisis, con `"refinar"` en la raíz:

```json
{"archivos": [
  {"sacar": [[934.3, 938.06]], "zona_apretada": 0},
  {"sacar": [[11.8, 30.2], [704.3, 757.1]], "zona_apretada": 0}
 ],
 "refinar": {"pantalla": [0, 0, 1400, 1360]}}
```

Los silencios, los ruidos y las marcas se suman solos: en `sacar` va solo lo que se decide leyendo.
`"fin"` vale como segundo extremo para decir "hasta el final del archivo". `"orden": [1, 0]` en la
raíz cambia el orden en que se pegan. La `zona_apretada` son los segundos del arranque con margen de
silencio más seco (60 por defecto); como la presentación va aparte, en el cuerpo se pone `0` en cada
archivo. `"silencios": false`, `"ruidos": false` o `"marcas": false` apagan cada automático en un
archivo.

**`"refinar"` no se omite.** Pasa el margen de silencio a 0,20 s y refina cada empalme (ver "Los
empalmes refinados"). Con la pantalla grabada va `{"pantalla": [x, y, ancho, alto]}`; a cámara
completa, `"refinar": true`. Puede ir en la raíz, para todos los archivos, o en la entrada de uno.

Si en la pantalla se ve algo que no puede salir (el nombre de un cliente, un correo, una clave), el
tramo no se corta: se tapa la zona con un parche, que se declara en este mismo archivo, en
`"parches"` (ver "Los parches").

**5. Construir y revisar.** `build` no renderiza: resuelve `cortes.json` contra el análisis, imprime
cuánto queda y deja la lista de cortes.

```bash
python tools/editar/editar.py build --slug <slug>
```

Imprime una línea por archivo (tramos, lo que queda sobre lo que duraba, el porcentaje recortado) y,
con más de un archivo, una línea `TOTAL`; después, las marcas aplicadas, los ruidos cortados, los
`AVISO`, el margen y el refinado de cada archivo: cuántos tramos quedaron, cuántos cortes cambió, la
pausa mediana en los empalmes y **cuántos cortes caen sobre sonido, que tiene que ser 0**. Deja:

- `cortes-aplicados.txt`, con cada corte que no es un silencio: el tramo, cuánto dura, de dónde sale,
  el texto que se va y el empalme. Se lee entero antes de seguir: un empalme que no se lee bien se
  corrige en `cortes.json` y se vuelve a correr `build`. Cada `AVISO` se mira en la transcripción. El
  texto que se va sale de los tiempos de Whisper, que pueden correrse unas décimas: si un empalme
  parece comerse una palabra, se confirma escuchando o en `subs/palabras.json` del paso 6.
- `refinar-informe.txt`, con cada corte que el refinado cambió y por qué.
- `<slug>.fcpxml`, que referencia los originales sin recodificar, por si alguien quiere retocar en un
  editor.

Los números que se reportan son los que imprime `build`, nunca uno calculado a mano.

Si hay parches, `build` imprime además una línea por parche, con el tramo del cuerpo donde cae, y
deja `parches-aplicados.txt`. Un parche cuyo rango cae entero en un tramo cortado figura como "no
aparece". El `.fcpxml` no lleva los parches: apunta a los originales, donde el dato se ve.

**6. Las palabras, tramo por tramo, y las repeticiones.** Antes del render, porque detecta lo que
conviene cortar:

```bash
python tools/subs/subs.py palabras --slug <slug>
```

Transcribe cada tramo que queda, solo, sobre la línea de tiempo editada (deja `subs/palabras.json` y
`subs/texto.json`, que son también la base de los subtítulos) y lista en `subs/repeticiones.txt` las
posibles repeticiones que sobrevivieron al corte. **Hace falta porque Whisper sobre el archivo
entero se traga las tomas repetidas**: las funde en una y ubica mal sus palabras alrededor del
empalme. Cada línea se lee en su contexto: la mayoría son repeticiones retóricas que se quedan ("¿qué
es lo primero que vamos a atacar? [...] qué es lo primero que podemos implementar"); una frase dicha
dos veces seguidas, una toma que se volvió a grabar, se suma a `"sacar"` y se vuelve al paso 5. Cada
vez que cambia el corte, `palabras` se vuelve a correr.

**7. Renderizar el cuerpo.**

```bash
python tools/editar/editar.py render --slug <slug> --verify
```

Deja `<slug>.mp4`, cortado por fotograma exacto, con el formato del original y el audio sin tocar.
Encodea con la placa de la plataforma (NVENC CQ 15 preset p7, o VideoToolbox con la calidad
equivalente); si no responde, cae a libx264 con un aviso, y `--cpu` lo fuerza. Antes de cortar
comprueba que cada original sea una grilla continua de cuadros y renumera las marcas de tiempo, que
el MKV de OBS guarda redondeadas al milisegundo: sin eso, con cientos de cortes, el render ganaba
cuadros y el audio se corría. Un hueco de cuadros que cae después del último cuadro que usa algún
tramo no impide renumerar. Si el hueco cae antes, no renumera y lo avisa. Si la verificación no
pasa, no se sigue.

Los parches se aplican en este mismo encode, sin una generación de más. Con parches, `render`
verifica siempre, se pida o no `--verify`, y deja una captura por parche,
`parche-<archivo>-<número>.png`, con cinco cuadros del render: el anterior al parche, el primero, el
del medio, el último y el posterior. **Cada captura se mira con Read antes de seguir.** En los tres
del medio el dato no se tiene que leer. En los de las puntas no tiene que estar: si está, el rango
quedó corto. Lo que no cierre se corrige en `cortes.json` y se vuelve a correr `build` y `render`.

**8. Los subtítulos.** Primero se corrige el texto: se copia `subs/texto.json` a
`subs/texto-corregido.json` y se corrige lo que Whisper escribió mal: nombres propios, el voseo
(usás, tenés), "IA". Un texto por tramo, en el mismo orden. **No se agrega nada que no se diga.**
Las correcciones de siempre (`brand/glosario.json`) ya vienen aplicadas en `subs/palabras.json`
desde que se transcribió; las de un video van en `subs/terminos.json`, que se aplica al capturar.
Después:

```bash
python tools/subs/subs.py alinear --slug <slug>
python tools/subs/subs.py capturar --slug <slug> --formato 16:9-columna --centro 1065.7-1127
```

`--formato` y `--centro` salen de mirar cuadros (ver "Dónde van los subtítulos"). `capturar` dibuja
un PNG por subtítulo con Chromium, del ancho de la entrega: con una grabación de 1080p se agrega
`--ancho 2560`, porque los subtítulos se superponen después de llevar el cuerpo a 2560x1440. Imprime
cuántos subtítulos van en cada lado y cuáles no entran en una línea y salen en dos. **Se lee
`subs/png/cues.json` entero antes de ensamblar**: es el texto que va a quedar en la imagen.

Si se vuelve a correr `palabras` o `alinear`, se vuelve a correr `capturar`: `ensamblar.py` compara
la huella que deja `capturar` y no quema una lista vieja.

**9. Ensamblar y entregar.**

```bash
python tools/editar/ensamblar.py --slug <slug> --presentacion "<ruta de la presentación>" --tema "<tema>" --subtitulos
```

Sin presentación, `--sin-presentacion` en lugar de `--presentacion`. Sin subtítulos, porque la
persona los pidió así, sin `--subtitulos`. En un solo comando:

- comprueba que el cuerpo tenga los cuadros que da `cortes.json` (si no, es un render viejo) y, si
  `cortes.json` declara parches, que ese render los lleve y los haya verificado (contra
  `parches-aplicados.json`); si no coincide, no ensambla;
- con `--subtitulos`, comprueba que la captura sea del tamaño de entrega, de las palabras de hoy y
  del corte de hoy, tramo por tramo; si no, no ensambla y dice qué volver a correr;
- lleva la presentación y el cuerpo a 2560x1440 con lanczos (por la placa con NVENC); si el fps de
  las dos partes difiere, lo dice y no une;
- superpone los subtítulos **solo al cuerpo**, en este mismo encode: no cuestan una generación de
  video de más. Una presentación animada trae los suyos;
- limpia el audio del cuerpo (pasa-altos y RNNoise, descontando el atraso que esa limpieza mete);
- mide el nivel de cada parte como entra y le suma a la presentación la diferencia para que las dos
  entren iguales. Imprime los dos niveles y cuánto la bajó;
- nivela todo junto a -17 LUFS y -1,5 dBTP, con un limitador antes si la ganancia lo pide y
  loudnorm de dos pasadas en modo lineal;
- encodea una vez (NVENC p5 CQ 17, VideoToolbox con la calidad equivalente o libx264 CRF 15; audio
  AAC 256k) a `<slug>-youtube.mp4` en la carpeta de trabajo;
- verifica cuadros (presentación + cuerpo), tamaño y fps, duraciones de audio y video, la sincronía
  del audio medida por correlación, que loudnorm haya quedado lineal, la sonoridad (±0,5 LU), el
  pico real y, con `--subtitulos`, que en cinco subtítulos repartidos la franja del archivo quede
  más cerca del cuerpo con el subtítulo encima que del cuerpo solo. Si algo no cierra, no copia.
  Muestra además, en una línea `dato`, el nivel de la presentación y el del cuerpo adentro del
  archivo terminado;
- copia a la carpeta de editados como `<DD-MM> <tema> - youtube.mp4`. Si ese nombre ya existe, corta
  antes de encodear: se elige otro `--tema` o un `--nombre` completo.

**La presentación no se acelera, no se recorta ni se limpia acá**: una presentación animada por
`editar-yt-mid` ya viene acelerada (una sola vez, a 1.1x), con el audio limpio y nivelado y con sus
subtítulos, y limpiarla dos veces con filtros distintos le cambia el timbre. Lo único que se le toca
es el nivel. Para una presentación grabada sin editar,
`--limpiar-presentacion` le aplica la misma limpieza que al cuerpo. El avance está en
`ensamblar.log`, en la carpeta de trabajo.

**10. La entrega.** Se informa la ruta del archivo, la duración y los números de la verificación;
lo que imprimió `build` del refinado (tramos, cortes cambiados, la pausa mediana y los cortes sobre
sonido); cuántas posibles repeticiones listó `palabras` y qué se hizo con cada una; cuántos
subtítulos se quemaron y en qué formato; y **la lista de cortes aplicados**, tomada de
`cortes-aplicados.txt`: para cada corte, el tramo, de dónde sale, qué se fue, textual, y el empalme.
Los ruidos van en una línea con la cantidad. Se dice cómo revertir uno: se saca de `sacar` en
`cortes.json` (o se apaga la marca con `"marcas": false`), y se vuelven a correr `build`,
`subs.py palabras`, `alinear`, `capturar`, `render` y `ensamblar.py` con otro `--nombre`, porque el
archivo entregado no se reemplaza.

Si hubo parches, se informa también **la lista de parches aplicados**: para cada uno, qué tapa (el
motivo), de qué tipo es y en qué momento del video entregado está. Esos tiempos los imprime
`ensamblar.py` al terminar, ya corridos por lo que dura la presentación. Se le pide a la persona que
mire esos tramos antes de subir: es quien confirma que el dato quedó tapado.

## Dónde se decide

| Qué | Quién lo decide |
|---|---|
| Dónde hay silencio | El script, por nivel de audio |
| Dónde cae cada empalme | El script (`empalmes.py`), que solo achica cortes |
| Qué sonido sin palabras es ruido | El script, confirmándolo con una transcripción del recorte solo |
| Lo que encierran las marcas habladas de corte | Quien graba, al decirlas; el script las aplica |
| Dónde alguien avisó hablando que algo sobra | El script, como candidato |
| Qué bloque o qué frase sobra | Claude, leyendo la transcripción; queda en `cortes.json` |
| Si una repetición de `repeticiones.txt` es una toma repetida | Claude, leyéndola en su contexto |
| Si un corte aplicado se revierte | La persona, con la lista de cortes aplicados |
| Qué zona de la imagen se tapa | La persona, que lo pide, o Claude al verlo en un cuadro; queda en `cortes.json` |
| Si un parche tapó lo que tenía que tapar | La persona, mirando el video en los tramos de la lista de parches |
| Si el video lleva subtítulos | La persona; por defecto, sí |
| Dónde van los subtítulos y cómo se escribe cada palabra | Claude, mirando cuadros y corrigiendo lo que Whisper escribió mal |
| Qué se publica y cuándo | La persona |

**Los cortes que sacan palabras no piden aprobación previa.** Claude los decide y los aplica con el
criterio de abajo, y al entregar muestra la lista completa de cortes aplicados, con el texto que se
fue y el empalme, para que la persona pueda revertir y volver a renderizar. Esa lista se muestra
siempre, completa, y los totales son los que imprimió `build`: nunca un total calculado a mano.

### Las marcas habladas

Quien graba puede decirlas a propósito para editar:

- **"corte acá"** (o "cortamos"): se corta justo antes de esa frase.
- **"retomamos"** (o "continúa el video"): el video sigue con lo que viene justo después.
- Todo lo que hay entre las dos se va, aunque cruce de un archivo al siguiente: una marca de corte
  sin retomar en el mismo archivo corta hasta el final, y un archivo que arranca con la marca de
  retomar se corta desde 0 hasta después de la frase.
- Un "retomamos" sin marca de corte antes, en el medio de un archivo, no corta nada (puede ser habla
  normal) y `build` lo avisa. "seguimos" no es marca: es habla normal.

Las frases viven en `tools/editar/gatillos.json`: si la persona usa otras, se cambian ahí.

Después de la marca de retomar suele haber un **falso arranque**: una frase que se empieza, se deja
y se vuelve a empezar. Eso no lo decide la marca: se lee en la transcripción y va a `sacar` como
cualquier falso arranque. Lo mismo una frase dicha antes del corte que se repite al retomar.

### Los empalmes refinados

Con un margen de silencio de 0,12 s la pausa que quedaba en cada empalme era de 0,17 s, más corta
que las pausas naturales de quien habla, y los cortes sonaban bruscos. `"refinar"` pasa el margen a
0,20 s y revisa cada corte: deja entera la cola de la palabra anterior y el arranque de la siguiente,
con 0,12 s de quietud de cada lado; no hace un corte de silencio que quedaría más corto que 0,20 s
(un salto visible a cambio de nada); y, con `"pantalla"`, no corta un pedazo de un paneo de la
pantalla grabada. Solo achica cortes: nunca destapa nada de un `"sacar"` ni de una marca. Sobre un
cuerpo de 18 minutos la pausa mediana quedó en 0,34 s y ningún corte cayó sobre sonido. Los valores
y su medición están en `empalmes.py` y en `config.py` (`MARGEN_REFINADO`, `REFINAR_*`).

**`"pantalla"`** es la zona de la pantalla grabada, en píxeles del original (`x`, `y`, `ancho`,
`alto`), donde se mide si el canvas se mueve. Se mide en un cuadro:

```bash
python tools/editar/editar.py fotograma --slug <slug> --en 200 600 900
python tools/editar/editar.py fotograma --slug <slug> --en 200 --zona 0 0 1400 1360
```

El primero deja un PNG por segundo pedido, a 2560x1440, que se mira con Read: se busca dónde termina
la pantalla y dónde empieza la cámara, y dónde empieza la barra de tareas o el dock de abajo. El
segundo dibuja la zona en rojo: adentro del borde tiene que quedar solo pantalla, unos píxeles hacia
adentro de sus bordes, **sin la cámara** (la persona se mueve todo el tiempo y cada gesto contaría
como un paneo) **y sin la barra de tareas o el dock** (el cursor sobre un ícono la cambia). A cámara
completa no va `"pantalla"`, va `"refinar": true`. Si el archivo pasa a cámara completa al final, la
misma zona sigue valiendo para todo el archivo.

### Dónde van los subtítulos

**Los subtítulos nunca tapan lo que hay que leer en la pantalla.** El formato se elige mirando
cuadros del original repartidos por todo el cuerpo, el final incluido, con `editar.py fotograma`:

| Lo que se ve | `--formato` |
|---|---|
| Cámara completa | `16:9`: la línea centrada abajo, hasta 4 palabras o 30 caracteres |
| La escena dividida: la pantalla a la izquierda y la cámara en una columna a la derecha | `16:9-columna`: centrados en la columna de la cámara, sobre el pecho, hasta 3 palabras o 18 caracteres. La columna sale de `layout.camera_column` de `config.json` (`[desde, ancho]` en píxeles: `[1410, 2560]` es una columna que arranca en x=1410 de un cuadro de 2560); se ajusta mirando un cuadro |
| Pantalla completa con la cámara en un recuadro, u otra escena | Ninguno de los dos sirve si la franja de abajo (desde y=1160 de 1440) tiene algo que hay que leer. Se le pregunta a la persona si el video va sin subtítulos; si los quiere, la escena pide una entrada nueva en `FORMATOS` de `subs.py` |

En la escena dividida, la línea centrada de `16:9` cruza el borde entre la pantalla y la cámara y
tapa el pie de la pantalla, donde suelen estar la última fila de tarjetas o el cierre de un diagrama.
En la columna, debajo de la cara, no tapa nada que haga falta leer.

**Los tramos a cámara completa dentro de la escena dividida van en `--centro`**, que vuelve a la
línea centrada a lo ancho. Es lo habitual en el cierre. El rango va en segundos del cuerpo editado:
`palabras` imprime el arranque de cada tramo (`[tNN   desde]`) y `subs/palabras.json` trae, para
cada tramo, `desde` en el cuerpo y `desde_original` en la grabación, que se mira con `fotograma`. El
rango arranca una décima antes del primer tramo a cámara completa y llega hasta el final.

### Los parches

Cuando en la pantalla se ve algo que no puede salir (el nombre de un cliente en una barra lateral,
un correo, una clave), cortar el tramo se lleva también lo que se dice en ese momento, que suele
servir. Un parche deja el tramo y tapa solo la zona donde está el dato.

**El motor no busca qué tapar.** Lo indica la persona ("tapá la barra lateral entre el minuto 8 y
el 10") o lo ve Claude al mirar un cuadro. Para ubicar la zona y el rango:

```bash
python tools/editar/editar.py fotograma --slug <slug> --indice 0 --en 505 510 560 620
python tools/editar/editar.py fotograma --slug <slug> --indice 0 --en 560 --zona 460 790 200 160
```

El primero deja un PNG por cada segundo pedido en la carpeta de trabajo, al tamaño del original, y
se mira con Read. Se piden también los segundos de alrededor, porque de ahí salen `desde` y `hasta`:
el cuadro donde el dato aparece y el cuadro donde se va. El segundo dibuja la zona en rojo y recorta
alrededor, a tamaño real: lo que queda adentro del borde es lo que se va a tapar.

Se declara en `cortes.json`, en la entrada de ese archivo, **en segundos y píxeles del original**,
igual que los cortes:

```json
{"sacar": [[934.3, 938.06]], "zona_apretada": 0,
 "parches": [
   {"desde": 510, "hasta": 620, "x": 460, "y": 790, "ancho": 200, "alto": 160,
    "motivo": "barra lateral con nombres de clientes"},
   {"desde": 1204.5, "hasta": 1231, "x": 300, "y": 880, "ancho": 1400, "alto": 60,
    "tipo": "opaco", "motivo": "clave de API en la terminal"}
 ]}
```

- **`desde` y `hasta`** son segundos del original, y `hasta` acepta `"fin"`. **`x` e `y`** son la
  esquina de arriba a la izquierda de la zona, y **`ancho` y `alto`** su tamaño. El rango se redondea
  hacia afuera, al cuadro entero, y la zona a píxeles pares: tapar de más no cuesta nada.
- **Se declara con aire.** Desde un poco antes de que el dato aparezca hasta un poco después de que
  se va, y con la zona algo más grande que el dato. Si la pantalla se desplaza o la ventana se mueve
  dentro del rango, la zona cubre todas las posiciones, o se declaran varios parches.
- **`motivo`** es obligatorio. Describe el dato, no lo copia: es lo que lee quien revisa la lista.
- **`tipo`** es `"blur"` por defecto: un desenfoque (`PARCHE_SIGMA` de `config.py`). `"opaco"` es un
  rectángulo negro, y es el que va sobre una credencial (una clave SSH, una API key, una
  contraseña): un desenfoque deja pasar algo de información y el rectángulo no. Tapar no reemplaza
  rotar: una credencial que estuvo en pantalla durante una grabación se cambia igual, y se le dice a
  la persona.
- **Un parche no depende de los cortes.** Se aplica sobre la imagen del original antes de cortar,
  por número de cuadro, así que mover un corte después no obliga a tocarlo.
- **Dos parches no se superponen en la misma zona y el mismo rango.** El cuadro que cae en los dos
  queda desenfocado dos veces, y la verificación, que compara cada zona contra el original con un
  solo desenfoque, lo rechaza. Si dos datos caen juntos, se declara un solo parche que cubra los dos,
  con un `motivo` que nombre ambos.

Cuando el original es una grilla continua de cuadros (lo normal), los parches se aplican por tramos:
el video se parte donde empieza o termina algún parche, y cada tramo lleva solo los que están activos
en él. Para sacar o corregir uno se edita `"parches"` y se vuelven a correr `build`, `render` y
`ensamblar.py`.

## El criterio de corte

**Es un punto de partida.** Es lo mejor que hay hoy, todavía no está calibrado con los videos de la
persona, y se reemplaza a medida que `aprender.py` y `comparar.py` devuelvan lo que se corta en sus
videos.

**Dos niveles, con herramientas distintas:**

- **Bloque.** Un tramo entero se va cuando no le sirve a quien mira: la tangente que enumera
  alternativas secundarias, el mismo fallo demostrado dos o más veces (queda el primero y se salta
  a la solución), el troubleshooting que solo existe por el entorno de quien graba, la narración
  mientras se espera que algo procese (narrar mientras se enseña se queda), la enumeración de
  etapas que no llega a ninguna conclusión. En la medición de partida, los bloques fueron la mayor
  parte del tiempo que hubo que cortar a mano después.
- **Frase.** Con bisturí: el falso arranque (queda la última toma buena), la repetición textual
  (queda la primera entrega limpia), la muletilla enroscada, la cola que se apaga después de una
  frase buena, la instrucción de edición dicha en voz alta junto con lo que pide sacar. Se corta la
  frase exacta y se empalma; nunca se lleva puesta la frase con sustancia que está al lado.

**Reglas fijas:**

- **Ante la duda, no cortar.** En el nivel frase, un empalme mal hecho se nota más que una
  muletilla. Que el corte no pida aprobación previa hace esta regla más importante, no menos.
- **Los primeros segundos del cuerpo no se tocan.** Ahí está el gancho: los primeros 15 segundos;
  el bisturí empieza después.
- **El cierre duplicado se deja uno solo.** La misma frase de cierre dicha dos veces seguidas queda
  una vez. Fue el patrón más consistente de la medición de partida.
- **No se corta:** un número concreto, un caso real, la prueba social, el humor propio, la
  autocorrección suave, la primera frase real del cuerpo.
- **Los cortes caen en frontera de frase o de palabra**, nunca en mitad de una: para eso está
  `words`.

**La vara de recorte, solo como referencia.** En la medición de partida se recortaba en promedio
un 26,2 % del crudo (entre 17,5 % y 45,2 %, sobre ocho videos), y la propuesta automática quedaba en
~20 %. No es material de la persona: no es un objetivo. Sirve para notar una propuesta muy lejos de
eso y revisarla. Se reemplaza por el número que devuelva `aprender.py` sobre videos propios.

## Antes de entregar

- **`build` dice 0 cortes sobre sonido** en cada archivo refinado.
- **`repeticiones.txt` se leyó entero**, y cada toma repetida que apareció se cortó.
- **`render --verify` pasó.** Compara los fotogramas obtenidos contra los esperados, mide el
  desfase entre audio y video y el PSNR contra el original recortado (mínimo 45 dB). Lo que no ve:
  la posición exacta de cada corte; un corrimiento de un fotograma puede pasar el umbral.
- **Con parches, esa verificación mide dos cosas, las dos con el mismo mínimo de 45 dB.** Fuera de
  los parches se mide el PSNR de siempre contra el original recortado, con la zona de cada parche
  tapada de los dos lados. Adentro de cada parche se mide su zona contra la del original con el
  parche puesto, y lo que cuenta es el peor cuadro de su rango, no el promedio. Lo que no ve: si la
  zona declarada cubre el dato, ni si el desenfoque alcanza para que no se lea.
- **Cada captura de parche se miró**, y en ninguna se lee el dato.
- **`cues.json` se leyó entero**, y ningún subtítulo dice algo que no se dijo.
- **`ensamblar.py` verificó y copió.** Si una línea dice `FALLA`, no hay entrega: el archivo queda
  en la carpeta de trabajo y no se copia. Si loudnorm fuera a caer a modo dinámico, corta antes de
  encodear: el nivel se revisa a mano.
- **Se miraron con Read tres cuadros del archivo entregado con subtítulos**, uno con la pantalla
  llena de contenido, uno a cámara completa si hay, y el primero del cuerpo: que el subtítulo se lea
  y no tape nada de la pantalla. Se sacan a la carpeta de trabajo con
  `ffmpeg -ss <segundo> -i "<slug>-youtube.mp4" -frames:v 1 cuadro-<segundo>.png`, con el segundo
  del archivo entregado (el del cuerpo más lo que dura la presentación).
- **Los dos niveles de la línea `dato` se miran.** Con una presentación adelante, la verificación
  muestra el nivel de cada parte adentro del archivo. Una diferencia de varios LU se informa.
- **El cuerpo no se acelera.** El ritmo se puede medir (`ritmo.py`, con los `tramos` de
  `cortes.json`), pero acelerar no es parte de la entrega. Si la persona lo pide, `pegar.py` acelera
  el cuerpo con el número de `ritmo.py`, pero no limpia el audio, no lleva subtítulos ni copia a la
  carpeta de editados, y se dice así. Nunca una aceleración arriba de otra.
- Se entrega la ruta del archivo, la lista de cortes aplicados y, si hubo, la de parches (paso 10).

## Después de publicar

Cuando exista el video final, se mide para que este criterio quede medido con material propio:

```bash
python tools/editar/comparar.py --slug <slug> --export <video-final.mp4>
python tools/editar/aprender.py --crudo <crudo.mkv> --editado <video-final.mp4> --slug <slug>
```

`comparar.py` dice qué cortes propuestos se confirmaron, cuáles se revirtieron y cuáles agregó la
persona. Con varias partes lee `tramos_por_archivo` y una transcripción por parte. `aprender.py` dice
qué se cortó y cuánto: reutiliza la transcripción del crudo que ya esté en la carpeta si corresponde
a ese archivo y, si no, transcribe a `transcripcion-crudo.json`. Las transcripciones que se comparan
se hacen con el mismo modelo (`--modelo`), o las diferencias de reconocimiento se cuentan como
cortes. Lo que se aprenda se le ofrece a la persona para guardarlo en `brand/reglas.md`; no se
escribe criterio en ningún archivo por cuenta propia.

## Lo que todavía no está verificado

- **El encoder por plataforma en una Mac.** VideoToolbox, su prueba y su calidad (`-q:v`, traducida
  de la escala de CRF en `config.py`, `calidad_videotoolbox`) no se probaron en una Mac: la
  traducción es de partida, sin medir. En Windows se probó NVENC y la caída a libx264.
- **La transcripción por CPU en una Mac** (faster-whisper con int8) no se midió: tarda más que con
  una placa NVIDIA.
- **El formato `16:9-columna` se midió sobre una sola escena dividida**, con la columna de la cámara
  desde x=1410 de 2560. Otra disposición se ajusta en `layout.camera_column`. Con 3 palabras o 18
  caracteres, algunos subtítulos no entran en la columna y salen en dos líneas (2,8 % en un cuerpo de
  18 minutos). `capturar` los lista.
- **No hay formato para la pantalla completa con la cámara en un recuadro**: la franja de abajo
  tiene contenido de la pantalla.
- **Los ruidos y las marcas se midieron en un solo video.** El margen de confirmación (0,12 s) y la
  regla de las marcas salen de ahí.
- **La reducción de ruido se eligió de oído sobre un solo video.** Es RNNoise con el modelo
  `std.rnnn` (en `tools/editar/modelos/`). Se cambia en `REDUCCION_RUIDO` y `MODELO_RUIDO` de
  `config.py`. El pasa-altos de 80 Hz no está medido.
- **El margen del limitador (1,0 dB)** se midió sobre dos grabaciones. Si otra grabación no pasa el
  techo, se corre con `EDITAR_MARGEN_LIMITADOR` más alto y se anota la medición en `config.py`.
- **`arnndn` deja NaN en sus últimas 480 muestras y a veces hace caer a ffmpeg** (ffmpeg 9.0.1). Se
  evita con `asetnsamples=n=480:p=1` adelante, que ya va en `REDUCCION_RUIDO`. Si se cambia el
  filtro de limpieza o la versión de ffmpeg, se vuelve a mirar el final del audio.
- **Si el último tramo llega hasta el final del archivo, el render puede salir con un cuadro menos
  y la verificación no pasa** (el audio y la imagen no terminan juntos). Pasó en la prueba de esta
  versión sobre un extracto cortado a mitad de una palabra: con la cola cortada en frontera de frase,
  el render dio los cuadros exactos.
- **Los parches se probaron sobre recortes cortos de una sola grabación, y solo con libx264.** Con
  libx264 en CRF 15 el peor cuadro de cada parche dio entre 56,8 y 63,0 dB, lejos del mínimo de 45;
  con NVENC o VideoToolbox ese margen no se midió.
- **El desenfoque se midió sobre una sola letra**, de 17 px a 2560x1440. Un texto más grande puede
  pedir más: se ve en la captura, y se resuelve con `"tipo": "opaco"` o subiendo `PARCHE_SIGMA`.
- **Nada detecta lo que hay que tapar ni comprueba que la zona cubra el dato.**
- **Los clips que se saquen de la grabación vertical no llevan los parches.** Es otro archivo, con
  otra disposición de pantalla. Los que se saquen del cuerpo sin subtítulos (`<slug>.mp4`) sí los
  llevan.

## Nunca

- **Sobreescribir un original ni un archivo de la carpeta de editados.** Todo se renderiza en la
  carpeta de trabajo y la copia final no reemplaza nada.
- **Entregar si una verificación no pasó**, la del render o la del ensamblado.
- **Entregar sin mostrar la lista de cortes aplicados.** Es lo que permite revertir.
- **Entregar con parches sin haber mirado cada captura, o sin mostrar la lista de parches.**
- **Tapar una credencial con blur.** Va `"tipo": "opaco"`, y se avisa que hay que rotarla.
- **Copiar el dato que se tapa** en el `motivo`, en un mensaje de commit o en cualquier archivo del
  repositorio. Se describe.
- **Poner en un subtítulo una palabra que no se dijo.** Se corrige cómo se escribe, no qué se dice.
- **Tapar con un subtítulo lo que hay que leer en la pantalla.** Si ningún formato lo evita, se
  pregunta.
- **Quemar los subtítulos en un paso aparte** sobre el cuerpo o sobre la entrega: van en el encode de
  `ensamblar.py`, sin una generación de más.
- **Cortar por una palabra suelta sin mirar el contexto.** Una grosería, un número o una señal
  hablada no son motivo de corte por sí solos: se lee la frase entera y lo que la rodea.
- **Publicar ni subir nada.** El motor edita y entrega archivos; qué sale y cuándo lo decide una
  persona.
- **Inventar un umbral.** Los que hay dicen de dónde vienen (de partida, medidos sobre material
  propio, o provisorios). Uno nuevo se mide antes de escribirse.
