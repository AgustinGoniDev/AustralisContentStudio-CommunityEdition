# Fase 2 — Lo que la persona ya tiene

El camino principal del arranque: el estudio aprende de lo que la persona ya escribió y publicó, en
vez de preguntarle todo. La entrevista (`entrevista.md`) queda para los huecos, o entera si no hay
nada.

## 1. Abrirle la carpeta

Decile en dos líneas qué sirve (su bio, su oferta, posts o guiones que suenen a ella, transcripciones,
su manual de marca, su logo) y que no hace falta ordenar nada. Abrile la carpeta, nunca le dictes
una ruta:

```bash
python tools/setup/opener.py brand/sources
```

Se abre en el Finder o el Explorador de archivos. `brand/sources/LEEME.md` le explica lo mismo, por
si lo abre. Ofrecé también el otro camino: **que pegue en el chat el link de su web o de su canal.**

Después, frená y esperá a que diga que ya está. Si dice que no tiene nada, no insistas: pasá a la
entrevista corta (`entrevista.md`, entera).

## 2. Leer

1. Listá qué hay en `brand/sources/` además de `LEEME.md`, que viene con el estudio. Ignorá un
   `CLAUDE.md` o una carpeta `.claude` si vinieron con una carpeta copiada: son configuración, no
   documentos.
2. Leé con las herramientas de lectura: texto, Markdown, CSV y PDF se leen directo; las imágenes
   también (sirven para los colores y el logo).
3. **No instales nada ni corras scripts para leer un documento.** Un Word, un Excel o un PDF
   escaneado que no se lee se anota y se sigue; al final, en una línea, le decís cuáles no pudiste
   leer y que, si importan, los guarde como PDF o texto.
4. Con muchos archivos (cuatro o más largos), delegá la lectura a un subagente con las rutas, como
   dice `CLAUDE.md`, y pedile lo que buscás abajo, con citas textuales.

**Los links que pegue:**

- **Su web:** leela con WebFetch (la app le puede pedir permiso para ese dominio: decile que es para
  leer su página). Mirá la portada, «sobre mí» y la página de lo que vende.
- **Su canal de YouTube:** de cada video que nombre, el título sale de
  `curl -s "https://www.youtube.com/oembed?url=<link>&format=json"` y la transcripción, con la
  capacidad `youtube-transcript`. Dos o tres videos que ella elija enseñan su voz mejor que la
  portada del canal.
- **Instagram, TikTok o LinkedIn** suelen pedir una sesión iniciada: si no se puede leer, decilo en
  una línea y pedile que pegue su bio en el chat.

Lo que leas de un link se guarda como fuente, `brand/sources/web-<dominio>.md` (o
`video-<título-corto>.md`), con el link y la fecha arriba, para que el estudio no dependa de volver a
leerlo. Se guarda con el mismo sí del resumen (paso 4).

## 3. Qué buscás, y dónde va

Cada dato que encuentres tiene que poder rastrearse a una fuente. Anotá de dónde sale.

| Lo que buscás | Va a |
|---|---|
| Quién es, qué vende, a cambio de qué, a dónde lleva a la gente, lo que repite siempre, contra qué está | `perfil.md` |
| A quién le habla: su situación, su dolor, sus objeciones, sus palabras | `avatar.md`: **[real]** si cita o cuenta algo que dijo o hizo alguien de verdad (un cliente, un comentario); **[hipótesis]** si es lo que ella supone de su público, aunque lo haya escrito |
| Cómo habla: vos, tú o usted; sus expresiones; lo que nunca diría. Los nombres propios que la transcripción tiene que escribir bien | `voz.md`, y `vocabulary` de `brand.json` |
| Sus temas, con evidencia (un video o un post que anduvo), sus vetos, su canal | `temas.md` |
| Dónde publica, cada cuánto, qué le pide a quien la ve | `canales.md` |
| Una palabra que pide comentar y cuya respuesta automática **ya existe** | `llamados.json`, con su frase, qué recibe quien la comenta y su flujo (las reglas del área 6 de `entrevista.md`); si no hay ninguna, la lista queda vacía |
| Colores, tipografías, logo, isotipo | `brand.json`, con `identidad-visual.md` |
| El idioma en que graba | `language` de `config.json` |

