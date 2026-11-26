# Preset: instagram-post

## Cuándo aplica
Posts de feed de Instagram: imágenes cuadradas u horizontales pensadas para el scroll. Pueden ser citas, consejos, datos, conceptos visualizados o imágenes de marca.

## Tamaños recomendados
- Cuadrado (el más común): `1024×1024`
- Horizontal: `1280×1024` o `1536×1024`
- Se elige según el contenido; cuadrado por defecto

## Calidad recomendada
`medium`: alcanza para el feed. `high` si hay texto chico o elementos detallados.

## Referencias
Opcionales. Si la persona quiere un estilo de referencia o aparece ella.

## Composición
- Visual fuerte y limpio: Instagram castiga el contenido denso
- Una sola idea central por imagen
- Mucho espacio libre o fondo definido
- Texto: pocas palabras, grande y legible en el celular
- Zona inferior: espacio para el texto superpuesto de Instagram si aplica

## Estilo visual de la marca
- Los colores de `brand/brand.json`: fondo `colors.deep` o blanco, acento `colors.accent`
- Fondos sólidos o degradados simples: sin texturas complejas
- Tipografía: sans-serif bold, limpia
- Tono: moderno, directo, con personalidad; nada de foto de stock genérica

## Texto en la imagen
- Máximo 10 a 12 palabras, para que se lea en el celular
- Si es una cita: el texto entre comillas en el prompt, el autor debajo en menor tamaño
- Si es un consejo o un dato: el número o el dato grande y una descripción breve
- Nada de texto chico: en el feed no se lee

## Restricciones obligatorias
```
Clean mobile-first composition. No watermark. No extra text. No stock photography aesthetic. Bold and legible at small sizes.
```

## Plantilla de prompt

```
[Brand-color] background square image for Instagram feed.
[Main visual element: e.g., bold text, abstract shape, icon, person].
[Center/top] text: "[TEXTO PRINCIPAL]" in bold sans-serif, large, [color].
[Optional secondary text]: "[texto más chico]" below, lighter weight.
[Optional: accent-color geometric element or line].
[Optional: brand name small bottom-right].
Clean, bold, mobile-optimized. No watermark. No extra text. No decorative clutter.
```

## Ejemplo completo

**Pedido:** una imagen para un post sobre tareas repetitivas, con la paleta de partida de `brand/brand.json`.

**Prompt:**
```
Dark background (#0C1618) square image for Instagram.
Large bold number "4 HORAS" centered at top in accent color (#00C4A0), bold sans-serif.
Below, white regular-weight text: "por semana se van en copiar y pegar"
Below that, bold white: "y nadie las cuenta."
Thin accent line (#00C4A0) between the number and the text below.
Minimal, bold, mobile-first design. No watermark. No extra text. No decorative elements.
```

**Parámetros:** `--size 1024x1024 --quality medium`
