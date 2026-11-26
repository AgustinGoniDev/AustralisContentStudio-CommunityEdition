#!/usr/bin/env node
/**
 * setup-auth.js — Autoriza el canal de YouTube en esta máquina (OAuth 2.0).
 *
 * Corre una vez por máquina, o cuando se revoca o vence la autorización. Abre el
 * navegador, espera la vuelta de Google en localhost y guarda los tokens en
 * tools/youtube-channel-admin/.tokens.json, que no se versiona.
 *
 * Uso, desde la raíz del repositorio:
 *   node tools/youtube-channel-admin/setup-auth.js
 *
 * Necesita, en el .env de la raíz: YOUTUBE_CLIENT_ID y YOUTUBE_CLIENT_SECRET (o
 * GOOGLE_CLIENT_ID y GOOGLE_CLIENT_SECRET), de un cliente OAuth de tipo «App de
 * escritorio» del Google Cloud de la persona. Opcional: YOUTUBE_REDIRECT_PORT.
 *
 * Códigos de salida: 0 autorizado | 1 error | 3 falta configurar.
 */

const http = require('http');
const fs = require('fs');
const { execSync, execFileSync } = require('child_process');
const { URL } = require('url');

const {
  EXIT,
  ENV_PATH,
  TOKENS_PATH,
  loadEnv,
  leerClave,
  postRequest,
  credencialesGoogle,
  MENSAJE_SIN_CREDENCIALES,
} = require('./helpers');

// ─── Config ─────────────────────────────────────────────────────────────────
// El panel local corre en el 3000: la vuelta de Google no puede usar ese puerto,
// porque el servidor no arranca o la respuesta cae en el panel. Con un cliente
// de tipo escritorio Google acepta cualquier puerto de localhost; con uno de
// tipo web hay que registrar la URI exacta en Google Cloud.
const PUERTO_POR_DEFECTO = 3005;
const SCOPES = [
  'https://www.googleapis.com/auth/youtube.readonly',
  'https://www.googleapis.com/auth/yt-analytics.readonly',
  'https://www.googleapis.com/auth/youtube.force-ssl',
].join(' ');
const ESPERA_MS = 5 * 60 * 1000;

function puertoDeRegreso(env) {
  const valor = leerClave(env, 'YOUTUBE_REDIRECT_PORT');
  if (!valor) return PUERTO_POR_DEFECTO;
  const puerto = Number(valor);
  if (!Number.isInteger(puerto) || puerto < 1024 || puerto > 65535) {
    throw new Error(`YOUTUBE_REDIRECT_PORT tiene que ser un número entre 1024 y 65535; dice "${valor}".`);
  }
  return puerto;
}

// ─── Abrir el navegador ──────────────────────────────────────────────────────
function abrirNavegador(url) {
  try {
    if (process.platform === 'win32') {
      // start necesita el shell; la dirección va entre comillas por los & de la consulta.
      execSync(`start "" "${url}"`, { stdio: 'ignore' });
    } else if (process.platform === 'darwin') {
      execFileSync('open', [url], { stdio: 'ignore' });
    } else {
      execFileSync('xdg-open', [url], { stdio: 'ignore' });
    }
  } catch {
    console.log('\nNo se pudo abrir el navegador. Abrí esta dirección a mano:\n');
    console.log(url);
  }
}

