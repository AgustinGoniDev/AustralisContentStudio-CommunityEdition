#!/usr/bin/env node
/**
 * aplicar-publicacion.js — Lleva a YouTube la publicación de un video del canal propio
 *
 * Lee el borrador publicacion.md que deja publicar-yt-video y lo aplica por
 * partes: los metadatos (la descripción y, si el borrador los trae, el título y
 * las etiquetas), la miniatura y el comentario. Por defecto SIMULA: muestra qué
 * cambia y qué bloquea, y deja publicacion-preview.txt al lado del borrador.
 *
 * SEGURIDAD:
 *   - Sin --apply no escribe nada en YouTube.
 *   - --apply exige --solo: cada parte se confirma y se escribe por separado.
 *   - Antes de escribir guarda el estado del video en publicacion-backup-<ts>.json,
 *     al lado del borrador.
 *   - Nunca toca la privacidad (part=status): publicar el video es de una persona,
 *     en Studio.
 *   - Rechaza una parte con [PENDIENTE], con links que no salieron del generador
 *     local de UTM (enlaces.json) o fuera de los límites de YouTube.
 *   - El comentario va solo con el video público o no listado, y no se repite
 *     si el canal ya publicó uno con el mismo texto.
 *
 * Uso, desde la raíz del repositorio (node tools/youtube-channel-admin/aplicar-publicacion.js ...):
 *   aplicar-publicacion.js <videoId|URL> --leer
 *   aplicar-publicacion.js <videoId|URL> --verificar-enlaces <enlaces.json>
 *   aplicar-publicacion.js --tarjetas <transcripcion-render.json>
 *   aplicar-publicacion.js <videoId|URL> --publicacion <md> [--enlaces <json>] [--solo <parte>]
 *   aplicar-publicacion.js <videoId|URL> --publicacion <md> --apply --solo metadatos|miniatura|comentario
 *
 * --leer               título, privacidad y duración del video, en JSON. No escribe.
 * --verificar-enlaces  valida lo que dejó `python tools/utm/utm.py video <videoId> --salida ...`
 *                      contra config.json e imprime las líneas de links. No usa YouTube.
 * --tarjetas           los momentos de la transcripción en que el video nombra otro video,
 *                      para poner las tarjetas a mano en Studio. No usa YouTube.
 * --publicacion        la simulación (o, con --apply, la escritura) del borrador.
 * --enlaces            los links del generador; por defecto, enlaces.json al lado del borrador.
 *
 * Exit codes: 0 ok | 1 error | 2 falta autorizar el canal | 3 falta configurar | 4 bloqueo
 */

const path = require('path');
const fs = require('fs');
const { spawnSync } = require('child_process');

const {
  EXIT,
  REPO_ROOT,
  leerConfig,
  prepararAcceso,
  getRequest,
  putJson,
  postJson,
  postBinary,
  getValidAccessToken,
} = require('./helpers');
const {
  opcionesDeConfig,
  parseVideoId,
  parseDuracionISO,
  leerBorrador,
  validarEnlaces,
  bloqueLinks,
  validarBorrador,
  armarSnippet,
  diffSnippet,
  buscarMencionesDeVideos,
  normalizarTexto,
  buscarComentarioIgual,
  formatoTiempo,
} = require('./publicacion');

const EXIT_OK = EXIT.OK;
const EXIT_ERROR = EXIT.ERROR;
const EXIT_BLOQUEO = 4;

const PARTES = ['metadatos', 'miniatura', 'comentario'];
const API = 'https://www.googleapis.com/youtube/v3';
const API_UPLOAD = 'https://www.googleapis.com/upload/youtube/v3';

// La miniatura sale en JPEG 1280x720 y de menos de 2 MB, el límite de Studio.
// El preset yt-thumbnail de generar-imagen deja un PNG de 1536x864 que lo supera.
const MINIATURA_ANCHO = 1280;
const MINIATURA_ALTO = 720;
const MINIATURA_MAX_BYTES = 2 * 1024 * 1024;
const MINIATURA_SALIDA = 'miniatura-youtube.jpg';

