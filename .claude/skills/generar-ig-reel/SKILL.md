---
name: generar-ig-reel
description: "Trigger: generá el guion de un reel, armá un reel de Instagram, reel nativo, guion de reel, los reels de la semana, armá el lote de reels, reels de las conversaciones de hoy, /generar-ig-reel. Produce reels nativos de Instagram con los pasos 2 a 7 de method/producir-reels.md: cada reel atado a un ángulo de brand/canales.md, con su tipo (reputación o conexión) y su formato (a cámara o documentado), tres opciones de gancho, el guion, los textos en pantalla y el pie con la palabra del ángulo. En modo lote propone los reels de la semana y, con la confirmación de la persona, los registra planificados en workspace/piezas.json. Deja borradores en la carpeta; no graba, no edita y no publica. NO usar para sacar clips de un video largo, que es sacar-clips y armar-clips, ni para editar un reel ya grabado, que es editar-reel-low."
license: MIT
metadata:
  author: australis-ai
  version: "1.0"
---

# Generar reels nativos de Instagram

Escribe reels nativos: los que se piensan para Instagram, con un ángulo, una hipótesis y la palabra
del ángulo como pedido. Corre los pasos 2 a 7 de `method/producir-reels.md` (de acá en adelante, «el
método»): cosechar, armar el lote, ángulo y concepto, gancho, guion, pedido y pie. La persona elige;
esta capacidad propone, escribe el borrador y registra las piezas que ella confirma.

**No es un guion cerrado.** El gancho va textual porque es la primera impresión y no se improvisa; el
resto son bullets, cada uno una idea concreta que la persona desarrolla con sus palabras. Un guion
palabra por palabra leído a cámara se nota y no suena a ella. En el formato documentado no hay guion.

**Lo concreto va nombrado y en pantalla** (el método, «Qué es un reel nativo»). La tesis sola a cámara
no se produce: si el concepto no tiene algo que se vea haciendo el trabajo, se cambia el concepto.

Lo que esta capacidad no hace: grabar, editar, publicar ni conectar la respuesta automática (pasos 8 a
11 del método), medir (paso 12) ni reprobar al ganador (paso 13). La edición del reel grabado (paso
9) es `editar-reel-low`, o `editar-reel-mid` con tarjetas, el texto del gancho y la placa. **Los clips de un video largo son otro carril**: los elige `sacar-clips` y
los monta `armar-clips`, con su llamado. Esta capacidad no corta ni monta video.

## Antes de empezar

Leé:

- `method/producir-reels.md`: «Disparador», «Dos carriles», «Qué es un reel nativo» y los pasos 1 a 7
  y 12.
- `brand/canales.md`: la fila de Instagram (**cuántos reels, qué días y el reparto entre ángulos**),
  «Ángulos» y «Cómo medís» (la señal y el umbral). Lo que no diga, sale del método como esté escrito
  ese día, nunca de memoria ni de esta capacidad.
- `brand/perfil.md`: «Lo que repetís siempre» (las ideas, con su número) y «Qué mostrás de tu vida»
  (el límite de un reel de conexión).
- `brand/voz.md`: la voz, las líneas rojas, las reglas editoriales y el ajuste para Instagram
  (dinámico, visual, más corto y directo).
- `brand/avatar.md`: su dolor en dos capas, cómo habla, sus objeciones.
- `brand/reglas.md`: las reglas `[reels]` y `[todo]`. **Si una regla choca con lo que dice esta
  skill, gana la regla.** Si choca con el método, decilo al entregar en vez de elegir en silencio.

**El estado de cada archivo** (`status` en el encabezado): con uno en `template`, decí en una línea
cuál falta y que se completa con `/arranque`, y seguí con lo que haya. **Sin ningún ángulo con
palabra en `brand/canales.md` no hay reel nativo** (ver «Los ángulos»).

Mirá además qué se publicó hace poco (las piezas de Instagram,
`python tools/content/records.py piezas listar --canal instagram`, y las carpetas de
`workspace/instagram/`) para no repetir un concepto.

## Los ángulos

Viven en `brand/canales.md`, «Ángulos», uno por línea:

