# Biblioteca de layouts

16 layouts. Cada uno declara **cuándo** se usa. Elegir por la forma de la idea, no por la forma del
texto: si tres ítems son en realidad tres etapas de un proceso, van en `secuencia`, no en `enumerada`.

Todo elemento visible lleva `class="reveal"` con `style="--i:N"` (N = orden desde 0). El watermark
(`marca-agua`, `marca-logo`) y las capas `atmos` / `grid-tex` NO llevan `reveal`.

## Índice por forma de la idea

| La idea es… | Layout | Superficie |
|---|---|---|
| El arranque del video | `apertura` | oscura |
| Una frase que tiene que quedar | `declaracion` · `crema-declaracion` | oscura · crema |
| Un cambio de bloque del video | `capitulo` | crema |
| Esto contra aquello | `contraste` | oscura |
| Niveles, madurez, jerarquía | `escalera` | oscura |
| Pasos en orden | `secuencia` | oscura |
| Una enumeración sin orden temporal | `enumerada` · `crema-lista` | oscura · crema |
| Un panorama de opciones | `matriz` | oscura |
| Una cifra que impacta | `dato` | oscura |
| Algo que dijo otro, o una objeción | `cita` | crema |
| Un comando, un path, un archivo | `terminal` | oscura |
| Las partes de una cosa | `anatomia` | oscura |
| Un concepto con su matiz | `duo-asimetrico` | oscura |
| Dos mundos incompatibles | `partida` | partida |

> Si la idea tiene **movimiento** (gira, se construye, se transforma, cuenta), no busques acá:
> andá a `references/escenas.md`.

## Reglas de uso (duras)

- Ningún layout se repite en dos slides consecutivas.
- Máximo **2 usos** del mismo layout por deck.
- `contraste` tiene un tope propio de **2 por deck**. Es el layout al que converge todo.
- Todo deck de 8+ slides lleva al menos una slide crema.
- Si el brief pide un tercer `contraste`, reformulá: la comparación pasa a `partida`, a `escalera`
  o a la escena `antes-despues`.

---

## CSS de primitivas

Pegar solo los bloques de los layouts usados, después del marcador `/* ===== ESCENAS` del
`<style>` del deck. **Todo en `clamp(min, Nvw, max)`**: el motor es fluido y un px fijo acá rompe la
escena vertical. Los colores van siempre con las variables del tema (`var(--accent)`,
`rgba(var(--accent-rgb), a)`), nunca con un hex. Las rejillas genéricas (`.cols-2`, `.cols-60`,
`.cols-40`, `.cols-hairline`, `.card*`, `.tabla-def`) ya vienen en `motor.css`, no las repitas.

