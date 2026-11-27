---
name: agregar-conexion
description: "Trigger: agregar una conexión, conectar X, sumar X al estudio, quiero acceder a la API de X, instalar un MCP, agregar un MCP, que el estudio publique en X, /agregar-conexion. Guía para sumar acceso a una herramienta o un servicio nuevo eligiendo el nivel más barato que resuelve el dolor (una CLI, un script delgado, un pedido directo a la API o un MCP), con la clave en .env, un bloque nuevo en /conectar con su prueba real y el estado a la vista en /chequeo. NO es para conectar YouTube, GoHighLevel u OpenAI, que ya están (conectar)."
license: MIT
metadata:
  author: australis-ai
  version: "1.0"
---

# Agregar una conexión

Cuando la persona quiere sumar acceso a un servicio nuevo, no saltes a instalar un MCP. Seguí este
flujo y explicá el porqué de cada paso: es el mismo patrón con el que están hechas las conexiones
que ya trae el estudio.

Si lo que pide es YouTube, GoHighLevel u OpenAI, ya existen: es `/conectar`.

## Paso 0 — Qué nivel alcanza

**Se asume una CLI o un script, no un MCP.** Cada servidor MCP suma las definiciones de todas sus
herramientas al contexto de cada conversación, se usen o no. Una CLI o un script no cuestan nada
hasta que se corren, no dejan un proceso prendido y se prueban con un comando.

Elegí **el nivel más bajo que resuelve el dolor**:

| Nivel | Qué es | Quién lo mantiene |
|---|---|---|
| CLI oficial | La del proveedor | El proveedor: lo ideal |
| CLI de la comunidad | La de un tercero | Un tercero: dependés de él |
| Script propio delgado | Un `.py` o `.js` en `tools/<servicio>/` sobre la API | La persona: si cambia la API, se arregla acá |
| Pedido directo a la API | `curl` o `urllib` armado en el momento | Nadie: el modelo escribe el pedido cada vez |
| Servidor MCP | Un proceso con sus herramientas siempre en el contexto | El proveedor, con un costo de contexto permanente |

La pregunta **no es «¿se puede?»** (casi siempre se puede), **es «¿el uso justifica mantenerlo?»**.
Algo que se usa todas las semanas merece una CLI o un script; algo de una vez por mes, un pedido
directo alcanza.

**Un MCP, solo si** no hay una CLI que sirva, o si lo que da (búsquedas, objetos anidados,
paginación) se gana su costo de contexto. Si es así, andá a la sección B; si no, a la A.

Preguntá una cosa por vez: qué quiere hacer con el servicio (leer, publicar, medir) y cada cuánto.

---

## A — Con una CLI o un script (el camino por defecto)

### A1 — La herramienta

- **CLI:** instalala y comprobá que responde (`<cli> --version`). Si se instala con un gestor del
  sistema, dale a la persona el comando de su plataforma (Homebrew en Mac, `winget` en Windows).
- **Script propio:** va en `tools/<servicio>/`, con la raíz del estudio por `tools/studio_config.py`
  (Python) o como la busca `tools/youtube-channel-admin/helpers.js` (Node). Seguí la forma de las
  herramientas que ya están, que es la que esperan `/conectar` y `/chequeo`:
  - un comando `probar` que hace una lectura real y no cambia nada;
  - códigos de salida **0** (anduvo), **1** (el servicio rechazó o no respondió, con el motivo) y
    **3** (falta configurar: dice qué clave);
  - **todo lo que escribe afuera simula por defecto** y escribe solo con una bandera explícita
    (`--confirmar`), como `tools/ghl/ghl.py`;
  - nunca imprime una clave, ni en un error.
  - Si necesita una dependencia de Python nueva, va a `pyproject.toml`, en un extra si es opcional.

### A2 — La clave

1. **Nunca** escrita en el código ni en `config.json`. Si la CLI tiene su propio inicio de sesión
   (`<cli> auth login`), es lo mejor: guarda la credencial fuera del repositorio.
2. Si no, la clave va en **`.env`**, como las demás:
   - sumá el bloque a `.env.example`, con las claves vacías y un comentario de qué enciende;
   - la persona la pega con `python tools/setup/connections.py abrir`, en el editor, **nunca en el
     chat**. Claude no lee `.env`;
   - el script la lee con `studio_config.secret('<NOMBRE>')` (Python) o como `leerClave` de
     `helpers.js` (Node): el entorno gana sobre `.env`.