```
- **<nombre del ángulo>** · palabra: <PALABRA> · idea: <N> · destino: <link del video> · validado | [hipótesis]
```

Se usan los validados y los que están en prueba (`[hipótesis]`). El nombre del ángulo es su
identificador: va en el campo `angulo` de la pieza y de `reel.json`.

- **Sin palabra, el ángulo no da reels.** La palabra es el pedido (paso 7 del método) y la fija la
  persona, después de revisar que no choque con otra ni con las de `brand/llamados.json`. Esta
  capacidad no la inventa.
- **La idea** (de `brand/perfil.md`) la da el ángulo. Si la línea no la dice, se propone y la persona
  la confirma.
- **El video de destino** (paso 11 del método): si la línea no lo dice, queda como pendiente. El reel
  se escribe y se planifica, pero no se publica.

Si la persona da un ángulo nuevo en el chat, se le ofrece sumarlo a `brand/canales.md` con ese
formato; se escribe solo con su sí.

## Con qué se arranca

`$ARGUMENTS` es una de estas cosas:

| Entrada | Qué se hace |
|---|---|
| **Un lote** | «los reels de la semana», «armá el lote». Es el modo lote (paso 3 del método, ver abajo) |
| **Un reel planificado** | La carpeta de un reel que dejó el lote (`workspace/instagram/<AAAA-MM-DD>-<slug>/`), o «el reel del martes». Se sigue desde el paso 3 de «Pasos de cada reel» con lo que ya trae su `reel.json` |
| **Las conversaciones de hoy** | «reels de las conversaciones de hoy». Salen 2 o 3 reels de las objeciones que aparecieron hoy (ver abajo) |
| **Un tema suelto** | Una idea, una frase, una pregunta. Es la semilla del concepto dentro de un ángulo. Si tiene menos de cinco palabras, se pide más contexto |
| **Un video de la semana o una transcripción** | «del video del jueves», la carpeta de un video (`workspace/videos/<AAAA-MM-DD>-<slug>/`), texto pegado o un archivo de `workspace/transcripts/`. Solo como fuente de un concepto dentro de un ángulo (ver abajo) |

Sin argumento, se pregunta qué se quiere.

**Todo reel está atado a un ángulo con palabra.** Si la entrada no le calza a ninguno, no es un reel
nativo: se dice, y lo que sirva se ofrece para el inventario como `cita`.

### La semana de YouTube

Un video de la semana es una fuente de conceptos, no de clips («Dos carriles» del método).

```bash
python tools/content/records.py piezas listar --canal youtube
```

- **Se toman** las piezas que no están `descartada`, con `fecha` a menos de siete días de hoy, para
  atrás o para adelante. De cada una salen el `titulo`, la `idea`, el `angulo` y la `carpeta`; si
  tiene `carpeta`, se leen su `brief.md` y su `video.md`, si existen.
- **El reel toma una idea del video**, dentro de un ángulo con palabra: el mismo ángulo si el video
  tiene uno, o el que elija la persona. Es un concepto nuevo para Instagram, con lo concreto en
  pantalla, no un pedazo del video. Si lo que se quiere es un momento del video tal cual, es un clip:
  `sacar-clips`.
- **Si la pieza es de servicio**, el reel no nombra al cliente ni muestra nada que lo identifique (ver
  «Nunca»).
- **Si no hay piezas de YouTube en esa ventana**, se dice y se sigue con otra entrada.

Con una transcripción larga vale lo mismo: un solo concepto, el más fuerte. Comprimir el video entero
da un reel sin filo.

### Las conversaciones de hoy

Una de las fuentes del paso 2 del método: 2 o 3 reels a partir de las objeciones reales que
aparecieron hoy.

1. **Las conversaciones del día**: los archivos de `workspace/conversaciones/` con la fecha de hoy
   adelante, o lo que la persona pegue en el chat. Si no hay ninguna, se dice y se ofrece partir de
   una cita del inventario (`python tools/content/records.py inventario listar --tipo cita --estado
   disponible --para instagram`). No se inventa una conversación.
