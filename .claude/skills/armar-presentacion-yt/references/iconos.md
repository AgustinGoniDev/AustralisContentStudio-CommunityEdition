# Sistema de íconos

Un emoji es la fuente del sistema operativo: cambia en cada máquina, no tiene el color de la marca y
lee barato en cámara. Un ícono de trazo escala limpio a 1080p, hereda el acento y es consistente
slide a slide.

## Uso

El sprite es uno solo para todo el estudio: `brand/assets/iconos.svg` (lo usan también el tablero,
el carrusel y las tarjetas animadas). Pegar en el `<defs>` del deck **solo los `<symbol>` que usa**,
copiados de ahí, y referenciarlos:

```html
<svg class="icon icon-accent"><use href="#i-cpu"/></svg>
```

| Clase | Tamaño | Cuándo |
|---|---|---|
| `.icon-lg` | 96px | El ícono es el protagonista de la slide |
| `.icon` | 64px | Dentro de una card |
| `.icon-sm` | 44px | Item de lista, paso de secuencia, punto de pipeline |

Color: `.icon-accent` (el acento) por default, `.icon-danger` para la columna negativa. Sin clase, hereda
el color del texto.

## Mapa concepto → ícono

| Concepto | ID |
|---|---|
| IA, agente, modelo, sistema | `i-cpu` |
| Magia, capacidad nueva, resultado | `i-sparkles` |
| Automatización, workflow | `i-workflow` |
| Capas, estructura, stack | `i-layers` |
| Producto, entregable, paquete | `i-box` |
| Ciclo, loop, iteración, retroalimentación | `i-repeat` |
| Consecuencia, siguiente paso, flecha de flujo | `i-arrow-right` |
| Ramificación, versiones, alternativas | `i-git-branch` |
| Bifurcación, dos caminos | `i-split` |
| Memoria, base de datos, contexto persistente | `i-database` |
| Documento, prompt, archivo de instrucciones | `i-file-text` |
| Métricas, reporte, dashboard | `i-bar-chart` |
| Crecimiento, mejora, resultado que sube | `i-trending-up` |
| Integración, conexión entre herramientas | `i-link` |
| Enchufe, API, conector | `i-plug` |
| Internet, canal público, alcance | `i-globe` |
| Terminal, comando, CLI | `i-terminal` |
| Código, desarrollo | `i-code` |
| Empresa, PyME, cliente | `i-building` |
| Equipo, personas, avatar | `i-users` |
| Plata, costo, facturación, precio | `i-dollar` |
| Tarjeta, licencia, suscripción, pago recurrente | `i-credit-card` |
| Email, prospección, secuencia | `i-mail` |
| Conversación, DM, soporte | `i-message` |
| Autopiloto, autonomía, agente que trabaja solo | `i-bot` |
| Correcto, lo que sí, la solución | `i-check` |
| Incorrecto, lo que no, el error | `i-x` |
| Alerta, riesgo, gotcha | `i-alert` |
| Pregunta, incógnita, dato por confirmar | `i-help` |
| Tiempo, demora, ahorro de horas | `i-clock` |
| Seguridad, privacidad, datos sensibles | `i-lock` |
| Velocidad, energía, disparador | `i-zap` |
| Objetivo, ICP, foco | `i-target` |
| Investigación, research, análisis | `i-search` |
| Visibilidad, observabilidad, monitoreo | `i-eye` |
| Configuración, proceso, operación | `i-settings` |

## Reglas

- El ícono acompaña, no decora. Si la slide se entiende sin ícono, va sin ícono.
- **Un ícono por card como máximo.** Dos íconos en un mismo bloque compiten.
- No repitas el mismo ícono en dos cards de la misma slide. Si el concepto es el mismo, es una card.
- Nunca `fill`. El sistema es de trazo. La clase `.icon` ya fuerza `fill: none`.
- Si falta un concepto en la tabla, tomá el path de Lucide (lucide.dev, licencia ISC: 24×24, solo
  trazo), agregalo a `brand/assets/iconos.svg` como `<symbol id="i-{nombre}">` y sumalo a esta tabla.
  No inventes geometría.
- **Emoji solo cuando el emoji ES el contenido.** Ejemplo válido: mostrar literalmente qué emoji
  responde un bot. Ejemplo inválido: 🤖 para decir "IA".