3. Lo que no es secreto (un id de cuenta, una carpeta, una zona horaria) va en `config.json`.

### A3 — El bloque en el estudio

Para que la conexión se vea y se pruebe como las demás:

1. **`tools/setup/connections.py`**: un bloque nuevo en `BLOCKS`, con `name`, las claves
   `required` y `optional`, la herramienta (`tool`), los tokens si deja (`tokens`) y qué enciende
   (`enables`). Con eso, `connections.py estado` y `/chequeo` lo muestran solos. Si la prueba es un
   pedido simple y no hay herramienta, va como `probar <bloque>` en el mismo script, igual que la de
   OpenAI.
2. **`.claude/skills/conectar/SKILL.md`**: una fila en la tabla de arriba (qué enciende y qué pasa
   sin él) y una sección «Bloque <servicio>» con los pasos: dónde se saca la clave, `connections.py
   abrir`, la prueba con su comando, y una tabla con los errores que viste al probar y qué hacer.
3. **Permisos**, si la CLI no está cubierta por `.claude/settings.json`: proponé la regla más
   estrecha (`Bash(<cli> <subcomando> *)`) y sumala solo con el sí de la persona.
4. **Una skill de uso**, si se va a usar seguido: cómo se usa la herramienta para lo que la persona
   quiere (los comandos, cuándo simular, qué nunca hacer), no cómo se instala. Se arma con
   `/capacidad`, con un caso real de uso.

### A4 — Probar y cerrar

1. Corré la prueba real (`probar`) y mostrá qué devolvió.
2. `python tools/setup/connections.py estado`: el bloque nuevo aparece configurado.
3. Ofrecé el commit con lo versionable (nunca `.env`): `feat(tools): add <servicio> connection`.

---

## B — Con un MCP (solo si se justificó en el paso 0)

### B1 — Dónde vive

Preguntá quién lo necesita. Una pregunta, y esperá:

| Alcance | Dónde | Cuándo |
|---|---|---|
| Este estudio | `.mcp.json` en la raíz del repositorio | Lo usan las capacidades del estudio |
| Todos los proyectos de la persona | Su configuración de usuario de Claude Code | Lo usa también fuera del estudio |

El estudio no toca la configuración global de Claude Code (`CLAUDE.md`, «Límite»). Si va a nivel de
usuario, dale a la persona el comando (`claude mcp add --scope user …`) y que lo corra ella.

### B2 — La clave

1. **Nunca** escrita en `.mcp.json`: ese archivo se versiona.
2. En `.mcp.json` se nombra con `${NOMBRE}`. **Claude Code la toma del entorno del sistema, no de
   `.env`**: la variable tiene que existir antes de abrir Claude Code. En Mac, una línea
   `export NOMBRE=...` en `~/.zshrc`; en Windows, una variable de entorno de usuario. Lo hace la
   persona, en su máquina; después reinicia la terminal y Claude Code.

### B3 — El archivo

```json
{
  "mcpServers": {
    "<servicio>": {
      "command": "npx",
      "args": ["-y", "<paquete>@<versión>"],
      "env": { "NOMBRE": "${NOMBRE}" }
    }
  }
}
```

Si `.mcp.json` ya existe, sumá el servidor sin pisar los que hay. Fijá la versión del paquete.

### B4 — Probar y cerrar

1. Que el JSON valide y que ninguna clave quede escrita.
2. Claude Code carga los MCP al arrancar: hay que reiniciarlo. Después, una lectura real con una de
   sus herramientas.
3. Sumalo a `/conectar` como en A3 (la fila, la sección y la prueba), así la próxima persona sabe
   que existe y qué necesita.

---

## Escribir afuera pide confirmación

Leer es libre. Cualquier conexión que pueda **escribir** en un servicio (publicar, editar, borrar,
mandar) escribe solo con un pedido explícito y confirmado de la persona en esa conversación: que una
herramienta pueda escribir no quiere decir que deba. Es la regla de todo el estudio: nada se publica
solo.

## Qué nunca hace

- **No lee `.env`** ni muestra una clave; no la pide en el chat.
- **No escribe una clave** en el código, en `config.json` ni en `.mcp.json`.
- **No toca la configuración global** de Claude Code ni de la máquina: le da el comando a la persona.
- **No da por conectada una conexión sin su prueba real.**