2. **Sacar las citas con las cinco lentes** del paso 2 del método: la cita cruda, nunca un resumen.
3. **Darle un ángulo a cada cita**, entre los que tienen palabra. La que no le calza a ninguno no da
   reel: se ofrece para el inventario.
4. **Seguir los «Pasos de cada reel».** Los 2 o 3 se proponen juntos en el paso 2, como un lote chico,
   y cada uno sigue con sus tres ganchos. Si la semana ya tiene su lote completo, se dice: estos van
   por encima de la cadencia o reemplazan una pieza planificada, que pasa a `descartada`.

**Regla dura: nunca el nombre, la empresa ni un dato del cliente.** La objeción se cuenta como de
alguien con quien se habló, sin nada que lo identifique. La conversación no se copia al borrador.

## Modo lote (paso 3 del método)

Arma los reels de la semana: los propone y, con el sí de la persona, abre una carpeta por reel y
registra cada pieza `planificada`. Los guiones se escriben después, reel por reel.

### L1. La semana y la anterior

La semana es la que empieza el lunes que viene, o esta si hoy es lunes; si la persona nombra una
fecha, la de esa fecha. Se dice en el primer mensaje, sin preguntar.

Antes de proponer nada, las piezas de Instagram que importan (paso 1 del método):

```bash
python tools/content/records.py piezas listar --canal instagram
```

Importan las que están `para_leer` o `sin_decision`, las `planificada` o `producida` que no salieron
y las `leida` de las últimas dos semanas.

- **Para leer o sin decisión.** Se muestran y se pregunta si se cierran antes de seguir. La lectura
  (paso 12 del método) y la decisión son de la persona: las dicta en el chat y se guardan juntas en la
  pieza, `resultado` y `decision`, con `records.py piezas actualizar`. **Esta capacidad no las deduce
  ni las propone.** Si decide seguir sin cerrarlas, se sigue y quedan en la entrega.
- **Las decisiones** orientan el lote como dice el paso 1 del método: `repetir` le suma ejecuciones a
  su ángulo y la pieza va al paso 13; `variar` la trae de vuelta con una sola cosa cambiada; `cortar`
  la saca.
- **Piezas planificadas o producidas que no salieron.** Se pregunta qué pasa con cada una: entra en
  esta semana (se actualizan `fecha` y `fechaLectura` con `piezas actualizar`, y `fecha_prevista` en
  su `reel.json`; la carpeta y el id no cambian), pasa a `descartada`, o queda como está y no ocupa
  lugar.

### L2. Los ángulos y el reparto

Los ángulos validados y en prueba, con su palabra. **Cuántos reels y cuántos de cada ángulo salen de
la fila de Instagram de `brand/canales.md`**; si no lo dice, del «Disparador» del método. Las
decisiones de L1 lo ajustan dentro de ese total. Los clips van por encima y no cuentan.

### L3. La cosecha (paso 2 del método)

Citas crudas con las cinco lentes del paso 2, de las fuentes en el orden del método:

1. **Las conversaciones de la semana**, en `workspace/conversaciones/`:

   ```bash
   python - <<'PY'
   import re, sys, pathlib, datetime as d
   sys.stdout.reconfigure(encoding="utf-8")
   desde = (d.date.today() - d.timedelta(days=7)).isoformat()
   carpeta = pathlib.Path("workspace/conversaciones")
   for f in sorted(carpeta.glob("*"), reverse=True) if carpeta.is_dir() else []:
       m = re.match(r"(\d{4}-\d{2}-\d{2})", f.name)
       if m and m.group(1) >= desde and f.suffix in (".md", ".txt"):
           print(f.name)
   PY
   ```

   De cada una se leen los síntomas con su cita textual y lo que diga sobre cómo llegó la persona y
   por qué eligió a la persona del estudio (las respuestas a las tres preguntas del paso 2): son las
   lentes (d) y (e). Si la carpeta no existe o está vacía, se dice que esa fuente quedó afuera.
2. **Los mensajes directos.** Si la persona pega mensajes, se usan con la misma regla; si no, se dice
   que esa fuente quedó afuera.
3. **El inventario:** las citas `disponible` para Instagram:

   ```bash
   python tools/content/records.py inventario listar --tipo cita --estado disponible --para instagram
   ```

