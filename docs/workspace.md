# Lo que vive en `workspace/`

`workspace/` es donde aterriza lo que produce el estudio. No se versiona (`.gitignore`): puede tener
citas de clientes, borradores sin aprobar y videos que pesan gigas. Esta nota define, una sola vez,
la forma de cada archivo que leen y escriben las capacidades. Si una capacidad necesita un campo
nuevo, se suma acá primero.

El panel local (`panel/`) muestra los clips de `clips/`, guarda lo que la persona decide de cada uno
(el veredicto y el estado de cada red en GoHighLevel) en `panel.db` y sus corridas en `.panel/`. Las
piezas y el inventario no pasan por el panel: son estos archivos, y se leen y escriben con
`tools/content/records.py`.

## El mapa

```
workspace/
├── piezas.json                las piezas de contenido: YouTube e Instagram, de planificada a leída
├── inventario.json            los insumos: fichas de outlier y citas
├── conversaciones/            notas y transcripciones de conversaciones con clientes o prospectos
├── research/
│   ├── <lunes>-outliers/      una corrida de investigar-yt-tema: búsquedas, resultados, informe, lote
│   ├── <lunes>-outliers.md    el registro legible de las fichas de esa semana
│   ├── <fecha>-observaciones.md   lo que dejó capturar-observaciones
│   └── <fecha>-analisis-canal.md  el informe de analizar-yt-video, si se pidió guardarlo
├── transcripts/               transcripciones: de las referencias (<fecha>-ref-<videoId>.txt) y de videos
├── videos/<fecha>-<slug>/     un video de YouTube: brief.md, video.md, video.json, publicacion.md…
├── instagram/<fecha>-<slug>/  un reel nativo: reel.md, reel.json y su render
├── emails/<fecha>-<slug>/     un email: email.md, email.json, email.html
├── linkedin/<fecha>-<slug>/   un post: post.md, post.json
├── guias/<fecha>-<slug>/      una guía: guia.md, guia.json
├── imagenes/<fecha>-<slug>/   una imagen generada: <preset>-<slug>.png, imagen.json
├── carruseles/<fecha>-<slug>/ un carrusel de Instagram: carrusel.html, 01.png a 09.png, carrusel.json
├── clips/, editar/            los clips y las ediciones (sacar-clips, armar-clips, editar-*)
├── recordings/, edited/       las grabaciones y los videos terminados, si config.json no apunta a otro lado
├── <carpeta de una pieza>/feedback.jsonl   lo que la persona dijo de esa pieza («El feedback de cada pieza»)
├── panel.db                   la base del panel (SQLite): veredictos de los clips con su nota y su
│                              historial, y publicaciones por red
├── .panel/                    las corridas del panel en curso y su bitácora (bitacora.jsonl); el
│                              servidor que levanta tools/setup/panel.py (server.pid, server.port, server.log)
├── .github/                   el login de GitHub en curso de tools/setup/github.py (login.log, login.pid)
├── sources/                   las fuentes de la persona que no se versionan (datos de terceros, PDF pesados)
├── arranque/borrador/         los borradores de brand/ que esperan el sí de la persona
└── arranque.md                el estado del arranque: fases, fuentes leídas, borradores, dónde retomar
```

`<fecha>` es `AAAA-MM-DD`; `<lunes>`, la fecha del lunes de la semana que se planifica. `<slug>` va en
minúsculas, sin tildes, con guiones y de dos a seis palabras.

## `piezas.json`

Una pieza es una publicación con su hipótesis, desde que se planifica hasta que se lee. Es el
registro de la semana: no hay archivo semanal.

```json
{
  "version": 1,
  "piezas": [
    {
      "id": "yt-2026-12-03-outlier",
      "canal": "youtube",
      "formato": "video largo",
      "slot": "outlier",
      "estado": "planificada",
      "fecha": "2026-12-03",
      "fechaLectura": "2026-12-10",
      "titulo": "El título provisorio",
      "idea": 2,
      "fase": "atraccion",
      "angulo": null,
      "hipotesis": "Si …, entonces ….",
      "senal": "…",
      "umbral": "…",
      "carpeta": "workspace/videos/2026-12-03-slug",
      "insumos": ["outlier-AbC123xyz_-"],
      "servicio": null,
      "notas": "Grabable 3 de 3 · …",
      "videoId": null,
      "url": null,
      "utm": null,
      "resultado": null,
      "decision": null,
      "creado": "2026-11-30T10:00:00-03:00",
      "actualizado": "2026-11-30T10:00:00-03:00"
    }
  ]
}
```

