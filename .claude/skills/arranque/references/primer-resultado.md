# Fase 3 — El primer resultado: clips de un video propio

El cierre del arranque es algo que la persona puede publicar: clips verticales de un video suyo, con
sus colores, su marca de agua y su llamado. No hace falta ninguna conexión ni ninguna clave.

**Antes de empezar, el chequeo tiene que dar LISTO o CON AVISOS.** Si dio BLOQUEADO por algo que
usan los clips (ffmpeg, sus filtros, las dependencias de Python), esta fase espera.

## 1. El video

Preguntá, de a una cosa:

1. **¿Tenés a mano un video largo tuyo?** Para la primera vez conviene uno de diez a veinte minutos:
   alcanza para sacar varios clips y no hace esperar. **Nunca menos de ocho o diez minutos**: los
   criterios de `sacar-clips` esperan un momento cada tres minutos y no se aflojan, así que una
   grabación de uno o dos minutos —sobre todo si es una reflexión general— suele no dar ninguno.
   Si la persona solo tiene algo corto, decíselo antes de transcribir y ofrecé esperar a una
   grabación más larga. Que sea **sin subtítulos quemados**: la grabación original o la vertical
   que se hace a la par, no el video ya editado (ver `sacar-clips`, «De qué archivo se sacan»).
2. **Que lo suelte en una carpeta que le abrís vos.** Lo más simple es la de grabaciones del
   estudio: `python tools/setup/opener.py --create workspace/recordings`, y que arrastre el video ahí
   (no se versiona). Si su programa de grabación guarda siempre en la misma carpeta, ofrecé anotarla en
   `folders.recordings` de `config.json` (y la de las verticales en `folders.clips_source`, si las
   graba aparte), así no tiene que mover nada la próxima vez. Revisá que la carpeta exista.

Si la persona solo tiene el link de un video suyo en YouTube, sin subtítulos quemados, `sacar-clips`
lo baja con `tools/clips/bajar.py`, que necesita `yt-dlp` (el chequeo dice si está).

Avisale antes de arrancar: **la primera vez se baja el modelo de transcripción**, unos cientos de
megas, y tarda según la conexión. Las siguientes, no.

## 2. Elegir los momentos

Seguí `sacar-clips` entero: transcribir con el tiempo de cada palabra, leer la transcripción
completa, elegir con sus criterios y hacer la transcripción fina de los tramos elegidos. Lo que
aprendiste de la persona en la entrevista sirve para juzgar si un momento le habla a su público
(`brand/avatar.md`) y suena a ella (`brand/voz.md`), pero los criterios de `sacar-clips` no se
aflojan.

**Antes de montar, mostrale los momentos elegidos:** el título, de dónde a dónde y por qué entra
cada uno. Es el punto donde una persona decide: si quiere sacar uno o cambiar un título, se cambia
en `momentos.json` ahora, no después del render.

**Si no sale ninguno, o salen menos de los que pide «Cuántos», no es una falla: es la respuesta.**
Decíselo así, con los tramos que miraste y por qué cada uno no pasó (motivacional genérico, colgado
de lo anterior, cortado a mitad de idea…), en una lista corta. Después, una sola propuesta:

- si la grabación es corta, repetir con una de diez minutos o más;
- si es larga y aun así no salió nada, mirar juntos el tramo que la persona cree que funciona y
  probarlo contra las dos pruebas de `sacar-clips`. Si ella quiere uno que no pasa, se monta igual
  porque lo decide ella, pero no se escribe como si hubiera pasado (`razon` dice que lo eligió la
  persona).

No bajes la vara para que el primer resultado tenga algo que mostrar. Si la persona quiere otra vara
para siempre, es una regla `[clips]` en `brand/reglas.md` o un cambio en `sacar-clips` (ver
`GUIA.md`).

## 3. Montar

Seguí `armar-clips`: el comando con `--palabras` apuntando a `palabras_medium.json` y la salida en la
carpeta del slug. La entrega es la de `armar-clips`, «La entrega»: la ruta y la duración de cada
clip, la palabra del llamado, si lleva música, y dos cuadros de cada clip mirados con Read. Al
terminar, abrile la carpeta de los clips con `python tools/setup/opener.py <carpeta>` para que los
vea.

## 4. La primera ronda

Preguntale qué cambiaría. Lo que diga va a uno de tres lugares, siempre con su sí:

- **Algo de la marca** (un color, la marca de agua): `brand/brand.json`, se valida con
  `python tools/setup/brand_check.py` y se vuelve a montar. Solo se rehacen los clips que cambian.
- **Una regla para los clips que vienen** («el título nunca pasa de seis palabras»): una línea en
  `brand/reglas.md`, con `[clips]` adelante.
- **Una palabra que la transcripción escribe mal**: `brand/glosario.json`.

Una sola ronda. Si quiere seguir afinando, ya está usando el estudio: el arranque terminó.

Marcá la fase 3 en `workspace/arranque.md` y seguí (el panel es opcional; si no lo pide, el cierre).
