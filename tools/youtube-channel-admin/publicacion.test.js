/**
 * publicacion.test.js — Pruebas de las funciones puras de publicacion.js
 *
 * Correr desde la raíz del repositorio:
 *   node --test tools/youtube-channel-admin/publicacion.test.js
 */

const test = require('node:test');
const assert = require('node:assert/strict');

const p = require('./publicacion');

const VIDEO = 'AbC123xyz_-';
const URL_UNO = `https://ejemplo.com/?utm_source=youtube&utm_medium=video&utm_campaign=${VIDEO}&utm_content=uno-a-uno`;
const URL_REC = `https://recursos.ejemplo.com/?utm_source=youtube&utm_medium=video&utm_campaign=${VIDEO}&utm_content=recursos`;
const LLAMADO_UNO = 'Trabajemos juntos:';
const LLAMADO_REC = 'Los recursos del video:';

// config.json de ejemplo, con los dos destinos.
const CONFIG = {
  language: 'es',
  utm: {
    source: 'youtube',
    medium: 'video',
    own_domains: ['www.ejemplo.com'],
    destinations: [
      { key: 'uno-a-uno', url: 'https://ejemplo.com', call_to_action: LLAMADO_UNO, position: 1 },
      { key: 'recursos', url: 'https://recursos.ejemplo.com', call_to_action: LLAMADO_REC, position: 2 },
    ],
  },
};
const OPC = p.opcionesDeConfig(CONFIG);

// La forma de enlaces.json, como lo deja `python tools/utm/utm.py video <videoId> --salida`.
function respuestaApi(cambios = {}) {
  return {
    video: { video_id: VIDEO, url: `https://www.youtube.com/watch?v=${VIDEO}` },
    utm: { utm_source: 'youtube', utm_medium: 'video', utm_campaign: VIDEO },
    links: [
      { destination: 'recursos', name: 'Recursos', call_to_action: LLAMADO_REC, url: URL_REC, position: 2 },
      { destination: 'uno-a-uno', name: 'Trabajar juntos', call_to_action: LLAMADO_UNO, url: URL_UNO, position: 1 },
    ],
    ...cambios,
  };
}

const ENLACES = p.validarEnlaces(respuestaApi(), VIDEO, OPC).links;

const CAPITULOS = ['Capítulos', '00:00 La escena', '01:12 Lo que cuesta', '02:40 Las cinco capas', '04:05 Contexto'].join('\n');

function descripcion(extra = '') {
  return [
    `${LLAMADO_UNO} ${URL_UNO}`,
    '',
    `${LLAMADO_REC} ${URL_REC}`,
    '',
    '¿Tu sistema de IA es una caja negra? Te muestro las cinco capas.',
    '',
    'ENCONTRAME EN:',
    'https://www.instagram.com/mi.cuenta/',
    '',
    extra,
    CAPITULOS,
  ].join('\n');
}

function borradorMd({ titulo = 'Sistema operativo de IA, capa por capa', desc = descripcion(), etiquetas, miniatura } = {}) {
  return [
    `# Publicación: ${titulo}`,
    '',
    `Pieza: yt-x · videoId: ${VIDEO} · Estado: borrador`,
    '',
    '## Título',
    titulo,
    '',
    '## Descripción',
    desc,
    '',
    ...(etiquetas ? ['## Etiquetas', etiquetas, ''] : []),
    '## Comentario fijado',
    `${LLAMADO_UNO} ${URL_UNO}`,
    '',
    `${LLAMADO_REC} ${URL_REC}`,
    '',
    ...(miniatura ? ['## Miniatura', miniatura, ''] : []),
    '## Lista y pantalla final',
    'La pantalla final lleva al siguiente de la lista: [PENDIENTE: cuál]',
    '',
  ].join('\r\n');
}

// ─── Video ────────────────────────────────────────────────────────────────────

test('parseVideoId acepta el id y las URLs de YouTube', () => {
  assert.equal(p.parseVideoId(VIDEO), VIDEO);
  assert.equal(p.parseVideoId(`https://www.youtube.com/watch?v=${VIDEO}&t=10`), VIDEO);
  assert.equal(p.parseVideoId(`https://youtu.be/${VIDEO}?si=x`), VIDEO);
  assert.equal(p.parseVideoId(`https://youtube.com/shorts/${VIDEO}`), VIDEO);
  assert.equal(p.parseVideoId(`https://studio.youtube.com/video/${VIDEO}/edit`), VIDEO);
  assert.equal(p.parseVideoId(`https://studio.youtube.com/video/${VIDEO}x/edit`), null);
  assert.equal(p.parseVideoId('https://example.com/watch?v=AbC123xyz_-'), null);
  assert.equal(p.parseVideoId('corto'), null);
  assert.equal(p.parseVideoId(''), null);
});

