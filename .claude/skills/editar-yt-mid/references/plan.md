# El plan de los gráficos

El formato de `workspace/editar/<slug>/animar/plan.json`, que lee `tools/animar/animar_video.py`. El
criterio (qué se anima, cuánto y con qué intención) está en [`estilo.md`](estilo.md), que se lee
antes. Los campos completos de cada tipo los imprime `python tools/animar/animar_video.py catalogo`.

```json
{
  "titulo": "Presentación <tema>",
  "persona": "union",
  "volumen_sfx": 1.0,
  "sin_sonidos": ["pop", "pop2", "golpe"],
  "camara": [
    {"tipo": "reencuadre", "desde": {"frase": "que vas adelante"}, "hasta": {"frase": "Entonces mientras vos"},
     "lado": "derecha", "zoom": 1.25},
    {"tipo": "golpe", "en": {"palabra": "100", "ocurrencia": 2}, "fuerza": 1.07, "sacudida": 6}
  ],
  "graficos": [
    {"tipo": "zocalo", "id": "zocalo", "desde": {"frase": "mi nombre es"}, "hasta": {"frase": "Y esta consultoría"},
     "nombre": "<tu nombre>", "rol": "<tu rol> · *<tu marca>*", "rol_en": {"frase": "<la frase donde lo decís>"}},
    {"tipo": "contador", "desde": "después", "hasta": "mencionaba", "en": "20", "valor": 20, "sufijo": "%",
     "etiqueta": "La API", "bajada": "menos por *token*", "bajada_en": "menos"}
  ]
}
```

## Cómo se ubica cada cosa

- **Por palabra, nunca por segundo.** Un momento es una palabra (`"chat"`), una frase
  (`{"frase": "Qué video se cae"}`) o una palabra con su ocurrencia
  (`{"palabra": "inteligencia", "ocurrencia": 2}`); `"desfase"` (hasta 2 s) es un ajuste fino. La
  comparación ignora tildes, mayúsculas y signos: "¿Qué" es "que", y por eso una palabra corta casi
  siempre necesita una frase. Si una palabra aparece varias veces y no se dice cuál, `validar` lista
  las ocurrencias con su contexto.
- **`desde` y `hasta`** son la palabra con la que el gráfico entra y la palabra con la que se va
  (los dos 0,2 s antes); `duracion` en segundos reemplaza a `hasta`. Los elementos sucesivos llevan
  su palabra en `en`.
- **El plan busca en `animar/palabras.txt`**, lo que transcribió `preparar`, no en el texto corregido
  de los subtítulos: si Whisper escribió "Cloud" donde se dijo "Claude", el ancla es "Cloud".
- **Una `cinetica` termina en la frase siguiente**, no en la palabra que sigue a su última palabra:
  si no, la palabra final queda medio segundo en pantalla.
- **Los textos salen de lo que se dice.** Se pueden resumir; no se les agrega ninguna cifra,
  herramienta ni dato que no esté en el audio.
- **El nombre y el rol del zócalo** salen de "Quién sos" de `brand/perfil.md` (y el nombre de la
  marca, de `name` en `brand/brand.json`), o los dice la persona. Nunca se inventan: sin ellos, el
  video va sin zócalo. Con isotipo en `brand/brand.json`, el zócalo lo lleva; sin isotipo, va sin la
  ficha.
- **`*así*`** va en la tipografía de énfasis y en el color de acento.
- `"sonido": false` saca los efectos; `volumen_sfx` los escala; `sin_sonidos` saca esos sonidos de
  todo el plan (de partida, los impactos: ver `estilo.md`).
- **Un color** en un campo del plan va con las variables de la marca (`var(--accent)`), nunca con un
  hex.

## La persona

`persona` dice dónde está la persona, que es lo que la cámara no puede cortar:

- **`"union"`**, el valor a cámara completa: cada movimiento de cámara encuadra la unión de las
  caras, con aire de la frente al mentón, de todo lo que dura el movimiento (`persona.py`,
  `union_por_movimiento`). Sin eso, un reencuadre largo le corta la cabeza a una persona que se
  mueve.
