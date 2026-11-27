# Producir un video de YouTube: outlier y servicio

Cómo se produce la semana de YouTube, de la fuente a la lectura. Es **un procedimiento con dos
ramas**: el **outlier** trae gente nueva y el **servicio** la convierte en conversación. Lo común va
una vez; lo que cambia por rama va adentro de cada paso.

**Los pasos tienen número fijo**, porque las capacidades los citan como «paso N». Lo que se sume
después entra en este archivo, nunca en uno nuevo.

Es un método genérico. Lo que es de la persona sale de su repositorio:

| Qué | De dónde |
|---|---|
| Las ideas desde las que se cuenta cada video (el lado B, el ángulo) | `brand/perfil.md`, «Lo que repetís siempre» |
| Cómo entra a una tendencia, qué no haría nunca, qué muestra de su vida | `brand/perfil.md`, «Cómo entrás a un tema», «Nunca», «Qué mostrás de tu vida» |
| A quién le habla: el dolor, lo que ya probó, sus objeciones, cómo habla | `brand/avatar.md` |
| Cómo habla la persona | `brand/voz.md` |
| Los temas de búsqueda, las claves, los vetos y su canal | `brand/temas.md` |
| La cadencia, los días, la mezcla de ramas, el pedido y cómo mide | `brand/canales.md` |
| Los casos para los videos de servicio | `brand/casos.md` |
| Las reglas que fijó | `brand/reglas.md` (`[youtube]` y `[todo]`) |
| La vara de un outlier, a cuántos días se lee cada pieza, los links con UTM | `config.json` (`outliers`, `reading_days`, `utm`) |

Si algo de esto choca con el método, gana lo de la persona.

## Disparador

La semana de YouTube. **Cuántos videos, qué días y cuántos de cada rama** salen de
`brand/canales.md`. Si no lo dice, el punto de partida del método es **de cada tres videos, dos
outliers y uno de servicio**. Los pasos 1 a 3 se corren una vez por semana; los pasos 4 a 13, una vez
por video.

## Las dos ramas

| | Outlier | Servicio |
|---|---|---|
| Trabajo | Traer gente nueva del avatar | Que el que ya llegó escriba |
| Fase | `atraccion` | `conversion` |
| Duración | De 12 a 20 minutos | De 8 a 15 minutos |
| Se lee | A los `reading_days.outlier` días (7 de partida), por views y descubrimiento | A los `reading_days.servicio` días (14 de partida), por conversaciones |

**Outlier.** Un video de la competencia del nicho que rindió muy por encima de su propio canal. Se
investiga qué le rindió de más, primero en la competencia de habla inglesa. **Se toman** la idea y
el packaging: el título se traduce y la miniatura se replica (paso 5). **Nunca se toma** el
contenido: el video se hace de cero, desde el lado B de la tendencia y una de las ideas de la
persona, sin la estructura, los ejemplos ni la tesis de la referencia (paso 7).

**Servicio.** Un video de venta oculto y público: vende sin parecer un anuncio, porque muestra el
trabajo. Los videos de servicio arman la lista de entrada del canal (en el método, «Empezá por acá»)
y el video fijado, y se miden por conversaciones, no por views.

| Formato | Qué es |
|---|---|
| `caso` | Un caso de cliente, visto desde un ángulo. Un mismo caso da varios videos |
| `sistema` | Lo que la persona construyó o hace, corriendo, con un resultado en pantalla. No depende del permiso de un cliente |
| `entrevista` | Una conversación grabada con un cliente sobre lo que probó y lo que cambió. Va cada tanto |
| `sesion` | Una sesión de trabajo real con un cliente, en cámara. Tiene estructura propia (paso 6) y pide permiso firmado (paso 9) |

**El consentimiento: por defecto, anónimo.** Sin nombre, sin empresa y sin ningún dato que
identifique al cliente; el rubro y las cifras se cambian, y en pantalla va el sistema propio o datos
de prueba. Con nombre o en cámara, solo con permiso por escrito, registrado en el caso de
`brand/casos.md` con una línea `Contenido: anonimizado` o
`Contenido: con nombre desde AAAA-MM-DD (cómo se dio el permiso, alcance)`. Sin la línea, va anónimo.

## Requiere

- `brand/` completo, o lo que haya: cada capacidad dice qué archivo falta.
- Una carpeta por video, `workspace/videos/<fecha>-<slug>/`, con el brief, el guion y la
  publicación. Puede tener referencias internas de clientes: `workspace/` no se versiona. **El estado
  de cada video vive en su pieza**, en `workspace/piezas.json` (`docs/workspace.md`): no hay archivo
  semanal.
