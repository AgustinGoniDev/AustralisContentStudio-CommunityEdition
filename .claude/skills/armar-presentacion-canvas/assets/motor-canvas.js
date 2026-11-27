/* =========================================================================
   MOTOR DEL TABLERO — armar-presentacion-canvas

   Responsabilidades:
     1. Camara libre: arrastrar el fondo = pan, rueda = zoom en el cursor.
        Es el modo, no una excepcion.
     2. Arrastrar una tarjeta o una anotacion = moverla.
     3. Guardar las posiciones solas, y poder exportarlas para versionarlas.
     4. Vistas guardadas opcionales, como atajo para volver a un lugar.
     5. Recorrido: las flechas van de tarjeta en tarjeta, en orden, y
        encuadran cada una sola dentro del area segura. Es un atajo arriba
        de la camara libre, no la reemplaza.
     6. Videos: Enter o un clic los reproducen y los pausan.

   armar-canvas.js lo copia verbatim en el <script> de cada tablero. No
   lleva ningun valor de la marca: los colores son variables del tema.
   ========================================================================= */

(function () {
  'use strict';

  var S_MIN = 0.04, S_MAX = 3;
  var CLAVE = 'tablero:' + (window.TABLERO_ID || document.title);

  var vp    = document.querySelector('.tablero');
  var mundo = document.getElementById('mundo');
  var piezas = Array.prototype.slice.call(mundo.querySelectorAll('[data-id]'));

  /* Camara canonica: centro en coordenadas de MUNDO + escala. Guardar el
     centro y no la traslacion hace que el encuadre sea estable ante un resize. */
  var cam = { cx: 0, cy: 0, s: 1 };

  /* ---- 1. Geometria ------------------------------------------------------
     Un punto de mundo (wx,wy) cae en pantalla en (wx*s + tx, wy*s + ty). */

  function traslacion(c) {
    return { x: window.innerWidth / 2 - c.cx * c.s, y: window.innerHeight / 2 - c.cy * c.s };
  }

  /* snap: redondear la traslacion a entero. Solo al SOLTAR. Con traslacion
     fraccionaria las baselines del texto tiemblan; redondear durante el
     movimiento produce stutter. El frame en reposo es el que queda en el video. */
  function aplicar(snap) {
    var t = traslacion(cam);
    if (snap) { t.x = Math.round(t.x); t.y = Math.round(t.y); }
    mundo.style.transform = 'translate(' + t.x + 'px,' + t.y + 'px) scale(' + cam.s + ')';
    var raiz = document.documentElement.style;
    raiz.setProperty('--cam-x', t.x);
    raiz.setProperty('--cam-y', t.y);
    raiz.setProperty('--cam-s', cam.s);
    var z = document.getElementById('zoom');
    if (z) z.textContent = Math.round(cam.s * 100) + '%';
  }

  function bboxTablero() {
    var x1 = Infinity, y1 = Infinity, x2 = -Infinity, y2 = -Infinity;
    piezas.forEach(function (el) {
      var x = parseFloat(el.style.left), y = parseFloat(el.style.top);
      var w = el.offsetWidth, h = el.offsetHeight;
      if (x < x1) x1 = x;
      if (y < y1) y1 = y;
      if (x + w > x2) x2 = x + w;
      if (y + h > y2) y2 = y + h;
    });
    if (!isFinite(x1)) return { cx: 0, cy: 0, w: 1000, h: 1000 };
    return { cx: (x1 + x2) / 2, cy: (y1 + y2) / 2, w: x2 - x1, h: y2 - y1 };
  }

  /* Encuadre CONTAIN con margen: recortar contenido es el modo de falla. */
  function encuadrarTodo() {
    var b = bboxTablero(), m = 160;
    cam.cx = b.cx; cam.cy = b.cy;
    cam.s = Math.max(S_MIN, Math.min(S_MAX,
      Math.min(window.innerWidth / (b.w + 2 * m), window.innerHeight / (b.h + 2 * m))));
    aplicar(true);
    guardar();
  }

  /* ---- 2. Persistencia ---------------------------------------------------
     Las posiciones se guardan solas. Sin esto, acomodar el tablero se pierde
     al cerrar la pestana y el canvas no sirve para nada. */

  function guardar() {
    try {
      var pos = {};
      piezas.forEach(function (el) {
        pos[el.dataset.id] = [Math.round(parseFloat(el.style.left)), Math.round(parseFloat(el.style.top))];
      });
      localStorage.setItem(CLAVE, JSON.stringify({ pos: pos, cam: cam, vistas: vistas }));
    } catch (e) { /* modo privado, cuota llena: el tablero sigue andando */ }
  }

  function cargar() {
    try {
      var raw = localStorage.getItem(CLAVE);
      if (!raw) return false;
      var d = JSON.parse(raw);
      piezas.forEach(function (el) {
        var p = d.pos && d.pos[el.dataset.id];
        if (p) { el.style.left = p[0] + 'px'; el.style.top = p[1] + 'px'; }
      });
      if (d.vistas) vistas = d.vistas;
      if (d.cam) { cam = d.cam; return true; }
    } catch (e) { /* json corrupto: se arranca de cero */ }
    return false;
  }

  function avisar(txt) {
    var a = document.getElementById('aviso');
    if (!a) return;
    a.textContent = txt;
    a.classList.add('visible');
    clearTimeout(avisar._t);
    avisar._t = setTimeout(function () { a.classList.remove('visible'); }, 1600);
  }

  /* ---- 3. Pan y zoom del tablero ---------------------------------------- */

  var pan = null;
  vp.addEventListener('pointerdown', function (e) {
    if (e.target.closest('[data-id]') && !espacio) return;   /* lo maneja el arrastre de pieza */
    pan = { x: e.clientX, y: e.clientY };
    vp.classList.add('paneando');
    vp.setPointerCapture(e.pointerId);
  });
  vp.addEventListener('pointermove', function (e) {
    if (!pan) return;
    cam.cx -= (e.clientX - pan.x) / cam.s;
    cam.cy -= (e.clientY - pan.y) / cam.s;
    pan = { x: e.clientX, y: e.clientY };
    aplicar();
  });
  function soltarPan(e) {
    if (!pan) return;
    pan = null;
    vp.classList.remove('paneando');
    if (e && vp.hasPointerCapture(e.pointerId)) vp.releasePointerCapture(e.pointerId);
    aplicar(true);
    guardar();
  }
  vp.addEventListener('pointerup', soltarPan);
  vp.addEventListener('pointercancel', soltarPan);

  vp.addEventListener('wheel', function (e) {
    e.preventDefault();
    var f = Math.exp(-e.deltaY * 0.0015);
    var s2 = Math.max(S_MIN, Math.min(S_MAX, cam.s * f));
    /* Mantener quieto el punto de mundo que esta bajo el cursor. */
    var dx = e.clientX - window.innerWidth / 2, dy = e.clientY - window.innerHeight / 2;
    cam.cx = (dx / cam.s + cam.cx) - dx / s2;
    cam.cy = (dy / cam.s + cam.cy) - dy / s2;
    cam.s = s2;
    aplicar();
    clearTimeout(vp._zt);
    vp._zt = setTimeout(function () { aplicar(true); guardar(); }, 220);
  }, { passive: false });

  /* ---- 4. Arrastre de piezas --------------------------------------------
     El delta de pantalla se divide por la escala para convertirlo a unidades
     de mundo: asi la pieza sigue al cursor a cualquier zoom. */

  var arr = null;
  piezas.forEach(function (el) {
    el.addEventListener('pointerdown', function (e) {
      if (espacio) return;                       /* espacio + arrastrar = mover el tablero */
      e.stopPropagation();
      arr = {
        el: el, px: e.clientX, py: e.clientY,
        x: parseFloat(el.style.left), y: parseFloat(el.style.top),
      };
      el.classList.add('movida');
      el.setPointerCapture(e.pointerId);
    });
    el.addEventListener('pointermove', function (e) {
      if (!arr || arr.el !== el) return;
      arr.x += (e.clientX - arr.px) / cam.s;
      arr.y += (e.clientY - arr.py) / cam.s;
      arr.px = e.clientX; arr.py = e.clientY;
      el.style.left = arr.x + 'px';
      el.style.top  = arr.y + 'px';
    });
    function soltar(e) {
      if (!arr || arr.el !== el) return;
      el.style.left = Math.round(arr.x) + 'px';
      el.style.top  = Math.round(arr.y) + 'px';
      el.classList.remove('movida');
      if (e && el.hasPointerCapture(e.pointerId)) el.releasePointerCapture(e.pointerId);
      arr = null;
      guardar();
    }
    el.addEventListener('pointerup', soltar);
    el.addEventListener('pointercancel', soltar);
  });

  /* ---- 5. Teclado -------------------------------------------------------- */

  var espacio = false;
  var vistas = {};

  document.addEventListener('keydown', function (e) {
    if (e.code === 'Space') { espacio = true; vp.style.cursor = 'grab'; e.preventDefault(); return; }

    var k = e.key;
    /* El digito de las vistas sale de la tecla fisica: con Shift, e.key es
       el simbolo ("!" en un teclado latino) y Shift+1..9 nunca guardaba. */
    var digito = !e.ctrlKey && !e.altKey && !e.metaKey && /^Digit[1-9]$/.test(e.code) ? e.code.slice(5)
      : (k >= '1' && k <= '9' ? k : null);
    if (k === '0') { encuadrarTodo(); }
    else if (k === 'f' || k === 'F') {
      if (document.fullscreenElement) document.exitFullscreen();
      else if (document.documentElement.requestFullscreen) document.documentElement.requestFullscreen();
    }
    else if (k === 'e' || k === 'E') {
      /* Exportar posiciones para pegarlas de vuelta en el archivo de datos y
         que queden versionadas en git. Sin esto el trabajo de acomodar el
         tablero vive solo en este browser. */
      var pos = {};
      piezas.forEach(function (el) {
        pos[el.dataset.id] = [Math.round(parseFloat(el.style.left)), Math.round(parseFloat(el.style.top))];
      });
      var txt = JSON.stringify(pos, null, 2);
      if (navigator.clipboard) navigator.clipboard.writeText(txt);
      console.log(txt);
      avisar('posiciones copiadas');
    }
    else if (k === 'r' || k === 'R') {
      if (confirm('Volver las piezas a donde las dejo el generador?')) {
        try { localStorage.removeItem(CLAVE); } catch (err) {}
        location.reload();
      }
    }
    else if (digito) {
      if (e.shiftKey) { vistas[digito] = { cx: cam.cx, cy: cam.cy, s: cam.s }; guardar(); avisar('vista ' + digito + ' guardada'); }
      else if (vistas[digito]) { cam = { cx: vistas[digito].cx, cy: vistas[digito].cy, s: vistas[digito].s }; aplicar(true); }
    }
    /* Lo que sigue va despues de todo lo anterior: ninguna tecla de arriba
       cambia. Con Alt, Ctrl o Cmd es un atajo del browser (Alt+flecha es
       "atras"), y una tecla sostenida no recorre el tablero entero. */
    else if (e.altKey || e.ctrlKey || e.metaKey || e.repeat) { return; }
    else if (k === 'ArrowRight' || k === 'PageDown') { e.preventDefault(); irA(paso + 1); }
    else if (k === 'ArrowLeft' || k === 'PageUp') { e.preventDefault(); irA(paso - 1); }
    else if (k === 'Enter') { e.preventDefault(); alternarVideo(); }
    else if (k === 'g' || k === 'G') { alternarGuia(); }
  });
  document.addEventListener('keyup', function (e) {
    if (e.code === 'Space') { espacio = false; vp.style.cursor = ''; }
  });

  window.addEventListener('resize', function () { aplicar(true); });

  /* ---- 6. Recorrido ------------------------------------------------------
     Las flechas van de tarjeta en tarjeta. El orden sale de RECORRIDO si el
     archivo de datos lo trae; si no, es el orden en que se declararon las
     tarjetas. Cada paso encuadra una sola tarjeta, con margen, dentro del
     area segura: la parte de la ventana que se ve en las dos salidas de OBS
     y que la camara no tapa. */

  /* En % de la ventana, desde cada borde. Es un valor de partida, medido en
     una escena de OBS donde la salida vertical muestra la franja del 14% al
     86% del ancho, con todo el alto, y en la horizontal la camara tapa la
     esquina de abajo a la derecha, desde el 69% del ancho y el 57% del alto.
     Un tablero puede traer la suya en `area_segura`: se mide con G. */
  var AREA_HORIZONTAL = { izquierda: 15, derecha: 32, arriba: 0, abajo: 0 };
  /* Ventana mas alta que ancha, la prueba en 1080x1920: la camara tapa la
     mitad de abajo y queda arriba un recuadro de 1080x960. */
  var AREA_VERTICAL = { izquierda: 0, derecha: 0, arriba: 0, abajo: 50 };

  function areaSegura() {
    var W = window.innerWidth, H = window.innerHeight;
    var a = H > W ? AREA_VERTICAL : (window.AREA_SEGURA || AREA_HORIZONTAL);
    var iz = a.izquierda || 0, de = a.derecha || 0, ar = a.arriba || 0, ab = a.abajo || 0;
    return { x: W * iz / 100, y: H * ar / 100, w: W * (100 - iz - de) / 100, h: H * (100 - ar - ab) / 100 };
  }

  var porId = {};
  piezas.forEach(function (el) { porId[el.dataset.id] = el; });
  var ids = window.RECORRIDO || piezas
    .filter(function (el) { return el.classList.contains('tarjeta'); })
    .map(function (el) { return el.dataset.id; });
  var orden = ids.map(function (id) { return porId[id]; }).filter(Boolean);
  var paso = -1;   /* ninguna todavia: la primera flecha va a la primera tarjeta */

  /* La camara que deja la tarjeta centrada en el area segura, con un margen
     del 6% del lado corto del area. Mide la tarjeta en el momento: si se la
     arrastro, encuadra donde quedo. */
  function encuadreDe(el) {
    var a = areaSegura(), m = 0.06 * Math.min(a.w, a.h);
    var w = el.offsetWidth, h = el.offsetHeight;
    var s = Math.max(S_MIN, Math.min(S_MAX, Math.min((a.w - 2 * m) / w, (a.h - 2 * m) / h)));
    return {
      cx: parseFloat(el.style.left) + w / 2 - (a.x + a.w / 2 - window.innerWidth / 2) / s,
      cy: parseFloat(el.style.top) + h / 2 - (a.y + a.h / 2 - window.innerHeight / 2) / s,
      s: s,
    };
  }

  /* En los extremos no da la vuelta: vuelve a encuadrar la primera o la
     ultima, que sirve para volver despues de mover la camara a mano. */
  function irA(i) {
    if (!orden.length) return;
    /* Con el recorrido en marcha se esta grabando: la ayuda de la esquina y el
       porcentaje de zoom se apagan para que no salgan en camara. */
    document.body.classList.add('en-recorrido');
    paso = Math.max(0, Math.min(orden.length - 1, i));
    pausarVideos();
    volar(encuadreDe(orden[paso]));
    marcarGuia();
  }

  /* El vuelo: pan y zoom juntos por el camino de van Wijk y Nuij, el mismo de
     d3.interpolateZoom. Entre tarjetas vecinas casi no se aleja; en un salto
     largo se aleja lo justo para que se vea por donde pasa. La curva de
     tiempo es la de --ease-scene del motor del deck. Si otra cosa mueve la camara a
     mitad de camino (arrastre, rueda, 0, una vista), el vuelo se corta y gana
     esa otra cosa. */
  var RHO = 1;
  var vuelo = null;

  function cosh(x) { x = Math.exp(x); return (x + 1 / x) / 2; }
  function sinh(x) { x = Math.exp(x); return (x - 1 / x) / 2; }
  function tanh(x) { x = Math.exp(2 * x); return (x - 1) / (x + 1); }

  /* p = [centro x, centro y, ancho visible], en mundo. Devuelve el punto del
     camino para t en [0, 1], y en .S su largo, que da la duracion. */
  function camino(p0, p1) {
    var x0 = p0[0], y0 = p0[1], w0 = p0[2], w1 = p1[2];
    var dx = p1[0] - x0, dy = p1[1] - y0, d2 = dx * dx + dy * dy, r2 = RHO * RHO, f, S;
    if (d2 < 1e-12) {
      S = Math.log(w1 / w0) / RHO;
      f = function (t) { return [x0 + t * dx, y0 + t * dy, w0 * Math.exp(RHO * t * S)]; };
    } else {
      var d1 = Math.sqrt(d2);
      var b0 = (w1 * w1 - w0 * w0 + r2 * r2 * d2) / (2 * w0 * r2 * d1);
      var b1 = (w1 * w1 - w0 * w0 - r2 * r2 * d2) / (2 * w1 * r2 * d1);
      var r0 = Math.log(Math.sqrt(b0 * b0 + 1) - b0);
      S = (Math.log(Math.sqrt(b1 * b1 + 1) - b1) - r0) / RHO;
      f = function (t) {
        var u = w0 / (r2 * d1) * (cosh(r0) * tanh(RHO * t * S + r0) - sinh(r0));
        return [x0 + u * dx, y0 + u * dy, w0 * cosh(r0) / cosh(RHO * t * S + r0)];
      };
    }
    f.S = Math.abs(S);
    return f;
  }

  function volar(destino) {
    var W = window.innerWidth;
    vuelo = null;
    if (window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
      cam = { cx: destino.cx, cy: destino.cy, s: destino.s };
      aplicar(true);
      guardar();
      return;
    }
    var f = camino([cam.cx, cam.cy, W / cam.s], [destino.cx, destino.cy, W / destino.s]);
    var v = vuelo = {
      dur: Math.max(600, Math.min(1400, 500 + 380 * f.S)), t0: null,
      ult: { cx: cam.cx, cy: cam.cy, s: cam.s },
    };
    function cuadro(ts) {
      if (vuelo !== v) return;   /* lo reemplazo otro vuelo */
      if (cam.cx !== v.ult.cx || cam.cy !== v.ult.cy || cam.s !== v.ult.s) { vuelo = null; return; }
      if (v.t0 === null) v.t0 = ts;
      var p = Math.min(1, (ts - v.t0) / v.dur);
      if (p < 1) {
        var q = p < 0.5 ? 4 * p * p * p : 1 - Math.pow(-2 * p + 2, 3) / 2;
        var u = f(q);
        cam = { cx: u[0], cy: u[1], s: W / u[2] };
        v.ult = { cx: cam.cx, cy: cam.cy, s: cam.s };
        aplicar();
        requestAnimationFrame(cuadro);
      } else {
        cam = { cx: destino.cx, cy: destino.cy, s: destino.s };
        vuelo = null;
        aplicar(true);
        guardar();
      }
    }
    requestAnimationFrame(cuadro);
  }

  /* ---- 7. Videos ---------------------------------------------------------
     Sin autoplay y sin los controles del browser, que se verian en camara.
     Enter reproduce o pausa el video mas cercano al centro del area segura;
     un clic, el que se toco. Pasar a otra tarjeta con el recorrido los pausa.
     `data-inicio` y `data-fin` recortan el tramo, en segundos. */

  var videos = Array.prototype.slice.call(mundo.querySelectorAll('.b-video video'));

  function tramo(v) {
    var ini = parseFloat(v.dataset.inicio) || 0, fin = parseFloat(v.dataset.fin);
    if (!(fin > ini)) fin = isFinite(v.duration) ? v.duration : Infinity;
    return { ini: ini, fin: fin };
  }

  function pausarVideos(salvo) {
    videos.forEach(function (v) { if (v !== salvo && !v.paused) v.pause(); });
  }

  /* Arranca del principio del tramo si nunca arranco o si ya llego al final;
     pausado a mitad, sigue de donde estaba. */
  function reproducir(v) {
    var t = tramo(v);
    if (v.ended || v.currentTime < t.ini || v.currentTime >= t.fin - 0.05) v.currentTime = t.ini;
    pausarVideos(v);
    var p = v.play();
    if (p && p.catch) p.catch(function (err) {
      console.warn('no se pudo reproducir ' + v.currentSrc, err);
      avisar('no se pudo reproducir el video');
    });
  }

  function videoEncuadrado() {
    var a = areaSegura(), cx = a.x + a.w / 2, cy = a.y + a.h / 2, mejor = null, dmin = Infinity;
    videos.forEach(function (v) {
      var r = v.getBoundingClientRect();
      if (!r.width || r.right < 0 || r.bottom < 0 || r.left > window.innerWidth || r.top > window.innerHeight) return;
      var d = Math.pow(r.left + r.width / 2 - cx, 2) + Math.pow(r.top + r.height / 2 - cy, 2);
      if (d < dmin) { dmin = d; mejor = v; }
    });
    return mejor;
  }

  /* Si algo suena, Enter lo pausa; si no, reproduce el de la tarjeta que se
     esta mostrando. */
  function alternarVideo() {
    if (videos.some(function (v) { return !v.paused; })) { pausarVideos(); return; }
    var v = videoEncuadrado();
    if (v) reproducir(v);
  }

  /* El fin del tramo se vigila cuadro a cuadro: timeupdate llega cada 250 ms
     y se pasaria de largo. De paso avanza la barra de progreso. */
  function vigilar(v) {
    if (v.paused) { v._vigilado = false; return; }
    var t = tramo(v);
    if (v.currentTime >= t.fin) v.pause();
    if (isFinite(t.fin)) v.parentNode.style.setProperty('--progreso', Math.max(0, Math.min(1, (v.currentTime - t.ini) / (t.fin - t.ini))));
    requestAnimationFrame(function () { vigilar(v); });
  }

  videos.forEach(function (v) {
    var bloque = v.closest('.b-video');
    /* Que se vea el primer cuadro del tramo. Un archivo local puede tener la
       metadata lista antes de que corra este script: por eso tambien ahora. */
    function alInicio() {
      var t = tramo(v);
      if (t.ini && v.currentTime < t.ini) v.currentTime = t.ini;
    }
    v.addEventListener('loadedmetadata', alInicio);
    if (v.readyState >= 1) alInicio();
    v.addEventListener('play', function () {
      bloque.classList.add('reproduciendo');
      if (!v._vigilado) { v._vigilado = true; vigilar(v); }
    });
    v.addEventListener('pause', function () { bloque.classList.remove('reproduciendo'); });
    v.addEventListener('ended', function () { bloque.classList.remove('reproduciendo'); });
    v.addEventListener('error', function () { console.warn('no se pudo cargar el video ' + v.getAttribute('src')); });
  });

  /* Un clic sobre el video lo reproduce o lo pausa. La tarjeta captura el
     puntero para poder arrastrarse, asi que el clic se escucha en ella; si el
     puntero se movio, fue un arrastre y no un clic. */
  var toque = null;
  piezas.forEach(function (el) {
    if (!el.querySelector('.b-video')) return;
    el.addEventListener('pointerdown', function (e) {
      var marco = !espacio && e.target.closest('.b-video .medio-marco');
      toque = marco ? { v: marco.querySelector('video'), x: e.clientX, y: e.clientY } : null;
    });
    el.addEventListener('pointerup', function (e) {
      var t = toque;
      toque = null;
      if (!t || Math.abs(e.clientX - t.x) + Math.abs(e.clientY - t.y) > 6) return;
      if (t.v.paused) reproducir(t.v); else t.v.pause();
    });
  });

  /* ---- 8. Guia de ensayo -------------------------------------------------
     G muestra el contorno del area segura y en que paso del recorrido se
     esta. Arranca apagada: en camara no aparece nada que no sea el tablero. */

  var guia = null;

  function marcarGuia() {
    if (!guia) return;
    var a = areaSegura();
    guia.style.left = a.x + 'px';
    guia.style.top = a.y + 'px';
    guia.style.width = a.w + 'px';
    guia.style.height = a.h + 'px';
    guia.firstChild.textContent = paso < 0
      ? 'recorrido de ' + orden.length + ' tarjetas'
      : (paso + 1) + ' / ' + orden.length + '  ' + orden[paso].dataset.id;
  }

  function alternarGuia() {
    if (guia) { guia.parentNode.removeChild(guia); guia = null; return; }
    guia = document.createElement('div');
    guia.id = 'guia';
    guia.appendChild(document.createElement('span'));
    document.body.appendChild(guia);
    marcarGuia();
  }

  window.addEventListener('resize', function () { marcarGuia(); });

  /* ---- 9. Boot ----------------------------------------------------------- */

  function boot() {
    /* Las flechas se dibujan despues de las fuentes: sus extremos pueden estar
       atados al alto real de una tarjeta, que depende del wrapping. */
    if (window.DIBUJAR_FLECHAS) window.DIBUJAR_FLECHAS();
    if (!cargar()) encuadrarTodo();
    else aplicar(true);
    document.body.classList.add('listo');
  }

  if (document.fonts && document.fonts.ready) {
    var arranco = false;
    var go = function () { if (!arranco) { arranco = true; boot(); } };
    document.fonts.ready.then(go);
    setTimeout(go, 1500);
  } else { boot(); }
})();