Cada cita queda con su lente (a a e), su fuente (el archivo de la conversación o el id del insumo) y
el ángulo al que le calza. Nunca con el nombre de una persona ni de una empresa: se reemplaza por un
descriptor entre corchetes.

Las citas que sirven y no se usan esta semana se ofrecen para el inventario como `cita`, con su idea
(paso 2 del método). Se cargan solo con el sí de la persona (ver «Escribir las piezas y el
inventario»).

### L4. La propuesta

Una línea por reel:

| # | Fecha | Ángulo (palabra) | Tipo | Formato | Concepto | Hipótesis |
|---|---|---|---|---|---|---|

- **El concepto** es la idea de este reel dentro del ángulo, con la cita que lo origina y lo concreto
  que se muestra. Pasa las pruebas del paso 4 del método.
- **Tipo y formato**, los de «Qué es un reel nativo» del método: `reputacion` o `conexion`, y
  `a-camara` o `documentado`.
- **Una sola variable dentro de cada ángulo** (paso 3 del método): entre dos reels del mismo ángulo
  cambia el concepto, el tipo o el formato, nunca dos a la vez. Se dice cuál cambia.
- **La hipótesis** es «si…, entonces…» con esa variable. La señal y el umbral salen de «Cómo medís»
  de `brand/canales.md`, o del paso 12 del método; son los mismos para todo el lote y se muestran una
  vez, debajo de la tabla.
- **Las fechas** van en los días de la fila de Instagram de `brand/canales.md`, en días distintos.

Debajo de la tabla: lo que falta (un ángulo sin video de destino, una fuente que quedó afuera) y las
citas que se ofrecen para el inventario. **Una sola pregunta:** «¿Los registro así?». Lo que la
persona corrija se corrige y se vuelve a mostrar. **Sin el sí no se escribe nada.**

### L5. Carpetas y registro

Con el sí:

1. **Una carpeta por reel**, `workspace/instagram/<fecha>-<slug>/`, con el molde de «Guardar el
   borrador»: la cabecera, el concepto y sus citas en `reel.md`, y `reel.json` con
   `pendientes: ["gancho", "guion", "pie"]`. Antes se mira que no exista:
   `ls -d workspace/instagram/<fecha>-* 2>/dev/null`.
2. **Las piezas**, todas en un solo lote, con el bloque de «Escribir las piezas y el inventario».
3. **Los insumos**: los del inventario que usa cada pieza pasan a `usado`, y se cargan las citas
   nuevas que la persona aprobó.

Si el registro falla, las carpetas ya quedaron: se corrige lo que dice el mensaje y se reintenta; si
no sale, se dice qué piezas faltan.

### L6. Lo que sigue

Los guiones, reel por reel, desde el paso 3 de «Pasos de cada reel»: en la misma sesión si la persona
quiere, o después, con la carpeta como entrada. Cada reel necesita que ella elija el gancho.

## Pasos de cada reel

### 1. Detectar la entrada

Clasificar contra la tabla de «Con qué se arranca» antes de preguntar nada. Un reel planificado por
el lote ya tiene ángulo, tipo, formato y concepto: salta al paso 3.

### 2. Ángulo, tipo, formato y concepto (paso 4 del método)

Todo junto, en un solo mensaje:

1. **El ángulo**, de los que tienen palabra, y con él la idea.
2. **El tipo** (`reputacion` o `conexion`) y **el formato** (`a-camara` o `documentado`), con una
   línea de por qué. Un reel de conexión se cuenta desde lo ya resuelto («Qué mostrás de tu vida»).
3. **El concepto**, en una o dos frases, con lo concreto que se muestra. Pasa las pruebas del paso 4
   del método; si no pasa, se cambia antes de seguir. Una idea por reel.
4. **A quién le habla**, desde `brand/avatar.md`, justificado en una línea.
5. **La fecha prevista de publicación** (`AAAA-MM-DD`).
6. **La hipótesis**, «si…, entonces…», con la señal y el umbral. La fase es `atraccion`. Una pieza
   sin hipótesis no se publica.

Esperar la respuesta antes de seguir.

### 3. Tres opciones de gancho (paso 5 del método)