class Salida extends Error {
  constructor(codigo, mensaje) {
    super(mensaje);
    this.codigo = codigo;
  }
}

const log = (texto = '') => process.stderr.write(texto + '\n');

// ─── Args ─────────────────────────────────────────────────────────────────────
function parseArgs(argv) {
  const args = {
    video: null,
    leer: false,
    verificarEnlaces: null,
    tarjetas: null,
    publicacion: null,
    enlaces: null,
    solo: null,
    apply: false,
    ayuda: false,
  };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    const valor = () => {
      const v = argv[i + 1];
      if (v === undefined || v.startsWith('--')) throw new Salida(EXIT_ERROR, `${a} pide un valor.`);
      i++;
      return v;
    };
    if (a === '--leer') args.leer = true;
    else if (a === '--verificar-enlaces') args.verificarEnlaces = valor();
    else if (a === '--tarjetas') args.tarjetas = valor();
    else if (a === '--publicacion') args.publicacion = valor();
    else if (a === '--enlaces') args.enlaces = valor();
    else if (a === '--solo') args.solo = valor();
    else if (a === '--apply') args.apply = true;
    else if (a === '--help' || a === '-h') args.ayuda = true;
    else if (a.startsWith('--')) throw new Salida(EXIT_ERROR, `Opción desconocida: ${a}`);
    else if (!args.video) args.video = a;
    else throw new Salida(EXIT_ERROR, `Argumento de más: ${a}`);
  }
  return args;
}

function ayuda() {
  const texto = fs.readFileSync(__filename, 'utf8').split('\n');
  const desde = texto.findIndex((l) => l.startsWith(' * Uso'));
  const hasta = texto.findIndex((l) => l.startsWith(' * Exit codes'));
  return texto.slice(desde, hasta + 1).map((l) => l.replace(/^ \* ?/, '')).join('\n');
}

// ─── Utilidades ───────────────────────────────────────────────────────────────

/** La hora local con su desfase, como el `creado_en` de los .json de workspace/. */
function ahoraLocal() {
  const d = new Date();
  const desfase = -d.getTimezoneOffset();
  const signo = desfase >= 0 ? '+' : '-';
  const abs = Math.abs(desfase);
  const p = (n) => String(n).padStart(2, '0');
  return (
    `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T` +
    `${p(d.getHours())}:${p(d.getMinutes())}:${p(d.getSeconds())}` +
    `${signo}${p(Math.floor(abs / 60))}:${p(abs % 60)}`
  );
}

function leerJson(ruta, que) {
  let texto;
  try {
    texto = fs.readFileSync(ruta, 'utf8');
  } catch (e) {
    throw new Salida(EXIT_ERROR, `No pude leer ${que} (${ruta}): ${e.message}`);
  }
  try {
    return JSON.parse(texto.replace(/^\uFEFF/, ''));
  } catch (e) {
    throw new Salida(EXIT_ERROR, `${que} no es JSON válido (${ruta}): ${e.message}`);
  }
}

// ─── YouTube ──────────────────────────────────────────────────────────────────

async function autenticar() {
  const acceso = prepararAcceso();
  if (!acceso.ok) throw new Salida(acceso.codigo, acceso.mensaje);
  return getValidAccessToken(acceso.tokens, acceso.clientId, acceso.clientSecret);
}

/** Las opciones de la persona (destinos, dominios, UTM, idioma), desde config.json. */
function opciones() {
  try {
    return opcionesDeConfig(leerConfig());
  } catch (e) {
    throw new Salida(EXIT_ERROR, e.message);
  }
}

