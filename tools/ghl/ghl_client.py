#!/usr/bin/env python3
"""
Cliente HTTP de GoHighLevel. Todo lo que habla con la API pasa por aca.

Es la unica capa que hace red. Arriba, `ghl.py` arma la linea de comandos y
`ghl_negocio.py` calcula: esas dos se pueden probar sin credenciales porque el
HTTP esta encerrado aca. Solo trae lo que usa el estudio: las cuentas y las
publicaciones del Social Planner, la creacion de una publicacion y la subida
de un archivo al CDN.

Lo que este cliente garantiza:

  - Reintentos con espera creciente ante 429, 5xx y cortes de conexion, con
    tope de intentos. Un 4xx que no sea 429 no se reintenta nunca. La creacion
    de un post tampoco, salvo ante 429: repetir un POST que quizas se ejecuto
    crea una publicacion duplicada.
  - La diferencia entre "trajo todo" y "trajo parte": una lista cortada queda
    marcada en `ultimo_barrido` y avisada por stderr.
  - Ningun id de cuenta ni de usuario escrito en el codigo. Todos entran por
    parametro, y el id de la subcuenta no se imprime nunca.

Las dos funciones que ESCRIBEN en GoHighLevel lo dicen en la primera linea de
su docstring: `media_upload` y `social_post_create`. Quien las llama tiene que
haber confirmado con una persona antes: en el CLI, la bandera --confirmar.

Unica dependencia de terceros: requests.
"""

import mimetypes
import sys
import time
from pathlib import Path

try:
    import requests
except ImportError as _error:  # pragma: no cover - depende de la instalacion
    raise ImportError(
        'falta la dependencia requests. Se instala con las del estudio: uv sync, o pip install -e .'
    ) from _error


BASE = 'https://services.leadconnectorhq.com'

# El header Version de la API. El Social Planner y los medios van con este.
VERSION_POR_DEFECTO = '2021-07-28'

# Cloudflare corta los clientes sin un User-Agent con forma de navegador y
# contesta el error 1010. Por eso empieza con "Mozilla/5.0"; el resto dice que
# es esta herramienta.
USER_AGENT = 'Mozilla/5.0 (compatible; content-studio-ghl/0.1)'

# Cinco intentos y espera de 2**n segundos, con techo. El techo existe para que
# un Retry-After largo no deje el CLI colgado sin decir nada.
INTENTOS_MAXIMOS = 5
ESPERA_MAXIMA = 60

# Arriba de este tamano la subida se corta bastante seguido. Se avisa, no se bloquea.
AVISO_MB = 400

# Tipo de contenido por extension, fijo. mimetypes queda como respaldo porque
# su tabla depende del sistema y no siempre resuelve .webp ni .mov.
TIPOS_POR_EXTENSION = {
    '.png': 'image/png',
    '.jpg': 'image/jpeg',
    '.jpeg': 'image/jpeg',
    '.webp': 'image/webp',
    '.gif': 'image/gif',
    '.mp4': 'video/mp4',
    '.mov': 'video/quicktime',
}

ESTADOS_DE_POST = ('draft', 'published', 'scheduled')


def _ids_de_cuentas(crudo):
    """Los accountIds de un post, como conjunto de strings.

    GoHighLevel los viene devolviendo como lista de strings, pero eso no esta
    garantizado por ningun contrato: si alguna vez llegan como objetos
    ({'id': ...}), meterlos derecho en un set levanta
    TypeError: unhashable type: 'dict'. Esa excepcion no es GhlError, se
    escapa de los try de arriba y sale cruda DESPUES de que el post ya se creo,
    que es el peor momento posible para romper.

    Se acepta str, numero y dict con 'id' o '_id'. Lo que no se entienda se
    ignora en vez de hacer fallar todo: el cruce por cuentas es un refuerzo,
    no la unica senal.
    """
    if isinstance(crudo, (str, bytes)):
        crudo = [crudo]
    if not isinstance(crudo, (list, tuple, set, frozenset)):
        return set()

    ids = set()
    for valor in crudo:
        if isinstance(valor, dict):
            valor = valor.get('id') or valor.get('_id')
        if isinstance(valor, bytes):
            valor = valor.decode('utf-8', 'ignore')
        if isinstance(valor, str) and valor.strip():
            ids.add(valor.strip())
        elif isinstance(valor, int) and not isinstance(valor, bool):
            ids.add(str(valor))
    return ids

