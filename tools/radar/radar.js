// radar.js — los outliers de YouTube a la vista, calculados en tu navegador.
//
// Radar hace la cuenta acá, con lo que YouTube ya te muestra (sin servidor, sin clave y sin cuenta):
//   · vistas por hora = vistas / horas desde que salió
//   · el múltiplo = el video contra los 15 videos del canal más cercanos en el tiempo, ajustado por edad
//   · interacción = (me gusta + comentarios) / vistas
// Lo que no puede saber: el historial de vistas de cada video y el volumen de búsqueda de cada palabra.
// Esos números no están en YouTube.

const VERSION = (() => { try { return chrome.runtime.getManifest().version; } catch (e) { return "?"; } })();
// La vara del OUTLIER (los paneles cuentan y listan desde acá): más de 3 veces la media del canal.
const VARA = 3;
const MIN_VISTAS = 5000;    // abajo de esto el múltiplo no se mide: un 100x de 900 vistas no sirve
// 🔴 EL COLOR SUBE CON EL MÚLTIPLO: desde 2x va subiendo el color hasta el rojo de 10x o más. Desde dónde arranca cada color: 2x azul · 3x violeta
//    · 5x magenta · 10x rojo (los colores, en radar.css). Abajo de 2x, sin color y apagado.
const NIVELES = [2, VARA, 5, 10];
const TRAMOS = ["", "azul: de 2x a 3x", "violeta: de 3x a 5x", "magenta: de 5x a 10x", "rojo: 10x o más"];

document.documentElement.dataset.radar = VERSION;

// ── 1. Formatos ───────────────────────────────────────────────────────────────────────────
const NF = new Intl.NumberFormat("es-AR");
const entero = (n) => NF.format(Math.round(n));
function decimal(x) {
  return (Math.abs(x) >= 100 ? Math.round(x) : Math.round(x * 10) / 10).toLocaleString("es-AR");
}
function compacto(n) {
  if (n === null || n === undefined || !isFinite(n)) return "—";
  const a = Math.abs(n);
  if (a >= 1e9) return decimal(n / 1e9) + " mil M";
  if (a >= 1e6) return decimal(n / 1e6) + " M";
  if (a >= 1e4) return decimal(n / 1e3) + " k";
  return entero(n);
}
function fx(n) { return n >= 100 ? ">100x" : decimal(n) + "x"; }
// El color se decide con el número QUE SE VE: un 9,96 se lee «10x» y va en rojo; un 9,94 se lee «9,9x» y no.
// 0 = sin color · 1 azul · 2 violeta · 3 magenta · 4 rojo.
function nivel(n, vistas) {
  if (n === null || n === undefined || !(vistas >= MIN_VISTAS)) return 0;
  const leido = Math.round(n * 10) / 10;
  return NIVELES.filter((desde) => leido >= desde).length;
}
// Outlier = desde VARA (el violeta para arriba).
function pasa(n, vistas) { return nivel(n, vistas) >= 2; }
const color = (k) => (k ? ` rd-color rd-n${k}` : "");
const plural = (n, uno, varios) => `${n} ${n === 1 ? uno : varios}`;
function hace(h) {
  if (h < 1) return "hace menos de una hora";
  if (h < 48) return "hace " + plural(Math.round(h), "hora", "horas");
  const d = h / 24;
  if (d < 14) return "hace " + plural(Math.round(d), "día", "días");
  if (d < 60) return "hace " + plural(Math.round(d / 7), "semana", "semanas");
  if (d < 730) return "hace " + plural(Math.round(d / 30), "mes", "meses");
  return "hace " + plural(Math.round(d / 365), "año", "años");
}
function duracion(s) {
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), x = s % 60;
  const dos = (n) => String(n).padStart(2, "0");
  return h ? `${h}:${dos(m)}:${dos(x)}` : `${m}:${dos(x)}`;
}
function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

// ── 2. Leer una tarjeta de YouTube (lo mismo que la extensión de Outliers) ─────────────────
// 🔴 Robusta a las DOS estructuras de YouTube: la portada usa el componente nuevo (lockup), con el
//    título en un `h3` y sin `#video-title`. Perseguir las clases de YouTube no sirve: las cambia y
//    la extensión queda muda sin dar error.
function titulo(el) {
  const h = el.querySelector("a#video-title, #video-title-link, h3 a, h3");
  const t = (h?.getAttribute("title") || h?.textContent || "").trim().replace(/\s+/g, " ");
  // Las otras extensiones meten su número ADENTRO del h3 («15.1x Título»): se saca.
  return t.replace(/^[>≥+~]?\s*[\d.,]+\s*x\+?\s*/i, "").trim();
}
// El nombre del canal, para la tarjeta de «Solo outliers»: el link al canal (no el del avatar) y, en los
// relacionados nuevos (que no traen link), la primera fila de metadatos.
function canalNombre(el) {
  for (const a of el.querySelectorAll("a[href^='/@'], a[href^='/channel/'], a[href^='/c/'], a[href^='/user/']")) {
    if (a.closest("ytd-thumbnail, yt-thumbnail-view-model, #avatar, yt-decorated-avatar-view-model, .rd-badge")) continue;
    const t = a.textContent.trim().replace(/\s+/g, " ");
    if (t) return t;
  }
  const t = (el.querySelector("yt-content-metadata-view-model [class*='metadata-row']")?.textContent || "").trim().replace(/\s+/g, " ");
  return t.length < 60 && !RE_EDAD.test(t) && !/vistas|views|visualizaciones/i.test(t) ? t : "";
}

// La edad en HORAS y cuánto se le puede creer: «hace 5 horas» es exacta; «hace 3 días» puede ser
// 60 u 84 horas, y por eso el VPH que sale de ahí lleva «~».
// 🔴 En español corto la «m» es MES y los minutos son «min»: «hace 7 m» con 28.000 vistas no es de
//    hace siete minutos (medido en la extensión de Outliers: la página 1 de un canal dice «hace 5 m»
//    y la siguiente «hace 5 meses»).
function edadDe(texto) {
  const t = String(texto || "").toLowerCase().replace(/\s+/g, " ").trim();
  let m = t.match(/\b(\d+)\s*(seconds?|secs?|minutes?|mins?|hours?|hrs?|days?|weeks?|wks?|months?|mos?|years?|yrs?|s|m|h|d|w|y)\s+ago\b/);
  if (m) {
    const n = +m[1], u = m[2];
    if (/^(s|secs?|seconds?)$/.test(u)) return { h: n / 3600, exacta: true };
    if (/^(m|mins?|minutes?)$/.test(u)) return { h: n / 60, exacta: true };
    if (/^(h|hrs?|hours?)$/.test(u)) return { h: n, exacta: true };
    if (/^(d|days?)$/.test(u)) return { h: n * 24, exacta: false };
    if (/^(w|wks?|weeks?)$/.test(u)) return { h: n * 168, exacta: false };
    if (/^(mos?|months?)$/.test(u)) return { h: n * 720, exacta: false };
    return { h: n * 8760, exacta: false };
  }
  m = t.match(/\bhace\s+(\d+)\s*([a-zñáéíóú]+)/);
  if (m) {
    const n = +m[1], u = m[2];
    if (/^(s|seg|segundos?)$/.test(u)) return { h: n / 3600, exacta: true };
    if (/^(min|minutos?)$/.test(u)) return { h: n / 60, exacta: true };
    if (/^(h|horas?)$/.test(u)) return { h: n, exacta: true };
    if (/^(d|d[ií]as?)$/.test(u)) return { h: n * 24, exacta: false };
    if (/^(sem|semanas?)$/.test(u)) return { h: n * 168, exacta: false };
    if (/^(m|mes|meses)$/.test(u)) return { h: n * 720, exacta: false };
    if (/^(a|años?|anos?)$/.test(u)) return { h: n * 8760, exacta: false };
    return null;
  }
  m = t.match(/(?:^|\s)há\s+(\d+)\s*([a-zçãõáéíóúê]+)/);   // portugués
  if (m) {
    const n = +m[1], u = m[2];
    if (/^(s|seg|segundos?)$/.test(u)) return { h: n / 3600, exacta: true };
    if (/^(min|minutos?)$/.test(u)) return { h: n / 60, exacta: true };
    if (/^(h|horas?)$/.test(u)) return { h: n, exacta: true };
    if (/^(d|dias?)$/.test(u)) return { h: n * 24, exacta: false };
    if (/^(sem|semanas?)$/.test(u)) return { h: n * 168, exacta: false };
    if (/^(m[eê]s|meses)$/.test(u)) return { h: n * 720, exacta: false };
    if (/^(a|anos?)$/.test(u)) return { h: n * 8760, exacta: false };
  }
  return null;
}

// ⚠️ YouTube escribe las vistas de varias formas y cambia sin avisar: «15 k vistas», «1.2M views»,
//    «2,1 mil visualizaciones», o el número solo («164K») al lado de la edad. Y en la tarjeta hay
//    OTROS números que no son vistas: «4K» (la calidad), el «32 VPH» y los suscriptores que pintan otras extensiones.
//    Por eso: primero el número CON la palabra; si no está, el número solo en la fila de la edad.
const RE_VISTAS = /^([\d]+(?:[.,]\d+)?)\s*(k|mil|m|mill\.?|millones|b)?\s*(?:de\s+)?(views?|vistas?|visualizaciones|reproducciones)$/i;
const RE_NUMERO = /^([\d]+(?:[.,]\d+)?)\s*(k|mil|m|mill\.?|millones|b)?$/i;
const RE_EDAD = /\bago\b|\bhace\b/i;

