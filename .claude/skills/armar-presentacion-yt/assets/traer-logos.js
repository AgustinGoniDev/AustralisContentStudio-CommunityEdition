#!/usr/bin/env node
/* =========================================================================
   TRAER LOGOS — baja logos de herramientas A COLOR y los suma a la biblioteca

   La biblioteca es brand/assets/logos.svg: un <symbol id="l-<slug>"> por
   logo. La leen las presentaciones (armar-presentacion-yt), el tablero
   (armar-presentacion-canvas), el carrusel (armar-carrusel) y las tarjetas
   animadas (tools/presentacion/catalogo.py y tools/motion/mg_reel.py).
   Arranca vacía y se llena a pedido con este script.

   Fuente: svgl.app, que publica el SVG de cada marca CON sus colores. Un
   logo aplanado a un solo color se ve barato y deja de ser la marca.

   Muchas marcas traen dos variantes:
     route.dark  → pensada para fondo oscuro → queda como l-{slug}
     route.light → pensada para fondo claro  → queda como l-{slug}-crema
   Si la marca trae una sola, se usa esa para las dos superficies.

   Cada logo es una marca registrada de su dueño. Usarlo en tu contenido es
   tu responsabilidad: revisá las reglas de uso de cada marca.

   USO, desde la raíz del repositorio:
     node .claude/skills/armar-presentacion-yt/assets/traer-logos.js <marca> [<marca>...] [--force]

   Los que ya están se saltean, salvo con --force. Necesita red y Node 18+.
   ========================================================================= */

'use strict';

const fs = require('fs');
const path = require('path');

/* La raíz es la carpeta con el marcador .studio-root, subiendo desde acá. */
function raiz() {
  for (let dir = __dirname; ; dir = path.dirname(dir)) {
    if (fs.existsSync(path.join(dir, '.studio-root'))) return dir;
    if (path.dirname(dir) === dir) {
      console.error(`No encontré la raíz del estudio (el archivo .studio-root) subiendo desde ${__dirname}.`);
      process.exit(1);
    }
  }
}

const SPRITE = path.join(raiz(), 'brand', 'assets', 'logos.svg');
const API = 'https://api.svgl.app?search=';

const args  = process.argv.slice(2);
const force = args.includes('--force');
const names = args.filter(a => !a.startsWith('--'));

if (!names.length) {
  console.error('uso: node .claude/skills/armar-presentacion-yt/assets/traer-logos.js <marca> [<marca>...] [--force]');
  process.exit(1);
}

const slugify = s => s.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');

/* Convierte un SVG completo en el contenido de un <symbol>, preservando los
   fills de color. Devuelve { viewBox, inner, conStyle } o null si no se puede. */