- Para publicar y medir: el canal autorizado (`/conectar`, bloque YouTube).
- Un programa de grabación. Si puede grabar en horizontal y en vertical a la vez, los clips del
  paso 12 salen sin reencuadre.

## Pasos

| Paso | Qué | Capacidad |
|---|---|---|
| 1 | Leer la semana anterior | `planificar-semana-youtube`, con la lectura que dicta la persona; `analizar-yt-video` para los números del canal |
| 2 | Buscar la fuente | `investigar-yt-tema` |
| 3 | Planificar | `planificar-semana-youtube` |
| 4 | Ángulo | `generar-yt-video` |
| 5 | Packaging, primero | `generar-yt-video`; `generar-imagen` para la miniatura |
| 6 | Guion | `generar-yt-video` |
| 7 | Chequeos que frenan | `generar-yt-video` |
| 8 | Presentación | `armar-presentacion-yt` (deck) o `armar-presentacion-canvas` (tablero), desde el brief de slides |
| 9 | Antes de grabar y grabar | — |
| 10 | Editar | `editar-yt-mid` para la presentación; `editar-yt-low` para el cuerpo, que la pega adelante |
| 11 | Publicar | `publicar-yt-video` |
| 12 | Clips y distribución | `sacar-clips` → `armar-clips`; `escribir-email`; `crear-post-linkedin` |
| 13 | Medir | la persona, con los números de `analizar-yt-video` o de YouTube Studio |

`generar-yt-video` pide aprobación en cada paso, así que corre en el hilo principal
(`claude --agent generar-yt-video "<piezaId>"`). Lo que una capacidad no cubre se hace a mano con
este método.

### 1. Leer la semana anterior

**Común.** Antes de elegir nada se miran las piezas de YouTube
(`python tools/content/records.py piezas listar --canal youtube`). Las que están **para leer** se
leen primero, con el paso 13; las que están **sin decisión** esperan la de la persona. La decisión
orienta la semana: **repetir** le da un lugar al mismo patrón (outlier) o a otro ángulo del mismo
caso (servicio); **variar una cosa** lo trae con una sola variable cambiada (el ángulo, el formato o
el packaging); **cortar** lo saca.

**Rama servicio.** Se lee más tarde que el outlier: no el video de la semana pasada, sino el de hace
dos (con la ventana de partida de 14 días).

### 2. Buscar la fuente

**Rama outlier.** Se graba lo que ya funcionó, dentro de los temas de búsqueda: la idea no se
inventa, se toma de un outlier y se hace la versión de la persona.

- **Qué es un outlier.** Un video largo que rindió muy por encima de su propio canal. Es fuente si
  pasa la vara entera (`outliers` en `config.json`; entre paréntesis, los valores de partida):
  - views y duración mínimas (20.000 views o más, y 8 minutos o más);
  - un canal con una mediana mínima (3.000 views o más): con menos, el múltiplo miente;
  - **un múltiplo entre un piso y un techo** (de 3x a 60x su canal). El múltiplo compara las views
    del video, ajustadas por su edad, con la mediana de los 15 videos largos del canal más cercanos
    en el tiempo, **sin el video que se evalúa**. Los Shorts no cuentan en la mediana. El ajuste
    existe porque un video junta casi todas sus views en las primeras tres semanas: así se compara
    uno de 2 días con uno de 2 meses. Arriba del techo casi siempre es un canal chico con un golpe de
    suerte.
- **No hay tope de días.** La edad va en la ficha y se juzga: una novedad que ya pasó (una versión
  reemplazada, un lanzamiento que nadie sigue) se descarta; un tema que no envejece (instalar, paso
  a paso, un curso completo) entra aunque tenga meses.
- **No se baja la vara para llenar.** Si salen pocas fichas, salen las que hay.
- **Las dos fuentes**, medidas con la misma fórmula:
  - **la búsqueda semanal**, por los temas de `brand/temas.md`, en 15 idiomas: el tema en el título,
    sin lo vetado y sin los videos propios (`investigar-yt-tema`, modo semanal);
  - **los links de Radar**: lo que la persona encuentra navegando YouTube con la extensión Radar
    (`tools/radar/`), guardado apenas lo ve (`investigar-yt-tema`, modo links). Un link que no pasa
    la vara se mide igual y queda marcado: entra solo si la persona lo elige.
- **El filtro.** Entra si es de uno de los temas de búsqueda, si la gente lo busca y si la persona
  no lo grabó todavía. Lo que no tiene que ver con lo que vende (`brand/perfil.md`, «Qué vendés»)
  queda afuera, por más múltiplo que tenga: se buscan clientes, no visitas.