class GhlError(Exception):
    """Falla al hablar con GoHighLevel.

    Lleva el status HTTP cuando lo hubo y el cuerpo recortado de la respuesta.
    El status es lo que permite al que llama distinguir "no existe" (404) de
    "no pude preguntar" (todo lo demas), que es justamente la diferencia que se
    pierde al devolver {} ante cualquier excepcion.
    """

    def __init__(self, mensaje, status=None, cuerpo=None):
        super().__init__(mensaje)
        self.mensaje = mensaje
        self.status = status
        self.cuerpo = (cuerpo or '')[:300]

    def __str__(self):
        partes = [self.mensaje]
        if self.status is not None:
            partes.append(f'(HTTP {self.status})')
        if self.cuerpo:
            partes.append(f'respuesta: {self.cuerpo}')
        return ' '.join(partes)


def _avisar(texto):
    """Aviso por stderr: no ensucia el stdout que el CLI emite como JSON."""
    print(f'[ghl] {texto}', file=sys.stderr)


def tipo_de_contenido(ruta):
    """Content-Type de un archivo por su extension."""
    extension = Path(ruta).suffix.lower()
    if extension in TIPOS_POR_EXTENSION:
        return TIPOS_POR_EXTENSION[extension]
    return mimetypes.guess_type(str(ruta))[0] or 'application/octet-stream'