async function leerVideo(videoId, accessToken) {
  const res = await getRequest(
    `${API}/videos?part=snippet,status,contentDetails&id=${encodeURIComponent(videoId)}`,
    accessToken
  );
  const video = (res.items || [])[0];
  if (!video) {
    throw new Salida(EXIT_ERROR, `YouTube no devuelve el video ${videoId}: no existe o no es de este canal.`);
  }
  return video;
}

function resumenVideo(video) {
  const iso = video.contentDetails && video.contentDetails.duration;
  const segundos = parseDuracionISO(iso);
  return {
    videoId: video.id,
    titulo: video.snippet.title,
    privacidad: video.status.privacyStatus,
    estadoSubida: video.status.uploadStatus,
    duracion_iso: iso || null,
    duracion_s: segundos,
    // En un video subido en privado, publishedAt pasa a ser el momento en que se hizo público.
    publicado: video.status.privacyStatus === 'private' ? null : video.snippet.publishedAt || null,
    canal: video.snippet.channelId,
  };
}

async function buscarComentarioPublicado(video, texto, accessToken) {
  const res = await getRequest(
    `${API}/commentThreads?part=snippet&videoId=${encodeURIComponent(video.id)}` +
      `&maxResults=100&order=time&textFormat=plainText`,
    accessToken
  );
  return buscarComentarioIgual(res.items, texto, video.snippet.channelId);
}

// ─── Miniatura ────────────────────────────────────────────────────────────────

function resolverMiniatura(ruta, carpeta) {
  if (path.isAbsolute(ruta)) return ruta;
  const desdeRaiz = path.resolve(REPO_ROOT, ruta);
  if (fs.existsSync(desdeRaiz)) return desdeRaiz;
  return path.resolve(carpeta, ruta);
}

function dimensiones(archivo) {
  const r = spawnSync(
    'ffprobe',
    ['-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height', '-of', 'csv=p=0', archivo],
    { encoding: 'utf8' }
  );
  if (r.error || r.status !== 0) return null;
  const [ancho, alto] = r.stdout.trim().split(',').map(Number);
  return ancho && alto ? { ancho, alto } : null;
}

/**
 * Convierte la miniatura a JPEG 1280x720, recortando al centro si la proporción
 * no es 16:9, y baja la calidad de a un paso hasta que pese menos de 2 MB.
 */
function convertirMiniatura(origen, destino) {
  if (path.resolve(origen) === path.resolve(destino)) {
    throw new Error(`La miniatura de origen no puede llamarse ${MINIATURA_SALIDA}: es el nombre de la salida.`);
  }
  const filtro =
    `scale=${MINIATURA_ANCHO}:${MINIATURA_ALTO}:force_original_aspect_ratio=increase,` +
    `crop=${MINIATURA_ANCHO}:${MINIATURA_ALTO}`;
  for (const calidad of [2, 4, 6, 8, 10]) {
    const r = spawnSync(
      'ffmpeg',
      ['-y', '-loglevel', 'error', '-i', origen, '-vf', filtro, '-frames:v', '1', '-update', '1',
        '-q:v', String(calidad), destino],
      { encoding: 'utf8' }
    );
    if (r.error) {
      throw new Error(
        r.error.code === 'ENOENT' ? 'No encontré ffmpeg, que hace falta para convertir la miniatura.' : r.error.message
      );
    }
    if (r.status !== 0) throw new Error(`ffmpeg no pudo convertir la miniatura: ${(r.stderr || '').trim().slice(-300)}`);
    const bytes = fs.statSync(destino).size;
    if (bytes < MINIATURA_MAX_BYTES) return { bytes, calidad };
  }
  throw new Error('La miniatura pesa 2 MB o más aun con la calidad más baja.');
}

// ─── Evaluación por parte ─────────────────────────────────────────────────────

/**
 * Evalúa las partes pedidas. Cada una queda `listo`, `sin cambios`,
 * `bloqueado` o `no aplica`, con sus errores, sus avisos y lo que haga falta
 * para escribirla.
 */
