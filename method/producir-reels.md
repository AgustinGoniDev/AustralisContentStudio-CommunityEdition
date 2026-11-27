# Producir reels nativos de Instagram

Cómo se idea, se produce y se lee un **reel nativo**: el que se piensa para Instagram, con un
ángulo, una hipótesis y la palabra del ángulo como pedido. Los **clips** que salen de los videos de
YouTube son otro carril (`sacar-clips` → `armar-clips`): este método no los toca.

**Los pasos tienen número fijo**, porque las capacidades los citan como «paso N». Lo que se sume
después (las historias, los carruseles) entra en este archivo, nunca en uno nuevo.

Lo que es de la persona sale de su repositorio:

| Qué | De dónde |
|---|---|
| Cuántos reels por semana, qué días y el reparto entre ángulos | `brand/canales.md`, la fila de Instagram |
| Los ángulos, con su palabra, su idea y su video de destino | `brand/canales.md`, «Ángulos» |
| Las ideas, el «Nunca» y qué muestra de su vida | `brand/perfil.md` |
| El dolor, las objeciones y la jerga del avatar | `brand/avatar.md` |
| La voz, con su ajuste para Instagram | `brand/voz.md` |
| Las reglas que fijó | `brand/reglas.md` (`[reels]` y `[todo]`) |
| Cómo mide y desde cuánto repite | `brand/canales.md`, «Cómo medís» |
| El ritmo de habla, el tope del gancho y el largo del reel | `config.json`, `reels` |
| A cuántos días se lee un reel | `config.json`, `reading_days.instagram` |

## Disparador

La semana de Instagram. **Cuántos reels y qué días** salen de `brand/canales.md`. **El reparto entre
el ángulo validado y los que están en prueba** también; si no lo dice, el punto de partida del método
es 70/30. Con pocos reels por semana, el 70/30 le da al ángulo en prueba una sola pieza y no alcanza
para leerlo: ahí conviene 60/40 (por ejemplo, con 5 reels, 3 del validado y 2 del en prueba). Los
pasos 1 a 3 se corren una vez por semana; los pasos 4 a 13, una vez por reel.

Los clips van por encima de estos reels y no cuentan en el reparto.

## Dos carriles

| | Reel nativo (este método) | Clip |
|---|---|---|
| De dónde sale | Un ángulo de `brand/canales.md`, desde lo que dicen compradores y prospectos | Un momento de un video largo de YouTube |
| Pedido | La palabra del ángulo | Una palabra del catálogo de llamados (`brand/llamados.json`) |
| El mensaje directo manda | El video del ángulo y una pregunta abierta | El video completo |
| Trabajo | Probar ángulos y abrir conversaciones | Volumen y tráfico a YouTube |

Los dos se alimentan: Instagram lleva a YouTube de forma explícita (los clips y el mensaje de la
palabra) e implícita (quien lo ve en Instagram lo busca en YouTube).

## Qué es un reel nativo

Se define con tres cosas. Ninguna más.

- **El ángulo.** Sale de `brand/canales.md` («Ángulos»), con su palabra. Un ángulo es un tema que la
  persona sabe que le trae clientes, validado por conversaciones y no por vistas; el que está en
  prueba va marcado `[hipótesis]`. La idea (de `brand/perfil.md`) la da el ángulo.
- **El tipo.** **Reputación**: lo que hace que te vean experto (cómo resolvés, qué decidís, qué no
  hacés). **Conexión**: lo que hace que confíen en vos como persona (de dónde venís, qué te pasó,
  cómo trabajás), contado desde lo ya resuelto y con el filtro de «Qué mostrás de tu vida».
- **El formato.** **A cámara**: la persona habla y la pantalla muestra la prueba. **Documentado**: la
  cámara la graba trabajando (armando, decidiendo, en una llamada con permiso) y no hay guion.

