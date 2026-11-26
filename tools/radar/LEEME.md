# Radar

La extensión de Chrome de los outliers. Mientras se navega YouTube, marca en cada miniatura cuántas
veces le ganó el video a su propio canal, y con **Solo outliers** deja a la vista solo los de 3x o
más. Lo que se encuentra con Radar se guarda como ficha con `investigar-yt-tema`, en modo links
(«guardá estos outliers: <links>»).

**Versión 0.6.1** (la de `manifest.json`).

## Instalación, una vez por máquina

1. Abrir Chrome en el perfil donde está iniciada la cuenta de YouTube con la que se investiga. Rinde
   más una cuenta aparte que solo mira y le da «me gusta» a contenido de tu tema: el inicio de
   YouTube le muestra lo que está funcionando en tu nicho.
2. `chrome://extensions` → prender **Modo de desarrollador** (arriba a la derecha) → **Cargar
   descomprimida** → elegir esta carpeta, `tools/radar/` (la que tiene `manifest.json`).
3. F5 en la pestaña de YouTube. Abajo a la izquierda aparece «Radar 0.6.1 · calcula en tu navegador».

Chrome lee la extensión desde esta carpeta. Si el repositorio cambia de lugar, hay que volver a
cargarla. Funciona igual en macOS y en Windows.

## Qué muestra

| Dónde | Qué |
|---|---|
| Cada miniatura | Arriba a la izquierda, el múltiplo contra su canal (`4,3x`) y las vistas por hora (`/h`). Desde 2x, con 5.000 vistas o más, lleva color, y el color sube con el número: azul de 2x a 3x, violeta de 3x a 5x, magenta de 5x a 10x, rojo desde 10x. La píldora va de ese color y la miniatura lleva un recuadro igual, más grueso cuanto más alto. Lo demás se apaga (oscuro y en blanco y negro) y vuelve entero con el mouse encima: lo que no llegó a 2x, lo que no se puede medir (menos de 5.000 vistas, vivos, Shorts) y lo que se está midiendo. Lo que no se pudo medir por una falla queda prendido |
| La página de un video | Vistas exactas, vistas por hora, el múltiplo, interacción, fecha y hora, me gusta, comentarios, duración, categoría, las etiquetas (con «Copiar»), el largo del título y de la descripción, y cuántas vistas sumó desde la última visita |
| La página de un canal | Lo normal del canal (lo que junta un video suyo a las 3 semanas), cada cuántos días sube, cuántos le ganaron 3x a su época, sus 5 outliers y las etiquetas del canal |
| Una búsqueda | El video típico, cuántos salieron en el último mes y los outliers de la búsqueda |
| **Solo outliers** (el botón blanco de abajo, al lado del menú de YouTube) | Tapa la página y deja solo los outliers, del más alto al más bajo: los de 3x o más, la misma vara de los paneles. En el inicio, una búsqueda, las suscripciones o una lista, mide todo lo que YouTube cargó y «Buscar más» pide lo que sigue. En un canal salen de su lista entera (hasta 120 largos; «Buscar más» suma 90). Queda prendido al navegar y en las otras pestañas hasta «Ver todo». En la página de un video no aparece |

## Cómo calcula

- **Vistas por hora** = vistas / horas desde que salió. En las miniaturas YouTube da la edad en días
  («hace 3 días»), por eso va con `~`: es aproximado. En el panel del video es exacto.
- **El múltiplo** = las vistas ajustadas por edad, contra la mediana de los 15 videos del canal más
  cercanos en el tiempo, la misma cuenta que `tools/outliers/`. La lista sale de la pestaña «Videos»
  del canal (30 por pedido, hasta 120) y se guarda 3 días por canal.
- **Interacción** = (me gusta + comentarios) / vistas.
- **El color** se decide con el número que se lee: lo que dice «10x» va en rojo; «9,9x», en magenta.
- **Outlier**, para los paneles, es desde 3x: del violeta para arriba. Radar no lee `config.json`:
  si la vara del estudio cambia, se cambia también `VARA` en `radar.js`.

Si ninguna miniatura trae múltiplo y el detalle dice «la página del canal vino sin datos», YouTube
cambió cómo manda los datos de la página. Radar lee los dos formatos vistos hasta ahora: el de
siempre (`var ytInitialData = {…}`) y el bloque aparte que YouTube prueba con algunos visitantes
(`<script id="yt-initial-data">`).

Todo sale de lo que YouTube muestra en la página. No tiene lo que pediría una base de datos propia:
las vistas por hora «de ahora» de cualquier video (solo el historial de los videos abiertos dos
veces), el volumen de búsqueda de cada palabra, el mejor horario para publicar, rankings, alertas de
competidores ni nada de IA.

## Qué lee y adónde habla

Corre solo en `https://www.youtube.com/*` y pide dos permisos: `storage` y `unlimitedStorage`.

- **El DOM de YouTube:** las miniaturas y los paneles de la página abierta.
- **Las páginas de YouTube:** la pestaña «Videos» de cada canal, la página de cada video y el oEmbed
  (`/oembed`). También la API interna de YouTube (InnerTube, `/youtubei/v1/browse`) para pedir «ver
  más» de un canal. Todo con las cookies de la sesión iniciada; el oEmbed va sin cookies.
- **Ningún otro servidor.** La cuenta se hace en el navegador. Guarda en el almacenamiento local de
  la extensión (`chrome.storage.local`) la lista de videos de cada canal, por 3 días, y las vistas de
  los videos que se abrieron, para decir cuántas sumaron desde la última visita.

No usa la API de YouTube ni el OAuth del canal, y no escribe nada en YouTube. No es un navegador
automatizado: corre en el Chrome de la persona mientras ella navega.

## Cómo se actualiza

1. Revisar la versión nueva antes de cargarla, sobre todo `manifest.json` (los permisos y los
   `matches`) y a qué direcciones llama `radar.js`.
2. Reemplazar `manifest.json`, `radar.js`, `radar.css`, `fuentes/` e `iconos/` por los nuevos.
3. En `chrome://extensions`, el botón de recargar de la extensión, y F5 en YouTube: una pestaña que
   ya estaba abierta sigue con la versión vieja.
4. Cambiar la versión en este archivo.

Las tipografías de `fuentes/` tienen su licencia: ver `fuentes/THIRD_PARTY.md`.