test('parseDuracionISO pasa la duración de YouTube a segundos', () => {
  assert.equal(p.parseDuracionISO('PT13M31S'), 811);
  assert.equal(p.parseDuracionISO('PT1H2M3S'), 3723);
  assert.equal(p.parseDuracionISO('P1DT1S'), 86401);
  assert.equal(p.parseDuracionISO('P0D'), 0);
  assert.equal(p.parseDuracionISO('13:31'), null);
});

// ─── Borrador ─────────────────────────────────────────────────────────────────

test('leerBorrador separa las secciones y tolera CRLF y tildes', () => {
  const b = p.leerBorrador(borradorMd({ etiquetas: 'ia, claude code\nautomatización', miniatura: 'imagenes/x/mini.png' }));
  assert.equal(b.titulo, 'Sistema operativo de IA, capa por capa');
  assert.ok(b.descripcion.startsWith(LLAMADO_UNO));
  assert.ok(b.descripcion.endsWith('04:05 Contexto'));
  assert.deepEqual(b.etiquetas, ['ia', 'claude code', 'automatización']);
  assert.equal(b.miniatura, 'imagenes/x/mini.png');
  assert.ok(b.comentario.includes(URL_REC));
  assert.ok(!b.descripcion.includes('\r'));
});

test('parseSecciones ignora un ## dentro de un bloque de código y marca las repetidas', () => {
  const md = '## Título\nUno\n```\n## No es sección\n```\n## Título\nDos';
  const s = p.parseSecciones(md);
  assert.equal(s.secciones.titulo, 'Dos');
  assert.deepEqual(s.repetidas, ['Título']);
  const conBloque = p.parseSecciones('## Descripción\n```\n## adentro\n```');
  assert.ok(conBloque.secciones.descripcion.includes('## adentro'));
});

test('sin Etiquetas ni Miniatura quedan en null', () => {
  const b = p.leerBorrador(borradorMd());
  assert.equal(b.etiquetas, null);
  assert.equal(b.miniatura, null);
});

// ─── Límites ──────────────────────────────────────────────────────────────────

test('largoEtiquetas cuenta como YouTube: comillas por espacio y comas', () => {
  assert.equal(p.largoEtiquetas(['Foo-Baz']), 7);
  assert.equal(p.largoEtiquetas(['Foo Baz']), 9);
  assert.equal(p.largoEtiquetas(['a', 'b']), 3);
  assert.equal(p.largoEtiquetas([]), 0);
});

// ─── Capítulos ────────────────────────────────────────────────────────────────

test('validarCapitulos acepta capítulos válidos en el formato del canal', () => {
  const r = p.validarCapitulos(CAPITULOS, { duracionSeg: 811 });
  assert.deepEqual(r.errores, []);
  assert.deepEqual(r.avisos, []);
  assert.equal(r.capitulos.length, 4);
  assert.equal(r.capitulos[3].segundos, 245);
});

test('validarCapitulos frena las reglas de YouTube', () => {
  const noCero = p.validarCapitulos('00:05 A\n01:00 B\n02:00 C', { duracionSeg: 300 });
  assert.match(noCero.errores.join(), /00:00/);

  const pocos = p.validarCapitulos('00:00 A\n01:00 B', { duracionSeg: 300 });
  assert.match(pocos.errores.join(), /3 como mínimo/);

  const desorden = p.validarCapitulos('00:00 A\n02:00 B\n01:00 C', { duracionSeg: 300 });
  assert.match(desorden.errores.join(), /fuera de orden/);

  const corto = p.validarCapitulos('00:00 A\n00:05 B\n01:00 C', { duracionSeg: 300 });
  assert.match(corto.errores.join(), /dura 5 s/);

  const pasado = p.validarCapitulos('00:00 A\n01:00 B\n05:00 C', { duracionSeg: 300 });
  assert.match(pasado.errores.join(), /después del final/);

  const ultimoCorto = p.validarCapitulos('00:00 A\n01:00 B\n04:55 C', { duracionSeg: 300 });
  assert.match(ultimoCorto.errores.join(), /último capítulo/);

  const ninguno = p.validarCapitulos('Sin tiempos\n[PENDIENTE: minuto] A', { duracionSeg: 300 });
  assert.match(ninguno.errores.join(), /No hay capítulos/);
});

