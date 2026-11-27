---
name: editar-reel-mid
description: "Trigger: editá el reel con tarjetas, animá el reel, ponele gráficos al reel, el reel con la marca, edición con tarjetas del reel, /editar-reel-mid. Edita un reel nativo de Instagram grabado en vertical con el estilo propio de nivel medio: el corte y el audio de la edición simple, las tarjetas y gráficos animados con los colores y las tipografías de brand/brand.json, anclados a las palabras con una densidad medida, el texto del gancho arriba y la placa final con la palabra del ángulo, reencuadres en las costuras y efectos de sonido suaves, los subtítulos de la marca y los colores originales de la cámara. Deja el reel en su carpeta (workspace/instagram/<fecha>-<slug>/) y no lo publica. NO es la edición simple sin gráficos (editar-reel-low), ni un video de YouTube (editar-yt-low), ni los clips de un video largo (sacar-clips y armar-clips), ni el guion del reel (generar-ig-reel)."
license: MIT
metadata:
  author: australis-ai
  version: "1.0"
---

# Editar un reel, nivel medio

Toma la grabación vertical de un reel nativo y entrega el reel editado, 1080x1920 a 30 fps, con
**el corte del motor, los subtítulos de la marca, los gráficos animados de la marca y los colores de
la cámara**. Las cuatro cosas juntas:

- **El corte y el audio:** los de `editar-reel-low`, con su ritmo y su nivel (-14 LUFS).
- **Los gráficos:** tarjetas, textos cinéticos, el texto del gancho arriba y la placa
  `COMENTÁ <PALABRA>` sobre una cola congelada al final, cada uno anclado a una palabra dicha
  (`tools/motion/mg_reel.py`). Densidad medida: dos o tres gráficos en un reel de 30 a 45 segundos.
- **La cámara:** reencuadres entre 1,00 y 1,08 solo en las costuras, para que el salto de un corte no
  se vea. Sin golpes.
- **Los subtítulos:** los de la marca, en la entrada 9:16 (los mismos de `editar-reel-low`),
  escondidos debajo de la placa.

**Nunca se entrega un nivel medio sin gráficos**: eso es `editar-reel-low`. Las tarjetas son lo que
define el nivel.

Las herramientas son las de `editar-reel-low` más `mg_reel.py`, que corre por `tools/reel/reel.py`
sobre las rutas fijas de la carpeta de trabajo. Todo queda en `workspace/editar/<slug>/`, que no viaja
con el repositorio; la única escritura fuera es la copia a la carpeta del reel, que nunca reemplaza un
archivo. No se acelera.

## La marca en los gráficos

Los gráficos salen con la marca de `brand/brand.json`, sin tocar código:

- **Los colores** (`colors`): el acento, el fondo profundo, el de las tarjetas, el de peligro y los
  tonos que salen de ellos. Cada composición lleva el tema de la marca como variables CSS
  (`tools/theme/theme.py`); con la paleta de partida sale idéntica a como salía antes del tema.
- **Las tipografías** (`fonts`): `titles` para lo que se lee de un golpe, `emphasis` para la palabra
  en itálica, `body` y `mono` para los chips y las terminales. Una familia que no es del tema de partida
  necesita su archivo en `brand/fonts/` (ver `brand/fonts/LEEME.md`); `python tools/theme/theme.py
  check` dice si alguna no se va a poder dibujar.
- **El texto del gancho** va en una caja con los colores del título de los clips (`subtitles.title_box`
  y `subtitles.title_text`).
- **Los íconos** salen de `brand/assets/iconos.svg` (íconos de trazo que toman el color de la marca).
- **Los logos** de las herramientas salen de `brand/assets/logos.svg`, que arranca vacía. Un plan que
  pide un logo que no está frena y dice cómo traerlo:
  `node .claude/skills/armar-presentacion-yt/assets/traer-logos.js <slug>`. Cada logo es una marca
  de su dueño.

Lo que es gusto (cuántos gráficos, qué tipo para qué momento, el ritmo) vive en
[`references/estilo.md`](references/estilo.md), un punto de partida que la persona ajusta.

## Cuándo se usa

