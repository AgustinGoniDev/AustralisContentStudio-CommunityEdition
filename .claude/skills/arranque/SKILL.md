---
name: arranque
description: "Trigger: /arranque, empecemos, arranquemos, configurá el estudio, armemos mi marca, es la primera vez, o cuando chequeo diga que brand/ está sin completar. El onboarding del estudio, sin terminal: deja la máquina lista (chequeo e instalación con un solo sí), pone el repositorio del estudio como upstream, aprende la marca de la persona de sus propios archivos y links (abre la carpeta brand/sources en el Finder o el Explorador), escribe borradores de brand/ (perfil, avatar, voz, temas, canales y brand.json), muestra un resumen corto, pregunta solo lo que falta de a una pregunta y no escribe nada en brand/ sin su sí. Si no tiene archivos, una entrevista corta. Cierra con sus primeros clips y, si quiere, su repositorio privado en GitHub. Retoma donde quedó."
license: MIT
metadata:
  author: australis-ai
  version: "2.0"
---

# Arranque

## Qué produce

Al terminar, la persona tiene:

1. **La máquina lista**, sin haber escrito un comando: lo que faltaba lo instaló Claude con su sí.
2. **Su marca escrita**, en `brand/`: `perfil.md`, `avatar.md`, `voz.md`, `temas.md`, `canales.md` y
   `brand.json`, sacados de lo que ya tenía escrito y de sus respuestas, más lo que aparezca en el
   camino (el glosario, los llamados, el idioma y las carpetas de `config.json`).
3. **Sus primeros clips**, de un video suyo, con sus colores y su marca de agua.
4. **Su trabajo a salvo**: el repositorio del estudio como `upstream` (de ahí vienen las
   actualizaciones; nunca se empuja ahí) y, si quiere, su marca en un repositorio privado de su cuenta
   de GitHub.

Los clips son lo que hace que esto valga la pena. Una marca bien escrita que no produce nada es un
archivador.

## Para quién es

Alguien que **nunca abre una terminal**: trabaja en la app de Claude, en la pestaña Code. Por eso:

- **Claude hace todos los pasos técnicos** después de un sí en palabras simples. Nunca le pidas a la
  persona que corra un comando, que tipee una ruta o que edite un archivo de configuración.
- **Las carpetas y los archivos se los abrís vos**: `python tools/setup/opener.py <ruta>` los abre en
  el Finder, el Explorador o la app que corresponda; con `--create`, crea la carpeta antes.
- **Los pasos que solo puede hacer ella** (tocar «Instalar» en una ventana de Apple, cerrar y abrir
  la app, pegar un código en el navegador) se explican en una línea, y se espera.
- Hablale sin jerga: «lo que hace falta para editar video», no «ffmpeg con libass».

## Antes de decir nada

0. **El asistente.** Si te cargó `AGENTS.md` (solo lo lee Codex), sos Codex: la conversión de
   `AGENTS.md`, «Al empezar cada sesión», va primero, sola y en una línea; si todavía no hay Python,
   va después de la fase 0. Si sos Claude Code y `config.json` dice `"assistant": "codex"`, preguntá
   una sola vez si ahora usa Claude (con el sí, `python tools/setup/codex.py --assistant claude`).
   Fuera de esos casos no se pregunta nada: el asistente ya se sabe.
1. **Leé `workspace/arranque.md`.** Si existe, la persona ya empezó: retomá donde dice «Dónde
   retomar» y no repitas nada de lo que ya hizo o contestó.
2. **Mirá `brand/`.** Cada archivo de texto dice su estado en el encabezado: `status: template` es
   que no tiene nada de la persona; `draft` o `complete`, que ya tiene: se completa, no se pisa.
3. Si es la primera vez, presentate en dos líneas: qué va a pasar (dejar la máquina lista, conocer su
   marca, sus primeros clips) y que se puede cortar y retomar cuando quiera.

## Las fases

### Fase 0 — La máquina

Invocá la skill `chequeo`. Ella prueba la máquina y, si falta algo, ofrece instalarlo todo con un
solo sí, sin contraseña.

- **LISTO o CON AVISOS:** mencioná los avisos que le importan a la persona en una línea y seguí.
- **BLOQUEADO** por algo que se instala: con su sí, `chequeo` lo instala y vuelve a probar.
- **Si espera a la persona** (la ventana de Apple, reabrir la app): anotalo en «Dónde retomar» y
  esperá. Mientras tanto se puede avanzar con la fase 2: leer sus archivos no necesita nada instalado.

### Fase 1 — Tu copia

Seguí `references/repositorio.md`, «Al principio»: `python tools/setup/github.py upstream`. Es local,
no pide cuenta y se dice en una línea.

### Fase 2 — Lo que ya tenés

Seguí `references/fuentes.md`: abrile la carpeta `brand/sources/` para que suelte sus archivos, o que
pegue el link de su web o su canal; leelos, escribí los borradores en `workspace/arranque/borrador/`,
mostrale un resumen corto y, **con su sí**, pasalos a `brand/`. Después, lo que falta, de a una
pregunta.

