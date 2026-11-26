---
name: publicar-yt-video
description: "Trigger: publicá el video de YouTube, armá la publicación del video, la descripción y los capítulos del video, subí la descripción a YouTube, ya subí el video en privado, ya publiqué el video, /publicar-yt-video. Prepara y aplica la publicación de un video del canal propio ya subido en privado (paso 11 de method/producir-video-youtube.md): los links con UTM del generador local (config.json), los capítulos desde el render final, la descripción breve, el comentario fijado con los links y los momentos en que el video nombra otro video, para las tarjetas. Simula por defecto; cada escritura en YouTube pide la confirmación explícita de la persona. No sube el video ni lo hace público."
license: MIT
metadata:
  author: australis-ai
  version: "1.0"
---

# Publicar un video de YouTube

Corre el paso 11 de `method/producir-video-youtube.md` sobre un video que la persona ya subió en
privado: arma el borrador de la publicación en `<carpeta>/publicacion.md` y, con su confirmación, lo
lleva a YouTube por partes. Viene después de la edición (`editar-yt-low`, que entrega el video
completo) y de la subida a mano.

**Esta capacidad toca el canal.** Escribir la descripción o un comentario es una acción visible fuera
de esta máquina: el sistema prepara, la persona decide. Sin confirmación explícita, todo se queda en
la simulación.

**Lo que no hace, y por qué:**

- **No sube el video.** Un video subido por API desde un proyecto de Google sin auditar queda
  bloqueado en privado para siempre: no se puede pasar a público ni desde Studio. La capacidad arranca
  con el videoId de un video ya subido.
- **No cambia la privacidad.** Hacerlo público es de la persona, en Studio, el día que le toca.
- **No pone el título ni la miniatura, salvo que se lo pida.** Los pone la persona en Studio. Al
  aplicar la descripción, la herramienta reenvía el título que tenga el video en ese momento, así que
  no lo pisa.
- **No pone tarjetas ni la pantalla final.** La Data API de YouTube no lo permite. La capacidad le
  avisa en qué minuto el video nombra otro video, para que las ponga en Studio.
- **No fija el comentario.** La API no lo permite; se fija a mano.
- **No escribe links a mano.** Salen del generador local, `tools/utm/utm.py`, con los 4 UTM y
  `utm_campaign=<videoId>`.

## Invocación

```
/publicar-yt-video <videoId|URL> [--pieza <piezaId>]
```

Sin argumento, se pregunta el videoId. Se acepta el id de 11 caracteres o cualquier URL de YouTube.

La herramienta es `tools/youtube-channel-admin/aplicar-publicacion.js` (abajo,
`aplicar-publicacion.js`). Todo se corre desde la raíz del repositorio.

**Reglas de toda la corrida:**

- **Una pregunta por vez.** Se pregunta una cosa y se espera.
- **Nunca se inventa un dato.** Lo que falta se marca `[PENDIENTE: qué falta]`, y la herramienta no
  aplica una parte que tenga uno.
- **La voz** es la de `brand/voz.md`: sin raya (em dash) dentro de la frase, sin «transformación
  digital». Vale para los párrafos y los títulos de los capítulos. Los llamados de los links vienen de
  `config.json` tal cual: no se reescriben.
- **Las reglas** `[youtube]` y `[todo]` de `brand/reglas.md` valen para todo el borrador.
- **No se escriben** `resultado` ni `decision` de la pieza.

## Paso 0 · Chequeo previo

```bash
python tools/setup/connections.py estado
node tools/youtube-channel-admin/aplicar-publicacion.js <videoId> --leer
```

- **YouTube apagado, a medias o sin autorización** en `connections.py estado`: se frena. Sin las
  claves es `/conectar`, bloque YouTube; con las claves y sin autorización, `operar-auth-youtube`.
- **`--leer`** devuelve el título, la privacidad y la duración del video. Sale con 2 si falta
  autorizar y con 3 si falta configurar (los mismos arreglos de arriba). Si ya es `public`, se avisa
  que los cambios se van a ver en vivo y se pregunta si se sigue. Si `duracion_s` es 0 o falta,
  YouTube no terminó de procesarlo: el cruce del paso 3 espera.