- **Una lista** `[{"desde": 0, "hasta": 63.9, "zona": [x, y, ancho, alto]}]`, en segundos y píxeles
  del video: para declararla a mano, por ejemplo en una grabación de pantalla con la cara en un
  recuadro.
- **Sin `persona`** vale lo que detectó `preparar` (`animar/persona.json`).

## Los tipos

| Tipo | Qué es |
|---|---|
| `texto` | Tipografía cinética: cada palabra sube de una máscara cuando se dice. Glitch y partículas sobre una palabra |
| `pantalla` | Pantalla completa sobre el video desenfocado, con logo opcional que entra girando y golpe de cámara |
| `tarjeta` | Tarjeta de vidrio que sale en 3D, con una ficha (logo o ícono) que gira y texto que cambia por pasos |
| `versus` | Dos tarjetas que entran girando en 3D, una de cada lado, con filas que aparecen al decirse. A cámara completa, `"lado": "izquierda"` tapa la cara: se usan tarjetas con pasos |
| `contador` | Un número que sube hasta su valor justo cuando se dice y estalla en partículas, con golpe |
| `recorrido` | Pasos que se arman: cada nodo entra cuando se nombra y la línea lo une con el anterior |
| `barras` | Barras de comparación que crecen hasta su valor |
| `lista` | Ítems que entran de a uno; el anterior se apaga |
| `captura` | La imagen de una página fuente que entra en 3D y marca una zona con un recuadro que se dibuja |
| `inserto` | Un clip vertical dentro de un celular que entra girando; con `"fondo": "malla"`, sobre un gradient mesh a pantalla completa. `"lado": "centro"` (solo con malla), `"tam": 1.2` (llena el alto) y `"reproducir"`, la palabra en que arranca el clip |
| `trazo` | Círculo, subrayado, flecha o recuadro a mano alzada sobre la pantalla grabada; sigue a la cámara |
| `logos` | Logos de `brand/assets/logos.svg`, a color, que entran girando cuando se nombran; una herramienta sin logo va con `{"nombre": ...}`. Acepta `"velo"`: a cámara completa, `"corto"` |
| `transicion` | Un barrido de color que tapa y destapa el cuadro. Con `"mitad": "tapa"` solo tapa y queda tapado hasta el final: cierra una presentación, para que el corte con el cuerpo caiga con el cuadro tapado. Con `"mitad": "destapa"` arranca tapado en `desde` y se destapa |
| `escena` | Objetos en wireframe 3D (navegador, pila, placa, grilla, persona, paleta, onda con alfileres, hoja con lupa, archivo, tira de película), logos, números, barras y logs, con acciones ancladas a palabras |
| `wireframe` | Un solo objeto de `escena` con su etiqueta |
| `cinetica` | La tesis en tipografía cinética: palabras que golpean, suben de su máscara, se barren o se deforman, sobre malla, velo o el video desenfocado |
| `malla` | Gradient mesh de la marca a pantalla completa, con título, chip o logo |
| `ascii` | Una figura, una imagen, un tramo del video o una frase hecha de caracteres que caen o se resuelven |
| `zocalo` | Nombre y rol de quien habla, abajo, con el isotipo de la marca si hay |

Un ejemplo de los tipos con más campos:

```json
{"tipo": "tarjeta", "id": "pendientes", "desde": {"frase": "te siguen quedando"}, "hasta": {"frase": "Entonces mientras vos"},
 "lado": "izquierda", "pasos": [
   {"chip": "Te siguen quedando", "texto": "Tareas *pendientes*", "icono": "clock"},
   {"chip": "Te siguen quedando", "texto": "Un montón de *mensajes*", "icono": "message", "en": "mensajes"},
   {"chip": "Tu equipo", "texto": "Depende de que *valides*", "icono": "users", "en": "valides"}]}

{"tipo": "logos", "id": "herramientas", "desde": {"frase": "Usás Cloud"}, "hasta": "Posiblemente", "lado": "izquierda",
 "velo": "corto", "texto": "Herramientas de *IA*",
 "logos": [{"logo": "claude", "en": "Cloud"}, {"nombre": "ChatGPT", "en": {"palabra": "ChatGPT", "ocurrencia": 1}}]}

{"tipo": "cinetica", "id": "tesis", "desde": "conector", "hasta": "llama", "fondo": "malla", "enfasis": "look",
 "lineas": [{"texto": "le da *el look*", "efecto": "golpe", "tam": 200}]}

{"tipo": "escena", "id": "pila921", "desde": "protección", "hasta": {"palabra": "Hoy", "ocurrencia": 1},
 "lado": "izquierda", "velo": "corto",
 "objetos": [{"id": "pila", "forma": "pila", "capas": 24, "x": 330, "y": 470, "giro": -32},
             {"id": "n", "forma": "numero", "valor": 921, "x": 760, "y": 470, "en": "protección", "etiqueta": "cuadros"}],
 "acciones": [{"objeto": "pila", "hacer": "crecer", "en": "protección", "hasta": "inversa"},
              {"objeto": "n", "hacer": "contar", "valor": 921, "en": "protección", "hasta": "inversa"}]}

{"tipo": "transicion", "id": "cierre", "desde": {"palabra": "importante", "desfase": 0.4}, "mitad": "tapa"}
```

