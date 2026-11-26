---
name: planificar-semana-youtube
description: "Trigger: planificá la semana de YouTube, qué grabo esta semana, armá la semana de YouTube, qué videos hago esta semana, elegí los outliers de la semana, qué video de servicio grabo, /planificar-semana-youtube. Planifica los videos de la semana con la cadencia de brand/canales.md (por defecto, de cada tres, dos outliers y uno de servicio) y los pasos 1 a 3 de method/producir-video-youtube.md: repasa las lecturas pendientes, ofrece fichas de outlier del inventario, propone el video de servicio, registra las piezas planificadas en workspace/piezas.json y abre la carpeta de cada video con su brief. No produce el guion, no publica y no mide. NO usar para investigar outliers, que es investigar-yt-tema, ni para producir un video, que es el agent generar-yt-video."
license: MIT
metadata:
  author: australis-ai
  version: "1.0"
---

# Planificar la semana de YouTube

Planificás la semana del canal: los videos que dice `brand/canales.md`, repartidos entre las dos ramas
del método (outlier y servicio). Es el paso 3 de `method/producir-video-youtube.md` (de acá en
adelante, «el método»), con los pasos 1 y 2 que lo alimentan: leer la semana anterior, tomar las
fichas de outlier que dejó el research, buscar el video de servicio, registrar las piezas y abrir la
carpeta de cada video con su brief. La persona elige; esta capacidad propone y registra.

**La semana es la lista de piezas.** No hay archivo semanal: el estado de cada video vive en su pieza
(`workspace/piezas.json`) y su material, en su carpeta de `workspace/videos/`. El formato de los dos
está en `docs/workspace.md`, y se leen y se escriben con `tools/content/records.py`.

## Antes de empezar

Leé:

- `method/producir-video-youtube.md`: «Las dos ramas» (los formatos de servicio y el consentimiento)
  y los pasos 1, 2, 3 y 13. La vara de outlier es la del paso 2, con los números de `outliers` en
  `config.json`.
- `brand/canales.md`: la fila de YouTube (cuántos videos, qué días y cuántos de cada rama), «El
  pedido de cada canal», «Ángulos» y «Cómo medís» (la señal y el umbral de cada rama).
- `brand/perfil.md`, «Lo que repetís siempre»: las ideas, con su número. Es el campo `idea` de cada
  pieza.
- `brand/avatar.md`, «Por qué todavía no te compra» y «Lo que ya probó»: sus líneas son los huecos
  que llena el video de servicio.
- `brand/casos.md`: los casos de clientes, con su permiso.
- `brand/reglas.md`: las reglas `[youtube]` y `[todo]`. Si una choca con esta capacidad, gana la
  regla.

**El estado de cada archivo** (`status` en el encabezado):

- **`brand/canales.md` sin la fila de YouTube, o en `template`:** se usa el punto de partida del
  método (tres videos por semana, dos outliers y uno de servicio), se dice en una línea y se ofrece
  completarlo con `/arranque` (área 6). Los días se preguntan, una vez.
- **«Cómo medís» sin umbrales:** la señal y el umbral salen de la tabla del paso 13 del método, como
  estén escritos ese día, nunca de memoria ni de esta capacidad.
- **`brand/perfil.md` sin ideas:** las piezas se registran sin `idea`, y se dice que falta.
- **`brand/casos.md` en `template`:** no hay casos cargados; el servicio sale de lo que la persona
  construyó (formato `sistema`) o de las conversaciones.

## Con qué se arranca

- **La semana.** Por defecto, la que se planifica el lunes: si hoy es lunes, esta; si no, la que
  empieza el lunes que viene. Si la persona nombra una fecha, es la semana de esa fecha. Se dice en el
  primer mensaje, sin preguntar.
- **Lo que la persona traiga**: una ficha que quiere sí o sí, un caso que tiene en la cabeza, un día
  que no puede grabar. Manda sobre la propuesta.

## Dónde se decide