test('validarCapitulos avisa el formato y el encabezado, sin bloquear', () => {
  const r = p.validarCapitulos('0:00 A\n1:00 B\n2:00 C', { duracionSeg: 300 });
  assert.deepEqual(r.errores, []);
  assert.match(r.avisos.join(), /Capítulos/);
  assert.match(r.avisos.join(), /MM:SS/);
});

test('formatoTiempo usa MM:SS con cero adelante, y horas cuando hace falta', () => {
  assert.equal(p.formatoTiempo(0), '00:00');
  assert.equal(p.formatoTiempo(754), '12:34');
  assert.equal(p.formatoTiempo(3754), '1:02:34');
  assert.equal(p.formatoTiempo(65, true), '0:01:05');
});

// ─── Links ────────────────────────────────────────────────────────────────────

test('validarEnlaces acepta la respuesta del contrato y la ordena por posición', () => {
  const r = p.validarEnlaces(respuestaApi(), VIDEO, OPC);
  assert.deepEqual(r.errores, []);
  assert.deepEqual(r.links.map((l) => l.destination), ['uno-a-uno', 'recursos']);
});

test('validarEnlaces frena la campaign en minúsculas, un destino faltante y un llamado vacío', () => {
  const minusculas = respuestaApi();
  minusculas.links[0].url = URL_REC.replace(VIDEO, VIDEO.toLowerCase());
  assert.match(p.validarEnlaces(minusculas, VIDEO, OPC).errores.join(), /utm_campaign/);

  const sinUno = respuestaApi();
  sinUno.links = sinUno.links.filter((l) => l.destination !== 'uno-a-uno');
  assert.match(p.validarEnlaces(sinUno, VIDEO, OPC).errores.join(), /"uno-a-uno"/);

  const sinLlamado = respuestaApi();
  sinLlamado.links[1].call_to_action = '';
  assert.match(p.validarEnlaces(sinLlamado, VIDEO, OPC).errores.join(), /no tiene llamado/);

  const otroVideo = respuestaApi({ video: { video_id: 'ZZZZZZZZZZZ' } });
  assert.match(p.validarEnlaces(otroVideo, VIDEO, OPC).errores.join(), /ZZZZZZZZZZZ/);

  const contenidoCruzado = respuestaApi();
  contenidoCruzado.links[0].url = URL_UNO;
  assert.match(p.validarEnlaces(contenidoCruzado, VIDEO, OPC).errores.join(), /clave del destino/);
});

test('bloqueLinks pone el llamado y la URL en la misma línea, por posición', () => {
  assert.equal(p.bloqueLinks(ENLACES), `${LLAMADO_UNO} ${URL_UNO}\n\n${LLAMADO_REC} ${URL_REC}`);
});

test('validarLinks rechaza un link escrito a mano y uno que falta', () => {
  const aMano = `${LLAMADO_UNO} https://ejemplo.com?utm_source=youtube&utm_campaign=${VIDEO}`;
  const r = p.validarLinks(aMano, { videoId: VIDEO, enlaces: ENLACES, opciones: OPC, donde: 'la descripción' });
  assert.match(r.errores.join('\n'), /utm_medium/);
  assert.match(r.errores.join('\n'), /no salió del generador/);
  assert.match(r.errores.join('\n'), /"recursos"/);
});

test('validarLinks ignora los links que no son propios', () => {
  const r = p.validarLinks(descripcion(), { videoId: VIDEO, enlaces: ENLACES, opciones: OPC });
  assert.deepEqual(r.errores, []);
  assert.equal(r.links.length, 2);
});

test('validarLinks sin enlaces.json bloquea', () => {
  const r = p.validarLinks(descripcion(), { videoId: VIDEO, enlaces: null, opciones: OPC, donde: 'la descripción' });
  assert.match(r.errores.join(), /enlaces\.json/);
});

test('sin destinos en config.json, una descripción sin links propios no bloquea', () => {
  const sinLinks = 'Una descripción sin links.\n\nCapítulos\n00:00 A\n01:00 B\n02:00 C';
  const r = p.validarLinks(sinLinks, { videoId: VIDEO, enlaces: null, opciones: p.opcionesDeConfig({}) });
  assert.deepEqual(r.errores, []);
});