async function evaluar({ partes, borrador, validacion, video, carpeta, accessToken, idioma }) {
  const resultado = {};

  if (partes.includes('metadatos')) {
    const r = { ...validacion.metadatos, cambios: [], snippet: null };
    if (borrador.descripcion) {
      r.snippet = armarSnippet(video.snippet, borrador, idioma);
      r.cambios = diffSnippet(video.snippet, r.snippet);
    }
    r.estado = r.errores.length ? 'bloqueado' : r.cambios.length ? 'listo' : 'sin cambios';
    resultado.metadatos = r;
  }

  if (partes.includes('miniatura')) {
    const r = { ...validacion.miniatura, archivo: null, origen: null };
    if (!borrador.miniatura) {
      r.estado = 'no aplica';
      r.avisos.push('El borrador no tiene "## Miniatura": la miniatura se sube a mano o se deja la que está.');
    } else if (!r.errores.length) {
      const origen = resolverMiniatura(borrador.miniatura, carpeta);
      r.origen = origen;
      if (!fs.existsSync(origen)) {
        r.errores.push(`No existe la miniatura: ${origen}`);
      } else {
        const dim = dimensiones(origen);
        if (dim && Math.abs(dim.ancho / dim.alto - 16 / 9) > 0.01) {
          r.avisos.push(`La miniatura mide ${dim.ancho}x${dim.alto}, no es 16:9: se recorta al centro.`);
        }
        const destino = path.join(carpeta, MINIATURA_SALIDA);
        try {
          const { bytes, calidad } = convertirMiniatura(origen, destino);
          r.archivo = destino;
          r.detalle = `${MINIATURA_ANCHO}x${MINIATURA_ALTO}, ${(bytes / 1024).toFixed(0)} KB (calidad ${calidad})`;
        } catch (e) {
          r.errores.push(e.message);
        }
      }
    }
    if (!r.estado) r.estado = r.errores.length ? 'bloqueado' : 'listo';
    resultado.miniatura = r;
  }

  if (partes.includes('comentario')) {
    const r = { ...validacion.comentario, existente: null };
    const privacidad = video.status.privacyStatus;
    if (privacidad !== 'public' && privacidad !== 'unlisted') {
      r.errores.push(`El video es ${privacidad}: el comentario va después de publicarlo.`);
    }
    if (!r.errores.length) {
      try {
        r.existente = await buscarComentarioPublicado(video, borrador.comentario, accessToken);
      } catch (e) {
        r.errores.push(`No pude leer los comentarios del video: ${e.message}`);
      }
    }
    r.estado = r.errores.length ? 'bloqueado' : r.existente ? 'sin cambios' : 'listo';
    if (r.existente) r.avisos.push(`El canal ya publicó este comentario (id ${r.existente}).`);
    resultado.comentario = r;
  }

  return resultado;
}

// ─── Reporte ──────────────────────────────────────────────────────────────────

function lista(titulo, items) {
  return items.length ? `${titulo}\n${items.map((i) => `  - ${i}`).join('\n')}\n` : '';
}

function textoCambio({ campo, antes, despues }) {
  const mostrar = (v) => (v === null ? '(vacío)' : Array.isArray(v) ? v.join(', ') : String(v));
  return `--- ${campo} ---\nANTES:\n${mostrar(antes)}\n\nDESPUÉS:\n${mostrar(despues)}\n`;
}