```css
/* --- grillas --- */
/* .cols-2, .cols-60, .cols-40 y .cols-hairline ya viven en motor.css. */
.cols-2.divided { position: relative; }
.cols-2.divided::before {
  content: ""; position: absolute; left: 50%; top: 10%; bottom: 10%; width: 1px; transform: translateX(-50%);
  background: linear-gradient(180deg, transparent, rgba(var(--accent-rgb),0.5), transparent);
}

.matriz { display: grid; grid-template-columns: repeat(3, 1fr); gap: clamp(0.8rem, 1.6vw, 1.6rem); }
.matriz.dos  { grid-template-columns: repeat(2, 1fr); }

/* --- secuencia --- */
.flow { display: flex; align-items: stretch; gap: clamp(0.5rem, 1.1vw, 1.1rem); }
.flow > .card { flex: 1; align-items: center; text-align: center; }
.flow-arrow  { display: flex; align-items: center; color: var(--accent); flex-shrink: 0; }

/* --- escalera --- */
.escalera { display: flex; flex-direction: column; gap: clamp(0.5rem, 1.2vh, 1.1rem); }
.escalera .paso {
  display: flex; align-items: center; gap: clamp(1rem, 2.2vw, 2.2rem); padding: clamp(1rem, 2.2vh, 2.2rem) clamp(1.2rem, 3vw, 3rem);
  border-left: 4px solid var(--accent); border-radius: 0 var(--radius-sm) var(--radius-sm) 0;
}
/* saturación decreciente: el nivel alto pesa más */
.escalera .paso:nth-child(1) { background: rgba(var(--accent-rgb),0.20); }
.escalera .paso:nth-child(2) { background: rgba(var(--accent-rgb),0.13); }
.escalera .paso:nth-child(3) { background: rgba(var(--accent-rgb),0.08); }
.escalera .paso:nth-child(4) { background: rgba(var(--accent-rgb),0.04); }
.escalera .paso:nth-child(5) { background: rgba(var(--accent-rgb),0.02); }

/* --- enumerada --- */
.enum { display: flex; flex-direction: column; gap: clamp(0.6rem, 1.3vh, 1.2rem); }
.enum-item { display: flex; align-items: center; gap: clamp(1rem, 2.2vw, 2.2rem); padding: clamp(0.9rem, 2vh, 1.9rem) clamp(1.2rem, 3vw, 3rem); }
.enum-index  {
  font-family: var(--f-titles), sans-serif; font-weight: 900; font-size: clamp(1.8rem, 3.4vw, 3.4rem);
  color: var(--accent); font-variant-numeric: tabular-nums; min-width: 2.2ch; text-align: right;
}
.enum-item > .txt { display: flex; flex-direction: column; gap: 6px; }

/* --- terminal --- */
.terminal {
  background: var(--deep-well); border: 1px solid var(--hairline); border-radius: var(--radius-sm);
  padding: clamp(1.2rem, 2.6vw, 2.6rem) clamp(1.4rem, 3vw, 3rem); display: flex; flex-direction: column; gap: clamp(0.5rem, 1.2vh, 1.1rem);
}
.terminal .prompt { color: var(--accent); }
.terminal .comment { color: var(--text-subtle); }

/* --- anatomia --- */
.anatomia { position: relative; display: grid; grid-template-columns: 1fr minmax(200px, 0.9fr) 1fr; gap: clamp(1.2rem, 3vw, 3rem); align-items: center; }
.anatomia .nucleo {
  display: flex; flex-direction: column; align-items: center; justify-content: center; gap: clamp(0.5rem, 1.2vh, 1.2rem);
  padding: clamp(1.4rem, 3.4vw, 3.4rem); border-radius: 50%; aspect-ratio: 1;
  background: radial-gradient(circle, rgba(var(--accent-rgb),0.18) 0%, rgba(var(--accent-dim-rgb),0.10) 70%);
  border: 1px solid rgba(var(--accent-rgb),0.4);
}
.anatomia .etiquetas { display: flex; flex-direction: column; gap: clamp(1.2rem, 3vh, 2.6rem); }
.anatomia .etiqueta { display: flex; align-items: center; gap: clamp(0.7rem, 1.4vw, 1.4rem); }
.anatomia .etiquetas.der .etiqueta { flex-direction: row-reverse; text-align: right; }

/* --- cita --- */
.cita-mark {
  font-family: var(--f-titles), sans-serif; font-weight: 900; font-size: clamp(5rem, 13vw, 13rem); line-height: 0.6;
  color: var(--accent-deep); opacity: 0.25;
}
```

---

## 1. `apertura` — portada

Una sola por deck, siempre la primera. Sin fecha, sin badges.

```html
<section class="slide">
  <div class="atmos"></div><div class="grid-tex"></div>
  <div class="slide-inner center">
    <svg class="icon icon-lg icon-accent reveal" style="--i:0"><use href="#{ICONO}"/></svg>
    <div class="rule reveal" style="--i:1"></div>
    <p class="t-eyebrow reveal" style="--i:2">{KICKER}</p>
    <h1 class="t-display reveal" style="--i:3">{TITULO_DEL_VIDEO}</h1>
  </div>
</section>
```

## 2. `declaracion` — una frase sola

La idea que no necesita apoyo. Nada más en la slide.