test('opcionesDeConfig arma los destinos, los dominios y el idioma', () => {
  assert.deepEqual(OPC.requeridos, ['uno-a-uno', 'recursos']);
  assert.deepEqual(OPC.dominios, ['ejemplo.com', 'recursos.ejemplo.com']);
  assert.deepEqual(OPC.utmFijos, { utm_source: 'youtube', utm_medium: 'video' });
  assert.equal(OPC.idioma, 'es');
  const vacio = p.opcionesDeConfig({});
  assert.deepEqual(vacio.requeridos, []);
  assert.deepEqual(vacio.dominios, []);
});

test('esLinkPropio reconoce los dominios propios y cualquier link con UTM', () => {
  assert.equal(p.esLinkPropio('https://www.ejemplo.com/x', OPC.dominios), true);
  assert.equal(p.esLinkPropio('https://blog.recursos.ejemplo.com/', OPC.dominios), true);
  assert.equal(p.esLinkPropio('https://otro.com/?utm_source=x', OPC.dominios), true);
  assert.equal(p.esLinkPropio('https://www.instagram.com/mi.cuenta/', OPC.dominios), false);
  assert.equal(p.esLinkPropio('https://noejemplo.com/', OPC.dominios), false);
});

// ─── Borrador completo ────────────────────────────────────────────────────────

test('validarBorrador deja pasar un borrador completo', () => {
  const b = p.leerBorrador(borradorMd({ etiquetas: 'ia, claude code' }));
  const v = p.validarBorrador(b, { videoId: VIDEO, enlaces: ENLACES, duracionSeg: 811, opciones: OPC });
  assert.deepEqual(v.metadatos.errores, []);
  assert.deepEqual(v.comentario.errores, []);
  assert.deepEqual(v.miniatura.errores, []);
});

test('validarBorrador frena un [PENDIENTE] en lo que va a YouTube, no en las notas para Studio', () => {
  const desc = descripcion().replace(URL_REC, '[PENDIENTE: links del generador]');
  const b = p.leerBorrador(borradorMd({ desc }));
  const v = p.validarBorrador(b, { videoId: VIDEO, enlaces: ENLACES, duracionSeg: 811, opciones: OPC });
  assert.match(v.metadatos.errores.join('\n'), /PENDIENTE: links del generador/);
  assert.deepEqual(v.comentario.errores, []);
});

test('validarBorrador frena los límites del título, la descripción y las etiquetas', () => {
  const largo = p.leerBorrador(borradorMd({ titulo: 'x'.repeat(101) }));
  assert.match(p.validarBorrador(largo, { videoId: VIDEO, enlaces: ENLACES, duracionSeg: 811, opciones: OPC }).metadatos.errores.join(), /101 caracteres/);

  // 1300 emojis son 1300 caracteres pero 5200 bytes: el límite es en bytes.
  const pesada = p.leerBorrador(borradorMd({ desc: descripcion('🚀'.repeat(1300)) }));
  assert.match(p.validarBorrador(pesada, { videoId: VIDEO, enlaces: ENLACES, duracionSeg: 811, opciones: OPC }).metadatos.errores.join(), /bytes/);

  const flechas = p.leerBorrador(borradorMd({ titulo: 'IA -> negocio <3' }));
  assert.match(p.validarBorrador(flechas, { videoId: VIDEO, enlaces: ENLACES, duracionSeg: 811, opciones: OPC }).metadatos.errores.join(), /< o >/);

  const etiquetas = p.leerBorrador(borradorMd({ etiquetas: Array.from({ length: 60 }, (_, i) => `etiqueta ${i}`).join(', ') }));
  assert.match(p.validarBorrador(etiquetas, { videoId: VIDEO, enlaces: ENLACES, duracionSeg: 811, opciones: OPC }).metadatos.errores.join(), /etiquetas suman/);
});