function armarPreview({ video, rutaMd, enlacesInfo, resultado, borrador }) {
  const v = resumenVideo(video);
  let out =
    `PUBLICACIÓN — ${v.videoId} — ${ahoraLocal()}\n` +
    `Modo: SIMULACIÓN (no escribe en YouTube)\n` +
    `Video: "${v.titulo}" · privacidad: ${v.privacidad} · duración: ` +
    `${v.duracion_s ? formatoTiempo(v.duracion_s) : 'sin informar'} (${v.duracion_iso || '-'})\n` +
    `Borrador: ${rutaMd}\n` +
    `Links: ${enlacesInfo}\n`;

  for (const parte of PARTES) {
    const r = resultado[parte];
    if (!r) continue;
    out += `\n${'='.repeat(80)}\n${parte.toUpperCase()}: ${r.estado}\n`;
    out += lista('Bloquea:', r.errores);
    out += lista('Avisos:', r.avisos);
    if (parte === 'metadatos' && r.cambios.length) {
      out += `\nCambios (${r.cambios.map((c) => c.campo).join(', ')}):\n\n`;
      out += r.cambios.map(textoCambio).join('\n');
    }
    if (parte === 'miniatura' && r.archivo) {
      out += `Origen: ${r.origen}\nSe sube: ${r.archivo} (${r.detalle})\n`;
    }
    if (parte === 'comentario' && borrador.comentario) {
      out += `\nTexto:\n${borrador.comentario}\n`;
    }
  }
  return out;
}

function resumenConsola(resultado) {
  const lineas = [];
  for (const parte of PARTES) {
    const r = resultado[parte];
    if (!r) continue;
    lineas.push(`${parte}: ${r.estado}`);
    for (const e of r.errores) lineas.push(`  bloquea: ${e}`);
    for (const a of r.avisos) lineas.push(`  aviso:   ${a}`);
    if (parte === 'metadatos' && r.cambios.length) {
      lineas.push(`  cambia:  ${r.cambios.map((c) => c.campo).join(', ')}`);
    }
  }
  return lineas.join('\n');
}

// ─── Escritura ────────────────────────────────────────────────────────────────

function guardarBackup(carpeta, video, parte) {
  const ruta = path.join(carpeta, `publicacion-backup-${new Date().toISOString().replace(/[:.]/g, '-')}.json`);
  const datos = {
    videoId: video.id,
    parte,
    leido_en: ahoraLocal(),
    snippet: video.snippet,
    status: video.status,
    contentDetails: video.contentDetails,
  };
  fs.writeFileSync(ruta, JSON.stringify(datos, null, 2), 'utf8');
  return ruta;
}

/** Deja constancia en video.json, si existe al lado del borrador. Nunca lo crea. */
function registrarEnVideoJson(carpeta, videoId, parte, extra = {}) {
  const ruta = path.join(carpeta, 'video.json');
  if (!fs.existsSync(ruta)) return null;
  try {
    const datos = JSON.parse(fs.readFileSync(ruta, 'utf8').replace(/^\uFEFF/, ''));
    const publicacion = datos.publicacion || {};
    publicacion.videoId = videoId;
    publicacion.aplicado = { ...(publicacion.aplicado || {}), [parte]: ahoraLocal() };
    Object.assign(publicacion, extra);
    datos.publicacion = publicacion;
    fs.writeFileSync(ruta, JSON.stringify(datos, null, 2) + '\n', 'utf8');
    return ruta;
  } catch (e) {
    log(`Aviso: la escritura en YouTube salió bien, pero no pude registrarla en ${ruta}: ${e.message}`);
    return null;
  }
}