- **Los formatos que más funcionan:** instalar, paso a paso, curso completo, conectar y «toda la
  verdad». La ficha dice cuál es el de la referencia, u «otro».
- **Primero en inglés:** marca hacia dónde va el tema. La ficha dice si ya hay un outlier del tema
  en el idioma del canal (`language` de `config.json`); si lo hay, la versión de la persona no sería
  la primera. En un canal en inglés, la regla de la referencia en tu propio idioma (paso 5) aplica a
  casi todo.
- **Qué le rinde de más:** el **tema**, si es outlier en más de un canal con títulos distintos; el
  **packaging**, si el mismo canal ya trató el tema con views normales y lo distinto es el título o
  la miniatura; **los dos**, si no se pueden separar.
- **El lado B.** Desde una de las ideas de la persona, qué dice ella de esa tendencia que la
  referencia no dice: en qué ayuda de verdad y en qué no. **Sin lado B, no entra**, por más múltiplo
  que tenga. Tampoco entra si atrae a gente que no quiere pagar nada, o choca con «Nunca» de
  `brand/perfil.md`.
- **La transcripción de la referencia** sirve para una sola cosa: saber qué no copiar (paso 7).

La salida es **una ficha por outlier**, en `workspace/inventario.json` y en
`workspace/research/<lunes>-outliers.md`: la referencia (link, canal, idioma, views, el múltiplo
sobre la mediana de su canal, la duración y la fecha), de dónde salió (la búsqueda o Radar), el
formato, qué le rinde de más, si ya hay en el idioma del canal y si la persona ya lo grabó, el título
traducido, la miniatura de referencia, el lado B con su idea, qué hace falta para grabarlo y una
nota anti-copia.

**Rama servicio.** Se buscan los **huecos de la lista de entrada**: las objeciones de
`brand/avatar.md` («Por qué todavía no te compra» y «Lo que ya probó») que todavía no tienen video.
Cada caso necesita dos datos: **la creencia falsa en palabras del cliente** y **lo que le cuesta por
mes**. Salen de dos preguntas que conviene hacer en cada conversación de venta: «¿qué intentaste
antes?» y «¿qué te cuesta esto por mes?». Se llenan con los casos de `brand/casos.md`, con las
conversaciones de los últimos 60 días (`workspace/conversaciones/`, siempre la cita cruda) y con lo
que la persona construyó y se puede mostrar corriendo. Después se elige el formato. Si es un `caso`,
se lee su línea `Contenido:`, y la capacidad siempre le pregunta a la persona antes de usarlo,
aunque vaya anónimo. Al cliente se le pide permiso solo si va con nombre o en cámara.
`investigar-yt-tema` no descarta los casos de cliente que encuentra: los marca como «candidato a
servicio».

### 3. Planificar

**Común.** Se eligen las piezas de la semana, con la mezcla de `brand/canales.md`: las fichas de
outlier, según qué tan grabable es cada una (de 1 a 3), y el video de servicio. Cada una se registra
en `workspace/piezas.json` **antes de producir nada**, con la idea, la fase, la hipótesis
(«si…, entonces…»), la señal, el umbral del paso 13, el día de publicación y la fecha de lectura.
Cada video tiene su carpeta, con el brief adentro. Se cierra con una frase: «esta semana grabás
estos».

### 4. Ángulo

**Común.** Una idea de la persona y una sola idea por pieza. Antes de seguir, **el filtro del
millón**: si esta pieza llega a un millón de personas, ¿la persona quiere que esa gente la siga? Si
es demasiado ancha o demasiado angosta, se corrige acá, no en el título.

- **Rama outlier:** el lado B de la ficha, en una frase: qué dice la tendencia y qué dice la persona.
- **Rama servicio:** la creencia falsa que rompe (de «Por qué todavía no te compra»), con la cita
  textual si la hay; su costo por mes («Lo que le cuesta no hacer nada» o el caso); y la creencia
  verdadera, que es la idea del video. El ángulo es la creencia, no el cliente.

### 5. Packaging, primero

**Común. Nada se produce sin el título cerrado.** El guion cumple la promesa del título, y un título
escrito al final describe lo que ya se hizo. **El packaging no se repiensa** salvo que la persona lo
pida; en ese caso se usa el anexo, «Packaging propio».

**Rama outlier: se replica el de la referencia.**

- **El título se traduce** al idioma del canal, con el ajuste mínimo para que suene natural (el
  orden de las palabras, un modismo, las mayúsculas). No se reinventa.
