# Outliers

El motor con el que `investigar-yt-tema` busca la fuente de la semana (paso 2 de
`method/producir-video-youtube.md`, rama outlier).

| Archivo | Qué es |
|---|---|
| `outliers.py` | El motor: busca por tema en 15 idiomas, mide cada video contra su canal y arma el informe |
| `medir.py` | Mide links sueltos, los de Radar (`tools/radar/`), con las funciones y la cuenta de `outliers.py`, y junta las corridas para el informe |

`outliers.py` no es una capacidad: la capacidad es el agent `investigar-yt-tema`, que lo corre.

## Qué hace `outliers.py`

Busca en YouTube por tema en 15 idiomas, leyendo las mismas páginas que ve el navegador: sin la API
de YouTube, sin clave y sin cuota. Mide cada video contra la mediana de los 15 videos largos de su
canal más cercanos en el tiempo, con las vistas ajustadas por la edad, y se queda con los que pasan
la vara.

**La vara** sale de `outliers` en `config.json`. Los valores de partida:

| Clave | De partida | Qué es |
|---|---|---|
| `min_views` | 20000 | Vistas mínimas del video |
| `min_minutes` | 8 | Duración mínima, en minutos |
| `min_channel_median` | 3000 | La mediana mínima del canal: con menos, el múltiplo miente |
| `multiple_min` | 3 | Desde cuántas veces su canal es outlier |
| `multiple_max` | 60 | Hasta cuántas: más arriba casi siempre es un canal chico con un golpe de suerte |

Además, el tema tiene que estar en el título, sin lo vetado y sin los videos del canal propio.

El título real sale del oEmbed, porque el buscador lo traduce. El idioma del video se detecta por el
título.

## Uso, desde la raíz

```bash
python tools/outliers/outliers.py buscar <consultas.json> --salida <resultados-<tema>.json> --tope 250
python tools/outliers/medir.py medir <link> [<link> ...] --salida <radar.json> [--mi-canal @canal]
python tools/outliers/medir.py juntar <resultados-*.json> [<radar*.json>] --salida <resultados.json>
python tools/outliers/outliers.py informe <resultados.json> --traducciones <traducciones.json> --salida <informe.html>
```

`consultas.json` lleva los temas, cómo se busca cada uno en cada idioma, las palabras que tienen que
estar en el título (en todos los alfabetos), los vetos y el canal propio. Lo arma el agent desde
`brand/temas.md`:

```json
{"temas": [{"tema": "agentes de WhatsApp con IA",
            "claves": ["whatsapp", "واتساب", "ватсап", "वॉट्सऐप", "ワッツアップ", "왓츠앱"],
            "consultas": {"es": ["agente de whatsapp con ia", "chatbot de whatsapp con ia"],
                          "en": ["whatsapp ai agent", "ai whatsapp chatbot"]}}],
 "vetos": ["zapier"],
 "mi_canal": "@canal"}
```

Los 15 idiomas: `es · pt · en · hi · ru · zh-Hans · ja · ko · de · fr · tr · id · ar · it · vi`.
`traducciones.json` es `{"<id del video>": "<traducción literal del título>"}`. Los archivos de una
corrida van en `workspace/research/<lunes>-outliers/`, que no se versiona.

## `medir.py`

- **`medir`** mide cada link contra los videos largos de su canal, con `outliers.medir`. El canal
  sale de la página del video, que da además las vistas exactas y la fecha de publicación. Deja un
  archivo con la forma de `resultados.json`, donde cada video lleva `fuente: "radar"`, `idioma_codigo`
  (el código de los 15), `publicado` y `no_pasa`, la lista de los pisos de la vara que no cumple: un
  video que no llega se mide igual y se marca. Lo que no se puede medir va a `no_medidos` con el
  motivo, nunca con un número inventado. El caso más común es un video más viejo que la primera
  página de la pestaña «Videos» de su canal (unos 30 videos): no hay con qué compararlo.
- **`juntar`** une los `resultados` de cada tema y los de `medir` en un solo archivo, sin repetir
  videos, que `outliers.py informe` lee tal cual, e imprime una línea por video. A los de la búsqueda
  les suma `idioma_codigo` y `publicado`.

`publicado` es exacto cuando vino de la página del video (`publicado_exacto: true`). Si no, se
calcula desde la edad que muestra YouTube («hace 2 meses»), que es aproximada: puede errar en
semanas (`publicado_exacto: false`).

Funciona también con `python -I`: agrega su propia carpeta a `sys.path` para encontrar `outliers.py`.

## El corte de YouTube

**Después de unos 250 pedidos seguidos, YouTube manda las páginas vacías, sin error.** Por eso:

- **Un tema por llamada**, con `--tope 250`. El tope frena solo la medición: las búsquedas de un
  tema se hacen todas, y con 15 idiomas, 2 o 3 consultas por idioma y los dos órdenes del buscador
  son de 60 a 90 pedidos.
- **Una tanda entera en cero es el límite**, no que no haya outliers: `encontrados (distintos): 0`, o
  `medidos contra su canal: 0` con todo sin medir. Se frena, no se reintenta en el momento, y los
  temas que faltan se corren más tarde.

## Qué necesita

Python 3.10 o más nuevo y `curl` (viene con macOS y con Windows 10 y 11; sin `curl`, usa Python).
Ninguna dependencia ni clave.

## Si se cambia `outliers.py`

1. Ver en el diff si cambió algo de lo que usa `medir.py`: `traer`, `oembed`, `largos_del_canal`,
   `medir`, `idioma_del_titulo`, `mi_canal`, `_parecido`, `_miles`, `PAISES` y las constantes de la
   vara. Si cambió, se adapta `medir.py`, que no duplica la cuenta. Si cambian los idiomas,
   `medir.py` frena hasta que se actualice su tabla `CODIGO`.
2. Una prueba corta en una carpeta temporal: un tema, dos idiomas, `--tope 60`, y `medir.py` sobre
   uno de los resultados.