async function aplicar({ parte, r, video, borrador, carpeta, accessToken }) {
  const backup = guardarBackup(carpeta, video, parte);
  log(`Backup previo: ${backup}`);

  if (parte === 'metadatos') {
    const res = await putJson(`${API}/videos?part=snippet`, accessToken, { id: video.id, snippet: r.snippet });
    const vuelto = res.snippet || {};
    if (vuelto.title !== r.snippet.title || normalizarTexto(vuelto.description) !== normalizarTexto(r.snippet.description)) {
      log('Aviso: YouTube devolvió un título o una descripción distinta de la enviada. Revisar en Studio.');
    }
    log(`Metadatos aplicados: ${r.cambios.map((c) => c.campo).join(', ')}.`);
    registrarEnVideoJson(carpeta, video.id, 'metadatos');
    return;
  }

  if (parte === 'miniatura') {
    const imagen = fs.readFileSync(r.archivo);
    await postBinary(
      `${API_UPLOAD}/thumbnails/set?videoId=${encodeURIComponent(video.id)}&uploadType=media`,
      accessToken,
      imagen,
      'image/jpeg'
    );
    log(`Miniatura aplicada: ${r.archivo}.`);
    registrarEnVideoJson(carpeta, video.id, 'miniatura');
    return;
  }

  if (parte === 'comentario') {
    const res = await postJson(`${API}/commentThreads?part=snippet`, accessToken, {
      snippet: {
        channelId: video.snippet.channelId,
        videoId: video.id,
        topLevelComment: { snippet: { textOriginal: borrador.comentario } },
      },
    });
    log(`Comentario publicado (id ${res.id}). Fijarlo es a mano, desde el video o desde Studio.`);
    registrarEnVideoJson(carpeta, video.id, 'comentario', { comentarioId: res.id });
  }
}

// ─── Modos ────────────────────────────────────────────────────────────────────

function verificarEnlaces(videoId, ruta) {
  const respuesta = leerJson(ruta, 'enlaces.json');
  const { links, errores } = validarEnlaces(respuesta, videoId, opciones());
  if (errores.length) {
    log(`Los links de ${ruta} no sirven para ${videoId}:`);
    for (const e of errores) log(`  - ${e}`);
    return EXIT_BLOQUEO;
  }
  log(`${links.length} links verificados: los 4 UTM, utm_campaign=${videoId} y los destinos de config.json.`);
  log('Las líneas de la descripción y del comentario, en orden de posición:');
  process.stdout.write(bloqueLinks(links) + '\n');
  return EXIT_OK;
}

function listarTarjetas(ruta) {
  const transcripcion = leerJson(ruta, 'la transcripción');
  if (!Array.isArray(transcripcion.segmentos)) {
    throw new Salida(EXIT_ERROR, `${ruta} no trae "segmentos": tiene que ser el --json de transcribir.py.`);
  }
  const menciones = buscarMencionesDeVideos(transcripcion.segmentos);
  log(
    menciones.length
      ? `${menciones.length} momentos en que el video nombra otro video (las tarjetas se ponen a mano en Studio):`
      : 'El video no nombra otro video: no hacen falta tarjetas.'
  );
  for (const m of menciones) process.stdout.write(`${m.tiempo} ${m.texto}\n`);
  return EXIT_OK;
}