```html
<section class="slide">
  <div class="atmos"></div><div class="grid-tex"></div>
  <div class="slide-inner center">
    <p class="t-eyebrow reveal" style="--i:0">{KICKER}</p>
    <h2 class="t-display reveal-blur" style="--i:1">{FRASE}</h2>
    <p class="t-lead reveal" style="--i:2">{APOYO_OPCIONAL}</p>
  </div>
</section>
```

## 3. `capitulo` — separador de bloque

Marca el cambio de sección del video. Va en crema: es el giro de superficie.

```html
<section class="slide surface-cream">
  <div class="slide-inner">
    <div class="rule reveal" style="--i:0"></div>
    <p class="t-eyebrow reveal" style="--i:1">PARTE {N}</p>
    <h2 class="t-display c-ink reveal" style="--i:2">{TITULO_DEL_BLOQUE}</h2>
  </div>
</section>
```

## 4. `contraste` — esto contra aquello

**Máximo 2 por deck.** Ambas columnas con texto blanco al 100%.

```html
<section class="slide">
  <div class="atmos"></div><div class="grid-tex"></div>
  <div class="slide-inner">
    <div class="slide-head">
      <div class="rule reveal" style="--i:0"></div>
      <h2 class="t-h1 reveal" style="--i:1">{TITULO}</h2>
    </div>
    <div class="cols-2 divided">
      <div class="card card-danger reveal-left" style="--i:2">
        <svg class="icon icon-danger"><use href="#i-x"/></svg>
        <p class="t-h2">{TITULO_IZQ}</p>
        <p class="t-body">{SUB_IZQ}</p>
      </div>
      <div class="card card-bright reveal-right" style="--i:3">
        <svg class="icon icon-accent"><use href="#i-check"/></svg>
        <p class="t-h2">{TITULO_DER}</p>
        <p class="t-body c-cream">{SUB_DER}</p>
      </div>
    </div>
  </div>
</section>
```

## 5. `escalera` — niveles

Jerarquía o madurez. El nivel de arriba pesa más y va perdiendo saturación hacia abajo.

```html
<section class="slide">
  <div class="atmos"></div><div class="grid-tex"></div>
  <div class="slide-inner">
    <div class="slide-head">
      <div class="rule reveal" style="--i:0"></div>
      <h2 class="t-h1 reveal" style="--i:1">{TITULO}</h2>
    </div>
    <div class="escalera">
      <div class="paso reveal-left" style="--i:2">
        <svg class="icon icon-sm icon-accent"><use href="#{ICONO_1}"/></svg>
        <div><p class="t-eyebrow">{BADGE_1}</p><p class="t-h3">{LABEL_1}</p></div>
      </div>
      <!-- repetir hasta 5 pasos, --i incremental -->
    </div>
  </div>
</section>
```

## 6. `secuencia` — pasos en orden

Tres o cuatro pasos. Si son más de cuatro, usá la escena `pipeline`.

```html
<section class="slide">
  <div class="atmos"></div><div class="grid-tex"></div>
  <div class="slide-inner">
    <div class="slide-head">
      <div class="rule reveal" style="--i:0"></div>
      <h2 class="t-h1 reveal" style="--i:1">{TITULO}</h2>
    </div>
    <div class="flow">
      <div class="card card-neutral reveal" style="--i:2">
        <svg class="icon icon-accent"><use href="#{ICONO_1}"/></svg>
        <p class="t-h3">{LABEL_1}</p><p class="t-caption">{SUB_1}</p>
      </div>
      <div class="flow-arrow reveal" style="--i:3"><svg class="icon icon-sm"><use href="#i-arrow-right"/></svg></div>
      <div class="card card-neutral reveal" style="--i:4">…</div>
      <div class="flow-arrow reveal" style="--i:5"><svg class="icon icon-sm"><use href="#i-arrow-right"/></svg></div>
      <div class="card card-bright reveal" style="--i:6">…</div>
    </div>
  </div>
</section>
```

## 7. `enumerada` — lista numerada

Sin orden temporal. Con 5+ ítems usar `.card-flat` en vez de `.card-bright`.