- **La miniatura se replica:** la misma composición, el mismo texto traducido y la misma expresión,
  con la cara de la persona y elementos propios. Se rehace entera; nunca se usa la imagen original ni
  partes de ella.
- **Si la referencia es de un canal en el mismo idioma**, se le hace un cambio chico al título y a la
  miniatura, para que no queden iguales.

```
BRIEF DE MINIATURA (outlier): [título del video]
Referencia: [link a la miniatura original]
Texto:      "[el texto de la referencia, traducido]"
Sujeto:     la persona, con la expresión y la postura de la referencia
Se cambia:  [solo lo que haga falta: el logo de la herramienta, un número]
```

**Rama servicio: la escena del cliente o el resultado, sin decir «caso».** La palabra «caso» (ni
«caso real» ni «caso de éxito») en el título o la miniatura avisa que es una venta. Si hay una
referencia, se replica como en el outlier; si no, se proponen 2 o 3 títulos directos y una miniatura
simple, sin el anexo.

**Se deja preparada una alternativa** de título y de miniatura (otra traducción u otra variante),
para el paso 13.

### 6. Guion

**Común.** El guion es un mapa de ideas en bullets, no un texto para leer: la persona improvisa. Un
bullet dice «Error más común: van por la herramienta antes que el proceso», no «Entonces lo que pasa
es que cuando las empresas...».

- **Los primeros 60 segundos.** Si el título promete un resultado, se muestra completo en el primer
  minuto, antes de cualquier teoría: la orden → el output generándose → el resultado funcionando.
  Después entra la teoría, con un puente («Ahora te explico qué tiene que existir detrás para que
  esto funcione»). No se abre presentándose, con el contexto de otro video, con una aclaración ni
  con «Bueno...» o «Entonces...».
- **La presentación, corta:** una frase de 10 a 15 segundos después del gancho, siempre la misma:
  quién es la persona, qué hace y por qué sabe de esto. Sale de `brand/perfil.md`, «Quién sos».
- **El espejo antes que el método.** Ningún bloque conceptual arranca por el criterio: arranca por la
  escena donde el avatar se reconoce.
- **Un loop declarado**, abierto en el primer tercio y cerrado en el último, con los dos minutos
  escritos en el guion. Un loop que no está declarado se olvida al grabar.
- **El ritmo.** Una pieza de valor por bloque, nunca el criterio completo junto. Cada 2 o 3 minutos,
  un corte: una captura, un mini-caso, un error frecuente, una comparación lado a lado o un número.
- **El pedido, cerca del 70%:** los destinos de la persona (`utm.destinations` de `config.json`; el
  pedido de YouTube en `brand/canales.md`), con UTM. Antes del pedido va el valor; nunca en el minuto
  4.
- **El cierre lleva al video siguiente:** el último segundo es la pantalla final (paso 11) o una
  acción concreta, sin despedida.
- **La línea roja:** se muestra la cocina, no la herida. El dolor en presente es del avatar o de un
  cliente anónimo.
- **Un video viejo del canal se nombra solo si la persona lo recuerda y lo sostiene.** Si el producto
  cambió desde entonces, se dice qué cambió, sin contarlo como «me corrijo».
- **El techo son 20 minutos.** Se sacan las muletillas («digamos», «fíjense que», «obviamente»,
  «básicamente», «o sea», el «bueno» al principio de una frase) y lo que prohíba `brand/voz.md`.

**Cada bloque lleva tres líneas**, además del contenido. Si falta una, no se presenta para
aprobación.

```
Pantalla: qué se muestra mientras se habla
Interpelación (tipo): la frase literal, no una descripción de la frase
Micro-promesa: la frase literal que empuja al bloque siguiente
```

- **Pantalla.** Cada concepto va con una pantalla real: el contexto, la fuente conectada, el output,
  la tarea corriendo. Más de 45 segundos a cámara sobre un concepto piden una pantalla.
- **Interpelación.** Mínimo una por bloque, y nunca dos seguidas del mismo tipo: la pregunta de
  espejo (con respuesta concreta e incómoda), la escena reconocible (su semana, con su jerga) o la
  objeción anticipada (se nombra y se responde en el mismo bloque). No cuentan la pregunta de coach
  («¿te pasó?»), la de respuesta obvia, la que no cambia nada ni la que lo trata de principiante.
- **Micro-promesa.** No resume: abre una tensión nueva.

