---
name: arranque
description: "Trigger: /arranque, empecemos, arranquemos, configurá el estudio, armemos mi marca, es la primera vez, o cuando chequeo diga que brand/ está sin completar. El onboarding del estudio: entrevista a la persona sobre su marca de contenido, de a una pregunta, en seis áreas —quién es y qué vende, a quién le habla, su voz, sus temas, su identidad visual y sus canales—, escribe brand/ (perfil, avatar, voz, temas, canales y brand.json) y cierra con el primer resultado: los clips de un video suyo, con su marca. Retoma donde quedó si se cortó."
license: MIT
metadata:
  author: australis-ai
  version: "1.0"
---

# Arranque

## Qué produce

Al terminar, la persona tiene dos cosas:

1. **Su marca escrita, con sus palabras**, en `brand/`: `perfil.md`, `avatar.md`, `voz.md`,
   `temas.md`, `canales.md` y `brand.json`, más lo que aparezca en el camino (el glosario, los
   llamados, el idioma y las carpetas de `config.json`). Desde ahí, cada capacidad que escribe o
   edita por ella arranca sabiendo quién es.
2. **Sus primeros clips**, de un video suyo, con sus colores y su marca de agua.

Lo segundo es lo que hace que esto valga la pena. Una marca bien escrita que no produce nada es un
archivador.

Lleva alrededor de una hora: unos cuarenta minutos de entrevista y el resto en los clips, según el
largo del video y la máquina. Se puede cortar en cualquier momento y retomar otro día.

## Antes de la primera pregunta

1. **Leé `workspace/arranque.md`.** Si existe, la persona ya empezó: retomá donde dice «Dónde
   retomar» y no repitas nada de lo que ya contestó (ver «Estado y reanudación»).
2. **Leé los cinco archivos de texto de `brand/`.** La plantilla de cada uno es el archivo mismo:
   el encabezado dice `status: template` y los comentarios dicen qué va en cada apartado. Uno con
   `status: draft` o `complete` ya tiene contenido de la persona: se completa, no se pisa.
3. **Si la persona trae material propio** —una guía de marca, su oferta, posts o guiones que le
   gustan, la ruta a una carpeta—, leelo antes de preguntar y usalo para que las preguntas sean
   concretas: en vez de «¿qué vendés?», «vi que en tu web arrancás por el diagnóstico; contame por
   qué». Proponé qué tomar de ahí; nada entra a `brand/` sin su sí. **Si no trae nada, no lo
   menciones**: la entrevista sola alcanza.

## Cómo se conduce

Es una entrevista, no un formulario. La persona no está completando campos: está siendo escuchada,
y lo que dice se convierte en algo que su estudio va a recordar.

- **Una pregunta por vez.** Preguntá, frená, esperá. Nunca una lista numerada de preguntas. Es la
  regla que más se rompe cuando uno quiere parecer eficiente.
- **Devolvé lo que entendiste.** Después de una respuesta importante, decí en una frase qué
  entendiste y dejá que te corrija. **Las correcciones son el mejor material de todo el arranque**:
  ahí la persona afina lo que de verdad quiso decir.
- **Aceptá «no sé».** Un hueco anotado con honestidad vale más que un relleno convincente. Se
  escribe `**Abierto:** ...` en el apartado «Abierto» del archivo y se sigue.
- **Nunca inventes.** Todo lo que llega a `brand/` tiene que poder rastrearse a algo que la persona
  dijo o aprobó. Si proponés algo (un color sacado de su logo, una palabra para su llamado), lo
  confirma ella antes de escribirlo.
- **Sus palabras, no las tuyas.** Si dice «mi comunidad», el archivo dice «mi comunidad», no «la
  audiencia». Su vocabulario es lo que hace suyo al sistema.
- **Sin nombres de clientes** sin su permiso. Una cita sirve sin el nombre de quien la dijo.

## Estado y reanudación