| Situación | Qué se hace |
|---|---|
| Hay piezas de YouTube `para_leer` o `sin_decision` | Se muestran y se pregunta si se cierran antes de seguir. La lectura la dicta la persona por chat (el resultado y la decisión; los números, de YouTube Studio o de `analizar-yt-video`), y se guardan en la pieza. Si decide seguir sin cerrarlas, se sigue y quedan en la entrega |
| No hay ninguna lectura anterior | Se dice («no hay lecturas: es la primera semana con piezas») y se sigue |
| Una lectura reciente dijo `repetir`, `variar` o `cortar` | Orienta la semana (paso 1 del método): `repetir` reserva un lugar para el mismo patrón (outlier) o para otro ángulo del mismo caso (servicio); `variar` lo trae con una sola variable cambiada; `cortar` lo saca de la oferta |
| Una pieza `planificada` o `producida` de una semana anterior no salió | Se pregunta qué pasa con ella: entra en esta semana (ocupa un lugar de su rama; se actualizan `fecha` y `fechaLectura`, se renombra su carpeta con la fecha nueva y se actualiza `carpeta`), pasa a `descartada`, o queda como está y no ocupa lugar |
| La semana ya tiene piezas de YouTube con slot | No se duplican. Se completa lo que falta. Si la persona quiere reemplazar una, la vieja pasa a `descartada` y su carpeta no se toca |
| El inventario no tiene ninguna ficha de outlier ofrecible | Se para y se dice que primero va `investigar-yt-tema` (paso 2 del método) |
| Hay menos fichas que lugares de outlier | Se muestran y se pregunta si se corre `investigar-yt-tema` primero o se planifica con las que hay y el otro lugar queda vacío |
| Un outlier sin `referencia` | No se ofrece: sin `referencia` no es una ficha del paso 2. Se cuenta en la entrega |
| Un outlier con múltiplo por debajo del piso (`referencia.senal` menor que `outliers.multiple_min`) | No entra entre las ofrecidas: no pasa la vara. Si vino de Radar (`Radar` en `notas`), se nombra aparte, porque lo guardó la persona, y entra solo si ella lo elige. Los demás se cuentan en la entrega |
| Una referencia de hace semanas o meses | No hay tope de días: la edad va al lado de cada ficha y se dice si la tendencia ya pasó. La edad es aproximada cuando la ficha lo dice |
| Ninguna de las ofrecidas le sirve, o todas tienen 1 de grabable | Se muestran las siguientes, si hay |
| Todavía no hay ninguna pieza de servicio, publicada ni planificada | Si hay casos en `brand/casos.md`, el que más cubre un hueco. Si no, el formato `sistema`: lo que la persona construyó, sin depender del permiso de un cliente |
| La última lectura de servicio dijo `repetir` | El primer candidato es otro ángulo del mismo caso (paso 13 del método), que cubre otra objeción |
| La fuente del servicio es un caso de cliente | **Siempre se pregunta antes de usarlo, aunque vaya anónimo** (paso 2 del método) |
| El formato pide nombre o cámara (`entrevista`, `sesion`, o un `caso` con nombre) | Solo con la línea `Contenido: con nombre desde …` en el caso, y dentro de su alcance. Sin la línea va anónimo. Una sesión en cámara sin permiso firmado no se graba (paso 9 del método): se puede planificar, con el permiso en «qué hace falta» |
| Un día de publicación de la semana ya pasó | No se planifica. Se dice y se ofrece correr ese video a otro de los días |
| La carpeta del video ya existe | No se pisa: se elige otro slug |
| `records.py` sale con 1 | Se muestra el mensaje (qué pieza y qué campo), se corrige y se reintenta. El lote se valida entero antes de escribir, así que no quedó nada guardado |

## Pasos

### 1. Fijá la semana

De la fila de YouTube de `brand/canales.md` salen los días de publicación y cuántos videos de cada
rama. Si no dice qué rama sale qué día, se propone uno y la persona lo cambia: los outliers primero
y el servicio después, para que haya tiempo de preparar el caso. Si dice qué día se graba, va con
`--graba`. Un `+` al final del día lo pasa a la semana siguiente (un video que se graba esta semana y
sale el martes que viene).

```bash
python tools/content/semana.py --publica outlier:jueves,outlier:domingo,servicio:martes+ --graba outlier:martes,servicio:jueves
```

