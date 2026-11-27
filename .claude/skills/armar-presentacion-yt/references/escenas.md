# Escenas animadas

Una escena **anima la idea**, no la aparición de la idea: en vez de exportar un video con un ciclo
girando, la slide lo hace sola. El CSS de cada escena se pega en el `<style>` del deck, después del
marcador `/* ===== ESCENAS`, y usa solo las variables del tema para los colores y las familias.

## Contrato de escena

- Se dispara sola cuando la slide se activa: el motor le pone `.playing` a la slide.
- Se **repite con la tecla R** sin recargar el deck. Es lo que permite rehacer el take.
- Corre una vez y queda quieta, salvo `ciclo`, que es el único loop permitido (la idea ES el loop).
- Respeta `prefers-reduced-motion` porque el motor neutraliza todo bajo esa media query. Toda escena
  debe quedar **legible en su estado final** si la animación no corre.

## Cuándo usar una escena

| La idea… | Escena |
|---|---|
| Gira, se retroalimenta, no termina | `ciclo` |
| Es una magnitud que impacta | `contador` |
| Son 4+ pasos encadenados | `pipeline` |
| Es una transformación de A a B | `antes-despues` |
| Es una forma, un recorrido, un mapa | `trazado` |
| Se arma con piezas | `construccion` |
| Es "de todo esto, importa una" | `enfoque` |
| Es una comparación de magnitudes | `barras` |
| Va y viene y nunca cierra | `cadena` |

**Todo deck de 6 slides o más lleva al menos una escena.** Sin escena, el deck es un carrusel de
cards y se nota.

---

## 1. `ciclo` — el loop

El único loop permitido. El anillo se dibuja, los nodos se encienden en secuencia y un punto orbita
de forma continua.

```css
/* ciclo */
.ciclo-partido { display: grid; grid-template-columns: 1fr 1.15fr; gap: clamp(1.2rem, 3vw, 3.4rem); align-items: center; }
.ciclo-svg { width: 100%; height: auto; max-height: 60vh; }
.ciclo-svg.mini { width: clamp(170px, 27vh, 330px); height: auto; }
.ciclo-anillo { fill: none; stroke: var(--accent); stroke-width: 4; stroke-dasharray: 1760; stroke-dashoffset: 1760; }
.playing .ciclo-anillo { animation: cicloDraw 1600ms var(--ease-scene) forwards; }
@keyframes cicloDraw { to { stroke-dashoffset: 0; } }
.ciclo-nodo { opacity: 0; transform: scale(0.6); transform-origin: center; transform-box: fill-box; }
.playing .ciclo-nodo { animation: cicloNodo 500ms var(--ease-reveal) forwards; }
.playing .ciclo-nodo:nth-of-type(1) { animation-delay: 1500ms; }
.playing .ciclo-nodo:nth-of-type(2) { animation-delay: 1800ms; }
.playing .ciclo-nodo:nth-of-type(3) { animation-delay: 2100ms; }
.playing .ciclo-nodo:nth-of-type(4) { animation-delay: 2400ms; }
@keyframes cicloNodo { to { opacity: 1; transform: scale(1); } }
.ciclo-nodo circle { fill: var(--deep); stroke: var(--accent); stroke-width: 3; }
.ciclo-nodo text { fill: var(--accent); font-family: var(--f-titles), sans-serif; font-weight: 900; font-size: 28px; }
.ciclo-orbita circle { fill: var(--accent); }
.ciclo-orbita { transform-origin: 360px 360px; transform-box: view-box; opacity: 0; }
.playing .ciclo-orbita { animation: cicloFade 400ms 2400ms forwards, cicloSpin 4s 2400ms linear infinite; }
@keyframes cicloSpin { to { transform: rotate(360deg); } }
@keyframes cicloFade { to { opacity: 1; } }
.ciclo-labels { display: flex; flex-direction: column; gap: clamp(0.6rem, 1.4vh, 1.4rem); }
```

