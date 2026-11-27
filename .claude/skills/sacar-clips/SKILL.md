---
name: sacar-clips
description: Encuentra en un video largo propio los momentos que se sostienen solos y deja el plan escrito para montarlos. Transcribe con el tiempo de cada palabra y elige. El montaje lo hace armar-clips. Triggereá cuando el usuario diga "sacá clips", "cortá reels", "hacé shorts de este video", "qué momentos sirven de este video", o pase un link de YouTube pidiendo clips.
license: MIT
metadata:
  author: australis-ai
  version: "2.1"
---

# Sacar clips de un video largo

Un video largo tiene más momentos que funcionan solos de lo que parece, más o menos uno cada tres
minutos. El resto no. Esta capacidad recorre el video entero, encuentra esos momentos y deja el plan
para cortarlos.

## Cómo está armado, y por qué así

Tres pasos, con el modelo en el medio y sólo en el medio:

```
  1. TRANSCRIBIR          2. ELEGIR              3. GENERAR
  determinista            el modelo              determinista
  ────────────            ─────────              ────────────
  script                  vos leyendo el         `armar-clips`
  → texto con el tiempo   texto y escribiendo    → los .mp4 con
    de cada palabra       momentos.json            subtítulo y título

  Esta capacidad hace 1 y 2. El 3 es una capacidad aparte.
```

El paso del medio produce **un archivo que se puede leer y corregir a mano** antes de que se
renderice nada. Eso es deliberado: si la elección de momentos viviera adentro del script, no habría
forma de revisarla sin volver a correr todo, y una mala elección se descubriría recién viendo el
video terminado.

Los pasos 1 y 3 no tienen criterio: hacen siempre lo mismo. El criterio está en un solo lugar.

## Antes de empezar

Leé `brand/reglas.md`. Las reglas marcadas `[clips]` o `[todo]` valen para esta capacidad, y **si una
regla choca con lo que dice esta skill, gana la regla**. Una corrida no escribe reglas: las suma la
persona, o Claude cuando ella lo pide.

## Paso 1 — Transcribir con tiempos

**Siempre hace falta el archivo de video en disco**, aunque el video esté en YouTube: el paso 3
corta sobre un archivo local y rechaza una URL.

**De qué archivo se sacan: de uno sin subtítulos quemados.** `armar-clips` quema los suyos, y sobre
un video que ya los trae el clip sale con dos juegos.

- **La grabación vertical que se hace a la par**, en la carpeta `folders.clips_source` de
  `config.json` (si está configurada). Es la fuente normal: ya viene en 9:16 y sin editar. No lleva
  los parches de la edición: si `editar-yt-low` tapó algo (`parches-aplicados.txt` en
  `workspace/editar/<slug>/`), un momento de ese tramo muestra el dato, y no se elige.
- **Si no hay vertical, el cuerpo sin subtítulos** que deja `editar-yt-low` en
  `workspace/editar/<slug>/<slug>.mp4`: el render, con los cortes y los parches; los subtítulos se
  queman recién al ensamblar. Es horizontal: `montar.py` lo recorta solo al centro a 9:16 (ver
  `armar-clips`, "Lo que decide solo").
- **Si no hay ninguno de los dos, la grabación original**, horizontal o vertical, tal como salió del
  programa de grabación (`folders.recordings`).
- **Nunca un video entregado** (`<DD-MM> <tema> - youtube.mp4` en `folders.edited`, o
  `<slug>-youtube.mp4` en la carpeta de trabajo), **ni el publicado bajado de YouTube** si lo editó
  `editar-yt-low`: traen los subtítulos de la marca quemados.

Si sólo tenés el link de un video publicado sin subtítulos quemados (necesita el extra `full`, que
trae `yt-dlp`):

```bash
python tools/clips/bajar.py "<url>" <slug>
```

Después, la transcripción del video entero, para poder leerlo. El idioma es el de `config.json`
(`language`):

```bash
python tools/transcribir/transcribir.py <video> --idioma <language> --palabras --json workspace/clips/<slug>/palabras.json > workspace/transcripts/<slug>.txt
```

Las carpetas `workspace/clips/<slug>/` y `workspace/transcripts/` se crean antes si no existen. El
slug es `<AAAA-MM-DD>-<tema>`, con la fecha de la grabación, en minúsculas y con guiones.

El modelo lo elige `transcribir.py` según el equipo: con una placa NVIDIA usa `large-v3-turbo`, que
en español es bastante mejor; sin ella (una Mac, o una PC sin placa) cae a `small` por CPU, que
transcribe cuarenta y siete minutos en unos diez y alcanza para elegir. `WHISPER_MODELO` fuerza uno u
otro. Con `small`, **no alcanza para el texto que se quema en el video**: escribe "clod" donde decís
Claude, "prom" donde decís prompt, y no pone un solo signo de puntuación. Esa segunda pasada va en el
paso 2, cuando ya se sabe qué tramos importan.

`--palabras` guarda el tiempo de **cada palabra**. Sin eso el montaje no puede subtitular ni medir
silencios.

Lo que Whisper escribe mal siempre se corrige solo con el glosario de la persona,
`brand/glosario.json` (`{"entradas": [{"dice": "clod", "va": "Claude"}]}`). Si aparece un término
nuevo mal escrito, ofrecé sumarlo.

## Paso 2 — Elegir los momentos

Leé la transcripción entera antes de elegir nada: la cantidad sale del largo del video (ver
"Cuántos"). Después escribí `workspace/clips/<slug>/momentos.json`:

```json
{
  "video": "<ruta al archivo local: el montador rechaza una URL>",
  "slug": "<slug>",
  "opciones": { "velocidad": 1.1, "cta_segundos": 3.5, "placa_segundos": 3 },
  "momentos": [
    {
      "inicio": 124.0,
      "fin": 168.5,
      "titulo": "por qué automatizar un proceso roto lo rompe más rápido",
      "razon": "afirmación con objeto concreto, se entiende sin el resto del video",
      "arranca_en": "cita textual de la primera frase del clip",
      "llamado": "VIDEO",
      "marca_agua": true
    }
  ]
}
```

Los valores del video por defecto son 1.1x, la caja del llamado de 3,5 s y la cola con la miniatura
de 3 s. Escribilos igual en `opciones`, así el plan dice con qué se hizo. Sin la clave, `montar.py`
usa esos mismos valores.

Cada momento dice también con qué cierra y si lleva la marca de agua: `llamado` con una palabra del
catálogo de llamados (`brand/llamados.json`; la de `por_defecto.clips` si no se dice) o `false`, y
`marca_agua: true`. Si el catálogo está vacío, los clips cierran sin llamado. El cierre y la marca los
explica `armar-clips`.

### Qué se aprueba

Un momento entra sólo si cae en uno de estos cuatro:

1. **Una tesis que contradice el sentido común**, dicha en concreto, no en abstracto.
2. **Una escena contada** — algo que pasó, con quién y cuándo, no una generalidad.
3. **Una afirmación con objeto claro**: se puede decir sobre qué es sin haber visto el video.
4. **Un dato concreto que cierra un punto**, no un dato suelto.

### Qué se rechaza

1. **Gancho sin desenlace.** Promete algo y el pago está en otra parte del video.
2. **Afirmación sin objeto.** "Esto cambia todo" — ¿qué cambia, para quién?
3. **Referencias al video largo.** "Como decía antes", "en el próximo bloque".
4. **Motivacional genérico.** Cualquier cosa que podría decir cualquiera.
5. **Autopromoción o llamada a la acción.**
6. **Corte a mitad de idea**, al empezar o al terminar.

### Las dos pruebas

**Se entiende solo.** Alguien que nunca vio el video largo tiene que entender el clip completo.
Si para entenderlo hace falta contexto que no está adentro, no es un clip.

**Aguanta el scroll.** Los primeros dos segundos tienen que dar una razón para no seguir bajando.

### Cuántos

**Uno cada tres minutos de video, repartidos de punta a punta**: un video de 15 minutos da unos
cinco, uno de 45 da unos quince. Nunca menos de tres en un video largo, y sin tope: si hay más que se
sostienen, van todos. Un video de 45 minutos que da tres clips no se recorrió entero; casi siempre es
que se eligió de la primera mitad y se dejó el resto sin leer.

La cuenta es un ritmo para saber si se leyó todo, no un tope. Una grabación de dos minutos no da
«medio clip»: cada tramo se mira igual que en una larga, y el que pasa las dos pruebas entra. Con
menos de ocho o diez minutos, que no salga ninguno es una respuesta posible: se dice por qué.

### Sé duro

La cantidad no baja la vara. Cada momento pasa las dos pruebas o no entra, y **un tibio no entra
para llegar al número**: los tibios gastan la atención que después no está para los buenos.

Si el video no llega a la cantidad con momentos que aguanten, devolvé los que haya y decilo. Un
video que da un solo clip bueno dio un clip bueno.

### No inventes un puntaje

Si querés ordenar los momentos, ordenálos y explicá por qué. **No pongas un número del 0 al 100**:
sería una opinión disfrazada de medición, y alguien la va a leer como si se hubiera calculado.

### Y recién ahora, la transcripción fina

Con los momentos elegidos, se re-transcriben **sólo esos tramos** con un modelo mejor y el
vocabulario propio. Son dos o tres minutos de audio, no cuarenta y siete:

```bash
python tools/clips/afinar.py --plan workspace/clips/<slug>/momentos.json
```

Lee el plan, mira qué tramos ya están cubiertos y transcribe **sólo los que faltan**. Correrlo de
nuevo después de agregar un momento transcribe ese y nada más. El vocabulario que le pasa a Whisper
es `vocabulary` de `brand/brand.json` (los nombres propios y los términos que la persona usa), o uno
genérico si está vacío.

**Este paso no es opcional y va acá, no antes.** Si se elige de nuevo y aparecen momentos en tramos
sin transcripción fina, el montaje los saltea. El plan tiene que quedar completo antes de pasar al
paso 3.

## Paso 3 — Montar

Lo hace **`armar-clips`**, que es una capacidad aparte.

Se separan ahí porque ahí es donde una persona decide: el plan queda escrito y revisable antes de
que se renderice un solo frame. Y porque transcribir cuarenta y siete minutos tarda unos diez,
renderizar tarda unos dos, y juntos no entran cómodos en una sola corrida.

Cuando el `momentos.json` esté listo, decilo y pasá a esa capacidad. Si te piden todo de una,
podés correrla vos mismo — pero el archivo se escribe igual, y se revisa igual.

## Qué NO hace

- **No publica.** Deja los archivos y una persona decide qué sale.
- **No inventa lo que se dijo.** Si la transcripción está mal en un tramo, se corrige a mano; no se
  reescribe lo que la persona dijo para que quede mejor.
- **No renderiza.** Deja el plan escrito; el montaje es `armar-clips`.
- **No edita un reel nativo.** Un reel grabado en vertical como pieza entera es `editar-reel-low`.
- **No inventa un puntaje.** Ordenar es una opinión y se explica; un número se lee como una medición.