// ─── Esperar el código de autorización ───────────────────────────────────────
function esperarCodigo(puerto) {
  return new Promise((resolve, reject) => {
    let temporizador;
    const server = http.createServer((req, res) => {
      const reqUrl = new URL(req.url, `http://localhost:${puerto}`);
      if (reqUrl.pathname !== '/callback') {
        res.writeHead(404);
        res.end('Not found');
        return;
      }
      const code = reqUrl.searchParams.get('code');
      const error = reqUrl.searchParams.get('error');
      if (error) {
        res.writeHead(400, { 'Content-Type': 'text/html; charset=utf-8' });
        res.end('<h1>No se autorizó</h1><p>Podés cerrar esta ventana y volver a Claude Code.</p>');
        clearTimeout(temporizador);
        server.close();
        reject(new Error(`Google respondió: ${error}`));
        return;
      }
      if (code) {
        res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' });
        res.end('<h1>Listo, canal autorizado</h1><p>Podés cerrar esta ventana y volver a Claude Code.</p>');
        clearTimeout(temporizador);
        server.close();
        resolve(code);
      }
    });

    server.listen(puerto, 'localhost', () => {
      console.log(`Esperando la vuelta de Google en localhost:${puerto}...`);
    });
    server.on('error', (err) => {
      clearTimeout(temporizador);
      if (err.code === 'EADDRINUSE') {
        reject(new Error(`El puerto ${puerto} está en uso. Cerrá el programa que lo usa, o poné otro número en ` +
          'YOUTUBE_REDIRECT_PORT, en .env.'));
      } else {
        reject(err);
      }
    });
    temporizador = setTimeout(() => {
      server.close();
      reject(new Error('Pasaron 5 minutos sin la vuelta de Google: no se autorizó. Se puede volver a correr.'));
    }, ESPERA_MS);
  });
}

// ─── Main ────────────────────────────────────────────────────────────────────
async function main() {
  console.log('=== Autorizar el canal de YouTube ===\n');

  const env = loadEnv();
  const { clientId, clientSecret } = credencialesGoogle(env);
  if (!clientId || !clientSecret) {
    console.error(MENSAJE_SIN_CREDENCIALES);
    console.error(`Buscado en: ${ENV_PATH}`);
    return EXIT.FALTA_CONFIGURAR;
  }

  const puerto = puertoDeRegreso(env);
  const redirectUri = `http://localhost:${puerto}/callback`;
  console.log(`La vuelta de Google va a ${redirectUri}. Con un cliente de tipo «App de escritorio» no hace falta`);
  console.log('registrarla; con uno de tipo web, tiene que estar cargada tal cual en Google Cloud.\n');

  const authUrl = new URL('https://accounts.google.com/o/oauth2/v2/auth');
  authUrl.searchParams.set('client_id', clientId);
  authUrl.searchParams.set('redirect_uri', redirectUri);
  authUrl.searchParams.set('response_type', 'code');
  authUrl.searchParams.set('scope', SCOPES);
  authUrl.searchParams.set('access_type', 'offline');
  authUrl.searchParams.set('prompt', 'consent'); // fuerza el refresh_token

  console.log('Abriendo el navegador: elegí la cuenta del canal y aceptá los permisos.\n');
  abrirNavegador(authUrl.toString());

  const code = await esperarCodigo(puerto);
  console.log('\nCódigo recibido. Pidiendo los tokens...');

  const tokenResponse = await postRequest('oauth2.googleapis.com', '/token', {
    code,
    client_id: clientId,
    client_secret: clientSecret,
    redirect_uri: redirectUri,
    grant_type: 'authorization_code',
  });

  if (tokenResponse.error) {
    throw new Error(`Google no dio los tokens: ${tokenResponse.error_description || tokenResponse.error}`);
  }
  if (!tokenResponse.refresh_token) {
    throw new Error('No se recibió refresh_token: la cuenta ya había dado permiso antes. Revocalo en ' +
      'https://myaccount.google.com/permissions y volvé a correr este script.');
  }

  const tokens = {
    access_token: tokenResponse.access_token,
    refresh_token: tokenResponse.refresh_token,
    expires_at: Date.now() + (tokenResponse.expires_in - 60) * 1000,
    token_type: tokenResponse.token_type,
    scope: tokenResponse.scope,
  };
  fs.writeFileSync(TOKENS_PATH, JSON.stringify(tokens, null, 2));

  console.log(`\nTokens guardados en ${TOKENS_PATH} (no se versiona).`);
  console.log('Para probar: node tools/youtube-channel-admin/fetch-metrics.js --dias 7 --videos 1\n');
  return EXIT.OK;
}

main()
  .then((codigo) => {
    process.exitCode = codigo;
  })
  .catch((err) => {
    console.error(`Error: ${err.message}`);
    process.exitCode = EXIT.ERROR;
  });
