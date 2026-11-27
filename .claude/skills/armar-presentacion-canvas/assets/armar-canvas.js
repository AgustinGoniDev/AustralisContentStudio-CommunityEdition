#!/usr/bin/env node
/* =========================================================================
   ARMAR-TABLERO — ensambla un tablero desde un archivo de datos

   Uso, desde la raiz del repositorio:
     node .claude/skills/armar-presentacion-canvas/assets/armar-canvas.js <contenido.js> [salida.html]
     node .claude/skills/armar-presentacion-canvas/assets/armar-canvas.js <contenido.js> --check

   La marca sale de brand/brand.json: el tema (tipografias y colores como
   variables CSS) y el isotipo los da tools/theme/theme.py, que se corre con
   el Python del estudio. Los iconos y los logos son los de brand/assets/.

   NO hay layout automatico. El tablero no decide donde va nada: cada pieza
   lleva su `en: [x, y]` en el archivo de datos, y si no lo lleva, se la deja
   en una diagonal suelta como punto de partida para que la arrastres.

   Cero dependencias de npm. Node puro, mas el Python del estudio para la marca.
   ========================================================================= */

'use strict';

const fs = require('fs');
const path = require('path');
const { pathToFileURL } = require('url');
const { spawnSync } = require('child_process');

/* La raiz del estudio: la carpeta con el marcador .studio-root, subiendo desde aca. */
function raiz() {
  for (let dir = __dirname; ; dir = path.dirname(dir)) {
    if (fs.existsSync(path.join(dir, '.studio-root'))) return dir;
    if (path.dirname(dir) === dir) throw new Error(`no encontre la raiz del estudio (el archivo .studio-root) subiendo desde ${__dirname}`);
  }
}
const ROOT = raiz();
/* Los iconos y los logos son los de todo el estudio: un logo traido con
   traer-logos.js sirve al deck, al tablero, al carrusel y a las tarjetas. */
const ICONOS = path.join(ROOT, 'brand', 'assets', 'iconos.svg');
const LOGOS = path.join(ROOT, 'brand', 'assets', 'logos.svg');
const THEME = path.join(ROOT, 'tools', 'theme', 'theme.py');
/* La biblioteca de logos arranca vacia y puede no existir todavia. */
const leer = f => (fs.existsSync(f) ? fs.readFileSync(f, 'utf8') : '');