**A quién le habla: al seguidor ideal, con las palabras del cliente.** El reel nativo es de
atracción. Le habla a la tribu ancha del avatar, no solo al que hoy puede comprar. Las conversaciones
con clientes son la mejor cosecha, pero de ellas va al reel el síntoma visible y el criterio. La
objeción de compra y la oferta no van en reels: van a los videos de servicio de YouTube y a los
anuncios.

**Lo concreto va nombrado y en pantalla.** Una herramienta, un producto, un resultado que se ve. La
tesis sola a cámara rara vez trae reproducciones o comentarios: si el concepto no tiene algo que se
vea haciendo el trabajo, se cambia el concepto.

En `workspace/piezas.json`, todo reel nativo lleva fase `atraccion` y formato `nativo a-camara` o
`nativo documentado`.

## Requiere

- `brand/` completo, o lo que haya: cada capacidad dice qué archivo falta. Sin un ángulo con palabra
  en `brand/canales.md` no hay reel nativo.
- Una carpeta por reel, `workspace/instagram/<AAAA-MM-DD>-<slug>/`, con `reel.md` y `reel.json`.
  Puede tener citas de clientes: `workspace/` no se versiona. **El estado de cada reel vive en su
  pieza**, en `workspace/piezas.json`.
- Una respuesta automática por palabra en la herramienta de mensajes de la persona (la que dice
  `brand/canales.md`, «Herramientas»).

## Pasos

| Paso | Qué | Capacidad |
|---|---|---|
| 1 | Leer la semana anterior | `generar-ig-reel`, modo lote, con la lectura que dicta la persona |
| 2 | Cosechar | `generar-ig-reel`; los mensajes directos, los pega la persona |
| 3 | Armar el lote | `generar-ig-reel`, modo lote |
| 4 | Ángulo, tipo y concepto | `generar-ig-reel` |
| 5 | Gancho | `generar-ig-reel` |
| 6 | Guion | `generar-ig-reel` |
| 7 | Pedido y pie | `generar-ig-reel` |
| 8 | Grabar en tanda | — |
| 9 | Editar | `editar-reel-low`, o `editar-reel-mid` con tarjetas, el texto del gancho y la placa |
| 10 | Publicar | a mano, desde la app, o con la herramienta de `brand/canales.md` |
| 11 | Conectar el mensaje directo | a mano, en la herramienta de mensajes |
| 12 | Medir | a mano, con los números de Instagram |
| 13 | Reprobar al ganador | a mano en esta versión |

Mientras una capacidad no cubra su paso, manda este método y el paso se hace a mano.

### 1. Leer la semana anterior

Antes de armar nada se miran las piezas de Instagram
(`python tools/content/records.py piezas listar --canal instagram`). Las que están **para leer** se
leen con el paso 12; las que están **sin decisión** esperan la de la persona. La decisión orienta la
semana:

- **repetir:** la pieza pasó el umbral. Va al paso 13 y su ángulo suma ejecuciones en el lote;
- **variar:** vuelve con una sola cosa cambiada (el gancho, el tipo o el formato);
- **cortar:** se saca.

Cada dos semanas se lee el ángulo en prueba: si en su ventana no abrió conversaciones, se corta o se
reformula; si las abrió, pasa a validado.

### 2. Cosechar

Los reels nativos salen de lo que dicen los que compran y los que consultan, no de lo que se le
ocurre a nadie. Es ingeniería inversa: se busca con qué palabras describen su situación y por qué
eligieron a la persona y no a otro.

**Las cinco lentes**, siempre con la cita cruda y nunca con un resumen ni con el nombre de quien la
dijo:

| Lente | Qué se busca |
|---|---|
| a. Situación | Cómo describen dónde están |
| b. Límite | Qué los traba |
| c. Objetivo | Qué quieren |
| d. Por qué vos | Por qué eligieron o están mirando a la persona y no a otro |
| e. Qué contenido vio | Qué pieza los trajo |

**Las fuentes, en orden:** las conversaciones de la semana (`workspace/conversaciones/`), los
mensajes directos que la persona pegue y las citas del inventario (`workspace/inventario.json`,
`tipo: cita`). Las citas que sirven y no se usan esa semana entran al inventario como `cita`, con su
idea.

