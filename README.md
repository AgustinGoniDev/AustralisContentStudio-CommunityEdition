# Australis Content Studio — Community Edition

Un estudio de contenido que corre adentro de Claude. Le pasás la grabación de un video largo y te
devuelve los clips verticales con subtítulos, título y cierre; te edita el video de YouTube y los
reels con el audio limpio y nivelado; te ayuda a investigar, planificar y guionar la semana; y deja
cada pieza en una carpeta para que decidas qué sale. Todo con tu marca: tus colores, tu voz, tus
temas.

**No hace falta saber de programación ni abrir una terminal.** Hablás con Claude en su app; lo
técnico lo hace Claude, después de preguntarte.

## Qué trae

- **Clips de un video largo.** Elige los momentos que se sostienen solos, con criterios escritos y
  revisables, y los monta en vertical con subtítulos, título, marca de agua y un llamado a comentar.
- **Edición de video.** El video de YouTube y los reels, en dos niveles: el simple (cortes, audio
  limpio y nivelado, subtítulos) y el de tarjetas (además, gráficos animados con tu marca, anclados a
  lo que decís).
- **La semana de YouTube.** Busca videos que le ganaron a su canal sobre tus temas (en 15 idiomas y
  sin API), planifica, produce el guion paso a paso con tu aprobación, arma la presentación que
  mostrás en cámara y prepara la publicación con links con UTM y capítulos.
- **Distribución.** El email de cada video, posts de LinkedIn, carruseles de Instagram, guiones de
  reels y guías descargables, como borradores.
- **Un panel local** para revisar los clips en una pantalla, aprobarlos o descartarlos y programarlos
  en TikTok, YouTube Shorts e Instagram con GoHighLevel (opcional).
- **Tu marca en tu repositorio.** El estudio lee lo que ya tenés escrito (tu web, tu bio, tus posts,
  tu manual de marca), te muestra lo que entendió y te pregunta solo lo que falta. Todo lo que se
  produce sale de ahí.
- **Herramientas para hacerlo tuyo.** Que el estudio aprenda un proceso que hoy hacés a mano, que
  ajuste una capacidad con lo que no te gustó, o que se conecte con un servicio nuevo.

Nada se publica solo: las capacidades redactan, editan y dejan archivos; qué sale y cuándo lo decidís
vos.

## Qué necesitás

- Una computadora con **macOS** (Apple Silicon) o **Windows**.
- **La app de Claude**, con un plan que incluya Claude Code (Pro, Max o superior). El estudio se usa
  en su pestaña **Code**. También anda en **Codex**, si es lo que usás.
- **Una cuenta de GitHub** (gratis), si querés guardar tu trabajo en la nube. Es opcional.

Nada más. Lo que haga falta para editar video (Python, ffmpeg, Node, el navegador que dibuja los
subtítulos) lo instala Claude la primera vez, **dentro de la carpeta del estudio, sin pedirte la
contraseña de tu computadora**. Con una placa NVIDIA en Windows, el video se codifica y se transcribe
por GPU; en Mac, se codifica con VideoToolbox. Sin ninguna de las dos, tarda más y sale igual.

## Cómo arrancar

1. **Conseguí la carpeta del estudio.** Si alguien te lo compartió, seguí
   [`docs/bienvenida.md`](docs/bienvenida.md): ahí está cada paso, desde crear la cuenta de GitHub.
   No la guardes dentro de una carpeta que se sincroniza (iCloud, OneDrive, Dropbox, Google Drive):
   los videos pesan mucho.
2. **Abrila en la app de Claude**: pestaña **Code**, en la fila de abajo del cuadro de texto elegí el
   entorno **Local** y, en el control de la carpeta, **Open folder…**.
3. **Escribí «empecemos».**

