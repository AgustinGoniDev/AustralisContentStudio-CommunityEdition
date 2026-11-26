---
name: capturar-observaciones
description: "Trigger: capturá esta observación, vi un patrón en varios clientes, esto lo quiero anotar antes de que se me olvide, cambié de opinión sobre X, apareció algo en la reunión que sirve para contenido, capturemos observaciones, /capturar-observaciones. Destila lo que la persona ve en su trabajo real en Observación → Insight → Tesis candidata y lo deja en workspace/research/, donde lo lee investigar-yt-tema para el lado B de los outliers. No guarda nada sin su OK."
license: MIT
metadata:
  author: australis-ai
  version: "1.0"
---

# Capturar observaciones de campo

El activo más valioso de la persona no es una herramienta: es **lo que ve en su trabajo real que la
mayoría todavía no vio**. Esta capacidad captura esas observaciones antes de que se pierdan y las
convierte en materia prima para contenido: Observación → Insight → Tesis.

Se corre en cualquier momento en que aparece una observación: después de una reunión, cuando un
patrón se repite en varios clientes, cuando algo hace cambiar de opinión. No espera al research
semanal; es modular. `investigar-yt-tema` después lee estas observaciones y las cruza con lo que
funciona en el nicho: una tesis propia que calza con un outlier es el mejor lado B.

Antes de empezar, leé `brand/perfil.md` («Lo que repetís siempre» y «La tesis y lo que combatís») y
`brand/temas.md`: sirven para cruzar cada observación con una idea y un tema. Si están en
`status: template`, se captura igual y se dice en una línea que falta completarlos.

## Paso 1 — El cuestionario

Presentar las preguntas en un solo mensaje. Aclarar que **no son obligatorias todas**: se contestan
solo las que tengan material esta vez.

> «Vamos a capturar lo que viste. Contestá solo las que tengan algo jugoso, no fuerces respuestas
> vacías.
>
> 1. ¿Qué te sorprendió esta semana?
> 2. ¿Qué pensabas que era verdad y descubriste que no?
> 3. ¿Qué viste repetirse en varios clientes, o en varias personas de tu público?
> 4. ¿Qué error viste por tercera vez?
> 5. ¿Qué frase dijiste en una reunión y todos asintieron?
> 6. ¿Qué te hizo cambiar de opinión?
> 7. ¿Quién hizo algo que no esperabas?
> 8. ¿Qué aprendiste sobre personas, equipos o tu oficio?»

Esperar la respuesta. Aceptar texto libre y desordenado: la persona tira ideas, la capacidad ordena.

## Paso 2 — Destilar cada observación

Por cada respuesta con sustancia (descartando las vacías o triviales), destilar la tripleta. Esto es
lo que separa una nota suelta de un activo de contenido:

- **Observación:** la frase cruda, de conversación. Como se diría en una cena. No la descripción del
  tema: la tensión. Ejemplo: «Las empresas no contratan porque crecen. Contratan porque están
  desordenadas.»
- **Insight:** qué creencia rompe o qué patrón revela. Ejemplo: «El desorden se disfraza de falta de
  gente.»
- **Tesis candidata:** la afirmación defendible que podría anclar un video. Tiene que pasar la regla
  del «¿sí, claro?», la cuarta pregunta del título en el anexo «Packaging propio» de
  `method/producir-video-youtube.md`: si se responde «sí, obvio», no es tesis, es lugar común.
  Ejemplo: «Contratar es el síntoma, no la solución.»
- **Tensión:** el eje de conflicto duradero detrás (contratar o automatizar, especialistas o
  generalistas, herramientas o procesos, velocidad o estructura). Las tensiones duran años; las
  herramientas, meses.
- **A quién le pega:** qué parte del público se debería sentir aludida (`brand/avatar.md`).
- **Evidencia:** los casos reales donde apareció: trabajos, errores repetidos, experiencia propia. Es
  lo que convierte una opinión en autoridad. Si no hay evidencia real, marcarlo: es observación
  cruda, no tesis sostenida.
- **Idea y tema relacionados:** con qué idea de `brand/perfil.md` y con qué tema de `brand/temas.md`
  se cruza.
- **Potencial de packaging (1-5):** qué tan clickeable es la tesis.
- **Historia detrás (1-5):** qué tan buena es la historia o el caso real que la sostiene.

El método de packaging propio está en el anexo «Packaging propio» de
`method/producir-video-youtube.md`. Acá sirve como criterio para medir la tesis, no para titular: el
packaging de un outlier se replica de su referencia (paso 5), y el anexo se usa solo si la persona
pide pensar uno desde cero.

**Criterio de calidad, antes de guardar**, para cada tesis candidata:

- ¿Pasa el «¿sí, claro?», es decir, genera «pará, ¿cómo?» y no «sí, obvio»?
- ¿Apunta a una tensión duradera y no a una herramienta del momento?
- ¿Hay una historia o un caso real que la sostenga, y no es solo opinión?

Si una respuesta no llega a tesis defendible, marcarla y decirlo con franqueza: «Esta todavía es
observación cruda, no tiene tesis clara; la guardo igual para madurar.»

**Ningún nombre de cliente ni de empresa** en lo que se guarda: la evidencia se cuenta por la
situación («una distribuidora de veinte personas»). Estas observaciones alimentan contenido público.

## Paso 3 — Mostrar y aprobar

Mostrar las observaciones destiladas en bloques claros:

```
**Observación [N]**
Observación: "[frase cruda]"
Insight: [creencia que rompe]
Tesis candidata: "[afirmación defendible]"  →  ¿sí, claro? [pasa / no pasa]
Tensión: [eje duradero]
Idea: [N · la idea] · Tema: [el tema]
Packaging: [1-5]  |  Historia: [1-5]
Evidencia: [la situación, sin nombres | cruda: sin evidencia todavía]
```

La persona ajusta, descarta o aprueba. **No se guarda nada sin su OK.**

## Paso 4 — Guardar

Las observaciones aprobadas van a `workspace/research/<AAAA-MM-DD>-observaciones.md`, con la fecha de
hoy, en el formato del paso 3, bajo un encabezado `# Observaciones de campo · <AAAA-MM-DD>` y una
línea de dónde salieron (una reunión, una semana de trabajo). Si ya existe un archivo de hoy, se
agregan al final. Es lo que lee `investigar-yt-tema` en sus corridas de las cuatro semanas
siguientes.

Si una observación cambia algo de lo que la persona sostiene (una idea nueva para «Lo que repetís
siempre», algo contra lo que habla, un término de su público), ofrecé sumarlo a `brand/perfil.md` o
`brand/avatar.md`. Se escribe solo con su sí.

## Paso 5 — Confirmar y próximo paso

> «Listo. Capturé [N] observaciones en `workspace/research/<fecha>-observaciones.md`.
>
> Las mejores de esta tanda:
> 1. [Tesis candidata] · packaging [X] / historia [Y]
> 2. ...
>
> Próximo paso: cuando corras `investigar-yt-tema`, el research lee estas observaciones para el lado
> B de cada outlier. Una tesis tuya validada por lo que ya funciona afuera es el mejor video
> posible.»

## Qué nunca hace

- **No guarda sin aprobación.** Ninguna observación se archiva sin el OK del paso 3.
- **No inventa evidencia.** Si no hay caso real detrás, la observación se marca como cruda.
- **No nombra a un cliente** ni a una empresa.
- **No escribe en `brand/`** sin el sí de la persona.