async function publicar(args, videoId, video, accessToken) {
  const rutaMd = path.resolve(args.publicacion);
  if (!fs.existsSync(rutaMd)) throw new Salida(EXIT_ERROR, `No existe el borrador: ${rutaMd}`);
  const carpeta = path.dirname(rutaMd);
  const borrador = leerBorrador(fs.readFileSync(rutaMd, 'utf8'));

  // Los links del generador local. Sin enlaces.json, las partes con links quedan
  // bloqueadas: ningún link se escribe a mano.
  const opc = opciones();
  const rutaEnlaces = path.resolve(args.enlaces || path.join(carpeta, 'enlaces.json'));
  let enlaces = null;
  let erroresEnlaces = [];
  let enlacesInfo = `sin ${path.basename(rutaEnlaces)} (los links no se pueden verificar)`;
  if (fs.existsSync(rutaEnlaces)) {
    const v = validarEnlaces(leerJson(rutaEnlaces, 'enlaces.json'), videoId, opc);
    enlaces = v.links;
    erroresEnlaces = v.errores.map((e) => `${path.basename(rutaEnlaces)}: ${e}`);
    enlacesInfo = `${rutaEnlaces} (${enlaces.length} links${erroresEnlaces.length ? ', con errores' : ''})`;
  } else if (args.enlaces) {
    throw new Salida(EXIT_ERROR, `No existe ${rutaEnlaces}`);
  }

  const duracionSeg = parseDuracionISO(video.contentDetails && video.contentDetails.duration) || null;
  const validacion = validarBorrador(borrador, { videoId, enlaces, duracionSeg, opciones: opc });
  validacion.metadatos.errores.push(...erroresEnlaces);
  validacion.comentario.errores.push(...erroresEnlaces);
  if (!duracionSeg) validacion.metadatos.avisos.push('YouTube todavía no informa la duración: ¿terminó de procesar?');

  const partes = args.solo ? [args.solo] : PARTES;
  const resultado = await evaluar({ partes, borrador, validacion, video, carpeta, accessToken, idioma: opc.idioma });

  if (!args.apply) {
    const rutaPreview = path.join(carpeta, 'publicacion-preview.txt');
    fs.writeFileSync(rutaPreview, armarPreview({ video, rutaMd, enlacesInfo, resultado, borrador }), 'utf8');
    log(resumenConsola(resultado));
    log(`\nPreview: ${rutaPreview}`);
    log('SIMULACIÓN: no se escribió nada en YouTube. Para escribir: --apply --solo <parte>, con la confirmación de una persona.');
    return EXIT_OK;
  }

  const r = resultado[args.solo];
  log(resumenConsola(resultado));
  if (r.estado === 'bloqueado') {
    log(`\nNo se escribió nada: ${args.solo} está bloqueado.`);
    return EXIT_BLOQUEO;
  }
  if (r.estado === 'sin cambios' || r.estado === 'no aplica') {
    log(`\nNo hay nada que escribir en ${args.solo}.`);
    return EXIT_OK;
  }
  try {
    await aplicar({ parte: args.solo, r, video, borrador, carpeta, accessToken });
  } catch (e) {
    throw new Salida(EXIT_ERROR, `Falló la escritura de ${args.solo}: ${e.message}. El backup permite revertir.`);
  }
  return EXIT_OK;
}

// ─── Main ─────────────────────────────────────────────────────────────────────

async function main() {
  const args = parseArgs(process.argv.slice(2));
  if (args.ayuda) {
    process.stdout.write(ayuda() + '\n');
    return EXIT_OK;
  }
  if (args.tarjetas) return listarTarjetas(args.tarjetas);
  const videoId = parseVideoId(args.video);
  if (!videoId) throw new Salida(EXIT_ERROR, 'Falta el video: un videoId de 11 caracteres o una URL de YouTube. Ver --help.');
  if (args.solo && !PARTES.includes(args.solo)) {
    throw new Salida(EXIT_ERROR, `--solo es una de: ${PARTES.join(', ')}.`);
  }
  if (args.apply && !args.publicacion) throw new Salida(EXIT_ERROR, '--apply va con --publicacion <md>.');
  if (args.apply && !args.solo) {
    throw new Salida(EXIT_ERROR, '--apply pide --solo <parte>: cada parte se confirma y se escribe por separado.');
  }

  if (args.verificarEnlaces) return verificarEnlaces(videoId, args.verificarEnlaces);
  if (!args.leer && !args.publicacion) {
    throw new Salida(EXIT_ERROR, 'Falta el modo: --leer, --verificar-enlaces <json> o --publicacion <md>. Ver --help.');
  }

  const accessToken = await autenticar();
  const video = await leerVideo(videoId, accessToken);
  if (args.leer) {
    process.stdout.write(JSON.stringify(resumenVideo(video), null, 2) + '\n');
    return EXIT_OK;
  }
  return publicar(args, videoId, video, accessToken);
}

main()
  .then((codigo) => {
    process.exitCode = codigo;
  })
  .catch((err) => {
    log(err instanceof Salida ? err.message : `Error: ${err.message}`);
    process.exitCode = err instanceof Salida ? err.codigo : EXIT_ERROR;
  });
