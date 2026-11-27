# Sistema visual de las presentaciones

El sistema de diseño de los decks. Leer completo antes de generar cualquier deck. Los colores y las
tipografías no están acá ni en `assets/motor.css`: salen de `brand/brand.json` y llegan al deck como
variables CSS (el bloque del tema que pega `sincronizar-motor.py`). Este archivo explica **cómo se
usan**, que es lo que el CSS no puede decir.

Es un punto de partida: si tu marca pide otro registro (más denso, más claro, otra forma de destacar),
se cambia acá y en `assets/motor.css`, sin escribir colores ni familias a mano.

## Las variables de la marca

| Variable | Qué es |
|---|---|
| `--deep` | El fondo oscuro de la mayoría de las slides |
| `--elevated` | Paneles sobre oscuro |
| `--cream` | La superficie clara, y el color del énfasis sobre oscuro |
| `--accent` | El acento: estructura, cifras, reglas, íconos |
| `--accent-deep` | El acento sobre la superficie clara |
| `--accent-dim` | El acento apagado, para fondos de tarjetas |
| `--danger` | Señalización: lo que está mal, el error |
| `--text`, `--text-soft`, `--text-subtle` | Texto sobre oscuro, de más a menos fuerte |
| `--ink`, `--ink-soft` | Texto sobre la superficie clara |
| `--f-titles`, `--f-body`, `--f-emphasis`, `--f-mono` | Las familias de títulos, texto, énfasis y código |

Cada color tiene su terna para las transparencias: `rgba(var(--accent-rgb), 0.5)`. Un tono que no
está en la tabla no se inventa con un hex: si hace falta, se suma a `DERIVED_COLORS` de
`tools/studio_config.py`, atado a un color de la marca.

## La tesis visual

Registro **keynote sobrio**: la slide se muestra en cámara detrás de quien presenta, así que compite
con una persona hablando. Gana la que tiene una sola idea, tipografía enorme y aire.

Las decisiones que definen el sistema:

1. **La superficie cambia.** Oscuro es el default, crema es el cambio de marcha. Un deck de 10
   slides todo oscuro es plano aunque cada slide esté bien resuelta.
2. **El movimiento cuenta el concepto.** La cascada de entrada es el piso, no el techo. Cuando la
   idea tiene forma (un ciclo, un flujo, un antes/después), se anima la idea.
3. **Los íconos son de línea, no del sistema operativo.** Nunca emoji.
4. **Todo titular tiene un foco.** La frase que importa cambia a la itálica de énfasis, en crema. Sin
   eso el titular es un bloque parejo y el ojo no sabe dónde caer.
5. **La composición se hace con jerarquía y aire, no con sangrados.** Nada que signifique algo
   toca el borde: se corta al reencuadrar. El contraste de escala y el énfasis hacen el trabajo.

## Canvas: fluido, sin resolución fija

**La slide ES la ventana.** Ocupa el 100% del viewport que le den, sea cual sea su forma. No hay
canvas de 1920x1080 ni escalado por `transform`.

**Por qué, y por qué no cambiarlo:** el deck se usa en dos escenas de OBS al mismo tiempo. En la
horizontal la ventana es ancha; en la vertical es angosta y alta, con la cámara abajo. Un canvas
fijo escalado deja banda muerta o recorta en cuanto la ventana deja de ser 16:9 exacto. Fluido
entra bien en las dos **con un solo archivo y una sola ventana**, que es lo que hace que no haya
que mantener dos presentaciones sincronizadas.

Reglas de autoría que se derivan de esto:

- **Todo en `clamp(mínimo, Nvw, tope)`.** Nunca px absolutos en tipografía ni en espaciados.
  El mínimo es lo que sostiene la lectura en la ventana vertical angosta; el tope es lo que evita
  que se desparrame en pantalla ancha.
- **El contenido vive en `.slide-inner`**, una columna centrada con `max-width: 1240px`. Eso es lo
  que impide que se estire en monitor ancho y lo que la hace ocupar el ancho completo en vertical.
- **Nada de sangrados al borde con medidas que asuman un ancho.** Lo que toca el borde es lo
  primero que se corta al reencuadrar. Solo sangra la decoración (`marca-agua`, `marca-logo`).
- **En ventana más alta que ancha, lo que va al lado pasa a ir abajo.** Lo resuelve el bloque
  `@media (max-aspect-ratio: 5/4)` de `motor.css`: rejillas a una columna, partida apilada,
  pipeline vertical. No es otro deck: es el mismo HTML acomodándose.

