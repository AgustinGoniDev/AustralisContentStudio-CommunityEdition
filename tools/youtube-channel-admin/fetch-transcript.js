#!/usr/bin/env node
/**
 * fetch-transcript.js — La transcripción de un video del canal propio, por la API de captions.
 *
 * Sirve también para los videos privados y no listados del canal. Para un video
 * público de cualquier canal alcanza tools/youtube-transcript/transcript.py, que
 * no pide credenciales.
 *
 * Uso, desde la raíz del repositorio:
 *   node tools/youtube-channel-admin/fetch-transcript.js <videoId|URL> [--lang es]
 *
 * Salida: JSON a stdout con el video, el caption elegido y la transcripción limpia.
 * Códigos de salida: 0 bien | 1 error | 2 falta autorizar el canal |
 * 3 falta configurar | 4 el video no tiene captions.
 */

const {
  EXIT,
  leerConfig,
  prepararAcceso,
  getRequest,
  getRawRequest,
  getValidAccessToken,
} = require('./helpers');
const { parseVideoId } = require('./publicacion');

const EXIT_SIN_CAPTIONS = 4;

function parseArgs(argv) {
  const args = { videoInput: null, lang: null };
  for (let i = 0; i < argv.length; i++) {
    if (argv[i] === '--lang' && argv[i + 1]) {
      args.lang = argv[i + 1];
      i++;
    } else if (!argv[i].startsWith('--')) {
      args.videoInput = argv[i];
    }
  }
  return args;
}

/** SRT → texto limpio. */
function parseSrt(srt) {
  return srt
    .split(/\r?\n\r?\n/)
    .map((block) => {
      const lines = block.trim().split(/\r?\n/);
      if (lines.length < 3) return '';
      return lines.slice(2).join(' '); // sin el número ni los tiempos
    })
    .filter(Boolean)
    .join(' ')
    .replace(/<[^>]+>/g, '')
    .replace(/\s+/g, ' ')
    .trim();
}

/**
 * El mejor track: el idioma pedido, después el del canal (config.json) y el
 * inglés; dentro de cada idioma, el subido antes que el automático.
 */
function elegirCaption(items, preferido, idiomaCanal) {
  if (!items || items.length === 0) return null;
  const idiomas = [...new Set([preferido, idiomaCanal, 'en'].filter(Boolean))];
  for (const lang of idiomas) {
    const candidatos = items.filter((c) => c.snippet.language && c.snippet.language.startsWith(lang));
    if (candidatos.length === 0) continue;
    return (
      candidatos.find((c) => c.snippet.trackKind === 'standard') ||
      candidatos.find((c) => c.snippet.trackKind === 'asr') ||
      candidatos[0]
    );
  }
  return items.find((c) => c.snippet.trackKind === 'standard') || items[0];
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  if (!args.videoInput) {
    process.stderr.write('Uso: node tools/youtube-channel-admin/fetch-transcript.js <videoId|URL> [--lang es]\n');
    return EXIT.ERROR;
  }
  const videoId = parseVideoId(args.videoInput);
  if (!videoId) {
    process.stderr.write(`No encontré un videoId en: ${args.videoInput}\n`);
    return EXIT.ERROR;
  }

  const acceso = prepararAcceso();
  if (!acceso.ok) {
    process.stderr.write(acceso.mensaje + '\n');
    return acceso.codigo;
  }
  const accessToken = await getValidAccessToken(acceso.tokens, acceso.clientId, acceso.clientSecret);
  const idiomaCanal = String(leerConfig().language || 'es');

  // ── 1. El video ──────────────────────────────────────────────────────────
  const videoData = await getRequest(
    `https://www.googleapis.com/youtube/v3/videos?part=snippet&id=${videoId}`,
    accessToken
  );
  if (!videoData.items || videoData.items.length === 0) {
    process.stderr.write(`YouTube no devuelve el video ${videoId}: no existe o no es de este canal.\n`);
    return EXIT.ERROR;
  }
  const video = videoData.items[0];

  // ── 2. Los captions ──────────────────────────────────────────────────────
  let captionsData;
  try {
    captionsData = await getRequest(
      `https://www.googleapis.com/youtube/v3/captions?part=snippet&videoId=${videoId}`,
      accessToken
    );
  } catch (err) {
    if (err.message.includes('403') || err.message.toLowerCase().includes('forbidden')) {
      process.stderr.write('Error 403: sin permiso para leer los captions. La autorización tiene que incluir el ' +
        'permiso youtube.force-ssl: volvé a correr setup-auth.js.\n');
      return EXIT.ERROR;
    }
    throw err;
  }
  const items = captionsData.items || [];
  if (items.length === 0) {
    process.stderr.write(`El video "${video.snippet.title}" no tiene captions.\n`);
    return EXIT_SIN_CAPTIONS;
  }
  const elegido = elegirCaption(items, args.lang, idiomaCanal);

  // ── 3. Bajar el caption en SRT ───────────────────────────────────────────
  let srt;
  try {
    srt = await getRawRequest(`https://www.googleapis.com/youtube/v3/captions/${elegido.id}?tfmt=srt`, accessToken);
  } catch (err) {
    if (err.message.includes('403')) {
      process.stderr.write('Error 403 al bajar el caption: el permiso youtube.force-ssl no está en la autorización, ' +
        'o el video no es de este canal. Volvé a correr setup-auth.js.\n');
      return EXIT.ERROR;
    }
    throw err;
  }
  const transcripcion = parseSrt(srt);
  if (!transcripcion) {
    process.stderr.write('El caption se bajó pero vino vacío o no se pudo leer.\n');
    return EXIT.ERROR;
  }

  const output = {
    videoId,
    titulo: video.snippet.title,
    canal: video.snippet.channelTitle,
    publicado: video.snippet.publishedAt,
    caption: {
      id: elegido.id,
      idioma: elegido.snippet.language,
      nombre: elegido.snippet.name || elegido.snippet.language,
      tipo: elegido.snippet.trackKind,
    },
    transcripcion,
    generadoEn: new Date().toISOString(),
  };
  process.stdout.write(JSON.stringify(output, null, 2) + '\n');
  return EXIT.OK;
}

main()
  .then((codigo) => {
    process.exitCode = codigo;
  })
  .catch((err) => {
    process.stderr.write(`Error: ${err.message}\n`);
    process.exitCode = EXIT.ERROR;
  });
