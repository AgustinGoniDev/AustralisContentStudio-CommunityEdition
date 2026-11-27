#!/usr/bin/env python3
"""
La linea de comandos de GoHighLevel del estudio: el Social Planner y el CDN.

Los otros archivos no se invocan solos: `_config.py` resuelve las claves y la
zona horaria, `ghl_client.py` habla HTTP y `ghl_negocio.py` calcula. Este arma
los comandos, elige el formato de salida y --lo mas importante-- es el que
pregunta antes de escribir. Ninguna escritura del cliente pide permiso por su
cuenta: el permiso se pide aca, en un solo lugar.

Las escrituras son dos: `social publicar` y `media subir`.

Tres reglas que son el contrato, no un detalle:

  1. `probar` contesta por codigo de salida: 0 la API respondio, 3 falta
     configurar, 1 la API rechazo la clave o no respondio. Lo usa /conectar.
     Con --format json imprime el objeto y nada mas; los avisos van a stderr.
  2. Toda escritura exige --confirmar. Sin la bandera imprime el cuerpo que
     mandaria y termina con codigo 2, sin escribir nada. El panel corre ese
     ensayo antes de cada publicacion, con los mismos argumentos.
  3. `social publicar` confirmado sale con 4 si la API rechazo la publicacion
     con un 4xx: no se creo nada y la red se puede liberar. Con 1 (un 5xx, un
     corte, una respuesta ilegible) el post puede existir igual, y hay que
     revisar el Social Planner antes de repetir.

Ningun id de cuenta esta escrito aca. Las cuentas sociales entran por
GHL_SOCIAL_ACCOUNTS ("nombre=id,nombre=id"), y `social cuentas` es el comando
que devuelve esos ids para armarla.

Uso, desde la raiz del repositorio:
    python tools/ghl/ghl.py --help
    python tools/ghl/ghl.py probar
"""

import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

# Los modulos hermanos viven al lado de este archivo, y el panel invoca el
# script por ruta absoluta desde la raiz del repositorio.
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _config  # noqa: E402
import ghl_negocio as negocio  # noqa: E402
from _config import ConfigError  # noqa: E402
from ghl_client import GhlClient, GhlError, tipo_de_contenido  # noqa: E402

# Las consolas de Windows arrancan en una codepage que no puede encodear lo que
# devuelve la API. Se fuerza UTF-8 para que la salida sea igual en cualquier maquina.
for _flujo in (sys.stdout, sys.stderr):
    if hasattr(_flujo, 'reconfigure'):
        _flujo.reconfigure(encoding='utf-8')


# ---------------------------------------------------------------------------
# Contratos de salida
# ---------------------------------------------------------------------------

FORMATOS = ('json', 'table', 'plain')

SALIDA_OK = 0
SALIDA_ERROR = 1
SALIDA_SIN_CONFIRMAR = 2
SALIDA_SIN_CONFIGURAR = 3
SALIDA_RECHAZADA = 4

# Cuantos caracteres finales de un id se imprimen donde el id no esta para que
# alguien lo copie: los suficientes para distinguir una cuenta de otra.
COLA_DE_ID = 12


class ErrorDeUso(Exception):
    """La linea de comandos pide algo que no se puede hacer. Sale con 1 y un mensaje que dice que hacer."""


def avisar(texto):
    """Aviso por stderr. El stdout queda limpio para que un JSON siga siendo JSON."""
    print(f'[ghl] {texto}', file=sys.stderr)


def recortar(texto, ancho):
    texto = ' '.join(str(texto if texto is not None else '').split())
    if len(texto) <= ancho:
        return texto
    return texto[:max(0, ancho - 3)] + '...'