```html
<section class="slide">
  <div class="atmos"></div><div class="grid-tex"></div>
  <div class="slide-inner">
    <div class="ciclo-partido">
      <svg class="ciclo-svg" viewBox="0 0 720 720">
        <circle class="ciclo-anillo" cx="360" cy="360" r="280"/>
        <!-- Los nodos van numerados: un círculo vacío lee como inacabado.
             4 nodos → 12/3/6/9 en punto. 3 nodos → cy=80 / (602,500) / (118,500). -->
        <g class="ciclo-nodo">
          <circle cx="360" cy="80" r="34"/>
          <text x="360" y="80" text-anchor="middle" dominant-baseline="central">1</text>
        </g>
        <!-- repetir por nodo, cambiando cx/cy y el número. Los colores y la letra los pone el CSS -->
        <g class="ciclo-orbita"><circle cx="360" cy="80" r="13"/></g>
      </svg>
      <div class="ciclo-labels">
        <div class="rule reveal" style="--i:0"></div>
        <h2 class="t-h1 reveal" style="--i:1">{TITULO}</h2>
        <p class="t-lead reveal" style="--i:2">{QUÉ_PASA_EN_EL_CICLO}</p>
      </div>
    </div>
  </div>
</section>
```

## 2. `contador` — la cifra que sube

El motor ya maneja `data-count-to`. Atributos: `data-count-from`, `data-count-dur`,
`data-count-decimals`, `data-count-prefix`, `data-count-suffix`.

```html
<section class="slide">
  <div class="atmos"></div><div class="grid-tex"></div>
  <div class="slide-inner center">
    <p class="t-eyebrow reveal" style="--i:0">{KICKER}</p>
    <p class="figure figure-xl" data-count-to="95" data-count-suffix="%" data-count-dur="1800">0%</p>
    <div class="rule reveal" style="--i:1"></div>
    <p class="t-lead reveal" style="--i:2">{QUÉ_SIGNIFICA}</p>
  </div>
</section>
```

## 3. `pipeline` — pasos encadenados

La línea se dibuja y cada paso aparece cuando la línea lo alcanza.

```css
/* pipeline: cruza en ventana ancha, baja en ventana alta */
.escena-pipeline { position: relative; padding: clamp(0.6rem, 1.6vh, 1.8rem) 0; --punto: clamp(44px, 4.6vw, 78px); }
.pipe-linea { position: absolute; left: 0; right: 0; top: calc(clamp(0.6rem, 1.6vh, 1.8rem) + var(--punto) / 2); height: 2px; background: var(--accent); transform: scaleX(0); transform-origin: left center; }
.playing .pipe-linea { animation: pipeDraw 1800ms var(--ease-scene) forwards; }
@keyframes pipeDraw { to { transform: scaleX(1); } }
.pipe-pasos { position: relative; display: flex; justify-content: space-between; gap: clamp(0.4rem, 1.2vw, 1.2rem); }
.pipe-paso { display: flex; flex-direction: column; align-items: center; gap: clamp(0.35rem, 0.9vh, 0.9rem); flex: 1; text-align: center; opacity: 0; transform: translateY(18px); }
.playing .pipe-paso { animation: pipeIn 460ms var(--ease-reveal) forwards; }
.playing .pipe-paso:nth-child(1) { animation-delay: 300ms; }
.playing .pipe-paso:nth-child(2) { animation-delay: 700ms; }
.playing .pipe-paso:nth-child(3) { animation-delay: 1100ms; }
.playing .pipe-paso:nth-child(4) { animation-delay: 1500ms; }
@keyframes pipeIn { to { opacity: 1; transform: translateY(0); } }
.pipe-punto { width: var(--punto); height: var(--punto); border-radius: 50%; display: flex; align-items: center; justify-content: center; background: var(--deep); border: 2px solid var(--accent); color: var(--accent); flex-shrink: 0; }
```

```html
<section class="slide">
  <div class="atmos"></div><div class="grid-tex"></div>
  <div class="slide-inner">
    <div class="slide-head">
      <div class="rule reveal" style="--i:0"></div>
      <h2 class="t-h1 reveal" style="--i:1">{TITULO}</h2>
    </div>
    <div class="escena-pipeline">
      <div class="pipe-linea"></div>
      <div class="pipe-pasos">
        <div class="pipe-paso">
          <div class="pipe-punto"><svg class="icon icon-sm"><use href="#{I1}"/></svg></div>
          <p class="t-h3">{PASO_1}</p><p class="t-caption">{SUB_1}</p>
        </div>
        <!-- hasta 5 pasos -->
      </div>
    </div>
  </div>
</section>
```