Los íconos (`"icono"`) son los de `brand/assets/iconos.svg`; un logo (`"logo"`), uno que esté en
`brand/assets/logos.svg` (si no está, `validar` frena y lo dice; mientras tanto va `{"nombre": ...}`).
Los campos de cada tipo se confirman con `catalogo` antes de escribirlos. En una `escena`, `x` e `y`
son el centro de cada objeto en píxeles de diseño (1920x1080), `en` es la palabra en que aparece, y
cada acción lleva `objeto`, `hacer` y su palabra. Al `contar`, el número estalla en partículas y la
cámara da un golpe al llegar; `"golpe": false` lo saca.

## La cámara

| Movimiento | Qué hace |
|---|---|
| `acercar` | Zoom lento sobre la persona de `desde` a `hasta`, y vuelve. Tope 1,4 (a cámara completa, 1,3) |
| `golpe` | Golpe de zoom en la palabra `en`, con sacudida opcional; la sacudida empieza cuando el zoom ya llegó, y si no hay lugar para ella el golpe va sin sacudir |
| `reencuadre` | La persona se corre hacia `lado` y deja lugar a lo que entra del otro. Entre 1,15 y 1,25 |
| `deriva` | Movimiento sutil para que un tramo largo no quede plano |
| `zona` | Zoom a una zona de la pantalla grabada, en píxeles del video. Tope 1,6 |

`validar` frena un movimiento que corta a la persona en reposo y dos movimientos que se pisan, e
imprime los gráficos, la cámara y las ventanas que se van a renderizar. De esa lista salen los
rangos de `subs.py capturar`: la ventana del zócalo va en `--derecha`, y las de pantalla completa
(`cinetica`, `pantalla`, `malla`, la `transicion` que tapa) en `--ocultar`.

## Cómo se arma un cuadro

- **El video pasa solo por ffmpeg**, en una codificación (con el encoder de la plataforma: NVENC p7
  CQ 15, VideoToolbox con la calidad equivalente o libx264 CRF 15). La cámara es un filtro
  `perspective` cuyas esquinas son expresiones del tiempo, habilitado solo mientras la cámara se
  mueve: fuera de un movimiento el cuadro es la entrada, decodificada y codificada una vez.
  HyperFrames no toca el video: al pasar los cuadros a RGB les baja la luma uno o dos niveles, y eso
  se vería como un salto de brillo en el borde de cada ventana.
- **Los gráficos son una capa transparente** que HyperFrames renderiza solo en las ventanas, una
  detrás de otra, y que ffmpeg superpone cada una en su cuadro exacto.
- **Cada cuadro es una función del tiempo**: todo movimiento es un tween o un `set` de GSAP, nada
  usa `requestAnimationFrame`, `Math.random`, canvas ni pedidos de red. Lo que parece azar se
  sortea en Python con semilla fija. GSAP viaja en `tools/animar/vendor/`.
- **La marca** entra como variables CSS (`studio_config.theme_head()`): cambiar `brand/brand.json` y
  volver a armar alcanza.
- **El audio de la entrada queda entero.** Cada efecto se mezcla en su muestra exacta, con un
  limitador a -1,5 dBFS, y se codifica una vez en AAC 320k.