**Si usás Codex en vez de Claude**, abrí la misma carpeta en Codex y escribí «empecemos»: el estudio
se prepara solo para Codex y sigue igual. El detalle, en [`GUIA.md`](GUIA.md#7-codex-en-vez-de-claude).

## Qué pasa en el arranque

Alrededor de una hora, en una sentada o en varias. **Podés cortar cuando quieras**: el estudio anota
dónde quedaste y, la próxima vez que escribís «sigamos», retoma ahí sin repetir nada.

1. **Deja tu computadora lista.** Prueba de verdad lo que hace falta y, si falta algo, te pregunta
   una sola vez si lo instala. En una Mac puede abrirse una ventana de Apple para instalar unas
   herramientas: tocás «Instalar» y esperás. En Windows, si falta git, te pide cerrar y abrir la app.
2. **Protege tu trabajo.** Deja el repositorio del estudio solo como fuente de actualizaciones: lo que
   hagas nunca se sube ahí.
3. **Aprende de lo que ya tenés.** Te abre una carpeta para que sueltes tu bio, tu oferta, posts o
   guiones que suenen a vos, transcripciones, tu manual de marca o tu logo; también le podés pasar el
   link de tu web o de tu canal. Escribe un borrador de tu marca, te muestra un resumen corto y te
   pregunta solo lo que falta, de a una pregunta. **Nada se guarda sin tu sí.** Si no tenés nada
   escrito, te hace una entrevista corta.
4. **Te arma tus primeros clips**, de un video tuyo, con tus colores y tu marca de agua. Tené a mano
   una grabación de **diez minutos o más**, sin subtítulos quemados: los criterios esperan un momento
   que se sostenga solo cada tres minutos, y una grabación de uno o dos minutos suele no dar ninguno.
   Antes de renderizar te muestra qué momentos eligió y por qué.
5. **Guarda tu marca**, y si querés, en un repositorio privado de tu cuenta de GitHub: te muestra un
   código, te abre la página de GitHub donde lo pegás y crea el repositorio por vos.

Lo que queda:

```
brand/
├── sources/        lo que dejaste para que el estudio te conozca
├── perfil.md       quién sos, qué vendés, qué defendés
├── avatar.md       a quién le hablás: su dolor, sus objeciones, cómo habla
├── voz.md          cómo hablás, y lo que nunca
├── temas.md        tus temas, con las claves para buscar videos de referencia
├── canales.md      dónde publicás, cada cuánto y qué le pedís a quien te ve
├── brand.json      tus colores, tu tipografía, tu logo y tu marca de agua
├── llamados.json   la palabra que pide comentar cada clip
├── glosario.json   lo que la transcripción escribe mal, corregido
├── reglas.md       las reglas que fijás para tu contenido
└── casos.md        los casos de tus clientes, sin nombres (lo completás cuando tengas uno)
```

Todo es texto en tu repositorio: se lee sin este sistema y es tuyo.

## Después del arranque

Pedí lo que necesitás en palabras: «sacá clips de este video», «editá el reel», «planificá la semana
de YouTube», «escribí el mail del video», «abrí la carpeta de los clips». Claude elige la capacidad
que corresponde (la tabla «Te piden… → capacidad» de [`CLAUDE.md`](CLAUDE.md)) y te abre las carpetas
y los archivos cuando hace falta.

Si algo de una pieza no te gusta, decilo como te salga («el subtítulo es muy grande», «cortaste muy
seco»): el estudio lo anota con la pieza, la rehace y, si se repite, te ofrece volverlo una regla para
que no vuelva a pasar.

Para guardar lo que cambiaste, pedí «guardá mi marca» o «subí los cambios a mi GitHub».

## El panel

Una página local para trabajar los clips en una pantalla: elegís una grabación, el panel saca los
clips con los mismos criterios, los mirás uno por uno, los aprobás o descartás y, si conectaste
GoHighLevel, los programás. Un calendario muestra lo programado.

Pedile a Claude **«abrí el panel»**: lo prepara la primera vez y te lo abre en el navegador. Corre
solo en tu computadora, sin cuenta ni login. El detalle de cada pantalla, en
[`panel/LEEME.md`](panel/LEEME.md).

## Conexiones (opcionales)

Pedí «conectá YouTube» (o GoHighLevel, u OpenAI) y Claude te guía, de a una y con una prueba real:

- **YouTube**, con un cliente OAuth tuyo de Google Cloud (te guía paso a paso): para publicar y
  medir los videos de tu canal.
- **GoHighLevel**: para publicar o programar los clips en TikTok, YouTube Shorts e Instagram desde el
  panel.
- **OpenAI**: para generar imágenes, con costo por uso.

Sin ninguna, los clips y la edición andan igual. Las claves van en un archivo que Claude te abre para
que las pegues vos: el estudio nunca te las pide en el chat ni las lee.

## Configuración

Casi todo se cambia pidiéndolo («cambiá el color de los subtítulos», «mis grabaciones están en otra
carpeta»). Por si querés mirar:

- **`config.json`** guarda lo que no es secreto: el idioma, la zona horaria, dónde están tus
  grabaciones y tu música, los destinos de los links de tus videos, la vara de los outliers, el largo
  de los reels y a cuántos días se lee cada pieza. El arranque completa lo que haga falta.
- **`.env`** guarda las claves de las conexiones. Lo crea la conexión que la necesite.
- **`brand/brand.json`** guarda tu marca. Arranca con la paleta de Australis como tema de partida, y
  el arranque la reemplaza por la tuya.

El detalle de cada clave está en [`GUIA.md`](GUIA.md#3-dónde-se-cambia-cada-cosa).

## Si algo falla

Decile a Claude **«revisá mi máquina»**. Prueba la computadora de verdad, te dice qué falta y, si se
puede instalar, te pregunta si lo instala. Los problemas comunes están al final de
[`GUIA.md`](GUIA.md#6-si-algo-falla).

## Para quien lo modifica o lo comparte

- [`GUIA.md`](GUIA.md): cómo está armado el estudio, dónde se cambia cada cosa, cómo se instala a mano
  desde una terminal, cómo se traen las actualizaciones y qué hacer si algo falla.
- [`docs/para-quien-comparte.md`](docs/para-quien-comparte.md): antes de invitar a alguien a tu
  repositorio.

## Versión

`0.2.0`. Lo que trae cada versión y lo que todavía no está probado, en [`CHANGELOG.md`](CHANGELOG.md).

## Créditos

Australis Content Studio es un sistema de Australis AI, creado por Agustín Goni.

Usa software y modelos de terceros con sus propias licencias; cada carpeta que los trae tiene su
`THIRD_PARTY.md` o su `LEEME.md` con el origen y la licencia.

## Licencia

MIT. Ver [`LICENSE`](LICENSE).