## 4. `antes-despues` — la transformación

Un panel cubre al otro y se corre para revelarlo. Reemplaza al `contraste` cuando la idea es que A
**se convierte en** B, no que A y B compiten.

```css
/* antes / despues */
.escena-ad { position: relative; overflow: hidden; border-radius: var(--radius); height: clamp(230px, 42vh, 500px); }
.ad-panel { position: absolute; inset: 0; display: flex; flex-direction: column; justify-content: center; gap: clamp(0.4rem, 1vh, 1rem); padding: clamp(1.2rem, 3vw, 3.2rem); }
.ad-antes { background: linear-gradient(160deg, rgba(var(--danger-rgb),0.13), rgba(var(--danger-rgb),0.04)); z-index: 2; clip-path: inset(0 0 0 0); }
.ad-despues { background: linear-gradient(160deg, rgba(var(--accent-rgb),0.16), rgba(var(--accent-dim-rgb),0.26)); z-index: 1; }
.playing .ad-antes { animation: adWipe 900ms 1400ms var(--ease-scene) forwards; }
@keyframes adWipe { to { clip-path: inset(0 100% 0 0); } }
.ad-linea { position: absolute; top: 0; bottom: 0; width: 3px; background: var(--accent); left: 0; z-index: 3; opacity: 0; }
.playing .ad-linea { animation: adLinea 900ms 1400ms var(--ease-scene) forwards; }
@keyframes adLinea { 0% { left: 0; opacity: 1; } 99% { opacity: 1; } 100% { left: 100%; opacity: 0; } }
```

```html
<section class="slide">
  <div class="atmos"></div><div class="grid-tex"></div>
  <div class="slide-inner">
    <div class="slide-head">
      <div class="rule reveal" style="--i:0"></div>
      <h2 class="t-h1 reveal" style="--i:1">{TITULO}</h2>
    </div>
    <div class="escena-ad">
      <div class="ad-panel ad-despues">
        <svg class="icon icon-lg icon-accent"><use href="#i-check"/></svg>
        <p class="t-display">{DESPUES}</p><p class="t-lead">{SUB_DESPUES}</p>
      </div>
      <div class="ad-panel ad-antes">
        <svg class="icon icon-lg icon-danger"><use href="#i-x"/></svg>
        <p class="t-display">{ANTES}</p><p class="t-lead">{SUB_ANTES}</p>
      </div>
      <div class="ad-linea"></div>
    </div>
  </div>
</section>
```

## 5. `trazado` — el dibujo que se hace solo

Cualquier `path` SVG se dibuja. Sirve para mapas, recorridos, flechas curvas, formas conceptuales.

```css
.traza { fill: none; stroke: var(--accent); stroke-width: 3; stroke-linecap: round; vector-effect: non-scaling-stroke; }
.traza[data-len] { stroke-dasharray: var(--len); stroke-dashoffset: var(--len); }
.playing .traza { animation: trazaDraw 1600ms var(--ease-scene) forwards; }
@keyframes trazaDraw { to { stroke-dashoffset: 0; } }
```

Poner en `style` de cada path un `--len` mayor o igual al largo real del trazo (sobrar no rompe,
faltar sí). Para un path de ~1200px de recorrido: `style="--len:1400"`.

```html
<svg viewBox="0 0 1400 600" style="width:100%;height:auto;max-height:52vh">
  <path class="traza" data-len style="--len:1600" d="{PATH_D}"/>
</svg>
```

## 6. `construccion` — se arma por piezas

Bloques que caen en su lugar uno por uno. Para "un sistema tiene estas partes".