**Para que la cosecha se alimente sola**, cada conversación de venta conviene que termine con tres
preguntas, y su respuesta quede en la nota de `workspace/conversaciones/`:

1. «¿Qué viste mío antes de escribirme? ¿Te acordás cuál fue?»
2. «¿Qué te hizo elegirme a mí, y no a otro o hacerlo por tu cuenta?»
3. «Del 1 al 10, ¿qué tan decidido venías antes de esta conversación?»

### 3. Armar el lote

Los reels de la semana, con el reparto del Disparador. Cada uno se registra en
`workspace/piezas.json` como `planificada`, con canal `instagram`, formato, idea, fase `atraccion`,
ángulo, **hipótesis** («si…, entonces…»), **señal**, **umbral** (paso 12), fecha prevista y fecha de
lectura. **Una pieza sin hipótesis no se publica.**

Dentro del lote, las piezas de un mismo ángulo cambian entre sí una sola cosa: el concepto, el tipo o
el formato. Así la lectura dice qué funcionó.

### 4. Ángulo, tipo y concepto

El concepto es la idea de esta pieza dentro del ángulo. Pasa cuatro pruebas: es interesante y
novedoso; usa un término del nicho y plantea un desafío; reparte el valor (da algo que sirve aunque no
compre); y pasa el filtro del millón (si llega a un millón de personas, ¿la persona quiere que esa
gente la siga?). **Una idea por reel.**

### 5. Gancho

Tres opciones, para que la persona elija. Cada una tiene, como máximo, las palabras de
`reels.hook_max_words` de `config.json` (12 de partida), nombra lo concreto o el dolor del avatar y
genera tensión inmediata. Los patrones (afirmación contraintuitiva, dato incómodo, desafío, promesa
de resultado, pregunta que nombra el dolor, confesión) se varían entre las tres. Lo que tarda cada
uno en decirse se cuenta con `python tools/content/duracion.py`, nunca de cabeza.

**Los dos ganchos que no se eligen se guardan en `reel.json`:** son las primeras variaciones del
paso 13.

### 6. Guion

- **A cámara.** Solo el gancho va textual; el resto son bullets, porque leído se nota. El orden: la
  cita cruda o la situación (el problema), el lado B (lo que la persona dice que la tendencia no
  dice), la prueba en pantalla (lo concreto haciendo el trabajo) y el cierre con el pedido. El largo,
  entre `reels.min_seconds` y `reels.max_seconds` de `config.json` (de 30 a 60 segundos de partida),
  al ritmo de `reels.words_per_second` (2,5 palabras por segundo de partida). Si la persona mide su
  ritmo real, se cambia ahí.
- **Documentado.** No hay guion. Se fijan el gancho, que se graba aparte o se pone en pantalla, y el
  cierre con el pedido. Lo del medio es trabajo real grabado.

### 7. Pedido y pie

**La palabra del ángulo, siempre, y una sola.** Nunca una palabra por pieza: con una palabra distinta
en cada reel no se puede saber qué funcionó.

- **Explícito:** «Comentá <PALABRA> y te mando…», en los últimos segundos.
- **Implícito:** en el documentado no se corta el trabajo para pedir nada. La palabra va en la placa
  final y en el pie.

El pie empieza con un gancho propio de hasta 125 caracteres, distinto del gancho del reel, y lleva
la palabra. Las reglas de detalle están en `generar-ig-reel`.

### 8. Grabar en tanda

Los reels de la semana se graban en una sesión, en vertical. Antes de grabar se revisan la luz, el
audio y que la pantalla se lea en el celular. Cada gancho elegido se graba una vez más al final de la
tanda: un gancho grabado dos veces es una variación lista para el paso 13.

### 9. Editar

Con `editar-reel-low` o `editar-reel-mid`, o a mano en el editor de la persona, con este checklist:

- [ ] Sin silencios, sin arranques fallidos y sin repeticiones.
- [ ] Subtítulos legibles en el celular.
- [ ] El gancho escrito en pantalla en los primeros 3 segundos, con 6 palabras como máximo y sin
      repetir textual lo que se dice.
- [ ] La placa final: `COMENTÁ <PALABRA>`.
- [ ] Vertical, 1080x1920, dentro del largo máximo.

Editado, la pieza pasa de `planificada` a `producida`.

### 10. Publicar

**Como reel normal, al feed.** Lo publica la persona. La pieza pasa a `publicada`, con la fecha real
y el link, y su fecha de lectura se recalcula desde la fecha real.

### 11. Conectar el mensaje directo

Una respuesta automática por palabra, en la herramienta de mensajes de la persona: el disparador es un
comentario con la palabra. El mensaje manda el video del ángulo (con UTM, de
`python tools/utm/utm.py link`) y **una pregunta abierta**. Una misma palabra no puede tener a la vez
una respuesta para todos los posts y otra para un post puntual: el mensaje saldría dos veces. Se
verifica **antes de publicar el reel siguiente**.

Cada ángulo tiene su **video de destino**, en `brand/canales.md`. Sin video de destino, el reel no se
publica.

### 12. Medir

A los `reading_days.instagram` días de `config.json` (3 de partida) se leen tres cosas: las
reproducciones, los comentarios con la palabra y los **mensajes contestados**. El comentario no es
una conversación; la conversación empieza cuando la persona que comentó contesta.

Los umbrales salen de `brand/canales.md`, «Cómo medís». Si no los dice, el punto de partida es
relativo a la cuenta:

| Pasa si… | Qué significa |
|---|---|
| Hay 1 mensaje contestado o más | Abrió una conversación: es la señal que manda |
| Tiene tantas reproducciones como el percentil 75 de los últimos reels de la cuenta, o más | Rindió por encima de 3 de cada 4 reels de la cuenta |

Con cualquiera de las dos, la decisión sugerida es **repetir**. Decide la persona. Los umbrales se
recalculan cuando haya un lote leído.

### 13. Reprobar al ganador

El reel que pasó el umbral vuelve a salir **modificado, como reel de prueba** (los que Instagram
muestra solo a quienes no siguen la cuenta). Así se confirma que funcionó por el ángulo y no por un
día bueno.

- Se cambia **una cosa por variación**. Primero los ganchos guardados en el paso 5; después, la
  velocidad, el texto en pantalla o las imágenes de apoyo.
- Se publica **una por vez**, y cada una lleva la respuesta automática de la misma palabra.
- Las variaciones se comparan entre ellas, nunca contra el original: el original lo vieron los
  seguidores y la prueba solo la ven los que no siguen la cuenta. Una variación que pasa los mismos
  umbrales del paso 12 confirma el ángulo, y el lote de la semana siguiente le suma ejecuciones.

## Qué puede salir mal

- **Volver a una palabra por pieza.** La palabra es del ángulo.
- **La tesis sola a cámara.** Sin algo concreto en pantalla, no se graba.
- **Publicar sin la respuesta automática.** Los comentarios de las primeras horas se pierden. El paso
  11 va antes del reel siguiente.
- **Contar el comentario como conversación.** Solo cuenta si la persona contesta el mensaje.
- **Una palabra que choca con otra.** Antes de fijar una palabra nueva se revisan las de las
  respuestas automáticas que ya existen, y las de `brand/llamados.json`, que ya tienen la suya.
- **Una prueba que se comparte al feed.** Si un reel de prueba aparece en el feed, se frena y se
  borra a mano.

## Criterio de done

- **Por reel:** publicado, con su respuesta automática verificada, y con su pieza leída y con
  decisión.
- **Por semana:** los reels de la cadencia publicados y todos los de la semana anterior leídos.

## Quién decide

**La persona** elige los ángulos, los ganchos y las decisiones; graba, edita y publica. **Claude**
cosecha las citas, arma el lote y los guiones, y junta los números de la lectura.