Tres ganchos que cumplen el paso 5 del método, en el lenguaje del avatar y variando el patrón entre
los tres. **Su largo no se estima de cabeza:** se cuenta con la herramienta, al ritmo y con el tope de
`reels` en `config.json`.

```bash
python tools/content/duracion.py --gancho "<A>" --gancho "<B>" --gancho "<C>"
```

Imprime las palabras y los segundos de cada uno, y si pasa del tope. El que pasa se acorta, sin
perder lo que lo hace gancho, y se vuelve a contar. Se presentan así, y se espera:

```
GANCHO A: "…" (<palabras> palabras, <segundos> s)
Patrón: … . Busca: … .

GANCHO B: "…" (…)
GANCHO C: "…" (…)
```

Si la persona elige uno que pasa del tope, o lo cambia por uno que pasa, se le dice con su cuenta; si
lo quiere así, queda, y se dice al entregar.

**Los dos que no se eligen se guardan** en `ganchos_descartados` de `reel.json`: son las primeras
variaciones del paso 13 del método.

### 4. El guion, según el formato (paso 6 del método)

Con el gancho elegido. Cada bullet es una idea: concreto, con ejemplo, número o situación. Nunca
«hablar de los beneficios de X».

**A cámara.** El orden es el del paso 6 del método:

```
GANCHO: textual, el elegido.
EL PROBLEMA: la cita cruda o la situación.
EL LADO B: lo que la persona dice que la tendencia no dice.
LA PRUEBA EN PANTALLA: qué se ve y haciendo qué trabajo.
CIERRE (últimos 5 a 10 seg): el pedido explícito (paso 5 de acá).
```

**La duración se cuenta con la herramienta**, con el cuerpo tal como se va a decir (del problema al
cierre, sin el gancho) y los tres ganchos en orden:

```bash
python tools/content/duracion.py --gancho "<A>" --gancho "<B>" --gancho "<C>" --cuerpo-archivo <archivo con el cuerpo> --json
```

Devuelve el ritmo, el tope del gancho, el rango del reel, el cuerpo (palabras, segundos y si está en
viñetas) y, por gancho, los segundos del reel con ese gancho y si queda dentro del rango.

- **Se copia tal cual**: los números van al borrador y a `reel.json` (paso 6), sin recalcular ni
  redondear.
- **El reel con el gancho elegido** es el `reel_s` de su letra. Si pasa del máximo, se recorta el
  cuerpo y se vuelve a contar. Si queda debajo del mínimo con el cuerpo en viñetas, es un piso (lo
  dicho suele salir más largo): se dice, no se rellena.
- **El ritmo es el de `config.json`.** Si la persona midió el suyo (las palabras de un reel editado
  divididas por sus segundos), se cambia ahí, con su sí.

**Documentado.** No hay guion; se fija lo que va antes y después del trabajo real:

```
GANCHO: textual; se graba aparte o va en pantalla.
QUÉ SE GRABA: el trabajo (qué se arma o qué se decide) y lo concreto en pantalla. Una llamada, solo con permiso.
CIERRE: el pedido implícito (paso 5 de acá).
```

**El vocabulario de la persona**, el de `brand/voz.md` («Tu vocabulario»), usado con naturalidad.

**Prohibido**: lo de «Líneas rojas» de `brand/voz.md`; buzzwords (transformación digital, potenciar
sinergias, revolucionar, disruptivo, empoderar); adjetivos vacíos (increíble, espectacular,
brutal); ideas genéricas que no se aterrizan en cómo y en qué; tecnicismo sin traducir.

### 5. Pedido, textos en pantalla y pie (paso 7 del método)

**El pedido es la palabra del ángulo, una sola** (paso 7 del método). Lo que se promete es lo que
manda el mensaje directo: el video de destino del ángulo y una pregunta abierta (paso 11). En el a
cámara es explícito («Comentá <PALABRA> y te mando …», en los últimos segundos); en el documentado es
implícito: la palabra va en la placa final y en el pie.

**Textos en pantalla.** Son refuerzo visual, no subtítulos: no repiten textual lo que se dice.

