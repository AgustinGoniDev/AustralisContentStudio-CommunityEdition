---
name: generar-imagen
description: "Trigger: generá una imagen, creá una imagen, armá la miniatura del video, hacé una infografía para LinkedIn, creá una miniatura con mi cara, necesito una imagen para, /generar-imagen. Genera imágenes con la API de OpenAI (gpt-image-2) para miniaturas de YouTube, infografías y portadas de LinkedIn, posts e historias de Instagram y piezas sueltas, con fotos de referencia de la persona, logos y los colores de brand/brand.json. Es opcional y cuesta plata: pide OPENAI_API_KEY (/conectar). Deja el archivo como borrador en workspace/imagenes/; no publica."
license: MIT
metadata:
  author: australis-ai
  version: "1.0"
---

# Generar una imagen

Genera una imagen con la API de OpenAI y la deja como borrador en `workspace/imagenes/`. Cada pedido
se adapta al uso final con un preset, y los parámetros se deciden caso por caso: acá no hay valores
fijos.

Para preservar identidad (la cara de la persona en una miniatura) o incorporar un logo, la API se usa
en modo edición con imágenes de referencia.

**Esta capacidad cuesta plata.** Cada corrida es una llamada paga a la API de OpenAI. Antes de
ejecutar se muestra el comando y se espera el visto bueno; una iteración es un cambio por vez, no
cinco variantes a ver cuál sale.

## Qué necesita

- **`OPENAI_API_KEY`**: una clave **paga** de la plataforma de OpenAI, que no es la suscripción de
  ChatGPT. Se conecta con `/conectar`, bloque OpenAI: la persona la pega en `.env` desde el editor y se
  prueba con `python tools/setup/connections.py probar openai`.
- **La librería `openai`**, una vez: `uv sync --extra images`, o `pip install -e ".[images]"` con
  `venv`.

Sin la clave la capacidad **no corre y no hay modo degradado**: el script sale con código 3 y el JSON
dice qué falta. Se avisa y se para; no se simula una imagen ni se propone otra herramienta.

## Pasos

### 1. Verificar el entorno

```bash
python tools/setup/connections.py estado
```

Si el bloque OpenAI no está configurado, parar acá y decirlo:

> Esta capacidad necesita una clave paga de la API de OpenAI. Se conecta con `/conectar` (bloque
> OpenAI): la pegás en `.env` desde el editor. Se saca en https://platform.openai.com/api-keys.

No se abre `.env` para leer el valor: alcanza con saber si la clave tiene valor.

### 2. Elegir el preset

| Preset | Cuándo |
|---|---|
| `yt-thumbnail` | Miniaturas de YouTube |
| `linkedin-infografia` | Infografías y piezas que explican un concepto para LinkedIn |
| `linkedin-cover` | Portadas y banners de perfil o de artículo |
| `instagram-post` | Posts de feed, cuadrados u horizontales |
| `instagram-story` | Historias verticales |
| `generico` | Cualquier otra pieza, sin plataforma definida |

Si no está claro, preguntar antes de seguir.

### 3. Cargar el contexto, antes de redactar el prompt

Siempre: `PROMPTING_GUIDE.md` de esta carpeta y el archivo del preset en `presets/`.

Además, lo de la persona: los colores de `brand/brand.json` (`colors`: `deep`, `accent`, `text`,
`cream`…; los presets dicen cuál va dónde), su nombre de marca (`name`), y su voz (`brand/voz.md`)
para el texto que va dentro de la imagen. Si `brand/brand.json` sigue con el tema de partida
(`theme` lo dice), se avisa en una línea: la imagen va a salir con esos colores hasta que la persona
cargue los suyos con `/arranque`.

### 4. Decidir los parámetros, caso por caso

- **`--size`**: la resolución del uso final. Reglas de gpt-image-2: los dos lados múltiplos de 16,
  lado máximo menor a 3840 px, proporción hasta 3:1, total entre 655.360 y 8.294.400 píxeles. No pasar
  de 2560 en un lado salvo pedido explícito.
- **`--quality`**: `high` para texto chico, identidad a preservar o entrega final; `medium` para la
  mayoría; `low` para un borrador.
- **`--reference`**: cuando el pedido dice «con mi cara», «usando esta imagen», o el preset lo exige.
  Las fotos de la persona van en `brand/assets/refs/` (si el repositorio va a ser público, mejor en
  `workspace/refs/`, que no se versiona). Si no se especificó cuál, preguntar.
- **`--model`**: por defecto `gpt-image-2`. `gpt-image-1-mini` solo si se pide velocidad o costo bajo.

### 5. Decidir si va Visual DNA (solo `yt-thumbnail`)

Visual DNA es un párrafo técnico de estilo extraído de una miniatura previa, que se repite literal en
el prompt para que la serie se vea consistente.

Va cuando el pedido dice «mismo estilo que la miniatura anterior», «como la miniatura del video X» o
«que sea consistente con la serie», o cuando se pasa una imagen de estilo.

No va en la primera miniatura de una serie, ni si nadie mencionó consistencia. **Nunca se inventa**:
se extrae mirando una imagen real.

Si va:

1. Resolver la ruta de la miniatura de referencia.
2. **Leer la imagen** y extraer el párrafo en inglés, técnico, de 3 a 5 líneas: paleta (2 a 4 colores
   hex), iluminación, tipo de render, texturas, tipografía y composición base.