function aNumero(num, suf) {
  let s = num;
  if (!suf && /[.,]\d{3}$/.test(s)) s = s.replace(/[.,]/g, "");   // «15.234» sin sufijo = miles
  else s = s.replace(",", ".");
  let n = parseFloat(s);
  if (isNaN(n)) return null;
  const k = (suf || "").toLowerCase();
  if (k === "k" || k === "mil") n *= 1e3;
  else if (k === "m" || k.startsWith("mill")) n *= 1e6;
  else if (k === "b") n *= 1e9;
  return Math.round(n);
}
// Un número suelto adentro de un texto: «1,2 k comentarios», «1.234 comentarios», «56».
function numeroLibre(texto) {
  const m = String(texto || "").match(/(\d+(?:[.,]\d+)*)\s*(k|mil|m|mill\.?|millones|b)?\b/i);
  return m ? aNumero(m[1], m[2]) : null;
}

// Lo de la miniatura no se lee nunca: ahí van la duración y los números de las otras extensiones.
function hojasPropias(el) {
  return [...el.querySelectorAll("span, div, yt-formatted-string, a")].filter(
    (x) => !x.children.length && !/vidiq|outlier|ol-|rd-/.test(String(x.className || "")) &&
      !x.closest("ytd-thumbnail, yt-thumbnail-view-model, .rd-badge")
  );
}
function vistasEnPantalla(el) {
  const hs = hojasPropias(el);
  for (const x of hs) {
    const t = x.textContent.trim();
    if (/^(no views|sin vistas)$/i.test(t)) return 0;
    const m = t.match(RE_VISTAS);
    if (m) return aNumero(m[1], m[2]);
  }
  for (const x of hs) {
    if (!RE_EDAD.test(x.textContent)) continue;
    const fila = x.parentElement?.parentElement || x.parentElement;
    for (const y of hojasPropias(fila)) {
      const m = y.textContent.trim().match(RE_NUMERO);
      if (m && y !== x) return aNumero(m[1], m[2]);
    }
  }
  return null;
}
// La edad se lee de la fila de metadatos: un título puede decir «hace 3 años» sin ser la fecha.
// Lleva el texto: «Transmitido hace 19 h» es un vivo, y los vivos no están en la pestaña «Videos».
function edadEnPantalla(el) {
  for (const x of hojasPropias(el)) {
    if (x.closest("h3, #video-title, #description-text, .metadata-snippet-container")) continue;
    const t = x.textContent.trim();
    if (t.length > 40) continue;
    const e = edadDe(t);
    if (e) return { ...e, vivo: /transmitid|emitid|streamed|estrenad|premiered/i.test(t) };
  }
  return null;
}
function videoId(el) {
  for (const a of el.querySelectorAll("a[href*='watch?v=']")) {
    const m = (a.getAttribute("href") || "").match(/[?&]v=([\w-]{11})/);
    if (m) return m[1];
  }
  return null;
}
const RE_CANAL = /^\/(@[^/]+|channel\/[\w-]+|c\/[^/]+|user\/[^/]+)/;
// En la página de un canal sus propias tarjetas no traen el link al canal: ahí va la de la página.
function canalPath(el) {
  for (const a of el.querySelectorAll("a[href*='/@'], a[href*='/channel/'], a[href*='/c/'], a[href*='/user/']")) {
    const m = (a.pathname || "").match(RE_CANAL);
    if (m) return m[0];
  }
  const p = location.pathname.match(RE_CANAL);
  return p ? p[0] : null;
}

// 🔴 LAS TARJETAS NUEVAS DE «RELACIONADOS» NO TIENEN LINK AL CANAL (medido el 14/10/2026): el avatar es
//    un botón sin dirección («Ir al canal …») y el nombre es texto. Sin canal no hay múltiplo, y
//    los 40 relacionados de un video salían sin número. El canal sale del oEmbed de YouTube
//    (`author_url`): un pedido de medio kilobyte por video, guardado en memoria.
const canalDeVideo = new Map();     // videoId → "/@canal"
async function canalPorOembed(id) {
  if (canalDeVideo.has(id)) return canalDeVideo.get(id);
  const j = await traer(`${location.origin}/oembed?format=json&url=${encodeURIComponent("https://www.youtube.com/watch?v=" + id)}`,
    { credentials: "omit" }, true);
  let path = null;
  try { path = (new URL(j.author_url).pathname.match(RE_CANAL) || [])[0] || null; } catch (e) { /* sin autor */ }
  canalDeVideo.set(id, path);
  return path;
}

// ── 3. La cuenta del múltiplo (la de la extensión de Outliers 3.0.0) ────────────────────────
//
//      madurez(d) = ln(1 + min(d, 21)) / ln(1 + 21)        1 día ≈ 22% · 7 ≈ 67% · 21+ = 100%
//      múltiplo   = (vistas / madurez(edad)) / referencia
//      referencia = mediana de (vistas / madurez(edad)) de los 15 videos del canal más cercanos
//                   en el tiempo al que se mide (más o menos 7 antes y 7 después)
//
// 🔴 LA REFERENCIA ES EL CANAL DE ESA ÉPOCA, NO EL DE HOY: contra los últimos 15, un canal que creció
//    hunde a sus outliers viejos (un 6,9x daba 1,6x) y uno que se achicó los infla.
// 🔴 La lista sale de la pestaña «Videos» del canal, pedida desde la misma página de YouTube con la
//    sesión de quien mira: 30 largos por pedido, sin Shorts, sin API y sin clave. Se guarda 3 días.
const DREF_DIAS = 21;
const VECINOS = 15;
const MIN_VECINOS = 4;
const TTL_CANAL = 3 * 864e5;
const PAGS = 3;                 // 30 + 3 × 30 = 120 videos hacia atrás

function madurez(d) {
  return Math.log(1 + Math.min(Math.max(d, 1), DREF_DIAS)) / Math.log(1 + DREF_DIAS);
}
function mediana(xs) {
  const s = [...xs].sort((a, b) => a - b);
  const k = s.length >> 1;
  return s.length % 2 ? s[k] : (s[k - 1] + s[k]) / 2;
}
const RE_VISTAS_LISTA = /^([\d]+(?:[.,]\d+)?)\s*(k|mil|m|mill\.?|millones|b)?\s*(?:de\s+)?(?:views?|vistas?|visualizaciones|reproducciones|visualizações)?$/i;
function vistasDe(texto) {
  const t = String(texto || "").trim();
  if (/^(no views|sin vistas|nenhuma visualização)$/i.test(t)) return 0;
  const m = t.match(RE_VISTAS_LISTA);
  return m ? aNumero(m[1], m[2]) : null;
}

// Los pedidos a YouTube: de a dos, con respiro, y frenando 3 minutos si YouTube frena.
// El panel del video pasa adelante de la fila: es lo que estás mirando.
const RED = { MAX: 2, ESPACIO: 250, enVuelo: 0, ultimo: 0, pausaHasta: 0, seguidos: 0, timer: null };
const esperando = [];
function turno(prio) {
  return new Promise((res) => { prio ? esperando.unshift(res) : esperando.push(res); despachar(); });
}
function despachar() {
  if (RED.timer) return;
  while (esperando.length && RED.enVuelo < RED.MAX) {
    const falta = Math.max(RED.pausaHasta, RED.ultimo + RED.ESPACIO) - Date.now();
    if (falta > 0) { RED.timer = setTimeout(() => { RED.timer = null; despachar(); }, falta); return; }
    RED.enVuelo++;
    RED.ultimo = Date.now();
    esperando.shift()();
  }
}
function frenar(motivo) {
  RED.pausaHasta = Date.now() + 3 * 60e3;
  RED.seguidos = 0;
  console.warn(`[Radar] ${motivo}: freno los pedidos 3 minutos`);
}
async function traer(url, opciones, comoJson, prio) {
  await turno(prio);
  try {
    const r = await fetch(url, opciones);
    if (r.status === 429 || r.status === 403 || r.status >= 500) {
      frenar(`YouTube contestó ${r.status}`);
      throw new Error(`HTTP ${r.status}`);
    }
    if (!r.ok) throw new Error(`HTTP ${r.status}`);
    RED.seguidos = 0;
    return comoJson ? await r.json() : await r.text();
  } catch (e) {
    if (e instanceof TypeError && ++RED.seguidos >= 3) frenar("YouTube no contesta");
    throw e;
  } finally {
    RED.enVuelo--;
    despachar();
  }
}

// El objeto JSON que YouTube deja en la página («var ytInitialData = {…};»), contando llaves.
// 🔴 No con una expresión regular perezosa: un «});» adentro de una descripción la corta a la mitad.
function objetoDesde(texto, marcadores) {
  for (const marcador of marcadores) {
    const i = texto.indexOf(marcador);
    if (i < 0) continue;
    const ini = texto.indexOf("{", i + marcador.length);
    if (ini < 0) continue;
    let prof = 0, enStr = false, esc = false;
    for (let k = ini; k < texto.length; k++) {
      const c = texto.charCodeAt(k);
      if (enStr) {
        if (esc) esc = false;
        else if (c === 92) esc = true;          // «\»
        else if (c === 34) enStr = false;       // «"»
        continue;
      }
      if (c === 34) enStr = true;
      else if (c === 123) prof++;               // «{»
      else if (c === 125 && --prof === 0) {     // «}»
        try { return JSON.parse(texto.slice(ini, k + 1)); } catch (e) { break; }
      }
    }
  }
  return null;
}
// 🔴 YOUTUBE ESTÁ PROBANDO OTRO FORMATO (medido el 15/10/2026): a algunos visitantes les manda los datos
//    en un bloque aparte, `<script id="yt-initial-data" type="application/json">{…}</script>`, sin
//    ningún «var ytInitialData». Al que le toca, la página del canal «viene sin datos» y no sale ni un
//    múltiplo, sin dar error. Después del marcador viene el JSON pelado: la misma cuenta de llaves sirve.
const MARCAS_DATA = ["var ytInitialData = ", 'window["ytInitialData"] = ', 'id="yt-initial-data"'];
const MARCAS_PLAYER = ["var ytInitialPlayerResponse = ", 'window["ytInitialPlayerResponse"] = '];