```
TEXTO 1 (con el gancho, primeros 3 seg): máximo 6 palabras
TEXTO 2 (en el desarrollo): el dato o la frase que ancla, máximo 8 palabras
PLACA FINAL: COMENTÁ <PALABRA>
```

**El pie del post.** Es la descripción de la publicación. Son tres párrafos, en este orden:

```
GANCHO: una oración, de hasta 125 caracteres, con lo que dice el video. No repite sus primeras
palabras ni el gancho del reel: los complementa. Es lo que se lee antes del "ver más". No pide
comentar.

LLAMADO: la frase del pedido, con la palabra del ángulo, tal cual y con su punto:
"Comentá <PALABRA> y te mando …". Sin palabra, este párrafo no va y nada pide comentar.

IDEA: un párrafo corto, sin saltos de línea, que dice en concreto lo que dice el video. Hasta 12
caracteres por segundo de video, entre 150 y 500: un reel de 16 s, hasta 193; uno de 25 s, hasta 303;
uno de 42 s o más, hasta 500.
```

Solo lo que se dice en el video: ninguna frase que no se haya dicho, ni un dato, un nombre o una
promesa que no esté ahí. Sin el desglose de términos («término: …»), sin hashtags, sin emojis
decorativos, sin signos de exclamación y sin raya (—) dentro de una oración. Con el trato de
`brand/voz.md`.

### 6. Guardar el borrador

En `workspace/instagram/<AAAA-MM-DD>-<slug>/`, con la fecha prevista de publicación y el `<slug>` en
kebab, sin tildes, hasta cuatro palabras. Si el reel viene del lote, es su carpeta: se completa, no se
crea otra. La carpeta vive en `workspace/`, que no se versiona, porque puede tener citas de clientes.

`reel.md`, el reel completo. Las secciones que todavía no se escribieron quedan con su encabezado:

```markdown
# <el concepto en una línea>

| | |
|---|---|
| Pieza | `<piezaId>` |
| Ángulo | <nombre> · palabra <PALABRA> |
| Tipo · Formato | <reputacion · conexion> · <a-camara · documentado> |
| Publica | <AAAA-MM-DD> · lectura <AAAA-MM-DD> |
| Idea · Fase | <N> · atraccion |
| A quién le habla | … |

## Hipótesis

Si …, entonces ….

- **Señal:** …
- **Umbral:** …

## Concepto

<una o dos frases> · En pantalla: …

## Citas

- "<cita cruda, sin nombres>" · lente (<a-e>) · <fuente>

## Ganchos

Elegido: "…" (<palabras> palabras, <segundos> s)
Descartados (paso 13 del método): "…" · "…"

## Guion

<el guion>

Duración (tools/content/duracion.py): cuerpo de <palabras> palabras, <segundos> s<, en viñetas: es un piso>; con el gancho elegido (<letra>), <reel_s> s, <reel_rango>. Ritmo: <ritmo> palabras por segundo.

## Textos en pantalla

## Pie
```

`reel.json`, el estado del borrador:

```json
{
  "tipo": "reel",
  "titulo": "…",
  "estado": "borrador",
  "creado_en": "AAAA-MM-DDTHH:MM:SS-03:00",
  "piezaId": "ig-AAAA-MM-DD-slug",
  "angulo": "…",
  "palabra": "…",
  "reel_tipo": "reputacion | conexion",
  "formato": "a-camara | documentado",
  "concepto": "…",
  "avatar": "…",
  "idea": 1,
  "fase": "atraccion",
  "hipotesis": "si…, entonces…",
  "senal": "…",
  "umbral": "…",
  "duracion_estimada": {
    "gancho": "A",
    "reel_s": 0,
    "es_piso": false,
    "ritmo": 2.5,
    "consultado_en": "AAAA-MM-DDTHH:MM:SS-03:00"
  },
  "fecha_prevista": "AAAA-MM-DD",
  "gancho": "…",
  "ganchos_descartados": ["…", "…"],
  "insumos": [],
  "fuente": "lote <AAAA-MM-DD> | conversaciones <AAAA-MM-DD> | video <carpeta> | transcripción <archivo> | tema",
  "pendientes": []
}
```

