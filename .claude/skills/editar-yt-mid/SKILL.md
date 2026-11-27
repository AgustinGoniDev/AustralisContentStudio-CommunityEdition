---
name: editar-yt-mid
description: "Trigger: editá la presentación, editame la intro, editalo con tarjetas, animá el video, ponele gráficos al video, edición con tarjetas, /editar-yt-mid. Edición de nivel medio de un video horizontal de YouTube, con el estilo propio: el corte del motor con empalmes refinados, el audio limpio y nivelado, las tarjetas y gráficos animados con los colores y las tipografías de brand/brand.json (zócalo, listas, contadores, logos, tesis cinéticas, movimientos de cámara, efectos de sonido), los subtítulos de la marca y los colores originales de la cámara. Sirve para la presentación de un video, que después pega editar-yt-low adelante del cuerpo, y para videos con tarjetas; también anima un video 16:9 ya editado. Los cortes que sacan palabras los aprueba una persona antes del render. Entrega el .mp4 en 2560x1440 en la carpeta de editados. NO es la edición simple sin gráficos (editar-yt-low), ni un reel vertical (editar-reel-low, editar-reel-mid), ni los clips de un video largo (sacar-clips y armar-clips)."
license: MIT
metadata:
  author: australis-ai
  version: "1.0"
---

# Editar un video de YouTube, nivel medio

Es la edición con el estilo propio: **el corte del motor, los subtítulos de la marca, los gráficos
animados de la marca y los colores originales de la cámara**. Las cuatro cosas juntas; ninguna sola
alcanza.

- **El corte:** silencios, ruidos sin palabras, marcas habladas y los cortes de contenido, con el
  margen de 0,20 s y los empalmes refinados (`tools/editar/empalmes.py`), para que ningún corte
  suene brusco. El audio sale limpio y nivelado a -17 LUFS.
- **Los gráficos:** tarjetas, logos, listas, contadores, el zócalo con el nombre, una o dos tesis en
  tipografía cinética a pantalla completa, reencuadres y golpes de cámara, efectos de sonido. Cada
  uno anclado a una palabra dicha (`tools/animar/`).
- **Los subtítulos:** los de la marca (la tipografía de `brand/brand.json`, en el color de
  `subtitles.text`, sombra suave de tres capas, sin contorno duro, hasta 4 palabras o 30
  caracteres), dibujados por Chromium y superpuestos por ffmpeg (`tools/subs/`).
- **Los colores:** los de la cámara, sin tocar.

**Nunca se entrega un nivel medio con subtítulos solos**: eso es `editar-yt-low`. Las tarjetas son
lo que define el nivel.

Todos los comandos se corren desde la raíz del repositorio. Todo lo que se produce queda en
`workspace/editar/<slug>/`, que no viaja con el repositorio; la única escritura fuera es la copia
final a la carpeta de editados (`folders.edited` de `config.json`), que nunca reemplaza un archivo.
El porqué de cada decisión técnica está en los docstrings de `tools/animar/animar_video.py`,
`camara.py`, `tipos.py` y `escenas.py`.

## La marca en los gráficos

Los gráficos salen con la marca de `brand/brand.json`, sin tocar código:

- **Los colores** (`colors`): el acento, el fondo profundo, el de las tarjetas, el de peligro y los
  tonos que salen de ellos. Cada composición lleva el tema de la marca como variables CSS
  (`tools/theme/theme.py`); con la paleta de partida sale idéntica a como salía antes del tema.
- **Las tipografías** (`fonts`): `titles` para lo que se lee de un golpe, `emphasis` para la palabra
  en itálica, `body` para filas y pies, `mono` para los chips y el ASCII. Una familia que no es del
  tema de partida necesita su archivo en `brand/fonts/` (ver `brand/fonts/LEEME.md`);
  `python tools/theme/theme.py check` dice si alguna no se va a poder dibujar.
- **El isotipo** (`isotype`), si hay, va en el zócalo. Sin isotipo el zócalo sale igual, sin la
  ficha.