| Material | Capacidad |
|---|---|
| Un reel nativo grabado en vertical, con tarjetas medidas | Esta |
| El mismo reel solo con cortes, audio y subtítulos | `editar-reel-low` |
| Un video horizontal de YouTube | `editar-yt-low` |
| Momentos de un video largo, con el llamado de cierre | `sacar-clips` → `armar-clips` |
| El guion del reel, antes de grabarlo | `generar-ig-reel` |

## Qué necesita

Lo de `editar-reel-low`, y además:

- **Node 22 o superior y Chrome.** HyperFrames corre con `npx`, fijado en 0.8.140
  (`tools/presentacion/config.py`); la primera vez se baja solo. No pide clave ni login. Usa el Chrome
  del sistema si lo encuentra; si no, el suyo (`npx hyperframes browser ensure`).
- **Red al renderizar:** la composición carga GSAP desde jsDelivr y las tipografías del tema de partida
  desde Google Fonts. Una tipografía con su archivo en `brand/fonts/` viaja adentro.
- **Lugar en disco:** HyperFrames estima lo que ocupa la captura sin comprimir (unos 8 GB para un reel
  de 33 segundos) y no arranca si pasa del 90 % del lugar libre de su carpeta temporal. Si la temporal
  del sistema está en un disco casi lleno, `folders.hyperframes_tmp` de `config.json` la manda a otro.

`/chequeo` prueba todo esto.

## Antes de empezar

Leé `brand/reglas.md`. Las reglas marcadas `[reels]` o `[todo]` valen para esta capacidad, y **si
una regla choca con lo que dice esta skill, gana la regla**; si choca con un pedido puntual de la
persona para este reel, gana el pedido. Una corrida no escribe reglas.

## Con qué se arranca

Lo mismo que `editar-reel-low`: la grabación vertical (con `--desde` y `--hasta` si la tanda tiene
varios reels en un archivo), la carpeta del reel (`workspace/instagram/<AAAA-MM-DD>-<slug>/`) y la
música, si hay biblioteca. De la carpeta salen además:

- **`TEXTO 1`** de `reel.md`, el texto del gancho;
- **`TEXTO 2`** de `reel.md`, el dato que ancla;
- **la `palabra`** de `reel.json`, la de la placa. Es la del ángulo del reel, tal cual está en
  «Ángulos» de `brand/canales.md` (la deja `generar-ig-reel`).

Se pregunta solo lo que falte, de a una cosa, y **nada de esto se inventa**:

- Sin `reel.md`, o sin sus textos en pantalla, se le piden a la persona (o se vuelve a
  `generar-ig-reel`).
- Sin `reel.json`, la palabra sale del ángulo que la persona elija de `brand/canales.md`, o la dice
  ella. Tiene que ser la palabra cuya respuesta automática ya existe.
- Si la persona todavía no tiene palabra y quiere el reel igual, sale sin placa ni cola congelada
  (paso 8 con `--cola 0`), y se dice al entregar.

El slug de trabajo es `<AAAA-MM-DD>-<slug>-reel-mid`, con la fecha y el slug de la carpeta del reel.

## Lo que tarda

Medido sobre 90 segundos de una grabación vertical (57,6 s de corte, 59,2 s con la cola, Ryzen 5
3600 y RTX 3080, con NVENC): `fuente` 37 s, `analyze` 14 s, `render --verify` 17 s, `ensamblar` 15 s,
`encuadrar` 11 s, el render de los gráficos 174 s, `capturar` 5 s y `terminar` 23 s. Unos cinco
minutos y medio en total, sin contar la lectura ni el plan. Sin placa NVIDIA, el render de los
gráficos codifica por CPU y tarda más.

## Pasos

Todos los comandos se corren desde la raíz del repositorio.

### El corte

**1 a 5. La fuente, el análisis, los cortes, las palabras y el render del corte.** Son los pasos 1 a
5 de `editar-reel-low`, con el mismo criterio (la toma buena es la última, `"refinar": true` sin
`"zona_apretada"`, 0 cortes sobre sonido, `repeticiones.txt` leído):

```bash
python tools/reel/reel.py fuente --slug <slug> --video "<grabación vertical>"
python tools/editar/editar.py analyze --slug <slug> workspace/editar/<slug>/<slug>-fuente.mp4 --transcribe all --ruidos --marcas
python tools/editar/editar.py build --slug <slug>
python tools/subs/subs.py palabras --slug <slug>
python tools/editar/editar.py render --slug <slug> --verify
```