class GhlClient:
    """Las llamadas a GoHighLevel, crudas: trae lo que la API devuelve.

    No agrega ni cambia nombres de campo, salvo donde la respuesta viene
    anidada y hay que sacar la coleccion de adentro. Lo que sea interpretar
    esos datos vive en ghl_negocio, que se prueba sin credenciales.

    Despues de cada metodo que lista queda escrito `ultimo_barrido`:

        {'completo': bool, 'paginas': int, 'motivo': str}

    `completo` en False significa que la lista devuelta es parcial y se sabe
    por que.
    """

    def __init__(self, api_key, location_id):
        if not api_key or not location_id:
            raise GhlError('GhlClient necesita la clave y el id de la subcuenta (GHL_API_KEY y GHL_LOCATION_ID)')
        self.api_key = api_key
        self.location_id = location_id
        # Una sesion sola: reusa la conexion TLS.
        self.sesion = requests.Session()
        self.ultimo_barrido = {'completo': True, 'paginas': 0, 'motivo': ''}
        # Segundos minimos entre dos pedidos HTTP, reintentos incluidos. En 0 no
        # se espera nada.
        self.intervalo_minimo = 0.0
        self._ultimo_pedido = None

    def _respetar_ritmo(self):
        """Espera lo que falte para que entre dos pedidos pase intervalo_minimo.

        Usa el reloj monotono: el de pared puede saltar (un ajuste de hora) y
        hacer esperar de mas o de menos.
        """
        if self.intervalo_minimo and self._ultimo_pedido is not None:
            falta = self._ultimo_pedido + self.intervalo_minimo - time.monotonic()
            if falta > 0:
                time.sleep(falta)
        self._ultimo_pedido = time.monotonic()

    def _sin_id(self, texto):
        """El texto con el id de la subcuenta reemplazado por {locationId}.

        Las rutas del Social Planner llevan el GHL_LOCATION_ID adentro, y estos
        mensajes terminan en el panel y en la salida del CLI. Ningun id de
        cuenta se imprime, ni en un error ni en un aviso: se muestra el literal
        {locationId}, igual que el ensayo de `social publicar`.
        """
        texto = '' if texto is None else str(texto)
        if self.location_id and self.location_id in texto:
            return texto.replace(self.location_id, '{locationId}')
        return texto

    def _pedir(self, metodo, ruta, *, version=VERSION_POR_DEFECTO, params=None,
               cuerpo=None, archivos=None, timeout=(30, 120), reintentar=True):
        """Una llamada a la API. Devuelve el JSON ya parseado o levanta GhlError.

        Todas las llamadas del modulo pasan por aca. Eso es lo que hace que los
        headers, los reintentos y el tratamiento de errores sean uno solo y no
        catorce copias que fallan distinto.

        `cuerpo` viaja como JSON y `archivos` como multipart; los dos juntos no
        tienen sentido y se rechazan. Con multipart el Content-Type lo arma
        requests con su boundary, por eso no se setea a mano en ningun caso.

        `reintentar=False` es para las escrituras que NO son idempotentes.
        Ante un 5xx o un corte de conexion no se sabe si la API llego a
        ejecutar la operacion: repetir el POST puede crear el mismo objeto dos
        veces y devolver exito, que es exactamente el doble posteo que este
        modulo existe para evitar. En ese caso se falla de una, con un mensaje
        que pide ir a revisar a GoHighLevel ANTES de repetir. El 429 se sigue
        reintentando siempre, tambien con reintentar=False: es el limite de
        tasa, la peticion fue rechazada antes de ejecutarse y repetirla no
        duplica nada.
        """
        if cuerpo is not None and archivos is not None:
            raise GhlError('_pedir no manda cuerpo JSON y multipart en la misma llamada')

        url = BASE + ruta
        # Nunca la ruta cruda: lleva el id de la subcuenta adentro.
        visible = self._sin_id(ruta)
        cabeceras = {
            'Authorization': f'Bearer {self.api_key}',
            'Version': version,
            'Accept': 'application/json',
            'User-Agent': USER_AGENT,
        }

        for intento in range(1, INTENTOS_MAXIMOS + 1):
            # Un reintento con el archivo a medio leer sube un archivo cortado.
            self._rebobinar(archivos)
            self._respetar_ritmo()
            try:
                respuesta = self.sesion.request(
                    metodo, url,
                    headers=cabeceras, params=params, json=cuerpo,
                    files=archivos, timeout=timeout,
                )
            except (requests.exceptions.ConnectionError,
                    requests.exceptions.Timeout,
                    requests.exceptions.ChunkedEncodingError) as error:
                detalle = f'{type(error).__name__}: {str(error)[:200]}'
                if not reintentar:
                    raise GhlError(
                        f'{metodo} {visible}: se corto la conexion sin respuesta. Esta llamada '
                        f'no se repite sola: GoHighLevel puede haberla ejecutado igual y '
                        f'haber quedado creada a medias. Revisar en GoHighLevel si quedo '
                        f'creada ANTES de volver a intentar ({self._sin_id(detalle)})'
                    ) from error
                if intento >= INTENTOS_MAXIMOS:
                    raise GhlError(
                        f'{metodo} {visible}: no hubo respuesta en {intento} intentos '
                        f'({self._sin_id(detalle)})'
                    ) from error
                self._esperar(self._espera_exponencial(intento), visible, detalle, intento)
                continue

            if 200 <= respuesta.status_code < 300:
                return self._cuerpo_json(respuesta, metodo, visible)

            # 429 y 5xx son transitorios; cualquier otro 4xx no lo es. Insistir
            # ante un 401 o un 422 solo gasta tiempo y tapa el mensaje util.
            limite_de_tasa = respuesta.status_code == 429
            if limite_de_tasa or respuesta.status_code >= 500:
                if not reintentar and not limite_de_tasa:
                    raise GhlError(
                        f'{metodo} {visible}: GoHighLevel fallo del lado del servidor. Esta '
                        f'llamada no se repite sola: puede haber quedado creada a medias. '
                        f'Revisar en GoHighLevel ANTES de volver a intentar',
                        status=respuesta.status_code, cuerpo=self._sin_id(respuesta.text),
                    )
                if intento >= INTENTOS_MAXIMOS:
                    raise GhlError(
                        f'{metodo} {visible}: la API sigue fallando despues de {intento} intentos',
                        status=respuesta.status_code, cuerpo=self._sin_id(respuesta.text),
                    )
                espera = (self._espera_tras_429(respuesta, intento)
                          if limite_de_tasa
                          else self._espera_exponencial(intento))
                self._esperar(espera, visible, f'HTTP {respuesta.status_code}', intento)
                continue

            raise GhlError(
                f'{metodo} {visible}: la API rechazo la llamada',
                status=respuesta.status_code, cuerpo=self._sin_id(respuesta.text),
            )

        # Inalcanzable: el bucle sale por return o por raise.
        raise GhlError(f'{metodo} {visible}: se agotaron los intentos')

    def _esperar(self, segundos, ruta_visible, detalle, intento):
        """Avisa el reintento y espera. La ruta ya viene sin el id de cuenta."""
        _avisar(f'{ruta_visible}: {self._sin_id(detalle)}; '
                f'reintento {intento + 1}/{INTENTOS_MAXIMOS} en {segundos}s')
        time.sleep(segundos)

    def _espera_exponencial(self, intento):
        return min(2 ** intento, ESPERA_MAXIMA)

    def _espera_tras_429(self, respuesta, intento):
        """Lo que pide Retry-After si se entiende; si no, la espera de siempre.

        Retry-After puede venir en segundos o como fecha HTTP. Solo se lee la
        forma en segundos: convertir una fecha obliga a confiar en el reloj de
        esta maquina contra el del servidor, y equivocarse ahi es reintentar
        antes de tiempo contra un limite que ya nos esta frenando.
        """
        pedido = (respuesta.headers.get('Retry-After') or '').strip()
        if pedido.isdigit():
            return min(int(pedido), ESPERA_MAXIMA)
        return self._espera_exponencial(intento)

    def _rebobinar(self, archivos):
        """Deja los archivos abiertos en el byte cero antes de cada intento."""
        if not archivos:
            return
        for valor in archivos.values():
            flujo = valor[1] if isinstance(valor, (tuple, list)) and len(valor) > 1 else valor
            if not hasattr(flujo, 'seek'):
                continue
            try:
                flujo.seek(0)
            except (OSError, ValueError) as error:
                raise GhlError(
                    'no se pudo volver al inicio del archivo para reintentar la subida; '
                    'seguir desde aca mandaria un archivo cortado'
                ) from error

    def _cuerpo_json(self, respuesta, metodo, ruta_visible):
        """El JSON de una respuesta 2xx. La ruta ya viene sin el id de cuenta.

        Un cuerpo vacio es una respuesta valida en algunos endpoints de
        escritura, por eso devuelve {} en vez de fallar. Un cuerpo con texto
        que no es JSON si es una falla: significa que contesto otra cosa
        (tipicamente una pagina de Cloudflare) y tratarla como vacia haria
        pasar por exito algo que no lo es.
        """
        texto = (respuesta.text or '').strip()
        if not texto:
            return {}
        try:
            dato = respuesta.json()
        except ValueError as error:
            raise GhlError(
                f'{metodo} {ruta_visible}: la respuesta no es JSON',
                status=respuesta.status_code, cuerpo=self._sin_id(texto),
            ) from error
        return dato if isinstance(dato, dict) else {'datos': dato}

    def _marcar_barrido(self, completo, paginas, motivo=''):
        """Deja escrito si la ultima lista salio entera o cortada, y por que."""
        self.ultimo_barrido = {'completo': completo, 'paginas': paginas, 'motivo': motivo}
        if not completo and motivo:
            _avisar(f'salida parcial: {motivo}')

    # -- lecturas -----------------------------------------------------------

    def social_accounts(self):
        """Las cuentas sociales conectadas al Social Planner.

        El dato que importa es isExpired: es como se sabe que vencio el token
        de una red y por eso las publicaciones dejan de salir. Sirve ademas
        para comprobar que el id de cuenta que viene por variable de entorno
        todavia existe, antes de crear un post contra el.
        """
        datos = self._pedir('GET', f'/social-media-posting/{self.location_id}/accounts')
        return (datos.get('results') or {}).get('accounts') or []

    def social_posts_list(self, desde=None, hasta=None, tipo='all', limite='100', salto='0'):
        """Publicaciones del Social Planner. Es lectura, aunque sea un POST.

        `limite` y `salto` van como STRING: con numeros la API contesta 422.
        Aqui `tipo` es un FILTRO ('post' o 'all'), mientras que en la creacion
        de un post el mismo nombre de campo significa el formato ('post' o
        'reel'). Mismo nombre, dos significados.

        `desde` y `hasta` son fromDate y toDate en ISO UTC con milisegundos
        ('AAAA-MM-DDT00:00:00.000Z'). Conviene pedir una ventana mas ancha que
        el dia que interesa y hacer el filtro fino en la zona de trabajo: GHL
        devuelve UTC, y un post de las 21:00 a tres horas de UTC es del dia
        siguiente en UTC, asi que pedir justo el dia se come las publicaciones
        de la noche. Esa cuenta la hace ghl_negocio.

        La respuesta cuelga de results.posts, no de posts.
        """
        cuerpo = {'limit': str(limite), 'skip': str(salto), 'type': tipo}
        if desde:
            cuerpo['fromDate'] = desde
        if hasta:
            cuerpo['toDate'] = hasta

        datos = self._pedir('POST',
                            f'/social-media-posting/{self.location_id}/posts/list',
                            cuerpo=cuerpo)
        posts = (datos.get('results') or {}).get('posts') or datos.get('posts') or []

        completo = len(posts) < int(limite)
        motivo = '' if completo else (
            f'posts/list devolvio {len(posts)} publicaciones, el tope pedido: '
            f'puede haber mas y este endpoint no se pagina'
        )
        self._marcar_barrido(completo, 1, motivo)
        return posts

    def media_upload(self, ruta, content_type=None):
        """ESCRIBE EN GOHIGHLEVEL: sube un archivo al CDN de la cuenta.

        Subir un archivo ya es una accion visible fuera de esta maquina: quien
        llama tiene que haber confirmado con una persona antes de llegar aca.
        Este metodo no pregunta.

        Devuelve la URL publica, que es lo unico que despues entra en el campo
        media de un post.

        NO se manda locationId, ni en la query ni en el multipart. Con
        locationId la API guarda solo una referencia; sin locationId sube el
        archivo de verdad. Es la diferencia entre una URL que sirve y una que
        no, y esta verificada en dos implementaciones.

        Se acepta 200 y 201: hay dos variantes y la tolerante es la que ya venia
        funcionando en produccion.
        """
        archivo = Path(ruta)
        if not archivo.is_file():
            raise GhlError(f'no existe el archivo a subir: {archivo}')

        tipo = content_type or tipo_de_contenido(archivo)
        tamano_mb = archivo.stat().st_size / (1024 * 1024)
        if tamano_mb > AVISO_MB:
            _avisar(f'{archivo.name} pesa {tamano_mb:.0f} MB; arriba de {AVISO_MB} MB '
                    f'la subida se corta seguido')

        # El timeout de lectura es largo a proposito: un archivo grande tarda.
        # Sin techo, en cambio, un cuelgue queda colgado para siempre.
        with archivo.open('rb') as flujo:
            datos = self._pedir(
                'POST', '/medias/upload-file',
                archivos={'file': (archivo.name, flujo, tipo)},
                timeout=(30, 1800),
            )

        url = datos.get('url') or datos.get('fileUrl') or ''
        subidos = datos.get('uploadedFiles')
        if not url and isinstance(subidos, dict):
            url = subidos.get('url') or ''
        if not url:
            raise GhlError('la subida contesto bien pero sin URL en la respuesta',
                           cuerpo=self._sin_id(str(datos)))
        return url

    def social_post_create(self, cuentas, texto, media=None, estado='draft',
                           fecha=None, tipo='post', detalles=None):
        """ESCRIBE EN GOHIGHLEVEL: crea una publicacion en el Social Planner.

        Quien llama tiene que haber confirmado con una persona antes de llegar
        aca, incluso en estado borrador: un borrador ya es un objeto creado en
        un sistema externo. Este metodo no pregunta.

        El estado por omision es 'draft': el valor seguro es el que no publica.

        `cuentas` son los accountIds, que llegan por parametro porque ningun id
        de cuenta puede estar escrito en el codigo. Una lista vacia es un error
        y no un caer a alguna red por defecto.

        `media` viaja siempre, con objetos o vacia: si falta el campo, la API
        contesta 422. `tipo` aca es el formato del post ('post' o 'reel'), no el
        filtro de posts/list.

        `detalles` se suma tal cual al cuerpo. Ahi van userId y los bloques por
        plataforma (instagramPostDetails, youtubePostDetails, tiktokPostDetails),
        que los arma quien conoce la publicacion.

        Esta llamada no se reintenta sola ante un 5xx ni ante un corte: no es
        idempotente y el reintento crearia una segunda publicacion. Ahi falla
        con un mensaje que pide revisar en GoHighLevel antes de repetir. El 429
        si se reintenta: ese rechazo ocurre antes de ejecutar nada.

        Lo importante: no se confia en el OK de la API. GoHighLevel dejo de
        mandar el id del post creado y contesta 201 sin nada util. Sin rescate,
        el post queda sin id, parece fallado y se republica: el 10/09/2026 una
        publicacion salio dos veces. Si el id no vuelve, se busca por listado; y
        si tampoco aparece ahi, esto falla con un mensaje que pide revisar el
        Social Planner ANTES de reintentar, porque el post puede haber salido
        igual.
        """
        lista_cuentas = [c for c in (cuentas or []) if c]
        if not lista_cuentas:
            raise GhlError('social_post_create sin cuentas: los accountIds son obligatorios '
                           'y no hay una red por defecto')
        if estado not in ESTADOS_DE_POST:
            raise GhlError(f'estado invalido: {estado}. Son {", ".join(ESTADOS_DE_POST)}')
        if estado == 'scheduled' and not fecha:
            raise GhlError('un post programado necesita fecha en ISO UTC con milisegundos '
                           '(ejemplo 2026-06-11T12:00:00.000Z)')
        if fecha and estado != 'scheduled':
            raise GhlError(f'se paso una fecha con estado "{estado}": la API solo programa '
                           f'con estado "scheduled" y aca la fecha se ignoraria en silencio')

        cuerpo = {
            'accountIds': lista_cuentas,
            'summary': texto,
            'media': list(media or []),
            'status': estado,
            'type': tipo,
        }
        if estado == 'scheduled':
            cuerpo['scheduleDate'] = fecha
        if detalles:
            cuerpo.update(detalles)

        # reintentar=False: crear un post NO es idempotente. Si la API contesta
        # 500 o se corta la conexion, GoHighLevel puede haberlo creado igual, y
        # repetir el POST deja dos publicaciones y un exito reportado. Se falla
        # de una y el mensaje pide ir a revisar antes de repetir.
        datos = self._pedir('POST',
                            f'/social-media-posting/{self.location_id}/posts',
                            cuerpo=cuerpo, reintentar=False)

        identificador = self._id_de_post(datos)
        rescatado = False
        if not identificador:
            plataformas = self._plataformas_de_cuentas(lista_cuentas)
            identificador, falla = self._rescatar_id_de_post(
                lista_cuentas, texto, plataformas)
            rescatado = bool(identificador)
            if not identificador:
                raise GhlError(
                    self._sin_id(
                        'GoHighLevel contesto bien pero no se pudo confirmar la publicacion. '
                        'Revisarla en el Social Planner ANTES de reintentar: puede haber '
                        'salido igual'
                        + (f'. Al buscarla por listado: {falla}' if falla else '')
                    ),
                    cuerpo=self._sin_id(str(datos)),
                )

        return {'id': identificador, 'rescatado': rescatado, 'respuesta': datos}

    def _id_de_post(self, datos):
        """El id de un post recien creado, probando las cuatro formas conocidas."""
        resultados = datos.get('results') or {}
        post = resultados.get('post') or {}
        if post.get('_id'):
            return post['_id']
        lista = resultados.get('posts') or []
        if lista and isinstance(lista[0], dict) and lista[0].get('_id'):
            return lista[0]['_id']
        return datos.get('id') or datos.get('_id') or ''

    def _plataformas_de_cuentas(self, cuentas):
        """Las plataformas de esas cuentas sociales, como conjunto en minusculas.

        Es lo que permite reconocer la publicacion recien creada: el listado del
        Social Planner devuelve una fila por plataforma, asi que una sola
        creacion en tres redes aparece como tres filas con el mismo texto.

        Es una lectura aparte y nunca levanta. Si falla, se devuelve vacio y el
        rescate se arregla con los accountIds; lo que no puede pasar es que
        esta consulta tape el hecho de que el post se creo.
        """
        buscadas = {str(c) for c in (cuentas or []) if c}
        if not buscadas:
            return set()
        try:
            conectadas = self.social_accounts()
        except Exception:  # noqa: BLE001 - el rescate no puede fallar por esto
            return set()

        plataformas = set()
        for cuenta in conectadas or []:
            if not isinstance(cuenta, dict):
                continue
            if str(cuenta.get('id') or cuenta.get('_id') or '') not in buscadas:
                continue
            plataforma = str(cuenta.get('platform') or '').strip().lower()
            if plataforma:
                plataformas.add(plataforma)
        return plataformas

    def _rescatar_id_de_post(self, cuentas, texto, plataformas=None):
        """Busca en el listado la publicacion recien creada. Devuelve (id, falla).

        Nunca levanta. Cualquier falla vuelve como motivo, incluso una que no
        sea GhlError: esto corre DESPUES de que el post ya se creo, y una
        excepcion cruda aca taparia lo unico importante, que es que la
        publicacion existe y hay que ir a mirarla.
        """
        try:
            return self._buscar_id_de_post(cuentas, texto, plataformas)
        except Exception as error:  # noqa: BLE001 - ver el docstring
            return '', (f'fallo la busqueda por listado '
                        f'({type(error).__name__}: {self._sin_id(str(error))[:200]})')

    def _buscar_id_de_post(self, cuentas, texto, plataformas):
        """El cuerpo del rescate. Devuelve (id, falla); lo envuelve el metodo de arriba.

        El limite tiene que ser 100: con 20 la publicacion nueva no aparece,
        porque el listado trae primero lo que esta programado. Esto es lo unico
        que separa "no se pudo confirmar" de un doble posteo.

        El cruce arranca por los primeros 60 caracteres del texto y se afina con
        la plataforma: sin ese filtro una misma creacion
        aparece como varias filas, una por red, y se puede devolver el id de la
        fila equivocada. Los accountIds son refuerzo cuando el listado los trae.

        Si ninguna de las dos senales sirve para discriminar, se devuelve el
        motivo en vez de elegir: un id de la fila equivocada es peor que no
        tener id, porque se guarda como si fuera el bueno.
        """
        cabeza = (texto or '').strip()[:60]
        if not cabeza:
            return '', 'la publicacion no tiene texto con el que reconocerla en el listado'

        try:
            datos = self._pedir('POST',
                                f'/social-media-posting/{self.location_id}/posts/list',
                                cuerpo={'limit': '100', 'skip': '0'})
        except GhlError as error:
            return '', self._sin_id(str(error))

        publicados = (datos.get('results') or {}).get('posts') or datos.get('posts') or []
        esperadas = {str(c) for c in (cuentas or []) if c}
        redes = {str(p).strip().lower() for p in (plataformas or []) if str(p).strip()}

        candidatos = []
        a_ciegas = 0
        for post in publicados:
            if not isinstance(post, dict) or post.get('deleted'):
                continue
            if not (post.get('summary') or '').strip().startswith(cabeza):
                continue

            plataforma = str(post.get('platform') or '').strip().lower()
            suyas = _ids_de_cuentas(post.get('accountIds'))

            por_plataforma = bool(redes and plataforma)
            por_cuentas = bool(esperadas and suyas)
            if por_plataforma and plataforma not in redes:
                continue
            if por_cuentas and not (suyas & esperadas):
                continue
            if not por_plataforma and not por_cuentas:
                a_ciegas += 1
            candidatos.append(post)

        if not candidatos:
            return '', 'no aparece ninguna publicacion con ese texto en las ultimas 100'
        if a_ciegas:
            return '', ('hay publicaciones con ese texto en el listado, pero no traen ni la '
                        'plataforma ni accountIds que se puedan cruzar con la creacion: '
                        'elegir una seria adivinar')

        mas_nuevo = sorted(candidatos, key=lambda p: str(p.get('createdAt')))[-1]
        identificador = mas_nuevo.get('_id') or ''
        if not identificador:
            return '', 'la publicacion aparece en el listado pero la fila vino sin _id'
        return identificador, ''
