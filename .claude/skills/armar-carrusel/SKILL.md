---
name: armar-carrusel
description: "Trigger: armá un carrusel de Instagram, carrusel para Instagram, pasá este video a un carrusel, láminas para un carrusel, /armar-carrusel. Arma un carrusel de Instagram de nueve láminas con los colores, las tipografías, el isotipo y el nombre de brand/brand.json —portada, desarrollo, preview del destino y pedido— y lo exporta a PNG de 1080x1350 a escala 2 (2160x2700). Lo deja como borrador en workspace/carruseles/<fecha>-<slug>/; no lo publica. NO es un post de LinkedIn (crear-post-linkedin), ni un reel (generar-ig-reel), ni la presentación de un video (armar-presentacion-yt)."
license: MIT
metadata:
  author: australis-ai
  version: "1.0"
---

# Armar un carrusel de Instagram

Convertís un tema en nueve láminas que frenan el scroll, sostienen el swipe y terminan en una sola
acción hacia algo real y propio. Sale un boceto terminado: el HTML, nueve PNG y su estado. La
persona lo revisa y lo sube a mano.

Lo que ya existe y no se repite acá:

- **La voz, el avatar y los canales** de la persona: `brand/voz.md`, `brand/avatar.md`,
  `brand/canales.md` (los ángulos con su palabra y a dónde llevás a la gente) y `brand/perfil.md`.
- **La marca** (colores, tipografías, isotipo y nombre): `brand/brand.json`. `exportar.py` la aplica
  en cada corrida; el HTML no lleva ningún valor de marca escrito.
- **Los íconos y los logos**: `brand/assets/iconos.svg` y `brand/assets/logos.svg`.
- **El molde**: `plantilla.html`, en esta carpeta.

Si un archivo de `brand/` está sin completar (`status: template`), seguí con lo que haya, no lo
completes con suposiciones, y decí en una línea cuál falta y que se completa con `/arranque`.

## Qué necesita

Playwright para Python con su Chromium (viene con las dependencias del estudio;
`python -m playwright install chromium` si falta el navegador). Las tipografías del tema de partida
las baja el navegador de Google Fonts al exportar: hace falta red. Una tipografía propia con su
archivo en `brand/fonts/` viaja embebida.

## Antes de empezar

Leé `brand/reglas.md`: las reglas marcadas `[carrusel]` o `[todo]` valen para esta capacidad, y si
una choca con lo que dice esta skill, gana la regla; si choca con un pedido puntual de la persona,
gana el pedido.

## Con qué se arranca

Un tema, un video propio o una idea. Antes de escribir, el brief tiene que tener las cinco cosas
de la tabla. Lo que falte, se pregunta en un solo mensaje y se espera.

| Del brief | Regla |
|---|---|
| **Tema** | Una idea por pieza. Si tiene dos, son dos carruseles |
| **Avatar** | Uno solo por pieza, de `brand/avatar.md`. Nunca mezclar dos públicos |
| **Gancho** | Anclado en algo real: una herramienta, un caso, una noticia, una tensión del avatar. Nunca una promesa de plata |
| **Destino** | Uno de los lugares a los que la persona lleva a la gente (`brand/canales.md`, «A dónde llevás a la gente»): un video del canal (título verificado), su lista de correo o un recurso propio que exista. Si no hay destino real, se para y se avisa |
| **Acción** | Una sola: comentar una PALABRA, la de un ángulo de `brand/canales.md` («Ángulos»), cuya respuesta automática ya existe y manda el destino por mensaje directo |

La vara de éxito son los **comentarios con la palabra**, cada uno una persona que pidió el destino,
no el alcance ni los likes. Un carrusel que viraliza con un gancho vacío y no trae una sola
conversación no sirvió.

## Pasos

Todos los comandos se corren desde la raíz del repositorio.