## Paso 1 · La pieza

1. **Buscarla.**

   ```bash
   python tools/content/records.py piezas listar --canal youtube --json
   ```

   Se busca la pieza con `videoId` igual al del video, o con `id` igual a `--pieza`. El formato y la
   forma de escribir están en `docs/workspace.md`.
2. **Si no aparece:** se listan las piezas de YouTube sin `videoId`, en `producida` o `planificada`
   (id, fecha, título), y se pregunta cuál. Si el video no tiene pieza (uno anterior al estudio, por
   ejemplo), se sigue sin ella: la carpeta es `workspace/videos/<fecha>-<slug>/`, con la fecha de
   hoy y un slug del título, y en la entrega se dice que no hay pieza que actualizar.
3. **El estado.** `producida` es lo esperado. `planificada` con `## Outline` en `video.md` se avisa y
   se sigue. `publicada` se pregunta qué se quiere: lo normal es retomar el paso 8. `descartada` se
   frena.
4. **El material.** `<carpeta>/video.md`: el título, el outline (los bloques y sus minutos previstos),
   la rama y, en servicio, la lista de lo prohibido de `## Chequeos`. Sin `video.md`, se sigue con lo
   que dice el video (la transcripción del paso 4) y se dice que falta. También
   `<carpeta>/video.json`, si existe.
5. **Si ya existe `<carpeta>/publicacion.md`**, se dice su `Estado:` y lo que registra `video.json` en
   `publicacion.aplicado`. Si los metadatos ya están aplicados, se pregunta si el video ya se publicó
   (se salta al paso 8) o si se rehace el borrador.
6. **El título y la miniatura** los pone la persona en Studio. No se preguntan: el borrador no lleva
   `## Título` ni `## Miniatura`, salvo que los pida. Donde hace falta un título (el encabezado de
   `publicacion.md`), va el que tiene el video en YouTube (`--leer`).

## Paso 2 · Los links, del generador local

```bash
python tools/utm/utm.py video <videoId> --salida "<carpeta>/enlaces.json"
node tools/youtube-channel-admin/aplicar-publicacion.js <videoId> --verificar-enlaces "<carpeta>/enlaces.json"
```

- `utm.py video` arma un link por destino de `config.json` (`utm.destinations`), con `utm_source` y
  `utm_medium` de la configuración, `utm_campaign=<videoId>` (con sus mayúsculas) y
  `utm_content=<clave del destino>`. Deja `enlaces.json` en la carpeta del video e imprime las líneas
  de la descripción. Volver a correrlo da los mismos links.
- `--verificar-enlaces` revisa que cada link tenga los 4 UTM, que `utm_campaign` sea el videoId, que
  `utm_content` sea la clave del destino, que cada destino tenga llamado y que estén todos los de
  `config.json`. Sale 0 e imprime las líneas que van en la descripción y en el comentario: el llamado
  y la URL en la misma línea, por posición. **Esas líneas se copian literales.** Sale 4 si algo no
  cierra: el paso se frena y se dice qué.

**Si no hay destinos** (`utm.py` sale con 3, «falta configurar»), se le pregunta a la persona, una
cosa por vez, a dónde lleva a la gente desde sus videos (`brand/canales.md`, «A dónde llevás a la
gente» y «El pedido de cada canal», ayuda a proponerlo): por cada lugar, una clave corta en
minúsculas (`recursos`, `trabajemos`), su link y el llamado que va antes. Con su sí, se escriben en
`config.json`:

```json
"utm": {
  "source": "youtube",
  "medium": "video",
  "own_domains": [],
  "destinations": [
    {"key": "recursos", "name": "Los recursos", "url": "https://…", "call_to_action": "<el llamado>:", "position": 1}
  ]
}
```

y se vuelve a correr el paso. `python tools/utm/utm.py estado` muestra lo configurado. Si la persona
prefiere publicar sin links, la descripción va sin ellos y se dice en la entrega. **Ningún link
propio se escribe a mano.**

## Paso 3 · El render final