- `tipo` es `"reel"`. El tipo del método va en `reel_tipo`.
- `palabra` es la del ángulo, tal cual está en `brand/canales.md`. Nunca una palabra propia del reel.
- `idea` es el número de la idea de `brand/perfil.md`. `insumos`, los ids de las citas del inventario
  que usa.
- `gancho` es `null` y `ganchos_descartados` es `[]` hasta el paso 3.
- `duracion_estimada` es la de la herramienta con el gancho elegido; va en `null` mientras no hay
  guion y en el documentado.
- `pendientes` lista lo que falta: lo que el lote dejó sin escribir (`gancho`, `guion`, `pie`) y lo
  que no se pudo cerrar, como el video de destino.
- `creado_en` sale de
  `python -c "import datetime as d; print(d.datetime.now().astimezone().isoformat(timespec='seconds'))"`.

### 7. Registrar la pieza

Si el reel viene del lote, ya tiene pieza: no se registra otra. Si cambió algo que la pieza guarda (el
título, la hipótesis, la fecha), se actualiza con `piezas actualizar`. Si no tiene pieza, se muestra
como va a quedar y se registra con el sí de la persona, con el bloque de abajo.

## Escribir las piezas y el inventario

**Nada se escribe sin el sí de la persona en esta sesión.** Las piezas y el inventario se escriben con
`tools/content/records.py` (formato en `docs/workspace.md`): valida el lote entero antes de escribir
y, si una fila falla, no guarda ninguna y dice cuál y qué campo.

### La pieza

| Campo | Qué va |
|---|---|
| `id` | `ig-<fecha>-<slug>`, con la fecha y el slug de la carpeta. Hasta 60 caracteres. Si ya existe, se elige otro slug |
| `fecha` | La fecha prevista, hasta que se publica (paso 10 del método) |
| `titulo` | El concepto en una línea |
| `canal` | `instagram` |
| `formato` | `nativo a-camara` o `nativo documentado` |
| `estado` | `planificada` |
| `idea` | La del ángulo |
| `fase` | `atraccion` |
| `angulo` | El nombre del ángulo. Sin ángulo no hay reel nativo |
| `hipotesis` | «si…, entonces…», con una sola variable |
| `senal`, `umbral` | De «Cómo medís» de `brand/canales.md`, o del paso 12 del método, como estén escritos ese día |
| `fechaLectura` | No se escribe: `records.py` la calcula con `reading_days.instagram` de `config.json` (3 días de partida) |
| `carpeta` | `workspace/instagram/<fecha>-<slug>` |
| `insumos` | Los ids de las citas del inventario que usa |
| `notas` | `Tipo: <reputacion o conexion>`, y lo pendiente, como el video de destino |

**Ningún nombre de cliente** va en `titulo`, `hipotesis` ni `notas`.

```bash
python tools/content/records.py piezas crear - <<'JSON'
[ las piezas aprobadas, como objetos JSON, sin fechaLectura ]
JSON
```

Imprime una línea por pieza registrada, con su fecha de lectura. Con el id, se escribe `piezaId` en el
`reel.json` de cada carpeta.

### Actualizar una pieza o marcar un insumo

`actualizar` combina con lo guardado: se pasan el `id` y solo los campos que cambian.

```bash
python tools/content/records.py piezas actualizar - <<'JSON'
[ { "id": "<id de la pieza>", "fecha": "<AAAA-MM-DD>", "fechaLectura": "<AAAA-MM-DD>" } ]
JSON
python tools/content/records.py inventario guardar - <<'JSON'
[ { "id": "<id del insumo>", "estado": "usado", "usadoEn": "<id de la pieza>" } ]
JSON
```

### Citas nuevas al inventario

Las que la persona aprobó, en un solo lote. Sin `id`, `records.py` les arma uno:

```bash
python tools/content/records.py inventario guardar - <<'JSON'
[ { "tipo": "cita", "texto": "<la cita cruda, sin nombres>", "idea": 3, "para": "instagram",
    "fuente": "<archivo de workspace/conversaciones/, o «mensaje directo AAAA-MM-DD»>", "notas": "Lente (b): límite" } ]
JSON
```