```html
<section class="slide">
  <div class="atmos"></div><div class="grid-tex"></div>
  <div class="slide-inner">
    <h2 class="t-h1 reveal" style="--i:0">{TITULO}</h2>
    <div class="enum">
      <div class="card card-flat enum-item reveal-left" style="--i:1">
        <span class="enum-index">01</span>
        <svg class="icon icon-sm icon-accent"><use href="#{ICONO_1}"/></svg>
        <div class="txt"><p class="t-h3">{CONCEPTO_1}</p><p class="t-caption">{SUB_1}</p></div>
      </div>
      <!-- repetir, --i incremental -->
    </div>
  </div>
</section>
```

## 8. `matriz` — panorama de opciones

Grilla de 4 a 6 bloques cortos. Tarjetas planas: la fuerza está en la cantidad.

```html
<section class="slide">
  <div class="atmos"></div><div class="grid-tex"></div>
  <div class="slide-inner">
    <div class="slide-head">
      <div class="rule reveal" style="--i:0"></div>
      <h2 class="t-h1 reveal" style="--i:1">{TITULO}</h2>
    </div>
    <div class="matriz">
      <div class="card card-flat reveal-scale" style="--i:2">
        <svg class="icon icon-accent"><use href="#{ICONO_1}"/></svg>
        <p class="t-h3">{LABEL_1}</p><p class="t-caption">{SUB_1}</p>
      </div>
      <!-- 4 a 6 bloques, --i incremental -->
    </div>
  </div>
</section>
```

## 9. `dato` — la cifra

Una cifra sola, gigante, en el acento. Nada de texto encima. Si querés que cuente sola, usá la escena
`contador`.

```html
<section class="slide">
  <div class="atmos"></div><div class="grid-tex"></div>
  <div class="slide-inner center">
    <p class="t-eyebrow reveal" style="--i:0">{KICKER}</p>
    <p class="figure figure-xl reveal-scale" style="--i:1">{CIFRA}</p>
    <div class="rule reveal" style="--i:2"></div>
    <p class="t-lead reveal" style="--i:3">{QUÉ_SIGNIFICA}</p>
  </div>
</section>
```

## 10. `cita` — lo que dice el otro

Una objeción del avatar, algo que dijo un cliente (sin su nombre), una frase ajena. Va en crema.

```html
<section class="slide surface-cream">
  <div class="slide-inner">
    <p class="cita-mark reveal" style="--i:0">"</p>
    <h2 class="t-h1 c-ink reveal" style="--i:1">{LA_FRASE}</h2>
    <div class="rule reveal" style="--i:2"></div>
    <p class="t-caption reveal" style="--i:3; color:var(--ink-soft)">{QUIÉN_LO_DICE}</p>
  </div>
</section>
```

## 11. `terminal` — comando o archivo

Solo cuando el contenido literal es código, un path o un nombre de archivo.

```html
<section class="slide">
  <div class="atmos"></div><div class="grid-tex"></div>
  <div class="slide-inner">
    <div class="slide-head">
      <div class="rule reveal" style="--i:0"></div>
      <h2 class="t-h1 reveal" style="--i:1">{TITULO}</h2>
    </div>
    <div class="terminal reveal" style="--i:2">
      <p class="t-mono comment"># {COMENTARIO}</p>
      <p class="t-mono"><span class="prompt">$</span> {COMANDO}</p>
    </div>
    <p class="t-body t-body-soft reveal" style="--i:3">{QUÉ_HACE}</p>
  </div>
</section>
```

## 12. `anatomia` — las partes de una cosa

Un núcleo central con etiquetas a los lados. Para "un agente tiene 4 elementos", "el sistema tiene
3 capas".