`hoja-fuente.jpg` se mira con Read después de `fuente`. Los cortes que sacan palabras no piden
aprobación previa, como en `editar-reel-low`: el render del corte tarda segundos y la lista se muestra
al entregar.

**6. El audio limpio y la base para los gráficos.**

```bash
python tools/reel/reel.py ensamblar --slug <slug> --base-animar
```

Limpia y nivela el audio a -14 LUFS, verifica, y arma `<slug>-base-animar.mp4`: la imagen del render
con ese audio, sin encodear de nuevo.

**7. Corregir el texto.** Se copia `subs/texto.json` a `subs/texto-corregido.json`, se corrige lo que
Whisper escribió mal (nombres propios, el voseo, "IA"), sin agregar nada que no se diga, y:

```bash
python tools/subs/subs.py alinear --slug <slug>
```

Va antes del plan: `subs/palabras-corregidas.json` son las anclas de los gráficos.

### Los gráficos

**8. Los reencuadres y la cola.** En `workspace/editar/<slug>/encuadre.json`, la clave `"zooms"` es
una lista de `[segundo, zoom]` sobre la línea de tiempo editada. En este nivel cada segundo es una
costura: el arranque de un tramo, que `subs.py palabras` imprime como `[tNN  segundo]`. Por ejemplo,
después de una pausa larga que se cortó y de vuelta en el tramo siguiente:

```json
"zooms": [[0, 1.0], [4.3333, 1.06], [18.3333, 1.0]]
```

```bash
python tools/reel/reel.py encuadrar --slug <slug>
```

Aplica cada zoom anclado arriba y centrado en la cara, imprime el mentón de cada encuadre (de ahí sale
el `top` de los gráficos del pecho) y se niega si un zoom bajaría el mentón hasta el subtítulo. Suma
1,6 segundos de cuadro congelado al final, donde va la placa (`--cola 0` si el reel va sin placa).
Deja `<slug>-encuadrado.mp4`. En una escena con la pantalla arriba y la cámara abajo los zooms quedan
en 1,0: se niega a otro.

**9. El plan.** Antes de escribirlo se lee entero [`references/estilo.md`](references/estilo.md) (qué
gráfico para qué momento, las zonas de la pantalla y la densidad de este nivel), y
`subs/palabras-corregidas.json` para las anclas. Se escribe `workspace/editar/<slug>/mg/plan.json`.
Como forma:

```json
{
  "intensidad": 1.0, "entrada": "suave", "volumen_sfx": 0.8,
  "overlays": [
    {"tipo": "titulo", "nombre": "gancho", "paralelo": true, "desde": 0, "hasta": {"frase": "yo no tengo"},
     "top": 180, "texto": "Esto no lo *edité* yo"},
    {"tipo": "cinetica", "nombre": "la duda", "top": 1270, "desde": "editar", "hasta": "hoy",
     "icono": {"nombre": "help", "en": "editar", "tam": 100, "color": "var(--danger)"},
     "lineas": [{"texto": "¿Editar *video*?", "en": "editar", "tam": 86, "letras": false}]},
    {"tipo": "tarjeta", "nombre": "anima", "top": 1270, "desde": {"palabra": "claude", "ocurrencia": 2},
     "hasta": {"frase": "lo que yo"},
     "pasos": [{"icono": "bot", "texto": "*Claude*", "en": {"palabra": "claude", "ocurrencia": 2}},
               {"icono": "sparkles", "texto": "Hace las|*animaciones*", "en": "animaciones"}]},
    {"tipo": "impacto", "nombre": "PLACA", "desde": "cosa", "duracion": 10, "centro": 900,
     "pasos": [{"icono": "message", "en": "cosa",
                "lineas": [{"texto": "Comentá", "tam": 120, "en": "cosa", "letras": false},
                           {"texto": "*<PALABRA>*", "tam": 170, "en": "cosa"}]}]}
  ]
}
```

`*palabra*` va en el color de acento y `|` corta la línea. Un color en el plan se escribe con las
variables de la marca (`var(--accent)`, `var(--danger)`), nunca con un hex: así sigue a `brand.json`.
Un paso con `"logo": "<slug>"` en lugar de `"icono"` muestra el logo de esa herramienta, si está en
`brand/assets/logos.svg`.