Ese es el ejemplo de tres videos; los días y las ramas son los de la persona. Sin `--fecha`, toma el
lunes que viene, o hoy si es lunes; si la persona nombró una fecha, va como `--fecha AAAA-MM-DD`.
Imprime el día y la fecha de cada publicación y de cada grabación, y marca los días que ya pasaron.

### 2. Leé la semana anterior (paso 1 del método)

```bash
python tools/content/records.py piezas listar --canal youtube
```

Imprime cada pieza con su fecha, su rama, su estado, su lectura y su decisión. Importan para esta
semana: las que están `para_leer` o `sin_decision`, las `planificada` o `producida` que todavía no
salieron, y las `leida` en los últimos 14 días (el servicio se lee más tarde: no el de la semana
pasada, sino el de hace dos).

- **Para leer o sin decisión.** Se muestran y se hace una sola pregunta: «¿Las cerramos antes de
  seguir?». Cerrar una es el paso 13 del método: la persona dicta el resultado (los números de
  YouTube Studio, o las conversaciones atribuidas del servicio) y la decisión, y se guardan juntos:

  ```bash
  python tools/content/records.py piezas actualizar - <<'JSON'
  { "id": "<id>", "resultado": "<lo que dictó, tal cual>", "decision": "repetir | variar | cortar" }
  JSON
  ```

  **Esta capacidad no deduce ni propone `resultado` ni `decision`: guarda lo que la persona dicta.**
  Cuando están guardados, se vuelve a listar. Si decide seguir sin cerrarlas, se sigue y quedan en la
  entrega.
- **Las decisiones** se muestran en una tabla corta (pieza, rama, decisión, qué implica esta semana)
  y orientan la elección de los outliers y del servicio, como dice «Dónde se decide».
- **Sin lecturas anteriores**, se dice y se sigue.
- **Piezas viejas sin salir, o piezas ya planificadas para esta semana:** «Dónde se decide». Un
  cambio de estado o de fecha se guarda con `piezas actualizar`, solo con los campos que cambian.

### 3. Elegí los outliers (paso 2 del método, rama outlier)

```bash
python - <<'PY'
import sys, datetime as d
sys.path.insert(0, "tools"); sys.path.insert(0, "tools/content")
sys.stdout.reconfigure(encoding="utf-8")
import records, studio_config
piso = float((studio_config.config().get("outliers") or {}).get("multiple_min", 3))
hoy = d.date.today()
libres = [i for i in records.load(records.INVENTORY_FILE, "insumos")
          if i.get("tipo") == "outlier" and i.get("estado") == "disponible" and not i.get("usadoEn")
          and i.get("para") in ("youtube", "ambos")]
sin_ref = [i for i in libres if not i.get("referencia")]
con_ref = [i for i in libres if i.get("referencia")]
de_radar = lambda i: "radar" in (i.get("notas") or "").lower()
fichas = [i for i in con_ref if (i["referencia"].get("senal") or 0) >= piso]
debajo = [i for i in con_ref if (i["referencia"].get("senal") or 0) < piso]
radar_debajo = [i for i in debajo if de_radar(i)]
# Primero en inglés, después por múltiplo, después la más nueva (paso 2 del método).
for lista in (fichas, radar_debajo):
    lista.sort(key=lambda i: i["referencia"].get("publicado") or "", reverse=True)
    lista.sort(key=lambda i: i["referencia"].get("senal") or 0, reverse=True)
    lista.sort(key=lambda i: i["referencia"].get("idioma") != "en")
print(f"ofrecibles {len(fichas)} | sin referencia {len(sin_ref)} | por debajo de {piso:g}x {len(debajo)}, de Radar {len(radar_debajo)}")
def mostrar(n, i):
    r = i["referencia"]
    edad = (hoy - d.date.fromisoformat(r["publicado"])).days if r.get("publicado") else "?"
    print(f"\n{n}. [{i['id']}] {r.get('titulo')}" + ("  · Radar" if de_radar(i) else ""))
    print(f"   {r.get('canal')} ({r.get('idioma')}), hace {edad} días | {r.get('views')} views, mediana {r.get('mediana')}, múltiplo {r.get('senal')}x | rinde: {r.get('sobreRinde')}")
    print(f"   idea {i.get('idea', '-')} | lado B: {r.get('ladoB')}")
    print(f"   {r.get('url')}")
    print(f"   ficha: {i.get('texto')}" + (f"\n   notas: {i['notas']}" if i.get("notas") else ""))
for n, i in enumerate(fichas, 1):
    mostrar(n, i)
if radar_debajo:
    print(f"\nDe Radar, por debajo de {piso:g}x:")
    for n, i in enumerate(radar_debajo, 1):
        mostrar(f"R{n}", i)
PY
```