Una entrevista de cuarenta minutos se interrumpe. Si no se puede retomar, la persona la abandona.

Mantené `workspace/arranque.md` (no se versiona: `workspace/` queda en la máquina):

```markdown
# Estado del arranque
Última actualización: AAAA-MM-DD HH:MM

## Fases
- [x] 0 — Chequeo (CON AVISOS: el repositorio está en una carpeta sincronizada)
- [ ] 1 — Entrevista
- [ ] 2 — Primer resultado: clips de un video propio
- [ ] 3 — Cierre

## Áreas de la entrevista
- [x] 1. Quién sos y qué vendés → brand/perfil.md
- [ ] 2. A quién le hablás → brand/avatar.md
- [ ] 3. Tu voz → brand/voz.md
- [ ] 4. Tus temas → brand/temas.md
- [ ] 5. Identidad visual → brand/brand.json
- [ ] 6. Canales y cadencia → brand/canales.md

## Notas del área en curso
Lo que la persona ya dijo en el área abierta, con sus palabras, para no volver a preguntarlo.

## Dónde retomar
La próxima pregunta, escrita tal cual se va a hacer.
```

Se actualiza **al cerrar cada área**, no al final. Si un área se alarga, anotá lo dicho en «Notas
del área en curso» cada tanto: un corte a mitad de área no tiene que perderlo. Cuando la persona
vuelve, leé este archivo antes de decir nada y retomá con la pregunta de «Dónde retomar».

## Las fases

### Fase 0 — Chequeo

Invocá la skill `chequeo`.

- **CON AVISOS:** mencioná los avisos en una línea y seguí.
- **BLOQUEADO:** ofrecé arreglarlo primero. Si la persona prefiere seguir, la entrevista no necesita
  nada de lo que falta: se hace igual, y la fase 2 espera a que el chequeo pase.

### Fase 1 — Entrevista

Seguí `references/entrevista.md`: seis áreas, cada una con su archivo. El orden es una sugerencia;
si una respuesta abre algo más interesante que la próxima pregunta del guion, seguí eso.

**Al cerrar cada área, escribí el archivo y decilo.** La persona tiene que ver que algo se construye
mientras habla. El área 5, la identidad visual, escribe `brand/brand.json` y lo valida: seguí
`references/identidad-visual.md`.

### Fase 2 — Primer resultado

Seguí `references/primer-resultado.md`: los clips de un video de la persona, con `sacar-clips` y
`armar-clips`. El video tiene que durar ocho o diez minutos o más: con uno más corto, lo normal es
que no salga ningún momento, y eso se explica, no se disimula.

### Fase 3 — Cierre

1. Mostrá el árbol de lo que se escribió en `brand/` y en `config.json`, y dónde quedaron los clips.
2. En una línea, qué sabe el estudio de la persona y qué no: los «Abierto» que quedaron.
3. Ofrecé guardar la marca en git: `git add brand config.json` y un commit
   (`docs(brand): add brand profile`). Es su repositorio; si no quiere, no.
4. **Un solo próximo paso**, no un menú. Casi siempre es usar el estudio en su próximo video real
   (`editar-yt-low` o `sacar-clips`). Si en el área 6 dijo que programa con GoHighLevel o quiere
   medir su canal desde acá, el paso es `/conectar`.
5. Marcá la fase 3 en `workspace/arranque.md`.

## Reglas

- Una pregunta por vez, y después frená.
- Nunca escribas en `brand/` algo que la persona no dijo o no aprobó.
- Nunca saltees la devolución de lo que entendiste en una respuesta importante.
- Cada archivo conserva los encabezados de su plantilla. Un apartado sin respuesta no se borra: su
  hueco va a «Abierto».
- Si la persona quiere cortar, escribí lo que haya (con `status: draft`) y cerrá prolijo. Una marca a
  medias sirve; una entrevista abandonada, no.
- Actualizá `workspace/arranque.md` al cerrar cada área, no al final.
