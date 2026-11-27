# Logos de herramientas

Cuando la slide habla de una herramienta o un producto con nombre, su logo real le da anclaje y color
que un ícono genérico no da. Cuando habla del concepto, va un ícono de trazo (`references/iconos.md`).

**Los logos son marcas registradas de sus dueños.** El estudio no trae ninguno: los bajás vos, a
pedido, y usarlos en tu contenido es tu responsabilidad. Antes de mostrar un logo en un video, revisá
las reglas de uso de esa marca.

**Los logos van A COLOR.** Un logo aplanado a un solo color se ve barato, y además ya no es la marca.
Ese color es, muchas veces, lo único vivo de la slide.

**Logos e íconos son sistemas distintos.** El ícono es de trazo, monocromo, hereda `currentColor`
(`.icon`). El logo es relleno y trae sus colores adentro (`.logo`). No los pongas en la misma fila:
uno de trazo al lado de uno macizo lee desparejo.

## Dónde viven

En `brand/assets/logos.svg`, la biblioteca única del estudio: un `<symbol id="l-<slug>">` por logo.
La usan el deck, el tablero (`armar-presentacion-canvas`), el carrusel (`armar-carrusel`) y las
tarjetas animadas de la edición. Arranca vacía.

## Cómo se suma uno

De **svgl.app**, que publica el SVG de cada marca con sus colores. **Nunca se dibuja un logo a mano ni
se recolorea.** Desde la raíz del repositorio:

```bash
node .claude/skills/armar-presentacion-yt/assets/traer-logos.js <marca> [<marca>...]
```

El nombre es el de la marca tal como lo busca svgl (`github`, `"google drive"`). El script escribe
`brand/assets/logos.svg`; los que ya están se saltean, salvo con `--force`. Necesita red.

Varias marcas traen dos variantes y el script baja las dos:

| ID | Para |
|---|---|
| `l-{slug}` | superficie oscura (la variante `dark` de svgl) |
| `l-{slug}-crema` | superficie clara (la variante `light`) |

Si la marca trae una sola variante, esa sirve para las dos superficies. **Chequeá siempre el logo
sobre la superficie donde va a ir:** un logo blanco desaparece sobre crema; ahí va su variante
`-crema` si existe, y si no, se le pone un `.logo-chip` oscuro de fondo.

> La búsqueda de svgl es difusa: el primer resultado puede ser otro producto de la misma empresa.
> El script prefiere el título exacto y avisa con `~` cuando tuvo que resolver a otra cosa. **Leé esa
> línea.** Si resolvió mal, pasá el nombre completo entre comillas.

**Si svgl no tiene la marca**, bajá el SVG oficial de la página de prensa de esa marca y pegalo a mano en
`brand/assets/logos.svg` como `<symbol id="l-{slug}" viewBox="…">…</symbol>`, conservando sus
`fill`. Un logo que trae `<style>` adentro puede chocar con otro en la misma página: el script lo
avisa con `!`.

## Uso en el deck

Se pegan en el sprite del deck solo los `<symbol>` que usa, copiados de `brand/assets/logos.svg`:

```html
<svg class="logo"><use href="#l-{slug}"/></svg>
```

| Clase | Tamaño | Cuándo |
|---|---|---|
| `.logo-xl` | 160px | El logo es el tema de la slide |
| `.logo-lg` | 88px | Protagonista de una card |
| `.logo` | 56px | Dentro de un chip o una card |
| `.logo-sm` | 40px | En línea con texto |

### Patrones

**Chip con nombre** (el default para nombrar una herramienta):

```html
<div class="logo-chip reveal" style="--i:2">
  <svg class="logo"><use href="#l-{slug}"/></svg>
  <p class="t-h3">{NOMBRE_DE_LA_HERRAMIENTA}</p>
</div>
```

**Chapa sobre la costura de una slide partida**: nombra lo que es COMÚN a los dos lados:

```html
<div class="split-badge-wrap">
  <div class="split-badge reveal" style="--i:0">
    <svg class="logo-sm"><use href="#l-{slug}"/></svg>
    <p class="t-body">{LO_QUE_COMPARTEN}</p>
  </div>
</div>
```

**Fila de stack**: `.logo-row` con `.logo-chip` adentro, cuando el conjunto de herramientas ES el
contenido.

## Reglas

- **Nunca el mismo logo dos veces en una slide.** Si la idea es "es la misma herramienta", va UNA
  sola vez, en una chapa que abarque los dos lados. Repetirlo lee como un error de maquetación.
- **Máximo 4 logos por slide**, salvo una fila de stack explícita.
- El logo no reemplaza al título. Acompaña.
- Si la slide habla del concepto y no del producto, va **ícono**, no logo. "Memoria" es `i-database`,
  no el logo de una base de datos concreta.
- Si la persona no confirma un logo (paso 3 de la skill), va el nombre de la herramienta en texto.