1. **Armá el brief** y mostralo en cinco líneas. No escribas láminas hasta tener el visto bueno.
2. **Buscá los datos.** Todo número, caso o nombre sale de `brand/` (los casos, sin nombres, de
   `brand/casos.md`), de `workspace/conversaciones/` o de una fuente que la persona dé. Lo que no
   aparece no va; si una lámina lo necesitaba, cambia de variante. Si no hay a quién preguntarle, el
   dato va como `[PENDIENTE DE CONFIRMAR: …]` y el export se frena solo.
3. **Escribí las nueve láminas** con este arco:

   | Lámina | Función |
   |---|---|
   | 1 · Portada | El gancho. Pregunta o tensión anclada en algo real. Es la lámina que más trabajo lleva |
   | 2 a 6 · Desarrollo | Una idea por lámina. Contexto real: qué pasa, por qué, cómo era, qué cambia |
   | 7 · Pregunta abierta | Plantea lo que el destino resuelve, sin resolverlo. Lleva "Seguí →" |
   | 8 · Preview del destino | Qué es y qué se resuelve ahí, antes de pedir nada |
   | 9 · Pedido | La acción y nada más. Sin desarrollo, sin un segundo pedido |

   Si el destino es un video: el carrusel da contexto, no la respuesta. Deja más preguntas que
   respuestas; el video las cierra, con el cómo completo.
4. **Copiá `plantilla.html`** a `workspace/carruseles/<AAAA-MM-DD>-<slug>/carrusel.html` (`<slug>` en
   minúsculas, sin tildes, con guiones, hasta cuatro palabras). Completá cada marcador entre llaves
   dobles. En cada lámina de desarrollo elegí la variante que pide lo que dice (cifra, contraste,
   pasos, fichas o texto) y reemplazala; no apiles dos. Borrá el comentario de instrucciones del
   `<head>` y cada `bloque:X` sin contenido, de la apertura al cierre. Las marcas del tema, el
   `<img id="isotipo">` y los `<span class="firma-nombre">` quedan como vienen: los llena
   `exportar.py`.
5. **Pegá en el sprite** solo los `<symbol>` que usás, copiados de `brand/assets/logos.svg` (`l-*`, el
   logo de la herramienta del tema en la portada, si la persona lo confirma; cada logo es una marca
   de su dueño) y de `brand/assets/iconos.svg` (`i-*`, las fichas). Un logo que no está se suma con
   `node .claude/skills/armar-presentacion-yt/assets/traer-logos.js <marca>`. Para la miniatura del
   video destino:

   ```bash
   curl -s -o workspace/carruseles/<AAAA-MM-DD>-<slug>/miniatura.jpg https://i.ytimg.com/vi/<videoId>/maxresdefault.jpg
   ```

   y el marcador de la miniatura es `miniatura.jpg`. Sin video, se borra el bloque.
6. **Exportá:**

   ```bash
   python .claude/skills/armar-carrusel/exportar.py workspace/carruseles/<AAAA-MM-DD>-<slug>/carrusel.html
   ```

   Aplica la marca de `brand/brand.json`, deja `01.png` a `09.png` de 2160x2700 al lado del HTML y
   lista las láminas donde el texto se sale de la lámina, entra en el margen inferior o pisa el
   encabezado o el "Deslizá/Seguí" (mide contra la lámina de 1080x1350, no contra `.cuerpo`).
   Códigos: `0` listo; `1` error, una medida incorrecta o un desborde (se corrige el texto y se
   vuelve a correr); `2` quedaron marcadores o datos sin confirmar y no se generó nada; `3` falta
   Playwright o su Chromium. Avisa si la marca no tiene isotipo o nombre: la firma sale con lo que
   haya. Después del export el HTML trae la marca embebida (tipografías propias e isotipo en base64):
   no se vuelve a leer entero.
7. **Mirá las PNG** con Read: como mínimo la portada, una de desarrollo y la del pedido. Nada cortado,
   un solo énfasis por lámina, texto legible en dos segundos.