1. **Cuál es.** Primero `video.json` → `edicion.render`, si existe. Si no, los candidatos son los
   `workspace/editar/*/*-youtube.mp4` y los `.mp4` de la carpeta de editados (`folders.edited` de
   `config.json`; `python tools/studio_config.py` la muestra), donde `editar-yt-low` deja el final
   como `<DD-MM> <tema> - youtube.mp4`. De cada uno se mide la duración:
   ```bash
   ffprobe -v error -show_entries format=duration -of csv=p=0 "<archivo>"
   ```
   y se compara con `duracion_s` de `--leer`, con 1 segundo de tolerancia. Se muestran los candidatos
   con su fecha, su tamaño y su duración, primero los que coinciden, y la persona confirma cuál subió.
   **Nunca el cuerpo solo**, sin la presentación pegada adelante: los capítulos quedarían corridos.
2. **El cruce.** Si el confirmado no coincide en duración con el video subido, se frena: no es el que
   se subió. YouTube redondea al segundo, por eso la tolerancia.
3. **Se registra** en `video.json` (se lee, se combina y se escribe), como
   `edicion: { slug, render, duracion_s, confirmado_en }`: `slug` es la carpeta de la edición en
   `workspace/editar/`, o `null` si el archivo sale de la carpeta de editados; `render` es la ruta
   desde la raíz, o la absoluta si está fuera del repositorio; `duracion_s` la del ffprobe y
   `confirmado_en` la hora local con su desfase. Si `video.json` no existe, se crea con `tipo:
   "video"`, `titulo`, `estado: "borrador"`, `creado_en`, `piezaId` y `slot`.

## Paso 4 · Los capítulos

Se transcribe el render final, porque es lo que se subió:

```bash
python tools/transcribir/transcribir.py "<render>" --idioma <language de config.json> --vocabulario "<vocabulary de brand/brand.json>" --json "<carpeta>/transcripcion-render.json"
```

Si `<carpeta>/transcripcion-render.json` ya existe y su `archivo` es el mismo render, se usa ese:
transcribir tarda varios minutos. Necesita `faster-whisper` y `ffmpeg`; si faltan, el script lo dice
y `/chequeo` lo revisa.

**Los tiempos salen de la transcripción y de nada más.** No se derivan del mapa de cortes de la
edición: la presentación tiene su propio corte y el cuerpo puede venir de varias tomas. Sin
transcripción, cada capítulo queda `[PENDIENTE: minuto] <título>`. Nunca se estima un minuto.

**El criterio:**

- **Pocos: uno por bloque grande del video, no por cada cambio de tema.** Más o menos uno cada 2 o 3
  minutos: entre 6 y 10 para un video de 15 a 25 minutos. Un capítulo por minuto es demasiado. Los
  pasos de un método o los casos de un mismo tramo van juntos en un capítulo. Cada capítulo arranca
  en el segundo en que se lo empieza a decir (el `inicio` del segmento, sin decimales).
- **Títulos cortos** que describen el tramo, con la voz de la persona. En servicio, sin nada que
  identifique al cliente.
- **El formato:** la línea `Capítulos`, sin dos puntos, y después `MM:SS Título`, con cero adelante
  (`00:00`); `H:MM:SS` si el video dura una hora o más.
- **Las reglas de YouTube:** el primero en `00:00`, 3 como mínimo, en orden, cada uno de 10 segundos o
  más, y el último arranca al menos 10 segundos antes del final.

## Paso 5 · El borrador

Se escribe `<carpeta>/publicacion.md` con `references/plantilla.md`, que dice qué va en cada sección.
En corto:

- **`## Descripción`:** las líneas de links (paso 2), **uno o dos párrafos breves** (la pregunta o la
  promesa y, si suma, qué se lleva el que mira), los bloques fijos de la persona y los capítulos al
  final. Los párrafos salen de lo que el video dice (la transcripción del render) y de su ángulo
  (`video.md`): no se promete nada que el video no tenga.
- **Los bloques fijos** salen de `brand/canales.md`, «Bloques fijos de YouTube», copiados literales.
  Si la sección está vacía, se le pregunta a la persona una vez (sus redes, la invitación a
  suscribirse) y se le ofrece guardarlo ahí, con su sí; si no quiere, la descripción va sin ellos.
