---
name: analizar-yt-video
description: "Trigger: analizá la performance del canal, cómo viene YouTube, qué videos funcionaron, métricas del canal de YouTube, analizá los últimos videos, informe del canal, /analizar-yt-video. Lee las métricas del canal propio por la Analytics API y produce un informe con los patrones de contenido y recomendaciones para los próximos videos, leído contra el método y los temas de la persona. Es de solo lectura."
license: MIT
metadata:
  author: australis-ai
  version: "1.0"
---

# Analizar la performance del canal

Lee las métricas del canal propio de la persona y produce un informe con lo que sirve para su
estrategia de contenido: qué funcionó, qué patrón hay detrás y qué hacer con eso.

## Argumentos opcionales

- `--dias N`: el período de análisis, en días. Por defecto, 90.
- `--videos N`: cuántos videos recientes se analizan, de 1 a 50. Por defecto, 25.

## Paso 1 — Las métricas

```bash
node tools/youtube-channel-admin/fetch-metrics.js --dias <DIAS> --videos <VIDEOS>
```

Desde la raíz del repositorio, con los valores pedidos o los de por defecto. El script lee las
credenciales de `.env` por su cuenta.

**Cada corrida consume cuota de la API**: el script pide el analytics de cada video por separado, que
es la única forma de que la retención venga real. No se corre en loop; si falla, se lee el error
antes de reintentar.

| Código | Qué pasó | Qué hacer |
|---|---|---|
| 0 | El JSON del canal | Seguir al paso 2 |
| 1 | Error de la API o de red | Mostrar el error. Si dice `invalid_grant`, la autorización venció: `operar-auth-youtube` |
| 2 | Falta autorizar el canal (`NO_TOKENS` en stderr) | Correr `operar-auth-youtube`, esperar a que la persona complete el login, y reintentar una vez |
| 3 | Falta configurar: no están las credenciales de Google | `/conectar`, bloque YouTube. No se abre `.env` |

El script también avisa por stderr cuando el analytics de un video puntual no está disponible. Eso no
es un error: ese video queda con las métricas públicas y sin retención (`conAnalytics: false`), y
conviene decirlo en el informe en vez de presentar un cero como si fuera un dato.

## Paso 2 — Leer el JSON

El JSON trae `canal` (suscriptores, views totales, cantidad de videos), `periodo` (views, watch time,
suscriptores ganados y perdidos) y `videos`, con una entrada por video: título, fecha, descripción
recortada, etiquetas, duración, views, watch time, duración promedio de vista, retención promedio,
`conAnalytics`, likes, comentarios, suscriptores ganados y perdidos, y engagement.

El período de analytics de cada video arranca en su fecha de publicación, no en el inicio del período
del canal: el watch time y la retención son los de toda su vida.

Para leerlo contra lo de la persona: `brand/temas.md` (sus temas de búsqueda), `brand/perfil.md`
(sus ideas, «Lo que repetís siempre») y las piezas de YouTube
(`python tools/content/records.py piezas listar --canal youtube`), que dicen qué rama, qué idea y qué
hipótesis tenía cada video planificado.

## Paso 3 — Escribir el informe

```
### Canal: estado general
Suscriptores, views totales, el período analizado con sus fechas, y en el período: views, watch
time, suscriptores ganados y perdidos.

### Los mejores videos del período
Dos tablas: los 5 mejores por views y los 5 mejores por watch time.
Columnas: título, views, watch time (horas), duración promedio de vista, engagement (%).

### Patrones de contenido
A partir de títulos, etiquetas, métricas y, si están, las piezas:
- ¿Qué temas (de brand/temas.md) y qué ideas traen más views?
- ¿Qué temas traen más watch time, que es el interés profundo?
- ¿Rinden distinto los outliers y los videos de servicio?
- ¿Cuál es la frecuencia de publicación? ¿Es consistente con brand/canales.md?
- ¿Hay relación entre la duración del video y la retención?

### Oportunidades y recomendaciones
De 3 a 5 recomendaciones concretas para los próximos videos, salidas de los datos.
Formato: problema o patrón observado → acción recomendada.
```

Las recomendaciones salen de los números de esta corrida. Si un patrón se apoya en dos o tres
videos, decirlo: una muestra chica es una hipótesis, no una conclusión.

## Paso 4 — Entregar

Mostrar el informe. Si la persona lo pide, guardarlo en
`workspace/research/<AAAA-MM-DD>-analisis-canal.md`.

Para leer el informe contra el método está `method/producir-video-youtube.md`: las dos ramas, outlier
y servicio («Las dos ramas»), los umbrales con los que se decide cada una (paso 13, o «Cómo medís» de
`brand/canales.md`) y el anexo «Packaging propio», que se usa solo si la persona pide pensar un
packaging desde cero.

**La lectura de una pieza** (paso 13 del método: a los días de `reading_days` de `config.json`, con su
umbral) la decide la persona. Esta capacidad puede mostrar, para una pieza publicada, sus números
contra el umbral que tiene escrito y sugerir qué franja le toca; **nunca escribe `resultado` ni
`decision`**: la persona los dicta y se guardan con `planificar-semana-youtube` o con
`records.py piezas actualizar`.

## Qué nunca hace

- **No inventa un número.** Si el analytics de un video no vino, se dice; no se completa con la
  métrica pública haciéndola pasar por retención.
- **No modifica nada del canal.** Es de solo lectura.
- **No corre en loop.** Cada corrida cuesta cuota.
- **No decide la lectura** ni escribe la decisión de una pieza.
