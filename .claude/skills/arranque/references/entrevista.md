# La entrevista

Tiene dos usos:

- **Entera, si la persona no tiene archivos ni links** (fase 2 de `SKILL.md`). Es corta a propósito:
  la apertura de cada área y solo las repreguntas que la respuesta no cubrió. Cada archivo se escribe
  al cerrar su área, con lo que dijo: eso ya es su sí.
- **Como banco de preguntas para los huecos**, cuando el borrador salió de sus archivos
  (`fuentes.md`, paso 5): se toma la pregunta del área que falta y se la vuelve concreta con lo que ya
  se leyó.

Seis áreas, cada una con su archivo. El orden es una sugerencia, no un riel. Cada pregunta de abajo
se hace sola, y la siguiente espera la respuesta.

Cada área tiene una **apertura**, las **repreguntas** que suelen hacer falta (no todas: las que la
respuesta no haya cubierto), **lo que buscás** y **cómo se escribe**.

---

## 1. Quién sos y qué vendés → `brand/perfil.md`

**Apertura:** Contame quién sos y qué vendés, como se lo contarías a alguien que recién conocés.

Repreguntas:

- ¿Qué te compran exactamente? ¿Un servicio, un producto, tu tiempo?
- Cuando alguien te ve en un video, ¿a dónde querés que vaya después? ¿Tu web, un mensaje, una
  llamada, tu lista de correo?
- Cuando alguien te elige a vos y no a otro, ¿por qué te elige?
- ¿Qué es eso que les repetís siempre a tus clientes, o a la gente que te sigue?
- ¿Contra qué estás? ¿Qué creencia o qué costumbre de tu rubro te parece equivocada?
- ¿Das el cómo completo en tu contenido, o te guardás una parte?
- ¿Qué de tu vida entra en tu contenido, y qué no entra nunca?
- ¿Qué contenido no harías nunca, aunque funcionara?
- ¿En qué idioma grabás?

**Lo que buscás:** qué vende, a cambio de qué y a dónde lleva; de tres a seis ideas que repite
(son el contorno de todo lo que va a producir); su postura. Si contesta con una categoría («hago
marketing»), pedile el último trabajo que entregó.

**Cómo se escribe:** cada respuesta va a su apartado de la plantilla («Lo que repetís siempre» es
una lista numerada, una idea por línea, con sus palabras). El idioma va a `language` de
`config.json` (código ISO 639-1: `es`, `en`, `pt`), que es el que usa la transcripción.

---

## 2. A quién le hablás → `brand/avatar.md`

**Apertura:** Pensá en la persona que más querés que te vea. ¿Quién es, y en qué situación está
cuando te encuentra?

Repreguntas:

- ¿Qué le pasa todos los días que le molesta y reconoce enseguida? (el síntoma)
- ¿Y qué hay debajo de eso, que todavía no ve? (el problema de fondo)
- ¿Qué probó antes de llegar a vos, y por qué no le funcionó?
- Sabe que lo necesita: ¿por qué no te compra todavía?
- ¿Cuál es el día en que dice «no puedo más»? Contame uno que hayas visto.
- ¿Cuánto le cuesta seguir así? En plata, en horas o en clientes.
- Una palabra que vos usás y tu público dice distinto: ¿cuál es?
- ¿Qué palabras lo espantan, o atraen a la gente equivocada?
- ¿Qué escribe en el buscador cuando tiene el problema?

**Lo que buscás:** la situación concreta en la que alguien se vuelve su público, no un dato
demográfico. «Dueños de 30 a 50» no sirve; «el que ya paga la herramienta y sigue haciendo todo a
mano», sí. El público que **no** le sirve suele decir más que el ideal: no lo saltees.

**Cómo se escribe:** cada afirmación lleva **[real]** (la escuchó de alguien de verdad: una llamada,
un mensaje, un comentario) o **[hipótesis]** (la supone). Si cita a alguien, la cita va sin nombre.
La tabla «Tu palabra, su palabra» se llena solo con pares que la persona dijo.

---

## 3. Tu voz → `brand/voz.md`

**Apertura:** ¿Cómo hablás cuando grabás? Si alguien te escucha sin verte, ¿qué te delata?

Repreguntas:

- ¿Vos, tú o usted? ¿Hablás en primera persona, o en nombre de un equipo?
- ¿Qué palabras o expresiones son tuyas?
- ¿Qué palabra no querés ver nunca en un texto tuyo?
- ¿Qué te da vergüenza leer en un texto que supuestamente escribiste vos?
- ¿Cómo no arrancás y cómo no cerrás nunca una pieza?
- ¿Cambia tu forma de hablar entre YouTube, Instagram, LinkedIn o un mail?
- ¿Qué nombres propios o términos decís seguido que una transcripción automática podría escribir
  mal? Tu nombre, tu marca, tus herramientas.

Si la persona tiene un texto suyo que suene a ella (un post, un guion, un mail), pedíselo: un
ejemplo propio enseña la voz mejor que cualquier descripción.

**Lo que buscás:** reglas que se puedan seguir al escribir, con un ejemplo de sí y otro de no.
«Cercano y profesional» no se puede seguir; «vos, nunca usted; "plata", no "dinero"», sí.

**Cómo se escribe:** las reglas en su apartado, con el ejemplo de sí y de no tal cual lo dijo. Los
nombres propios y términos van, separados por comas, a `vocabulary` de `brand/brand.json`: es lo
que la transcripción fina le pasa a Whisper. Si la persona ya sabe cómo los escribe mal Whisper
(«clod» por «Claude»), cada par va también a `brand/glosario.json`
(`{"entradas": [{"dice": "...", "va": "..."}]}`), que corrige solo en cada transcripción. Los dos
pares de ejemplo que trae el glosario se dejan solo si le sirven.