// El primer valor de una clave en todo el objeto, sin recursión (los JSON de YouTube son hondos).
function buscarClave(obj, clave, tope = 400000) {
  const pila = [obj];
  let n = 0;
  while (pila.length && n++ < tope) {
    const o = pila.pop();
    if (!o || typeof o !== "object") continue;
    if (Object.prototype.hasOwnProperty.call(o, clave)) return o[clave];
    for (const k in o) { const v = o[k]; if (v && typeof v === "object") pila.push(v); }
  }
  return undefined;
}
function textosDe(obj, tope = 20000) {
  const out = [], pila = [obj];
  let n = 0;
  while (pila.length && n++ < tope) {
    const o = pila.pop();
    if (typeof o === "string") { out.push(o); continue; }
    if (!o || typeof o !== "object") continue;
    for (const k in o) pila.push(o[k]);
  }
  return out;
}

// La lista de un canal: [id, vistas, días, título] en el orden de la pestaña (lo nuevo primero).
// 🔴 LA PAGINACIÓN VA POR EL «VER MÁS» DE LA GRILLA, NO POR CUALQUIER FICHA: la pestaña trae también
//    los botones «Populares» y «Más antiguos», cada uno con su ficha, y agarrando la última se pedían
//    los MÁS ANTIGUOS (pasó en la extensión de Outliers, 10/10/2026).
function sumarItems(items, reg) {
  let tok = null;
  for (const it of items || []) {
    const L = it.richItemRenderer?.content?.lockupViewModel;
    if (L) {
      if (L.contentType === "LOCKUP_CONTENT_TYPE_VIDEO" && L.contentId) {
        let v = null, d = null;
        for (const fila of L.metadata?.lockupMetadataViewModel?.metadata?.contentMetadataViewModel?.metadataRows || []) {
          for (const p of fila.metadataParts || []) {
            const s = p.text?.content || "";
            const e = edadDe(s);
            if (e) { if (d === null) d = e.h / 24; continue; }
            if (v === null) v = vistasDe(s);
          }
        }
        reg.v.push([L.contentId, v, d, L.metadata?.lockupMetadataViewModel?.title?.content || ""]);
      }
      continue;
    }
    const R = it.richItemRenderer?.content?.videoRenderer || it.gridVideoRenderer;
    if (R?.videoId) {
      const e = edadDe(R.publishedTimeText?.simpleText || "");
      reg.v.push([R.videoId, vistasDe(R.viewCountText?.simpleText || ""), e ? e.h / 24 : null,
        R.title?.runs?.[0]?.text || R.title?.simpleText || ""]);
      continue;
    }
    const c = it.continuationItemRenderer?.continuationEndpoint?.continuationCommand?.token;
    if (c) tok = c;
  }
  reg.tok = tok;
}

async function paginaUno(path) {
  const html = await traer(location.origin + path + "/videos", { credentials: "same-origin" });
  const data = objetoDesde(html, MARCAS_DATA);
  if (!data) throw new Error("la página del canal vino sin datos");
  const tab = (data?.contents?.twoColumnBrowseResultsRenderer?.tabs || []).map((t) => t.tabRenderer).find((t) => t?.selected);
  // 🔴 Si el canal no tiene pestaña «Videos», YouTube devuelve la portada SIN error: se chequea.
  if (!/\/videos$/.test(tab?.endpoint?.commandMetadata?.webCommandMetadata?.url || "")) {
    throw new Error("el canal no tiene pestaña Videos");
  }
  const cm = data.metadata?.channelMetadataRenderer || {};
  const reg = {
    at: Date.now(),
    // Sin la versión del cliente no se pide «ver más»: inventarla es arriesgarse a cualquier respuesta.
    ver: (html.match(/"INNERTUBE_CLIENT_VERSION":"([\d.]+)"/) || [])[1] || null,
    hl: (html.match(/"HL":"([\w-]+)"/) || [])[1] || "en",
    gl: (html.match(/"GL":"([\w-]+)"/) || [])[1] || "US",
    v: [], tok: null, pags: 0,
    nombre: cm.title || "",
    etiquetas: cm.keywords || "",
    // ⚠️ La cabecera trae también la dirección («/@canal/videos»), que dice «videos» y no es un dato, y
    //    los suscriptores DOS veces («30 mil» y, para lectores de pantalla, «30 k»): uno de cada uno.
    cabecera: [/\bvideos?\b/i, /suscriptor|subscriber/i].map((re) =>
      textosDe(data.header).find((s) => s.length < 50 && !/^\/|https?:|youtube\.com/i.test(s) && re.test(s))).filter(Boolean),
  };
  sumarItems(tab.content?.richGridRenderer?.contents, reg);
  return reg;
}

async function continuar(reg) {
  const j = await traer(location.origin + "/youtubei/v1/browse?prettyPrint=false", {
    method: "POST",
    credentials: "same-origin",
    headers: { "Content-Type": "application/json", "X-Youtube-Client-Name": "1", "X-Youtube-Client-Version": reg.ver },
    body: JSON.stringify({ context: { client: { clientName: "WEB", clientVersion: reg.ver, hl: reg.hl, gl: reg.gl } }, continuation: reg.tok }),
  }, true);
  const antes = reg.v.length;
  sumarItems((j.onResponseReceivedActions || []).flatMap((a) => a.appendContinuationItemsAction?.continuationItems || []), reg);
  reg.pags++;
  return reg.v.length > antes;
}

// La copia de cada canal: en memoria y en `chrome.storage.local`, compartida por todas las pestañas.
const memCanal = new Map();
async function leerCanal(path) {
  if (memCanal.has(path)) return memCanal.get(path);
  try {
    const k = "rdc:" + path;
    const g = await chrome.storage.local.get(k);
    if (g[k]) { memCanal.set(path, g[k]); return g[k]; }
  } catch (e) { /* pestaña vieja: se pide de nuevo */ }
  return null;
}
let escrituras = 0;
function guardarCanal(path, reg) {
  memCanal.set(path, reg);
  try { chrome.storage.local.set({ ["rdc:" + path]: reg }).then(podar, () => {}); } catch (e) { /* pestaña vieja */ }
}
function podar() {
  if (++escrituras % 40) return;
  chrome.storage.local.get(null).then((todo) => {
    const ks = Object.keys(todo).filter((k) => k.startsWith("rdc:"));
    if (ks.length <= 600) return;
    ks.sort((a, b) => (todo[a].at || 0) - (todo[b].at || 0));
    return chrome.storage.local.remove(ks.slice(0, ks.length - 400));
  }).catch(() => {});
}

// Las tarjetas de un mismo canal van en fila: una sola pide la página, las otras usan la copia.
const filaCanal = new Map();
function enFila(path, fn) {
  const p = (filaCanal.get(path) || Promise.resolve()).then(fn, fn);
  filaCanal.set(path, p.catch(() => {}));
  return p;
}

async function registroCon(path, id, diasVideo, maxPags) {
  let reg = await leerCanal(path);
  const tiene = (r) => r.v.some((x) => x[0] === id);
  const diasCopia = reg ? (Date.now() - reg.at) / 864e5 : Infinity;
  // Un video MÁS NUEVO que la copia guardada no puede estar en ella: se pide la página 1 de nuevo.
  if (!reg || Date.now() - reg.at > TTL_CANAL || (!tiene(reg) && diasVideo !== null && diasVideo <= diasCopia + 1)) {
    reg = await paginaUno(path);
  }
  for (let intento = 0; intento < 2; intento++) {
    try {
      while (!tiene(reg) && reg.tok && reg.ver && reg.pags < maxPags) if (!(await continuar(reg))) break;
      // Si quedó pegado al final de lo que hay, una página más: sus vecinos más viejos están ahí.
      const i = reg.v.findIndex((x) => x[0] === id);
      if (i >= 0 && reg.v.length - i <= VECINOS / 2 && reg.tok && reg.ver && reg.pags < maxPags + 1) await continuar(reg);
      break;
    } catch (e) {
      // La ficha del «ver más» vence: con una copia de hace días YouTube contesta 400.
      if (intento === 0 && Date.now() - reg.at > 10 * 60e3 && /HTTP 4(0[0-4])/.test(e.message)) {
        reg = await paginaUno(path);
        continue;
      }
      throw e;
    }
  }
  guardarCanal(path, reg);
  return reg;
}

// El canal entero (hasta 120 largos), para su tarjeta.
async function cargarCanal(path, pags) {
  let reg = await leerCanal(path);
  if (!reg || Date.now() - reg.at > TTL_CANAL) reg = await paginaUno(path);
  try {
    while (reg.tok && reg.ver && reg.pags < pags) if (!(await continuar(reg))) break;
  } catch (e) { /* con lo que haya alcanza */ }
  guardarCanal(path, reg);
  return reg;
}

function calcular(reg, id, vistas, dias) {
  const i = reg.v.findIndex((x) => x[0] === id);
  const pasaron = (Date.now() - reg.at) / 864e5;
  if (i < 0) {
    // Si es más NUEVO que el más viejo de la lista y no está, no es que sea viejo: no está en la
    // pestaña «Videos» (un vivo, un estreno o un Short que YouTube muestra como video).
    const masViejo = reg.v.reduce((m, x) => (x[2] !== null && x[2] > m ? x[2] : m), 0) + pasaron;
    if (dias !== null && dias !== undefined && dias < masViejo) return { n: null, motivo: "no está en la pestaña «Videos» del canal (puede ser un vivo o un Short)" };
    return { n: null, motivo: `es más viejo que los últimos ${reg.v.length} videos del canal` };
  }
  const v = vistas ?? reg.v[i][1];
  const d = dias ?? (reg.v[i][2] === null ? null : reg.v[i][2] + pasaron);
  if (!(v > 0) || d === null) return { n: null, motivo: "no pude leer sus vistas o su fecha", error: true };
  // Los vecinos van con las vistas y la edad del día que se pidió la lista: las dos del mismo día.
  const vecinos = reg.v
    .map((x, k) => ({ x, k }))
    .filter((o) => o.k !== i && o.x[1] > 0 && o.x[2] !== null)
    .sort((a, b) => Math.abs(a.k - i) - Math.abs(b.k - i))
    .slice(0, VECINOS);
  if (vecinos.length < MIN_VECINOS) return { n: null, motivo: "el canal tiene muy pocos videos largos" };
  const ref = mediana(vecinos.map((o) => o.x[1] / madurez(o.x[2])));
  if (!(ref > 0)) return { n: null, motivo: "el canal no tiene vistas para comparar" };
  return { n: v / madurez(d) / ref, vecinos: vecinos.length, ref };
}