- **Los íconos** salen de `brand/assets/iconos.svg` (íconos de trazo que toman el color de la marca).
- **Los logos** de las herramientas salen de `brand/assets/logos.svg`, que arranca vacía. Un plan que
  pide un logo que no está frena y lo dice; una herramienta sin logo va con su nombre
  (`{"nombre": ...}` en `logos`). Cada logo es una marca de su dueño.

Lo que es gusto (qué se anima, cuánto, con qué tipo, el ritmo de la cámara y de los sonidos) vive en
[`references/estilo.md`](references/estilo.md), un punto de partida que la persona ajusta.

## Cuándo se usa

| Material | Qué se hace | Cómo se entrega en la carpeta de editados |
|---|---|---|
| La presentación de un video (la intro a cámara, cruda de la grabación) | Todos los pasos, con la base acelerada (paso 7) | `<DD-MM> presentacion <tema> - animado.mp4`. Es la que después `editar-yt-low` pega adelante del cuerpo con `ensamblar.py --presentacion`, y la que encuentra `ensamblar.py --buscar` |
| Un video con tarjetas (una bienvenida, un tutorial corto), crudo de la grabación | Todos los pasos, a su velocidad | `<DD-MM> <tema> - animado.mp4`, con el tema legible y la fecha de la grabación |
| Un video 16:9 que ya viene editado | Se saltea el corte: se arranca en el paso 7 con `--video <archivo>` si es una presentación, o en el 8 | Igual que arriba, según sea una presentación o no |

No va acá:

- **Solo sacar silencios, limpiar el audio y subtitular**, sin gráficos: es `editar-yt-low`.
- **El cuerpo de un video largo** con la presentación adelante: es `editar-yt-low`, que pega la
  presentación que deja esta capacidad.
- **Un reel vertical:** `editar-reel-low` o `editar-reel-mid`.
- **Los clips de un video largo:** `sacar-clips` → `armar-clips`.

## Qué necesita

Lo de `editar-yt-low`, y además:

- **ffmpeg con `perspective`, `gblur` y `sendcmd`**, que mueven la cámara y desenfocan detrás de una
  pantalla completa.
- **OpenCV**, que ubica a la persona con el modelo YuNet de `tools/animar/modelos/`.
- **Node 22 o superior y Chrome.** HyperFrames corre con `npx`, fijado en 0.8.140
  (`tools/presentacion/config.py`); la primera vez se baja solo. No pide clave ni login. Usa el Chrome
  del sistema si lo encuentra; si no, el suyo (`npx hyperframes browser ensure`).
- **Red al dibujar:** las tipografías del tema de partida llegan de Google Fonts. GSAP viaja en el
  repositorio (`tools/animar/vendor/`), y una tipografía con su archivo en `brand/fonts/` viaja
  adentro de cada composición.
- **Lugar en disco:** HyperFrames estima lo que ocupa la capa de gráficos sin comprimir (cuadros ×
  ancho × alto × 4) y no arranca si pasa del 90 % del lugar libre de su carpeta temporal. Si la
  temporal del sistema está en un disco casi lleno, `folders.hyperframes_tmp` de `config.json` la
  manda a otro. `armar` parte la capa según el lugar libre y `render` frena antes de una parte que no
  entra.
- **El encoder de la plataforma:** VideoToolbox en macOS, NVENC con una placa NVIDIA; sin ninguno,
  libx264, que tarda bastante más. Lo elige el motor con una prueba real.

`python tools/presentacion/config.py` imprime lo que ve esta máquina, y `/chequeo` prueba todo esto.

## Antes de empezar

Leé `brand/reglas.md`. Las reglas marcadas `[youtube]` o `[todo]` valen para esta capacidad, y **si
una regla choca con lo que dice esta skill, gana la regla**; si choca con un pedido puntual de la
persona para este video, gana el pedido. Una corrida no escribe reglas.

## Con qué se arranca

Se pregunta solo lo que falte, de a una cosa:

1. **El archivo.** Si la persona pasó una ruta, se usa esa. Si no:

   ```bash
   python tools/presentacion/buscar.py
   ```

   Lista las grabaciones de la carpeta de grabaciones (`folders.recordings`), la más reciente
   primero. Se muestra la más reciente y se pregunta una sola cosa: "¿Es este?".