**El test de profundidad.** Cada interpelación pasa cuatro preguntas; si falla una, se reescribe.
(1) ¿Ya lo resolvió con lo que ya usa? Entonces lo trata de principiante. (2) ¿Lo incomoda o lo
halaga? Tiene que dejarlo en «pará, eso no lo tengo». (3) ¿Toca su forma de pensar o solo su
herramienta? (4) ¿De qué línea de `brand/avatar.md` sale? Si no se puede citar, está inventada: el
avatar se abre antes de escribir.

**Rama outlier: resultado primero → construcción → lecciones.** De 12 a 20 minutos. El resultado
funcionando son los primeros 60 segundos. La construcción va paso a paso y en pantalla, y cada
sección arranca con «Ahora hacemos X»; si la demo falla, se muestra, se diagnostica en voz alta y se
resuelve. Las lecciones dicen qué funcionó, qué se cambiaría y los límites reales: ahí vive el lado
B.

**Rama servicio: el video de venta**, de 8 a 15 minutos. Sigue el orden del cambio de creencia:
primero se nombra la creencia falsa, después lo que cuesta, y recién ahí la verdadera. Si la
verdadera llega antes, la falsa la anula: «sí, lo sé, pero yo no puedo».

1. **La escena y la creencia falsa:** el cliente en el momento del problema («El momento de
   quiebre»), diciéndose lo que se dice («Por qué todavía no te compra»). Es el momento en que el que
   mira piensa «me leyó la mente».
2. **Lo que ya probó**, y por qué esa creencia lo frenó.
3. **Lo que le cuesta seguir así:** números reales, por mes y con su fuente. Nunca una proyección
   inflada a años.
4. **La creencia verdadera:** la idea del video, dicha como el diagnóstico de fondo.
5. **La prueba:** lo construido, en pantalla, y qué cambió, solo con cifras reales.
6. **Cómo trabajás:** una vez, y sin precio.
7. **El pedido chico**, en voz alta: el destino más liviano (un recurso, una lista). El pedido grande
   (trabajar juntos) va solo escrito, en la descripción y en el comentario fijado: pedirlo en voz
   alta a alguien que recién llega lo quema.

**La sesión** (`sesion`) sigue la forma de la sesión real: contexto → oferta y equipo → limitación →
objetivo → preguntas → plan en vivo. La grabación es larga; editada, respeta el techo de 20 minutos.
Mientras el método de la persona no tenga nombre, no se bautiza en cámara.

El guion queda en `<carpeta>/video.md`.

### 7. Chequeos que frenan

Si un chequeo falla, el video vuelve al paso 5 o al 6. No se graba con un chequeo abierto.

**Rama outlier: anti-copia, en 3 puntos**, contra la transcripción de la referencia, no de memoria.
El packaging se replica a propósito (paso 5): el chequeo es sobre el contenido.

1. **Estructura:** el orden de los bloques no es el de la referencia.
2. **Ejemplos:** no se usa ninguno de sus ejemplos, sus casos ni sus demos.
3. **Tesis:** la tesis es el lado B de la persona, no la del otro canal.

**Rama servicio: anonimato.**

1. **La lista de lo prohibido:** del caso, la empresa, las personas, sus marcas y productos, el
   dominio y los correos; y cualquier dato que lo identifique, como la ciudad o un número muy
   particular. La lista la da la persona y queda en `## Chequeos` de `video.md`, que vive en
   `workspace/` y no se versiona. Con permiso registrado, sale de la lista solo lo que el permiso
   cubre.
2. **La búsqueda:** cada término, en el título, el texto de la miniatura, las slides y lo que se
   dice. Tiene que dar 0.
3. **Las cifras:** cada una cita su fuente (el caso o la conversación). Anonimizar cambia lo que
   identifica (el rubro, la escala), no lo que prueba (la proporción, el antes y el después). Nunca
   se inventa una mejora.
4. **Las pantallas** son del sistema propio o de datos de prueba. Nada del sistema real del cliente.

La búsqueda se repite sobre la transcripción del video editado (paso 10) y sobre los clips (paso 12).

### 8. Presentación

**Común.** El brief de slides sale del guion (`video.md`, `## Brief de slides`). Las slides son apoyo
conceptual puntual (un esquema, una tensión, una comparación) y no reemplazan la pantalla real. El
texto va literal del brief, sin expandir. En un video de servicio, las slides entran en la búsqueda
del paso 7. La arma `armar-presentacion-yt`, un deck de slides, o `armar-presentacion-canvas`, un
tablero, cuando la idea tiene forma de grafo; los dos dejan el archivo al lado de `video.md`.

### 9. Antes de grabar y grabar

**Común.**

- [ ] El título y la miniatura están cerrados, el guion está aprobado con sus chequeos en 0, hay una
      sola promesa central y la duración estimada entra en la rama.
