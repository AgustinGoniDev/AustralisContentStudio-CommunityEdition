#!/usr/bin/env python3
"""
Las reglas sobre lo que devuelve el Social Planner de GoHighLevel. Sin HTTP adentro.

Recibe las listas tal como las entrega `ghl_client.py` y devuelve numeros, asi
se puede probar sin credenciales ni red.

UN SOLO CRITERIO DE DIA. GoHighLevel devuelve todo en UTC. Una sola funcion
decide a que dia pertenece un instante (`dia_de`), en la zona de trabajo:
`timezone` de config.json. Una publicacion de las 22:00 no se corre al dia
siguiente por estar leida en UTC.

AUSENTE NO ES CERO. Lo que no se pudo calcular sale como None, y lo que se
descarto se cuenta y se devuelve: una lista que encoge en silencio es
indistinguible de una consulta que trajo de menos.
"""

from collections import defaultdict
from datetime import datetime, timezone

import _config

# Estados de una publicacion que cuentan como trabajo hecho o comprometido.
# Cualquier otro (borrador, error, eliminado) no se suma, pero se informa.
ESTADOS_QUE_CUENTAN = ('published', 'scheduled')

PLATAFORMA_DESCONOCIDA = 'desconocida'


def zona(tz=None):
    """La zona en la que se decide el dia de cualquier cosa. Por omision, la de config.json."""
    return tz or _config.zona()


def instante_de_ms(valor, tz=None):
    """Epoch en MILISEGUNDOS a datetime con zona. None si no es un numero.

    No se adivina la unidad por el orden de magnitud. Un booleano no es un
    numero valido aunque Python lo trate como int.
    """
    if isinstance(valor, bool) or not isinstance(valor, (int, float)):
        return None
    try:
        return datetime.fromtimestamp(valor / 1000, tz=zona(tz))
    except (OverflowError, OSError, ValueError):
        return None


def instante_de_iso(valor, tz=None):
    """Texto ISO a datetime con zona. None si no parsea.

    Un ISO SIN zona se lee como UTC: GoHighLevel publica en UTC, y leerlo en la
    hora de la maquina daria dias distintos segun donde corra.
    """
    if not isinstance(valor, str) or not valor.strip():
        return None
    try:
        crudo = datetime.fromisoformat(valor.strip().replace('Z', '+00:00'))
    except ValueError:
        return None
    if crudo.tzinfo is None:
        crudo = crudo.replace(tzinfo=timezone.utc)
    return crudo.astimezone(zona(tz))


def dia_de(instante, tz=None):
    """A que dia 'AAAA-MM-DD' pertenece un instante, en la zona de trabajo."""
    if instante is None:
        return ''
    return instante.astimezone(zona(tz)).strftime('%Y-%m-%d')


def publicaciones_dia(posts, dia, tz=None):
    """Que se publico y que quedo programado en un dia, por plataforma.

    `posts` son los elementos de `results.posts`; `dia` es 'AAAA-MM-DD' en la
    zona de trabajo. Levanta ValueError si `dia` no es una fecha.

    Reglas:

    - Solo cuentan `published` y `scheduled`; el resto se informa en
      `otro_estado` con su nombre.
    - La hora sale de `publishedAt` y, si no esta, de `scheduleDate`.
    - `piezas` es el MAXIMO entre plataformas, no la suma: el mismo clip en
      tres redes son tres publicaciones y una pieza.
    """
    try:
        datetime.strptime(str(dia), '%Y-%m-%d')
    except (TypeError, ValueError):
        raise ValueError(f"El dia tiene que ser 'AAAA-MM-DD' y llego: {dia!r}") from None

    por_plataforma = {}
    otro_estado = defaultdict(int)
    otro_dia = 0
    sin_fecha = 0
    fecha_ilegible = 0

    for post in posts or []:
        post = post or {}
        estado = post.get('status')
        if estado not in ESTADOS_QUE_CUENTAN:
            otro_estado[estado if estado else '(sin estado)'] += 1
            continue

        crudo = post.get('publishedAt') or post.get('scheduleDate')
        if not crudo:
            sin_fecha += 1
            continue
        instante = instante_de_iso(crudo, tz) or instante_de_ms(crudo, tz)
        if instante is None:
            fecha_ilegible += 1
            continue
        if dia_de(instante, tz) != dia:
            otro_dia += 1
            continue

        plataforma = (post.get('platform') or '').strip().lower() or PLATAFORMA_DESCONOCIDA
        fila = por_plataforma.setdefault(plataforma, {'publicados': 0, 'programados': 0, 'total': 0, 'horas': []})
        fila['publicados' if estado == 'published' else 'programados'] += 1
        fila['total'] += 1
        fila['horas'].append(instante.astimezone(zona(tz)).strftime('%H:%M'))

    for fila in por_plataforma.values():
        fila['horas'].sort()

    publicados = sum(f['publicados'] for f in por_plataforma.values())
    programados = sum(f['programados'] for f in por_plataforma.values())
    return {
        'dia': dia,
        'zona': str(zona(tz)),
        'por_plataforma': dict(sorted(por_plataforma.items())),
        'publicados': publicados,
        'programados': programados,
        'total': publicados + programados,
        'piezas': max((f['total'] for f in por_plataforma.values()), default=0),
        'leidos': len(posts or []),
        'otro_dia': otro_dia,
        'sin_fecha': sin_fecha,
        'fecha_ilegible': fecha_ilegible,
        'otro_estado': dict(sorted(otro_estado.items())),
    }
