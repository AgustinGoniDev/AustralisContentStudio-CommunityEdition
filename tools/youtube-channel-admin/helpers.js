/**
 * helpers.js — Funciones compartidas de las herramientas del canal propio.
 *
 * Usado por: setup-auth.js, fetch-metrics.js, fetch-transcript.js y aplicar-publicacion.js.
 *
 * La raíz del estudio es la primera carpeta, subiendo desde acá, que tiene el
 * marcador `.studio-root`: el mismo que busca tools/studio_config.py. De ahí salen
 * `.env` (las claves, que estas herramientas leen solas y nunca imprimen) y
 * `config.json` (el idioma y los UTM, sin secretos).
 *
 * Códigos de salida comunes: 0 bien | 1 error | 2 falta autorizar el canal
 * (sin .tokens.json) | 3 falta configurar (sin las credenciales de Google).
 */

const https = require('https');
const path = require('path');
const fs = require('fs');

const MARCADOR = '.studio-root';

const EXIT = { OK: 0, ERROR: 1, SIN_TOKENS: 2, FALTA_CONFIGURAR: 3 };

// ─── Rutas ────────────────────────────────────────────────────────────────────
function buscarRaiz(desde) {
  let carpeta = desde;
  for (;;) {
    if (fs.existsSync(path.join(carpeta, MARCADOR))) return carpeta;
    const arriba = path.dirname(carpeta);
    if (arriba === carpeta) {
      throw new Error(`No encontré la raíz del estudio (el archivo ${MARCADOR}) subiendo desde ${desde}.`);
    }
    carpeta = arriba;
  }
}

const REPO_ROOT = buscarRaiz(__dirname);
const ENV_PATH = path.join(REPO_ROOT, '.env');
const CONFIG_PATH = path.join(REPO_ROOT, 'config.json');
const TOKENS_PATH = path.join(__dirname, '.tokens.json');