- [ ] La pantalla del gancho existe y se probó. Si la demo no corre, se cambia el gancho.
- [ ] Las integraciones de la demo están activas, el flujo se corrió una vez entero y los servicios
      externos responden.
- [ ] Los datos de prueba están cargados, no se generan en vivo. En un video de servicio, nunca son
      los del cliente.
- [ ] La pantalla está limpia: pestañas cerradas, notificaciones en silencio, y a la vista ningún
      dato de un cliente ni ninguna credencial (una clave, una contraseña, un `.env` abierto). Las
      barras laterales cuentan: una lista de chats con el nombre de un cliente es un dato de un
      cliente.
- [ ] Las carpetas y los historiales que nombran clientes quedan cerrados o filtrados.
- [ ] El micrófono está probado: 30 segundos grabados y escuchados.
- [ ] Si el programa de grabación lo permite, graba en horizontal y en vertical a la vez: la vertical
      es la que usan los clips del paso 12.
- [ ] Después de grabar, se escuchan los primeros 2 minutos, y el gancho se entiende sin contexto.

**Rama servicio, la sesión:**

- [ ] El permiso está firmado antes de grabar y registrado en el caso, con su alcance. El cliente
      sabe qué no se va a mostrar.
- [ ] El audio se graba aparte, como respaldo del de la llamada.

El permiso se pide por escrito y se guarda:

```
Autorizo a [tu nombre o tu marca] a grabar la sesión de trabajo del [fecha] y a publicarla, completa
o editada, en YouTube y en sus otros canales (clips, email y redes).
Alcance: [con mi nombre y el de la empresa | con mi nombre, sin la empresa | solo la voz].
No se muestra: [datos, pantallas o temas que quedan afuera].
Puedo pedir que se saque un tramo antes de publicar, y que se despublique más adelante.
[Nombre y apellido], [empresa], [fecha]
```

### 10. Editar

**Común.** Con `editar-yt-low`. Los primeros segundos del gancho no se cortan.

**Lo que se ve en pantalla y no puede salir se tapa, no se corta**, cuando lo que se dice en ese
tramo vale: el nombre o un dato de un cliente, una clave, una contraseña. `editar-yt-low` tapa la
zona con un parche (blur u opaco) y entrega la lista para revisar que el dato quedó cubierto. Un dato
de un cliente va con blur. Una credencial va con parche opaco y además se rota, porque ya quedó en la
grabación cruda. La búsqueda del paso 7 lee texto y no ve la pantalla: esto se mira en el video, en
las dos ramas. Los clips que salen del video entregado heredan los cortes y los parches; los que
salen de la grabación vertical no, porque es otro archivo, y se revisan aparte.

**Rama servicio.** Sobre la transcripción del video editado se corre otra vez la búsqueda del paso 7.
Lo que aparezca se corta o se tapa antes de subir.

### 11. Publicar

**Común.**

1. **Se sube en privado,** a mano, desde YouTube Studio. El videoId existe desde la subida, y sin él
   no hay UTM.
2. **Los links salen del generador local**, nunca a mano: `python tools/utm/utm.py video <videoId>`
   arma un link por destino de `config.json` con `utm_source` y `utm_medium` de la configuración,
   `utm_campaign=<videoId>` y `utm_content=<destino>`.
3. **La descripción:** arriba los links con su llamado, después uno o dos párrafos breves con la
   promesa del video, los bloques fijos de la persona (sus redes, la suscripción) y, al final, los
   capítulos, desde 00:00.
4. **El comentario fijado** lleva los mismos links.
5. **La pantalla final y las tarjetas.** Las tarjetas van donde el guion nombra otro video.
6. **Publica la persona**, el día que le tocó.
7. **La pieza pasa a `publicada`**, con el link, el videoId y la fecha de lectura.

- **Rama outlier:** la pantalla final lleva a la lista de entrada.
- **Rama servicio:** el video se suma a la lista de entrada en el orden que le toca, y su pantalla
  final lleva al siguiente de la lista.

**La capacidad es `publicar-yt-video`**, y corre sobre el video ya subido en privado. Prepara y
aplica la publicación: los links con UTM, los capítulos desde el render final, la descripción breve,
el comentario fijado y los momentos en que el video nombra otro video, para las tarjetas. Simula por
defecto, y cada escritura en YouTube pide la confirmación explícita de la persona. No sube el video
ni lo hace público: la persona avisa con **«ya publiqué el video»** cuando está público.

### 12. Clips y distribución