const esc = s => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
/* Inside an attribute a quote would close it: an alt text can carry one. */
const escAttr = s => esc(s).replace(/"/g, '&quot;');
/* {{...}} marca el enfasis serif. `{{texto|coral}}` elige el color. */
const enf = s => esc(s).replace(/\{\{(.+?)\}\}/g, (_, x) => {
  const [txt, color] = x.split('|');
  return `<span class="enfasis${color ? ' ' + color.trim() : ''}">${txt.trim()}</span>`;
});
/* *negrita* dentro de un parrafo o un destacado. */
const neg = s => enf(s).replace(/\*(.+?)\*/g, '<b>$1</b>');
/* A stroke icon from the shared sprite. simbolos() pulls the <symbol> into
   <defs> because the id appears as a string in the data. */
const icon = (id, cls) => `<svg class="icon ${cls}"><use href="#${esc(id)}"/></svg>`;
/* One decimal is enough for SVG coordinates and keeps the HTML readable. */
const round1 = v => Math.round(v * 10) / 10;
const pointList = pts => pts.map(p => p.map(round1).join(',')).join(' ');

/* =========================================================================
   1. BLOQUES
   ========================================================================= */

/* Pyramid geometry, in world px. The layers are equal-height trapezoids cut
   from one truncated triangle: `top` is the width of the top edge as a
   fraction of the base. The builder computes every point so the CSS only
   paints; nothing here depends on the card width. */
const PYRAMID = {
  full:    { width: 940, layer: 148, layerNoSubtitle: 108, gap: 12, top: 0.32 },
  compact: { width: 360, layer: 54, gap: 5, top: 0.36 },
};
const PYRAMID_FRAME  = 34;   /* distance from the layers to the dashed frame */
const PYRAMID_SUMMIT = 96;   /* room above the apex for the summit text */

function pyramidGeometry(b) {
  const compact = !!b.compacta;
  const P = compact ? PYRAMID.compact : PYRAMID.full;
  const n = b.capas.length;
  const W = b.ancho || P.width;
  const h = compact ? P.layer : (b.capas.some(c => c.bajada) ? P.layer : P.layerNoSubtitle);
  const g = P.gap;
  const H = n * h + (n - 1) * g;
  const widthAt = y => W * (P.top + (1 - P.top) * y / H);
  return { compact, P, n, W, h, g, H, widthAt };
}

/* Text that would spill over the slanted edge of its layer. The widths per
   character were measured on the fonts of the starting theme (the titles
   family at 700, 34px and 17px; the body family at 24px): rough, and rougher
   with another brand font, but enough to warn before opening the file. */
function pyramidOverflow(b) {
  const { compact, h, g, widthAt } = pyramidGeometry(b);
  const out = [];
  b.capas.forEach((c, k) => {
    const y0 = k * (h + g);
    const name = String(c.nombre || '').length, num = String(c.num || '').length;
    const line = compact ? num * 9 + 8 + name * 10.2 : num * 14 + 14 + (c.icono ? 54 : 0) + name * 20;
    const room = widthAt(y0 + h * 0.25) - (compact ? 12 : 40);
    if (line > room) out.push(`piramide, capa ${k + 1}: "${c.nombre}" ocupa unos ${Math.round(line)}px y la capa deja ${Math.round(room)}px. Conviene acortar el nombre, quitar el icono o subir \`ancho\`.`);
    if (!compact && c.bajada) {
      const sub = String(c.bajada).length * 12, roomSub = widthAt(y0 + h * 0.6) - 40;
      if (sub > roomSub) out.push(`piramide, capa ${k + 1}: la bajada ocupa unos ${Math.round(sub)}px y la capa deja ${Math.round(roomSub)}px. Conviene acortarla o subir \`ancho\`.`);
    }
  });
  return out;
}

function pyramid(b, i) {
  const { compact, P, n, W, h, g, H, widthAt } = pyramidGeometry(b);
  const frame = !compact && b.marco;
  const summit = !compact && b.cima;

  /* Offsetting a slanted side by d perpendicular moves it d*sqrt(1+s^2)
     horizontally, where s is the horizontal run per unit of height. */
  const s = W * (1 - P.top) / 2 / H;
  const shift = PYRAMID_FRAME * Math.sqrt(1 + s * s);
  const padX = frame ? Math.ceil(s * PYRAMID_FRAME + shift) + 4 : 0;
  const padTop = (summit ? PYRAMID_SUMMIT : 0) + (frame ? PYRAMID_FRAME + 4 : 0);
  const padBottom = frame ? PYRAMID_FRAME + 4 : 0;
  const CW = W + 2 * padX, CH = padTop + H + padBottom;

  const layers = b.capas.map((c, k) => {
    const y0 = k * (h + g);
    const wt = widthAt(y0), wb = widthAt(y0 + h);
    const pts = pointList([[(W - wt) / 2, 0], [(W + wt) / 2, 0], [(W + wb) / 2, h], [(W - wb) / 2, h]]);
    const focus = b.foco !== undefined && c.nombre === b.foco;
    /* --c orders the entrance from the base up; --k shades from the top down. */
    return `
        <div class="capa${focus ? ' foco' : ''}" style="left:${padX}px; top:${padTop + y0}px; width:${W}px; height:${h}px; --c:${n - 1 - k}; --k:${n > 1 ? round1(k / (n - 1)) : 0}">
          <svg class="capa-forma" width="${W}" height="${h}" viewBox="0 0 ${W} ${h}"><polygon points="${pts}"/></svg>
          <div class="capa-texto">
            <p class="capa-linea">${c.num !== undefined ? `<span class="num">${esc(c.num)}</span>` : ''}${!compact && c.icono ? icon(c.icono, 'capa-icono') : ''}<span class="nombre">${esc(c.nombre)}</span></p>
            ${!compact && c.bajada ? `<p class="bajada">${esc(c.bajada)}</p>` : ''}
          </div>
        </div>`;
  }).join('');

  let extra = '';
  if (frame) {
    const top = padTop - PYRAMID_FRAME, bottom = padTop + H + PYRAMID_FRAME;
    const xTop = padX + s * (H + PYRAMID_FRAME) - shift;
    const xBottom = padX - s * PYRAMID_FRAME - shift;
    const pts = pointList([[xTop, top], [CW - xTop, top], [CW - xBottom, bottom], [xBottom, bottom]]);
    extra += `
        <svg class="pir-marco" width="${CW}" height="${CH}" viewBox="0 0 ${CW} ${CH}"><polygon points="${pts}"/></svg>
        <p class="pir-marco-rotulo" style="top:${top + 8}px">${esc(frame)}</p>`;
  }
  if (summit) extra += `
        <div class="pir-cima" style="height:${PYRAMID_SUMMIT - 12}px"><span>${esc(summit)}</span></div>`;

  const cls = ['b-piramide', compact ? 'compacta' : '', b.foco !== undefined ? 'con-foco' : ''].filter(Boolean).join(' ');
  return `<div class="${cls} reveal" style="--i:${i}; --n:${n}; width:${CW}px; height:${CH}px;">${extra}${layers}
      </div>`;
}

/* Radial geometry: nodes on an ellipse around the core. With an even count
   the first node is rotated half a step so there is no node straight above
   or below the core: the layout stays wide, which is what a card has room
   for. The radii depend on the count so every spoke stays visible between
   the core and its node (about 60 to 140 px) and no node exceeds 1080 px of
   total width. Node heights are estimated; the CSS centres each node on its
   point. */
const RADIAL = {
  radii: { 3: [400, 290], 4: [470, 300], 5: [400, 280], 6: [390, 270] },
  core: 120, node: 190, nodeNoSubtitle: 120, margin: 16,
};

function radial(b, i) {
  const R = RADIAL, n = b.nodos.length;
  const [rx, ry] = R.radii[n];
  const start = n % 2 ? -90 : -90 + 180 / n;
  const pts = b.nodos.map((_, k) => {
    const a = (start + k * 360 / n) * Math.PI / 180;
    return [Math.round(rx * Math.cos(a)), Math.round(ry * Math.sin(a))];
  });
  const nh = b.nodos.some(x => x.bajada) ? R.node : R.nodeNoSubtitle;
  const top = Math.min(-R.core, ...pts.map(p => p[1] - nh / 2)) - R.margin;
  const bottom = Math.max(R.core, ...pts.map(p => p[1] + nh / 2)) + R.margin;
  const cy = -top;

  const lines = b.nodos.map((x, k) =>
    `<line${x.foco ? ' class="foco"' : ''} x1="0" y1="0" x2="${pts[k][0]}" y2="${pts[k][1]}" pathLength="1"/>`).join('');
  const nodes = b.nodos.map((x, k) => `
        <div class="rad-nodo${x.foco ? ' foco' : ''}" style="left:calc(50% + ${pts[k][0]}px); top:${cy + pts[k][1]}px; --c:${k}">
          ${x.icono ? icon(x.icono, 'rad-icono') : ''}
          <p class="titulo">${enf(x.titulo)}</p>
          ${x.bajada ? `<p class="bajada">${neg(x.bajada)}</p>` : ''}
        </div>`).join('');

  return `<div class="b-radial reveal" style="--i:${i}; height:${bottom - top}px;">
        <svg class="rad-lineas" style="top:${cy}px">${lines}</svg>
        <div class="rad-centro" style="top:${cy}px">
          ${b.centro.icono ? icon(b.centro.icono, 'rad-icono') : ''}
          <p class="titulo">${enf(b.centro.titulo)}</p>
        </div>${nodes}
      </div>`;
}

/* Media blocks. A capture is embedded as a data URI, so the board stays a
   single file. A clip is not (it would weigh hundreds of MB): the board links
   to it. Both `src` are written relative to the data file; the HTML can land
   somewhere else (second CLI argument), so the link is recomputed for the
   output folder. */
const IMAGE_TYPES = { '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.webp': 'image/webp', '.gif': 'image/gif' };
const VIDEO_TYPES = ['.mp4', '.m4v', '.webm'];
const IMAGE_HEAVY = 2 * 1024 * 1024;

/* Pixel size read from the file header, so the <img> holds its height before
   the browser decodes it and the card does not jump while the board opens.
   PNG, GIF, JPEG and WebP; anything unreadable returns {} and the browser
   sizes the image when it loads. */
function imageSize(b) {
  const has = n => b.length >= n;
  if (has(24) && b.readUInt32BE(0) === 0x89504E47) return { width: b.readUInt32BE(16), height: b.readUInt32BE(20) };
  if (has(10) && b.toString('latin1', 0, 3) === 'GIF') return { width: b.readUInt16LE(6), height: b.readUInt16LE(8) };
  if (has(4) && b[0] === 0xFF && b[1] === 0xD8) {
    for (let i = 2; i + 9 < b.length;) {
      if (b[i] !== 0xFF) return {};
      const m = b[i + 1];
      if (m === 0xFF) { i++; continue; }
      if (m >= 0xC0 && m <= 0xCF && m !== 0xC4 && m !== 0xC8 && m !== 0xCC) return { width: b.readUInt16BE(i + 7), height: b.readUInt16BE(i + 5) };
      i += (m === 0x01 || (m >= 0xD0 && m <= 0xD8)) ? 2 : 2 + b.readUInt16BE(i + 2);
    }
    return {};
  }
  if (has(30) && b.toString('latin1', 0, 4) === 'RIFF' && b.toString('latin1', 8, 12) === 'WEBP') {
    const kind = b.toString('latin1', 12, 16);
    if (kind === 'VP8 ') return { width: b.readUInt16LE(26) & 0x3FFF, height: b.readUInt16LE(28) & 0x3FFF };
    if (kind === 'VP8L') { const n = b.readUInt32LE(21); return { width: (n & 0x3FFF) + 1, height: ((n >>> 14) & 0x3FFF) + 1 }; }
    if (kind === 'VP8X') return { width: b.readUIntLE(24, 3) + 1, height: b.readUIntLE(27, 3) + 1 };
  }
  return {};
}

function embedImage(src, base) {
  const file = path.resolve(base, src);
  const buf = fs.readFileSync(file);
  return { src: `data:${IMAGE_TYPES[path.extname(file).toLowerCase()]};base64,${buf.toString('base64')}`, ...imageSize(buf) };
}

function mediaHref(src, ctx) {
  const file = path.resolve(ctx.base, src);
  const rel = path.relative(ctx.dest, file);
  /* On another drive there is no relative path: an absolute file URL. */
  if (path.isAbsolute(rel)) return pathToFileURL(file).href;
  return rel.split(path.sep).map(encodeURIComponent).join('/');
}

/* A row's state pill. activa, pausada and error carry their own colour; a
   state of its own ("hecho", "en curso") takes the `color` of the row. A row
   without `estado` has no pill: a message, a plain line. */
const windowState = f => f.estado === undefined ? ''
  : `<span class="estado ${WINDOW_STATES.includes(f.estado) ? esc(f.estado) : 'propio ' + esc(f.color || 'neutro')}"><i></i>${esc(f.estado)}</span>`;

/* `ctx` ({ base, dest }: the folders of the data file and of the HTML) only
   matters to the blocks that embed or link a file. Without it, `src` goes
   out as written. */
function bloque(b, i, ctx) {
  const rev = `class="{C} reveal" style="--i:${i}"`;
  switch (b.tipo) {
    case 'chapa':
      return `<div ${rev.replace('{C}', 'b-chapa')}><span class="punto"></span><span class="texto">${esc(b.texto)}</span></div>`;

    case 'titular':
      return `<div ${rev.replace('{C}', 'b-titular')}>
        ${b.eyebrow ? `<p class="t-eyebrow">${esc(b.eyebrow)}</p>` : ''}
        ${b.rule === false ? '' : '<div class="rule"></div>'}
        <h2 class="${b.escala || 't-h1'}">${enf(b.texto)}</h2>
      </div>`;

    case 'parrafo':
      return `<p ${rev.replace('{C}', 'b-parrafo t-body t-body-soft')}>${neg(b.texto)}</p>`;

    case 'destacado':
      return `<div ${rev.replace('{C}', 'b-destacado' + (b.color ? ' ' + b.color : ''))}>
        <p class="t-body">${neg(b.texto)}</p>
      </div>`;

    case 'grilla': {
      const cols = b.columnas || (b.items.length <= 2 ? 2 : 3);
      const items = b.items.map((it, k) => `
        <div class="b-item${it.foco ? ' foco' : ''}">
          ${it.icono ? icon(it.icono, 'icono') : it.num !== undefined ? `<span class="num">${esc(it.num)}</span>` : (it.foco ? '' : `<span class="num">${String(k + 1).padStart(2, '0')}</span>`)}
          <p class="titulo">${enf(it.titulo)}</p>
          ${it.bajada ? `<p class="bajada">${neg(it.bajada)}</p>` : ''}
        </div>`).join('');
      return `<div ${rev.replace('{C}', 'b-grilla c' + cols)}>${items}</div>`;
    }

    case 'numeros':
      return `<div ${rev.replace('{C}', 'b-numeros')}>
        <div class="col"><span class="rotulo">${esc(b.izq.rotulo)}</span><span class="cifra">${esc(b.izq.cifra)}</span><span class="pie">${esc(b.izq.pie)}</span></div>
        <div class="filo"></div>
        <div class="col alt"><span class="rotulo">${esc(b.der.rotulo)}</span><span class="cifra">${esc(b.der.cifra)}</span><span class="pie">${esc(b.der.pie)}</span></div>
      </div>`;

    case 'tabla':
      return `<div ${rev.replace('{C}', 'b-tabla')}>${b.filas.map(f =>
        `<div class="fila"><span class="clave">${esc(f.clave)}</span><span class="valor">${enf(f.valor)}</span></div>`).join('')}</div>`;

    /* `casillero: true` puts an empty box beside each line: a sheet for the
       viewer to fill in. */
    case 'lineas':
      return `<div ${rev.replace('{C}', 'b-titular' + (b.casillero ? ' b-casilleros' : ''))}>${b.items.map(l =>
        b.casillero ? `<p class="t-mono c-cream linea-casillero"><i class="casillero"></i><span>${esc(l)}</span></p>` : `<p class="t-mono c-cream">${esc(l)}</p>`).join('')}</div>`;

    case 'cifra':
      return `<div ${rev.replace('{C}', 'b-cifra' + (b.color ? ' ' + b.color : ''))}><span class="valor">${esc(b.valor)}</span><span class="rotulo">${esc(b.rotulo)}</span></div>`;

    case 'piramide':
      return pyramid(b, i);

    case 'radial':
      return radial(b, i);

    /* `foco` lights one or more steps (by `titulo`) and switches the rest
       off, like the pyramid. `compacta` is the "you are here" strip: number
       and title on one line, no icon and no subtitle. */
    case 'flujo': {
      const lit = b.foco === undefined ? null : [].concat(b.foco);
      const compact = !!b.compacta;
      const steps = b.pasos.map((p, k) => {
        const cls = (p.futuro ? ' futuro' : '') + (lit && lit.includes(p.titulo) ? ' foco' : '');
        const num = `<span class="num">${String(k + 1).padStart(2, '0')}</span>`;
        const arrow = k === 0 ? '' : `
        <div class="flujo-flecha${p.futuro ? ' futuro' : ''}" style="--c:${k - 0.5}"><svg viewBox="0 0 52 24"><path d="M3 12 H40"/><polygon points="36,4 50,12 36,20"/></svg></div>`;
        if (compact) return `${arrow}
        <div class="flujo-paso${cls}" style="--c:${k}">${num}<p class="titulo">${enf(p.titulo)}</p></div>`;
        return `${arrow}
        <div class="flujo-paso${cls}" style="--c:${k}">
          ${p.icono ? icon(p.icono, 'paso-icono') : num}
          <p class="titulo">${enf(p.titulo)}</p>
          ${p.bajada ? `<p class="bajada">${neg(p.bajada)}</p>` : ''}
        </div>`;
      }).join('');
      const slots = b.columnas || b.pasos.length;
      const cls = ['b-flujo', 'c' + slots, compact ? 'compacta' : '', lit ? 'con-foco' : ''].filter(Boolean).join(' ');
      return `<div class="${cls} reveal" style="--i:${i}; --s:${slots}">${steps}
      </div>`;
    }

    case 'convergencia': {
      const box = (o, cls) => `
        <div class="${cls}">
          ${o.icono ? icon(o.icono, 'conv-icono') : ''}
          <p class="titulo">${enf(o.titulo)}</p>
          ${o.bajada ? `<p class="bajada">${neg(o.bajada)}</p>` : ''}
          ${o.chips && o.chips.length ? `<div class="conv-chips">${o.chips.map(c => `<span class="conv-chip"><i></i>${esc(c)}</span>`).join('')}</div>` : ''}
        </div>`;
      /* The origins sit in two columns with an 8% gap, so their centres fall
         at 23% and 77% of the width: the arrows are drawn on a 1000-wide
         viewBox that scales with the block and land on the destination.
         Three origins go in three columns with a 5% gap: centres at 15%, 50%
         and 85%. */
      const three = b.origenes.length === 3;
      const arrows = three
        ? '<svg class="conv-flechas" viewBox="0 0 1000 170"><path d="M150 0 C150 96 452 66 452 150"/><path d="M500 0 V150"/><path d="M850 0 C850 96 548 66 548 150"/><polygon points="440,146 464,146 452,168"/><polygon points="488,146 512,146 500,168"/><polygon points="536,146 560,146 548,168"/></svg>'
        : '<svg class="conv-flechas" viewBox="0 0 1000 170"><path d="M230 0 C230 96 468 66 468 150"/><path d="M770 0 C770 96 532 66 532 150"/><polygon points="456,146 480,146 468,168"/><polygon points="520,146 544,146 532,168"/></svg>';
      return `<div ${rev.replace('{C}', 'b-convergencia' + (three ? ' tres' : '') + (b.color ? ' ' + b.color : ''))}>
        <div class="conv-origenes">${b.origenes.map(o => box(o, 'conv-origen')).join('')}
        </div>
        ${arrows}${box(b.destino, 'conv-destino')}
      </div>`;
    }

    /* A logo is an "l-..." symbol of the shared sprite, or a file, usually a
       client's wordmark: { src, alt, fondo }. The file is embedded like an
       imagen. */
    case 'logos': {
      const tile = it => {
        if (typeof it === 'string') return `<span class="logo-tile"><svg class="logo"><use href="#${esc(it)}"/></svg></span>`;
        const img = ctx ? embedImage(it.src, ctx.base) : { src: it.src };
        return `<span class="logo-tile imagen${it.fondo === 'claro' ? ' claro' : ''}"><img class="logo-img" src="${escAttr(img.src)}" alt="${escAttr(it.alt)}" draggable="false"></span>`;
      };
      return `<div ${rev.replace('{C}', 'b-logos')}>
        <div class="logo-row">${b.items.map(it => tile(it)).join('')}</div>
        ${b.pie ? `<p class="pie">${esc(b.pie)}</p>` : ''}
      </div>`;
    }

    case 'ventana': {
      const withTime = b.filas.some(f => f.hora);
      const rows = b.filas.map((f, k) => `
          <div class="v-fila" style="--c:${k}">
            ${withTime ? `<span class="hora">${esc(f.hora || '')}</span>` : ''}
            <div class="v-texto"><p class="nombre">${esc(f.nombre)}</p>${f.detalle ? `<p class="detalle">${esc(f.detalle)}</p>` : ''}</div>
            ${windowState(f)}
          </div>`).join('');
      return `<div ${rev.replace('{C}', 'b-ventana' + (withTime ? '' : ' sin-hora'))}>
        <div class="ui-barra">
          <div class="ui-semaforo"><i></i><i></i><i></i></div>
          <p class="ui-titulo">${esc(b.titulo)}</p>
          <span class="ui-etiqueta">${esc(b.etiqueta)}</span>
          <img class="ui-marca" alt="">
        </div>
        <div class="v-filas">${rows}
        </div>
      </div>`;
    }

    case 'imagen': {
      const img = ctx ? embedImage(b.src, ctx.base) : { src: b.src };
      const size = img.width && img.height ? ` width="${img.width}" height="${img.height}"` : '';
      return `<figure class="b-imagen reveal" style="--i:${i}${b.ancho ? `; width:${b.ancho}px` : ''}">
        <div class="medio-marco">
          <img src="${escAttr(img.src)}" alt="${escAttr(b.alt)}"${size} draggable="false">
          ${b.etiqueta ? `<span class="medio-etiqueta">${esc(b.etiqueta)}</span>` : ''}
        </div>
        ${b.pie ? `<figcaption class="pie">${esc(b.pie)}</figcaption>` : ''}
      </figure>`;
    }

    /* No autoplay and no browser controls: the motor plays it with Enter or
       a click, and cuts the stretch between data-inicio and data-fin. */
    case 'video': {
      const href = ctx ? mediaHref(b.src, ctx) : b.src;
      const stretch = ['inicio', 'fin'].filter(k => b[k] !== undefined).map(k => ` data-${k}="${b[k]}"`).join('');
      return `<figure class="b-video reveal" style="--i:${i}${b.ancho ? `; width:${b.ancho}px` : ''}">
        <div class="medio-marco">
          <video src="${escAttr(href)}" preload="auto"${stretch} disablepictureinpicture disableremoteplayback></video>
          <span class="video-play"><svg viewBox="0 0 24 24"><path d="M8 5.5v13l10.5-6.5z"/></svg></span>
          <span class="video-progreso"><i></i></span>
        </div>
        ${b.pie ? `<figcaption class="pie">${esc(b.pie)}</figcaption>` : ''}
      </figure>`;
    }

    default:
      throw new Error(`bloque desconocido: "${b.tipo}"`);
  }
}

/* Consecutive `cifra` blocks share one row: stacked they read as a list,
   side by side they read as a comparison of scale. Any other block renders
   exactly as before. */
function renderBody(blocks, ctx) {
  const out = [];
  for (let i = 0; i < blocks.length; i++) {
    if (blocks[i].tipo === 'cifra' && blocks[i + 1] && blocks[i + 1].tipo === 'cifra') {
      const row = [];
      for (; blocks[i] && blocks[i].tipo === 'cifra'; i++) row.push(bloque(blocks[i], i, ctx));
      i--;
      out.push(`<div class="b-cifras">${row.join('')}</div>`);
    } else {
      out.push(bloque(blocks[i], i, ctx));
    }
  }
  return out;
}

function tarjeta(t, ctx) {
  const cls = ['tarjeta', t.superficie, t.clase].filter(Boolean).join(' ');
  const cuerpo = renderBody(t.bloques || [], ctx).join('\n      ');
  return `    <section class="${cls}" data-id="${esc(t.id)}" style="left:${t.en[0]}px; top:${t.en[1]}px; width:${t.ancho || 1400}px;">
      ${cuerpo}
    </section>`;
}

function anotacion(a) {
  const cls = ['anotacion', a.color, a.grande ? 'grande' : ''].filter(Boolean).join(' ');
  return `    <div class="${cls}" data-id="${esc(a.id)}" style="left:${a.en[0]}px; top:${a.en[1]}px;">${esc(a.texto)}</div>`;
}

/* =========================================================================
   2. FLECHAS A MANO

   El temblor se genera en el BROWSER al bootear, no aca: las flechas pueden
   atarse al alto real de una tarjeta, que depende del wrapping del texto. El
   builder solo escribe los extremos; el motor dibuja.
   ========================================================================= */

const JS_FLECHAS = `
/* Trazo hecho a mano: la misma bezier dibujada dos veces con las manijas
   apenas movidas al azar. Semilla fija por flecha, asi no cambia entre
   recargas. Sin librerias: rough.js seria una dependencia de red y rompe el
   archivo autocontenido. */
window.DIBUJAR_FLECHAS = function () {
  var svg = document.querySelector('.flechas');
  if (!svg || !window.FLECHAS) return;
  function rnd(seed) { var x = Math.sin(seed) * 10000; return x - Math.floor(x); }
  window.FLECHAS.forEach(function (f, i) {
    var x1 = f.de[0], y1 = f.de[1], x2 = f.a[0], y2 = f.a[1];
    var curva = f.curva === undefined ? 0.25 : f.curva;
    var dx = x2 - x1, dy = y2 - y1;
    /* Manijas perpendiculares al eje: es lo que da el arco. */
    var mx = -dy * curva, my = dx * curva;
    var color = f.color || 'teal';
    for (var p = 0; p < 2; p++) {
      var j = 14 * (p === 0 ? 1 : -1);
      var c1x = x1 + dx * 0.3 + mx + (rnd(i * 7 + p) - 0.5) * j;
      var c1y = y1 + dy * 0.3 + my + (rnd(i * 13 + p) - 0.5) * j;
      var c2x = x1 + dx * 0.7 + mx + (rnd(i * 17 + p) - 0.5) * j;
      var c2y = y1 + dy * 0.7 + my + (rnd(i * 23 + p) - 0.5) * j;
      var d = 'M' + x1 + ',' + y1 + ' C' + c1x + ',' + c1y + ' ' + c2x + ',' + c2y + ' ' + x2 + ',' + y2;
      var el = document.createElementNS('http://www.w3.org/2000/svg', 'path');
      el.setAttribute('class', 'trazo ' + color + (p ? ' pasada-2' : ''));
      el.setAttribute('d', d);
      svg.appendChild(el);
      if (p === 0) {
        /* La punta se orienta con la tangente final real del trazo. */
        var ang = Math.atan2(y2 - c2y, x2 - c2x) * 180 / Math.PI;
        var pt = document.createElementNS('http://www.w3.org/2000/svg', 'path');
        pt.setAttribute('class', 'punta ' + color);
        pt.setAttribute('transform', 'translate(' + x2 + ',' + y2 + ') rotate(' + ang + ')');
        pt.setAttribute('d', 'M0,0 L-26,-12 L-20,0 L-26,12 Z');
        svg.appendChild(pt);
      }
    }
  });
};
`;

/* =========================================================================
   3. VALIDACION
   ========================================================================= */

/* Required fields of the visual blocks. The text blocks keep their old
   behaviour: a missing field there shows up as an empty element. */
const FIGURE_COLORS = ['coral', 'arena', 'ambar'];
const WINDOW_STATES = ['activa', 'pausada', 'error'];
const WINDOW_COLORS = ['teal', 'arena', 'coral', 'neutro'];

/* `base` is the folder of the data file. Without it the media files are not
   looked up on disk; the CLI always passes it. */
function validateBlock(b, id, errores, avisos, base) {
  const err = m => errores.push(`"${id}": ${m}`);
  const warn = m => avisos.push(`"${id}": ${m}`);
  const empty = v => v === undefined || v === null || String(v).trim() === '';
  const list = (v, min, max) => Array.isArray(v) && v.length >= min && v.length <= max;
  const checkIcon = (v, where) => {
    if (v !== undefined && !(typeof v === 'string' && v.startsWith('i-'))) {
      err(`${where}: \`icono\` tiene que ser un icono de trazo ("i-..."), no ${JSON.stringify(v)}. Los logos van en un bloque \`logos\`.`);
    }
  };
  /* A media path is relative to the data file, so the board keeps working on
     another machine, and the file has to exist before anything is written. */
  const checkFile = (src, block, types, formats, then) => {
    if (empty(src)) return err(`${block} sin \`src\`.`);
    if (typeof src !== 'string' || path.isAbsolute(src) || /^[a-z][a-z0-9+.-]*:/i.test(src)) {
      return err(`${block}: \`src\` va relativo al archivo de datos, no ${JSON.stringify(src)}.`);
    }
    if (!types.includes(path.extname(src).toLowerCase())) return err(`${block}: "${src}" no tiene un formato que va. ${formats}`);
    if (!base) return;
    const file = path.resolve(base, src);
    if (!fs.existsSync(file) || !fs.statSync(file).isFile()) return err(`${block}: no existe "${src}" (se busco en ${file}).`);
    if (then) then(file);
  };
  const checkWidth = (v, block) => {
    if (v !== undefined && !(typeof v === 'number' && v > 0)) err(`${block}: \`ancho\` es un numero de px.`);
  };

  switch (b.tipo) {
    case 'grilla':
      (b.items || []).forEach((it, k) => checkIcon(it.icono, `grilla, item ${k + 1}`));
      break;

    case 'cifra':
      if (empty(b.valor)) err('cifra sin `valor`.');
      if (empty(b.rotulo)) err('cifra sin `rotulo`.');
      if (b.color !== undefined && !FIGURE_COLORS.includes(b.color)) err(`cifra: \`color\` es coral, arena o ambar, no "${b.color}".`);
      if (!empty(b.valor) && String(b.valor).length > 5) warn(`la cifra "${b.valor}" es larga: a 176px puede no entrar, sobre todo en una fila de cifras.`);
      break;

    case 'piramide': {
      if (!list(b.capas, 2, Infinity)) { err('piramide: `capas` tiene que ser una lista de al menos 2 capas, de la cima a la base.'); break; }
      /* `num` is optional: without it the layer shows icon and name. Written
         and empty, it is still a mistake. */
      b.capas.forEach((c, k) => {
        if (c.num !== undefined && empty(c.num)) err(`piramide, capa ${k + 1}: falta \`num\`.`);
        if (empty(c.nombre)) err(`piramide, capa ${k + 1}: falta \`nombre\`.`);
        checkIcon(c.icono, `piramide, capa ${k + 1}`);
      });
      if (b.ancho !== undefined && !(typeof b.ancho === 'number' && b.ancho > 0)) err('piramide: `ancho` es un numero de px.');
      else pyramidOverflow(b).forEach(warn);
      if (b.capas.length > 6) warn(`piramide de ${b.capas.length} capas: mas de 6 deja de leerse de un golpe.`);
      if (b.foco !== undefined && !b.capas.some(c => c.nombre === b.foco)) err(`piramide: el \`foco\` "${b.foco}" no coincide con el \`nombre\` de ninguna capa.`);
      if (b.compacta) {
        const ignored = ['marco', 'cima'].filter(k => b[k] !== undefined);
        if (b.capas.some(c => c.bajada)) ignored.push('bajada');
        if (b.capas.some(c => c.icono)) ignored.push('icono');
        if (ignored.length) warn(`la piramide compacta no dibuja ${ignored.join(', ')}: se ignora.`);
      }
      break;
    }

    case 'radial':
      if (!b.centro || empty(b.centro.titulo)) err('radial sin `centro: { titulo }`.');
      else checkIcon(b.centro.icono, 'radial, centro');
      if (!list(b.nodos, 3, 6)) { err('radial: `nodos` tiene que ser una lista de 3 a 6 nodos.'); break; }
      b.nodos.forEach((x, k) => {
        if (empty(x.titulo)) err(`radial, nodo ${k + 1}: falta \`titulo\`.`);
        checkIcon(x.icono, `radial, nodo ${k + 1}`);
      });
      if (b.nodos.filter(x => x.foco).length > 1) warn('radial con mas de un nodo en `foco`: el foco funciona porque es uno solo.');
      break;

    case 'flujo':
      if (!list(b.pasos, 2, 4)) { err('flujo: `pasos` tiene que ser una lista de 2 a 4 pasos.'); break; }
      b.pasos.forEach((p, k) => {
        if (empty(p.titulo)) err(`flujo, paso ${k + 1}: falta \`titulo\`.`);
        checkIcon(p.icono, `flujo, paso ${k + 1}`);
      });
      if (b.columnas !== undefined && !(Number.isInteger(b.columnas) && b.columnas >= b.pasos.length && b.columnas <= 4)) {
        err(`flujo: \`columnas\` va de ${b.pasos.length} (la cantidad de pasos) a 4. El flujo es una sola fila.`);
      }
      if (b.foco !== undefined) {
        const lit = [].concat(b.foco);
        if (!lit.length || !lit.every(x => typeof x === 'string')) err('flujo: `foco` es el `titulo` de un paso, o una lista de titulos.');
        else lit.filter(x => !b.pasos.some(p => p.titulo === x)).forEach(x => err(`flujo: el \`foco\` "${x}" no coincide con el \`titulo\` de ningun paso.`));
      }
      if (b.compacta) {
        const ignored = ['bajada', 'icono'].filter(k => b.pasos.some(p => p[k] !== undefined));
        if (ignored.length) warn(`el flujo compacto no dibuja ${ignored.join(' ni ')}: se ignora.`);
      }
      break;

    case 'convergencia':
      if (!list(b.origenes, 2, 3)) err('convergencia: `origenes` tiene que ser una lista de 2 o 3.');
      else b.origenes.forEach((o, k) => {
        if (!o || empty(o.titulo)) err(`convergencia, origen ${k + 1}: falta \`titulo\`.`);
        else {
          checkIcon(o.icono, `convergencia, origen ${k + 1}`);
          if (o.chips !== undefined && !(Array.isArray(o.chips) && o.chips.every(x => typeof x === 'string'))) err(`convergencia, origen ${k + 1}: \`chips\` es una lista de textos.`);
        }
      });
      if (!b.destino || empty(b.destino.titulo)) err('convergencia sin `destino: { titulo }`.');
      else checkIcon(b.destino.icono, 'convergencia, destino');
      if (b.color !== undefined && !['coral', 'arena'].includes(b.color)) err(`convergencia: \`color\` es coral o arena, no "${b.color}".`);
      break;

    case 'logos':
      if (!list(b.items, 1, Infinity)) { err('logos: `items` tiene que ser una lista de ids de logo ("l-...").'); break; }
      b.items.forEach(l => {
        /* A logo from a file: { src, alt, fondo }. */
        if (l && typeof l === 'object' && !Array.isArray(l)) {
          checkFile(l.src, 'logos', Object.keys(IMAGE_TYPES), 'Va png, jpg, webp o gif.');
          if (empty(l.alt)) err(`logos: el logo ${JSON.stringify(l.src)} va sin \`alt\`. Va el nombre de la marca.`);
          if (l.fondo !== undefined && l.fondo !== 'claro') err(`logos: \`fondo\` es claro, no ${JSON.stringify(l.fondo)}. Es para un logo oscuro, que sobre la baldosa oscura no se ve.`);
        } else if (!(typeof l === 'string' && l.startsWith('l-'))) {
          err(`logos: ${JSON.stringify(l)} no es un logo. Los logos empiezan con "l-"; un icono de trazo no va en esta fila.`);
        }
      });
      if (b.items.length > 6) warn(`logos: ${b.items.length} logos en una fila. Mas de 6 deja de ser un stack y pasa a ser un catalogo.`);
      break;

    case 'ventana':
      if (empty(b.titulo)) err('ventana sin `titulo`.');
      if (empty(b.etiqueta)) err('ventana sin `etiqueta`. Es obligatoria: una pantalla simulada dice a la vista que sus datos son de ejemplo.');
      if (!list(b.filas, 1, Infinity)) { err('ventana: `filas` tiene que ser una lista de al menos una fila.'); break; }
      /* Without `estado` the row has no pill. A state of its own needs its
         `color`: that is what keeps a typo ("activo") from passing as one. */
      b.filas.forEach((f, k) => {
        if (empty(f.nombre)) err(`ventana, fila ${k + 1}: falta \`nombre\`.`);
        if (f.estado === undefined) return;
        if (WINDOW_STATES.includes(f.estado)) {
          if (f.color !== undefined) warn(`ventana, fila ${k + 1}: \`color\` solo va con un estado propio; ${f.estado} ya tiene el suyo.`);
        } else if (empty(f.estado) || !WINDOW_COLORS.includes(f.color)) {
          err(`ventana, fila ${k + 1}: \`estado\` es activa, pausada o error, no ${JSON.stringify(f.estado)}. Para un estado propio ("hecho", "en curso"), sumale \`color\`: ${WINDOW_COLORS.join(', ')}.`);
        }
      });
      break;

    case 'imagen':
      checkFile(b.src, 'imagen', Object.keys(IMAGE_TYPES), 'Va png, jpg, webp o gif.', file => {
        const bytes = fs.statSync(file).size;
        if (bytes > IMAGE_HEAVY) warn(`imagen: "${b.src}" pesa ${(bytes / 1048576).toFixed(1)} MB y va incrustada en el HTML. Si es una captura, conviene exportarla en JPG o WebP.`);
      });
      if (empty(b.alt)) err('imagen sin `alt`. Va una frase que diga que muestra la captura.');
      checkWidth(b.ancho, 'imagen');
      break;

    case 'video': {
      checkFile(b.src, 'video', VIDEO_TYPES, 'Va mp4 o webm. Para pasarlo: ffmpeg -i <clip> -c:v libx264 -c:a aac <clip>.mp4');
      const seconds = k => b[k] === undefined || (typeof b[k] === 'number' && isFinite(b[k]) && b[k] >= 0);
      ['inicio', 'fin'].forEach(k => {
        if (!seconds(k)) err(`video: \`${k}\` va en segundos, como numero (83 para 1:23), no ${JSON.stringify(b[k])}.`);
      });
      if (typeof b.inicio === 'number' && typeof b.fin === 'number' && b.fin <= b.inicio) err('video: `fin` tiene que ser mayor que `inicio`.');
      checkWidth(b.ancho, 'video');
      break;
    }
  }
}

/* The walk with the arrow keys: card ids, in order. A card can come back
   (going back to it later in the video); one left out is a warning. */
function validateWalk(t, errores, avisos) {
  if (t.recorrido === undefined) return;
  if (!Array.isArray(t.recorrido) || !t.recorrido.length) {
    errores.push('`recorrido` es una lista de ids de tarjeta, en el orden en que se recorren.');
    return;
  }
  const cards = new Set((t.tarjetas || []).map(c => c.id));
  const notes = new Set((t.anotaciones || []).map(a => a.id));
  const seen = new Map();
  t.recorrido.forEach((id, k) => {
    if (typeof id !== 'string') errores.push(`recorrido, paso ${k + 1}: va el id de una tarjeta, no ${JSON.stringify(id)}.`);
    else if (notes.has(id)) errores.push(`recorrido, paso ${k + 1}: "${id}" es una anotacion. El recorrido va de tarjeta en tarjeta.`);
    else if (!cards.has(id)) errores.push(`recorrido, paso ${k + 1}: no hay ninguna tarjeta "${id}".`);
    else seen.set(id, (seen.get(id) || 0) + 1);
  });
  for (const [id, n] of seen) {
    if (n > 1) avisos.push(`"${id}" aparece ${n} veces en el recorrido. Si es para volver a esa tarjeta, esta bien.`);
  }
  const out = [...cards].filter(id => !seen.has(id));
  if (out.length) avisos.push(`${out.length} tarjeta(s) fuera del recorrido: ${out.map(x => `"${x}"`).join(', ')}. Las flechas no pasan por ahi.`);
}

/* The part of the window both OBS outputs show, as % margins from each edge.
   A missing side is 0. */
function validateSafeArea(t, errores) {
  const a = t.area_segura;
  if (a === undefined) return;
  const sides = ['izquierda', 'derecha', 'arriba', 'abajo'];
  if (!a || typeof a !== 'object' || Array.isArray(a)) {
    errores.push('`area_segura` es un objeto con izquierda, derecha, arriba y abajo, en % de la ventana.');
    return;
  }
  Object.keys(a).filter(k => !sides.includes(k)).forEach(k => errores.push(`area_segura: "${k}" no es un lado. Van izquierda, derecha, arriba y abajo.`));
  sides.forEach(k => {
    if (a[k] !== undefined && !(typeof a[k] === 'number' && a[k] >= 0 && a[k] < 100)) errores.push(`area_segura: \`${k}\` es un % de la ventana, de 0 a 99, no ${JSON.stringify(a[k])}.`);
  });
  const n = k => (typeof a[k] === 'number' ? a[k] : 0);
  if (n('izquierda') + n('derecha') > 80 || n('arriba') + n('abajo') > 80) errores.push('area_segura: los margenes dejan menos del 20% de la ventana.');
}

function validar(t, base) {
  const errores = [], avisos = [];
  const piezas = [...(t.tarjetas || []), ...(t.anotaciones || [])];
  const ids = new Set();

  for (const p of piezas) {
    if (!p.id) errores.push('hay una pieza sin id.');
    else if (ids.has(p.id)) errores.push(`id duplicado: "${p.id}"`);
    ids.add(p.id);
    if (!Array.isArray(p.en) || p.en.length !== 2) errores.push(`"${p.id}": falta \`en: [x, y]\`.`);
  }

  /* Every string of the piece, at any depth (blocks, items, layers, nodes,
     chips, rows), is reported under the id of the piece that holds it. */
  const textos = [];
  const juntar = (o, id) => { for (const v of Object.values(o)) {
    if (typeof v === 'string') textos.push([id, v]);
    else if (Array.isArray(v)) v.forEach(x => (x && typeof x === 'object') ? juntar(x, id) : (typeof x === 'string' && textos.push([id, x])));
    else if (v && typeof v === 'object') juntar(v, id);
  } };
  piezas.forEach(p => juntar(p, p.id || '?'));

  for (const [id, txt] of textos) {
    if (txt.includes('—')) errores.push(`"${id}": em dash prohibido dentro de oraciones ("${txt.slice(0, 40)}...").`);
    if (/[\u{1F300}-\u{1FAFF}\u{2600}-\u{27BF}]/u.test(txt)) errores.push(`"${id}": emoji. Va icono SVG de trazo.`);
  }

  const fullPyramids = [];
  for (const c of (t.tarjetas || [])) {
    const cardLogos = new Set();
    let clips = 0;
    for (const b of (c.bloques || [])) {
      if (b.tipo === 'titular' && (b.texto.match(/\{\{/g) || []).length > 1) {
        errores.push(`"${c.id}": mas de un {{enfasis}} en un titular.`);
      }
      validateBlock(b, c.id, errores, avisos, base);
      if (b.tipo === 'piramide' && !b.compacta) fullPyramids.push(c.id);
      if (b.tipo === 'video') clips++;
      if (b.tipo === 'logos' && Array.isArray(b.items)) {
        for (const l of b.items) {
          const key = l && typeof l === 'object' ? l.src : l;
          if (cardLogos.has(key)) errores.push(`"${c.id}": el logo "${key}" aparece dos veces en la misma tarjeta. Va una sola vez.`);
          cardLogos.add(key);
        }
      }
    }
    if (clips > 1) avisos.push(`"${c.id}": ${clips} videos en la misma tarjeta. Enter reproduce el mas cercano al centro; los demas, con un clic.`);
  }
  if (fullPyramids.length > 1) {
    errores.push(`hay ${fullPyramids.length} piramides grandes (${fullPyramids.map(x => `"${x}"`).join(', ')}). Va una sola por tablero; en las demas tarjetas, \`compacta: true\`.`);
  }
  validateWalk(t, errores, avisos);
  validateSafeArea(t, errores);
  /* Screen px the arrows never go below when the camera pulls back. */
  if (t.trazo_minimo !== undefined && !(typeof t.trazo_minimo === 'number' && t.trazo_minimo >= 1 && t.trazo_minimo <= 12)) {
    errores.push(`\`trazo_minimo\` es un numero de px de pantalla, de 1 a 12, no ${JSON.stringify(t.trazo_minimo)}.`);
  }

  /* Superposicion: aviso, no error. En un tablero superponer puede ser
     deliberado, y ademas las posiciones definitivas las vas a poner vos
     arrastrando. */
  const cajas = (t.tarjetas || []).map(c => ({ id: c.id, x: c.en[0], y: c.en[1], w: c.ancho || 1400, h: 900 }));
  for (let i = 0; i < cajas.length; i++) for (let j = i + 1; j < cajas.length; j++) {
    const A = cajas[i], B = cajas[j];
    if (A.x < B.x + B.w && B.x < A.x + A.w && A.y < B.y + B.h && B.y < A.y + A.h) {
      avisos.push(`"${A.id}" y "${B.id}" podrian solaparse (alto estimado en 900). Acomodalo arrastrando y exporta con E.`);
    }
  }
  return { errores, avisos };
}

/* =========================================================================
   4. ENSAMBLADO
   ========================================================================= */

function simbolos(t) {
  const quiero = new Set();
  JSON.stringify(t).replace(/"(i-[\w-]+|l-[\w-]+)"/g, (_, id) => quiero.add(id));
  if (!quiero.size) return { svg: '', faltan: [] };
  const fuentes = [leer(ICONOS), leer(LOGOS)].join('\n');
  const out = [], faltan = [];
  for (const id of quiero) {
    const m = fuentes.match(new RegExp(`<symbol[^>]*id="${id}"[\\s\\S]*?</symbol>`, 'm'));
    if (m) out.push(m[0]); else faltan.push(id);
  }
  return { svg: out.join('\n    '), faltan };
}

/* Python, como lo busca el panel: STUDIO_PYTHON, el .venv del repositorio, y
   despues python3, python y (en Windows) py, el primero que responde con un
   Python 3. Responder importa: en Windows `python3` puede ser el atajo de la
   tienda, que existe pero no corre. */
function python() {
  const forced = (process.env.STUDIO_PYTHON || '').trim();
  if (forced) return forced;
  const win = process.platform === 'win32';
  const venv = win ? path.join(ROOT, '.venv', 'Scripts', 'python.exe') : path.join(ROOT, '.venv', 'bin', 'python');
  if (fs.existsSync(venv)) return venv;
  for (const cmd of win ? ['python3', 'python', 'py'] : ['python3', 'python']) {
    const r = spawnSync(cmd, ['--version'], { encoding: 'utf8' });
    if (r.status === 0 && /Python 3/.test(`${r.stdout || ''}${r.stderr || ''}`)) return cmd;
  }
  return null;
}

/* La marca, de brand/brand.json por tools/theme/theme.py: el bloque del tema
   (tipografias y colores como variables CSS, entre las marcas brand-theme,
   asi `theme.py apply` lo puede reemplazar despues) y el isotipo como data
   URI, o '' si la marca no tiene. La marca tiene una sola fuente: aca no se
   repite ningun color. */
function marca() {
  const py = python();
  if (!py) throw new Error('no encontre Python 3 (ni el .venv/ del repositorio, ni python3, python o py en el PATH). El tema de la marca sale de tools/theme/theme.py.');
  const correr = args => spawnSync(py, [THEME, ...args], {
    cwd: ROOT, encoding: 'utf8', maxBuffer: 256 * 1024 * 1024,
    env: Object.assign({}, process.env, { PYTHONIOENCODING: 'utf-8' }),
  });
  const head = correr(['head']);
  if (head.status !== 0) throw new Error(`tools/theme/theme.py head fallo: ${String(head.stderr || head.error || '').trim()}`);
  /* Sale con 3 cuando brand.json no tiene isotipo: el tablero va sin el. */
  const iso = correr(['image', 'isotype']);
  if (iso.status !== 0 && iso.status !== 3) throw new Error(`tools/theme/theme.py image isotype fallo: ${String(iso.stderr || iso.error || '').trim()}`);
  return { tema: head.stdout.trim(), isotipo: iso.status === 0 ? iso.stdout.trim() : '' };
}

/* El idioma del contenido, de config.json (por defecto, es). */
function idioma() {
  const texto = leer(path.join(ROOT, 'config.json'));
  if (!texto) return 'es';
  return String(JSON.parse(texto).language || 'es').trim().toLowerCase();
}

/* RECORRIDO, AREA_SEGURA and the minimum stroke of the arrows only go out
   when the data file brings them: a board without them keeps exactly the
   HTML it had. */
function ensamblar(t, ctx, m) {
  const css = fs.readFileSync(path.join(__dirname, 'motor-canvas.css'), 'utf8');
  const js  = fs.readFileSync(path.join(__dirname, 'motor-canvas.js'), 'utf8');
  const { svg } = simbolos(t);

  return `<!DOCTYPE html>
<html lang="${esc(idioma())}">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>${esc(t.titulo)}</title>
${m.tema}
  <!-- Caveat no es de la marca: es la letra a mano de las anotaciones (Google Fonts, SIL OFL). -->
  <link href="https://fonts.googleapis.com/css2?family=Caveat:wght@500;600&display=swap" rel="stylesheet">
  <style>
${css}
  </style>
</head>
<body>

<div id="hint">arrastrar mover &nbsp;&middot;&nbsp; rueda zoom &nbsp;&middot;&nbsp; 0 ver todo &nbsp;&middot;&nbsp; E exportar posiciones &nbsp;&middot;&nbsp; Shift+1..9 guardar vista &nbsp;&middot;&nbsp; F pantalla completa</div>
<div id="zoom"></div>
<div id="aviso"></div>

<svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs>
    ${svg}
</defs></svg>

<div class="tablero">
  <div class="mundo" id="mundo">
    ${t.trazo_minimo ? `<svg class="flechas trazo-minimo" style="--trazo-min:${t.trazo_minimo}"></svg>` : '<svg class="flechas"></svg>'}

${(t.tarjetas || []).map(c => tarjeta(c, ctx)).join('\n\n')}

${(t.anotaciones || []).map(anotacion).join('\n')}
  </div>
</div>

<script>
var TABLERO_ID = ${JSON.stringify(t.slug)};
var FLECHAS = ${JSON.stringify(t.flechas || [], null, 2)};
${t.recorrido ? `var RECORRIDO = ${JSON.stringify(t.recorrido)};\n` : ''}${t.area_segura ? `var AREA_SEGURA = ${JSON.stringify(t.area_segura)};\n` : ''}var ISOTIPO = "${m.isotipo}";
/* Sin isotipo en brand.json, la firma de las ventanas y la marca de agua se sacan. */
document.querySelectorAll('.marca-logo, .ui-marca').forEach(function (el) { if (ISOTIPO) { el.src = ISOTIPO; } else { el.remove(); } });
</script>

<script>
${JS_FLECHAS}
</script>

<script>
${js}
</script>
</body>
</html>
`;
}

/* =========================================================================
   5. CLI
   ========================================================================= */

function main() {
  const args = process.argv.slice(2);
  const soloCheck = args.includes('--check');
  const libres = args.filter(a => !a.startsWith('--'));
  if (!libres[0]) {
    console.error('Uso: node armar-canvas.js <contenido.js> [salida.html] [--check]');
    process.exit(2);
  }
  const t = require(path.resolve(libres[0]));
  /* El tablero aterriza junto a su fuente, que vive en la carpeta del video
     (workspace/videos/<AAAA-MM-DD>-<slug>/). */
  const salida = libres[1] || path.join(
    path.dirname(path.resolve(libres[0])), `CANVAS-${t.slug || 'sin-slug'}.html`
  );
  /* Las rutas de imagen y video van relativas al archivo de datos; el link
     del video se recalcula para la carpeta donde cae el HTML. */
  const ctx = { base: path.dirname(path.resolve(libres[0])), dest: path.dirname(path.resolve(salida)) };

  const { errores, avisos } = validar(t, ctx.base);
  const { faltan } = simbolos(t);
  for (const id of faltan) errores.push(`el simbolo "${id}" no esta en brand/assets/iconos.svg ni en brand/assets/logos.svg. Si es un logo: node .claude/skills/armar-presentacion-yt/assets/traer-logos.js <marca>`);

  for (const a of avisos)  console.log('  aviso  ' + a);
  for (const e of errores) console.error('  ERROR  ' + e);
  if (errores.length) { console.error(`\n${errores.length} error(es). No se escribio nada.`); process.exit(1); }

  const nT = (t.tarjetas || []).length, nA = (t.anotaciones || []).length, nF = (t.flechas || []).length;
  const nB = (t.tarjetas || []).reduce((s, c) => s + (c.bloques || []).length, 0);
  console.log(`\n  ${nT} tarjetas (${nB} bloques), ${nA} anotaciones, ${nF} flechas${Array.isArray(t.recorrido) ? `, recorrido de ${t.recorrido.length} pasos` : ''}`);

  if (soloCheck) { console.log('  --check: todo bien, no se escribio nada.'); return; }

  let m;
  try { m = marca(); } catch (e) { console.error(`  ERROR  ${e.message}\n\nNo se escribio nada.`); process.exit(1); }
  fs.mkdirSync(path.dirname(salida), { recursive: true });
  fs.writeFileSync(salida, ensamblar(t, ctx, m), 'utf8');
  console.log(`  marca: ${m.isotipo ? 'con el isotipo de brand.json' : 'brand.json no tiene isotipo; las ventanas van sin firma'}`);
  console.log(`  escrito: ${salida} (${(fs.statSync(salida).size / 1024).toFixed(0)} KB)`);
}

if (require.main === module) main();
module.exports = { bloque, tarjeta, validar };