- **`## Comentario fijado`:** las mismas líneas de links.
- **`## Tarjetas`:** los momentos en que el video nombra otro video (abajo).
- **`## Título`, `## Etiquetas` y `## Miniatura`** solo si la persona los pide. Sin la sección, el
  video conserva lo que tiene. La miniatura, si la pide, es el archivo final que ella confirme (lo
  deja `generar-imagen` en `workspace/imagenes/<AAAA-MM-DD>-<slug>/`).

**Las tarjetas.** La API no las pone, así que se le avisa a la persona dónde van:

```bash
node tools/youtube-channel-admin/aplicar-publicacion.js --tarjetas "<carpeta>/transcripcion-render.json"
```

Lista los tramos en que el video nombra otro video («te dejo este otro video», «en otro video»,
«hacemos un video»; las frases son en español). Cada uno se lee en su contexto y va a `## Tarjetas`
con el minuto, lo que se dice y a qué video lleva; si promete un video que todavía no existe, se dice
así, y queda como idea para el canal. «Nos vemos en el próximo video», al cierre, es de la pantalla
final, no de una tarjeta. Si no hay ninguno, la sección dice «ninguna». Antes de cerrar, se lee
también la transcripción por arriba: la búsqueda encuentra frases, no intenciones.

**En la rama servicio, el anonimato otra vez.** La lista de lo prohibido de `## Chequeos` de
`video.md` se busca sobre `publicacion.md` y sobre `transcripcion-render.json`, igual que en el paso 7
del método: con Grep, `-i`, límites de palabra y cada vocal como clase. Tiene que dar 0. Un acierto en
el borrador se reescribe. Un acierto en la transcripción frena la entrega y se lista con su minuto:
cortarlo o taparlo es trabajo del paso 10, con `editar-yt-low`.

## Paso 6 · La simulación

```bash
node tools/youtube-channel-admin/aplicar-publicacion.js <videoId> --publicacion "<carpeta>/publicacion.md"
```

Toma `enlaces.json` de la misma carpeta. Valida cada parte contra los límites de YouTube (título de
100 caracteres, descripción de 5000 bytes, etiquetas de 500 caracteres, sin `<` ni `>`), los capítulos
contra la duración real, y cada link propio contra `enlaces.json`: uno que no salió de ahí bloquea. Si
el borrador tiene miniatura, la convierte a JPEG 1280x720 de menos de 2 MB en
`<carpeta>/miniatura-youtube.jpg`. Cada parte queda `listo`, `sin cambios`, `bloqueado` o
`no aplica`, y el antes y el después quedan en `<carpeta>/publicacion-preview.txt`.

Los avisos (el formato de los tiempos, la línea `Capítulos`) se corrigen en el borrador antes de
mostrar, salvo que la persona los acepte.

**Se le muestra a la persona:** la descripción completa como va a quedar, el comentario, los minutos
de las tarjetas y lo que bloquea cada parte. Con el video privado, el comentario aparece bloqueado:
es lo esperado, va en el paso 8. Después, **una sola pregunta**: si se aplica la descripción en
YouTube.

**Nunca pasar a `--apply` sin un sí explícito en esta conversación, después de la simulación.** Que
haya aprobado algo parecido antes no cuenta, y cualquier cambio al borrador pide otra simulación y
otro sí.

## Paso 7 · Aplicar mientras el video sigue privado

Solo con el sí de la persona:

```bash
node tools/youtube-channel-admin/aplicar-publicacion.js <videoId> --publicacion "<carpeta>/publicacion.md" --apply --solo metadatos
node tools/youtube-channel-admin/aplicar-publicacion.js <videoId> --publicacion "<carpeta>/publicacion.md" --apply --solo miniatura
```

La segunda, solo si la persona pidió la miniatura y el borrador tiene `## Miniatura`. Lo que la
herramienta garantiza:

- vuelve a validar la parte antes de escribir, y con un bloqueo sale con 4 sin escribir nada;
- guarda el estado del video en `<carpeta>/publicacion-backup-<ts>.json` antes de escribir;
- lee el video en el momento de aplicar y reenvía su título, `categoryId`, las etiquetas y los
  idiomas, porque `videos.update` borra los campos que no se le mandan: el título que la persona puso
  en Studio no se pisa. Deja `defaultLanguage` y `defaultAudioLanguage` en el idioma del video (el de
  `config.json` si no tiene);
- nunca toca la privacidad;
- deja constancia en `video.json`, en `publicacion.aplicado.<parte>`.

Si sale con 1, se dice exactamente qué falló: el backup permite revertir.

Después, la persona le pone el título y la miniatura en Studio y lo publica el día que le toca. La
lista, la pantalla final y las tarjetas también las arma ella, con `## Lista y pantalla final` y los
minutos de `## Tarjetas`. Se le pide una sola cosa: **que avise apenas lo publique**, porque el
comentario fijado con los links tiene que estar desde el primer momento.

## Paso 8 · Cuando la persona confirma que lo publicó

1. **Verificar.** `--leer` tiene que dar `public` o `unlisted`. Si sigue privado, se dice y se frena.
2. **El comentario fijado, lo primero.** Es donde el que mira encuentra los links sin abrir la
   descripción, así que va antes que todo lo demás. Se simula con `--solo comentario`, se muestra el
   texto con los links y se pide **un segundo sí**, aparte del de la descripción. Con el sí,
   `--apply --solo comentario`. Si el canal ya publicó el mismo texto, la herramienta no lo repite.
   Fijarlo lo hace la persona a mano, y se le pide que lo haga en ese momento.
3. **La pieza**, si la hay, con `records.py piezas actualizar` (solo los campos que cambian):
   - `estado`: `"publicada"`;
   - `fecha`: el día de `publicado` (de `--leer`), en la hora local;
   - `titulo`: el que quedó en YouTube (`--leer`), que puede no ser el de trabajo;
   - `videoId`;
   - `url`: `https://www.youtube.com/watch?v=<videoId>`;
   - `utm`: la parte común a todos los links, `utm_source=<source>&utm_medium=<medium>&utm_campaign=<videoId>`
     (el `utm` de `enlaces.json`; `utm_content` cambia por destino);
   - `fechaLectura`: `fecha` más los días de `reading_days` de `config.json` según la rama (de
     partida, 7 en un outlier y 14 en un servicio):

     ```bash
     python -c "import sys, json, datetime as d; c=json.load(open('config.json', encoding='utf-8')); print(d.date.fromisoformat(sys.argv[1]) + d.timedelta(days=int(c.get('reading_days', {}).get(sys.argv[2], 7))))" <fecha> <outlier|servicio>
     ```

   No se tocan `resultado` ni `decision`.
4. **El borrador.** En `publicacion.md`, `Estado: borrador` pasa a `Estado: publicado <AAAA-MM-DD>`.
   En `video.json`, `publicacion.publicado_en`.

## La entrega

- La ruta de `publicacion.md`, qué partes se aplicaron y cuáles no, y los `[PENDIENTE: ...]` que
  queden.
- Los minutos de las tarjetas, para que la persona las ponga en Studio.
- Lo que sigue: el paso 12 (`sacar-clips` → `armar-clips`, `escribir-email`, `crear-post-linkedin`,
  según los canales de `brand/canales.md`) y la lectura del paso 13 en la `fechaLectura`, con los
  números de `analizar-yt-video` o de YouTube Studio.
- Si apareció algo que vale guardar (un criterio de capítulos, un bloque fijo, una regla), ofrecé
  registrarlo en `brand/`. La persona decide.

## Qué nunca hace

- **No escribe en YouTube sin un sí explícito** en esta conversación, después de la simulación. Cada
  parte se aplica por separado, y el comentario lleva su propio sí.
- **No sube el video, no cambia su privacidad y no lo publica.**
- **No pone el título ni la miniatura** salvo que la persona lo pida.
- **No escribe un link a mano** ni usa un acortador.
- **No inventa un minuto de capítulo** ni toma los tiempos del mapa de cortes.
- **No nombra a un cliente** ni da un dato que lo identifique sin su permiso registrado en el caso.
- **No escribe** `resultado` ni `decision` de la pieza.