// `error: true` = no se pudo medir por una falla (y no porque el video no da): esa tarjeta no se apaga.
const propios = new Map();   // videoId → { n, vecinos } | { n: null, motivo, error? }
const midiendo = new Set();
function medir(id, path, vistas, dias) {
  if (propios.has(id) || midiendo.has(id)) return;
  midiendo.add(id);
  (path ? Promise.resolve(path) : canalPorOembed(id))
    .then((canal) => {
      if (!canal) { propios.set(id, { n: null, motivo: "no encontré su canal", error: true }); return; }
      return enFila(canal, async () => {
        const reg = await registroCon(canal, id, dias, PAGS);
        propios.set(id, calcular(reg, id, vistas, dias));
      });
    })
    .catch((e) => {
      if (!extensionViva()) return;
      if (Date.now() < RED.pausaHasta) return;   // YouTube frenó: se reintenta cuando pase la pausa
      propios.set(id, { n: null, motivo: `no pude leer el canal (${e.message})`, error: true });
    })
    .finally(() => { midiendo.delete(id); programarBarrido(); });
}

// Solo se mide lo que está en pantalla o por entrar: lo de abajo se mide cuando llegás.
function cerca(el) {
  const r = el.getBoundingClientRect();
  return r.height > 0 && r.bottom > -400 && r.top < innerHeight * 2.5;
}

// ── 4. El número de cada miniatura ────────────────────────────────────────────────────────
const HOSTS = ["a#thumbnail", "yt-thumbnail-view-model", "a[class*='ContentImage']", "a[class*='content-image']", "ytd-thumbnail"];
function miniatura(el) {
  for (const s of HOSTS) { const h = el.querySelector(s); if (h) return h; }
  return null;
}
// Las esquinas del recuadro, copiadas de la miniatura: cambian entre el inicio, la búsqueda y los
// relacionados, y el redondeo lo lleva el contenedor de la imagen, no siempre la caja de afuera.
function esquinas(host) {
  for (let x = host.querySelector("img"); x && x !== host.parentElement; x = x.parentElement) {
    const r = getComputedStyle(x).borderTopLeftRadius;
    if (r && r !== "0px") return r;
  }
  return "12px";
}
// El recuadro es lo que se ve de lejos, bajando rápido: la píldora sola queda chica. Del color del
// nivel, y más grueso cuanto más alto (radar.css).
function marcar(host, k) {
  let m = host.querySelector(":scope > .rd-marco");
  if (!k) { m?.remove(); return; }
  if (!m) { m = document.createElement("span"); host.appendChild(m); }
  m.className = "rd-marco" + color(k);
  m.style.borderRadius = esquinas(host);
}
function pintarBadge(el, { vistas, edad, vph, p, id }) {
  const host = miniatura(el);
  if (!host) return;
  host.classList.add("rd-host");
  let b = host.querySelector(":scope > .rd-badge");
  if (!b) { b = document.createElement("span"); host.appendChild(b); }
  const k = nivel(p?.n, vistas);
  b.className = "rd-badge" + color(k);
  marcar(host, k);
  const vtxt = vph === null ? "" : vph < 1 ? "<1/h" : `${edad && !edad.exacta ? "~" : ""}${compacto(vph)}/h`;
  const mtxt = p && p.n !== null ? fx(p.n) : midiendo.has(id) ? "…" : "";
  // El múltiplo va primero y grande, que es lo que se mira; las vistas por hora, al lado y chicas.
  b.innerHTML = (mtxt ? `<b class="rd-m">${mtxt}</b>` : "") + (vtxt ? `<span class="rd-v">${vtxt}</span>` : "");
  b.title = [
    `${entero(vistas)} vistas${edad ? " · " + hace(edad.h) : ""}`,
    vph === null ? "" : vph < 1 ? "Menos de una vista por hora en promedio desde que salió"
      : `${entero(vph)} vistas por hora en promedio desde que salió${edad && !edad.exacta ? " (aproximado: acá YouTube da la edad en días)" : ""}`,
    p && p.n !== null ? `${fx(p.n)}: contra ${p.vecinos} videos del canal de esa época, ajustado por edad${k ? ` (${TRAMOS[k]})` : ""}`
      : p ? `Sin múltiplo: ${p.motivo}`
      : vistas < MIN_VISTAS ? `El múltiplo no se mide abajo de ${entero(MIN_VISTAS)} vistas` : "",
  ].filter(Boolean).join("\n");
  b.hidden = !b.innerHTML;
}

const SEL = "ytd-rich-item-renderer, ytd-video-renderer, ytd-grid-video-renderer, ytd-compact-video-renderer, yt-lockup-view-model";
// Los Shorts de la búsqueda vienen en su propia fila, fuera de las tarjetas de arriba.
const SEL_SHORTS = "ytm-shorts-lockup-view-model-v2, ytm-shorts-lockup-view-model";

// 🔴 LO QUE NO TIENE COLOR SE APAGA, y vuelve entero con el mouse encima. Se apaga lo que se midió y no
//    llegó a 2x, lo que no se puede medir (menos de 5.000 vistas, un vivo, un Short, un video más viejo
//    que la lista del canal) y lo que se está midiendo: así arranca oscuro y el outlier se prende.
//    ⚠️ Lo que tiene color NUNCA va apagado: el apagado es en blanco y negro y le borraría el color.
// ⛔ NO se apaga lo que no se midió por una FALLA (`error`) ni mientras YouTube tiene frenados los
//    pedidos: con todo oscuro y ningún rojo parece que no hay outliers, y es la falla muda que ya le pasó
//    a la extensión de Outliers (se apagaba todo por un error y él creía que no detectaba nada).
function vaApagada(p, vistas) {
  if (nivel(p?.n, vistas) > 0) return false;
  if (p === undefined) return vistas < MIN_VISTAS || Date.now() >= RED.pausaHasta;
  return !p.error;
}
function apagar(el, si) { el.classList.toggle("rd-apagado", si); }

function una(el) {
  // El lockup nuevo vive ADENTRO de las tarjetas viejas: si tiene una tarjeta afuera, la mide esa.
  if (el.tagName === "YT-LOCKUP-VIEW-MODEL" && el.parentElement?.closest(SEL)) return;
  if (el.querySelector("a[href*='/shorts/']")) { apagar(el, true); return; }   // los Shorts son otro juego
  const id = videoId(el);
  if (!id) { apagar(el, false); return; }
  const vistas = vistasEnPantalla(el);
  // Vivos, listas, mixes: no hay vistas que dividir. ⚠️ Tampoco se apagan: si YouTube cambia cómo
  // escribe las vistas, apagar lo que no se lee dejaría la pantalla entera a oscuras sin avisar.
  if (vistas === null) { apagar(el, false); return; }
  const edad = edadEnPantalla(el);
  const vph = edad ? vistas / Math.max(edad.h, 1) : null;
  if (!propios.has(id) && edad?.vivo) {
    propios.set(id, { n: null, motivo: "es un vivo: los vivos no están en la pestaña «Videos» del canal" });
  } else if (!propios.has(id) && vistas >= MIN_VISTAS && (soloActivo() ? seVe(el) : cerca(el))) {
    // Sin link al canal en la tarjeta (relacionados), el canal sale del oEmbed adentro de `medir`.
    // Con «Solo outliers» se mide TODO lo cargado: la página está tapada y no hay «cerca de la pantalla».
    medir(id, canalPath(el), vistas, edad ? edad.h / 24 : null);
  }
  const p = propios.get(id);
  apagar(el, vaApagada(p, vistas));   // en cada barrido: YouTube reusa la tarjeta para otro video
  // 🔴 Se recuerda QUÉ VIDEO se pintó, no la tarjeta: YouTube reusa las cajas y cambia el video de
  //    adentro (lo mismo que le pasó a la extensión de Outliers con un WeakSet).
  const firma = `${id}|${vistas}|${vph === null ? "-" : Math.round(vph)}|${p === undefined ? (midiendo.has(id) ? "…" : "-") : p.n === null ? "x" : fx(p.n)}`;
  if (el.dataset.rd !== firma || !miniatura(el)?.querySelector(":scope > .rd-badge")) {
    pintarBadge(el, { vistas, edad, vph, p, id });
    el.dataset.rd = firma;
  }
  if (location.pathname === "/results") busq.items.set(id, { id, t: titulo(el), vistas, edad, p });
  if (soloActivo() && seVe(el)) vistos.set(id, { id, t: titulo(el), canal: canalNombre(el), vistas, edad, vph });
}

// ── 5. El panel del video ─────────────────────────────────────────────────────────────────
const CATEGORIAS = {
  "Film & Animation": "Cine y animación", "Autos & Vehicles": "Autos y vehículos", "Music": "Música",
  "Pets & Animals": "Mascotas y animales", "Sports": "Deportes", "Travel & Events": "Viajes y eventos",
  "Gaming": "Videojuegos", "People & Blogs": "Personas y blogs", "Comedy": "Comedia",
  "Entertainment": "Entretenimiento", "News & Politics": "Noticias y política",
  "Howto & Style": "Instructivos y estilo", "Education": "Educación",
  "Science & Technology": "Ciencia y tecnología", "Nonprofits & Activism": "ONG y activismo",
};