`assets/verificar.py` mira el deck en 1920x1080, 1920x1200, 1080x1920 y 1080x1000.

## Superficies

| Superficie | Variable | Cuándo |
|---|---|---|
| **Profunda** (default) | `--deep` | El 70% del deck |
| **Elevada** | `--elevated` | Paneles sobre oscuro |
| **Crema** | `--cream` | El cambio de marcha: declaraciones, capítulos, la idea que tiene que pegar |
| **Partida** | `.surface-split` | Contraste de dos mundos en una sola slide. **Siempre mitad y mitad** |

Reglas de superficie:

- La crema NO lleva `atmos` ni `grid-tex`. Es plana y limpia por contraste.
- Sobre crema, el texto va en `--ink`, nunca en gris claro.
- Sobre crema el acento es `--accent-deep`, no `--accent`: un acento luminoso no tiene contraste
  suficiente sobre una superficie clara. El motor ya lo cambia en los componentes.
- Un deck de 8 slides o más lleva **al menos una** slide crema. Es la regla que rompe la monotonía.
- Dos slides crema seguidas no: la crema funciona porque es la excepción.
- En una slide partida, los dos paneles arrancan a la **misma altura** (padding-top fijo, no
  `justify-content: center`). Centrar cada panel por separado desalinea los títulos apenas los
  contenidos miden distinto, y se nota.
- Lo que es común a los dos lados va **una sola vez**, en la chapa sobre la costura
  (`.split-badge`). Repetir el mismo logo en los dos paneles lee como un error.

## Escala tipográfica

| Clase | Tamaño | Rol |
|---|---|---|
| `.t-display` | 132px / títulos 900 | El elemento principal. Una sola por slide |
| `.t-h1` | 88px / títulos 800 | Título de slide con contenido debajo |
| `.t-h2` | 56px / títulos 800 | Título de card |
| `.t-h3` | 40px / títulos 700 | Label de item de lista |
| `.t-lead` | 38px / texto 400, crema | Bajada de una idea única |
| `.t-body` | 32px / texto 400 | Cuerpo. Piso de legibilidad |
| `.t-caption` | 24px / texto 500 | Nota al pie de una card |
| `.t-eyebrow` | 20px / títulos 800, versalitas en el acento | Kicker sobre el título |
| `.t-mono` | 30px / código | Comandos, paths, nombres de archivo |
| `.enfasis` | énfasis, itálica, crema | **La frase con foco adentro del titular** |
| `.tipo-corte` | 300px / títulos 900 | Una palabra sola, gigante |
| `.figure-hero` | 460px / títulos 900, acento | La cifra que manda toda la slide |

Los tamaños son los de una pantalla grande: el motor los topea con `clamp()`. "Títulos" es
`--f-titles`; "texto", `--f-body`; "énfasis", `--f-emphasis`; "código", `--f-mono`.

La jerarquía se construye con **peso + escala + color a la vez**. Nunca todo en títulos 900 blanco
plano: eso lee como un cartel, no como un sistema.

**El énfasis es el movimiento central.** Dentro de un titular, la frase que importa se envuelve en
`<span class="enfasis">`: cambia a la itálica de énfasis, en crema. Un foco por titular, nunca dos.
Sobre crema el énfasis va en `--accent-deep`.

**Contraste de escala.** Una slide donde todo mide parecido no tiene composición. Si hay una cifra,
que sea `.figure-hero` al lado de una tabla chica. La distancia entre los dos tamaños ES la
composición.

## Movimientos de firma

Los gestos que hacen que un deck se reconozca como del sistema:

1. **La regla de acento** (`.rule`): una barra de 64×3px en el acento entre el eyebrow y el título,
   o como marca de capítulo. Es la puntuación atómica del sistema.
2. **Las cifras siempre en el acento**, títulos 900, `tabular-nums`, tracking negativo. Una cifra
   nunca va en blanco. Clases `.figure-xl` / `.figure-lg` / `.figure-md`.
3. **El giro de superficie**: oscuro → crema como cambio de capítulo o para la frase que tiene que
   quedar.
4. **La textura de grilla** (`.grid-tex`) sobre toda slide oscura. No está para verse, está para
   sentirse. Nunca sobre crema.
5. **Íconos de trazo, stroke 1.75**, siempre `currentColor`, nunca rellenos.
6. **La itálica de énfasis en crema** adentro del titular.
7. **La marca de agua del isotipo** cortada por el borde, al 5,5%, si `brand/brand.json` tiene
   isotipo. Sin isotipo, la slide va sin ella.

