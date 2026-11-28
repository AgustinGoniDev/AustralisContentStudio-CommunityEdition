# El panel

Una página local para trabajar los clips sin escribir comandos: elegís una grabación, el panel saca
los clips, los mirás uno por uno, decidís cuáles salen y, si conectaste GoHighLevel, los programás.
Corre en tu computadora (`127.0.0.1`), sin cuenta y sin login, y lee y escribe en `workspace/`.

## Qué necesita

- **Node.js 22.13 o superior.** La base de datos del panel es SQLite y viene con Node: no hay que
  instalar ni levantar nada más. Si la máquina no lo tiene, el que instala `/chequeo` en `.tools/node`
  sirve; el panel encuentra primero los programas de `.tools/`.
- **Lo mismo que los clips**: Python con las dependencias del estudio, ffmpeg y ffprobe. `/chequeo`
  dice si falta algo.
- **Claude Code en la terminal, con tu sesión iniciada**, para el paso que elige los momentos (ver
  «Clips»). Corre con tu suscripción, sin herramientas y sin leer nada de tu máquina. La app de
  escritorio no instala el comando `claude`: `python tools/setup/install.py run --only claude` lo
  instala con el instalador oficial. Sin él, el resto del panel anda, y los clips se piden en el chat.
- **O Codex en la terminal**, si usás Codex: con `"assistant": "codex"` en `config.json` (lo anota
  `tools/setup/codex.py`), ese paso corre con `codex exec`, en solo lectura, sin herramientas, sin tu
  configuración de Codex y con tu sesión guardada. Lo mismo: sin el comando `codex`, los clips se piden
  en el chat.
- **GoHighLevel, opcional**, para Publicar y el Calendario. Sin él, los clips andan igual.

## Cómo se arranca

**Pedile a Claude «abrí el panel».** Corre `python tools/setup/panel.py start`, que instala lo que el
panel necesita la primera vez (`npm ci`), lo compila si cambió desde la última vez, lo deja corriendo
en segundo plano y te lo abre en el navegador. `panel.py estado` dice si está corriendo y
`panel.py stop` lo apaga. Si falta Node, `/chequeo` lo instala en `.tools/node`, sin contraseña.

A mano, la primera vez, desde la raíz del repositorio:

```bash
npm --prefix panel install
npm --prefix panel run build
```

Después, cada vez:

```bash
npm --prefix panel run start
```

y abrís `http://127.0.0.1:3000`. Para otro puerto, la variable `PORT` (en macOS,
`PORT=3100 npm --prefix panel run start`). Mientras se modifica el panel, `npm --prefix panel run dev`
lo recarga solo.

**El panel corre los motores parado en la raíz del repositorio**, igual que cuando los corrés desde
Claude Code: encuentra la raíz por el archivo `.studio-root`, lee `config.json` y `.env` de ahí y
lanza `tools/...` con la raíz como carpeta de trabajo. Por eso se arranca desde la raíz con
`--prefix panel`, o desde `panel/` con `npm run start`: los dos dan lo mismo.

Python se busca en este orden: el entorno `.venv/` del repositorio (el de `uv sync` o
`python -m venv .venv`), y si no está, `python3`, `python` o `py`, el primero que responda como
Python 3. `STUDIO_PYTHON` fuerza otro. El CLI del asistente se busca en el PATH (`claude` también en
`~/.local/bin`, donde lo deja su instalador); `STUDIO_CLAUDE_BIN` y `STUDIO_CODEX_BIN` fuerzan otro, y
`STUDIO_ASSISTANT` pisa el `assistant` de `config.json` en una corrida.

## Las pantallas

### Clips

La lista de grabaciones sale de las carpetas de `config.json`: `folders.clips_source` (la grabación
vertical, la fuente normal) y `folders.recordings` (por defecto `workspace/recordings/`). Elegís una,
le das un nombre (`<AAAA-MM-DD>-<tema>`) y «Hacer los clips». El panel corre los pasos de
`sacar-clips` y `armar-clips`:

1. **Transcribe** con el tiempo de cada palabra, en el idioma de `config.json`.
2. **Elige los momentos** con `.claude/skills/sacar-clips/SKILL.md` entera (la lee en cada corrida,
   así el panel y Claude Code aplican la misma vara) y las reglas `[clips]` y `[todo]` de
   `brand/reglas.md`, que ganan sobre la skill. Lo hace Claude Code (o Codex, según `config.json`),
   sellado: solo recibe el texto y devuelve el plan (`lib/asistente.ts`). Si ningún momento aguanta,
   el editor dice por qué; con una grabación de menos de ocho minutos es lo esperable, y conviene una
   de diez o más.
3. **Afina** la transcripción de los tramos elegidos y **monta** los clips.

Todo queda en `workspace/clips/<nombre>/`, con los mismos archivos que deja la capacidad desde Claude
Code: `momentos.json` (el plan), `montaje.json`, los `.mp4`. Un video procesado desde Claude Code
aparece acá igual.

### El editor de un video

Un clip por vez, con el video a la izquierda y lo que lo produce a la derecha: título, velocidad,
llamado del cierre (una palabra de `brand/llamados.json`, la de siempre o ninguno), marca de agua y
si va o no. «Guardar y rehacer este clip» rehace solo ese clip; los valores del video (velocidad por
defecto, corrección de sincro, link del video completo, duración de la caja del llamado y de la cola
con la miniatura) rehacen todos.

**Aprobar** (tecla K) o **descartar** (tecla J) guarda el veredicto en la base del panel, atado a la
huella del render que miraste: si el clip se rehace y cambia, vuelve a pendiente y muestra lo que
habías decidido antes. L pasa al siguiente.

### Publicar

Los clips aprobados para el render que hay en disco, con el estado de cada red: TikTok, YouTube
Shorts (con su título) e Instagram. Elegís las redes, el texto de cada una y si sale ahora o en una
fecha. Antes de mandar nada, el panel corre `tools/ghl/ghl.py` en ensayo con los mismos argumentos;
si el ensayo no pasa, no se reserva ni se manda nada. Después reserva cada red, confirma, y guarda el
id del post. Cada red sale una sola vez por clip.

Si una confirmación falla sin saber si el post se creó (un error del servidor o un corte), la red
queda en **revisar**: mirás el Social Planner de GoHighLevel y, si no está, «Ya revisé GoHighLevel:
liberar». Si se sabe que no salió nada (GoHighLevel la rechazó, falta una clave), la red queda libre
y el motivo queda a la vista.

**Instagram por GoHighLevel está sin probar con una cuenta real**: el panel lo manda como reel
(`--tipo reel`), y la pantalla lo marca hasta que alguien lo confirme.

### Calendario

Lo programado y lo publicado en el Social Planner (`ghl.py social listar`), por semana o en una lista
de cuatro semanas, en la hora de tu computadora. Lo que salió desde el panel dice de qué clip viene;
lo que el panel tiene y GoHighLevel no lista (una red en revisar, por ejemplo) aparece marcado.

## Sin GoHighLevel

Publicar y el Calendario dicen qué falta y apuntan a `/conectar` en Claude Code, bloque GoHighLevel.
Para publicar hacen falta, en `.env`: `GHL_API_KEY`, `GHL_LOCATION_ID`, `GHL_USER_ID` y
`GHL_SOCIAL_ACCOUNTS` con las cuentas nombradas `tiktok`, `youtube` o `instagram` (la lista sale de
`python tools/ghl/ghl.py social cuentas --format plain`). El calendario lee con las dos primeras.

## Qué guarda y dónde

| Qué | Dónde |
|---|---|
| Los veredictos y el estado de cada red | `workspace/panel.db` (SQLite; `PANEL_DB` lo cambia) |
| Las corridas en curso y la bitácora | `workspace/.panel/` |
| Los clips, el plan y el montaje | `workspace/clips/<nombre>/` |

Nada de esto viaja con el repositorio.

## Para quien lo modifica

- `npm --prefix panel run typecheck` y `npm --prefix panel test`. Las pruebas corren el flujo de
  publicar contra un `ghl.py` de prueba (`tests/fixtures/ghl_falso.py`, elegido con
  `PANEL_GHL_SCRIPT`): nunca tocan una cuenta real.
- Los procesos se lanzan sin shell. Cancelar una corrida termina su grupo de procesos en macOS y
  Linux; en Windows termina el proceso de Python, y un ffmpeg que haya lanzado termina el paso en el
  que estaba.
- El panel escucha solo en `127.0.0.1` (`--hostname` en `package.json`): no tiene login.