```html
<section class="slide">
  <div class="atmos"></div><div class="grid-tex"></div>
  <div class="slide-inner">
    <div class="anatomia">
      <div class="etiquetas reveal-left" style="--i:2">
        <div class="etiqueta"><svg class="icon icon-sm icon-accent"><use href="#{I1}"/></svg><div><p class="t-h3">{LABEL_1}</p><p class="t-caption">{SUB_1}</p></div></div>
        <div class="etiqueta"><svg class="icon icon-sm icon-accent"><use href="#{I2}"/></svg><div><p class="t-h3">{LABEL_2}</p><p class="t-caption">{SUB_2}</p></div></div>
      </div>
      <div class="nucleo reveal-scale" style="--i:0">
        <svg class="icon icon-lg icon-accent"><use href="#{ICONO_NUCLEO}"/></svg>
        <p class="t-h2">{NOMBRE}</p>
      </div>
      <div class="etiquetas der reveal-right" style="--i:3">
        <div class="etiqueta"><svg class="icon icon-sm icon-accent"><use href="#{I3}"/></svg><div><p class="t-h3">{LABEL_3}</p><p class="t-caption">{SUB_3}</p></div></div>
        <div class="etiqueta"><svg class="icon icon-sm icon-accent"><use href="#{I4}"/></svg><div><p class="t-h3">{LABEL_4}</p><p class="t-caption">{SUB_4}</p></div></div>
      </div>
    </div>
  </div>
</section>
```

## 13. `duo-asimetrico` — concepto y matiz

60/40. El concepto manda, el bloque chico lo matiza. Rompe la simetría del `contraste`.

```html
<section class="slide">
  <div class="atmos"></div><div class="grid-tex"></div>
  <div class="slide-inner">
    <div class="cols-60">
      <div class="reveal-left" style="--i:0">
        <div class="rule" style="margin-bottom:clamp(0.8rem, 2vh, 1.5rem)"></div>
        <h2 class="t-display">{CONCEPTO}</h2>
        <p class="t-lead" style="margin-top:clamp(0.8rem, 2vh, 1.5rem)">{DESARROLLO}</p>
      </div>
      <div class="card card-bright reveal-right" style="--i:1">
        <svg class="icon icon-accent"><use href="#{ICONO}"/></svg>
        <p class="t-h3">{MATIZ}</p>
        <p class="t-caption">{SUB}</p>
      </div>
    </div>
  </div>
</section>
```

## 14. `crema-declaracion` — la frase que tiene que quedar

Mismo rol que `declaracion` pero en crema. Usar una vez por deck como máximo.

```html
<section class="slide surface-cream">
  <div class="slide-inner center">
    <div class="rule reveal" style="--i:0"></div>
    <h2 class="t-display c-ink reveal-blur" style="--i:1">{FRASE}</h2>
    <p class="t-body reveal" style="--i:2; color:var(--ink-soft)">{APOYO}</p>
  </div>
</section>
```

## 15. `crema-lista` — enumeración en claro

Cuando la enumeración es el corazón del bloque y merece el giro de superficie.

```html
<section class="slide surface-cream">
  <div class="slide-inner">
    <h2 class="t-h1 c-ink reveal" style="--i:0">{TITULO}</h2>
    <div class="enum">
      <div class="card card-flat enum-item reveal-left" style="--i:1">
        <span class="enum-index" style="color:var(--accent-deep)">01</span>
        <div class="txt"><p class="t-h3 c-ink">{CONCEPTO_1}</p><p class="t-caption" style="color:var(--ink-soft)">{SUB_1}</p></div>
      </div>
      <!-- repetir -->
    </div>
  </div>
</section>
```

## 16. `partida` — dos mundos

La slide se parte: crema a la izquierda, oscura a la derecha. Para contrastes donde los dos lados
son universos distintos, no dos opciones del mismo menú.

```html
<section class="slide">
  <div class="surface-split">
    <div class="pane-cream">
      <p class="t-eyebrow reveal" style="--i:0; color:var(--accent-deep)">{LABEL_IZQ}</p>
      <h2 class="t-h1 c-ink reveal" style="--i:1">{TITULO_IZQ}</h2>
      <p class="t-body reveal" style="--i:2; color:var(--ink-soft)">{SUB_IZQ}</p>
    </div>
    <div class="pane-dark">
      <p class="t-eyebrow reveal" style="--i:3">{LABEL_DER}</p>
      <h2 class="t-h1 reveal" style="--i:4">{TITULO_DER}</h2>
      <p class="t-body t-body-soft reveal" style="--i:5">{SUB_DER}</p>
    </div>
  </div>
</section>
```