## Dónde se decide

| Situación | Qué se hace |
|---|---|
| No hay ángulo validado o en prueba, o el que hay no tiene palabra | Se dice y se frena: el ángulo y su palabra los da la persona en el chat, y se le ofrece sumarlos a `brand/canales.md`. No se inventa una palabra |
| El reparto de `brand/canales.md` no cierra con la cantidad de reels | Se dice y se pregunta qué reparto vale antes de proponer |
| La entrada no le calza a ningún ángulo | No es un reel nativo. Lo que sirva se ofrece para el inventario |
| El concepto no tiene algo concreto que mostrar | Se cambia el concepto: la tesis sola a cámara no se produce |
| El ángulo no tiene video de destino | Se escribe y se planifica igual, con el pendiente a la vista: sin video de destino el reel no se publica (paso 11 del método) |
| Se pide recortar un video en reels o sacarle clips | Es el otro carril: `sacar-clips` → `armar-clips` |
| Falta un número o un caso | Sale de `brand/`, de `workspace/conversaciones/` o de lo que dé la persona. Si no aparece, cambia el bullet. Nunca se inventa |
| El reel ya está grabado | No es acá: se edita con `editar-reel-low` o `editar-reel-mid` (paso 9 del método) |
| `records.py` sale con 1 | Se muestra el mensaje, se corrige y se reintenta. No quedó nada guardado |

## Antes de entregar

- [ ] Cada reel tiene un ángulo de `brand/canales.md` con su palabra, un solo avatar y una sola idea.
- [ ] Lo concreto está nombrado y en pantalla.
- [ ] Tipo y formato son los del método; en el lote, cambia una sola variable dentro de cada ángulo.
- [ ] El gancho cumple el paso 5 del método con su largo contado por `duracion.py`: no pasa del tope,
      o la persona lo quiso así y se dice. Los dos descartados están en `reel.json`.
- [ ] En el a cámara, la duración es la que devolvió la herramienta, sin cambiar un número, y entra en
      el rango del método (o se dice que es un piso).
- [ ] Los textos en pantalla no repiten textual lo que se dice, y la placa dice la palabra del ángulo.
- [ ] El pie tiene la forma del paso 5: su gancho, la frase de la palabra y una idea corta, sin
      desglose de términos y sin hashtags.
- [ ] Cada dato y cada cita tienen fuente en `brand/`, en `workspace/` o en lo que dio la persona.
- [ ] La voz de `brand/voz.md`, sin raya dentro de oraciones, sin buzzwords.
- [ ] Ningún nombre, empresa ni dato de un cliente, ni en el borrador ni en la pieza.
- [ ] `reel.md` y `reel.json` escritos en la carpeta; la pieza registrada y su id en `piezaId`.

Al entregar: la carpeta y la pieza de cada reel, lo pendiente, y lo que sigue según el método: grabar
en tanda (paso 8), editar con `editar-reel-low` o `editar-reel-mid`, que dejan el mp4 en la carpeta del reel (paso 9),
publicar desde la app (paso 10), conectar la respuesta automática de la palabra antes del reel
siguiente (paso 11), medir a los días de `reading_days.instagram` (paso 12) y, si pasa el umbral,
reprobarlo con una variación (paso 13).

## Nunca

- **Publicar.** El guion queda como borrador; graba y sube la persona.
- **Escribir una pieza o el inventario sin el sí de la persona**, ni `resultado` ni `decision` de una
  pieza.
- **Usar una palabra por pieza.** La palabra es la del ángulo (paso 7 del método).
- **Producir la tesis sola a cámara**, sin nada concreto en pantalla.
- **Cortar, montar o publicar un clip.** Es el carril de `sacar-clips` y `armar-clips`.
- **Escribir el guion palabra por palabra** más allá del gancho: se nota leído.
- **Estimar un largo de cabeza.** Se cuenta con `duracion.py`.
- **Inventar un dato, un caso, una cita o un número de un cliente.**
- **Nombrar a un cliente**, su empresa o un dato que lo identifique.
- **Meter dos ideas en un reel.** Si hay dos, son dos reels.
- **Prometer plata ni usar urgencia falsa.**
