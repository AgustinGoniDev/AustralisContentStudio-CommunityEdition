# Preset: linkedin-infografia

## Cuándo aplica
Infografías para LinkedIn: una pieza visual que explica un concepto, un proceso, un método, un dato o una comparación. Pensadas para el feed, donde se leen rápido y se guardan para después.

## Tamaños recomendados
- Cuadrado (el más común en el feed): `1024×1024`
- Vertical (más espacio para contenido): `1024×1536`
- Se elige según la cantidad de contenido

## Calidad recomendada
`high`: las infografías tienen texto y elementos ordenados; con calidad baja se pierde la lectura.

## Referencias
Por lo general no hacen falta. Opcionales si la persona quiere un estilo de referencia.

## Composición
- Jerarquía visual clara: título → puntos o datos clave → fuente o pedido
- Secciones bien separadas, con espacio libre generoso
- Íconos simples y consistentes (flat)
- Sin saturar de texto: si hay mucho contenido, se proponen dos imágenes

## Estilo visual de la marca
- Clara: fondo blanco o gris muy claro (#F5F5F5), acento `colors.accent_deep` de `brand/brand.json` (o `colors.accent` si se lee bien sobre blanco), texto `colors.ink`
- Oscura: fondo `colors.deep`, texto `colors.text`, acento `colors.accent`
- Tipografía: sans-serif limpia, nunca más de dos pesos (bold para títulos, regular para el cuerpo)
- Tono: profesional y confiable, no colorido ni festivo

## Texto en la imagen
- Título: claro y directo, 8 a 10 palabras como máximo, entre comillas en el prompt
- Puntos o datos: 5 o 6 como máximo, para que se lea
- La marca, chica, abajo a la derecha o a la izquierda
- La tipografía, explícita: `clean sans-serif, dark on white, high contrast`

## Restricciones obligatorias
```
Clean layout, ample white space. No decorative clutter. No stock photo elements. No watermark. No extra text not specified in the prompt. Consistent icon style throughout.
```

## Plantilla de prompt

```
[White/dark] background infographic for LinkedIn.
Title at top: "[TÍTULO]" in bold sans-serif, [color].
[N] key points listed vertically, each with a simple flat icon on the left:
  1. "[punto 1]"
  2. "[punto 2]"
  ...
[Optional: bottom section with a stat or call to action: "[texto]"]
[Optional: brand name small text bottom-right]
Typography: clean sans-serif, consistent weight hierarchy (bold titles, regular body).
Ample white space between sections. No decorative elements. No watermark. No extra text.
```

## Ejemplo completo

**Pedido:** una infografía sobre tres señales de que un proceso pide ordenarse, con la paleta de partida.

**Prompt:**
```
White background LinkedIn infographic.
Title at top: "3 SEÑALES DE QUE TU PROCESO PIDE ORDEN" in bold dark sans-serif (#0C1618), large.
Accent line (#00A886) below the title.
Three sections listed vertically with spacing, each with a minimal flat icon on the left:
  1. Bold: "Todo pasa por una persona" — Regular: "Si falta un día, se frena todo"
  2. Bold: "Nadie sabe dónde está el dato" — Regular: "Se pregunta por chat lo que debería estar escrito"
  3. Bold: "Se hace lo mismo cada semana" — Regular: "Y cada semana se hace distinto"
Typography: clean sans-serif, #0C1618 text, high contrast.
Ample white space. No decorative clutter. No watermark. No extra text.
```

**Parámetros:** `--size 1024x1024 --quality high`
