# Preset: linkedin-cover

## Cuándo aplica
Portadas y banners de LinkedIn: la imagen de fondo del perfil de la persona o de su página, o la cabecera de un artículo largo.

## Tamaños recomendados
- Banner de perfil personal: `1584×396` (cerca de 4:1); en múltiplos de 16: `1584×400`
- Banner de una página: `1128×191`; aproximado: `1136×192`
- Cabecera de artículo: `1200×627`; usar `1200×640`
- Se elige según el pedido

## Calidad recomendada
`medium`: los banners se ven grandes pero no piden el detalle fino de una infografía o un retrato.

## Referencias
Opcionales. Si aparece la persona, con su foto de referencia y la identidad bloqueada.

## Composición
- Diseño limpio y horizontal: mucho espacio libre o un degradado
- Texto centrado o a la izquierda, nunca saturado
- El nombre o el logo de la marca visible pero sin dominar
- La zona de abajo a la izquierda libre: en el perfil, la foto la tapa

## Estilo visual de la marca
- Fondo: degradado de `colors.deep` a `colors.elevated` de `brand/brand.json`, o un color sólido de la marca
- Acento: `colors.accent` en líneas, bordes o detalles
- Texto: `colors.text`, sans-serif bold
- Tono: el de la marca; transmite autoridad sin ser agresivo

## Texto en la imagen
- Una frase de posicionamiento: 8 a 10 palabras como máximo
- Un subtítulo opcional: 6 palabras más como máximo
- El nombre o el logo de la marca, si es la portada de una página

## Restricciones obligatorias
```
Horizontal banner composition. No clutter. No watermark. Clean typographic hierarchy. Ample negative space.
```

## Plantilla de prompt

```
Wide horizontal banner for LinkedIn [profile/company page/article].
[Brand gradient / solid brand color] background.
[Left/center]-aligned text: "[FRASE O NOMBRE]" in bold sans-serif, [text color], large.
[Optional subtitle]: "[texto]" in lighter weight, smaller.
[Optional: accent line / geometric element for visual interest].
Clean, minimal design. Ample negative space on [right/center] and bottom-left for the profile photo overlay.
No watermark. No decorative clutter. No extra text.
```

## Ejemplo completo

**Pedido:** el banner del perfil de la persona, con su nombre y lo que hace (de `brand/perfil.md`).

**Prompt:**
```
Wide horizontal LinkedIn profile banner.
Dark gradient background (#0C1618 to #0F1D1F).
Left-aligned text composition:
  Large bold white sans-serif: "[Nombre de la persona]"
  Smaller regular weight below: "[Lo que hace, en una línea]"
Thin accent line (#00C4A0) running horizontally below the name text.
Ample negative space on the right side and bottom-left (reserved for the profile photo crop).
Minimal, clean, professional aesthetic. No watermark. No extra elements.
```

**Parámetros:** `--size 1584x400 --quality medium`
