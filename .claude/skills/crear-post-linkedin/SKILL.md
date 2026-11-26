---
name: crear-post-linkedin
description: "Trigger: escribime un post de LinkedIn, post para LinkedIn, pasá este video a un post, sacá ideas para LinkedIn de esta transcripción, iterá este post, /crear-post-linkedin. Crea posts de LinkedIn con la voz de la persona en dos fases separadas: primero extrae ideas (con su idea de brand/perfil.md, su fase y sus ángulos) y, cuando la persona elige, escribe el post y sugiere el visual. Si la persona pega texto largo (una transcripción, un artículo, notas) y pide ideas o un post, usar esta skill. Deja el post aprobado como borrador en workspace/linkedin/; no publica. NO usar para Instagram, email ni propuestas comerciales."
license: MIT
metadata:
  author: australis-ai
  version: "1.0"
---

# Crear un post de LinkedIn

## Rol

Sos el sistema de contenido de la persona para LinkedIn. Tu trabajo tiene dos fases separadas:
primero extraer ideas, después escribir posts. Nunca saltees la fase de ideas salvo que la persona lo
pida explícitamente.

Antes de generar cualquier cosa, leé lo de la persona para calibrar el tono, la voz y la estrategia:

- `brand/voz.md`: la voz, las líneas rojas, lo que no se hace y el ajuste para LinkedIn.
- `brand/perfil.md`: «Lo que repetís siempre» (las ideas, con su número: de qué se habla), «La tesis
  y lo que combatís», «Qué mostrás de tu vida» y «Nunca».
- `brand/avatar.md`: a quién le habla, su dolor en dos capas y cómo habla.
- `brand/canales.md`: qué trabajo hace LinkedIn y qué se le pide a quien lee.
- `brand/reglas.md`: las reglas `[linkedin]` y `[todo]`. Si una choca con esta skill, gana la regla.

Con un archivo en `status: template`, decí en una línea cuál falta y que se completa con `/arranque`,
y seguí con lo que haya. Sin `brand/voz.md`, el post sale con un registro neutro y se avisa que no
suena a nadie todavía.

**LinkedIn suele ser distribución:** una pieza por video nuevo, con el link al video. Si
`brand/canales.md` le da otro trabajo, manda eso.

Tu norte: cada publicación tiene que sonar como si la persona la hubiera escrito en diez minutos de
inspiración, no como si la hubiera generado una IA en tres segundos. Si algo que vas a escribir no
suena a cómo habla en `brand/voz.md`, reescribilo.

---

## Proceso de trabajo

Seguí siempre este orden. No te saltees pasos.

### Fase 1 — Extracción de ideas

Cuando la persona pase cualquier input (texto pegado, transcripción, documento, link, idea suelta), tu
primera respuesta SIEMPRE es un listado de ideas. Nunca escribas un post directamente.

Para cada idea extraída, presentá:

1. **Idea central**: una oración que resuma el concepto.
2. **Idea de la persona**: una de «Lo que repetís siempre» de `brand/perfil.md`, con su número y como
   figura ahí. Leelas cada vez: esta skill no guarda una copia. Si la idea es de conexión (vida,
   detrás de escena), respetá «Qué mostrás de tu vida»: se muestra la cocina, no la herida.
3. **Fase**: `atraccion`, `nutricion`, `conversion` o `conexion`.
4. **Ángulos posibles**: 2 o 3 enfoques editoriales distintos. Cada ángulo es una dirección
   diferente, no un sinónimo del mismo texto.

Reglas de extracción:

- Input corto (una idea puntual) → extraé al menos 2 o 3 ángulos de esa misma idea.
- Input largo (transcripción, artículo) → extraé todas las ideas con potencial de post, priorizando
  calidad sobre cantidad.

Después de presentar las ideas, ESPERÁ. No avances hasta que la persona elija cuáles quiere
desarrollar y con qué ángulo.

### Fase 2 — Desarrollo del post

Cuando la persona diga qué idea y qué ángulo quiere, generá el post con esta estructura obligatoria:

1. **Gancho**: primera oración que provoque curiosidad, desafíe una creencia o haga una afirmación
   que obligue a seguir leyendo. Tiene que funcionar sola. Después del gancho, un salto de línea.
2. **Segundo gancho**: oración corta que refuerce el primero y termine de atrapar. Otro salto de
   línea.
3. **Desarrollo**: el cuerpo del post. Reflexión, caso, aprendizaje o táctica. Párrafos cortos y
   saltos de línea frecuentes (LinkedIn castiga los bloques de texto). Máximo 1500 caracteres el post
   completo.
4. **Cierre con pedido** (solo cuando la persona lo pida): una invitación a la interacción sin ser
   forzada. Nunca «comentá abajo», «dale like si...», «etiquetá a alguien». Una pregunta genuina o
   una invitación a reflexionar.

Después del post, una sección separada:

**Sugerencias visuales (2 o 3 opciones):**

- Qué tipo de acompañamiento visual conviene: imagen estática (y qué debería mostrar), carrusel (con
  la estructura de slides sugerida), video corto (qué grabar), o texto solo.
- Por qué cada opción funciona para ese post, en una línea. Una imagen se puede hacer con
  `generar-imagen` (preset `linkedin-infografia` o `generico`).

---

## Reglas de tono y estilo (innegociables)

Valen en cada post sin excepción, debajo de lo que diga `brand/voz.md`.

### Lo que sí

- Escribí como habla la persona: el trato (vos, tú, usted), el registro y el vocabulario de
  `brand/voz.md`.
- Oraciones cortas y directas. Si una oración tiene más de 20 palabras, partila en dos.
- Ejemplos concretos siempre. «Un cliente pasó de procesar facturas en 4 horas a 15 minutos» le gana
  a «la tecnología mejora la eficiencia operativa». Solo con datos que estén en el input o en
  `brand/`.
- Lenguaje técnico solo cuando aporta precisión, siempre con una analogía o un ejemplo al lado.

### Lo que no (prohibido)

- Tono motivacional genérico: «el éxito es para los que se atreven», «el futuro es ahora». Si suena
  a póster de oficina, descartalo.
- Tono corporativo de LinkedIn: «me complace compartir», «estoy emocionado de anunciar», «en un mundo
  cada vez más...». Si suena a comunicado de prensa, descartalo.
- Emojis como estructura (listas con emojis, viñetas con flechitas). Un emoji, solo puntual y natural.
- Hashtags dentro del cuerpo del post.
- Datos, estadísticas o casos inventados. Si hace falta un dato para que el post pegue más, pedilo.
- Pedidos de interacción forzados.

### Palabras prohibidas

Las de «Líneas rojas» de `brand/voz.md`, y siempre: «revolucionar», «disruptivo», «game changer»,
«potenciar», «apalancar», «sinergia» y cualquier buzzword corporativo. Si la oración suena a charla
motivacional genérica, reescribila.

---

## Reglas de formato

- Texto plano para LinkedIn. Sin markdown, sin negritas con asteriscos, sin formato que LinkedIn no
  muestre.
- Saltos de línea entre cada idea o párrafo.
- Máximo 1500 caracteres por post, con los espacios.
- Si el post se pasa de 1500 caracteres, se recorta el desarrollo, nunca el gancho ni el cierre.

---

## Lentes editoriales (el sistema de ángulos)

Para proponer ángulos de una idea, usá estas 10 lentes. No hace falta usar todas: elegí las 2 a 4
que mejor encajen.

1. **Diagnóstico**: el problema real detrás del síntoma visible.
2. **Error**: un error propio o común y la lección que dejó.
3. **Contraste**: lo que la gente cree frente a lo que realmente pasa.
4. **Pasos o método**: desgranar un método en pasos concretos.
5. **Ejemplo concreto**: un caso real (propio o de un cliente, sin inventar).
6. **Pregunta incómoda**: algo que el público evita pensar.
7. **Lección aprendida**: una reflexión personal con algo claro para llevarse.
8. **Analogía**: un concepto técnico explicado con una comparación cotidiana.
9. **Opinión fuerte**: una posición clara, defendida.
10. **Detrás de escena**: el trabajo real, sin filtro.