2. **Si es una presentación o un video con tarjetas.** Casi siempre se deduce del pedido ("editá la
   presentación"); si no, se pregunta. Una presentación se acelera (paso 7) y se entrega con el
   nombre que encuentra `editar-yt-low`.
3. **El nombre y el rol del zócalo**, si el video lo lleva: salen de "Quién sos" de
   `brand/perfil.md` (el nombre de la marca, de `name` en `brand/brand.json`), o los dice la persona.
   **Nunca se inventan.** Con `brand/perfil.md` sin completar y sin respuesta, el video va sin zócalo.

El slug es `<AAAA-MM-DD>-presentacion-<tema>` para una presentación y `<AAAA-MM-DD>-<tema>` para otro
video, con la fecha de la grabación, en minúsculas y con guiones.

## Lo que tarda

Medido sobre una presentación de 7:55 de crudo (5:01 de corte, 2560x1440 a 60 fps, Ryzen 5 3600 y
RTX 3080, con NVENC):

| Paso | Tiempo |
|---|---|
| `analyze` con transcripción, ruidos y marcas | unos minutos (media hora de grabación tarda unos 4) |
| `render` del corte | 3 minutos |
| `subs.py palabras` y `capturar` | medio minuto cada uno |
| `ensamblar.py --base-animar` | unos 4 minutos |
| `render` de la capa de gráficos | **unos 12 a 17 segundos por segundo de capa**: con 204 s de capa tardó 40 minutos |
| `componer` | unos 8 minutos por cada 5 minutos de video |
| `subs.py quemar` | unos 4 minutos para 5 minutos de video |

Sobre una presentación de 46 s (43 s de corte, 39 s a 1.1x, con 21 s de capa en tres ventanas), con
la misma máquina: `analyze` 12 s, `render` del corte 33 s, `ensamblar.py --base-animar` 26 s,
`acelerar` 22 s, `preparar` 13 s, el render de la capa entre 200 y 300 s (9 a 14 s por segundo de
capa), `componer` unos 2 minutos y medio y `quemar` 37 s.

Un error que obliga a volver a renderizar la capa cuesta una hora en un video de varios minutos. Por eso el corte
se aprueba antes y las hojas de contacto se miran todas. Sin placa (libx264, o la transcripción por
CPU en una Mac) tarda bastante más. Los pasos que tardan se lanzan en segundo plano.

## Pasos

### El corte

**1. Analizar.**

```bash
python tools/editar/editar.py analyze --slug <slug> <crudo> --transcribe all --ruidos --marcas
```

La transcripción va en el idioma de `config.json`, corregida con `brand/glosario.json`. Si es un
video ya editado, se saltea el corte: se va al paso 7 (una presentación) o al 8 con ese archivo.

**2. Decidir los cortes de contenido.** Se lee `transcripcion.txt` entera, con el criterio de corte
de `editar-yt-low` (falsos arranques, repeticiones, la cola después de la última frase), y el borde
exacto sale de `editar.py words --slug <slug> --desde <s> --hasta <s>`. Los primeros 15 segundos no
pierden palabras: ahí está el gancho. Ante la duda, no se corta. Se escribe
`workspace/editar/<slug>/cortes.json`:

```json
{"archivos": [{"sacar": [[430.3, 430.8]], "zona_apretada": 0}], "refinar": true}
```

`"refinar": true` no se omite: el margen de silencio pasa a 0,20 s y cada empalme se refina para
que no suene brusco (solo achica cortes, nunca destapa uno de contenido; el detalle está en
`tools/editar/empalmes.py`). `"zona_apretada": 0` deja el mismo margen en todo el archivo. Para un
video con la pantalla grabada, `"refinar": {"pantalla": [x, y, ancho, alto]}` agrega que un corte no
muestre un pedazo de un paneo de esa zona (ver "Los empalmes refinados" en `editar-yt-low`); a
cámara completa no va.

```bash
python tools/editar/editar.py build --slug <slug>
```

`build` imprime cuánto queda, el margen y el refinado (tramos, cortes cambiados, la pausa mediana en
los empalmes y cuántos cortan sobre sonido, que tiene que ser 0), y deja `cortes-aplicados.txt` y
`refinar-informe.txt`. Esos números son los que se reportan, nunca uno calculado a mano. Si un
empalme de contenido queda mal, se corrige el borde en `"sacar"` y se vuelve a correr `build`.

**3. Las palabras, tramo por tramo, y las repeticiones.** Antes del render, porque detecta lo que
conviene cortar:

```bash
python tools/subs/subs.py palabras --slug <slug>
```

Transcribe cada tramo que queda, solo, sobre la línea de tiempo editada (deja `subs/palabras.json` y
`subs/texto.json`) y lista en `subs/repeticiones.txt` las posibles repeticiones que sobrevivieron al
corte. Una frase dicha dos veces seguidas se suma a `"sacar"` y se vuelve al paso 2.

**4. La aprobación.** Si algún corte saca palabras dichas (todo lo que está en `"sacar"` con texto,
y las marcas), **una persona lo aprueba antes del render**. Se muestra cada uno: el tramo, cuánto
dura, qué se va, textual, y cómo queda el empalme (de `cortes-aplicados.txt`). Para que lo escuche:

```bash
python tools/presentacion/borrador.py --slug <slug>
```

Deja `<slug>-borrador.mp4`, cortado con el mismo grafo del render y un encode rápido. **Solo con un
sí explícito se sigue.** Si no hay cortes de palabras (solo silencios y ruidos), se sigue sin
preguntar.

**5. Renderizar el corte.**

```bash
python tools/editar/editar.py render --slug <slug> --verify
```

Si la verificación no pasa, no se sigue.

**6. El audio limpio y la base para animar.**

```bash
python tools/editar/ensamblar.py --slug <slug> --sin-presentacion --base-animar
```

Limpia el audio, lo nivela a -17 LUFS y verifica, como en la edición simple, pero **no copia nada a
la carpeta de editados**. Después arma `<slug>-base-animar.mp4`: la imagen del render con el audio
limpio, sin encodear de nuevo. Esa base es la entrada de los gráficos. La imagen queda en la
resolución de la grabación: una grabación de 2560x1440 sale así; una de 1080p sale en 1080p, y
`ensamblar.py` la lleva a 2560x1440 recién cuando `editar-yt-low` la pega adelante del cuerpo.

### Los gráficos

**7. Acelerar la base (solo una presentación).** Una presentación va a 1.1x (`VELOCIDAD_INTRO` de
`tools/editar/config.py`), y se acelera acá, una sola vez, antes de los gráficos y los subtítulos:

```bash
python tools/animar/animar_video.py acelerar --slug <slug>
```

Deja `<slug>-base-animar-1.1x.mp4`, con la imagen remuestreada a los cuadros por segundo de la base y
el audio con `atempo` (mismo tono, mismo nivel), cortados en el mismo cuadro, y verifica la duración
y que audio e imagen terminen juntos (si no, `quemar` no entrega). Desde acá, la base de los
pasos 8 y 13 es ese archivo: como `preparar` y `subs.py palabras --video` lo transcriben, los gráficos
y los subtítulos quedan anclados a la voz acelerada. Un video que no es una presentación va a su
velocidad y se saltea este paso.

**8. Preparar.**

```bash
python tools/animar/animar_video.py preparar --slug <slug> --video workspace/editar/<slug>/<slug>-base-animar-1.1x.mp4
```

Con un video que no es una presentación, `--video` es `<slug>-base-animar.mp4`; con un video que ya
viene editado, ese archivo. Transcribe, detecta la cara y deja `animar/palabras.txt`.

**9. El plan.** Antes de escribirlo se leen enteros [`references/estilo.md`](references/estilo.md)
(qué se anima, cuánto y cómo) y [`references/plan.md`](references/plan.md) (el formato, los tipos y
los ejemplos). Se lee `palabras.txt` entero; para ubicar una zona se sacan cuadros con
`animar_video.py fotograma --slug <slug> --en <s>` y se miran con Read. A cámara completa el plan
lleva `"persona": "union"`, y los sonidos apagados que pida `estilo.md` van en `"sin_sonidos"`. Se
escribe `workspace/editar/<slug>/animar/plan.json` y se valida, que no escribe nada:

```bash
python tools/animar/animar_video.py validar --slug <slug>
```

**10. Armar y mirar.**

```bash
python tools/animar/animar_video.py armar --slug <slug>
python tools/animar/animar_video.py lint --slug <slug>
python tools/animar/animar_video.py snapshot --slug <slug>
```

`lint` tiene que dar 0 errores en `capas` y en `vista`; los avisos son del Studio de HyperFrames.
**Cada hoja de contacto (`animar/vista/snaps/contact-sheet*.jpg`) se mira con Read**: que todo se lea,
que nada tape la cara, que nada se pise con un subtítulo (la franja de abajo, desde y=1160 de 1440).
Se corrige el plan y se vuelve a armar.

**11. Renderizar la capa**, en segundo plano, y seguirla:

```bash
python tools/animar/animar_video.py render --slug <slug>
python tools/animar/animar_video.py progreso --slug <slug>
```

**12. Componer.**

```bash
python tools/animar/animar_video.py componer --slug <slug>
```

Deja `<slug>-animado.mp4` con la cámara, la capa y los efectos, en un solo encode, y lo verifica
(cuadros, audio, sincronía en cada borde de ventana, PSNR de los cuadros sin animación, gráficos en
su cuadro, la cara bajo un gráfico). Los cuadros de `animar/verificacion/` se miran con Read.

### Los subtítulos y la entrega

**13. Corregir el texto.** Con una presentación, primero se transcribe de nuevo sobre la base
acelerada, como un solo tramo, porque las palabras del paso 3 tienen los tiempos sin acelerar:

```bash
python tools/subs/subs.py palabras --slug <slug> --video workspace/editar/<slug>/<slug>-base-animar-1.1x.mp4
```

Después se copia `subs/texto.json` a `subs/texto-corregido.json` y se corrige lo que Whisper
escribió mal: nombres propios, el voseo (usás, tenés), "IA". Un texto por tramo, en el mismo orden.
**No se agrega nada que no se diga.** Las correcciones de siempre (`brand/glosario.json`) ya vienen
aplicadas. Después:

```bash
python tools/subs/subs.py alinear --slug <slug>
```

**14. Capturar.**

```bash
python tools/subs/subs.py capturar --slug <slug> --derecha 154.1-163.5 --ocultar 32.1-39.2,206.3-213.1
```

- `--derecha`: la ventana del zócalo. Ahí los subtítulos van a la derecha y más cortos, para no
  pisarlo.
- `--ocultar`: las ventanas a pantalla completa (las `cinetica`, una `pantalla`, una `malla`, la
  `transicion` con `"mitad": "tapa"` del final). Ahí no va ningún subtítulo.

Los rangos salen de la lista de gráficos que imprime `validar`. Se lee `subs/png/cues.json` entero
antes de quemar: es el texto que va a quedar en la imagen.

**15. Quemar y entregar.**

```bash
python tools/subs/subs.py quemar --slug <slug> --video workspace/editar/<slug>/<slug>-animado.mp4 --entregar "<DD-MM> presentacion <tema> - animado.mp4"
```

Superpone la franja con el encoder de la plataforma y copia el audio del video animado tal cual.
Verifica los cuadros, el audio, que los subtítulos estén donde van y no estén en las pantallas
completas, y la sonoridad (-17 ±1 LU, pico real hasta -1,0 dBTP). Si todo pasa, copia a la carpeta de
editados con ese nombre; si el nombre ya existe, corta antes de encodear. Una presentación se entrega
siempre con el nombre de arriba, y `quemar` se niega a otro que `ensamblar.py --buscar` no encuentre.
Sin `--entregar` el archivo queda en la carpeta de trabajo.

**16. La entrega.** Se informa la ruta, la duración, el corte (lo que imprimió `build`, los cortes de
palabras aprobados), la lista de gráficos y movimientos que imprime `validar`, la verificación de
`componer` y la de `quemar`. Si es una presentación, se recuerda que la pega `editar-yt-low` adelante
del cuerpo (`ensamblar.py --presentacion "<ruta>"`, o `--buscar` la encuentra sola). Nada se publica.

## Iterar

| Si cambia | Se toca | Se corre de nuevo |
|---|---|---|
| Un texto, un gráfico, un sonido, un movimiento | `animar/plan.json` | validar → armar → snapshot → render `--forzar` → componer `--forzar` → quemar |
| La marca (un color, una tipografía, el isotipo) | `brand/brand.json` | armar → snapshot → render `--forzar` → componer `--forzar` → quemar |
| Un subtítulo | `subs/texto-corregido.json` | alinear → capturar → quemar |
| Un corte | `cortes.json` | build → palabras → aprobación → render del corte → ensamblar → acelerar `--forzar` → preparar → revisar las anclas del plan → armar → render → componer → palabras `--video` → alinear → capturar → quemar |

La entrega anterior no se reemplaza: una nueva va con otro nombre en `--entregar`.

## Dónde se decide

| Qué | Quién lo decide |
|---|---|
| El corte y el audio | Como en `editar-yt-low`, salvo que **los cortes que sacan palabras los aprueba la persona antes del render** |
| Si es una presentación (y va a 1.1x) | El pedido, o la persona |
| El nombre y el rol del zócalo | `brand/perfil.md` o la persona; nunca la edición |
| Qué se anima, con qué tipo y en qué palabra | Claude, con `references/estilo.md` |
| Los colores, las tipografías, el isotipo, los íconos y los logos | `brand/` |
| Que nada pise el subtítulo ni tape la cara | Claude, mirando las hojas de contacto; `validar` frena un movimiento que corta a la persona |
| Qué se publica y cuándo | La persona |

## Reglas fijas

- **Los colores son los de la cámara.** Ni LUT ni viñeta.
- **Las tarjetas son obligatorias.** Un nivel medio sin gráficos no se entrega.
- **Una presentación va a 1.1x, acelerada una sola vez**, en el paso 7, y nada la vuelve a acelerar
  después: ni `ensamblar.py` ni el cuerpo. Un video que no es una presentación va a su velocidad.
- **Ningún render del corte sin aprobación** cuando saca palabras dichas.
- **Ningún dato que no esté en el audio**, ni en los gráficos ni en los subtítulos. El nombre y el
  rol del zócalo salen de `brand/` o de la persona.
- **Nunca se sobreescribe** un original ni un archivo de la carpeta de editados.
- **No se renderiza la capa sin mirar las hojas de contacto.**
- **No se corre `npx hyperframes skills`** ni nada que escriba fuera del repositorio: escribe en
  `~/.claude`, que es de la persona.
- **Nada se publica.** La capacidad entrega un archivo; qué sale y cuándo lo decide una persona.

## Las trampas

- **El disco de HyperFrames.** Antes de capturar, HyperFrames estima lo que ocupa la capa sin
  comprimir y no arranca si pasa del 90 % del lugar libre de su carpeta temporal. Con la temporal en
  un disco casi lleno, `folders.hyperframes_tmp` de `config.json` la manda a otro disco. `armar`
  parte la capa según ese lugar libre (`ANIMAR_CAPTURA_FRACCION_LIBRE`, 0,6) y `render` frena antes de
  una parte que no entra, con qué hacer.
- **`render --forzar`** cuando quedó `animar/capas/cuadros/` de un render cortado: sin la bandera
  no lo reemplaza.
- **La cabeza cortada en un reencuadre largo.** A cámara completa la zona de la cabeza es grande, y
  un reencuadre encuadra la zona del instante en que arranca: si la persona se mueve durante el
  sostenido, se sale. `"persona": "union"` usa, en cada movimiento, la unión de las caras con aire de
  todo lo que dura.
- **`versus` con `"lado": "izquierda"`** ocupa dos tercios del cuadro y tapa la cara a cámara
  completa, aun con reencuadre. Se usan tarjetas con pasos.
- **La `tarjeta` mide 900 px de diseño (casi la mitad del cuadro).** Con la persona cerca del centro
  del cuadro, el reencuadre no la puede correr más (no hay imagen más allá del borde) y la tarjeta le
  tapa la cara: `componer` lo marca como `FALLA` en "la cara bajo un gráfico". Ahí van `lista`,
  `texto` o `logos` con `"velo": "corto"`, que ocupan solo lo que mide su texto. Se ve antes del
  render, en la hoja de contacto.
- **El reencuadre arranca antes que el gráfico.** Si los dos empiezan en la misma palabra, el gráfico
  entra mientras la cámara todavía no se movió y tapa la cara unos cuadros: el `desde` del reencuadre
  va una o dos palabras antes.
- **La palabra final de una `cinetica`** se queda medio segundo si `hasta` cae justo después de
  ella. `hasta` va en la frase siguiente.
- **Una hoja de contacto tomada en el pulso del énfasis** muestra las palabras pegadas. Antes de
  "arreglarlo", se mira con `snapshot --at` un momento más tarde.
- **La verificación de `componer` puede dar una falsa alarma** en "gráficos en su cuadro": se revisa
  comparando el PSNR de ese cuadro contra los cuadros vecinos de la capa antes de rehacer nada; no se
  entrega sin esa revisión.
- **Las rutas con espacios:** HyperFrames corre por `npx`, y en Windows pasa por `cmd`; las
  herramientas ya pasan rutas relativas. Si se opera a mano, ningún argumento lleva espacios.
- **El progreso no se mira con `| tail`**: `progreso` lee el log. Antes de dar por trabado un
  render, se mide el tiempo con el reloj; recién si el log no cambia en más de tres minutos vale
  sospechar.
- **Las variables de entorno ganan sobre `config.json`.** Si la terminal tiene `EDITADOS_DIR`,
  `OBS_DIR` o `HYPERFRAMES_TMP_DIR`, esas carpetas pisan las de `config.json` (lo dice
  `python tools/studio_config.py`).

## Antes de entregar

- **`build` dice 0 cortes sobre sonido**, `repeticiones.txt` se leyó entero y **los cortes de
  palabras están aprobados**.
- **`render --verify` del corte pasó** y `ensamblar.py --base-animar` verificó.
- **`lint` con 0 errores y cada hoja de contacto mirada.**
- **`componer` verificó**, y sus cuadros de `animar/verificacion/` se miraron.
- **`cues.json` se leyó entero**, y ningún subtítulo dice algo que no se dijo.
- **`quemar` verificó y copió.** Si una línea dice `FALLA`, no hay entrega.
- **Se miraron con Read tres cuadros del archivo entregado**: uno con un gráfico, uno con el
  zócalo si hay, y uno a pantalla completa si hay. Se sacan a la carpeta de trabajo con
  `ffmpeg -ss <segundo> -i "<archivo>" -frames:v 1 cuadro-<segundo>.png`.

## Lo que todavía no está verificado

- **El render en una Mac.** VideoToolbox (la prueba, la calidad traducida de la escala de CRF en
  `tools/editar/config.py`) y HyperFrames por CPU no se probaron en una Mac.
- **La densidad de gráficos** (como máximo 4 gráficos y 3 movimientos por minuto) es un criterio de
  partida (`references/estilo.md`), no una medición sobre videos propios.
- **El nivel entero se corrió de punta a punta en esta versión una sola vez**, sobre una
  presentación de 46 s a cámara completa (con una lista, una tesis cinética, un texto, la transición
  de cierre y dos reencuadres), con la marca de partida y con otra paleta y otra tipografía de
  títulos. Una presentación entera de varios minutos, con varias partes de capa, no; el zócalo con
  nombre e isotipo tampoco.
- **Un video con tarjetas que no sea a cámara** (pantalla grabada con la cara en un recuadro) no pasó
  por este nivel entero: la persona se declara a mano en `"persona"` del plan.
- **Una tipografía propia en los gráficos** se probó con un solo cambio de familia de títulos; una
  familia más ancha puede hacer que un texto no entre en su tarjeta. Se ve en la hoja de contacto.

## Nunca

- **Entregar un nivel medio sin gráficos.**
- **Renderizar el corte sin el sí de la persona** cuando saca palabras.
- **Acelerar dos veces**, ni acelerar un video que no es una presentación sin que lo pidan.
- **Inventar el nombre o el rol del zócalo.**
- **Un color escrito con su hex en el plan**: va con las variables de la marca (`var(--accent)`).
- **Algo que tape la cara**, salvo una pantalla completa a propósito.
- **Entregar si una verificación no pasó**, ni sobreescribir un archivo de la carpeta de editados.
- **Publicar ni subir nada.**
