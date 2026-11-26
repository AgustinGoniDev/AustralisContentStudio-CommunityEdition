# Material de terceros

Lo que esta carpeta usa y no es propio, con su origen y su licencia. En esta versión viaja solo el
detector de caras que usan `persona.py`, el encuadre de los reels (`reel/reel.py fuente`) y la escena
de los clips.

| Qué | Dónde está | Origen | Licencia |
|---|---|---|---|
| Detector de caras YuNet | `modelos/face_detection_yunet_2026may.onnx` | OpenCV Zoo, `models/face_detection_yunet/` (github.com/opencv/opencv_zoo), bajado el 2026-10-29. SHA-256 `ebafce4e3c118d6554634be5c27ab333b4c047a9a8c3faf1d7cf93101c22f0f0` | MIT, texto abajo |

Es la versión de entrada dinámica que el README de OpenCV Zoo indica para OpenCV 5.x. Lo carga
`cv2.FaceDetectorYN`, que ya trae OpenCV: no hay que instalar nada.

---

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