function aSymbol(svg) {
  const open = svg.match(/<svg\b[^>]*>/i);
  if (!open) return null;
  const attrs = open[0];

  let viewBox = (attrs.match(/viewBox\s*=\s*"([^"]+)"/i) || [])[1];
  if (!viewBox) {
    const w = (attrs.match(/\bwidth\s*=\s*"([\d.]+)/i) || [])[1];
    const h = (attrs.match(/\bheight\s*=\s*"([\d.]+)/i) || [])[1];
    if (!w || !h) return null;
    viewBox = `0 0 ${w} ${h}`;
  }

  let inner = svg.slice(svg.indexOf(attrs) + attrs.length, svg.lastIndexOf('</svg>'));
  inner = inner.replace(/<!--[\s\S]*?-->/g, '').replace(/\s+/g, ' ').trim();
  // Un <style> adentro colisiona con el de otro logo al inlinear varios en la misma página.
  const conStyle = /<style[\s>]/i.test(inner);
  return { viewBox, inner, conStyle };
}

async function bajar(url) {
  const res = await fetch(url);
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  const txt = await res.text();
  if (!/^\s*<svg/i.test(txt)) throw new Error('la respuesta no es un SVG');
  return txt;
}

/* Los símbolos que ya tiene la biblioteca, por id. El mismo formato que lee
   catalogo.Brand: <symbol id="l-<slug>" ...>...</symbol>. */
function leerSprite() {
  if (!fs.existsSync(SPRITE)) return {};
  const raw = fs.readFileSync(SPRITE, 'utf8');
  const symbols = {};
  const re = /<symbol id="(l-[a-z0-9-]+)"[\s\S]*?<\/symbol>/g;
  let m;
  while ((m = re.exec(raw)) !== null) symbols[m[1]] = m[0];
  return symbols;
}

(async () => {
  const symbols = leerSprite();
  let nuevos = 0;

  for (const name of names) {
    const slug = slugify(name);
    if (symbols['l-' + slug] && !force) { console.log(`= ${slug} (ya estaba)`); continue; }

    let meta;
    try {
      const res = await fetch(API + encodeURIComponent(name));
      const list = await res.json();
      if (!Array.isArray(list) || !list.length) { console.log(`x ${name}: sin resultados en svgl`); continue; }
      // La búsqueda de svgl es difusa: el primer resultado puede ser otro
      // producto de la misma empresa. Se prefiere el título exacto.
      const q = name.toLowerCase().trim();
      meta = list.find(i => i.title.toLowerCase() === q)
          || list.find(i => i.title.toLowerCase().replace(/\s+/g, '') === q.replace(/\s+/g, ''))
          || list.find(i => i.title.toLowerCase().startsWith(q))
          || list[0];
      if (meta.title.toLowerCase() !== q) console.log(`  ~ "${name}" resolvió a "${meta.title}"`);
    } catch (e) { console.log(`x ${name}: ${e.message}`); continue; }

    // route puede ser un string, o { light, dark }
    const r = meta.route;
    const variantes = typeof r === 'string'
      ? [['l-' + slug, r]]
      : [['l-' + slug, r.dark || r.light], ['l-' + slug + '-crema', r.light || r.dark]];

    for (const [id, url] of variantes) {
      if (!url) continue;
      if (symbols[id] && !force) continue;
      try {
        const sym = aSymbol(await bajar(url));
        if (!sym) { console.log(`x ${id}: no se pudo leer el viewBox`); continue; }
        if (sym.conStyle) console.log(`! ${id}: el SVG trae <style>, revisá que no colisione con otro logo`);
        symbols[id] = `<symbol id="${id}" viewBox="${sym.viewBox}">${sym.inner}</symbol>`;
        nuevos++;
        console.log(`+ ${id} (${meta.title})`);
      } catch (e) { console.log(`x ${id}: ${e.message}`); }
    }
  }

  const orden = Object.keys(symbols).sort();
  const out =
    '<!-- La biblioteca de logos de herramientas de terceros que muestran las presentaciones, el\n' +
    '     tablero, el carrusel y las tarjetas: un símbolo por logo, con id l-slug. La escribe\n' +
    '     .claude/skills/armar-presentacion-yt/assets/traer-logos.js; no se edita a mano. Fuente:\n' +
    '     svgl.app. Los colores vienen dentro de cada símbolo: .logo no fuerza currentColor. La\n' +
    '     variante -crema es para superficie clara. Cada logo es una marca de su dueño: usarlo en tu\n' +
    '     contenido es tu responsabilidad. -->\n' +
    '<svg xmlns="http://www.w3.org/2000/svg" width="0" height="0" style="position:absolute" aria-hidden="true">\n<defs>\n' +
    orden.map(s => '  ' + symbols[s]).join('\n') +
    '\n</defs>\n</svg>\n';

  fs.mkdirSync(path.dirname(SPRITE), { recursive: true });
  fs.writeFileSync(SPRITE, out, 'utf8');
  console.log(`\nbiblioteca: ${orden.length} logos en brand/assets/logos.svg (${nuevos} nuevos)`);
})();
