/* =========================================================================
   MOTOR DEL DECK — el controlador de las slides de armar-presentacion-yt

   Responsibilities:
     1. Navigate slides with a directional transition.
     2. Animate the counters (data-count-to) of the slide that plays.
     3. Drive the .playing class, which triggers BOTH the reveal cascade
        and any animated scene on the slide.
     4. Replay the current slide's animation on demand (R) so a take can be
        re-recorded without reloading the deck.

   sincronizar-motor.py copies this file verbatim into the last script
   block of every deck. It holds no brand value: colours and fonts are CSS
   variables of the theme.
   ========================================================================= */

(function () {
  'use strict';

  var stage  = document.getElementById('deckStage');
  var slides = Array.prototype.slice.call(stage.querySelectorAll('.slide'));
  var total  = slides.length;
  var cur    = 0;

  /* ---- 1. Sin escalado ---------------------------------------------------
     NO hay canvas fijo ni transform de escala. Cada slide ocupa el 100% de
     la ventana y el CSS resuelve el tamaño con clamp(). Es lo que permite
     usar UNA sola ventana en las dos escenas de OBS: en la horizontal se
     acomoda ancho, en la vertical se acomoda alto, sin banda ni recorte.

     Si alguna vez volvés a meter un stage fijo escalado, esto se rompe: en
     cuanto la ventana deja de ser 16:9 aparece la banda muerta. */

  /* ---- 2. Counters ------------------------------------------------------
     Any element with data-count-to animates from data-count-from (default 0)
     to that value when its slide plays. Used by the "dato" scene. */
  function runCounters(slide) {
    slide.querySelectorAll('[data-count-to]').forEach(function (el) {
      var to   = parseFloat(el.getAttribute('data-count-to'));
      var from = parseFloat(el.getAttribute('data-count-from') || '0');
      var dur  = parseInt(el.getAttribute('data-count-dur') || '1400', 10);
      var dec  = parseInt(el.getAttribute('data-count-decimals') || '0', 10);
      var pre  = el.getAttribute('data-count-prefix') || '';
      var suf  = el.getAttribute('data-count-suffix') || '';
      var t0   = null;

      if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
        el.textContent = pre + to.toFixed(dec) + suf;
        return;
      }
      function step(ts) {
        if (t0 === null) t0 = ts;
        var p = Math.min((ts - t0) / dur, 1);
        var eased = 1 - Math.pow(1 - p, 3);           // ease-out cubic
        el.textContent = pre + (from + (to - from) * eased).toFixed(dec) + suf;
        if (p < 1) requestAnimationFrame(step);
      }
      el.textContent = pre + from.toFixed(dec) + suf;
      requestAnimationFrame(step);
    });
  }

  /* ---- 3. Play / replay -------------------------------------------------
     Removing and re-adding .playing restarts every CSS animation on the
     slide. The forced reflow between the two is what makes it restart. */
  function play(slide) {
    slide.classList.remove('playing');
    void slide.offsetWidth;
    slide.classList.add('playing');
    runCounters(slide);
  }

  function replay() { play(slides[cur]); }

  /* ---- 4. Navigation ---------------------------------------------------- */
  function show(n, dir) {
    n = Math.max(0, Math.min(n, total - 1));
    if (n === cur) return;
    dir = dir || 'next';

    stage.setAttribute('data-dir', dir);
    var outgoing = slides[cur];
    var incoming = slides[n];

    outgoing.classList.add('leaving');
    outgoing.classList.remove('active', 'playing');

    void incoming.offsetWidth;                        // start from the offset
    incoming.classList.add('active');
    cur = n;
    play(incoming);

    function cleanup() {
      outgoing.classList.remove('leaving');
      outgoing.removeEventListener('transitionend', cleanup);
    }
    outgoing.addEventListener('transitionend', cleanup);
    setTimeout(cleanup, 700);                         // fallback

    document.getElementById('cur').textContent = cur + 1;
    document.getElementById('progress').style.width = ((cur + 1) / total * 100) + '%';
  }

  var next = function () { show(cur + 1, 'next'); };
  var prev = function () { show(cur - 1, 'prev'); };

  document.addEventListener('keydown', function (e) {
    if (e.key === 'ArrowRight' || e.key === ' ' || e.key === 'PageDown') { e.preventDefault(); next(); }
    else if (e.key === 'ArrowLeft' || e.key === 'PageUp') { prev(); }
    else if (e.key === 'Home')   { show(0, 'prev'); }
    else if (e.key === 'End')    { show(total - 1, 'next'); }
    else if (e.key === 'Escape') { show(0, 'prev'); }
    else if (e.key === 'r' || e.key === 'R') { replay(); }
    else if (e.key === 'f' || e.key === 'F') {
      if (document.fullscreenElement) document.exitFullscreen();
      else if (document.documentElement.requestFullscreen) document.documentElement.requestFullscreen();
    }
    else if (e.key >= '1' && e.key <= '9') {
      var target = +e.key - 1;
      show(target, target >= cur ? 'next' : 'prev');
    }
  });

  var tx = 0;
  document.addEventListener('touchstart', function (e) { tx = e.touches[0].clientX; }, { passive: true });
  document.addEventListener('touchend', function (e) {
    var d = e.changedTouches[0].clientX - tx;
    if (Math.abs(d) > 60) { d > 0 ? prev() : next(); }
  });

  /* ---- 5. Boot ---------------------------------------------------------- */
  document.getElementById('tot').textContent = total;
  document.getElementById('progress').style.width = (1 / total * 100) + '%';
  slides[0].classList.add('active');
  play(slides[0]);
})();
