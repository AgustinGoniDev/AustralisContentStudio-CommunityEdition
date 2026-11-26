#!/usr/bin/env node
/**
 * fetch-metrics.js — Las métricas del canal propio, por la Analytics API v2.
 *
 * Uso, desde la raíz del repositorio:
 *   node tools/youtube-channel-admin/fetch-metrics.js [--dias 90] [--videos 25]
 *
 * Es de solo lectura. Con `--dias 7 --videos 1` es la prueba del bloque YouTube
 * de /conectar: una lectura real que no cambia nada.
 *
 * Salida: JSON a stdout con el canal, el período y las métricas por video.
 * Códigos de salida: 0 bien | 1 error | 2 falta autorizar el canal | 3 falta configurar.
 */

const {
  EXIT,
  prepararAcceso,
  getRequest,
  getValidAccessToken,
} = require('./helpers');

function parseArgs(argv) {
  const args = { dias: 90, videos: 25 };
  for (let i = 0; i < argv.length; i++) {
    if (argv[i] === '--dias' && argv[i + 1]) args.dias = parseInt(argv[i + 1], 10);
    if (argv[i] === '--videos' && argv[i + 1]) args.videos = parseInt(argv[i + 1], 10);
  }
  if (!Number.isInteger(args.dias) || args.dias < 1) throw new Error('--dias es un número de días mayor a 0.');
  if (!Number.isInteger(args.videos) || args.videos < 1 || args.videos > 50) {
    throw new Error('--videos es un número entre 1 y 50.');
  }
  return args;
}

function formatDate(date) {
  return date.toISOString().slice(0, 10);
}