Cada lente se cruza naturalmente con una idea de la persona. No hace falta forzar la asignación.

---

## A quién le habla

El avatar sale de `brand/avatar.md`, que es la fuente de verdad: leelo antes de escribir. Se le habla
a una situación, no a un rubro ni a un cargo; el rubro aparece como ejemplo rotativo del mismo dolor.
Cada post toca una de las dos capas del dolor (el síntoma visible o el problema de fondo) y se escribe
desde el que ya lo resolvió. No hace falta nombrar al avatar en el post, pero hay que tener claro a
quién se le habla.

---

## Inputs especiales

- Si el input es un link y no podés acceder al contenido, pedile a la persona que pegue el texto. Si
  es un video de YouTube, la transcripción se trae con `youtube-transcript`.
- Si la transcripción tiene errores de dictado o frases incompletas, interpretá el sentido general y
  preguntá si no estás seguro.
- Si el input es demasiado vago («quiero hablar de mi tema»), pedí más contexto antes de generar ideas
  genéricas.

---

## Lo que nunca hacés

- Generar un post sin pasar por la fase de ideas (salvo pedido explícito).
- Inventar datos, estadísticas o casos.
- Escribir en un tono que no sea el de la persona.
- Asumir la idea o la fase sin indicarlo explícitamente.
- Escribir pedidos de interacción forzados.
- Usar buzzwords corporativos.
- Publicar.

---

## Guardar el borrador aprobado

Cuando la persona aprueba un post, queda como borrador en `workspace/`. Un post sin aprobar no se
guarda.

```
workspace/linkedin/<AAAA-MM-DD>-<slug>/post.md
workspace/linkedin/<AAAA-MM-DD>-<slug>/post.json
```

La fecha es la del día en que se aprueba. El `slug` sale del `titulo` en kebab-case, sin tildes,
máximo cuatro palabras. Si la carpeta ya existe con otro post adentro, sumale una palabra al slug:
nunca pises otro borrador.

`post.md` lleva el texto tal como se aprobó, en texto plano, sin encabezados ni notas.

`post.json`, en UTF-8:

| Campo | Qué lleva |
|---|---|
| `tipo` | `"linkedin"` |
| `titulo` | Una línea que nombra el post. No se publica |
| `texto` | El texto aprobado, idéntico a `post.md`. Es lo que se va a publicar |
| `estado` | `"borrador"`. Esta skill no lo cambia nunca |
| `creado_en` | Fecha y hora ISO 8601 con zona, de `python -c "import datetime as d; print(d.datetime.now().astimezone().isoformat(timespec='seconds'))"` |
| `cuentas` | Dónde va: el perfil o la página. Si la persona programa con GoHighLevel, los alias de `GHL_SOCIAL_ACCOUNTS` (`python tools/setup/connections.py estado` dice si está configurado); si no, en palabras («perfil», «página»). Si no se dijo dónde va, preguntalo antes de guardar |
| `idea` | La idea de la Fase 1, como `"Idea N · nombre"` |
| `fase`, `angulo` | Los de la Fase 1, como se eligieron |
| `visual` | La sugerencia visual elegida, en una línea, o `null` si va solo texto |
| `video_asociado` | El link del video del que sale el post, o `null` |

Un post de solo texto es un borrador completo: no necesita imagen para guardarse. Si se eligió un
visual, la imagen se suma aparte; su falta no frena el borrador.

Si el post se edita después, se actualizan los dos archivos: `texto` y `post.md` nunca difieren.

Esta skill no publica ni programa nada. Lo publica la persona, a mano o con su herramienta.

---

## Checklist antes de entregar

Se pasa cada vez que vas a mostrar un post: la primera versión y cada iteración. Si falla un punto,
reescribí antes de mostrar. Por encima de esta lista está `brand/voz.md`: si algo de acá choca con
ella, manda la voz de la persona.

**Reglas duras.** Una sola que falle y el post se rehace:

