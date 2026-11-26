/**
 * publicacion.js — Funciones puras para publicar un video del canal propio.
 *
 * Lee el borrador `publicacion.md` que deja la capacidad publicar-yt-video, lo
 * valida contra los límites de YouTube y contra los links del generador local
 * de UTM (tools/utm/utm.py, que deja `enlaces.json`), y arma el snippet que va
 * en videos.update. No hace ninguna llamada ni lee archivos: lo usan
 * aplicar-publicacion.js y fetch-transcript.js, y lo prueba publicacion.test.js.
 *
 * Lo que es de la persona (sus dominios, sus destinos, utm_source y utm_medium,
 * el idioma del canal) llega en `opciones`, que arma opcionesDeConfig() desde
 * config.json.
 *
 * Los límites salen de la referencia de la Data API (recurso `videos`):
 *   - title: 100 caracteres, sin < ni >;
 *   - description: 5000 bytes, sin < ni >;
 *   - tags: 500 caracteres en total; una etiqueta con espacio cuenta dos
 *     comillas más y las comas entre etiquetas también cuentan.
 * Los capítulos siguen las reglas de YouTube: el primero en 0:00, 3 como
 * mínimo, en orden y de 10 segundos o más cada uno.
 */

const LIMITES = {
  tituloCaracteres: 100,
  descripcionBytes: 5000,
  etiquetasCaracteres: 500,
  comentarioCaracteres: 10000,
  capitulosMinimo: 3,
  capituloMinimoSeg: 10,
};

const UTM_CAMPOS = ['utm_source', 'utm_medium', 'utm_campaign', 'utm_content'];

/** Lo que se usa si config.json no dice nada. Sin destinos, ningún link es obligatorio. */
const OPCIONES_POR_DEFECTO = Object.freeze({
  requeridos: [],
  utmFijos: { utm_source: 'youtube', utm_medium: 'video' },
  dominios: [],
  idioma: 'es',
});

