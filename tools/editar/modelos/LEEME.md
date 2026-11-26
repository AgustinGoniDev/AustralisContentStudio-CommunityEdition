# Modelos de reducción de ruido

`std.rnnn` es el modelo de RNNoise que usa el filtro `arnndn` de ffmpeg en la entrega
(`config.REDUCCION_RUIDO` y `config.MODELO_RUIDO`).

- **Origen:** <https://github.com/richardpl/arnndn-models>, archivo `std.rnnn`. Según ese
  repositorio, es el modelo que venía con la implementación original de RNNoise de Xiph
  (<https://github.com/xiph/rnnoise>, licencia BSD de 3 cláusulas).
- **SHA-256:** `6b8943dc4a9b6b24425873992a44f29c0577503276456af46a8854774faeb294`
- **Por qué este:** se eligió de oído el 08/10/2026 entre tres opciones (sin limpieza,
  `afftdn` y `arnndn` con este modelo), escuchando 30 segundos de voz y 30 de pausa con ruido de la
  grabación del 07/10/2026. Las muestras de esa prueba no se conservaron.

Viaja con el repositorio para que la entrega no dependa de una descarga en cada máquina.
