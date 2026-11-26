# Preset: generico

## Cuándo aplica
Cualquier imagen que no encaje en los otros presets: slides de presentaciones, piezas para propuestas, ilustraciones conceptuales, imágenes para artículos, maquetas de producto.

## Tamaños recomendados
No hay uno fijo: se pregunta o se deduce del uso final.

- Presentación (16:9): `1920×1080` o `1536×864`
- Artículo o blog: `1200×640` o `1536×864`
- Pieza cuadrada: `1024×1024`
- Impresión: según los DPI y el destino final

## Calidad recomendada
Depende del caso:
- `low`: borrador o exploración rápida
- `medium`: uso digital general
- `high`: entrega final con texto fino, detalles importantes o identidad

## Referencias
Opcionales. Se usan si la persona da una imagen de estilo o de contenido base.

## Composición
Según el pedido. Principios generales:
- Jerarquía visual clara: qué es lo más importante y dónde va
- Espacio libre suficiente para que el contenido respire
- Consistencia con la marca si la pieza es pública

## Estilo visual de la marca
Si la pieza es pública o va en comunicaciones de la persona, con los colores de `brand/brand.json`:
- Fondo: `colors.deep` (oscuro) o blanco; acento: `colors.accent`; texto: `colors.text` sobre oscuro, `colors.ink` sobre claro
- Tipografía: sans-serif bold para títulos, regular para el cuerpo
- El tono, el de la marca (`brand/perfil.md` y `brand/voz.md`)

Si es una pieza interna o un concepto, el estilo puede ser más libre.

## Texto en la imagen
Según el pedido. Siempre:
- El texto literal entre comillas en el prompt
- La tipografía y la posición, si importan
- `quality=high` si hay texto chico

## Restricciones obligatorias
```
No watermark. No extra text not specified in the prompt. No stock photography aesthetic unless explicitly requested.
```

## Plantilla de prompt

```
[Describir el tipo de imagen y su uso].
[Background/scene: color, textura, contexto].
[Subject: qué es lo principal, dónde está, cómo se ve].
[Key details: materiales, estilo, composición, framing, lighting].
[Text if any: "[texto]" in [style], [position]].
[Constraints: no watermark, no extra text, preserve X, etc.].
```

## Notas de uso

Para una pieza genérica, si no está claro, **se le pregunta a la persona**:
1. ¿Para qué se va a usar? (plataforma o contexto)
2. ¿Qué tamaño necesita? (o qué proporción)
3. ¿Es entrega final o borrador?

Con eso, se eligen la calidad y el tamaño antes de generar.