```css
.escena-build { display: grid; grid-template-columns: repeat(3, 1fr); gap: clamp(0.8rem, 1.8vw, 1.8rem); }
.build-pieza { opacity: 0; transform: translateY(2.5vh) scale(0.94); }
.playing .build-pieza { animation: buildIn 560ms var(--ease-reveal) forwards; }
.playing .build-pieza:nth-child(1) { animation-delay: 200ms; }
.playing .build-pieza:nth-child(2) { animation-delay: 480ms; }
.playing .build-pieza:nth-child(3) { animation-delay: 760ms; }
.playing .build-pieza:nth-child(4) { animation-delay: 1040ms; }
.playing .build-pieza:nth-child(5) { animation-delay: 1320ms; }
.playing .build-pieza:nth-child(6) { animation-delay: 1600ms; }
@keyframes buildIn { to { opacity: 1; transform: translateY(0) scale(1); } }
```

## 7. `enfoque` — de todo esto, importa una

Todo aparece parejo, después todo menos una se atenúa. El presentador habla mientras se atenúa.

```css
.escena-foco .foco-item { transition: opacity 700ms var(--ease-reveal), filter 700ms var(--ease-reveal); }
.playing .escena-foco .foco-item:not(.destacado) { animation: focoDim 700ms 2000ms var(--ease-reveal) forwards; }
@keyframes focoDim { to { opacity: 0.28; filter: blur(3px); } }
.playing .escena-foco .destacado { animation: focoUp 700ms 2000ms var(--ease-reveal) forwards; }
@keyframes focoUp { to { transform: scale(1.06); } }
```

> Excepción a la regla de opacidad: acá el atenuado es el mensaje, y el elemento atenuado sigue
> siendo un bloque completo, no texto suelto. No se usa para "esto no es para vos".

## 8. `barras` — magnitudes comparadas

```css
.escena-barras { display: flex; flex-direction: column; gap: clamp(0.9rem, 2vh, 2rem); }
.barra-fila { display: grid; grid-template-columns: minmax(140px, 0.4fr) 1fr minmax(80px, 0.16fr); gap: clamp(0.9rem, 2vw, 2rem); align-items: center; }
.barra-track { height: clamp(24px, 3.4vh, 46px); background: rgba(var(--text-rgb),0.05); border-radius: 8px; overflow: hidden; }
.barra-fill  { height: 100%; background: linear-gradient(90deg, var(--accent-dim), var(--accent)); border-radius: 8px; transform: scaleX(0); transform-origin: left center; }
.playing .barra-fill { animation: barraGrow 1200ms var(--ease-scene) forwards; }
.playing .barra-fila:nth-child(1) .barra-fill { animation-delay: 300ms; }
.playing .barra-fila:nth-child(2) .barra-fill { animation-delay: 500ms; }
.playing .barra-fila:nth-child(3) .barra-fill { animation-delay: 700ms; }
@keyframes barraGrow { to { transform: scaleX(1); } }
```

```html
<div class="escena-barras">
  <div class="barra-fila">
    <p class="t-h3">{LABEL}</p>
    <div class="barra-track"><div class="barra-fill" style="width:72%"></div></div>
    <p class="figure figure-md" data-count-to="72" data-count-suffix="%">0%</p>
  </div>
  <!-- una fila por magnitud, hasta tres -->
</div>
```

El ancho de cada barra se fija con `style="width:{PORCENTAJE}%"` en el `.barra-fill`; la animación
solo la escala desde 0.

## 9. `cadena` — el ping-pong que no cierra

El opuesto exacto de `ciclo`. El ciclo se cierra solo; la cadena va y viene y siempre te devuelve la
pelota. Para el modo chatbot, para el trabajo manual que no termina, para cualquier idea de "y así
todo el tiempo".

La espina se dibuja, los pasos entran alternando sangría (vos / la máquina), y el cierre queda
**pulsando**: es el segundo y último loop permitido del sistema, porque acá la idea ES que no termina.