**Si no tiene archivos ni links**, la entrevista corta: `references/entrevista.md`, de a una
pregunta, escribiendo cada archivo al cerrar su área.

La identidad visual (colores, tipografía, logo, marca de agua) sigue `references/identidad-visual.md`,
con lo que haya en sus archivos como propuesta.

### Fase 3 — Primer resultado

Seguí `references/primer-resultado.md`: los clips de un video suyo, con `sacar-clips` y
`armar-clips`. Para el video, abrile la carpeta de grabaciones y que lo suelte ahí. Tiene que durar
diez minutos o más: con uno más corto, lo normal es que no salga ningún momento, y eso se explica, no
se disimula.

### Fase 4 — Para revisar en una pantalla (opcional)

Si quiere ver, aprobar o descartar los clips en una pantalla en vez de en el chat, levantale el
panel: `python tools/setup/panel.py start` (instala y compila lo que falte la primera vez, y abre el
navegador). Si no lo pide, nombralo en una línea al cierre.

### Fase 5 — Cierre

1. Mostrá qué quedó: los archivos de `brand/` y dónde están los clips (abrile la carpeta con
   `opener.py`).
2. En una línea, qué sabe el estudio de ella y qué no: los «Abierto» que quedaron.
3. **Guardar su marca.** Un commit con `git add brand config.json` y
   `git commit -m "docs(brand): add brand profile"`. Si no hay firma de git, preguntale su nombre y
   usá `python tools/setup/github.py identidad --nombre "<nombre>"`. Después, su repositorio privado
   en GitHub, si quiere: `references/repositorio.md`, «Al cierre».
4. **Un solo próximo paso**, no un menú. Casi siempre es usar el estudio en su próximo video real
   («cuando tengas la próxima grabación, decime "sacá clips de este video"»). Si publica con
   GoHighLevel o quiere medir su canal desde acá, es `/conectar`.
5. Marcá la fase 5 en `workspace/arranque.md`.

## Cómo se conduce

- **Una pregunta por vez.** Preguntá, frená, esperá. Nunca una lista numerada de preguntas.
- **Devolvé lo que entendiste.** El resumen de la fase 2 y, en la entrevista, una frase después de
  cada respuesta importante. **Las correcciones son el mejor material de todo el arranque.**
- **Aceptá «no sé».** Un hueco anotado con honestidad vale más que un relleno convincente: va al
  apartado «Abierto» del archivo y se sigue.
- **Nunca inventes.** Todo lo que llega a `brand/` sale de un archivo suyo, de un link suyo o de algo
  que dijo, y entra con su sí. Si proponés algo (un color sacado de su logo), lo confirma antes.
- **Sus palabras, no las tuyas.** Si dice «mi comunidad», el archivo dice «mi comunidad».
- **Sin nombres de clientes** sin su permiso. Una cita sirve sin el nombre de quien la dijo.

## Estado y reanudación

El arranque se interrumpe: una instalación que espera, una reunión, la app que se cierra. Mantené
`workspace/arranque.md` (no se versiona): crealo al cerrar la fase 0 y actualizalo **al cerrar cada
paso**, no al final:

```markdown
# Estado del arranque
Última actualización: AAAA-MM-DD HH:MM

## Fases
- [x] 0 — La máquina (CON AVISOS: el repositorio está en una carpeta sincronizada)
- [x] 1 — Tu copia (upstream)
- [ ] 2 — Lo que ya tenés (fuentes, resumen, lo que falta)
- [ ] 3 — Primer resultado: clips de un video propio
- [ ] 4 — El panel (opcional)
- [ ] 5 — Cierre: commit y repositorio propio

## Fuentes
- brand/sources/bio.pdf — leído: perfil y voz
- https://ejemplo.com — leído, guardado en brand/sources/web-ejemplo.com.md
- brand/sources/oferta.docx — no se pudo leer (pedirle un PDF)

## Borradores
- perfil.md — en brand/ (draft): falta el precio
- avatar.md — en workspace/arranque/borrador/, sin aprobar

## Preguntas que faltan
1. La próxima, tal cual se va a hacer.

## Notas
Lo que la persona dijo y todavía no se escribió, con sus palabras.

## Dónde retomar
El próximo paso, escrito para que una sesión nueva lo haga sin preguntar de nuevo.
```

Cuando la persona vuelve, leé este archivo antes de decir nada y retomá por «Dónde retomar».

## Reglas

- Ningún comando para la persona: los corrés vos, con su sí.
- Una pregunta por vez, y después frená.
- Nada entra a `brand/` sin su sí; los borradores esperan en `workspace/arranque/borrador/`.
- Cada archivo conserva los encabezados de su plantilla. Un apartado sin respuesta no se borra: su
  hueco va a «Abierto».
- Si la persona quiere cortar, escribí lo aprobado (con `status: draft`), actualizá el estado y cerrá
  prolijo. Una marca a medias sirve; un arranque abandonado, no.
- Nunca empujes a `upstream`. Nunca escribas en `~/.claude/`.
