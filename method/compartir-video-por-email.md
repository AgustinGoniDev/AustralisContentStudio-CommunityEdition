# Compartir cada video nuevo por email con la lista

Cómo sale el email que comparte un video nuevo de YouTube con la lista. La voz, el formato, el
asunto y la firma viven en `method/email.md`; este archivo es el procedimiento.

Aplica si el email es uno de los canales de la persona (`brand/canales.md`). Si no lo es, no se
escribe.

## Disparador

El video está público. La persona lo avisa con **«ya publiqué el video»**, la frase con la que cierra
`publicar-yt-video` (paso 11 de `method/producir-video-youtube.md`). El email es parte de la
distribución del paso 12 de ese método, junto con los clips y el post de LinkedIn.

## Requiere

- **La doctrina de email:** `method/email.md`.
- **La capacidad** `escribir-email`, modo `video`.
- **El video público:** su link y su videoId.
- **La herramienta de email de la persona**, la que dice `brand/canales.md`, «Herramientas»
  (GoHighLevel, u otra): ahí se pega el HTML y se manda.

## Pasos

### 1. Escribir el email: `escribir-email`, modo `video`

La capacidad junta la sustancia y escribe.

| Insumo | De dónde sale |
|---|---|
| Lo que dice el video | Su transcripción (`workspace/transcripts/`, o la de `youtube-transcript`) |
| El título | El oEmbed de YouTube, no de memoria |
| El pedido | El link al video público |

**El arco del modo video:** un gancho que contradice una creencia → la idea del video → el dato que
la prueba → una frase que presenta el video → el pedido (el link al video) → la firma.

**Produce:** el cuerpo, 3 o 4 opciones de asunto y un preheader de una línea.

### 2. Aprobar

La persona aprueba el asunto y el cuerpo; se itera hasta el sí. **Recién con el sí** se guarda en
`workspace/emails/<AAAA-MM-DD>-<slug>/`, con tres archivos: `email.md`, `email.json` y `email.html`.

### 3. Cargar el email en la herramienta y probarlo

La persona crea la campaña en su herramienta de email, pega `email.html`, carga el asunto y el
preheader, y se manda una prueba a su propia casilla. El link de baja lo agrega la herramienta, con
su pie automático.

### 4. Mandarlo

A la lista que la persona elija, con su segmentación. Si un mismo día alguien recibe otro email (de
una secuencia, por ejemplo), conviene que no reciba dos: un email por persona por día.

## Puntos de decisión

| Si pasa esto | Entonces | Porque |
|---|---|---|
| El video todavía no es público | No se escribe el email | El pedido es el link al video, y el disparador es «ya publiqué el video» |
| No hay transcripción del video | Se baja (`youtube-transcript`, o `obtener-transcript-canal-youtube` si no es público) | Sin sustancia del video no hay email |
| La persona no aprueba el asunto o el cuerpo | No se guarda ni se manda nada; se itera | Nada sale sin aprobación |
| Hay que decidir a quién va | Lo decide la persona; por defecto, a toda la lista | La segmentación es suya |

## Criterio de done

- [ ] El email salió a la lista, con el link al video.

## Quién decide

La persona aprueba, carga la campaña y la manda. La capacidad redacta y guarda; no manda nada.

## Nunca

- **Sale sin la aprobación de la persona.**
- **Más de un pedido.** El único es el link al video.
