# Plantilla de `publicacion.md`

`aplicar-publicacion.js` lee `## Descripción` y `## Comentario fijado` y, si están, `## Título`,
`## Etiquetas` y `## Miniatura`. **Sus nombres no se cambian.** El texto de cada una va tal cual, sin
bloque de código: lo que está entre el encabezado y la sección siguiente es lo que sube. Las demás
secciones son instrucciones para Studio y la herramienta no las mira.

**El título y la miniatura los pone la persona en Studio.** El borrador no lleva `## Título` ni
`## Miniatura` salvo que los pida; sin `## Título`, la herramienta conserva el título que tenga el
video al aplicar.

```markdown
# Publicación: <el título que tiene el video en YouTube>

Pieza: <piezaId | sin pieza> · videoId: <videoId> · Publica: <AAAA-MM-DD> (<día>) · Estado: borrador
Links: tools/utm/utm.py, <AAAA-MM-DD> | sin destinos · Render: <ruta> (<MM:SS>) · Capítulos: del render | pendientes

## Descripción
<línea del destino en posición 1: llamado y URL>

<línea del destino en posición 2: llamado y URL>

<párrafo 1: la pregunta o la promesa del video>

<párrafo 2, opcional: qué se lleva el que mira>

<los bloques fijos de brand/canales.md, literales>

Capítulos
00:00 <tramo>
<MM:SS> <tramo>

## Comentario fijado
<las mismas líneas de links de la descripción, en el mismo orden>

## Lista y pantalla final
<outlier: la pantalla final lleva a la lista de entrada; el video no entra en la lista>
<servicio: se suma a la lista de entrada en el orden que le toca (<cuál>); la pantalla final lleva al siguiente de la lista: <cuál | [PENDIENTE: el siguiente de la lista]>>

## Tarjetas
- <MM:SS> "<lo que se dice>": <a qué video lleva | todavía no existe>
<o "ninguna", si el video no nombra otro video>
```

Solo si la persona los pide, antes de `## Descripción`:

```markdown
## Título
<el título>

## Etiquetas
<separadas por coma o una por línea>

## Miniatura
<la ruta del archivo final, desde la raíz del repositorio>
```

## Qué va en cada bloque

**Las líneas de links.** Son las que imprime
`aplicar-publicacion.js <videoId> --verificar-enlaces <carpeta>/enlaces.json` (o `utm.py video`),
copiadas literales: el llamado del destino y su URL en la misma línea, separadas por una línea en
blanco, en el orden de `position`. Hay una por destino de `config.json` (`utm.destinations`).

**El orden se fija en `config.json`**, con `position`, no reordenando las líneas a mano en el
borrador. Si la persona quiere otro orden, se cambia ahí (con su sí) y se vuelve a generar
`enlaces.json`. Los llamados también viven en `config.json`: si la persona quiere otro llamado, se
cambia ahí. Sin destinos configurados y con la persona de acuerdo en publicar sin links, las líneas no
van.

**Los párrafos: uno o dos, breves.**

1. La pregunta o la promesa: la creencia que el video discute, dicha como pregunta, o el resultado que
   muestra.
2. Opcional, «Vas a aprender...»: lo que se lleva el que mira, en concreto. Solo si suma algo que el
   primero no dice.

Salen de lo que el video dice (la transcripción del render) y de su ángulo (`video.md`). Nada que el
video no tenga, sin raya dentro de la frase y sin lo que prohíba `brand/voz.md`. En servicio, sin nada
que identifique al cliente.

**Los bloques fijos.** Lo que va igual en cada video (las redes de la persona, la invitación a
suscribirse): sale de `brand/canales.md`, «Bloques fijos de YouTube», y se copia literal, no se
genera.

**Los capítulos.** El encabezado `Capítulos`, sin dos puntos. Una línea por capítulo, `MM:SS Título`
con cero adelante (`00:00`), o `H:MM:SS` desde la hora. Pocos: uno por bloque grande del video, más o
menos uno cada 2 o 3 minutos (entre 6 y 10 para 15 a 25 minutos). Sin transcripción del render,
`[PENDIENTE: minuto] <título>`.

**El comentario fijado.** Las mismas líneas de links, con las mismas URLs. Va apenas el video se hace
público, y la persona lo fija a mano. Cualquier link propio que no sea exactamente uno de
`enlaces.json` bloquea el comentario.

**Las tarjetas.** La API no las pone: se le dice a la persona en qué minuto el video nombra otro
video, con lo que se dice, para que las ponga en Studio. Salen de
`aplicar-publicacion.js --tarjetas <carpeta>/transcripcion-render.json`, revisadas en contexto.

## Un ejemplo de descripción

Con dos destinos de ejemplo en `config.json`; los links reales salen del generador.

```
Los recursos del video: https://ejemplo.com/recursos?utm_source=youtube&utm_medium=video&utm_campaign=AbC123xyz_-&utm_content=recursos

Trabajemos juntos: https://ejemplo.com/?utm_source=youtube&utm_medium=video&utm_campaign=AbC123xyz_-&utm_content=trabajemos

¿Necesitás una herramienta nueva para ordenar tu semana, o te alcanza con la planilla que ya tenés? En este video te muestro cómo hacer que la planilla te avise sola lo que está atrasado.

Vas a ver cómo armar el resumen diario, cómo elegir qué columnas importan y qué no conviene automatizar.

ENCONTRAME EN:
https://www.instagram.com/mi.cuenta/

Suscribite al canal:
https://www.youtube.com/@micanal

Capítulos
00:00 La planilla que nadie abre
02:10 Qué tiene que avisar y qué no
05:40 El resumen de cada mañana
09:15 Lo que no conviene automatizar
12:30 El siguiente paso
```