8. **Escribí `carrusel.json`** en la misma carpeta:

   ```json
   {
     "tipo": "carrusel",
     "titulo": "…",
     "estado": "borrador",
     "creado_en": "AAAA-MM-DDTHH:MM:SS-03:00",
     "tema": "…",
     "avatar": "…",
     "gancho": "…",
     "destino": {"tipo": "video | lista | recurso", "titulo": "…", "url": "…"},
     "accion": "…",
     "palabra": "…",
     "angulo": "…",
     "laminas": ["01.png", "…", "09.png"],
     "pendientes": []
   }
   ```

   `creado_en` sale de
   `python -c "import datetime as d; print(d.datetime.now().astimezone().isoformat(timespec='seconds'))"`.

## Dónde se decide

| Situación | Qué se hace |
|---|---|
| El destino es un video propio | Default. Título verificado (oEmbed: `curl -s "https://www.youtube.com/oembed?url=https://youtu.be/<videoId>&format=json"`); miniatura real en la lámina 8 |
| El destino es la lista de correo o un recurso propio | Válido si existe: se nombra qué recibe quien comenta. Si no existe todavía, no hay carrusel |
| No hay destino real, o es humo ("el prompt para…", una promesa sin nada detrás) | Se para y se avisa. No se arma |
| La acción | Una sola: comentar la PALABRA. La lámina 9 dice "Comentá PALABRA y te mando <el recurso> por mensaje directo" |
| La PALABRA | La de un ángulo de `brand/canales.md`, en mayúsculas, ligada al destino. Es la misma en la lámina 9, en el pie del post y en la respuesta automática. Una palabra entra recién cuando su respuesta automática ya existe; si ningún ángulo tiene una, se le pregunta a la persona qué pide la lámina 9, y la lámina no promete un mensaje que nadie manda |
| El tema es una noticia | Sirve de gancho solo si el destino da la salida concreta sobre esa misma noticia |
| Falta un número que la lámina pedía | Se cambia de variante (texto o contraste). Nunca se inventa |
| Cambió la marca y el carrusel ya está hecho | Se vuelve a correr `exportar.py`: aplica la marca nueva y rehace las PNG |

## Antes de entregar

Con Grep sobre `carrusel.html`, cada búsqueda tiene que dar vacío:

- marcadores sin completar: `\{\{[^}]*\}\}`
- promesas de plata o urgencia: `factur|ganar dinero|escal[aá] tu negocio|urgente|[uú]ltimo momento`
- buzzwords: `transformaci[oó]n digital|revolucion|potenci(a|ar)|sinergia|disruptiv|game.?changer`
- el em dash, en el texto de las láminas: `—`
- las palabras que prohíbe `brand/voz.md`

- [ ] El destino es real, propio y se nombra en la lámina 8.
- [ ] La lámina 9 pide una sola cosa: comentar la PALABRA, la misma de `carrusel.json`.
- [ ] El gancho nombra algo real y no promete plata.
- [ ] Un solo avatar; una idea por lámina; nueve láminas.
- [ ] Cada número y caso tiene fuente en `brand/`, en las conversaciones o en lo que dio la persona.
- [ ] La voz de `brand/voz.md`, sin em dash, sin preguntas retóricas vacías.
- [ ] Nueve PNG de 2160x2700 y el export sin desbordes.

## Cómo se entrega

La ruta de la carpeta, el gancho, el destino y la palabra, y a la vista lo que quedó pendiente de
confirmar. Si la palabra todavía no tiene respuesta automática, se dice: hay que armarla antes de
publicar. No abras el archivo ni subas nada.

## Nunca

- **Publicar.** Las PNG se suben a mano; esta capacidad no llama a ninguna API ni programa nada.
- Prometer plata en ninguna lámina, ni usar urgencia falsa.
- Mandar a un destino que no existe o que no es propio.
- Pedir una palabra cuya respuesta automática no existe sin decirlo.
- Dos acciones en la lámina 9, o desarrollo en la lámina 9.
- Escribir un color, una tipografía, el isotipo o el nombre en el HTML: salen de `brand/brand.json`.