3. **Mostrarle el párrafo a la persona** antes de generar, para que lo corrija.
4. Incluirlo literal en el prompt:
   `Visual style (preserve exactly): <párrafo>. Do not modify these style attributes.`
5. Pasar la imagen con `--reference-style`.
6. Repetir el bloque idéntico en cada iteración.

### 6. Resolver los logos

Solo si el pedido nombra una empresa, herramienta o producto con logo conocido.

**No hay una tabla de nombres de archivo en este documento, a propósito**: una tabla se desactualiza
sin que nadie lo note. Se lista la carpeta y se usa lo que hay:

```bash
ls brand/assets/logos/
```

Para cada herramienta nombrada, buscar su archivo en esa lista. Si está, agregar
`--logo brand/assets/logos/<archivo>`. Si no está, **avisar y esperar**:

> El logo de X no está en `brand/assets/logos/`. Lo sumás ahí, o sigo sin él y lo dibuja desde texto,
> que sale menos preciso.

Nunca seguir en silencio.

En el prompt, cada logo se indexa como una referencia más:
`Image 1: photo of the channel host. Image 2: <tool> logo. Image 3: <tool> logo.`, con su posición y
tamaño (`Place Image 2 top-left corner, ~120px wide`), más la restricción
`Preserve exact logo geometry, colors, and proportions. Do not stylize or redraw logos.`

### 7. Redactar el prompt

Según `PROMPTING_GUIDE.md`:

1. Orden: fondo y escena → sujeto → logos → texto → Visual DNA → restricciones.
2. Siempre en inglés. El texto que va dentro de la imagen, en el idioma de la persona.
3. El texto que va dentro de la imagen, entre comillas dobles y en mayúsculas si es titular.
4. Restricciones negativas al final: `no watermark`, `no extra text`, `no logos other than those
   provided`.
5. Con `--reference` y personas: `Do not change face, hair, skin tone, body shape`.

### 8. Resolver la ruta de salida

```
workspace/imagenes/<AAAA-MM-DD>-<slug>/<preset>-<slug>.png
```

`<slug>` en kebab, sin tildes, hasta cuatro palabras. Las variaciones de `--n` quedan al lado con
sufijo `-v2`, `-v3`.

### 9. Mostrar el comando y esperar

Antes de gastar, mostrar el comando entero y el prompt final. Para verificar el armado sin llamar a
la API está `--dry-run`, que chequea la clave, el tamaño y que existan las referencias, imprime lo que
se iba a mandar y sale sin gastar:

```bash
python .claude/skills/generar-imagen/scripts/generate.py \
  --prompt "..." \
  --output "workspace/imagenes/<AAAA-MM-DD>-<slug>/<preset>-<slug>.png" \
  --size <WxH> \
  --quality <low|medium|high> \
  [--reference brand/assets/refs/<foto>] \
  [--logo brand/assets/logos/<archivo>] \
  [--reference-style <ruta de la miniatura previa>] \
  [--n <variaciones>] \
  [--background <transparent|opaque|auto>] \
  [--dry-run]
```

El script imprime JSON al stdout. Con `success: false` se reporta el `error` tal cual y se para (sale
con 3 si falta la clave, con 1 en cualquier otro error). El JSON trae `references_breakdown` con
`identity`, `logos` y `style`: qué se le pasó al modelo.

### 10. Escribir el estado y entregar

Al lado del PNG, `imagen.json`:

```json
{
  "tipo": "imagen",
  "titulo": "…",
  "estado": "borrador",
  "creado_en": "AAAA-MM-DDTHH:MM:SS-03:00",
  "preset": "yt-thumbnail",
  "modelo": "gpt-image-2",
  "size": "1536x864",
  "quality": "high",
  "prompt": "…",
  "referencias": {"identity": [], "logos": [], "style": []},
  "visual_dna": null,
  "archivos": ["yt-thumbnail-<slug>.png"]
}
```

Mirar la imagen con Read antes de entregarla. Reportar la ruta, los parámetros, el prompt final y, si
se extrajo Visual DNA, el párrafo, que es lo que se reusa en la próxima de la serie. Una miniatura
para YouTube la sube `publicar-yt-video` si la persona la pide (la convierte a JPEG 1280x720).

## Dónde se decide

| Situación | Qué se hace |
|---|---|
| Falta `OPENAI_API_KEY` | Se para y se dice qué falta (`/conectar`). No se simula ni se propone otra herramienta |
| Falta el logo de una herramienta nombrada | Se avisa y se espera. Nunca se sigue en silencio |
| `yt-thumbnail` con una persona y sin `--reference` | Se pregunta qué foto. No se genera una cara inventada |
| Primera miniatura de una serie | Sin Visual DNA: no hay de dónde extraerlo |
| La persona pide varias versiones | Una iteración por vez, cambiando una sola cosa. `--n` multiplica el costo de la corrida |

## Nunca

- **Publicar.** La imagen queda como borrador en la carpeta y la sube la persona.
- **Correr sin mostrar antes el comando y el prompt.** Cada corrida cuesta.
- **Inventar el Visual DNA.** Se extrae de una imagen real o no va.
- **Redactar el prompt sin haber cargado `PROMPTING_GUIDE.md` y el preset.**
- **Abrir `.env` para leer la clave.** Alcanza con saber si tiene valor.
- **Seguir sin un logo que el pedido nombraba**, sin decirlo.
- **Generar la cara de alguien sin una foto suya de referencia**, ni la de una persona que no dio su
  permiso.