## Íconos

Ver `references/iconos.md` para el mapa concepto → ícono. El sprite es `brand/assets/iconos.svg`.

- Default: `.icon` (64px) dentro de card. `.icon-lg` (96px) cuando el ícono es el protagonista.
  `.icon-sm` (44px) en items de lista.
- El ícono acompaña, no decora. Si una slide se entiende sin ícono, va sin ícono.
- **Emoji solo cuando el emoji ES el contenido** (ej: mostrar literalmente qué emoji manda un bot).
  En cualquier otro caso es un ícono SVG.

## Profundidad

Dos vocabularios, no mezclar dentro de una misma slide:

- **Con peso**: `.card-bright` / `.card-neutral` / `.card-danger`: gradiente + sombra proyectada +
  filo superior iluminado. Para slides de 2 a 4 bloques.
- **Plano con hairline**: `.card-flat`: solo un borde de 1px. Para slides con 5+ bloques o cuando
  la slide ya tiene peso visual (una cifra gigante, un diagrama).

## Do

- Usá **una sola** `.t-display` por slide. Es el elemento que se lee a 3 metros.
- Poné la `.rule` entre el eyebrow y el título en toda slide con encabezado.
- Pintá toda cifra en el acento con `.figure`. Es el segundo elemento más reconocible después del
  título.
- Alterná superficie oscura y crema a lo largo del deck.
- Usá `.card-flat` cuando la slide ya tiene un elemento pesado. Dos pesos compiten.
- Aplicá `.grid-tex` y `.atmos` a toda slide oscura. Son la huella del sistema.
- Cuando el contenido tiene forma (ciclo, secuencia, jerarquía, transformación), usá una escena
  animada de `references/escenas.md` en vez de cards.
- Usá `.tabla-def` (clave mono + hairline) como reemplazo por defecto de cualquier lista de cards.
- Cuando la slide habla de una interfaz (un chat, un archivo, una terminal), **dibujala** con
  `references/ui-simulada.md` en vez de describirla con texto.
- Usá rejillas asimétricas (`.cols-60` / `.cols-40`). El 50/50 es el default aburrido, salvo en
  `.surface-split`, donde es obligatorio.
- Usá `.tipo-corte` y `.figure-hero` para el contraste de escala. Envuelven si no entran: nunca se
  cortan.

## Don't

- **No uses emoji como ícono.** Es la fuente del sistema operativo, cambia en cada máquina y lee
  barato. Ícono SVG de trazo, siempre.
- **No uses opacidad reducida en texto.** Todo texto al 100%. El contraste se hace con el fondo de la
  card, no con texto fantasma. La columna negativa usa `.card-danger` pero el texto va en `--text`.
  La opacidad baja solo va en decoración sin texto (`marca-agua`, `marca-logo`, `grid-tex`).
- **No repitas el layout de comparación dos veces seguidas.** Es el default al que converge todo y es
  de donde viene la monotonía.
- **No pongas timestamps del video** en ningún elemento visual.
- **No generes slide de cierre ni de pedido.** Eso se dice en cámara.
- **No uses px absolutos en tipografía ni espaciados.** Rompe el modelo fluido: se ve bien en tu
  monitor y se rompe en la ventana vertical.
- **No metas un canvas fijo escalado por `transform`.** Deja banda muerta o recorta en cuanto la
  ventana no es 16:9 exacto.
- **No uses cards por defecto.** El rectángulo redondeado con gradiente es el componente más
  genérico que existe. Antes de poner una card, probá `.cols-hairline` o `.tabla-def` con aire.
- **No escribas un color ni una familia a mano.** El sistema tiene dos acentos: `--accent` (frío,
  para estructura y cifras) y `--cream` (cálido, para el énfasis y lo que tiene que quedar). El
  `--danger` es señalización, no acento.
- No animes en loop sobre una slide estática. El movimiento entra una vez y queda quieto, salvo que
  la slide sea una escena declarada.
- No pongas texto sobre `.figure-xl`. La cifra gigante manda sola.

## Idioma y voz del texto en slide

- En el idioma del video, con la voz de `brand/voz.md`. El texto se toma **literal del brief**: no
  expandir, no interpretar.
- **Prohibido el em dash dentro de oraciones**, también en slides: es una regla tipográfica del
  sistema de partida. Si tu voz lo usa, se cambia acá.
- Sin buzzwords ("transformación digital", "potenciar sinergias", "soluciones de IA" genérico), ni
  las palabras que `brand/voz.md` prohíbe.