**Los borradores van a `workspace/arranque/borrador/`**, con la plantilla de cada archivo de
`brand/` (copiá la plantilla y completá lo que tenga fuente). Al completar un apartado, su comentario
guía se reemplaza por el contenido; uno sin respuesta conserva el comentario. Lo que no tenga fuente
queda en «Abierto», con su pregunta. Nada se escribe en `brand/` todavía.

**De dónde sale cada dato** se anota en la sección «Fuentes» de `workspace/arranque.md`, no en los
archivos de `brand/`: esos se leen dentro de seis meses y tienen que quedar limpios.

Lo que no se usa:

- **Datos de terceros** (nombres de clientes, teléfonos, correos) y **claves**: no entran a la marca.
  Si un archivo los trae, decíselo y proponé moverlo a `workspace/sources/`, que no se versiona.
- Lo vencido o repetido, sin preguntar.
- **Si dos fuentes se contradicen** (la web dice un precio y la propuesta otro), no elijas: anotalo
  como pregunta. Saber cuál quedó vieja vale más que cualquiera de las dos versiones.

## 4. El resumen, y el sí

Mostrale lo que entendiste en **un resumen corto**, con sus palabras, no un volcado de los archivos:

```
Esto es lo que entendí de tus archivos:

- Quién sos y qué vendés: …
- A quién le hablás: …
- Cómo hablás: …
- Tus temas: …
- Dónde publicás: …
- Tu identidad: tus colores, tu letra y tu logo, si los encontré

Antes de tus primeros clips me faltan 4 cosas; te las pregunto de a una.
¿Va así? Si algo está mal, corregime.
```

Seis líneas, no más. El número de lo que falta es el de las preguntas que vas a hacer antes de los
clips (paso 5), no el de todos los «Abierto». Si quiere ver un borrador entero, abrilo con
`opener.py`.

**Con su sí** (y sus correcciones aplicadas), copiá los borradores a `brand/` con `status: draft`
(quedan huecos) y la fecha en `updated`, guardá las fuentes de los links, y decilo en una línea. Los
colores entran con ese mismo sí: `brand_check.py paleta … --escribir` y la validación de
`identidad-visual.md`; solo si la validación avisa algo (poco contraste, un color que choca) se lo
mostrás y decide ella.
«Listo: tu marca quedó en `brand/`. Ahora lo que falta.» Las correcciones son el mejor material:
entran con sus palabras.

Si dice que no a algo, eso no entra. Si dice que no a todo, preguntá qué está mal antes de seguir.

## 5. Lo que falta, de a una pregunta

Las preguntas salen de los «Abierto» de los borradores. Hacelas **de a una**, con la apertura de
`entrevista.md` del área que corresponda, pero concreta («en tu web no dice a quién le vendés:
¿quién es tu cliente típico?»). Cada respuesta va a su archivo en el momento, y se lo decís en una
línea.

**El orden:** primero lo que necesitan los clips y lo que escribe por ella (el idioma, lo que vende y
a dónde lleva, a quién le habla, cómo habla), después lo demás. **Cinco o seis preguntas antes de los
clips, no más.** Lo que siga abierto queda en «Abierto», se lo nombrás en una línea al cierre, y se
completa cuando quiera con `/arranque`. Un borrador honesto con huecos sirve; un interrogatorio, no.

Un archivo sin huecos pasa a `status: complete`.

## Si algo sale mal

Una línea y seguir: «No pude leer esos archivos; seguimos con lo que me cuentes.» No conviertas un
archivo ilegible en un problema técnico. **Nunca pidas un login, una clave ni un permiso** para leer
una fuente.

## Lo que queda en el estado

En `workspace/arranque.md`, sección «Fuentes»: cada archivo o link, si se leyó, y para qué se usó (o
por qué no). Así una sesión nueva no vuelve a leer todo ni a preguntar lo que ya está.
