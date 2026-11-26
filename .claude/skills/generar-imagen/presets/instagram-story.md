# Preset: instagram-story

## Cuándo aplica
Historias verticales de Instagram: formato 9:16, duran 24 horas, mucha interacción. Pueden ser adelantos de contenido, encuestas visuales, detrás de escena, pedidos directos o versiones verticales de un post.

## Tamaños recomendados
- Historia estándar: `1024×1792` (cerca de 9:16)
- Más cuadrada: `1024×1536`
- `1024×1792` por defecto

## Calidad recomendada
`medium`: las historias son efímeras; `high` solo en casos especiales.

## Referencias
Opcionales, igual que en los otros presets.

## Composición
- **Zonas seguras**: 250 px arriba y abajo sin texto importante (ahí van los controles de Instagram)
- Composición vertical: el elemento principal al centro, el texto arriba o abajo
- Visual fuerte y con energía: las historias compiten con el contenido personal de los contactos
- Un pedido si aplica: una flecha o un texto de acción abajo al centro

## Estilo visual de la marca
- La misma paleta que el post: los colores de `brand/brand.json`
- Fondos sólidos, degradados o con textura sutil, sin elementos que distraigan
- Tipografía: bold, legible en la pantalla entera del celular

## Texto en la imagen
- Texto principal: 5 a 8 palabras como máximo
- Nada de párrafos: si hay texto largo, varias historias
- Un pedido explícito si la historia tiene un objetivo de conversión

## Restricciones obligatorias
```
Vertical 9:16 composition. Safe zones top and bottom (no critical text in top/bottom 250px). No watermark. No extra text. Mobile-optimized bold design.
```

## Plantilla de prompt

```
Vertical 9:16 story format for Instagram. [Brand-color] background.
Safe zones: no critical text in top or bottom 250px.
[Visual element: e.g., bold typography, person, abstract shape] centered vertically.
[Top area (safe zone)]: optional small brand element or tag.
[Center]: "[TEXTO PRINCIPAL]" in bold large sans-serif, [color], high contrast.
[Optional secondary]: "[texto secundario]" smaller weight below.
[Bottom area (safe zone)]: optional call to action "[texto]" with arrow or minimal indicator.
Bold, energetic, mobile-first. No watermark. No extra text.
```

## Ejemplo completo

**Pedido:** una historia que adelanta el video de la semana, con la paleta de partida.

**Prompt:**
```
Vertical 9:16 Instagram story format. Dark gradient background (#0C1618 to #0F1D1F).
Safe zones respected: no critical elements in top or bottom 250px.
Center: large bold white text "¿Tu planilla" followed on the next line by bold accent-colored (#00C4A0) "te avisa" then bold white "algo?" — stacked vertically, centered, very large sans-serif.
Below text: thin white divider line.
Below divider: regular white smaller text "Video nuevo, link en la bio".
Energetic, bold, high contrast. No watermark. No extra text.
```

**Parámetros:** `--size 1024x1792 --quality medium`