**Común.** Los clips: `sacar-clips` elige los momentos y `armar-clips` los monta, con el llamado de
`brand/llamados.json` y la miniatura de este video. La grabación vertical ahorra el reencuadre.
Además van el email del video (`escribir-email`, `method/compartir-video-por-email.md`) y el post de
LinkedIn (`crear-post-linkedin`), uno de cada uno, con el link, si esos canales están en
`brand/canales.md`. El email arranca cuando el video está público y la persona avisa «ya publiqué el
video».

**Rama servicio.** Los clips, el email y el post pasan por la misma búsqueda del paso 7.

### 13. Medir

**Común.** La decisión la toma la persona, siempre: **repetir**, **variar una cosa** o **cortar**. Una
capacidad puede sugerir con los números, y nunca escribe la decisión. Se cambia una variable por vez.

**Los umbrales** salen de `brand/canales.md`, «Cómo medís». Si no los dice, el punto de partida del
método es relativo al canal propio, porque un número fijo no sirve igual para un canal de cien
suscriptores que para uno de cien mil:

| | Outlier | Servicio |
|---|---|---|
| Cuándo | A los `reading_days.outlier` días de publicado (7) | A los `reading_days.servicio` días (14) |
| Qué se mira | Views; % de descubrimiento (búsqueda más sugeridos); retención | Conversaciones atribuidas; retención |
| Repetir | Views de 2 veces la mediana a la misma edad de los últimos 10 videos largos del canal o más, **y** descubrimiento alto (40% o más, como punto de partida) | 1 conversación atribuida o más: se repite con otro ángulo del mismo caso |
| Cambiar el packaging | Views por debajo de la mitad de esa mediana, **o** descubrimiento bajo (menos de 20%) | — |
| Cambiar el gancho o la estructura | Retención muy por debajo de la mediana del canal | La retención se mira, pero no es un umbral |

- **Una conversación atribuida** es un formulario con el UTM del video (`utm_campaign` igual a su
  videoId), una conversación que nombra el video o un mensaje que lo nombra, preguntado a mano.
- **Cambiar el packaging:** se prueba la alternativa del paso 5 (el título o la miniatura, uno solo),
  y el cambio se anota en la pieza. **Cambiar el gancho** vale para el próximo video con ese patrón:
  este ya está grabado.
- **Lo que cae entre las franjas** no tiene regla: se decide mirando la pieza. **Un servicio con 0
  conversaciones** tampoco: primero se mira si tuvo tráfico, porque si nadie lo vio, el problema es
  la distribución y no el video.
- **Los cortes de descubrimiento son un punto de partida**, no una medida: se ajustan con los videos
  propios. **El CTR** se anota en cada pieza, sin umbral, hasta tener 10 videos con el dato. **Una vez
  por mes** se revisan la lista de entrada y el video fijado.

## Qué puede salir mal

- **El outlier es un Short, o está dentro de su propia línea base.** La señal sale inflada. Antes de
  armar la ficha se miran la duración y cómo se calculó la mediana.
- **La referencia se copia sin querer**, porque después de leer la transcripción la estructura se
  pega. Por eso el anti-copia se hace contra la transcripción.
- **Un cliente se reconoce por un detalle**: una barra lateral con su nombre, un correo en pantalla,
  un número muy particular. La búsqueda sobre las slides, la transcripción y los clips encuentra lo
  que está escrito o dicho, no lo que quedó grabado en la pantalla: eso se mira en el video y se tapa
  con un parche (paso 10). En un outlier no hay búsqueda de anonimato, así que la pantalla se limpia
  antes de grabar (paso 9).
- **Una credencial queda en la grabación**: una clave en la terminal, un `.env` abierto, una
  contraseña en un panel. Se tapa con un parche opaco y se rota igual: taparla en el video no la saca
  de la grabación cruda ni de las capturas de trabajo.
- **Se edita mientras se graba.** Un trabajo que usa la placa de video (transcribir, renderizar)
  puede congelar la cámara de lo que se está grabando. No se edita mientras se graba, ni al revés.
- **Se nombra el método antes de tiempo.** Hasta que la persona le pone nombre, el video de servicio
  muestra el trabajo sin bautizarlo.
- **Un video de servicio se juzga por views**, y se corta uno que convierte.
- **Armar el sistema se come la semana.** Si el día de grabar no está todo, se graba igual, con las
  fichas y el guion hechos a mano con este método.

## Criterio de done

- [ ] Los videos de la semana están publicados, cada uno en su día.
- [ ] Cada uno tiene su pieza en `workspace/piezas.json` en estado `publicada`, con su fecha de
      lectura.
