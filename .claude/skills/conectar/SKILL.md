---
name: conectar
description: "Trigger: /conectar, conectá YouTube, autorizá el canal, conectá GoHighLevel, poné la clave de OpenAI, configurá las claves, quiero publicar o programar desde acá, quiero medir mi canal. Conecta las cuentas opcionales del estudio por bloques —YouTube, GoHighLevel y OpenAI—, cada uno con su prueba real. Las claves las pega la persona en .env desde el editor, nunca en el chat; Claude no lee .env y prueba cada bloque corriendo un comando. Cada bloque es opcional y dice qué queda apagado sin él."
license: MIT
metadata:
  author: australis-ai
  version: "1.0"
---

# Conectar las cuentas

Los clips y la edición andan sin ninguna conexión. Cada bloque de acá enciende algo puntual, y se
conecta solo el que la persona va a usar.

| Bloque | Qué enciende | Sin él |
|---|---|---|
| YouTube | Publicar y medir los videos del canal propio, y transcribir sus videos no públicos | Se publica a mano desde YouTube Studio. La transcripción de un video público no necesita clave |
| GoHighLevel | Programar las publicaciones desde el panel, con el Social Planner | El botón de programar del panel queda apagado y explica qué falta; se publica a mano |
| OpenAI | Generar imágenes (miniaturas, ilustraciones), con costo por uso | No se generan imágenes; todo lo demás anda igual |

## Antes de empezar

```bash
python tools/setup/connections.py estado
```

Dice, por bloque, qué claves tienen valor (nunca el valor), si la herramienta está en esta versión y
si YouTube ya está autorizado. Con eso, preguntá **una sola cosa**: qué bloque quiere conectar. Si
no sabe, explicale la tabla de arriba en dos líneas y que elija; si no necesita ninguno, se termina
acá.

## Las claves

- **Viven solo en `.env`**, que no se versiona. `.env.example` dice cuáles hay.
- **Claude no lee `.env`**: ni con Read, ni con `cat`, ni con ningún otro comando. Para saber si una
  clave está, se corre `connections.py estado`; para saber si sirve, la prueba del bloque.
- **La persona pega las claves en el editor, nunca en el chat.** Para abrirlo:

  ```bash
  python tools/setup/connections.py abrir
  ```

  Crea `.env` copiando `.env.example` si no existe (nunca pisa uno que existe) y lo abre en el
  editor de texto. Cada valor va después del `=`, sin comillas ni espacios. La persona guarda el
  archivo y avisa.
- **Si pega una clave en el chat**, no la repitas ni la escribas en ningún lado. Decile que conviene
  rotarla (crear una nueva y borrar esa) porque quedó en la conversación, y seguí con la nueva desde
  el editor.
- Los tokens que deja una autorización (`.tokens.json`) son credenciales: no se leen, no se muestran
  y no se commitean.

## Bloque YouTube

Usa un cliente OAuth de Google Cloud **de la persona**: el estudio no trae credenciales propias.

1. **El cliente OAuth.** Si no lo tiene, seguí con ella `references/google-cloud-oauth.md`, paso por
   paso. Tarda unos quince minutos la primera vez.
2. **Las claves.** `connections.py abrir`, y que pegue `YOUTUBE_CLIENT_ID` y `YOUTUBE_CLIENT_SECRET`.
   Con `connections.py estado`, confirmá que las dos quedaron con valor.
3. **La autorización**, una vez por máquina:

   ```bash
   node tools/youtube-channel-admin/setup-auth.js
   ```

   Abre el navegador, la persona elige la cuenta del canal y acepta los permisos (lectura del canal,
   métricas y la edición de títulos, descripciones y comentarios). Corrélo con un tiempo de espera
   de seis minutos: el script espera la vuelta del navegador y corta solo a los cinco. Deja
   `tools/youtube-channel-admin/.tokens.json`.
4. **La prueba**, una lectura real del canal que no cambia nada:

   ```bash
   node tools/youtube-channel-admin/fetch-metrics.js --dias 7 --videos 1
   ```

   Si sale con 0 y trae el canal, el bloque está conectado.

