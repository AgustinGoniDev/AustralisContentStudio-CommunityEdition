# Material de terceros

Lo que `mg_reel.py` usa y no es propio, con su origen y su licencia.

| Qué | Dónde está | Origen | Licencia |
|---|---|---|---|
| Efectos de sonido de impacto e interfaz | `sfx/kenney/` | Kenney (kenney.nl) | CC0 |
| Teclas sueltas, para el tipeo | `sfx/keyboard/` | Keyboard Soundpack #1, de unicae_games (opengameart.org) | CC0 |
| Las tres curvas de easing (`entra`, `mueve`, `sale`) | `mg_reel.py`, al registrar `CustomEase` | motion-architect: `ease.out`, `ease.inOut` y `ease.in` | MIT, texto abajo |
| Íconos `scissors`, `upload`, `arrow-down`, `presentation`, `circle-check`, `check-check` y `wand` | `mg_reel.py`, `ICONOS_EXTRA` | Lucide (lucide.dev) | ISC, texto abajo |
| Los íconos de trazo de las piezas | `brand/assets/iconos.svg` | Geometría de Lucide (lucide.dev) | ISC, texto abajo |
| GSAP 3.14.2 y su plugin `CustomEase` | `../animar/vendor/` (no se copian acá) | Paquete npm `gsap@3.14.2`; se copian a cada proyecto al armarlo | GSAP Standard "No Charge" License, en `../animar/THIRD_PARTY.md` |

## Lo que no es de terceros

- **Los whooshes** (`whoosh` y `whoosh_corto`). Los sintetiza `mg_reel.py` con `anoisesrc` de ffmpeg al
  armar cada proyecto: no hay archivo de origen ni licencia.
- **Los logos** salen de `brand/assets/logos.svg`, que arranca vacía y se llena a pedido con
  `.claude/skills/armar-presentacion-yt/assets/traer-logos.js`. Cada logo es una marca de su dueño.

## Dependencias que no viajan en el repositorio

- **HyperFrames** se baja por `npx`, con la versión fijada en `tools/presentacion/config.py`.
- **Las tipografías del tema de partida** (Montserrat, Inter, Instrument Serif y JetBrains Mono, SIL OFL)
  y **Noto Color Emoji** (SIL OFL) las baja el navegador de Google Fonts al dibujar.

---

## motion-architect (MIT)

```
MIT License

Copyright (c) 2026 Enrique Rocha

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## Lucide (ISC)

```
ISC License

Copyright (c) for portions of Lucide are held by Cole Bemis 2013-2022 as part of Feather (MIT).
All other copyright (c) for Lucide are held by Lucide Contributors 2022.

Permission to use, copy, modify, and/or distribute this software for any
purpose with or without fee is hereby granted, provided that the above
copyright notice and this permission notice appear in all copies.

THE SOFTWARE IS PROVIDED "AS IS" AND THE AUTHOR DISCLAIMS ALL WARRANTIES
WITH REGARD TO THIS SOFTWARE INCLUDING ALL IMPLIED WARRANTIES OF
MERCHANTABILITY AND FITNESS. IN NO EVENT SHALL THE AUTHOR BE LIABLE FOR
ANY SPECIAL, DIRECT, INDIRECT, OR CONSEQUENTIAL DAMAGES OR ANY DAMAGES
WHATSOEVER RESULTING FROM LOSS OF USE, DATA OR PROFITS, WHETHER IN AN
ACTION OF CONTRACT, NEGLIGENCE OR OTHER TORTIOUS ACTION, ARISING OUT OF
OR IN CONNECTION WITH THE USE OR PERFORMANCE OF THIS SOFTWARE.
```