Se ofrecen las primeras: dos por cada lugar de outlier de la semana (cuatro, con dos lugares). Si una
lectura dijo `repetir` un patrón, entre las ofrecidas va la del mismo patrón (la misma idea, o el
mismo molde de título si lo que rindió fue el packaging), marcada como tal, y lo que se cortó no se
ofrece. Para cada una, en pocas líneas: la referencia (título, canal, idioma, hace cuántos días),
views, mediana y múltiplo, qué le rinde de más, el lado B con su idea, y qué hace falta para
grabarla. Las que vinieron de Radar se marcan: las guardó la persona. Las de Radar por debajo del
piso no van entre las ofrecidas: se nombran después, una línea cada una.

El título traducido, lo que hace falta para grabarla y la nota anti-copia están en `texto`. Si no
están ahí, se buscan en `workspace/research/<lunes>-outliers.md`, por el videoId. Lo que no esté en
ninguno de los dos se muestra como «la ficha no lo dice».

**Una sola pregunta**, con la escala de grabable: «¿Qué tan grabable es cada una, de 1 a 3? Van las
de más puntaje, salvo que me digas otras.»

| Grabable | Qué quiere decir |
|---|---|
| 3 | Se graba el día de grabación con lo que ya hay |
| 2 | Falta algo chico: una demo que preparar, un dato que buscar |
| 1 | Falta algo grande, o el lado B todavía no está claro |

Con la respuesta, van las de más puntaje; si empatan, gana la que está primero en la lista. La más
grabable sale primero.

### 4. Proponé el video de servicio (paso 2 del método, rama servicio)

Si la cadencia de la semana no tiene servicio, este paso se saltea. Las fuentes, en este orden.

**Lo que dijo la lectura.** Si el último servicio leído dijo `repetir`, el primer candidato es otro
ángulo del mismo caso; `variar`, el mismo con una sola variable cambiada; `cortar`, ese formato o esa
objeción no se proponen.

**Los casos de `brand/casos.md`**, con su creencia falsa, lo que le costaba, la prueba, su línea
`Contenido:` y en qué piezas ya se usó. Un caso ya usado puede volver desde otra creencia. Un caso
sin el costo por mes se puede planificar, pero la pregunta va en la entrega como pendiente antes de
grabar.

**Los huecos de la lista de entrada.** Las piezas de servicio, con lo que cubre cada una:

```bash
python - <<'PY'
import sys
sys.path.insert(0, "tools/content")
sys.stdout.reconfigure(encoding="utf-8")
import records
for p in records.load(records.PIECES_FILE, "piezas"):
    if p.get("slot") == "servicio" and p.get("estado") != "descartada":
        s = p.get("servicio") or {}
        print(p["id"], p["estado"], s.get("formato", "-"), f"caso {s.get('caso', '-')}", "|", s.get("cubre", "sin cubre"))
PY
```

Las `publicada` están en la lista; las `planificada` y `producida`, en camino. Un hueco es una línea
de «Por qué todavía no te compra» o de «Lo que ya probó» de `brand/avatar.md` que ninguna cubre, en
el orden del avatar. «El momento de quiebre» y «Lo que le cuesta no hacer nada» no son huecos: dan la
escena y el número del video de venta (paso 6 del método). La lista puede tener videos subidos a mano
que no son piezas: al mostrar los huecos se le pide a la persona que los nombre, y lo que cubren sale
de los huecos.

**Las conversaciones de los últimos 60 días**, en `workspace/conversaciones/`:

```bash
python - <<'PY'
import re, sys, pathlib, datetime as d
sys.stdout.reconfigure(encoding="utf-8")
desde = (d.date.today() - d.timedelta(days=60)).isoformat()
carpeta = pathlib.Path("workspace/conversaciones")
for f in sorted(carpeta.glob("*"), reverse=True) if carpeta.is_dir() else []:
    m = re.match(r"(\d{4}-\d{2}-\d{2})", f.name)
    if m and m.group(1) >= desde and f.suffix in (".md", ".txt"):
        print(f.name)
PY
```

De cada una se leen los síntomas con su cita textual, lo que ya probó la persona y lo que le cuesta,
y se cruzan con los huecos. Se usa la cita cruda, nunca un resumen. Si la carpeta no existe o está
vacía, se dice: es donde la persona deja sus notas de conversaciones (`docs/workspace.md`).

**Lo construido por la persona**, que se puede mostrar corriendo (el formato `sistema`): se le
pregunta, si no está en `brand/casos.md`.

**La propuesta**: un video recomendado y hasta dos alternativas. Cada uno con su formato (`caso`,
`sistema`, `entrevista` o `sesion`), la objeción que cubre, la fuente (el caso, la conversación con la
cita textual, o lo construido), la idea, y si va `anonimizado` o `con_consentimiento`. **Una sola
pregunta.** Si el recomendado es de un cliente, la pregunta es el permiso: «¿Usamos el caso <N>? Va
anónimo: sin nombre, sin empresa, con el rubro y las cifras cambiados.» Si no, «¿Va este?».

### 5. Armá las piezas y pedí aprobación (paso 3 del método)

Cada pieza lleva:

| Campo | Qué va |
|---|---|
| `id` | `yt-<fecha>-<slot>`; si ya existe, en cualquier estado, `-2`, `-3`… Minúsculas, números y guiones, hasta 60 caracteres |
| `fecha` | El día de publicación que dio «Fijá la semana»: la fecha prevista hasta que se publique |
| `titulo` | Provisorio: lo cierra el paso 5 del método. Outlier: el título traducido de la ficha; si no lo trae, el de la referencia tal cual. Servicio: una línea de trabajo con la objeción que responde, sin el cliente ni la palabra «caso» |
| `canal`, `formato` | `youtube` y `video largo` |
| `slot` | `outlier` o `servicio` |
| `estado` | `planificada` |
| `idea` | El número de la idea de `brand/perfil.md`. El outlier, el de su lado B; el servicio, el que se propone |
| `fase` | Outlier, `atraccion`; servicio, `conversion` |
| `angulo` | Si la pieza explota o prueba un ángulo de `brand/canales.md`, su nombre. Si no, se omite: no se inventa un ángulo |
| `hipotesis` | Una frase «si…, entonces…» con una sola variable. Outlier: si el packaging de la referencia, con el lado B de su idea, …, entonces … Servicio: si lo construido, respondiendo a la objeción, …, entonces … |
| `senal` | Qué se mira, según la rama: de «Cómo medís» de `brand/canales.md`, o de la fila «Qué se mira» del paso 13 del método |
| `umbral` | Desde cuánto se repite, según la rama: de «Cómo medís», o de la fila «Repetir» del paso 13 del método, como esté escrita ese día |
| `fechaLectura` | No se escribe: `records.py` la calcula con `reading_days` de `config.json` (de partida, 7 días el outlier y 14 el servicio) |
| `carpeta` | `workspace/videos/<fecha>-<slug>`: el slug en minúsculas, sin tildes, de 3 a 6 palabras con guiones. Antes se mira que no exista: `ls -d workspace/videos/<fecha>-* 2>/dev/null` |
| `insumos` | Los ids del inventario que usa: la ficha del outlier, o la cita del servicio si salió del inventario |
| `servicio` | Solo en el servicio: `formato`, `cubre` (la línea del avatar, empezando por su apartado, por ejemplo «Por qué todavía no te compra · …»), `caso` (el número de `brand/casos.md`, si sale de uno) y `nombre` (`anonimizado` por defecto) |
| `notas` | «Grabable N de 3», lo que hace falta para grabarlo y que el título es provisorio |

**Ningún nombre de cliente** en ningún campo. Si hace falta un rubro, se cambia (paso 7 del método).