---

## 4. Tus temas → `brand/temas.md`

**Apertura:** ¿De qué temas hablás? Empezá por los que ya te funcionaron: un video, un post, algo
que te trajo gente.

Repreguntas, por tema:

- ¿Qué pasó con eso? ¿Vistas, mensajes, un cliente?
- ¿Cómo lo buscaría alguien que no te conoce? ¿Y en inglés?
- ¿Qué títulos o formatos de ese tema anduvieron, y cuáles no?

Y después:

- ¿Hay temas que traen vistas pero la gente equivocada?
- ¿Hay herramientas o promesas de las que no querés hablar nunca?
- ¿Tenés canal de YouTube? Pasame el enlace o el @usuario.
- ¿Cuántas piezas hacés de un tema antes de cambiarlo?

**Lo que buscás:** los temas con su evidencia, las claves con que se buscan y los vetos. Las claves
son **frases**, no palabras sueltas: la búsqueda compara como parte del título, y una palabra corta
aparece adentro de otras. Si propone una clave corta, explicale por qué y pedile una frase.

**Cómo se escribe:** un apartado por tema, del que más funcionó al que menos, con el bloque de la
plantilla. Un tema sin evidencia va igual, marcado **[hipótesis]**. Los vetos van a la tabla con su
porqué. Sin canal, va a «Abierto».

---

## 5. Identidad visual → `brand/brand.json`

Seguí `identidad-visual.md`. Cubre el nombre de la marca, los colores, la tipografía, el logo y la
marca de agua de los clips, y cierra con la validación.

---

## 6. Canales y cadencia → `brand/canales.md`

**Apertura:** ¿Dónde publicás hoy, y qué trabajo hace cada canal? Por ejemplo, uno trae gente nueva,
otro hace que confíen, otro hace que te escriban.

Repreguntas:

- ¿Qué querés conseguir con el contenido? ¿Ventas, conversaciones, suscriptores? ¿Qué cuenta como
  uno?
- ¿Cada cuánto publicás en cada canal, y qué días?
- ¿Hay algún canal en pausa?
- ¿A dónde llevás a la gente? Un link, una lista, tu web.
- ¿Qué le pedís a quien te ve, en cada canal?
- Cuando alguien ve uno de tus clips, ¿qué querés que haga? Si comenta una palabra, ¿tenés armada
  una respuesta automática que le mande algo?
- ¿Hay un tema que sabés que te trae clientes, porque te lo dijeron?
- ¿Qué número mirás para saber si algo funcionó, y cuándo lo mirás?
- ¿Dónde programás o publicás? ¿A mano, con alguna herramienta?
- ¿En qué zona horaria estás?

**Lo que buscás:** qué trabajo hace cada canal, la cadencia y el pedido. Lo que dice sobre cadencia
y días lo van a leer las capacidades que planifican la semana: que sea concreto.

**Cómo se escribe:**

- La tabla de canales y la del pedido, con sus palabras. En la fila de YouTube, si lo dijo, cuántos
  videos de cada rama (outlier y servicio). Un ángulo sin conversaciones que lo respalden va marcado
  **[hipótesis]**; cada ángulo va con el formato del comentario de la plantilla (su palabra, su idea,
  su video de destino), y lo que no sepa de él queda en «Abierto».
- **El llamado de los clips va a `brand/llamados.json`, y solo con una respuesta que ya existe.** El
  catálogo trae una palabra de ejemplo (`VIDEO`). Si la persona tiene armada la respuesta automática
  de una palabra, esa palabra entra con su `frase` (que la nombra tal cual, en mayúsculas), qué
  `recibe` quien la comenta y su `flujo`, y pasa a `por_defecto`. Si no tiene ninguna, la lista
  `llamados` queda vacía y los clips cierran sin llamado: **una palabra que nadie contesta es una
  promesa rota**. Después, `python tools/clips/llamados.py` valida el catálogo.
- La zona horaria va a `timezone` de `config.json` (formato IANA: `America/Mexico_City`,
  `Europe/Madrid`).
- Una regla de producción que aparezca («ningún video pasa de quince minutos») no va acá: se le
  ofrece sumarla a `brand/reglas.md`, con el destino entre corchetes.

---

## Cómo se escribe cada archivo

Al cerrar el área, escribilo y decilo en una línea («Listo: tu perfil quedó en `brand/perfil.md`»).

- **El encabezado:** `status: complete` si se completó todo; `status: draft` si quedó algún
  apartado en «Abierto» o el área se cortó. `updated:` con la fecha del día (`AAAA-MM-DD`).
- **La plantilla manda:** se conservan los encabezados en su orden. Al completar un apartado, su
  comentario guía se reemplaza por el contenido. Un apartado sin respuesta se deja con su
  encabezado, y el hueco va a «Abierto».
- **Sus palabras.** Frases cortas, sin adornos, en registro neutro: es un documento que alguien va a
  leer dentro de seis meses. Las citas textuales van entre comillas.
- **Nada que no haya dicho.** Si para completar un apartado tenés que suponer, es un «Abierto».

Después, anotá el archivo en «Borradores» de `workspace/arranque.md` y escribí la próxima
pregunta en «Dónde retomar».

## Calibrar la profundidad

Leé a la persona. Si contesta corto, quiere terminar: sacá lo esencial de cada área y seguí. Si se
extiende, está pensando en voz alta, y ahí está el mejor material: dejala.

**Mejor cinco archivos honestos que seis rellenados.**