const FORMATO_VIDEO_ID = /^[A-Za-z0-9_-]{11}$/;
const PENDIENTE_RE = /\[PENDIENTE[^\]\n]*\]?/g;
const URL_RE = /https?:\/\/[^\s<>"]+/g;
const CAPITULO_RE = /^(\d{1,2}(?::\d{2}){1,2})\s+(.+)$/;

// ─── Opciones ─────────────────────────────────────────────────────────────────

function hostSinWww(valor) {
  const texto = String(valor || '').trim().toLowerCase();
  let host = texto;
  try {
    if (texto.includes('://')) host = new URL(texto).hostname;
    else host = texto.split('/')[0].split(':')[0];
  } catch {
    return '';
  }
  return host.replace(/^www\./, '');
}

/**
 * Las opciones desde config.json: los destinos de `utm.destinations` son los
 * links obligatorios; los dominios propios son `utm.own_domains` más los de los
 * destinos; el idioma es `language`.
 */
function opcionesDeConfig(config) {
  const utm = (config && config.utm) || {};
  const destinos = Array.isArray(utm.destinations) ? utm.destinations.filter((d) => d && typeof d === 'object') : [];
  const dominios = [];
  for (const valor of [...(utm.own_domains || []), ...destinos.map((d) => d.url)]) {
    const host = hostSinWww(valor);
    if (host && !dominios.includes(host)) dominios.push(host);
  }
  return {
    requeridos: destinos.map((d) => String(d.key || '')).filter(Boolean),
    utmFijos: { utm_source: String(utm.source || 'youtube'), utm_medium: String(utm.medium || 'video') },
    dominios,
    idioma: String((config && config.language) || 'es'),
  };
}

function conDefectos(opciones) {
  return { ...OPCIONES_POR_DEFECTO, ...(opciones || {}) };
}

// ─── Video ────────────────────────────────────────────────────────────────────

/** El id de 11 caracteres, de un id suelto o de cualquier URL de YouTube. */
function parseVideoId(entrada) {
  const s = String(entrada || '').trim();
  if (FORMATO_VIDEO_ID.test(s)) return s;
  let u;
  try {
    u = new URL(s);
  } catch {
    return null;
  }
  const host = u.hostname.replace(/^www\.|^m\./, '');
  if (host === 'youtu.be') {
    const id = u.pathname.slice(1, 12);
    return FORMATO_VIDEO_ID.test(id) ? id : null;
  }
  if (host === 'youtube.com' || host.endsWith('.youtube.com')) {
    const v = u.searchParams.get('v');
    if (v && FORMATO_VIDEO_ID.test(v)) return v;
    // /video/ es el link de edición de Studio (studio.youtube.com/video/<id>/edit).
    const m = /\/(shorts|embed|live|video)\/([A-Za-z0-9_-]{11})(?:[/?#]|$)/.exec(u.pathname);
    if (m) return m[2];
  }
  return null;
}

/** Segundos de una duración ISO 8601 de YouTube (PT13M31S, P1DT2H, P0D). */
function parseDuracionISO(iso) {
  const m = /^P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?$/.exec(String(iso || ''));
  if (!m) return null;
  const [, d = 0, h = 0, min = 0, s = 0] = m;
  return Number(d) * 86400 + Number(h) * 3600 + Number(min) * 60 + Number(s);
}

// ─── Borrador ─────────────────────────────────────────────────────────────────

/** Minúsculas y sin tildes, para comparar nombres de sección. */
function clave(texto) {
  return String(texto).normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase().trim();
}

/** Saca las líneas en blanco de los bordes y conserva las de adentro. */
function recortarLineas(lineas) {
  let inicio = 0;
  let fin = lineas.length;
  while (inicio < fin && !lineas[inicio].trim()) inicio++;
  while (fin > inicio && !lineas[fin - 1].trim()) fin--;
  return lineas.slice(inicio, fin).map((l) => l.replace(/\s+$/, '')).join('\n');
}

/**
 * Parte el markdown en secciones `## Nombre`. Devuelve el encabezado (lo que
 * está antes de la primera sección), las secciones por clave normalizada y
 * los nombres repetidos. Las líneas `## ` dentro de un bloque ``` no cortan.
 */
function parseSecciones(md) {
  const lineas = String(md || '').replace(/\r\n?/g, '\n').split('\n');
  const encabezado = [];
  const secciones = {};
  const nombres = {};
  const repetidas = [];
  let actual = null;
  let enBloque = false;
  for (const linea of lineas) {
    if (/^\s*```/.test(linea)) enBloque = !enBloque;
    const m = !enBloque && /^##\s+(.+?)\s*$/.exec(linea);
    if (m) {
      const k = clave(m[1]);
      if (k in secciones) repetidas.push(m[1]);
      actual = k;
      nombres[k] = m[1];
      secciones[k] = [];
      continue;
    }
    if (actual === null) encabezado.push(linea);
    else secciones[actual].push(linea);
  }
  const salida = {};
  for (const [k, ls] of Object.entries(secciones)) salida[k] = recortarLineas(ls);
  return { encabezado: recortarLineas(encabezado), secciones: salida, nombres, repetidas };
}

/** Las etiquetas de la sección: separadas por coma o una por línea. */
function parseEtiquetas(texto) {
  if (!texto) return null;
  const tags = texto
    .split(/[,\n]/)
    .map((t) => t.trim())
    .filter(Boolean);
  return tags.length ? tags : null;
}

/**
 * Lee el borrador. Las secciones que van a YouTube son Descripción, Comentario
 * fijado y, opcionales, Título, Etiquetas y Miniatura. Sin Título se conserva
 * el que tenga el video. Las demás (la lista, la pantalla final, las tarjetas)
 * son instrucciones para Studio y la herramienta no las mira.
 */
function leerBorrador(md) {
  const { encabezado, secciones, repetidas } = parseSecciones(md);
  const tiene = (k) => Object.prototype.hasOwnProperty.call(secciones, k);
  const miniatura = tiene('miniatura')
    ? secciones.miniatura.split('\n').map((l) => l.trim()).find(Boolean) || null
    : null;
  return {
    encabezado,
    repetidas,
    titulo: tiene('titulo') ? secciones.titulo : null,
    descripcion: tiene('descripcion') ? secciones.descripcion : null,
    etiquetas: tiene('etiquetas') ? parseEtiquetas(secciones.etiquetas) : null,
    comentario: tiene('comentario fijado') ? secciones['comentario fijado'] : null,
    miniatura,
  };
}

// ─── Límites ──────────────────────────────────────────────────────────────────

/** Cómo cuenta YouTube el largo de las etiquetas. */
function largoEtiquetas(tags) {
  if (!tags || !tags.length) return 0;
  const propias = tags.reduce((n, t) => n + [...t].length + (/\s/.test(t) ? 2 : 0), 0);
  return propias + (tags.length - 1);
}

function pendientes(texto) {
  return String(texto || '').match(PENDIENTE_RE) || [];
}

function caracteresProhibidos(texto) {
  return /[<>]/.test(String(texto || ''));
}

// ─── Capítulos ────────────────────────────────────────────────────────────────

function segundosDe(tiempo) {
  return tiempo.split(':').reduce((total, parte) => total * 60 + Number(parte), 0);
}

/** 754 → "12:34"; con horas, 3754 → "1:02:34". El formato de las descripciones: "00:00". */
function formatoTiempo(segundos, conHoras = false) {
  const s = Math.floor(segundos);
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  const resto = String(s % 60).padStart(2, '0');
  if (conHoras || h > 0) return `${h}:${String(m).padStart(2, '0')}:${resto}`;
  return `${String(m).padStart(2, '0')}:${resto}`;
}

/**
 * Las líneas de capítulo, como las lee YouTube: toda línea que arranca con un
 * tiempo. `encabezado` dice si está la línea "Capítulos" antes de los tiempos.
 */
function parseCapitulos(descripcion) {
  const lineas = String(descripcion || '').split('\n');
  const capitulos = [];
  lineas.forEach((linea, i) => {
    const m = CAPITULO_RE.exec(linea.trim());
    if (m) capitulos.push({ linea: i + 1, tiempo: m[1], segundos: segundosDe(m[1]), titulo: m[2].trim() });
  });
  const encabezado = lineas.some((l) => /^cap[ií]tulos:?$/i.test(l.trim()));
  return { encabezado, capitulos };
}

function validarCapitulos(descripcion, { duracionSeg } = {}) {
  const errores = [];
  const avisos = [];
  const { encabezado, capitulos } = parseCapitulos(descripcion);

  if (!capitulos.length) {
    errores.push('No hay capítulos: ninguna línea de la descripción arranca con un tiempo.');
    return { capitulos, errores, avisos };
  }
  if (capitulos[0].segundos !== 0) {
    errores.push(`El primer capítulo tiene que estar en 00:00 y está en ${capitulos[0].tiempo}.`);
  }
  if (capitulos.length < LIMITES.capitulosMinimo) {
    errores.push(`Hay ${capitulos.length} capítulos; YouTube pide ${LIMITES.capitulosMinimo} como mínimo.`);
  }
  for (let i = 1; i < capitulos.length; i++) {
    const antes = capitulos[i - 1];
    const ahora = capitulos[i];
    if (ahora.segundos <= antes.segundos) {
      errores.push(`Capítulos fuera de orden: ${antes.tiempo} y después ${ahora.tiempo}.`);
    } else if (ahora.segundos - antes.segundos < LIMITES.capituloMinimoSeg) {
      errores.push(
        `El capítulo de ${antes.tiempo} dura ${ahora.segundos - antes.segundos} s; ` +
          `cada uno tiene que durar ${LIMITES.capituloMinimoSeg} s o más.`
      );
    }
  }
  if (duracionSeg) {
    const ultimo = capitulos[capitulos.length - 1];
    if (ultimo.segundos >= duracionSeg) {
      errores.push(`El capítulo ${ultimo.tiempo} empieza después del final del video (${formatoTiempo(duracionSeg)}).`);
    } else if (duracionSeg - ultimo.segundos < LIMITES.capituloMinimoSeg) {
      errores.push(`El último capítulo (${ultimo.tiempo}) dura menos de ${LIMITES.capituloMinimoSeg} s.`);
    }
  } else {
    avisos.push('Sin la duración del video no se pudo revisar que el último capítulo entre.');
  }

  if (!encabezado) avisos.push('Falta la línea "Capítulos" antes de los tiempos.');
  const conHoras = capitulos.some((c) => c.segundos >= 3600) || (duracionSeg || 0) >= 3600;
  const malFormados = capitulos.filter((c) => c.tiempo !== formatoTiempo(c.segundos, conHoras));
  if (malFormados.length) {
    avisos.push(
      `Tiempos fuera del formato (${conHoras ? 'H:MM:SS' : 'MM:SS, con cero adelante'}): ` +
        malFormados.map((c) => c.tiempo).join(', ') + '.'
    );
  }
  return { capitulos, errores, avisos };
}

// ─── Links ────────────────────────────────────────────────────────────────────

function urlsDe(texto) {
  return (String(texto || '').match(URL_RE) || []).map((u) => u.replace(/[.,;:)\]]+$/, ''));
}

/** Un link propio es uno de un dominio propio, o cualquiera que traiga UTM. */
function esLinkPropio(url, dominios = []) {
  try {
    const u = new URL(url);
    const host = u.hostname.toLowerCase().replace(/^www\./, '');
    if (dominios.some((d) => host === d || host.endsWith(`.${d}`))) return true;
    return UTM_CAMPOS.some((c) => u.searchParams.has(c));
  } catch {
    return false;
  }
}

/** Los errores de UTM de un link: los 4 campos, con la campaign igual al videoId. */
function erroresUtm(url, videoId, utmFijos = OPCIONES_POR_DEFECTO.utmFijos) {
  let u;
  try {
    u = new URL(url);
  } catch {
    return ['no es una URL válida'];
  }
  const errores = [];
  for (const [campo, valor] of Object.entries(utmFijos)) {
    const actual = u.searchParams.get(campo);
    if (actual !== valor) errores.push(`${campo} tiene que ser "${valor}" y es "${actual ?? '(falta)'}"`);
  }
  const campaign = u.searchParams.get('utm_campaign');
  if (campaign !== videoId) {
    errores.push(`utm_campaign tiene que ser el videoId "${videoId}" y es "${campaign ?? '(falta)'}"`);
  }
  if (!u.searchParams.get('utm_content')) errores.push('falta utm_content (la clave del destino)');
  return errores;
}

/**
 * Valida lo que dejó `python tools/utm/utm.py video <videoId> --salida enlaces.json`.
 * Devuelve los links ordenados por posición.
 */
function validarEnlaces(respuesta, videoId, opciones) {
  const { requeridos, utmFijos } = conDefectos(opciones);
  const errores = [];
  if (!respuesta || typeof respuesta !== 'object') {
    return { links: [], errores: ['enlaces.json no es un objeto JSON.'] };
  }
  const idGenerado = respuesta.video && respuesta.video.video_id;
  if (idGenerado !== videoId) {
    errores.push(`enlaces.json es del video "${idGenerado ?? '(sin video)'}", no de "${videoId}".`);
  }
  const links = Array.isArray(respuesta.links)
    ? [...respuesta.links].sort((a, b) => (a.position ?? 0) - (b.position ?? 0))
    : [];
  if (!links.length) errores.push('enlaces.json no trae ningún link.');
  for (const link of links) {
    const nombre = link.destination || '(sin destino)';
    for (const e of erroresUtm(link.url, videoId, utmFijos)) errores.push(`Link de ${nombre}: ${e}.`);
    try {
      const content = new URL(link.url).searchParams.get('utm_content');
      if (content && content !== link.destination) {
        errores.push(`Link de ${nombre}: utm_content es "${content}" y tendría que ser la clave del destino.`);
      }
    } catch {
      // erroresUtm ya lo marcó.
    }
    if (!String(link.call_to_action || '').trim()) {
      errores.push(`El destino ${nombre} no tiene llamado: se carga en config.json, en utm.destinations.`);
    }
  }
  const destinos = new Set(links.map((l) => l.destination));
  for (const r of requeridos) {
    if (!destinos.has(r)) {
      errores.push(`Falta el destino "${r}" en enlaces.json: se vuelve a generar con python tools/utm/utm.py video.`);
    }
  }
  return { links, errores };
}

/** Las líneas de links de la descripción: el llamado y la URL en la misma línea. */
function bloqueLinks(links) {
  return [...links]
    .sort((a, b) => (a.position ?? 0) - (b.position ?? 0))
    .map((l) => `${String(l.call_to_action || '').trim()} ${l.url}`.trim())
    .join('\n\n');
}

/**
 * Valida los links propios de un texto (la descripción o el comentario). Cada
 * uno tiene que traer los 4 UTM y ser exactamente uno de enlaces.json: ningún
 * link se escribe a mano. `enlaces` es la lista de enlaces.json, o null si no
 * hay archivo.
 */
function validarLinks(texto, { videoId, enlaces, opciones, donde = 'el texto' }) {
  const { requeridos, utmFijos, dominios } = conDefectos(opciones);
  const errores = [];
  const propios = urlsDe(texto).filter((u) => esLinkPropio(u, dominios));
  const generados = enlaces ? new Set(enlaces.map((l) => l.url)) : null;
  const destinos = new Set();

  if (!enlaces && (requeridos.length || propios.length)) {
    errores.push(`Sin enlaces.json, los links en ${donde} no se pueden verificar (python tools/utm/utm.py video).`);
  }
  for (const url of propios) {
    for (const e of erroresUtm(url, videoId, utmFijos)) errores.push(`Link en ${donde} (${url}): ${e}.`);
    if (generados && !generados.has(url)) {
      errores.push(`Link en ${donde} que no salió del generador (enlaces.json): ${url}`);
    }
    try {
      const content = new URL(url).searchParams.get('utm_content');
      if (content) destinos.add(content);
    } catch {
      // erroresUtm ya lo marcó.
    }
  }
  for (const r of requeridos) {
    if (!destinos.has(r)) errores.push(`Falta el link de "${r}" en ${donde}.`);
  }
  return { links: propios, errores };
}

// ─── Validación por parte ─────────────────────────────────────────────────────

function erroresDeTexto(texto, nombre) {
  const errores = [];
  const pend = pendientes(texto);
  if (pend.length) errores.push(`${nombre} tiene ${pend.length} [PENDIENTE]: ${pend.join(' · ')}`);
  if (caracteresProhibidos(texto)) errores.push(`${nombre} tiene < o >, que YouTube no acepta.`);
  return errores;
}

/**
 * Valida el borrador por parte. Cada parte se aplica por separado, así que
 * cada una tiene sus propios errores (bloquean) y avisos (no bloquean).
 * `enlaces` es la lista de enlaces.json o null.
 */
function validarBorrador(borrador, { videoId, enlaces = null, duracionSeg = null, opciones } = {}) {
  const metadatos = { errores: [], avisos: [] };
  const comentario = { errores: [], avisos: [] };
  const miniatura = { errores: [], avisos: [] };

  if (borrador.repetidas && borrador.repetidas.length) {
    metadatos.errores.push(`Secciones repetidas: ${borrador.repetidas.join(', ')}.`);
  }

  // Título (opcional: sin la sección se conserva el que tenga el video)
  const titulo = borrador.titulo;
  if (!titulo) {
    metadatos.avisos.push('Sin "## Título": se conserva el título que tenga el video al aplicar.');
  } else {
    if (titulo.includes('\n')) metadatos.errores.push('El título ocupa más de una línea.');
    const largo = [...titulo].length;
    if (largo > LIMITES.tituloCaracteres) {
      metadatos.errores.push(`El título tiene ${largo} caracteres; el máximo es ${LIMITES.tituloCaracteres}.`);
    }
    metadatos.errores.push(...erroresDeTexto(titulo, 'El título'));
  }

  // Descripción
  const descripcion = borrador.descripcion;
  if (!descripcion) {
    metadatos.errores.push('Falta la sección "## Descripción" o está vacía.');
  } else {
    const bytes = Buffer.byteLength(descripcion, 'utf8');
    if (bytes > LIMITES.descripcionBytes) {
      metadatos.errores.push(`La descripción pesa ${bytes} bytes; el máximo es ${LIMITES.descripcionBytes}.`);
    }
    metadatos.errores.push(...erroresDeTexto(descripcion, 'La descripción'));
    const caps = validarCapitulos(descripcion, { duracionSeg });
    metadatos.errores.push(...caps.errores);
    metadatos.avisos.push(...caps.avisos);
    metadatos.errores.push(...validarLinks(descripcion, { videoId, enlaces, opciones, donde: 'la descripción' }).errores);
  }

  // Etiquetas (opcionales: sin la sección se conservan las que tiene el video)
  if (borrador.etiquetas) {
    const largo = largoEtiquetas(borrador.etiquetas);
    if (largo > LIMITES.etiquetasCaracteres) {
      metadatos.errores.push(`Las etiquetas suman ${largo} caracteres; el máximo es ${LIMITES.etiquetasCaracteres}.`);
    }
    metadatos.errores.push(...erroresDeTexto(borrador.etiquetas.join(', '), 'Las etiquetas'));
  }

  // Comentario fijado
  if (!borrador.comentario) {
    comentario.errores.push('Falta la sección "## Comentario fijado" o está vacía.');
  } else {
    const largo = [...borrador.comentario].length;
    if (largo > LIMITES.comentarioCaracteres) {
      comentario.errores.push(`El comentario tiene ${largo} caracteres; el máximo es ${LIMITES.comentarioCaracteres}.`);
    }
    comentario.errores.push(...erroresDeTexto(borrador.comentario, 'El comentario'));
    comentario.errores.push(
      ...validarLinks(borrador.comentario, { videoId, enlaces, opciones, donde: 'el comentario' }).errores
    );
  }

  // Miniatura (opcional): acá solo la ruta; el archivo lo revisa la herramienta.
  if (borrador.miniatura) {
    miniatura.errores.push(...erroresDeTexto(borrador.miniatura, 'La miniatura'));
  }

  return { metadatos, comentario, miniatura };
}

// ─── Snippet ──────────────────────────────────────────────────────────────────

/**
 * El snippet para videos.update. Reenvía lo que no cambia (el título si el
 * borrador no trae uno, categoryId, tags, idiomas), porque videos.update borra
 * los campos mutables que no se le mandan. El idioma por defecto es el del
 * canal (`language` de config.json), y se usa solo si el video no tiene uno:
 * sin defaultLanguage, YouTube adivina el del audio. Nunca toca `status`: la
 * privacidad la cambia una persona en Studio.
 */
function armarSnippet(actual, borrador, idiomaCanal = OPCIONES_POR_DEFECTO.idioma) {
  const idioma = actual.defaultLanguage || idiomaCanal;
  const snippet = {
    title: borrador.titulo || actual.title,
    description: borrador.descripcion,
    categoryId: actual.categoryId,
    defaultLanguage: idioma,
    defaultAudioLanguage: idioma,
  };
  const tags = borrador.etiquetas || actual.tags;
  if (tags && tags.length) snippet.tags = tags;
  return snippet;
}

const CAMPOS_DIFF = ['title', 'description', 'tags', 'categoryId', 'defaultLanguage', 'defaultAudioLanguage'];

/** Los campos que cambian entre el snippet actual y el nuevo. */
function diffSnippet(actual, nuevo) {
  const cambios = [];
  for (const campo of CAMPOS_DIFF) {
    const antes = actual[campo] ?? null;
    const despues = nuevo[campo] ?? null;
    if (JSON.stringify(antes) !== JSON.stringify(despues)) cambios.push({ campo, antes, despues });
  }
  return cambios;
}

// ─── Tarjetas ─────────────────────────────────────────────────────────────────

// Frases con las que un video en español nombra otro video. La Data API no pone
// tarjetas ni pantallas finales: estos momentos se listan para ponerlas a mano
// en Studio. Para un canal en otro idioma, se suman sus frases acá.
const MENCIONES_VIDEO = [
  /\botros? videos?\b/,
  /\bvideos? (anterior|pasado)\b/,
  /\b(proximo|siguiente|ultimo|nuevo) video\b/,
  /\b(hacemos|hago|hice|hicimos|tengo|hay|grabe|grabamos|armamos|armo) (un|otro|este|ese) video\b/,
  /\ben (un|ese|aquel) video\b/,
  /\bte dejo\b.*\bvideo\b/,
  /\barriba\b.*\b(video|tarjeta)\b|\b(video|tarjeta)\b.*\barriba\b/,
  /\btarjeta\b/,
];

// Lo que suena a mención y no lo es: un saludo de apertura.
const NO_SON_MENCIONES = [/\bbienvenid[oa]s? a otro video\b/g];

function sinTildes(texto) {
  return String(texto || '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();
}

function nombraOtroVideo(texto) {
  const limpio = NO_SON_MENCIONES.reduce((t, re) => t.replace(re, ' '), sinTildes(texto));
  return MENCIONES_VIDEO.some((re) => re.test(limpio));
}

/**
 * Los tramos de la transcripción (`segmentos` de transcribir.py) donde se
 * nombra otro video. Devuelve `{ inicio, tiempo, texto }` en orden.
 */
function buscarMencionesDeVideos(segmentos) {
  return (segmentos || [])
    .filter((s) => nombraOtroVideo(s.texto))
    .map((s) => ({ inicio: s.inicio, tiempo: formatoTiempo(s.inicio), texto: String(s.texto).trim() }));
}

// ─── Comentario ───────────────────────────────────────────────────────────────

function normalizarTexto(texto) {
  return String(texto || '')
    .replace(/\r\n?/g, '\n')
    .split('\n')
    .map((l) => l.replace(/\s+$/, ''))
    .join('\n')
    .trim();
}

/**
 * Busca, entre los hilos de commentThreads.list, un comentario del canal con
 * el mismo texto. Sirve para no publicar dos veces el mismo comentario.
 */
function buscarComentarioIgual(hilos, texto, channelId) {
  const buscado = normalizarTexto(texto);
  for (const hilo of hilos || []) {
    const c = hilo && hilo.snippet && hilo.snippet.topLevelComment;
    const s = c && c.snippet;
    if (!s) continue;
    const autor = s.authorChannelId && s.authorChannelId.value;
    if (channelId && autor !== channelId) continue;
    if (normalizarTexto(s.textOriginal ?? s.textDisplay) === buscado) return c.id || hilo.id;
  }
  return null;
}

module.exports = {
  LIMITES,
  OPCIONES_POR_DEFECTO,
  opcionesDeConfig,
  parseVideoId,
  parseDuracionISO,
  parseSecciones,
  parseEtiquetas,
  leerBorrador,
  largoEtiquetas,
  pendientes,
  formatoTiempo,
  parseCapitulos,
  validarCapitulos,
  urlsDe,
  esLinkPropio,
  erroresUtm,
  validarEnlaces,
  bloqueLinks,
  validarLinks,
  validarBorrador,
  armarSnippet,
  diffSnippet,
  buscarMencionesDeVideos,
  normalizarTexto,
  buscarComentarioIgual,
};