const vid = { id: null, datos: null, error: null, p: undefined, historial: null, comDom: null, ver: 0 };

// Los me gusta exactos. 🔴 Hoy vienen en el player: `microformat.playerMicroformatRenderer.likeCount`
// (medido el 14/10/2026: «26» en un video; `likeCountIfIndifferentNumber` ya no existe y la
// 0.1.0 no mostraba ni uno). Si un día se va, quedan el número viejo y el texto del botón
// («poner Me gusta en este video, al igual que 26 personas más»).
function likesDe(data, mf) {
  if (mf?.likeCount !== undefined && mf.likeCount !== "" && !isNaN(+mf.likeCount)) return +mf.likeCount;
  const n = buscarClave(data, "likeCountIfIndifferentNumber");
  if (n !== undefined && !isNaN(+n)) return +n;
  for (const s of textosDe(data, 200000)) {
    const m = s.match(/(?:along with|junto con|junto com|al igual que)\s+([\d.,]+)\s/i);
    if (m) return aNumero(m[1].replace(/[.,](?=\d{3}\b)/g, ""), null);
  }
  return null;
}
// Los comentarios: la cabecera del panel de comentarios trae el total, a veces redondeado («1,2 k»).
// El exacto aparece abajo del video cuando YouTube carga los comentarios (ver `comentariosDelDom`).
function comentariosDe(data) {
  for (const p of data?.engagementPanels || []) {
    const r = p.engagementPanelSectionListRenderer;
    if (!r || !/comment/i.test(r.panelIdentifier || "")) continue;
    const t = (r.header?.engagementPanelTitleHeaderRenderer?.contextualInfo?.runs || []).map((x) => x.text).join("");
    const n = numeroLibre(t);
    if (n !== null) return { n, exacto: !/[a-z]/i.test(t) };
  }
  return null;
}

function leerVideo(html, id) {
  const pr = objetoDesde(html, MARCAS_PLAYER);
  const data = objetoDesde(html, MARCAS_DATA) || {};
  if (!pr?.videoDetails) throw new Error("la página del video vino sin datos");
  const vd = pr.videoDetails, mf = pr.microformat?.playerMicroformatRenderer || {};
  if (vd.videoId && vd.videoId !== id) throw new Error("YouTube devolvió otro video");
  const fechaTxt = mf.liveBroadcastDetails?.startTimestamp || mf.publishDate || mf.uploadDate || "";
  const conHora = /T\d{2}:\d{2}/.test(fechaTxt);
  const fecha = fechaTxt ? new Date(conHora ? fechaTxt : fechaTxt + "T12:00:00") : null;
  const owner = buscarClave(data, "videoOwnerRenderer");
  const base = owner?.navigationEndpoint?.browseEndpoint?.canonicalBaseUrl || (vd.channelId ? "/channel/" + vd.channelId : "");
  const sc = owner?.subscriberCountText;
  return {
    id,
    titulo: vd.title || "",
    canal: vd.author || "",
    path: (base.match(RE_CANAL) || [])[0] || null,
    subs: sc?.simpleText || (sc?.runs || []).map((r) => r.text).join("") || "",
    vistas: +vd.viewCount || 0,
    fecha: fecha && !isNaN(fecha) ? fecha : null,
    conHora,
    likes: likesDe(data, mf),
    comentarios: comentariosDe(data),
    duracion: +vd.lengthSeconds || 0,
    etiquetas: Array.isArray(vd.keywords) ? vd.keywords : [],
    descripcion: vd.shortDescription || "",
    categoria: CATEGORIAS[mf.category] || mf.category || "",
    vivo: !!vd.isLive,
  };
}

async function historialDe(id) {
  try { const k = "rdh:" + id; const g = await chrome.storage.local.get(k); return g[k] || []; } catch (e) { return []; }
}
// Una muestra [cuándo, vistas] cada vez que abrís el video (como mucho una cada 10 minutos): con
// dos, sale cuántas vistas sumó desde tu última visita. Es TU historial.
function guardarMuestra(id, vistas, previas) {
  const ahora = Date.now();
  const lista = previas.filter((m) => ahora - m[0] < 30 * 864e5);
  if (lista.length && ahora - lista[lista.length - 1][0] < 10 * 60e3) return;
  lista.push([ahora, vistas]);
  while (lista.length > 12) lista.shift();
  try { chrome.storage.local.set({ ["rdh:" + id]: lista }); } catch (e) { /* pestaña vieja */ }
}
function desdeTuVisita(previas, vistas) {
  const ahora = Date.now();
  const m = previas.filter((x) => ahora - x[0] >= 30 * 60e3 && ahora - x[0] <= 7 * 864e5).pop();
  if (!m) return null;
  const h = (ahora - m[0]) / 36e5;
  return { desde: m[0], h, suma: vistas - m[1], porHora: (vistas - m[1]) / h };
}

async function cargarVideo(id) {
  Object.assign(vid, { id, datos: null, error: null, p: undefined, historial: null, comDom: null });
  vid.ver++;
  renderVideo();
  try {
    const html = await traer(`${location.origin}/watch?v=${id}`, { credentials: "same-origin" }, false, true);
    if (vid.id !== id) return;
    const d = leerVideo(html, id);
    const previas = await historialDe(id);
    if (vid.id !== id) return;
    vid.datos = d;
    vid.historial = desdeTuVisita(previas, d.vistas);
    guardarMuestra(id, d.vistas, previas);
    vid.ver++;
    renderVideo();
    if (!d.path || !d.fecha) { vid.p = { n: null, motivo: "no encontré el canal o la fecha" }; vid.ver++; renderVideo(); return; }
    const dias = (Date.now() - d.fecha.getTime()) / 864e5;
    enFila(d.path, async () => calcular(await registroCon(d.path, id, dias, PAGS), id, d.vistas, dias))
      .then((r) => { propios.set(id, r); if (vid.id === id) { vid.p = r; vid.ver++; renderVideo(); } })
      .catch((e) => { if (vid.id === id) { vid.p = { n: null, motivo: `no pude leer el canal (${e.message})` }; vid.ver++; renderVideo(); } });
  } catch (e) {
    if (vid.id === id) { vid.error = e.message; vid.ver++; renderVideo(); }
  }
}

function comentariosDelDom() {
  const t = document.querySelector("ytd-watch-flexy:not([hidden]) ytd-comments-header-renderer #count")?.textContent || "";
  const n = numeroLibre(t);
  if (n !== null && n !== vid.comDom?.n) { vid.comDom = { n, exacto: !/\d\s*(k|mil|m)\b/i.test(t) }; vid.ver++; renderVideo(); }
}

const cab = (lab, chip) => `<div class="rd-cab"><span class="rd-lab">${lab}</span>${chip || ""}</div>`;
const num = (valor, rotulo, clase) => `<div class="rd-num"><b${clase ? ` class="${clase}"` : ""}>${valor}</b><span>${rotulo}</span></div>`;
const fila = (k, v) => v ? `<div><span>${k}</span><b>${v}</b></div>` : "";