| Lo que pasa | Qué hacer |
|---|---|
| Sale con 3: `Falta configurar YouTube. Faltan las credenciales de Google` | Las claves no tienen valor: volvé al paso 2 |
| La prueba sale con 2: `NO_TOKENS` | Falta la autorización de esta máquina: volvé al paso 3 |
| El navegador dice «Google no verificó esta app» | Es esperable con un cliente propio en modo de prueba: «Configuración avanzada» → «Ir a …» |
| `access_denied` o «la app está en prueba» | La cuenta no está entre los usuarios de prueba del cliente: paso 5 de la guía |
| `No se recibió refresh_token` | La cuenta ya había dado permiso antes. Revocarlo en `https://myaccount.google.com/permissions` y repetir el paso 3 |
| El puerto está en uso | Otro programa usa el puerto del regreso: `YOUTUBE_REDIRECT_PORT` en `.env` con otro número |
| La prueba falla días después con `invalid_grant` | Con el cliente en modo de prueba, Google vence la autorización a los siete días: repetir el paso 3, o publicar la app (paso 5 de la guía) |
| La prueba trae otro canal | Se eligió otra cuenta: revocar y repetir el paso 3 eligiendo la del canal (o su cuenta de marca) |

Si `tools/youtube-channel-admin/` no existe, esta versión todavía no trae la herramienta de YouTube:
decilo, dejá las claves cargadas y el bloque queda listo para cuando llegue.

## Bloque GoHighLevel

1. **La clave.** En GoHighLevel, adentro de la subcuenta: Configuración → Integraciones privadas →
   crear una nueva. Los permisos que pide el estudio son los del Social Planner (ver y editar
   publicaciones, ver las cuentas conectadas) y los de Medios (subir archivos). El token se ve una
   sola vez: que lo copie directo a `.env`.
2. **La subcuenta.** El id de la subcuenta aparece en la dirección del navegador con la subcuenta
   abierta, en el tramo que sigue a `/v2/location/`.
3. **Las claves.** `connections.py abrir`, y que pegue `GHL_API_KEY` y `GHL_LOCATION_ID`.
4. **La prueba:**

   ```bash
   python tools/ghl/ghl.py probar
   ```

   Sale con 0 si la API respondió (y dice cuántas cuentas sociales hay conectadas), con 3 si falta
   una clave y con 1 si la API la rechazó: un 401 o un 403 es un token mal copiado o sin los permisos
   del paso 1.
5. **Las cuentas sociales**, para poder publicar en cada una por su nombre:

   ```bash
   python tools/ghl/ghl.py social cuentas --format plain
   ```

   Imprime una línea `nombre=id` por cuenta. Los ids no son secretos: juntalas en una sola línea
   separada por comas y mostrásela para que la pegue como `GHL_SOCIAL_ACCOUNTS=...` en `.env`.
6. **El autor de las publicaciones** (`GHL_USER_ID`) es el id de su usuario en GoHighLevel. Ningún
   comando lo devuelve; si no lo encuentra, que lo deje vacío: solo hace falta al confirmar una
   publicación real, y el panel lo pide recién ahí.

Si `tools/ghl/` no existe, esta versión todavía no trae la herramienta de GoHighLevel: decilo, dejá
las claves cargadas y el bloque queda listo para cuando llegue.

## Bloque OpenAI

1. **La clave.** En `https://platform.openai.com/api-keys`, crear una clave secreta. La cuenta
   necesita crédito cargado; los modelos de imagen pueden pedir, además, verificar la organización
   en la configuración de la cuenta.
2. **Las claves.** `connections.py abrir`, y que pegue `OPENAI_API_KEY`.
3. **La prueba**, una llamada real que no tiene costo (lista los modelos que ve la cuenta):

   ```bash
   python tools/setup/connections.py probar openai
   ```

   Sale con 0 si la clave sirve, con 3 si no tiene valor y con 1 si la API la rechazó (dice por
   qué: clave inválida, sin crédito, sin permiso).

## Al terminar

Corré `connections.py estado` otra vez y decí, en una línea por bloque, qué quedó encendido y qué
sigue apagado. Las claves no se commitean: `.env` está en `.gitignore`.

## Qué nunca hace

- **No lee `.env` ni `.tokens.json`**, ni muestra una clave o un token.
- **No pide claves en el chat.**
- **No publica ni cambia nada** en YouTube, GoHighLevel u OpenAI: acá solo se conecta y se prueba con
  lecturas.
- **No toca la configuración global** de Claude Code ni de la máquina.
