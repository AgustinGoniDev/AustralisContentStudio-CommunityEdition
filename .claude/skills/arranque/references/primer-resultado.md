# Fase 2 — El primer resultado: clips de un video propio

El cierre del arranque es algo que la persona puede publicar: clips verticales de un video suyo, con
sus colores, su marca de agua y su llamado. No hace falta ninguna conexión ni ninguna clave.

**Antes de empezar, el chequeo tiene que dar LISTO o CON AVISOS.** Si dio BLOQUEADO por algo que
usan los clips (ffmpeg, sus filtros, las dependencias de Python), esta fase espera.

## 1. El video

Preguntá, de a una cosa:

1. **¿Tenés a mano un video largo tuyo?** Para la primera vez conviene uno de diez a veinte minutos:
   alcanza para sacar varios clips y no hace esperar. Que sea **sin subtítulos quemados**: la
   grabación original o la vertical que se hace a la par, no el video ya editado (ver
   `sacar-clips`, «De qué archivo se sacan»).
2. **¿Dónde guarda las grabaciones tu programa de grabación?** Si las guarda siempre en la misma
   carpeta, ofrecé anotarla en `folders.recordings` de `config.json` (y la de las verticales en
   `folders.clips_source`, si las graba aparte). Revisá que la carpeta exista.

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

## 3. Montar

Seguí `armar-clips`: el comando con `--palabras` apuntando a `palabras_medium.json` y la salida en la
carpeta del slug. La entrega es la de `armar-clips`, «La entrega»: la ruta y la duración de cada
clip, la palabra del llamado, si lleva música, y dos cuadros de cada clip mirados con Read.

## 4. La primera ronda

Preguntale qué cambiaría. Lo que diga va a uno de tres lugares, siempre con su sí:

- **Algo de la marca** (un color, la marca de agua): `brand/brand.json`, se valida con
  `python tools/setup/brand_check.py` y se vuelve a montar. Solo se rehacen los clips que cambian.
- **Una regla para los clips que vienen** («el título nunca pasa de seis palabras»): una línea en
  `brand/reglas.md`, con `[clips]` adelante.
- **Una palabra que la transcripción escribe mal**: `brand/glosario.json`.

Una sola ronda. Si quiere seguir afinando, ya está usando el estudio: el arranque terminó.

Marcá la fase 2 en `workspace/arranque.md` y pasá al cierre.