| Campo | Qué es |
|---|---|
| `id` | `yt-<fecha>-<slot>` en YouTube, `ig-<fecha>-<slug>` en Instagram. Minúsculas, números y guiones, hasta 60 caracteres. Si existe, se usa el sufijo siguiente (`-2`, `-3`) |
| `canal` | `youtube` o `instagram` |
| `formato` | `video largo` en YouTube; `nativo a-camara` o `nativo documentado` en un reel |
| `slot` | Solo YouTube: `outlier` o `servicio` (`method/producir-video-youtube.md`, "Las dos ramas") |
| `estado` | `planificada`, `producida`, `publicada` o `descartada` |
| `fecha` | La de publicación: la prevista hasta que se publica, y después la real |
| `fechaLectura` | Cuándo se lee. Si no viene, `records.py` la calcula con `reading_days` de `config.json` (por defecto: outlier 7 días, servicio 14, reel 3) |
| `titulo` | Provisorio hasta el packaging; después, el cerrado; publicada, el que quedó en la plataforma |
| `idea` | El número de la idea de `brand/perfil.md`, «Lo que repetís siempre», desde la que se cuenta la pieza |
| `fase` | `atraccion`, `nutricion`, `conversion` o `conexion` |
| `angulo` | El nombre del ángulo de `brand/canales.md` («Ángulos») que la pieza explota o prueba. Obligatorio en un reel nativo |
| `hipotesis`, `senal`, `umbral` | El marco de prueba: «si…, entonces…» con una sola variable, qué se mira y desde cuánto se repite. Sin los tres, la pieza no se registra |
| `carpeta` | La carpeta de la pieza en `workspace/` |
| `insumos` | Los ids del inventario que usa |
| `servicio` | Solo en un video de servicio: `formato` (`caso`, `sistema`, `entrevista`, `sesion`), `cubre` (la línea de `brand/avatar.md` que responde), `caso` (el número del caso de `brand/casos.md`, si sale de ahí) y `nombre` (`anonimizado` por defecto, o `con_consentimiento`). Ningún nombre de cliente |
| `videoId`, `url`, `utm` | Cuando se publica: el id, el link y la parte común de los UTM (`utm_source=…&utm_medium=…&utm_campaign=<videoId>`) |
| `resultado`, `decision` | La lectura. **Los escribe la persona**, o una capacidad con lo que la persona dicta: ninguna capacidad los deduce. `decision` es `repetir`, `variar` o `cortar` |
| `creado`, `actualizado` | Los pone `records.py` |

**El estado de la lectura** no se guarda: `records.py` lo calcula al listar.

| Lectura | Cuándo |
|---|---|
| `sin_publicar` | La pieza todavía no está `publicada` |
| `en_curso` | Publicada, y la fecha de lectura no llegó |
| `para_leer` | Publicada, la fecha de lectura llegó y no tiene `resultado` |
| `sin_decision` | Tiene `resultado` y le falta `decision` |
| `leida` | Tiene `decision` |

## `inventario.json`

Un insumo es materia prima que todavía no se usó: una ficha de outlier para YouTube o una cita para
un reel.

```json
{
  "version": 1,
  "insumos": [
    {
      "id": "outlier-AbC123xyz_-",
      "tipo": "outlier",
      "para": "youtube",
      "idea": 2,
      "texto": "<título traducido>\nReferencia: …\nLado B (idea 2): …\nAnti-copia: …",
      "fuente": "https://www.youtube.com/watch?v=AbC123xyz_-",
      "notas": "Radar · candidato a servicio",
      "estado": "disponible",
      "usadoEn": null,
      "fecha": "2026-11-28",
      "referencia": {
        "videoId": "AbC123xyz_-",
        "url": "https://www.youtube.com/watch?v=AbC123xyz_-",
        "canal": "…",
        "idioma": "en",
        "publicado": "2026-11-20",
        "titulo": "<el título original>",
        "miniatura": "https://i.ytimg.com/vi/AbC123xyz_-/hqdefault.jpg",
        "duracionSeg": 912,
        "views": 184000,
        "senal": 6.4,
        "mediana": 21000,
        "sobreRinde": "tema",
        "patronTitulo": "<el título traducido>",
        "transcript": "workspace/transcripts/2026-11-28-ref-AbC123xyz_-.txt",
        "ladoB": "…"
      },
      "creado": "…",
      "actualizado": "…"
    }
  ]
}
```