Se muestran las piezas en una tabla (pieza, publica, se graba, título provisorio, idea, fase, ángulo,
hipótesis, señal, umbral, carpeta, insumos) y se hace una sola pregunta: «¿Las registro así?». Lo que
la persona corrija, se corrige y se vuelve a mostrar.

### 6. Registrá las piezas y marcá los insumos

Las piezas, en un solo lote. `crear` frena si un id ya existe o si un día ya tiene una pieza de
YouTube con rama, valida la hipótesis, la señal y el umbral, y calcula la fecha de lectura:

```bash
python tools/content/records.py piezas crear - <<'JSON'
[ las piezas aprobadas, como objetos JSON, sin fechaLectura ]
JSON
```

Imprime una línea por pieza registrada, con su fecha de lectura. Después, cada insumo de `insumos`
pasa a `usado`, con `usadoEn` igual al id de la pieza:

```bash
python tools/content/records.py inventario guardar - <<'JSON'
[ { "id": "<id del insumo>", "estado": "usado", "usadoEn": "<id de la pieza>" } ]
JSON
```

Si esto falla, las piezas ya quedaron registradas: se reintenta, y si no sale se dice en la entrega
qué insumos quedaron sin marcar.

### 7. Abrí la carpeta de cada video

Para cada pieza, `<carpeta>/` con dos archivos. `brief.md` sigue el molde de «El brief», y
`video.json` es el estado del video:

```json
{
  "tipo": "video",
  "titulo": "<el título provisorio de la pieza>",
  "estado": "borrador",
  "creado_en": "<ISO con zona>",
  "piezaId": "<id de la pieza>",
  "slot": "outlier|servicio"
}
```

`creado_en` sale de
`python -c "import datetime as d; print(d.datetime.now().astimezone().isoformat(timespec='seconds'))"`.
La carpeta vive en `workspace/`, que no se versiona: un video de servicio puede llevar referencias
internas de un cliente.

## El brief

`brief.md` es el punto de partida del video. Lo leen `generar-yt-video` y la persona antes de grabar.
Lo que no se sabe, se dice; no se rellena.

```markdown
# <título provisorio>

| | |
|---|---|
| Pieza | `<id>` |
| Slot | Outlier · Servicio (<formato>) |
| Publica | <día> <AAAA-MM-DD> |
| Se graba | <día> <AAAA-MM-DD> (sugerido) |
| Lectura | <AAAA-MM-DD> |
| Idea | <N> · <la idea> |
| Fase | atraccion · conversion |
| Ángulo | <nombre> o ninguno |
| Grabable | <N> de 3 |

## Hipótesis

Si …, entonces ….

- **Señal:** …
- **Umbral:** …

## La referencia                          (outlier)

- [<título original>](<url>) · <canal> · <idioma> · publicado <AAAA-MM-DD>, hace <N> días
- <views> views · mediana del canal <N> · múltiplo <N>x su canal · le rinde de más: <tema|packaging|ambos>
- Título traducido: … (o «se traduce en el paso 5 del método»)
- Miniatura de referencia: <url>
- Transcripción: <ruta> (solo sirve para el anti-copia del paso 7 del método)
- Ficha: `<id del insumo>`

## El lado B                              (outlier)

## Nota anti-copia                         (outlier)

## El video de servicio                    (servicio)

- Formato: … · Cubre: … · …
- Por qué este hueco: …
- Fuente: el caso <N> de `brand/casos.md`, la conversación `<archivo>` con la cita textual, o lo construido que se muestra corriendo
- Contenido: <la línea Contenido: del caso, o «sin línea: va anónimo»> · Nombre: <anonimizado|con_consentimiento>
- Para el chequeo de anonimato (paso 7 del método): la lista de lo prohibido la da la persona en `generar-yt-video`.
- Mientras el método de la persona no tenga nombre, no se nombra.

## Qué hace falta para grabarlo

## Notas de la persona

## Lo que sigue

`generar-yt-video` con la pieza `<id>` (pasos 4 a 8 del método).
```

Las secciones marcadas (outlier) o (servicio) van solo en su rama, sin la marca. Los datos de la
referencia salen tal cual de la ficha; no se redondean ni se completan.

## Reglas duras