// ─── .env ─────────────────────────────────────────────────────────────────────
// Devuelve {} si no existe: quien llama decide qué hacer. Nunca imprime un valor.
function loadEnv(envPath = ENV_PATH) {
  if (!fs.existsSync(envPath)) return {};
  const lines = fs.readFileSync(envPath, 'utf8').replace(/^﻿/, '').split(/\r?\n/);
  const env = {};
  for (const line of lines) {
    const trimmed = line.trim();
    if (!trimmed || trimmed.startsWith('#')) continue;
    const idx = trimmed.indexOf('=');
    if (idx === -1) continue;
    const key = trimmed.slice(0, idx).trim().replace(/^export\s+/, '');
    const value = trimmed.slice(idx + 1).trim().replace(/^["']|["']$/g, '');
    env[key] = value;
  }
  return env;
}

/** Una clave por su nombre: el entorno gana sobre .env, como en studio_config.secret. */
function leerClave(env, nombre) {
  const delEntorno = process.env[nombre];
  if (delEntorno && delEntorno.trim()) return delEntorno.trim();
  return env[nombre] || '';
}

// ─── config.json ──────────────────────────────────────────────────────────────
function leerConfig(configPath = CONFIG_PATH) {
  if (!fs.existsSync(configPath)) return {};
  try {
    const datos = JSON.parse(fs.readFileSync(configPath, 'utf8').replace(/^﻿/, ''));
    return datos && typeof datos === 'object' ? datos : {};
  } catch (e) {
    throw new Error(`config.json no es JSON válido (${configPath}): ${e.message}`);
  }
}

// ─── Credenciales de Google ─────────────────────────────────────────────────
// El cliente OAuth de Google es uno solo: se acepta el nombre general,
// GOOGLE_CLIENT_ID, además del específico, YOUTUBE_CLIENT_ID.
function credencialesGoogle(env) {
  return {
    clientId: leerClave(env, 'YOUTUBE_CLIENT_ID') || leerClave(env, 'GOOGLE_CLIENT_ID'),
    clientSecret: leerClave(env, 'YOUTUBE_CLIENT_SECRET') || leerClave(env, 'GOOGLE_CLIENT_SECRET'),
  };
}

const MENSAJE_SIN_CREDENCIALES =
  'Falta configurar YouTube. Faltan las credenciales de Google en .env: YOUTUBE_CLIENT_ID y ' +
  'YOUTUBE_CLIENT_SECRET (o GOOGLE_CLIENT_ID y GOOGLE_CLIENT_SECRET). Se cargan con /conectar, ' +
  'bloque YouTube: `python tools/setup/connections.py abrir` y se pegan en el editor.';

const MENSAJE_SIN_TOKENS =
  'NO_TOKENS: falta autorizar el canal en esta máquina. Corré ' +
  '`node tools/youtube-channel-admin/setup-auth.js` (/conectar, bloque YouTube, paso 3).';

/**
 * Lo que toda herramienta que habla con el canal necesita antes de la primera
 * llamada. Primero las credenciales (falta configurar), después los tokens
 * (falta autorizar): en una máquina nueva faltan las dos, y lo primero es lo
 * primero. Devuelve { ok, codigo, mensaje } o { ok, clientId, clientSecret, tokens }.
 */
function prepararAcceso() {
  const { clientId, clientSecret } = credencialesGoogle(loadEnv());
  if (!clientId || !clientSecret) {
    return { ok: false, codigo: EXIT.FALTA_CONFIGURAR, mensaje: MENSAJE_SIN_CREDENCIALES };
  }
  if (!fs.existsSync(TOKENS_PATH)) {
    return { ok: false, codigo: EXIT.SIN_TOKENS, mensaje: MENSAJE_SIN_TOKENS };
  }
  let tokens;
  try {
    tokens = JSON.parse(fs.readFileSync(TOKENS_PATH, 'utf8'));
  } catch (e) {
    return {
      ok: false,
      codigo: EXIT.SIN_TOKENS,
      mensaje: `${TOKENS_PATH} no se puede leer (${e.message}). Volvé a correr setup-auth.js.`,
    };
  }
  return { ok: true, clientId, clientSecret, tokens };
}

// ─── POST de formulario (OAuth) ───────────────────────────────────────────────
function postRequest(hostname, reqPath, body) {
  return new Promise((resolve, reject) => {
    const data = new URLSearchParams(body).toString();
    const options = {
      hostname,
      path: reqPath,
      method: 'POST',
      headers: {
        'Content-Type': 'application/x-www-form-urlencoded',
        'Content-Length': Buffer.byteLength(data),
      },
    };
    const req = https.request(options, (res) => {
      const trozos = [];
      res.on('data', (c) => trozos.push(c));
      res.on('end', () => {
        const raw = Buffer.concat(trozos).toString('utf8');
        try {
          resolve(JSON.parse(raw));
        } catch {
          reject(new Error(`Respuesta inválida: ${raw.slice(0, 200)}`));
        }
      });
    });
    req.on('error', reject);
    req.write(data);
    req.end();
  });
}

// ─── GET autenticado, parsea JSON ─────────────────────────────────────────────
function getRequest(url, accessToken) {
  return new Promise((resolve, reject) => {
    const parsed = new URL(url);
    const options = {
      hostname: parsed.hostname,
      path: parsed.pathname + parsed.search,
      method: 'GET',
      headers: { Authorization: `Bearer ${accessToken}`, Accept: 'application/json' },
    };
    const req = https.request(options, (res) => {
      const trozos = [];
      res.on('data', (c) => trozos.push(c));
      res.on('end', () => {
        const raw = Buffer.concat(trozos).toString('utf8');
        try {
          const result = JSON.parse(raw);
          if (result.error) {
            reject(new Error(`API error ${result.error.code}: ${result.error.message}`));
          } else {
            resolve(result);
          }
        } catch {
          reject(new Error(`Respuesta inválida: ${raw.slice(0, 200)}`));
        }
      });
    });
    req.on('error', reject);
    req.end();
  });
}

// ─── GET autenticado, texto plano (captions.download) ─────────────────────────
function getRawRequest(url, accessToken) {
  return new Promise((resolve, reject) => {
    const parsed = new URL(url);
    const options = {
      hostname: parsed.hostname,
      path: parsed.pathname + parsed.search,
      method: 'GET',
      headers: { Authorization: `Bearer ${accessToken}` },
    };
    const req = https.request(options, (res) => {
      const trozos = [];
      res.on('data', (c) => trozos.push(c));
      res.on('end', () => {
        const raw = Buffer.concat(trozos).toString('utf8');
        if (res.statusCode >= 400) reject(new Error(`HTTP ${res.statusCode}: ${raw.slice(0, 500)}`));
        else resolve(raw);
      });
    });
    req.on('error', reject);
    req.end();
  });
}

// ─── Escrituras autenticadas, parsean JSON ────────────────────────────────────
// Una sola copia para todas: videos.update (PUT), commentThreads (POST con JSON)
// y thumbnails.set (POST con la imagen como cuerpo).
function sendRequest(method, url, accessToken, data, contentType) {
  return new Promise((resolve, reject) => {
    const parsed = new URL(url);
    const options = {
      hostname: parsed.hostname,
      path: parsed.pathname + parsed.search,
      method,
      headers: {
        Authorization: `Bearer ${accessToken}`,
        Accept: 'application/json',
        'Content-Type': contentType,
        'Content-Length': data.length,
      },
    };
    const req = https.request(options, (res) => {
      // Los trozos se juntan como bytes: una tilde o un emoji partido entre dos
      // trozos se rompe si cada uno se pasa a texto por separado.
      const trozos = [];
      res.on('data', (c) => trozos.push(c));
      res.on('end', () => {
        const raw = Buffer.concat(trozos).toString('utf8');
        let result;
        try {
          result = raw ? JSON.parse(raw) : {};
        } catch {
          reject(new Error(`Respuesta inválida (HTTP ${res.statusCode}): ${raw.slice(0, 300)}`));
          return;
        }
        if (result.error) reject(new Error(`API error ${result.error.code}: ${result.error.message}`));
        else if (res.statusCode >= 400) reject(new Error(`HTTP ${res.statusCode}: ${raw.slice(0, 300)}`));
        else resolve(result);
      });
    });
    req.on('error', reject);
    req.write(data);
    req.end();
  });
}

function putJson(url, accessToken, bodyObj) {
  return sendRequest('PUT', url, accessToken, Buffer.from(JSON.stringify(bodyObj)), 'application/json');
}

function postJson(url, accessToken, bodyObj) {
  return sendRequest('POST', url, accessToken, Buffer.from(JSON.stringify(bodyObj)), 'application/json');
}

function postBinary(url, accessToken, buffer, contentType) {
  return sendRequest('POST', url, accessToken, buffer, contentType);
}

// ─── Refrescar el access token si venció ──────────────────────────────────────
async function getValidAccessToken(tokens, clientId, clientSecret) {
  if (Date.now() < tokens.expires_at) return tokens.access_token;

  const response = await postRequest('oauth2.googleapis.com', '/token', {
    client_id: clientId,
    client_secret: clientSecret,
    refresh_token: tokens.refresh_token,
    grant_type: 'refresh_token',
  });

  if (response.error) {
    // invalid_grant: con el cliente en modo de prueba, Google vence la autorización a los siete días.
    throw new Error(
      `No se pudo refrescar el token: ${response.error_description || response.error}. ` +
        'Si dice invalid_grant, la autorización venció o se revocó: volvé a correr setup-auth.js.'
    );
  }

  tokens.access_token = response.access_token;
  tokens.expires_at = Date.now() + (response.expires_in - 60) * 1000;
  fs.writeFileSync(TOKENS_PATH, JSON.stringify(tokens, null, 2));
  return tokens.access_token;
}

module.exports = {
  EXIT,
  REPO_ROOT,
  ENV_PATH,
  CONFIG_PATH,
  TOKENS_PATH,
  buscarRaiz,
  loadEnv,
  leerClave,
  leerConfig,
  credencialesGoogle,
  MENSAJE_SIN_CREDENCIALES,
  MENSAJE_SIN_TOKENS,
  prepararAcceso,
  postRequest,
  getRequest,
  getRawRequest,
  putJson,
  postJson,
  postBinary,
  getValidAccessToken,
};