| Campo | Qué es |
|---|---|
| `id` | `outlier-<videoId>` (con las mayúsculas del videoId) para una ficha; `cita-<AAAAMMDD>-<n>` para una cita. Si una fila nueva no lo trae, `records.py` lo arma |
| `tipo` | `outlier` o `cita` |
| `para` | `youtube`, `instagram` o `ambos` |
| `idea` | La idea de `brand/perfil.md` desde la que sale el lado B, o a la que responde la cita |
| `texto` | La ficha legible, o la cita cruda sin nombres. Hasta 5.000 caracteres |
| `fuente` | El link de la referencia, o de dónde salió la cita (el archivo de `conversaciones/`, un comentario) |
| `notas` | Marcas separadas por « · »: `Radar`, `candidato a servicio`, la lente de una cita |
| `estado` | `disponible`, `usado` (con `usadoEn`, el id de la pieza) o `descartado` |
| `referencia` | Solo en un outlier, y obligatoria. Los campos salen de `outliers.py` y `medir.py` (`.claude/agents/investigar-yt-tema.md`, sección M). `senal` es el múltiplo contra su canal, ajustado por edad; `idioma`, uno de los 15 códigos de la búsqueda |

`records.py inventario guardar` crea las filas nuevas y combina las que existen: lo guardado se
conserva y solo cambia lo que trae el lote. Una fila `usado` o `descartado` no se toca desde una
corrida nueva (lo dice cada capacidad).

## Las carpetas de cada pieza

Cada carpeta tiene el borrador legible (`.md`) y un `.json` con su estado. El `.json` siempre lleva
`tipo`, `titulo`, `estado` (`borrador` hasta que la persona lo aprueba o lo publica) y `creado_en`
(la hora local con su desfase, de
`python -c "import datetime as d; print(d.datetime.now().astimezone().isoformat(timespec='seconds'))"`).

| Carpeta | Archivos | Quién los escribe |
|---|---|---|
| `videos/<fecha>-<slug>/` | `brief.md` y `video.json` (`tipo: "video"`, `piezaId`, `slot`); después `video.md` (el guion y sus chequeos), la presentación (`YT-<slug>.html`, el deck, o `canvas-<slug>.js` y `CANVAS-<slug>.html`, el tablero), `publicacion.md`, `enlaces.json` (los links con UTM), `transcripcion-render.json`, `publicacion-preview.txt` y los respaldos `publicacion-backup-*.json` | `planificar-semana-youtube`, `generar-yt-video`, `armar-presentacion-yt`, `armar-presentacion-canvas`, `publicar-yt-video` y `aplicar-publicacion.js` |
| `instagram/<fecha>-<slug>/` | `reel.md` y `reel.json` (`tipo: "reel"`, `piezaId`, `angulo`, `palabra`, `gancho`, `ganchos_descartados`…), y el render de la edición | `generar-ig-reel`, `editar-reel-low` |
| `emails/<fecha>-<slug>/` | `email.md`, `email.json` (`tipo: "email"`, `modo`, `asunto`…), `email.html` | `escribir-email` |
| `linkedin/<fecha>-<slug>/` | `post.md` y `post.json` (`tipo: "linkedin"`, `texto` idéntico a `post.md`) | `crear-post-linkedin` |
| `guias/<fecha>-<slug>/` | `guia.md` y `guia.json` (`tipo: "guia"`) | `generar-yt-guia` |
| `imagenes/<fecha>-<slug>/` | `<preset>-<slug>.png` y `imagen.json` (`tipo: "imagen"`, el prompt y las referencias) | `generar-imagen` |
| `carruseles/<fecha>-<slug>/` | `carrusel.html`, `01.png` a `09.png` (2160x2700) y `carrusel.json` (`tipo: "carrusel"`, `palabra`, `destino`…) | `armar-carrusel` |

Los campos completos de cada `.json` están en su capacidad, en la sección donde se guarda el
borrador.

## El feedback de cada pieza

Lo que la persona dice de una pieza en el chat («el subtítulo es muy grande», «cortaste muy seco»)
queda al lado de la pieza, en `feedback.jsonl` de su carpeta de trabajo: un comentario por línea, en
JSON. Lo escribe solo `tools/content/feedback.py` (la regla está en `CLAUDE.md`, «El feedback de la
persona»).

| Pieza | Carpeta |
|---|---|
| Una edición de YouTube (`editar-yt-low`, `editar-yt-mid`) | `editar/<slug>/` (no la carpeta del video entregado, que puede estar fuera de `workspace/`) |
| Un reel: el guion (`generar-ig-reel`) o la edición (`editar-reel-*`) | `instagram/<fecha>-<slug>/`; si la edición no tiene esa carpeta, `editar/<slug>/` |
| El guion de un video de YouTube (`generar-yt-video`), su presentación | `videos/<fecha>-<slug>/` |
| Un email, un post, una guía, un carrusel | `emails/…`, `linkedin/…`, `guias/…`, `carruseles/…` |
| Un clip, dicho en el chat (`armar-clips`) | `clips/<slug>/`. La nota que se deja en el panel queda en `panel.db` (abajo) |