**10. Armar y mirar.**

```bash
python tools/reel/reel.py armar --slug <slug>
python tools/reel/reel.py lint --slug <slug>
python tools/reel/reel.py snapshot --slug <slug>
```

`armar` imprime la ventana de cada gráfico y, si hay pantallas completas, la línea de `--ocultar` para
los subtítulos. `lint` tiene que dar 0 errores; los avisos `composition_file_too_large`,
`nested_structure_needs_subcomposition` y `overlapping_gsap_tweens` no afectan el render. **La hoja de
contacto (`mg/proyecto/snaps/contact-sheet.jpg`) se mira con Read**: que todo se lea, que nada tape la
cara, que ningún gráfico del pecho baje de y=1490, donde arranca el subtítulo. Se corrige el plan y se
vuelve a armar.

**11. Renderizar**, en segundo plano:

```bash
python tools/reel/reel.py render --slug <slug>
```

Deja `<slug>-mg-v1.mp4` (o la versión siguiente: no pisa). Con NVENC codifica por la placa; sin ella,
por CPU.

### Los subtítulos y la entrega

**12. Capturar.**

```bash
python tools/subs/subs.py capturar --slug <slug> --formato 9:16 --ocultar <los rangos que imprimió armar>
```

Sin pantallas completas (sin placa), va sin `--ocultar`. Se lee `subs/png/cues.json` entero.

**13. Terminar.**

```bash
python tools/reel/reel.py terminar --slug <slug> --video <slug>-mg-v1.mp4
```

Comprueba que el render tenga los cuadros del clip encuadrado (o uno más de la cola: `mg_reel`
escribe la duración con tres decimales y HyperFrames redondea para arriba) y que su sonido esté en
sincronía con el clip, por correlación. Después nivela el sonido otra vez a -14 LUFS, porque
HyperFrames mezcla los efectos y mueve el nivel, y quema los subtítulos con `subs.py quemar`, que
verifica cuadros, audio, que los subtítulos estén y no estén en las pantallas completas, la sonoridad
(-14 ±1 LU) y el pico real. Deja `<slug>-mg-v1-nivelado-subs.mp4`.

**14. La música**, si la persona eligió un tema (ver "Con qué se arranca" en `editar-reel-low`):

```bash
python tools/reel/reel.py musica --slug <slug> --video <slug>-mg-v1-nivelado-subs.mp4 --tema "<archivo de la biblioteca>"
```

Es el paso 8 de `editar-reel-low`. En este nivel la música baja 8 dB en cada pantalla completa y se
apaga hasta el silencio debajo de la placa final, que lee de `mg/plan.json` y `mg/proyecto/meta.json`.
Deja `<slug>-mg-v1-nivelado-subs-musica.mp4`. Sin tema, no se corre.

**15. Mirar el reel.** Se sacan cuatro cuadros, el gancho, dos gráficos y la placa, con
`ffmpeg -ss <segundo> -i "<archivo>" -frames:v 1 cuadro-<segundo>.png` en la carpeta de trabajo, y se
miran con Read: el subtítulo se lee y no lo pisa ningún gráfico, nada tapa la cara, la placa dice la
palabra del ángulo.

**16. Entregar.**

```bash
python tools/reel/reel.py entregar --slug <slug> --video <slug>-mg-v1-nivelado-subs-musica.mp4 --nivel mid --reel workspace/instagram/<AAAA-MM-DD>-<slug-del-reel>
```

Copia a la carpeta del reel como `reel-mid-v1.mp4` (o la versión siguiente). Sin música, se entrega
`<slug>-mg-v1-nivelado-subs.mp4`.

**17. La entrega.** Se informa la ruta, la duración, el corte (lo que imprimió `build`, la lista de
cortes de contenido con el texto que se fue), la lista de gráficos que imprimió `armar`, los
reencuadres, las verificaciones de `terminar` y la música (el tema y su licencia, o que va sin música).
Si el reel tiene pieza (`piezaId` de `reel.json`), se ofrece pasarla a `producida` (paso 9 de
`method/producir-reels.md`); con el sí de la persona, se escribe
`workspace/editar/<slug>/pieza.json` con `{"id": "<piezaId>", "estado": "producida"}` y:

