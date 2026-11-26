# Preset: yt-thumbnail

## Cuándo aplica
Miniaturas de YouTube. Imágenes de mucha energía visual, pensadas para destacar en el feed y ganar el clic. Casi siempre llevan a la persona con una expresión marcada y un texto grande.

El brief sale de `## Brief de miniatura` del `video.md` del video (lo escribe `generar-yt-video`): en un outlier, la miniatura replica la de la referencia con la cara de la persona y el texto traducido; se rehace entera, nunca se usa la imagen original ni partes de ella.

## Tamaños recomendados
- **Siempre 16:9**: `1536×864` (el múltiplo de 16 más cercano al estándar 1920×1080)
- No hay variantes: la miniatura de YouTube es siempre horizontal 16:9

## Calidad recomendada
`high`, siempre. La miniatura es el primer contacto visual; el texto y la cara tienen que verse nítidos.

## Referencias
**Obligatoria cuando aparece la persona.** Su foto de referencia va en `brand/assets/refs/`: la carpeta se lista antes de usarla (`ls brand/assets/refs/`, `ls brand/assets/logos/`). Si no se especificó qué foto, preguntar antes de seguir. Nunca se genera una cara sin foto.

- `--reference <ruta>` → el script usa `images.edit`
- En el prompt: `"Image 1: photo of the channel host"`
- La identidad, bloqueada siempre: `"Do not change face, hair, skin tone, body shape, or pose"`

## Visual DNA: extracción y uso

El Visual DNA es un párrafo técnico de estilo que se repite literal en cada prompt para que las miniaturas del mismo canal o serie sean consistentes.

**Cuándo extraerlo:**
- La persona dice «mismo estilo que la miniatura anterior / del video X / que la serie»
- La persona quiere coherencia visual entre varias miniaturas

**Cuándo no:**
- La primera miniatura de una serie, sin referencia previa
- Nadie mencionó consistencia: no se fuerza

**Cómo extraerlo (mirando la imagen de referencia):**
- **Paleta**: 2 a 4 colores hex dominantes (fondo, acento, texto, piel)
- **Iluminación**: dirección (front-left, overhead…), dureza (soft / hard / dramatic), clima
- **Render**: photorealistic / 3D matte / flat illustration / mixed
- **Texturas**: grain, smooth, glossy, matte
- **Tipografía**: serif o sans-serif, peso (bold o regular), tratamiento (contorno, sombra, brillo)
- **Composición**: dónde va el sujeto, el fondo, las franjas o los detalles de acento