def tabla(columnas, filas):
    """Una tabla de ancho fijo. `columnas` son pares (titulo, ancho); `None` sale entero (un id que se copia)."""
    if not filas:
        return '(sin resultados)'
    cabecera = '  '.join(titulo.upper().ljust(ancho or 0) for titulo, ancho in columnas)
    lineas = [cabecera.rstrip(), '-' * len(cabecera.rstrip())]
    for fila in filas:
        celdas = []
        for celda, (_, ancho) in zip(fila, columnas):
            celdas.append(str(celda) if ancho is None else recortar(celda, ancho).ljust(ancho))
        lineas.append('  '.join(celdas).rstrip())
    return '\n'.join(lineas)


def emitir(formato, dato, texto_tabla=None, texto_plano=None):
    """Imprime el resultado en el formato pedido. `dato` es lo que sale con --format json."""
    if formato == 'json':
        print(json.dumps(dato, ensure_ascii=False, indent=2, default=str))
        return
    if formato == 'plain' and texto_plano is not None:
        print(texto_plano)
        return
    if texto_tabla is not None:
        print(texto_tabla)
        return
    print(json.dumps(dato, ensure_ascii=False, indent=2, default=str))


def aviso_de_barrido(cli):
    """Avisa por stderr si la ultima lista vino cortada: una lista parcial leida como total es un dato inventado."""
    barrido = cli.ultimo_barrido or {}
    if not barrido.get('completo', True) and barrido.get('motivo'):
        avisar(f'la salida es parcial: {barrido["motivo"]}')


# ---------------------------------------------------------------------------
# Fechas
# ---------------------------------------------------------------------------

def instante_de_argumento(texto, nombre):
    """Una fecha escrita por una persona: 'AAAA-MM-DD' (las 00:00 de ese dia) o un ISO completo.

    Sin zona, se lee en la zona de trabajo de config.json, no en UTC: la
    escribio una persona. Un ISO con zona explicita se respeta tal cual.
    """
    crudo = (texto or '').strip()
    if not crudo:
        raise ErrorDeUso(f'{nombre} necesita una fecha (AAAA-MM-DD o ISO completo)')
    try:
        instante = datetime.fromisoformat(crudo.replace('Z', '+00:00'))
    except ValueError:
        raise ErrorDeUso(
            f'{nombre}: "{crudo}" no es una fecha. Se escribe AAAA-MM-DD (ejemplo 2026-09-01) '
            f'o un ISO completo (2026-09-01T18:30)'
        ) from None
    if instante.tzinfo is None:
        instante = instante.replace(tzinfo=_config.zona())
    return instante


def dia_de_argumento(texto, nombre):
    """Valida un 'AAAA-MM-DD' y lo devuelve tal cual."""
    crudo = (texto or '').strip()
    try:
        datetime.strptime(crudo, '%Y-%m-%d')
    except (TypeError, ValueError):
        raise ErrorDeUso(f'{nombre} tiene que ser AAAA-MM-DD y llego: "{crudo}"') from None
    return crudo


