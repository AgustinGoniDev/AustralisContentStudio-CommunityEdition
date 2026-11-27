# Material de terceros

Lo que esta carpeta usa y no es propio, con su origen y su licencia. Lo usan `animar_video.py` (los
gráficos de `editar-yt-mid`), `persona.py` (el encuadre de los reels, `reel/reel.py fuente`, y la
escena de los clips) y `motion/mg_reel.py`, que toma GSAP de acá.

| Qué | Dónde está | Origen | Licencia |
|---|---|---|---|
| Detector de caras YuNet | `modelos/face_detection_yunet_2026may.onnx` | OpenCV Zoo, `models/face_detection_yunet/` (github.com/opencv/opencv_zoo), bajado el 2026-10-29. SHA-256 `ebafce4e3c118d6554634be5c27ab333b4c047a9a8c3faf1d7cf93101c22f0f0` | MIT, texto abajo |
| GSAP 3.14.2 | `vendor/gsap.min.js` | Paquete npm `gsap@3.14.2`, `dist/gsap.min.js`, sin modificar, bajado el 2026-10-29. SHA-256 `c174bfce53a729418d57a8ad8625e7247c793a22fef8e2851e3cfa3de9cd8280` | GSAP Standard "No Charge" License, abajo |
| CustomEase 3.14.2 (plugin de GSAP) | `vendor/CustomEase.min.js` | Paquete npm `gsap@3.14.2`, `dist/CustomEase.min.js`, sin modificar, bajado el 2026-10-29. SHA-256 `2dae8ef6daba66ce7b527b1f46a5695ba325b21ad5b4d73e4a843753c65415f6` | La misma |
| Montserrat ExtraBold | `../clips/assets/Montserrat-ExtraBold.ttf` (no se copia) | La tipografía de un solo peso del tema de partida (`fonts.display_file` de `brand/brand.json`); `ascii` dibuja con ella una frase antes de pasarla a caracteres | SIL Open Font License 1.1, en `../clips/assets/OFL.txt` |

GSAP y CustomEase se copian a cada proyecto (`vendor/` dentro de `animar/vista/` y `animar/capas/`, y
del proyecto de `mg_reel.py`), así el render no carga ningún script por red. Las tipografías de la
composición son las de la marca (`studio_config.theme_head()`): las del tema de partida (Montserrat,
Inter, Instrument Serif y JetBrains Mono, SIL OFL) llegan de Google Fonts al dibujar; una con su
archivo en `brand/fonts/` viaja embebida.

YuNet es la versión de entrada dinámica que el README de OpenCV Zoo indica para OpenCV 5.x (la de
marzo de 2023 tiene la entrada fija y el motor de OpenCV 5 no la acepta en otro tamaño). Lo carga
`cv2.FaceDetectorYN`, que ya trae OpenCV: no hay que instalar nada.

Los efectos de sonido, las curvas de easing y las reglas de movimiento salen de `tools/motion/` y su
atribución está en `../motion/THIRD_PARTY.md`.

---

## GSAP (Standard "No Charge" License)

Los dos archivos llevan en su encabezado: "Copyright 2025, GreenSock. All rights reserved. Subject to
the terms at https://gsap.com/standard-license". Esa licencia, desde que Webflow compró GreenSock,
permite usar GSAP sin cargo, también en proyectos comerciales, con una sola exclusión: no se puede
usar en una herramienta visual sin código que compita con Webflow (un constructor de sitios o de
animaciones para terceros). `animar_video.py` y `mg_reel.py` renderizan videos propios con una
composición que escribe Claude, y no son eso.

Antes de cambiar el uso (por ejemplo, ofrecer esta herramienta a terceros como un editor visual) se
vuelve a leer la licencia vigente en https://gsap.com/standard-license.

## YuNet (MIT)

```
MIT License

Copyright (c) 2020 Shiqi Yu <shiqi.yu@gmail.com>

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