**Salida: un párrafo técnico en inglés, de 3 a 5 líneas:**
> Dark charcoal background (#0C1618) with an accent strip (#00C4A0) on the left edge. Soft dramatic front-left key lighting, slight rim light on right shoulder, deep shadows. Photorealistic portrait render with natural skin texture. Bold white sans-serif typography, heavy weight, subtle drop shadow. Subject placed center-left, upper body, high contrast against dark background.

**En el prompt, como bloque etiquetado:**
```
Visual style (preserve exactly): <párrafo extraído>. Do not modify these style attributes.
```

**Se repite idéntico en variaciones e iteraciones**: evita que el estilo se corra de a poco.

**Al script:**
```
--reference-style workspace/imagenes/<carpeta-previa>/<miniatura-previa>.png
```

## Logos en la miniatura

Para miniaturas que muestran herramientas o comparaciones («A vs B», «A + B»).

**Posición típica:** las esquinas de arriba, donde hay menos peso visual
**Tamaño:** de 6% a 10% del ancho → unos 100 a 150 px en 1536×864
**Tratamiento:** con una sombra suave o un brillo, nunca planos sobre un fondo del mismo tono

**En el prompt:**
```
Image 2: <tool A> logo. Place Image 2 top-left corner, approximately 120px wide, with subtle drop shadow.
Image 3: <tool B> logo. Place Image 3 top-right corner, approximately 120px wide, with subtle drop shadow.
Preserve exact geometry, colors, and proportions of all logos. Do not stylize or redraw logos.
```

**En el script:**
```
--logo brand/assets/logos/<herramienta-a>.png --logo brand/assets/logos/<herramienta-b>.png
```

## Composición
- La persona: al centro o un poco a la izquierda, mirando a cámara
- La expresión: marcada (sorpresa, frustración, entusiasmo, concentración)
- El texto: grande, a la derecha o arriba, de 3 a 5 palabras como máximo
- El fondo: simple, con mucho contraste con el sujeto (un degradado oscuro, un color sólido o un contexto mínimo)
- Jerarquía clara: persona > texto > logos > fondo

## Estilo visual de la marca
- Los colores de `brand/brand.json`: fondo `colors.deep` (o un degradado hacia `colors.elevated`), acento `colors.accent` como detalle en el fondo o en un borde, texto `colors.text`
- Tipografía: sans-serif bold, mucho contraste (claro sobre oscuro u oscuro sobre claro)
- Tono: con energía, directo, el de la marca

Si el brief replica una referencia, mandan la composición y el texto de la referencia: los colores de la marca entran donde la referencia no fija otro.

## Texto en la imagen
- De 3 a 5 palabras como máximo, en el idioma del canal
- En mayúsculas el concepto principal
- Entre comillas dobles en el prompt: `Text: "MI TEXTO" bold, white, top-right corner`
- Nada de texto chico ni subtítulos: en la miniatura chica no se leen
- Sin signos de pregunta: el texto es una afirmación incompleta (`method/producir-video-youtube.md`, anexo «Packaging propio»)

## Restricciones obligatorias (siempre al final del prompt)
```
Do not change face, hair, skin tone, body shape, or pose from Image 1. Preserve exact geometry and colors of all logos. No watermark. No extra text. No additional logos beyond those provided. Preserve sharp facial detail.
```

## Plantilla de prompt

```
[Background/scene]: [brand background] gradient background with [accent color] accent on [left edge / top strip].

[Subject]: Image 1: the channel host.
Subject [centered / slightly left], upper body visible, looking at camera with [expression: surprised / frustrated / intense / enthusiastic].
Identity lock: do not change face, hair, skin tone, body shape, or pose from Image 1.

[Logos, if any]:
Image 2: [tool] logo. Place top-left corner, ~120px wide, with subtle drop shadow.
[Image 3: [tool] logo. Place top-right corner, ~120px wide, with subtle drop shadow.]
Preserve exact geometry, colors, and proportions of all logos. Do not stylize or redraw.

[Text]: Text: "[TÍTULO EN MAYÚSCULAS]" in bold sans-serif [text color], [top-right / bottom-right], large.

[Visual DNA, if extracted]:
Visual style (preserve exactly): <párrafo de Visual DNA>. Do not modify these style attributes.

[Lighting & render]: Soft dramatic lighting from front-left, slight rim light on right shoulder. Photorealistic portrait quality, energetic mood.

[Constraints]: No watermark. No extra text. No additional logos beyond those provided. Preserve sharp facial detail. Do not redesign provided logos.
```

## Ejemplo: una miniatura con logos, sin Visual DNA

**Pedido:** la miniatura de un video que compara dos herramientas, con la foto frontal de la persona y la paleta de partida.

**Prompt:**
```
Dark charcoal gradient background (#0C1618 to #0F1D1F) with an accent strip (#00C4A0) on the left edge.
Image 1: the channel host. Subject centered, upper body visible, looking directly at camera with an intense, analytical expression.
Identity lock: do not change face, hair, skin tone, body shape, or pose from Image 1.
Image 2: tool A logo. Place top-left corner, approximately 120px wide, with subtle drop shadow.
Image 3: tool B logo. Place top-right corner, approximately 120px wide, with subtle drop shadow.
Preserve exact geometry, colors, and proportions of all logos. Do not stylize or redraw.
Text: "UNA GANA" in bold sans-serif white, large, center-right.
Soft dramatic lighting from front-left. Photorealistic portrait quality.
No watermark. No extra text. No additional logos beyond those provided. Preserve sharp facial detail.
```

**Parámetros:** `--size 1536x864 --quality high --output "workspace/imagenes/<AAAA-MM-DD>-a-vs-b/yt-thumbnail-a-vs-b.png" --reference brand/assets/refs/<foto-frontal> --logo brand/assets/logos/<a>.png --logo brand/assets/logos/<b>.png`

---

## Ejemplo: una miniatura con Visual DNA (consistencia de serie)

**Pedido:** la miniatura de un video nuevo, con el mismo estilo que la miniatura anterior de la serie.

**Visual DNA extraído de la miniatura previa:**
> Dark charcoal background (#0C1618) with a thin accent strip (#00C4A0) on the left edge. Soft dramatic front-left key lighting, deep shadows on right side. Photorealistic portrait render, natural skin texture and hair detail. Bold white heavy sans-serif typography, no outline, slight drop shadow. Subject centered, upper body, strong contrast against dark background.

**Prompt:**
```
Dark charcoal gradient background with an accent strip on the left edge.
Image 1: the channel host. Subject centered, upper body visible, looking at camera with an enthusiastic, pointing expression.
Identity lock: do not change face, hair, skin tone, body shape, or pose from Image 1.
Image 2: tool logo. Place top-right corner, approximately 120px wide, with subtle drop shadow. Preserve exact geometry, colors, and proportions. Do not stylize or redraw.
Text: "ASÍ SE ARMA" in bold sans-serif white, large, top-right below logo.
Visual style (preserve exactly): Dark charcoal background (#0C1618) with a thin accent strip (#00C4A0) on the left edge. Soft dramatic front-left key lighting, deep shadows on right side. Photorealistic portrait render, natural skin texture and hair detail. Bold white heavy sans-serif typography, no outline, slight drop shadow. Subject centered, upper body, strong contrast against dark background. Do not modify these style attributes.
Soft dramatic lighting from front-left. Photorealistic portrait quality.
No watermark. No extra text. No additional logos beyond those provided. Preserve sharp facial detail.
```

**Parámetros:** `--size 1536x864 --quality high --reference brand/assets/refs/<foto-frontal> --logo brand/assets/logos/<herramienta>.png --reference-style workspace/imagenes/<carpeta-previa>/<miniatura-previa>.png`