function htmlVideo() {
  if (vid.error) return cab("Radar") + `<p class="rd-nota">No pude leer este video: ${esc(vid.error)}.</p>`;
  const d = vid.datos;
  if (!d) {
    return cab("Radar", `<span class="rd-chip">leyendo el video…</span>`) +
      `<div class="rd-pozo rd-grid">${[0, 1, 2, 3].map(() => `<div class="rd-num rd-cargando"><b>0000</b><span>0000000</span></div>`).join("")}</div>`;
  }
  const h = d.fecha ? Math.max((Date.now() - d.fecha.getTime()) / 36e5, 0) : null;
  const vph = h !== null ? d.vistas / Math.max(h, 1) : null;
  const com = vid.comDom || d.comentarios;
  const eng = d.vistas > 0 && d.likes !== null ? (d.likes + (com ? com.n : 0)) / d.vistas : null;
  const p = vid.p;
  const k = nivel(p?.n, d.vistas);
  const ok = pasa(p?.n, d.vistas);
  const chip = p === undefined ? `<span class="rd-chip">midiendo el canal…</span>`
    : p.n === null ? `<span class="rd-chip" title="${esc(p.motivo)}">sin múltiplo</span>`
    : `<span class="rd-chip${color(k)}">${ok ? "outlier · " : ""}${fx(p.n)}</span>`;
  const fechaTxt = d.fecha
    ? d.fecha.toLocaleDateString("es-AR", { day: "2-digit", month: "2-digit", year: "numeric" }) +
      (d.conHora ? " " + d.fecha.toLocaleTimeString("es-AR", { hour: "2-digit", minute: "2-digit", hourCycle: "h23" }) : "") + ` · ${hace(h)}`
    : "";
  const hv = vid.historial;
  const visita = hv
    ? `+${entero(hv.suma)} vistas en ${hv.h < 48 ? plural(Math.round(hv.h), "hora", "horas") : plural(Math.round(hv.h / 24), "día", "días")} · ${entero(hv.porHora)} por hora`
    : "";
  const desc = d.descripcion;
  const links = (desc.match(/https?:\/\/\S+/g) || []).length;
  const capitulos = (desc.match(/^\s*(?:\d{1,2}:)?\d{1,2}:\d{2}\b/gm) || []).length;
  const hashtags = (desc.match(/(^|\s)#[\p{L}\d_]+/gu) || []).length;
  const largoEtiquetas = d.etiquetas.reduce((s, t) => s + t.length + (/\s/.test(t) ? 2 : 0), 0) + Math.max(d.etiquetas.length - 1, 0);
  return [
    cab("Radar", chip),
    `<div class="rd-pozo rd-grid">`,
    num(entero(d.vistas), "vistas"),
    num(vph === null ? "—" : (d.conHora ? "" : "~") + compacto(vph), "vistas por hora, desde que salió"),
    num(p && p.n !== null ? fx(p.n) : "—", p && p.n !== null ? `contra ${p.vecinos} videos del canal de esa época` : "contra su canal", color(k).trim()),
    num(eng === null ? "—" : decimal(eng * 100) + " %", "interacción (me gusta + comentarios)"),
    `</div>`,
    `<div class="rd-filas">`,
    fila("Publicado", esc(fechaTxt)),
    fila("Me gusta", d.likes === null ? "" : entero(d.likes)),
    fila("Comentarios", com ? (com.exacto ? "" : "~") + entero(com.n) : ""),
    fila("Duración", d.duracion ? duracion(d.duracion) : ""),
    fila("Categoría", esc(d.categoria)),
    fila("Canal", esc([d.canal, d.subs].filter(Boolean).join(" · "))),
    fila("Desde tu última visita", visita),
    `</div>`,
    `<div class="rd-sec">`,
    `<div class="rd-sec-cab"><span>Etiquetas</span><span class="rd-mono">${d.etiquetas.length ? `${d.etiquetas.length} · ${largoEtiquetas} de 500 caracteres` : "no tiene"}</span>`,
    d.etiquetas.length ? `<button type="button" class="rd-btn" data-rd-copiar>Copiar</button>` : "",
    `</div>`,
    d.etiquetas.length ? `<div class="rd-chips">${d.etiquetas.map((t) => `<span class="rd-chip">${esc(t)}</span>`).join("")}</div>` : "",
    `</div>`,
    `<div class="rd-sec">`,
    `<div class="rd-sec-cab"><span>Título y descripción</span></div>`,
    `<ul class="rd-lista">`,
    `<li>Título: <b>${d.titulo.length}</b> caracteres</li>`,
    `<li>Descripción: <b>${entero(desc.length)}</b> caracteres · ${plural(links, "link", "links")} · ${capitulos ? plural(capitulos, "capítulo", "capítulos") : "sin capítulos"} · ${plural(hashtags, "hashtag", "hashtags")}</li>`,
    `</ul>`,
    `</div>`,
    `<div class="rd-pie">Radar ${esc(VERSION)} · calculado en tu navegador</div>`,
  ].join("");
}

function renderVideo() {
  if (!vid.id) return;
  const cont = document.querySelector("ytd-watch-flexy:not([hidden]) #secondary-inner") ||
    document.querySelector("ytd-watch-flexy:not([hidden]) #secondary");
  if (!cont) return;
  let panel = document.getElementById("rd-panel-video");
  if (!panel) {
    panel = document.createElement("section");
    panel.id = "rd-panel-video";
    panel.className = "rd-panel";
    panel.addEventListener("click", alClicPanel);
  }
  if (cont.firstElementChild !== panel) cont.prepend(panel);
  if (panel.dataset.ver !== `${vid.id}:${vid.ver}`) {
    panel.innerHTML = htmlVideo();
    panel.dataset.ver = `${vid.id}:${vid.ver}`;
  }
}

async function alClicPanel(e) {
  const b = e.target.closest("[data-rd-copiar]");
  if (!b || !vid.datos) return;
  const texto = vid.datos.etiquetas.join(", ");
  try { await navigator.clipboard.writeText(texto); }
  catch (err) {
    const t = document.createElement("textarea");
    t.value = texto; document.body.appendChild(t); t.select(); document.execCommand("copy"); t.remove();
  }
  b.textContent = "Copiadas";
  setTimeout(() => { b.textContent = "Copiar"; }, 1600);
}

// ── 6. El canal ───────────────────────────────────────────────────────────────────────────
const can = { path: null, reg: null, error: null, ver: 0 };

async function cargarCanalActual(path) {
  Object.assign(can, { path, reg: null, error: null });
  can.ver++;
  renderCanal();
  try {
    const reg = await enFila(path, () => cargarCanal(path, PAGS));
    if (can.path !== path) return;
    can.reg = reg; can.ver++; renderCanal();
  } catch (e) {
    if (can.path === path) { can.error = e.message; can.ver++; renderCanal(); }
  }
}

function resumenCanal(reg) {
  const pasaron = (Date.now() - reg.at) / 864e5;
  const vids = reg.v.filter((x) => x[1] > 0 && x[2] !== null);
  const medidos = vids.map((x) => ({ x, r: calcular(reg, x[0], null, null) })).filter((o) => o.r.n !== null);
  // Lo normal = lo que junta un video nuevo suyo a las tres semanas (la misma referencia del múltiplo).
  const normal = vids.length >= MIN_VECINOS ? mediana(vids.slice(0, VECINOS).map((x) => x[1] / madurez(x[2] + pasaron))) : null;
  const edades = vids.slice(0, 20).map((x) => x[2] + pasaron);
  const ritmo = edades.length >= 3 ? (edades[edades.length - 1] - edades[0]) / (edades.length - 1) : null;
  const pasan = medidos.filter((o) => pasa(o.r.n, o.x[1])).length;
  const top = [...medidos].sort((a, b) => b.r.n - a.r.n).slice(0, 5);
  return { total: vids.length, normal, ritmo, pasan, medidos: medidos.length, top, ultimo: edades[0] ?? null, pasaron };
}

function htmlCanal() {
  if (can.error) return cab("Radar · el canal") + `<p class="rd-nota">No pude leer el canal: ${esc(can.error)}.</p>`;
  if (!can.reg) {
    return cab("Radar · el canal", `<span class="rd-chip">leyendo sus videos…</span>`) +
      `<div class="rd-pozo rd-grid rd-tres">${[0, 1, 2].map(() => `<div class="rd-num rd-cargando"><b>0000</b><span>0000000</span></div>`).join("")}</div>`;
  }
  const r = resumenCanal(can.reg);
  const etiquetas = (can.reg.etiquetas.match(/"[^"]+"|\S+/g) || []).map((s) => s.replace(/"/g, ""));
  const top = r.top.map((o) => {
    return `<li><a href="/watch?v=${esc(o.x[0])}"><span class="rd-x${color(nivel(o.r.n, o.x[1]))}">${fx(o.r.n)}</span>${esc(o.x[3] || o.x[0])}</a>` +
      `<small>${compacto(o.x[1])} vistas · ${hace((o.x[2] + r.pasaron) * 24)}</small></li>`;
  }).join("");
  return [
    cab("Radar · el canal", `<span class="rd-chip">${plural(r.total, "video largo", "videos largos")} medidos</span>`),
    can.reg.cabecera?.length ? `<p class="rd-nota rd-mono">${esc(can.reg.cabecera.join(" · "))}</p>` : "",
    `<div class="rd-pozo rd-grid rd-tres">`,
    num(r.normal === null ? "—" : "~" + compacto(r.normal), "vistas que junta un video suyo a las 3 semanas"),
    num(r.ritmo === null ? "—" : "~" + decimal(r.ritmo), "días entre video y video (los últimos 20)"),
    num(`${r.pasan}<small> de ${r.medidos}</small>`, `le ganaron ${decimal(VARA)}x a lo normal del canal`),
    `</div>`,
    top ? `<div class="rd-sec"><div class="rd-sec-cab"><span>Sus outliers</span><span class="rd-mono">los que más le ganaron a su época</span></div><ol class="rd-top">${top}</ol></div>` : "",
    etiquetas.length ? `<div class="rd-sec"><div class="rd-sec-cab"><span>Etiquetas del canal</span><span class="rd-mono">${etiquetas.length}</span></div><div class="rd-chips">${etiquetas.map((t) => `<span class="rd-chip">${esc(t)}</span>`).join("")}</div></div>` : "",
    `<div class="rd-pie">Cada video, contra los 15 del canal más cercanos en el tiempo, ajustado por edad · Radar ${esc(VERSION)}</div>`,
  ].join("");
}

function renderCanal() {
  if (!can.path) return;
  const b = document.querySelector('ytd-browse[page-subtype="channels"]:not([hidden])');
  const ancla = b?.querySelector("ytd-tabbed-page-header") || b?.querySelector("#header");
  if (!ancla) return;
  let panel = document.getElementById("rd-panel-canal");
  if (!panel) {
    panel = document.createElement("section");
    panel.id = "rd-panel-canal";
    panel.className = "rd-panel rd-ancho";
  }
  if (ancla.nextElementSibling !== panel) ancla.insertAdjacentElement("afterend", panel);
  if (panel.dataset.ver !== `${can.path}:${can.ver}`) {
    panel.innerHTML = htmlCanal();
    panel.dataset.ver = `${can.path}:${can.ver}`;
  }
}

// ── 7. La búsqueda ────────────────────────────────────────────────────────────────────────
const busq = { q: null, items: new Map(), firma: "" };

function renderBusqueda() {
  if (location.pathname !== "/results") return;
  const q = new URLSearchParams(location.search).get("search_query") || "";
  if (busq.q !== q) { busq.q = q; busq.items.clear(); busq.firma = ""; }
  const items = [...busq.items.values()];
  const lista = document.querySelector("ytd-search ytd-section-list-renderer");
  if (!lista || items.length < 3) return;
  const vistas = items.map((o) => o.vistas);
  const edades = items.filter((o) => o.edad).map((o) => o.edad.h / 24);
  const outs = items.filter((o) => pasa(o.p?.n, o.vistas)).sort((a, b) => b.p.n - a.p.n);
  const medidos = items.filter((o) => o.p && o.p.n !== null).length;
  const nuevos = edades.filter((d) => d <= 30).length;
  const firma = `${q}|${items.length}|${medidos}|${outs.map((o) => o.id + fx(o.p.n)).join(",")}`;
  let panel = document.getElementById("rd-panel-busqueda");
  if (!panel) {
    panel = document.createElement("section");
    panel.id = "rd-panel-busqueda";
    panel.className = "rd-panel rd-ancho";
  }
  if (lista.previousElementSibling !== panel) lista.insertAdjacentElement("beforebegin", panel);
  if (busq.firma === firma) return;
  busq.firma = firma;
  panel.innerHTML = [
    cab("Radar · esta búsqueda", `<span class="rd-chip">${plural(items.length, "video", "videos")} en pantalla · ${medidos} con múltiplo</span>`),
    `<div class="rd-pozo rd-grid rd-tres">`,
    num(compacto(mediana(vistas)), "vistas de un video típico"),
    num(edades.length ? `${nuevos}<small> de ${edades.length}</small>` : "—", "salieron en el último mes"),
    num(`${outs.length}`, `le ganaron ${decimal(VARA)}x a su canal`),
    `</div>`,
    outs.length ? `<div class="rd-sec"><div class="rd-sec-cab"><span>Los outliers de la búsqueda</span></div><ol class="rd-top">${outs.slice(0, 5).map((o) =>
      `<li><a href="/watch?v=${esc(o.id)}"><span class="rd-x${color(nivel(o.p.n, o.vistas))}">${fx(o.p.n)}</span>${esc(o.t)}</a><small>${compacto(o.vistas)} vistas${o.edad ? " · " + hace(o.edad.h) : ""}</small></li>`).join("")}</ol></div>` : "",
    `<div class="rd-pie">Sin volumen de búsqueda: ese número no está en YouTube · Radar ${esc(VERSION)}</div>`,
  ].join("");
}

// ── 8. Solo outliers ──────────────────────────────────────────────────────────────────────
// 🔴 Solo los outliers, del más alto al más bajo. El botón «Solo outliers» tapa la página (Shorts,
//    estantes, publicidad, todo) con una capa que muestra solo los outliers, del más alto al más bajo.
//    · Outlier = desde VARA (3x), la vara de los paneles: lo azul (2x a 3x) no entra.
//    · En un canal salen de SU LISTA (hasta 120 largos; «Buscar más» suma 90), no de las 30 tarjetas que se ven.
//    · En el inicio, una búsqueda o una lista, de lo que YouTube cargó: con la capa puesta se mide TODO lo
//      cargado, no solo lo cercano a la pantalla. «Buscar más» le pide a YouTube lo que sigue.
//    · Queda prendido (también al navegar y entre pestañas) hasta «Ver todo».
// ⚠️ La capa NO mueve ni esconde las tarjetas de YouTube: reordenar su grilla es pelearle a su código, y el
//    día que cambia el diseño la extensión queda muda. Arma sus propias tarjetas con lo que ya leyó.
const solo = { on: false, firma: "", nodos: new Map(), pags: PAGS, buscando: 0, scrollAntes: 0, sinMas: false };
const vistos = new Map();     // lo que YouTube cargó en ESTA página: videoId → { id, t, canal, vistas, edad, vph }
let claveVistos = "";

function admiteSolo(path) {
  return path === "/" || path === "/results" || path === "/playlist" || path.startsWith("/feed/") ||
    path.startsWith("/hashtag/") || RE_CANAL.test(path);
}
function soloActivo() { return solo.on && admiteSolo(location.pathname); }
// Los outliers, del más alto al más bajo; a igual múltiplo, el de más vistas primero.
function listaSolo(items) {
  return items.filter((o) => pasa(o.n, o.vistas)).sort((a, b) => b.n - a.n || b.vistas - a.vistas);
}
function contextoSolo(path, search) {
  if (path === "/results") return `la búsqueda «${new URLSearchParams(search).get("search_query") || ""}»`;
  if (path === "/") return "tu inicio";
  if (path.startsWith("/feed/subscriptions")) return "tus suscripciones";
  if (path === "/playlist") return "esta lista";
  return "esta página";
}
// 🔴 Una tarjeta es de la página que se ve si ocupa lugar: YouTube deja las páginas anteriores en el DOM,
//    escondidas, y sin esto la búsqueda de recién se mezclaba con el inicio.
const seVe = (el) => el.getClientRects().length > 0;
function continuacion() {
  return [...document.querySelectorAll("ytd-continuation-item-renderer")].find(seVe) || null;
}
// 🔴 La capa y el botón van a la DERECHA del menú de YouTube y debajo de su encabezado. En la primera prueba
//    (16/10/2026) el botón quedó abajo del menú, que está por encima, y no se podía apretar. Así, además,
//    el menú y el buscador siguen andando con la capa puesta.
function marcoSolo() {
  const izq = document.querySelector("ytd-page-manager")?.getBoundingClientRect().left || 0;
  const arriba = document.querySelector("#masthead-container")?.getBoundingClientRect().bottom || 56;
  return { izq: Math.max(0, Math.round(izq)), arriba: Math.max(0, Math.round(arriba)) };
}

function datosSolo() {
  if (can.path) {
    if (can.error && !can.reg) return { error: can.error, items: [], total: 0, medidos: 0, faltan: 0, hayMas: false };
    if (!can.reg) return { cargando: true, items: [], total: 0, medidos: 0, faltan: 0, hayMas: false };
    const pasaron = (Date.now() - can.reg.at) / 864e5;
    const todos = can.reg.v.filter((x) => x[1] > 0 && x[2] !== null).map((x) => {
      const h = (x[2] + pasaron) * 24;
      return { id: x[0], t: x[3], canal: "", vistas: x[1], edad: { h, exacta: false }, vph: x[1] / Math.max(h, 1),
        n: calcular(can.reg, x[0], null, null).n };
    });
    return { items: listaSolo(todos), total: todos.length, medidos: todos.filter((o) => o.n !== null).length, faltan: 0,
      hayMas: !!(can.reg.tok && can.reg.ver), canal: can.reg.nombre };
  }
  const todos = [...vistos.values()].map((o) => ({ ...o, n: propios.get(o.id)?.n ?? null }));
  const medibles = todos.filter((o) => o.vistas >= MIN_VISTAS);
  const faltan = medibles.filter((o) => !propios.has(o.id)).length;
  // 🔴 «No hay más» solo cuando se PROBÓ: apenas abre la página YouTube todavía no puso su «cargando» del
  //    final, y mirarlo ahí decía «No hay más» en una búsqueda con 20 videos más (visto en su Chrome).
  return { items: listaSolo(todos), total: todos.length, medidos: medibles.length - faltan, faltan, hayMas: !solo.sinMas };
}

// Cada tarjeta se arma una vez y se reacomoda: rearmarlas en cada barrido hace parpadear las imágenes.
function tarjetaSolo(o, enCanal) {
  let a = solo.nodos.get(o.id);
  if (!a) {
    a = document.createElement("a");
    a.className = "rd-solo-card";
    a.href = "/watch?v=" + encodeURIComponent(o.id);
    a.innerHTML = `<span class="rd-solo-mini"><img alt="" loading="lazy" decoding="async" src="https://i.ytimg.com/vi/${encodeURIComponent(o.id)}/mqdefault.jpg"></span>` +
      `<span class="rd-solo-t"></span><span class="rd-solo-s"></span>`;
    solo.nodos.set(o.id, a);
  }
  const k = nivel(o.n, o.vistas);
  const vtxt = typeof o.vph !== "number" || !isFinite(o.vph) ? "" : o.vph < 1 ? "<1/h" : `${o.edad && !o.edad.exacta ? "~" : ""}${compacto(o.vph)}/h`;
  const sub = [enCanal ? "" : o.canal, `${compacto(o.vistas)} vistas`, o.edad ? hace(o.edad.h) : ""].filter(Boolean).join(" · ");
  const f = `${k}|${fx(o.n)}|${vtxt}|${o.t}|${sub}`;
  if (a.dataset.f !== f) {
    const mini = a.querySelector(".rd-solo-mini");
    mini.querySelectorAll(".rd-badge, .rd-marco").forEach((x) => x.remove());
    mini.insertAdjacentHTML("beforeend", `<span class="rd-badge${color(k)}" title="${esc(`${fx(o.n)} contra su canal, ajustado por edad (${TRAMOS[k]})`)}">` +
      `<b class="rd-m">${fx(o.n)}</b>${vtxt ? `<span class="rd-v">${vtxt}</span>` : ""}</span><span class="rd-marco${color(k)}"></span>`);
    a.querySelector(".rd-solo-t").textContent = o.t || o.id;
    a.querySelector(".rd-solo-s").textContent = sub;
    a.title = o.t || "";
    a.dataset.f = f;
  }
  return a;
}

function renderSolo() {
  const admite = admiteSolo(location.pathname);
  const on = solo.on && admite;
  document.documentElement.classList.toggle("rd-solo-on", on);
  let btn = document.getElementById("rd-solo-btn");
  if (!btn && admite) {
    btn = document.createElement("button");
    btn.id = "rd-solo-btn";
    btn.type = "button";
    btn.className = "rd-solo-btn";
    btn.textContent = "Solo outliers";
    btn.title = `Tapa la página y deja solo los outliers (${decimal(VARA)}x o más contra su canal), del más alto al más bajo`;
    btn.addEventListener("click", () => alternarSolo(true));
    document.body.appendChild(btn);
  }
  if (btn) btn.hidden = !admite || on;
  let capa = document.getElementById("rd-solo");
  if (!admite) { if (capa) capa.hidden = true; return; }
  const marco = marcoSolo();
  if (btn) btn.style.left = marco.izq + 18 + "px";
  if (!on) { if (capa) capa.hidden = true; return; }
  if (!capa) {
    capa = document.createElement("section");
    capa.id = "rd-solo";
    capa.innerHTML = `<div class="rd-solo-cab"></div><div class="rd-solo-grid"></div><p class="rd-nota rd-solo-vacio"></p>`;
    capa.addEventListener("click", alClicSolo);
    document.body.appendChild(capa);
  }
  capa.hidden = false;
  capa.style.left = marco.izq + "px";
  capa.style.top = marco.arriba + "px";
  const d = datosSolo();
  const frenado = Date.now() < RED.pausaHasta;
  const buscando = Date.now() - solo.buscando < 6000;
  const firma = [location.href, d.cargando, d.error, d.total, d.medidos, d.faltan, d.hayMas, frenado, buscando,
    d.items.map((o) => o.id + fx(o.n)).join(",")].join("|");
  if (solo.firma === firma) return;
  solo.firma = firma;
  const donde = can.path ? `el canal ${d.canal || ""}`.trim() : contextoSolo(location.pathname, location.search);
  const estado = d.error ? `no pude leer el canal (${d.error})`
    : d.cargando ? "leyendo los videos del canal…"
    : frenado ? `YouTube frenó los pedidos: sigo en ${Math.ceil((RED.pausaHasta - Date.now()) / 60e3)} min`
    : d.faltan ? `midiendo ${d.faltan} de ${d.medidos + d.faltan}…`
    : can.path ? `${d.medidos} de ${plural(d.total, "video largo", "videos largos")} con múltiplo`
    : plural(d.medidos, "video medido", "videos medidos");
  const mas = buscando ? "Buscando…" : d.hayMas ? "Buscar más" : "No hay más";
  capa.querySelector(".rd-solo-cab").innerHTML = [
    `<span class="rd-lab">Solo outliers</span>`,
    `<span class="rd-solo-donde">${esc(donde)}</span>`,
    `<span class="rd-chip">${plural(d.items.length, "outlier", "outliers")} · ${decimal(VARA)}x o más</span>`,
    `<span class="rd-chip">${esc(estado)}</span>`,
    `<span class="rd-solo-botones">`,
    `<button type="button" class="rd-btn" data-rd-mas${buscando || !d.hayMas ? " disabled" : ""}>${mas}</button>`,
    `<button type="button" class="rd-btn rd-btn-2" data-rd-todo>Ver todo</button>`,
    `</span>`,
  ].join("");
  const grilla = capa.querySelector(".rd-solo-grid");
  const quedan = new Set();
  d.items.forEach((o, i) => {
    const a = tarjetaSolo(o, !!can.path);
    quedan.add(a);
    if (grilla.children[i] !== a) grilla.insertBefore(a, grilla.children[i] || null);
  });
  for (const a of [...grilla.children]) if (!quedan.has(a)) a.remove();
  const vacio = capa.querySelector(".rd-solo-vacio");
  vacio.textContent = d.items.length ? ""
    : d.error ? "No pude leer la lista del canal. Recargá la página (F5) o probá en un rato."
    : d.cargando || d.faltan || frenado ? "Midiendo: los outliers van apareciendo acá a medida que salen."
    : d.total ? `Ninguno de estos ${d.total} le ganó ${decimal(VARA)}x a su canal.${d.hayMas ? " «Buscar más» trae los siguientes." : ""}`
    : "Todavía no hay videos para medir en esta página.";
  vacio.hidden = !vacio.textContent;
}

function alternarSolo(on) {
  // «Buscar más» baja la página de atrás para que YouTube cargue: al volver con «Ver todo» se vuelve a
  // donde estabas (si la capa venía prendida de otra página, arriba de todo).
  if (on && !solo.on) solo.scrollAntes = scrollY;
  const volverA = !on && solo.on ? solo.scrollAntes || 0 : null;
  solo.on = on;
  solo.firma = "";
  try { chrome.storage.local.set({ "rd:solo": on }); } catch (e) { /* pestaña vieja */ }
  // Un barrido entero, no solo la capa: así junta las tarjetas y arranca a medir en el mismo momento
  // (con la capa sola, la primera imagen era «no hay videos para medir»).
  barrer();
  if (on) document.getElementById("rd-solo")?.scrollTo(0, 0);
  if (volverA !== null) { scrollTo(0, volverA); solo.scrollAntes = 0; }
}
function buscarMas() {
  solo.buscando = Date.now();
  solo.firma = "";
  const listo = () => { solo.buscando = 0; solo.firma = ""; programarBarrido(); };
  if (can.path) {
    const path = can.path;
    solo.pags += 3;
    enFila(path, () => cargarCanal(path, solo.pags))
      .then((reg) => { if (can.path === path) { can.reg = reg; can.ver++; } }, () => {})
      .finally(listo);
  } else {
    // YouTube pide lo que sigue cuando su «cargando» del final entra en la pantalla: se lo lleva a la vista,
    // detrás de la capa (su observador no mira si está tapado). Si todavía no lo puso, al fondo de la página.
    const antes = vistos.size;
    const c = continuacion();
    if (c) c.scrollIntoView({ block: "end" });
    else scrollTo(0, document.documentElement.scrollHeight);
    setTimeout(() => { if (vistos.size === antes && !continuacion()) solo.sinMas = true; listo(); }, 6000);
  }
  renderSolo();
}
function alClicSolo(e) {
  if (e.target.closest("[data-rd-todo]")) alternarSolo(false);
  else if (e.target.closest("[data-rd-mas]:not([disabled])")) buscarMas();
}

// ── 9. El loop y la navegación ────────────────────────────────────────────────────────────
// 🔴 LA PESTAÑA CON LA COPIA VIEJA: al recargar la extensión, las pestañas abiertas siguen corriendo
//    el script VIEJO, desconectado. Se da cuenta, borra lo suyo y pide F5 (lo mismo que Outliers).
let muerto = false;
function extensionViva() {
  try { return !!chrome.runtime?.id; } catch (e) { return false; }
}
function morir() {
  if (muerto) return;
  muerto = true;
  document.querySelectorAll(".rd-badge, .rd-marco, .rd-panel, #rd-solo, #rd-solo-btn").forEach((e) => e.remove());
  document.querySelectorAll(".rd-apagado").forEach((e) => e.classList.remove("rd-apagado"));
  document.documentElement.classList.remove("rd-solo-on");   // si no, la página queda sin poder bajar
  cartel("Radar se actualizó. Recargá esta página (F5).", true);
}

let urlVista = "";
function alNavegar() {
  if (muerto || location.href === urlVista) return;
  urlVista = location.href;
  const clave = location.pathname + location.search;
  // Página nueva: lo cargado y el lugar donde estabas eran de la otra.
  if (clave !== claveVistos) { claveVistos = clave; vistos.clear(); solo.firma = ""; solo.scrollAntes = 0; solo.sinMas = false; }
  const id = location.pathname === "/watch" ? new URLSearchParams(location.search).get("v") : null;
  if (!id) { vid.id = null; document.getElementById("rd-panel-video")?.remove(); }
  else if (id !== vid.id) cargarVideo(id);
  const m = location.pathname.match(RE_CANAL);
  if (!m) { can.path = null; document.getElementById("rd-panel-canal")?.remove(); }
  else if (m[0] !== can.path) { solo.pags = PAGS; cargarCanalActual(m[0]); }
  if (location.pathname !== "/results") document.getElementById("rd-panel-busqueda")?.remove();
  programarBarrido();
}

function barrer() {
  if (muerto) return;
  if (!extensionViva()) { morir(); return; }
  for (const el of document.querySelectorAll(SEL)) {
    try { una(el); } catch (e) { /* una tarjeta rara no frena a las demás */ }
  }
  // Un Short adentro de una tarjeta ya lo apagó `una`: apagarlo dos veces lo deja invisible (0,25 × 0,25).
  for (const el of document.querySelectorAll(SEL_SHORTS)) if (!el.parentElement?.closest(SEL)) apagar(el, true);
  if (vid.id) { renderVideo(); comentariosDelDom(); }
  if (can.path) renderCanal();
  renderBusqueda();
  renderSolo();
}

let tBarrido;
function programarBarrido() {
  clearTimeout(tBarrido);
  tBarrido = setTimeout(barrer, 300);
}

// Con `leyenda`, el cartel trae los colores y desde dónde arranca cada uno: es donde se aprenden.
function cartel(texto, fijo, leyenda) {
  const d = document.createElement("div");
  d.className = "rd-cartel";
  d.textContent = texto;
  if (leyenda) {
    NIVELES.forEach((desde, i) => {
      const s = document.createElement("span");
      s.className = "rd-punto" + color(i + 1);
      s.textContent = decimal(desde) + "x";
      d.appendChild(s);
    });
  }
  document.body.appendChild(d);
  if (!fijo) setTimeout(() => { d.style.opacity = "0"; setTimeout(() => d.remove(), 600); }, leyenda ? 6000 : 3500);
}

(() => {
  alNavegar();
  barrer();
  // «Solo outliers» queda como lo dejaste: prendido en una pestaña, prendido en las demás.
  try {
    chrome.storage.local.get("rd:solo").then((g) => { if (g["rd:solo"]) { solo.on = true; programarBarrido(); } }, () => {});
    chrome.storage.onChanged?.addListener((c) => {
      if (c["rd:solo"] && !!c["rd:solo"].newValue !== solo.on) { solo.on = !!c["rd:solo"].newValue; solo.firma = ""; programarBarrido(); }
    });
  } catch (e) { /* pestaña vieja */ }
  new MutationObserver(programarBarrido).observe(document.body, { childList: true, subtree: true });
  addEventListener("scroll", programarBarrido, { passive: true });
  document.addEventListener("yt-navigate-finish", () => setTimeout(alNavegar, 30));
  setInterval(alNavegar, 800);
  setInterval(barrer, 4000);
  // 🔴 El cartel de arranque es la señal de que corre y QUÉ VERSIÓN corre: Chrome puede tener
  //    cacheada una carga vieja y, sin consola, no hay otra forma de notarlo.
  cartel(`Radar ${VERSION} · calcula en tu navegador · desde`, false, true);
  console.log(`[Radar ${VERSION}] vistas por hora, múltiplo (color desde ${NIVELES.join("x, ")}x, con ${MIN_VISTAS} vistas o más; lo demás, apagado), panel del video, del canal y de la búsqueda, y «Solo outliers» (${solo.on ? "prendido" : "apagado"})`);
})();