async function main() {
  const args = parseArgs(process.argv.slice(2));

  const acceso = prepararAcceso();
  if (!acceso.ok) {
    process.stderr.write(acceso.mensaje + '\n');
    return acceso.codigo;
  }
  const accessToken = await getValidAccessToken(acceso.tokens, acceso.clientId, acceso.clientSecret);

  const endDate = new Date();
  const startDate = new Date();
  startDate.setDate(endDate.getDate() - args.dias);

  // ── 1. El canal ──────────────────────────────────────────────────────────
  const channelData = await getRequest(
    'https://www.googleapis.com/youtube/v3/channels?part=snippet,statistics&mine=true',
    accessToken
  );
  if (!channelData.items || channelData.items.length === 0) {
    process.stderr.write('La cuenta autorizada no tiene un canal. Si el canal es de una cuenta de marca, ' +
      'volvé a correr setup-auth.js eligiendo esa cuenta.\n');
    return EXIT.ERROR;
  }
  const channel = channelData.items[0];
  const channelId = channel.id;

  // ── 2. Los videos más recientes ──────────────────────────────────────────
  const videosData = await getRequest(
    `https://www.googleapis.com/youtube/v3/search?part=snippet&channelId=${channelId}&type=video&order=date&maxResults=${args.videos}`,
    accessToken
  );
  const videoIds = (videosData.items || []).map((v) => v.id.videoId).filter(Boolean);

  // ── 3. El detalle de cada video (duración, etiquetas) ────────────────────
  let videoDetails = [];
  if (videoIds.length > 0) {
    const detailsData = await getRequest(
      `https://www.googleapis.com/youtube/v3/videos?part=snippet,contentDetails,statistics&id=${videoIds.join(',')}`,
      accessToken
    );
    videoDetails = detailsData.items || [];
  }

  // ── 4. Analytics por video ───────────────────────────────────────────────
  // Con dimensions=video, la Analytics API no devuelve la retención de forma
  // confiable en un solo pedido (el mapeo por columna puede fallar y dejar las
  // métricas en cero). Se pide cada video aislado, con filters=video==ID, desde
  // su fecha de publicación: el watch time y la retención son los de toda su vida.
  const analyticsMap = {};
  for (const vid of videoIds) {
    const publishedAt =
      (videoDetails.find((v) => v.id === vid) || {}).snippet?.publishedAt || formatDate(startDate);
    const url =
      'https://youtubeanalytics.googleapis.com/v2/reports' +
      '?ids=channel%3D%3DMINE' +
      `&startDate=${publishedAt.slice(0, 10)}` +
      `&endDate=${formatDate(endDate)}` +
      '&metrics=views,estimatedMinutesWatched,averageViewDuration,averageViewPercentage,likes,comments,subscribersGained,subscribersLost' +
      `&filters=video%3D%3D${vid}`;
    try {
      const r = await getRequest(url, accessToken);
      if (r.rows && r.rows[0]) {
        const entry = {};
        r.columnHeaders.forEach((h, i) => (entry[h.name] = r.rows[0][i]));
        analyticsMap[vid] = entry;
      }
    } catch (e) {
      process.stderr.write(`Aviso: sin analytics para ${vid} (${e.message})\n`);
    }
  }

  // ── 5. Combinar ──────────────────────────────────────────────────────────
  const videos = videoDetails.map((v) => {
    const a = analyticsMap[v.id] || {};
    const views = a.views || parseInt(v.statistics.viewCount || '0', 10);
    const likes = a.likes || parseInt(v.statistics.likeCount || '0', 10);
    const comments = a.comments || parseInt(v.statistics.commentCount || '0', 10);
    const engagementRate = views > 0 ? ((likes + comments) / views) * 100 : 0;
    return {
      id: v.id,
      titulo: v.snippet.title,
      publicado: v.snippet.publishedAt,
      descripcion: (v.snippet.description || '').slice(0, 300),
      tags: v.snippet.tags || [],
      duracion: v.contentDetails.duration,
      views,
      watchTimeMinutos: Math.round(a.estimatedMinutesWatched || 0),
      duracionPromedioVista: Math.round(a.averageViewDuration || 0),
      retencionPromedio: Math.round((a.averageViewPercentage || 0) * 100) / 100,
      conAnalytics: Boolean(analyticsMap[v.id]),
      likes,
      comentarios: comments,
      suscriptoresGanados: a.subscribersGained || 0,
      suscriptoresPerdidos: a.subscribersLost || 0,
      engagementRate: Math.round(engagementRate * 100) / 100,
    };
  });

  // ── 6. El período ────────────────────────────────────────────────────────
  const periodUrl =
    'https://youtubeanalytics.googleapis.com/v2/reports' +
    '?ids=channel%3D%3DMINE' +
    `&startDate=${formatDate(startDate)}` +
    `&endDate=${formatDate(endDate)}` +
    '&metrics=views,estimatedMinutesWatched,subscribersGained,subscribersLost,likes,comments';
  let periodData = { rows: null, columnHeaders: [] };
  try {
    periodData = await getRequest(periodUrl, accessToken);
  } catch (e) {
    process.stderr.write(`Aviso: sin las métricas del período (${e.message})\n`);
  }
  const periodRow = periodData.rows && periodData.rows[0] ? periodData.rows[0] : [0, 0, 0, 0, 0, 0];
  const period = {};
  (periodData.columnHeaders || []).map((h) => h.name).forEach((h, i) => (period[h] = periodRow[i] || 0));

  const output = {
    canal: {
      id: channelId,
      nombre: channel.snippet.title,
      descripcion: (channel.snippet.description || '').slice(0, 200),
      suscriptores: parseInt(channel.statistics.subscriberCount || '0', 10),
      viewsTotal: parseInt(channel.statistics.viewCount || '0', 10),
      cantidadVideos: parseInt(channel.statistics.videoCount || '0', 10),
    },
    periodo: {
      desde: formatDate(startDate),
      hasta: formatDate(endDate),
      dias: args.dias,
      views: period.views || 0,
      watchTimeMinutos: Math.round(period.estimatedMinutesWatched || 0),
      suscriptoresGanados: period.subscribersGained || 0,
      suscriptoresPerdidos: period.subscribersLost || 0,
      likes: period.likes || 0,
      comentarios: period.comments || 0,
    },
    videos,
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