- [ ] Cada link de la descripción y del comentario fijado salió del generador local.
- [ ] Los outliers pasaron el anti-copia del contenido, y el de servicio dio 0 en la búsqueda de lo
      prohibido.
- [ ] El de servicio está en la lista de entrada, y su pantalla final lleva al siguiente.

## Quién decide

La persona elige las fuentes, aprueba cada paso, graba, publica y toma cada decisión del paso 13.
Las capacidades proponen y dejan borradores: no publican ni deciden.

## Anexo: packaging propio (solo si la persona lo pide)

> No se aplica por defecto: el packaging de un outlier se replica de su referencia (paso 5). Este
> método se usa cuando la persona pide pensar un packaging desde cero, y sus números se calibran con
> los videos de su canal.

**La puerta suele ser algo concreto nombrado:** una herramienta, un producto, un resultado. Se entra
por lo concreto y se sale por la tesis. Una puerta que funcionó también se satura: es una
plantilla, no una fórmula.

**El título.** Se escriben de 15 a 20 crudos y se descarta el que falla una de las 4 preguntas. De
los que quedan se eligen 3, y de esos, el más simple, no el más inteligente.

1. **¿Cuál es la tensión?** Se titula la tensión, no el tema: «Lo interesante no es [el tema]. Lo
   interesante es [la tensión]».
2. **¿Es un caballo de Troya?** ¿Le haría clic alguien que sabe poco del tema pero al que le importa
   el dolor? Si solo le interesa al que ya conoce la herramienta, está demasiado filtrado.
3. **¿Qué puede tocar el espectador?** Un número, un personaje, plata o una escena. «La clave» o «lo
   que nadie te dice» no cuentan: son frases de coach.
4. **¿Se responde «sí, obvio»?** Se descarta. El bueno hace pensar «pará, ¿cómo?».

**El desempate:** entre finalistas gana el que nombra el resultado que el avatar quiere, no el
método. **Si la tensión queda pegada al tema**, se sube un escalón (tema → observación → creencia que
contradice → cambio de mercado → cambio en las empresas) hasta el más alto que todavía conserva la
promesa del canal.

**La forma.** Un título corto rinde más que uno largo: el punto de partida es de 50 a 60 caracteres.
Mayúsculas en las palabras con peso (la herramienta, el resultado, el giro). Números cuando anclan,
no por reflejo. **Prohibido:** «transformación digital», «innovar», «potenciar», «sinergia»,
«disruptivo», «todo lo que necesitás saber», las referencias de serie («ep. 3 de...»), la raya (em
dash) dentro de la frase y lo que prohíba `brand/voz.md`.

**La categoría**, como hipótesis a probar con el canal propio:

| Categoría | Forma | Cuándo |
|---|---|---|
| Revelación | «Creía X. Descubrí Y.» | Suele ser la mejor apuesta |
| Error | «Todos hacen X. Está mal.» | Retiene bien; para atraer necesita una puerta concreta |
| Descriptivo o SEO | Describe el contenido | Solo con demanda de búsqueda comprobada para el término |
| Predicción | «Algo grande va a cambiar.» | La apuesta más floja: poco alcance y poca retención |
| Historia | «Fui... hice... encontré...» | Solo si la historia es sobre algo concreto; la historia personal pura rara vez rinde |

**La miniatura es la otra mitad del hueco.** El título afirma la tensión completa; la miniatura tira
el dato incompleto que obliga a abrir el video. Por eso, **cero signos de pregunta**: el texto es una
afirmación incompleta, y la pregunta vive en la cabeza del que mira.

```
BRIEF DE MINIATURA: [título del video]
Texto:    línea 1 "[texto]" · línea 2 "[texto]"
          ultra bold, mayúsculas, trazo fino, arriba y a todo el ancho
Sujeto:   la persona, expresión [cuál], postura [cuál]; fondo removido, sombra sutil debajo
Anclaje:  [logo, herramienta o número], a la [izquierda | derecha], cerca del 30% del ancho
Fondo:    degradé de [color A] a [color B], con los colores de brand/brand.json
Mobile:   texto y expresión legibles a unos 2 cm en el celular
```

- [ ] El texto es una afirmación incompleta de menos de 4 palabras, y no repite el título.
- [ ] La persona está aislada, con la expresión del tono (serio para un análisis, sorpresa para una
      intriga, directo para un tutorial). Nunca una foto genérica.
- [ ] El fondo no es blanco ni negro puro, y no sobra nada: para sumar algo, primero se saca algo.
- [ ] A unos 2 cm en el celular, se lee el texto y se distingue la expresión.