```json
{"id": "fb-1", "fecha": "2026-11-28T10:12:00-03:00", "capacidad": "editar-yt-low", "archivo": "final.mp4", "dice": "el subtítulo es muy grande", "estado": "aplicado", "cambio": "subtítulos de 72 a 60 px", "regla": "- [youtube] Los subtítulos van a 60 px."}
```

| Campo | Qué es |
|---|---|
| `id` | `fb-<n>`, correlativo dentro del archivo |
| `fecha` | Cuándo lo dijo, con su desfase horario |
| `capacidad` | La capacidad (o el rol) que hizo la pieza: el nombre de su carpeta en `.claude/skills/` o de su archivo en `.claude/agents/` |
| `archivo` | Si habló de un archivo de la carpeta en particular. Opcional |
| `dice` | Lo que dijo la persona, con sus palabras |
| `estado` | `pendiente` (registrado, sin rehacer), `aplicado` (la pieza se rehízo con el cambio) o `descartado` (no se aplicó; `cambio` dice por qué) |
| `cambio` | Qué se cambió al rehacer la pieza |
| `regla` | En qué quedó, si se volvió regla: la línea de `brand/reglas.md` o el cambio de la capacidad que propuso `mejorar-capacidad` |

**Los veredictos del panel** viven en `panel.db`, colección `clips.decisiones`, uno por clip: el
`veredicto`, la `nota` que escribió la persona, la `huella` del render que juzgó y el `historial` de
los veredictos que reemplazó, cada uno con su nota (hasta veinte). Rehacer un clip y aprobarlo no
borra lo que se dijo del anterior.

```bash
python tools/content/feedback.py anotar <carpeta o archivo> --capacidad <slug> --dice "<sus palabras>"
python tools/content/feedback.py actualizar <carpeta> <id> [--cambio "<qué>"] [--estado E] [--regla "<regla>"]
python tools/content/feedback.py piezas [--capacidad <slug>] [--estado E] [--json]
python tools/content/feedback.py clips [--slug <slug>] [--json]       # veredictos, notas e historial del panel
```

`anotar` dice también lo que ya se había dicho sobre la misma capacidad: así se ve cuándo algo se
repite y conviene ofrecerlo como regla.

## `conversaciones/`

La cosecha de los reels, los videos de servicio y los emails sale de lo que dicen los clientes y los
prospectos, no de lo que se le ocurre a nadie. La persona deja acá sus notas y transcripciones de
llamadas, mensajes o comentarios, un archivo por conversación, con la fecha adelante:
`conversaciones/<AAAA-MM-DD>-<slug>.md` (o `.txt`). Las capacidades leen las de los últimos días por
la fecha del nombre.

Son crudas y pueden tener nombres: por eso viven en `workspace/`. **Nada de lo que sale de acá lleva
el nombre de una persona o de una empresa**: la cita va cruda, con un descriptor entre corchetes en
lugar del nombre.

## Las herramientas

```bash
python tools/content/records.py piezas listar [--canal youtube|instagram] [--estado E] [--json]
python tools/content/records.py piezas ver <id>
python tools/content/records.py piezas crear <archivo.json | ->       # frena si un id existe
python tools/content/records.py piezas actualizar <archivo.json | ->  # combina con lo guardado
python tools/content/records.py inventario listar [--tipo T] [--estado E] [--para P] [--json]
python tools/content/records.py inventario ver <id>
python tools/content/records.py inventario buscar <videoId> [...]
python tools/content/records.py inventario guardar <archivo.json | ->
python tools/content/semana.py --publica <slot:dia,...> [--graba <slot:dia,...>] [--fecha AAAA-MM-DD]
python tools/content/duracion.py --gancho "<A>" [--gancho "<B>"] [--cuerpo "<texto>"]
python tools/content/feedback.py anotar | actualizar | piezas | clips   # «El feedback de cada pieza»
python tools/utm/utm.py video <videoId> --salida <carpeta>/enlaces.json
```

Cada escritura valida el lote entero antes de escribir: si una fila falla, no se guarda ninguna y el
mensaje dice cuál y qué campo. Los archivos se escriben de una vez (a un temporal y después se
reemplazan), así un corte a mitad no deja un JSON roto.