test('sin "## Título" no bloquea y se conserva el título del video', () => {
  const md = borradorMd().replace(/## Título\r\n.*\r\n/, '');
  const b = p.leerBorrador(md);
  assert.equal(b.titulo, null);
  const v = p.validarBorrador(b, { videoId: VIDEO, enlaces: ENLACES, duracionSeg: 811, opciones: OPC });
  assert.deepEqual(v.metadatos.errores, []);
  assert.match(v.metadatos.avisos.join(), /se conserva el título/);
  const s = p.armarSnippet({ title: 'El de Studio', categoryId: '28', defaultLanguage: 'es' }, b, OPC.idioma);
  assert.equal(s.title, 'El de Studio');
});

test('validarBorrador sin comentario bloquea solo el comentario', () => {
  const md = borradorMd().replace(/## Comentario fijado[\s\S]*?## Lista/, '## Lista');
  const v = p.validarBorrador(p.leerBorrador(md), { videoId: VIDEO, enlaces: ENLACES, duracionSeg: 811, opciones: OPC });
  assert.deepEqual(v.metadatos.errores, []);
  assert.match(v.comentario.errores.join(), /Comentario fijado/);
});

// ─── Snippet ──────────────────────────────────────────────────────────────────

test('armarSnippet reenvía lo que no cambia y nunca lleva status', () => {
  const actual = { title: 'Subido', description: '', categoryId: '28', tags: ['viejo'], defaultLanguage: 'es', defaultAudioLanguage: 'en-US' };
  const s = p.armarSnippet(actual, { titulo: 'Nuevo', descripcion: 'D', etiquetas: null });
  assert.deepEqual(s, { title: 'Nuevo', description: 'D', categoryId: '28', tags: ['viejo'], defaultLanguage: 'es', defaultAudioLanguage: 'es' });
  assert.ok(!('status' in s) && !('privacyStatus' in s));

  const conEtiquetas = p.armarSnippet(actual, { titulo: 'Nuevo', descripcion: 'D', etiquetas: ['ia'] });
  assert.deepEqual(conEtiquetas.tags, ['ia']);

  const sinIdioma = p.armarSnippet({ categoryId: '22' }, { titulo: 'T', descripcion: 'D', etiquetas: null });
  assert.equal(sinIdioma.defaultLanguage, 'es');
  assert.equal(sinIdioma.defaultAudioLanguage, 'es');
  assert.ok(!('tags' in sinIdioma));

  const otroIdioma = p.armarSnippet({ categoryId: '22' }, { titulo: 'T', descripcion: 'D', etiquetas: null }, 'pt');
  assert.equal(otroIdioma.defaultLanguage, 'pt');
});

test('diffSnippet lista solo los campos que cambian', () => {
  const actual = { title: 'A', description: 'D', categoryId: '28', tags: ['x'], defaultLanguage: 'es', defaultAudioLanguage: 'es' };
  const nuevo = { ...actual, title: 'B', tags: ['x', 'y'] };
  assert.deepEqual(p.diffSnippet(actual, nuevo).map((c) => c.campo), ['title', 'tags']);
  assert.deepEqual(p.diffSnippet(actual, { ...actual }), []);
});

// ─── Tarjetas ─────────────────────────────────────────────────────────────────

test('buscarMencionesDeVideos encuentra dónde se nombra otro video', () => {
  const segmentos = [
    { inicio: 0, texto: 'Buenas, bienvenidos a otro video del canal.' },
    { inicio: 12, texto: 'Hay un montón de videos hablando del tema.' },
    { inicio: 29, texto: 'Fijate que acá arriba dice datos de ejemplo.' },
    { inicio: 44, texto: 'En este video te muestro las cinco capas.' },
    { inicio: 131, texto: 'Si querés ver esto a detalle, déjamelo en los comentarios y hacemos un video.' },
    { inicio: 300, texto: 'Te dejo acá este otro video donde lo explico.' },
    { inicio: 1069, texto: 'Después vamos a ver en otro vídeo el detalle completo.' },
    { inicio: 1536, texto: 'Nos vemos en un próximo video.' },
  ];
  assert.deepEqual(
    p.buscarMencionesDeVideos(segmentos).map((m) => m.tiempo),
    ['02:11', '05:00', '17:49', '25:36']
  );
  assert.deepEqual(p.buscarMencionesDeVideos([]), []);
});

// ─── Comentario ───────────────────────────────────────────────────────────────

test('buscarComentarioIgual encuentra el del canal con el mismo texto', () => {
  const hilo = (id, autor, texto) => ({
    id,
    snippet: { topLevelComment: { id: `c-${id}`, snippet: { authorChannelId: { value: autor }, textOriginal: texto } } },
  });
  const hilos = [hilo('1', 'UCotro', 'Hola  \r\nmundo'), hilo('2', 'UCcanal', 'Hola\nmundo  ')];
  assert.equal(p.buscarComentarioIgual(hilos, 'Hola\nmundo', 'UCcanal'), 'c-2');
  assert.equal(p.buscarComentarioIgual(hilos, 'Otro texto', 'UCcanal'), null);
  assert.equal(p.buscarComentarioIgual([], 'Hola', 'UCcanal'), null);
});