```css
/* cadena */
.escena-cadena { position: relative; padding-left: clamp(1rem, 2vw, 2.2rem); display: flex; flex-direction: column; gap: clamp(0.5rem, 1.3vh, 1.3rem); }
.cadena-spine { position: absolute; left: 0; top: 4px; bottom: 2.6em; width: 2px; border-radius: 2px; background: var(--danger); opacity: 0.45; transform: scaleY(0); transform-origin: top center; }
.playing .cadena-spine { animation: cadenaSpine 2000ms var(--ease-scene) forwards; }
@keyframes cadenaSpine { to { transform: scaleY(1); } }
.cadena-paso { display: flex; align-items: center; gap: clamp(0.6rem, 1.1vw, 1.1rem); opacity: 0; transform: translateX(-20px); }
.cadena-paso.eco { margin-left: clamp(1.4rem, 3.2vw, 3.4rem); }
.playing .cadena-paso { animation: cadenaIn 440ms var(--ease-reveal) forwards; animation-delay: calc(var(--p,0) * 380ms + 400ms); }
@keyframes cadenaIn { to { opacity: 1; transform: translateX(0); } }
.cadena-fin { display: flex; align-items: center; gap: 0.7em; margin-top: 0.3em; opacity: 0; color: var(--danger); }
.playing .cadena-fin { animation: cadenaIn 440ms var(--ease-reveal) forwards, cadenaPulso 1900ms var(--ease-reveal) infinite; animation-delay: calc(var(--p,4) * 380ms + 400ms), calc(var(--p,4) * 380ms + 900ms); }
@keyframes cadenaPulso { 0%, 100% { opacity: 1; } 50% { opacity: 0.3; } }
:is(.surface-cream, .pane-cream) .cadena-spine { background: var(--ink); opacity: 0.25; }
```

```html
<div class="escena-cadena">
  <div class="cadena-spine"></div>
  <div class="cadena-paso" style="--p:0"><svg class="icon icon-sm"><use href="#i-message"/></svg><p class="t-body">{VOS_1}</p></div>
  <div class="cadena-paso eco" style="--p:1"><svg class="icon icon-sm c-danger"><use href="#i-cpu"/></svg><p class="t-body">{MAQUINA_1}</p></div>
  <div class="cadena-paso" style="--p:2"><svg class="icon icon-sm"><use href="#i-message"/></svg><p class="t-body">{VOS_2}</p></div>
  <div class="cadena-paso eco" style="--p:3"><svg class="icon icon-sm c-danger"><use href="#i-cpu"/></svg><p class="t-body">{MAQUINA_2}</p></div>
  <div class="cadena-fin" style="--p:4"><svg class="icon icon-sm"><use href="#i-repeat"/></svg><p class="t-caption c-danger">y otra vez</p></div>
</div>
```

### Variante compacta: `cadena` contra `ciclo` en una sola slide

Dentro de un `.surface-split`: la cadena en el panel crema (modo chatbot), un anillo chico en el
panel oscuro (modo agente). Es la comparación más fuerte del sistema porque las dos formas se ven al
mismo tiempo, una abierta y otra cerrada.

Usa el CSS de `ciclo` (con `.ciclo-svg.mini` para el anillo chico) y el de `cadena`, que ya trae la
espina en tinta sobre el panel crema.

---

## Ventana alta (escena vertical de OBS)

Las escenas que en ventana ancha se despliegan a lo largo tienen que bajar cuando la ventana es más
alta que ancha. Va **una sola vez** en el `<style>` del deck, después del CSS de todas las escenas:

```css
@media (max-aspect-ratio: 5/4) {
  .ciclo-partido { grid-template-columns: 1fr; justify-items: center; }
  .ciclo-svg { max-height: 32vh; }
  .pipe-linea { left: calc(var(--punto) / 2); right: auto; top: clamp(0.6rem, 1.6vh, 1.8rem); bottom: clamp(0.6rem, 1.6vh, 1.8rem); width: 2px; height: auto; transform: scaleY(0); transform-origin: top center; }
  .playing .pipe-linea { animation: pipeDrawV 1800ms var(--ease-scene) forwards; }
  @keyframes pipeDrawV { to { transform: scaleY(1); } }
  .pipe-pasos { flex-direction: column; align-items: stretch; }
  .pipe-paso { flex-direction: row; align-items: center; text-align: left; gap: clamp(0.7rem, 2vw, 1.4rem); }
}
```

> El corte es **5/4 y no 1/1**: la región de la presentación en la escena vertical mide unos
> 1080×960, o sea apenas MÁS ANCHA que alta. Con el corte en 1/1 no se activaba nunca.