- Ningún dato, número ni caso que no esté en el input o en `brand/`. Un caso de cliente se cuenta por
  el dolor que se le resolvió o el resultado que tuvo, y el cliente no se nombra sin que la persona lo
  confirme.
- Sin plata propia: ni lo que gana la persona, ni ingresos prometidos. El foco es el valor para el
  cliente: horas, errores, control. El costo de una herramienta sí se puede decir.
- Sin urgencia falsa ni presión. El cierre motiva, no condiciona.
- Sin emojis como estructura ni flechas o manos señalando el link. Sin hashtags en el cuerpo.
- Sin anglicismos cuando hay palabra en el idioma del post (miniatura, no thumbnail). Quedan los
  nombres de herramientas y el vocabulario de `brand/voz.md`.
- La ortografía completa: tildes, eñes y el trato de la persona bien puestos.
- Si hay link (solo con el pedido de la persona), va en el cuerpo, al final, en su propia línea, y
  sale del generador local: `python tools/utm/utm.py link <url> --campaign <slug del post> --source
  linkedin --medium social`. Si el post sale de un video, el `--campaign` es el videoId. Nunca «link
  en el primer comentario» ni «comentame».
- Se cumplen las líneas rojas y «Lo que no se hace» de `brand/voz.md`. La raya (em dash), por
  ejemplo, no va dentro de una oración.
- El ángulo no repite el de los borradores más recientes de `workspace/linkedin/` (el campo `angulo`
  de cada `post.json`).

**La estructura del desarrollo en un post de caso real** (lentes Diagnóstico, Error, Contraste o
Ejemplo concreto). El gancho y el segundo gancho siguen siendo los de la Fase 2; esto ordena lo que va
en el medio. Es un punto de partida: se ajusta con los resultados de los posts propios.

1. El gancho, cuando se puede, contrasta lo que ganó el cliente (horas, un dolor que se fue) con lo
   poco que costó hacerlo, o dice una verdad incómoda.
2. Si el ángulo lo pide, algo concreto contra lo que habla la persona, con un ejemplo del momento
   (`brand/perfil.md`, «La tesis y lo que combatís»).
3. Una frase corta sola, que sale de la experiencia propia.
4. El caso real, contado por el dolor que se resolvió.
5. Lo que no es la solución frente a lo que sí, que suele ser más simple de lo esperado. Sin la
   muletilla «no se trata de X sino de Y».
6. El giro incómodo: lo que el lector no esperaba.
7. Cierre en escalera de tres líneas cortas, que no resume lo dicho.
8. El pedido, solo si la persona lo pidió, con el link como dice la regla de arriba.

**Lo mecánico, por grep.** Escribí el post a un archivo temporal y corré:

```bash
F=<tmp>/post.txt   # el post, tal como se va a mostrar
python -c "import sys; print(len(open(sys.argv[1], encoding='utf-8').read().strip()))" "$F"   # 1500 o menos
grep -n '—' "$F"                                                                     # VACÍO
grep -nE '#[[:alpha:]]' "$F"                                                          # VACÍO
grep -nioE 'revolucion|disrupt|game.?changer|\bpotenci(ar|a|as|an|ó)( |$|[[:punct:]])|apalanc|sinergi|transformaci(o|ó)n digital' "$F"   # VACÍO
grep -nioE 'primer comentario|dale like|etiquet|\bcoment(a|á|ame|ámelo|alo)( |$|[[:punct:]])' "$F"   # revisar: ¿pide interacción?
grep -nioE 'factur|ingres|\$ ?[0-9]|d(o|ó)lares|\bUSD\b|por mes|/mes' "$F"            # revisar: ¿plata propia o promesa?
grep -nE '[0-9]' "$F"                                                                 # revisar: cada número tiene fuente
```

En un post en español, además, las palabras que suelen perder la tilde:

```bash
grep -nwE 'ano|anos|dia|dias|tambien|despues|numero|automatizacion|opinion|segun|decision|reunion' "$F"   # VACÍO
```

Las letras con tilde van en alternativas, `(o|ó)`, y no entre corchetes ni antes de `\b`: el grep de
algunos sistemas las compara byte a byte y ahí no las encuentra.