- **No se inventa nada.** Ni una ficha, ni una señal, ni una cita, ni un caso, ni una cifra, ni lo
  que hace falta para grabar. Lo que no está en `workspace/`, en `brand/`, en `method/` o en lo que
  dijo la persona, no está.
- **Nada se publica.** Ni se sube, ni se programa, ni se escribe en YouTube.
- **Un caso de cliente no se usa sin preguntarle a la persona**, aunque vaya anónimo. Nunca un nombre
  sin la línea `Contenido: con nombre` en el caso.
- **La lectura es de la persona.** Esta capacidad no deduce `resultado` ni `decision`: guarda lo que
  ella dicta.
- **Una pieza sin hipótesis, señal y umbral no se registra.**
- **No hay archivo semanal.** La semana es la lista de piezas.

## Antes de entregar

Con los ids de las piezas nuevas:

```bash
python - <id> <id> <id> <<'PY'
import json, re, sys, pathlib, datetime as d
sys.path.insert(0, "tools/content")
import records
piezas = {p["id"]: p for p in records.load(records.PIECES_FILE, "piezas")}
insumos = {i["id"]: i for i in records.load(records.INVENTORY_FILE, "insumos")}
for i in sys.argv[1:]:
    p = piezas[i]
    assert re.fullmatch(r"yt-\d{4}-\d{2}-\d{2}-(outlier|servicio)(-\d+)?", i), i
    assert p["canal"] == "youtube" and p["estado"] == "planificada" and p["slot"] in i, i
    assert p.get("fechaLectura"), (i, "sin fecha de lectura")
    assert re.match(r"(?is)\s*si\b.*\bentonces\b", p["hipotesis"]), (i, "la hipótesis no es si…, entonces…")
    assert (p["slot"] == "servicio") == bool(p.get("servicio")), i
    c = pathlib.Path(p["carpeta"])
    assert c.name.startswith(p["fecha"] + "-") and (c / "brief.md").is_file(), i
    v = json.load(open(c / "video.json", encoding="utf-8"))
    assert v["tipo"] == "video" and v["estado"] == "borrador" and v["piezaId"] == i and v["slot"] == p["slot"], i
    for x in p.get("insumos", []):
        assert insumos[x]["estado"] == "usado" and insumos[x]["usadoEn"] == i, (i, x)
print("ok")
PY
```

Después, una pasada con una sola lente: cada número, cita y caso de las piezas y de los briefs se
puede apuntar a una fuente (la ficha, el caso, la conversación o la persona), y ninguno nombra a un
cliente. Lo que no, se borra o se marca.

## Cómo se entrega

Primero, la frase del paso 3 del método y los videos:

**Esta semana grabás estos**

1. **<Día> <fecha> · Outlier.** <título provisorio>. Se graba el <día>. Para grabarlo: <lo que hace
   falta, o «nada: está para grabar»>. Lectura: <fecha>.
2. **<Día> <fecha> · Outlier.** …
3. **<Día> <fecha> · Servicio (<formato>).** …

Con la pieza y la carpeta de cada uno. Después, a la vista:

- las lecturas que quedaron sin cerrar y las piezas viejas sin resolver;
- los permisos que faltan (una sesión o una entrevista sin la línea `Contenido:` en el caso), que la
  persona registra en `brand/casos.md`;
- cuántas fichas no se ofrecieron (sin `referencia`, o por debajo del piso) y si conviene correr
  `investigar-yt-tema`;
- los insumos que quedaron sin marcar, si los hubo;
- lo que faltaba en `brand/`;
- el paso siguiente: `generar-yt-video` con cada pieza (`claude --agent generar-yt-video "<id>"`),
  que la pasa a `producida`.

## Qué no hace

- **No investiga outliers.** Las fichas las carga `investigar-yt-tema` (paso 2 del método).
- **No produce el video.** Ángulo, packaging, guion y chequeos son de `generar-yt-video` (pasos 4 a
  8 del método).
- **No mide ni decide.** La lectura es de la persona, que la dicta en el chat (paso 13 del método).
- **No publica** ni prepara la publicación (paso 11 del método).
- **No escribe en `brand/`.** Un permiso nuevo o algo que valga guardar se le ofrece a la persona.
- **No escribe un archivo semanal.**