```bash
python tools/content/records.py piezas actualizar workspace/editar/<slug>/pieza.json
```

Nada se publica.

## Iterar

| Si cambia | Se toca | Se corre de nuevo |
|---|---|---|
| Un texto, un gráfico, un sonido | `mg/plan.json` | armar → snapshot → render → terminar (con `--forzar`) → musica |
| La marca (un color, una tipografía) | `brand/brand.json` | armar → snapshot → render → terminar (con `--forzar`) → musica |
| El tema de música | Nada: es un flag | musica `--tema <otro> --forzar` |
| Un reencuadre | `encuadre.json` | encuadrar `--forzar` → armar → snapshot → render → terminar |
| Un corte | `cortes.json` | build → palabras → render del corte → ensamblar → alinear → encuadrar → revisar las anclas → armar → render → capturar → terminar |

## Dónde se decide

| Qué | Quién lo decide |
|---|---|
| El corte, los subtítulos y el audio | Como en `editar-reel-low` |
| El texto del gancho, el dato y la palabra de la placa | La carpeta del reel (`reel.md`, `reel.json`) o la persona; nunca la edición |
| Qué se anima, con qué tipo y en qué palabra | Claude, con `references/estilo.md` |
| Los colores, las tipografías, los íconos y los logos | `brand/` |
| Que nada pise el subtítulo ni tape la cara | Claude, mirando la hoja de contacto; `encuadrar` frena un zoom que baje el mentón |
| Qué se publica y cuándo | La persona |

## Reglas fijas

- **Los colores son los de la cámara.** Ni LUT ni viñeta.
- **Las tarjetas son obligatorias**, y el texto del gancho y la placa también (paso 9 del método),
  salvo un reel sin palabra todavía, que sale sin placa y se dice.
- **No se acelera.**
- **Ningún dato que no esté en el audio**, ni en los gráficos ni en los subtítulos. El texto del
  gancho y la placa salen de la carpeta del reel o de la persona.
- **No se renderiza sin mirar la hoja de contacto.**
- **No se corre `npx hyperframes skills`** ni nada que escriba fuera del repositorio: escribe en
  `~/.claude`, que es de la persona.

## Antes de entregar

- **Lo de `editar-reel-low`**: `hoja-fuente.jpg` mirada, `build` con 0 cortes sobre sonido,
  `repeticiones.txt` leído, `render --verify` pasado y `cues.json` leído entero.
- **`lint` con 0 errores y la hoja de contacto mirada.**
- **`terminar` verificó**, y con música, `reel.py musica` también. Si una línea dice `FALLA`, no hay
  entrega.
- **Se miraron con Read los cuatro cuadros del paso 15.**
- Se entrega la ruta, la lista de cortes aplicados y la de gráficos.

## Lo que todavía no está verificado

- **La densidad** es un criterio de partida (ver `references/estilo.md`), no una medición sobre
  reels propios.
- **Lo que no está verificado en `editar-reel-low`** vale acá también: el encoder y la transcripción
  en una Mac, los subtítulos en vertical, el ritmo y la escena con la pantalla arriba.
- **El render de los gráficos en una Mac** no se probó: codifica por CPU (la codificación por placa de
  HyperFrames solo se midió con NVENC).
- **Dos reescalados en un encuadre con zoom:** la fuente lleva la cámara a cuadro lleno y el zoom
  vuelve a escalar.
- **Una tipografía propia en los gráficos** se probó con un solo cambio de familia de títulos; el
  ancho de una familia más ancha puede hacer que un texto no entre en su tarjeta. Se ve en la hoja de
  contacto.

## Nunca

- **Entregar un nivel medio sin gráficos**, o sin el texto del gancho y la placa (salvo el reel sin
  palabra, que se avisa).
- **Una palabra en la placa que no sea la del ángulo del reel.**
- **Un golpe de cámara o un zoom fuera de una costura.**
- **Algo que tape la cara**, salvo la placa a pantalla completa con la cara desenfocada detrás.
- **Un color escrito con su hex en el plan**: va con las variables de la marca.
- **Entregar si una verificación no pasó**, ni sobreescribir un reel entregado.
- **Publicar ni subir nada.**
