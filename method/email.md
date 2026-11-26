# El email a la lista

Para qué está el email, a quién le llega, cómo suena y cómo se escribe. Es la doctrina que lee
`escribir-email` en cada corrida, junto con `method/compartir-video-por-email.md`, que es el
procedimiento del email de cada video.

Lo que es de la persona sale de su repositorio: la voz de `brand/voz.md` (con su ajuste para el
email), el avatar de `brand/avatar.md`, si el email es uno de sus canales y con qué herramienta sale
(`brand/canales.md`), y las reglas `[email]` y `[todo]` de `brand/reglas.md`. Si algo de esto choca
con este archivo, gana lo de la persona.

## Para qué está

**El email es distribución:** un email por cada video nuevo, con el link al video como único pedido.
Es el modo de partida del método. Aparte, y solo si la persona los pide, puede haber un email que nutre
a quien se suma a la lista o uno que empuja a abrir una conversación (los modos de `escribir-email`).

La bienvenida automática a quien se suma a la lista, si existe, la manda la herramienta de email de la
persona y no la escribe el estudio.

## El canal

No es un newsletter con nombre ni branding. Es un email de la persona: personal, directo, sin
estructura corporativa. El lector lo recibe como si le escribiera alguien que conoce.

- **Quién escribe:** la persona, en primera persona.
- **A quién:** el avatar de `brand/avatar.md`. En la práctica, a la lista que la persona tenga, con la
  segmentación que ella decida.
- **Frecuencia:** uno por cada video nuevo, si el email es un canal en `brand/canales.md`.
- **Proveedor:** el que diga `brand/canales.md`, «Herramientas». El estudio deja el HTML listo para
  pegar; el envío lo hace la persona.

## El email de cada video

El procedimiento, del «ya publiqué el video» al envío, está en `method/compartir-video-por-email.md`.

### Formato

Texto plano. Sin imágenes en el cuerpo, sin bullets decorativos, sin títulos de sección, sin firma
corporativa.

```
ASUNTO: [una idea concreta; ni clickbait ni vago]
PREHEADER: [una línea]

[Gancho: contradice una creencia. Arranca directo, sin saludar.]

[La idea del video.]

[El dato que la prueba.]

[Una frase que presenta el video.]

[Pedido: el link al video.]

— [la firma]
```

Párrafos de 1 a 3 líneas, con espacio entre ellos. **Longitud total:** de 150 a 250 palabras, nunca
más. **Un solo pedido:** el link al video. Nunca dos.

### La voz

La de `brand/voz.md`, en su ajuste para el email: primera persona, íntima, como si le escribiera a un
colega que sabe del tema. El trato (vos, tú, usted) y el vocabulario son los de la persona.

- **Las palabras que la persona diría en voz alta,** las de «Tu vocabulario».
- **Sin las palabras prohibidas** de «Líneas rojas», y sin las de siempre: «transformación digital»,
  «potenciar», «ecosistema», «sinergia».
- **Sin apertura de saludo**, del tipo «Hola [Nombre], esta semana quiero hablarte de...». El gancho
  arranca directo, sin contexto previo.
- **Sin cierre genérico:** ni «Espero que esto te haya sido útil», ni «En definitiva...».

**Las marcas de texto generado, prohibidas:**

- **La raya (—) va solo en la firma.** Nunca para separar cláusulas dentro de una oración: es la marca
  número uno de texto generado. En su lugar, punto y coma, coma o punto y aparte.
- **Ni la muletilla «no se trata de X sino de Y».**
- **Ni listas de tres balanceadas por costumbre.**

**El contraste corto sí está permitido:** «No es una herramienta. Son archivos.» Lo prohibido es la
muletilla, no el contraste.

### El asunto y el preheader

Concreto: lo que promete, lo entrega. Sin mayúsculas innecesarias ni puntos suspensivos de clickbait.
De 4 a 8 palabras. Se proponen 3 o 4 opciones y la persona elige. **La frase más fuerte del cuerpo va
al asunto:** si el gancho quedó enterrado en un párrafo, se sube. El preheader es una línea que no
habla del email en sí.

- Bien: «El error que se repite en cada equipo chico» / «Cuatro horas por semana. Así las recuperó.»
- Mal: «Esto va a cambiar todo…» / «¿Estás cometiendo este error?»

### La firma

Solo `— <el nombre con que firma la persona>` (su nombre de pila, si `brand/perfil.md` no dice otra
cosa). Sin logo, sin cargo, sin links de redes. Es el único lugar donde va la raya.

### Un ejemplo del modo video

Un ejemplo del arco, con voseo; se adapta a la voz de la persona. El asunto sería, por ejemplo,
«La planilla no era el problema».

```
Tenés una planilla para todo y igual terminás preguntando por WhatsApp quién hizo qué.

No es que falte orden. Orden hay. Lo que falta es que la planilla te avise algo sin que la abras.

Una planilla que nadie mira el lunes es una planilla que no existe. Y nadie la mira porque abrirla es una tarea más.

Lo que cambió en mi caso no fue una planilla mejor. Fue que la planilla le mande un resumen al equipo cada mañana, con lo que está atrasado arriba de todo. Se lee en un minuto y nadie tiene que acordarse de abrir nada.

No es una herramienta nueva. Es la misma planilla, hablando sola.

En el video de esta semana te muestro cómo se arma, paso a paso.

→ Ver el video

— [la firma]
```

Lo que se puede verificar en el texto: arranca sin saludar, usa el contraste corto permitido, tiene
un solo pedido (el video), la raya aparece solo en la firma y ronda las 130 palabras.

### Checklist antes de aprobar

- [ ] ¿Una sola idea, la del video?
- [ ] ¿El asunto promete lo que el email entrega? ¿La frase más fuerte está en el asunto?
- [ ] ¿Un solo pedido, el link al video?
- [ ] ¿El gancho arranca sin saludar?
- [ ] ¿Menos de 250 palabras?
- [ ] ¿Sin palabras prohibidas ni cierre genérico?
- [ ] ¿El trato y el vocabulario de `brand/voz.md` en todo el texto?
- [ ] ¿La raya aparece solo en la firma?

## Cómo se mide

- **La señal principal son las respuestas directas.** Es cualitativa, y pesa más que cualquier
  métrica.
- La apertura mide el asunto y el click mide el cuerpo. Se miran en la herramienta de email, campaña
  por campaña, contra la media propia de la lista, no contra la de nadie más. Lo que se aprende se
  anota en `.claude/skills/escribir-email/references/patrones-ganadores.md`.

## Lo que el método deja afuera

- **Las secuencias automáticas** (una bienvenida larga, un nurturing de muchos emails). Los emails del
  modo nurturing son candidatos a una secuencia cuando la persona la arme.
- **Los lanzamientos con fecha y precio.** Van atados a una oferta con ventana, que el método no
  supone.