def iso_utc_ms(instante):
    """Un instante en el ISO UTC con milisegundos que pide el Social Planner ('AAAA-MM-DDTHH:MM:SS.000Z')."""
    return instante.astimezone(timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.000Z')


def hora_local(instante):
    """Un instante en la zona de trabajo, con su desfase."""
    local = instante.astimezone(_config.zona())
    return f'{local:%Y-%m-%d %H:%M} ({local:%z})'


# ---------------------------------------------------------------------------
# Configuracion resuelta para un comando
# ---------------------------------------------------------------------------

def cliente(args):
    """El cliente HTTP ya autenticado. Levanta ConfigError si falta una variable."""
    api_key, location_id = _config.credenciales(getattr(args, 'api_key', None))
    return GhlClient(api_key, location_id)


def nombres_pedidos(texto):
    """Lo que escribio la persona en un argumento separado por comas."""
    return [parte.strip() for parte in (texto or '').split(',') if parte.strip()]


def id_recortado(identificador, cola=COLA_DE_ID):
    """Los ultimos caracteres de un id, con puntos suspensivos adelante.

    La cola se toma del ultimo tramo entre guiones bajos: el id de la subcuenta
    viaja en el medio del accountId del Social Planner, y asi no puede quedar
    adentro un pedazo de ese id.
    """
    texto = str(identificador or '')
    tramo = texto.rsplit('_', 1)[-1][-cola:]
    return tramo if tramo == texto else '...' + tramo


def cuentas_para_mostrar(texto, ids):
    """Las cuentas de una publicacion como se imprimen: alias y cola del id, nunca el id entero."""
    alias = nombres_pedidos(texto)
    if len(alias) != len(ids):
        return [id_recortado(i) for i in ids]
    return [id_recortado(i) if a == i else f'{a} ({id_recortado(i)})' for a, i in zip(alias, ids)]


def resolver_ids(texto, variable, que_es):
    """Nombres separados por coma convertidos a ids de GoHighLevel.

    Con la variable definida, un nombre que no figura es un error: el mapa es
    la fuente de verdad y aceptarlo podria publicar en la cuenta equivocada.
    Sin la variable, lo escrito se toma como id literal y se avisa.
    """
    pedidos = nombres_pedidos(texto)
    if not pedidos:
        raise ErrorDeUso(f'hace falta al menos {que_es}')
    mapa = _config.mapa_env(variable)
    if not mapa:
        avisar(f'{variable} no esta definida: "{texto}" se manda como id literal. '
               f'Los ids los devuelve "ghl.py social cuentas"')
        return pedidos
    resueltos = []
    for pedido in pedidos:
        if pedido not in mapa:
            raise ErrorDeUso(f'"{pedido}" no figura en {variable}. Los nombres configurados son: {", ".join(sorted(mapa))}')
        resueltos.append(mapa[pedido])
    return resueltos


# ---------------------------------------------------------------------------
# Confirmacion de las escrituras
# ---------------------------------------------------------------------------

def ensayo(formato, accion, cuerpo, resumen=None):
    """Imprime lo que se mandaria y devuelve el codigo 2. No toca la red.

    Es el camino por omision de toda escritura. La bandera --confirmar es lo
    unico que lo saltea, y se pide de nuevo en cada corrida.
    """
    dato = {'accion': accion, 'confirmado': False, 'cuerpo': cuerpo}
    if resumen:
        dato['resumen'] = resumen
    lineas = [f'ENSAYO: {accion}', '', 'Esto es lo que se mandaria a GoHighLevel:', '']
    if resumen:
        lineas.extend(resumen)
        lineas.append('')
    lineas.append(json.dumps(cuerpo, ensure_ascii=False, indent=2, default=str))
    lineas.append('')
    lineas.append('No se mando nada. Para mandarlo de verdad, agregar --confirmar.')
    vista = '\n'.join(lineas)
    emitir(formato, dato, vista, vista)
    return SALIDA_SIN_CONFIRMAR


# ---------------------------------------------------------------------------
# Lecturas
# ---------------------------------------------------------------------------

def cmd_probar(args):
    """Dice si la integracion esta en pie: 0 la API respondio, 3 falta configurar, 1 error.

    La llamada de prueba es al listado de cuentas sociales: un GET sin
    paginacion que no lee el registro de ninguna persona.
    """
    try:
        cli = cliente(args)
    except ConfigError as error:
        detalle = str(error)
        emitir(args.format, {'estado': 'falta_configurar', 'detalle': detalle}, detalle, detalle)
        return SALIDA_SIN_CONFIGURAR

    cuentas = cli.social_accounts()
    vencidas = [c for c in cuentas if c.get('isExpired')]
    detalle = f'La API respondio: {len(cuentas)} cuentas sociales conectadas'
    if vencidas:
        nombres = ', '.join(str(c.get('name') or c.get('platform') or '?') for c in vencidas)
        detalle += f'; {len(vencidas)} con el token vencido ({nombres})'
    detalle += '.'
    emitir(args.format, {'estado': 'conectada', 'detalle': detalle, 'cuentas': len(cuentas)}, detalle, detalle)
    return SALIDA_OK


def alias_de_cuentas(cuentas):
    """Un nombre corto y distinto por cuenta, para pegar en GHL_SOCIAL_ACCOUNTS.

    La plataforma sola no alcanza: una red puede tener el perfil y la pagina.
    Cuando una plataforma se repite se agrega el tipo que devuelve la API
    (page, business) y, si todavia empata, un numero.
    """
    plataformas = [(c.get('platform') or 'cuenta') for c in cuentas]
    repetidas = {p for p in plataformas if plataformas.count(p) > 1}
    alias = []
    for plataforma, cuenta in zip(plataformas, cuentas):
        nombre = plataforma
        if plataforma in repetidas:
            tipo = (cuenta.get('type') or '').strip()
            if tipo and tipo != 'profile':
                nombre = f'{plataforma}-{tipo}'
        sufijo = 2
        base = nombre
        while nombre in alias:
            nombre = f'{base}-{sufijo}'
            sufijo += 1
        alias.append(nombre)
    return alias


def cmd_social_cuentas(args):
    """Las cuentas sociales conectadas, con su id: lo que va en GHL_SOCIAL_ACCOUNTS.

    Con --format plain, una linea `alias=id` por cuenta, como la usa /conectar.
    """
    cli = cliente(args)
    cuentas = cli.social_accounts()
    alias = alias_de_cuentas(cuentas)
    columnas = [('alias', 18), ('plataforma', 12), ('nombre', 26), ('vencido', 8), ('id', None)]
    filas = [[a, c.get('platform', ''), c.get('name', ''), 'si' if c.get('isExpired') else 'no', c.get('id', '')]
             for a, c in zip(alias, cuentas)]
    plano = '\n'.join(f'{a}={c.get("id", "")}' for a, c in zip(alias, cuentas))
    emitir(args.format, {'total': len(cuentas), 'cuentas': [{**c, 'alias': a} for a, c in zip(alias, cuentas)]},
           tabla(columnas, filas), plano or '(sin resultados)')
    return SALIDA_OK


def cmd_social_programados(args):
    """Que se publico y que quedo programado un dia, en la zona de trabajo.

    Se pide una ventana mas ancha que el dia y el corte fino lo hace
    ghl_negocio: pedir justo el dia en UTC se come lo que sale de noche.
    """
    cli = cliente(args)
    dia = dia_de_argumento(args.dia, '--dia')
    centro = datetime.strptime(dia, '%Y-%m-%d').replace(tzinfo=_config.zona())
    posts = cli.social_posts_list(desde=iso_utc_ms(centro - timedelta(days=1)), hasta=iso_utc_ms(centro + timedelta(days=2)))
    aviso_de_barrido(cli)

    resumen = negocio.publicaciones_dia(posts, dia)
    filas = [[plataforma, f['publicados'], f['programados'], f['total'], ', '.join(f['horas'])]
             for plataforma, f in resumen['por_plataforma'].items()]
    vista = '\n'.join([
        tabla([('plataforma', 14), ('publicados', 11), ('programados', 12), ('total', 6), ('horas', 38)], filas),
        '',
        f'Piezas (maximo entre plataformas): {resumen["piezas"]}',
        f'Leidos: {resumen["leidos"]} | de otro dia: {resumen["otro_dia"]} | '
        f'sin fecha: {resumen["sin_fecha"]} | fecha ilegible: {resumen["fecha_ilegible"]}',
        f'Otros estados: {resumen["otro_estado"] or "(ninguno)"}',
    ])
    emitir(args.format, resumen, vista, vista)
    return SALIDA_OK


def cmd_social_listar(args):
    """Las publicaciones del Social Planner en un rango de fechas. Lo usa el calendario del panel."""
    cli = cliente(args)
    desde = instante_de_argumento(args.desde, '--desde')
    hasta = instante_de_argumento(args.hasta, '--hasta')
    if hasta < desde:
        raise ErrorDeUso('--hasta es anterior a --desde')

    posts = cli.social_posts_list(desde=iso_utc_ms(desde), hasta=iso_utc_ms(hasta), tipo=args.tipo, limite=str(args.limit))
    aviso_de_barrido(cli)

    columnas = [('plataforma', 12), ('estado', 10), ('cuando', 18), ('texto', 38), ('id', None)]
    filas = []
    for post in posts:
        cuando = post.get('publishedAt') or post.get('scheduleDate') or ''
        instante = negocio.instante_de_iso(cuando) or negocio.instante_de_ms(cuando)
        filas.append([post.get('platform', ''), post.get('status', ''),
                      f'{instante:%Y-%m-%d %H:%M}' if instante else '', post.get('summary', ''), post.get('_id', '')])
    emitir(args.format, {'desde': args.desde, 'hasta': args.hasta, 'total': len(posts),
                         'parcial': not (cli.ultimo_barrido or {}).get('completo', True), 'posts': posts},
           tabla(columnas, filas), '\n'.join(str(p.get('_id', '')) for p in posts) or '(sin resultados)')
    return SALIDA_OK


# ---------------------------------------------------------------------------
# Escrituras
# ---------------------------------------------------------------------------

def cmd_media_subir(args):
    """Escribe en GoHighLevel: sube un archivo al CDN y devuelve su URL.

    La URL que vuelve es publica: cualquiera que la tenga abre el archivo. Por
    eso subir tambien pasa por --confirmar.
    """
    archivo = Path(args.archivo)
    if not archivo.is_file():
        raise ErrorDeUso(f'no existe el archivo: {archivo}')
    cuerpo = {
        'endpoint': 'POST /medias/upload-file',
        'archivo': str(archivo.resolve()),
        'nombre': archivo.name,
        'content_type': tipo_de_contenido(archivo),
        'bytes': archivo.stat().st_size,
    }
    if not args.confirmar:
        return ensayo(args.format, 'subir un archivo al CDN de GoHighLevel', cuerpo)
    cli = cliente(args)
    url = cli.media_upload(archivo)
    emitir(args.format, {'url': url, 'archivo': str(archivo.resolve())}, url, url)
    return SALIDA_OK


def cmd_social_publicar(args):
    """Escribe en GoHighLevel: crea una publicacion en el Social Planner.

    El estado por omision es borrador, el unico que no sale a ninguna red. Con
    'scheduled' o 'published' se imprime ademas un resumen legible --cuentas,
    fecha en la zona de trabajo, primeras lineas del texto-- antes de mandar.

    Con --archivo son dos escrituras en cadena: la subida al CDN y el post. En
    el ensayo la URL todavia no existe, y eso se dice en el cuerpo.

    GHL_USER_ID (el autor) se pide recien al confirmar: el ensayo no manda
    nada y no tiene por que exigir configuracion para decir que mandaria. Las
    cuentas se imprimen como el alias mas la cola del accountId.

    De los bloques por plataforma solo se manda el de YouTube, y solo con
    --titulo-yt: un reel va como Short. Los de Instagram y TikTok no se
    mandan con valores por omision.
    """
    if args.archivo and args.media_url:
        raise ErrorDeUso('--archivo y --media-url no van juntas: una de las dos, o ninguna para un post de solo texto')

    cuentas = resolver_ids(args.cuentas, 'GHL_SOCIAL_ACCOUNTS', 'una cuenta social')

    fecha_iso = None
    instante_fecha = None
    if args.fecha:
        instante_fecha = instante_de_argumento(args.fecha, '--fecha')
        fecha_iso = iso_utc_ms(instante_fecha)
    if args.estado == 'scheduled' and not fecha_iso:
        raise ErrorDeUso('--estado scheduled necesita --fecha')
    if fecha_iso and args.estado != 'scheduled':
        raise ErrorDeUso(f'--fecha solo se usa con --estado scheduled; con "{args.estado}" la API la ignoraria en silencio')

    usuario = _config.leer_env('GHL_USER_ID')
    detalles = {'userId': usuario}
    if args.titulo_yt:
        # `type` es obligatorio al publicar o programar: sin el, la API responde
        # 422 "youtubePostDetails.type must be : video, short".
        detalles['youtubePostDetails'] = {'title': args.titulo_yt[:100], 'type': 'short' if args.tipo == 'reel' else 'video'}

    if args.archivo:
        archivo = Path(args.archivo)
        if not archivo.is_file():
            raise ErrorDeUso(f'no existe el archivo a publicar: {archivo}')
        tipo_media = tipo_de_contenido(archivo)
        media_url = None
    elif args.media_url:
        archivo = None
        tipo_media = tipo_de_contenido(args.media_url)
        media_url = args.media_url
    else:
        # Un post de solo texto. Las redes que exigen imagen o video lo rechazan
        # en la API, y ese error llega tal cual.
        archivo = None
        tipo_media = None
        media_url = None

    def cuerpo_con(url, usuario_a_la_vista=None, cuentas_a_la_vista=None):
        """El cuerpo del post. Los `*_a_la_vista` reemplazan ids por algo que se puede imprimir."""
        cuerpo = {
            'endpoint': 'POST /social-media-posting/{locationId}/posts',
            'accountIds': list(cuentas_a_la_vista or cuentas),
            'summary': args.texto,
            'media': [{'url': url, 'type': tipo_media}] if url else [],
            'status': args.estado,
            'type': args.tipo,
        }
        cuerpo.update(detalles)
        if usuario_a_la_vista is not None:
            cuerpo['userId'] = usuario_a_la_vista
        if fecha_iso:
            cuerpo['scheduleDate'] = fecha_iso
        return cuerpo

    a_la_vista = cuentas_para_mostrar(args.cuentas, cuentas)
    resumen = None
    if args.estado in ('scheduled', 'published'):
        cabeza = [linea for linea in (args.texto or '').splitlines() if linea.strip()][:3]
        resumen = [
            f'Estado:  {args.estado}',
            f'Cuentas: {", ".join(a_la_vista)}',
            f'Cuando:  {hora_local(instante_fecha) if instante_fecha else "ahora"}',
            f'Medio:   {archivo.name if archivo else media_url}',
            'Texto:',
        ]
        resumen.extend(f'  {linea}' for linea in cabeza)

    if not args.confirmar:
        cuerpo = cuerpo_con(media_url, '{GHL_USER_ID}' if usuario else '(falta GHL_USER_ID)', a_la_vista)
        if archivo is not None:
            cuerpo['media'] = [{'url': '(se sube primero el archivo y la URL sale de ahi)',
                                'archivo': str(archivo.resolve()), 'type': tipo_media}]
        return ensayo(args.format, f'crear una publicacion ({args.estado}) en el Social Planner', cuerpo, resumen)

    if not usuario:
        raise ConfigError(
            'Falta GHL_USER_ID: el id del usuario que queda como autor de la publicacion.\n'
            '  La API del Social Planner lo exige al crear un post.\n'
            f'  Se define en {_config.ARCHIVO_ENV} como GHL_USER_ID=<valor>.\n'
            '  Sin la variable el ensayo igual se ve: es el comando sin --confirmar.'
        )

    if resumen:
        for linea in resumen:
            avisar(linea)

    cli = cliente(args)
    try:
        if archivo is not None:
            media_url = cli.media_upload(archivo)
            avisar('archivo subido al CDN')
        creado = cli.social_post_create(
            cuentas=cuentas, texto=args.texto,
            media=[{'url': media_url, 'type': tipo_media}] if media_url else [],
            estado=args.estado, fecha=fecha_iso, tipo=args.tipo, detalles=detalles,
        )
    except GhlError as error:
        # Un 4xx es la API diciendo que no: la publicacion no se creo. Cualquier
        # otra falla (5xx, corte, respuesta ilegible) puede venir despues de que
        # el post exista, y sale con 1. El 408 es un corte, no un no.
        if error.status is not None and 400 <= error.status < 500 and error.status != 408:
            avisar(f'GoHighLevel rechazo la publicacion y no se creo nada: {error}')
            return SALIDA_RECHAZADA
        raise
    if creado.get('rescatado'):
        avisar('GoHighLevel no devolvio el id: se recupero buscando la publicacion en el listado')
    salida = {'id': creado['id'], 'estado': args.estado, 'media': media_url, 'rescatado': creado['rescatado']}
    texto = f'Publicacion {creado["id"]} creada en estado {args.estado}'
    emitir(args.format, salida, texto, texto)
    return SALIDA_OK


# ---------------------------------------------------------------------------
# Linea de comandos
# ---------------------------------------------------------------------------

EJEMPLOS = """\
EJEMPLOS:
  # La integracion esta en pie? (lo corre /conectar)
  python tools/ghl/ghl.py probar

  # Las cuentas sociales, para armar GHL_SOCIAL_ACCOUNTS
  python tools/ghl/ghl.py social cuentas
  python tools/ghl/ghl.py social cuentas --format plain

  # Que hay en el Social Planner
  python tools/ghl/ghl.py social programados --dia 2026-12-03
  python tools/ghl/ghl.py social listar --desde 2026-12-01 --hasta 2026-12-31

  # Escrituras: sin --confirmar muestran el cuerpo y terminan con codigo 2
  python tools/ghl/ghl.py media subir clip.mp4
  python tools/ghl/ghl.py social publicar --archivo clip.mp4 --texto "Texto" --cuentas tiktok --tipo reel
  python tools/ghl/ghl.py social publicar --archivo clip.mp4 --texto "Texto" --cuentas youtube --tipo reel \\
      --titulo-yt "Titulo del Short" --estado scheduled --fecha 2026-12-05T18:30

CODIGOS DE SALIDA:
  0  todo bien
  1  error: la API fallo, el comando esta mal escrito o lo pedido no se hace
  2  escritura corrida sin --confirmar: no se mando nada
  3  falta configurar algo en esta maquina (/conectar)
  4  `social publicar` confirmado y rechazado por la API con un 4xx: no se creo nada
"""


class ParserDeGhl(argparse.ArgumentParser):
    """El parser de argparse, con los codigos de salida de este CLI.

    argparse sale con 2 cuando no entiende la linea de comandos, y aca el 2 ya
    significa "escritura sin --confirmar". Toda salida de error de argparse se
    reemite como 1; la salida 0 (--help) no se toca. Se subclasea porque
    add_subparsers usa type(self) para cada subparser.
    """

    def exit(self, status=0, message=None):
        super().exit(SALIDA_ERROR if status else SALIDA_OK, message)


def opciones_comunes():
    """Las opciones que valen antes o despues del subcomando (`ghl.py probar --format json`).

    El valor por omision es SUPPRESS y el real lo pone `defectos_de_formato`:
    sin eso, el default del subcomando pisa lo escrito antes del subcomando.
    """
    comunes = argparse.ArgumentParser(add_help=False)
    comunes.add_argument('--api-key', dest='api_key', default=argparse.SUPPRESS,
                         help='Usar esta clave (tambien: GHL_API_KEY en el entorno o en .env)')
    comunes.add_argument('--format', choices=FORMATOS, default=argparse.SUPPRESS,
                         help='Formato de la salida (default: table)')
    return comunes


def construir_parser():
    comunes = opciones_comunes()
    parser = ParserDeGhl(
        prog='ghl',
        description='GoHighLevel para el estudio: el Social Planner (cuentas, publicaciones, publicar) y el CDN.',
        epilog=EJEMPLOS,
        formatter_class=argparse.RawDescriptionHelpFormatter,
        parents=[comunes],
    )
    grupos = parser.add_subparsers(dest='grupo', metavar='<grupo>')

    probar = grupos.add_parser('probar', parents=[comunes], help='Si las claves estan y la API responde')
    probar.set_defaults(comando=cmd_probar)

    social = grupos.add_parser('social', parents=[comunes], help='Social Planner: cuentas, publicaciones y posteo')
    acciones_social = social.add_subparsers(dest='accion', metavar='<accion>')

    cuentas = acciones_social.add_parser('cuentas', parents=[comunes], help='Las cuentas conectadas y su id, para GHL_SOCIAL_ACCOUNTS')
    cuentas.set_defaults(comando=cmd_social_cuentas)

    programados = acciones_social.add_parser('programados', parents=[comunes], help='Publicado y programado en un dia, en la zona de trabajo')
    programados.add_argument('--dia', required=True, help='Dia AAAA-MM-DD')
    programados.set_defaults(comando=cmd_social_programados)

    listar = acciones_social.add_parser('listar', parents=[comunes], help='Publicaciones en un rango')
    listar.add_argument('--desde', required=True, help='Fecha AAAA-MM-DD o ISO')
    listar.add_argument('--hasta', required=True, help='Fecha AAAA-MM-DD o ISO')
    listar.add_argument('--tipo', default='all', choices=('all', 'post'), help='Filtro de tipo (default: all)')
    listar.add_argument('--limit', type=int, default=100, help='Maximo (default: 100)')
    listar.set_defaults(comando=cmd_social_listar)

    publicar = acciones_social.add_parser('publicar', parents=[comunes], help='ESCRITURA: crear una publicacion (pide --confirmar)')
    publicar.add_argument('--archivo', help='Archivo local; se sube al CDN y despues se publica')
    publicar.add_argument('--media-url', dest='media_url', help='URL de un medio ya subido')
    publicar.add_argument('--texto', required=True, help='El texto de la publicacion')
    publicar.add_argument('--cuentas', required=True, help='Nombres separados por coma, segun GHL_SOCIAL_ACCOUNTS')
    publicar.add_argument('--estado', choices=('draft', 'scheduled', 'published'), default='draft',
                          help='Default: draft, que no sale a ninguna red')
    publicar.add_argument('--fecha', help='Cuando publicar (AAAA-MM-DDTHH:MM en la zona de config.json, o ISO con zona). Solo con scheduled')
    publicar.add_argument('--tipo', choices=('post', 'reel'), default='post', help='Formato de la publicacion (default: post)')
    publicar.add_argument('--titulo-yt', dest='titulo_yt', help='Titulo para YouTube')
    publicar.add_argument('--confirmar', action='store_true', help='Mandarlo de verdad. Sin esto solo muestra el cuerpo')
    publicar.set_defaults(comando=cmd_social_publicar)

    media = grupos.add_parser('media', parents=[comunes], help='El CDN de GoHighLevel')
    acciones_media = media.add_subparsers(dest='accion', metavar='<accion>')
    subir = acciones_media.add_parser('subir', parents=[comunes], help='ESCRITURA: subir un archivo al CDN (pide --confirmar)')
    subir.add_argument('archivo', help='Ruta del archivo a subir')
    subir.add_argument('--confirmar', action='store_true', help='Mandarlo de verdad. Sin esto solo muestra el cuerpo')
    subir.set_defaults(comando=cmd_media_subir)

    return parser


def defectos_de_formato(args):
    """Repone el valor de las opciones comunes cuando no se escribieron (ver opciones_comunes)."""
    if not hasattr(args, 'format'):
        args.format = 'table'
    if not hasattr(args, 'api_key'):
        args.api_key = None
    return args


def main(argv=None):
    parser = construir_parser()
    args = defectos_de_formato(parser.parse_args(argv))

    if not getattr(args, 'comando', None):
        # Un grupo sin accion es alguien buscando que se puede hacer.
        parser.print_help()
        return SALIDA_ERROR

    try:
        return args.comando(args)
    except ConfigError as error:
        print(str(error), file=sys.stderr)
        return SALIDA_SIN_CONFIGURAR
    except ErrorDeUso as error:
        print(str(error), file=sys.stderr)
        return SALIDA_ERROR
    except GhlError as error:
        print(str(error), file=sys.stderr)
        return SALIDA_ERROR
    except KeyboardInterrupt:
        print('Cancelado.', file=sys.stderr)
        return SALIDA_ERROR


if __name__ == '__main__':
    sys.exit(main())
