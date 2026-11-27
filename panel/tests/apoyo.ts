import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";

/**
 * A throwaway studio for one test file: a root with `.studio-root`, its own
 * SQLite file, one video folder with a rendered clip, and the fake ghl.py.
 * Nothing touches the real repository's workspace or any real account.
 */

export const GHL_FALSO = path.resolve(import.meta.dirname, "fixtures", "ghl_falso.py");

export const SLUG = "2026-11-24-prueba";
export const ARCHIVO = "01-un-clip.mp4";
export const HUELLA = "abc123def4567890";

export type Estudio = { raiz: string; db: string; limpiar: () => void };

export function crearEstudio(): Estudio {
  const raiz = mkdtempSync(path.join(tmpdir(), "studio-panel-test-"));
  writeFileSync(path.join(raiz, ".studio-root"), "raíz de prueba\n");
  writeFileSync(path.join(raiz, "config.json"), JSON.stringify({ language: "es", timezone: "UTC" }));
  const carpeta = path.join(raiz, "workspace", "clips", SLUG);
  mkdirSync(carpeta, { recursive: true });
  writeFileSync(path.join(carpeta, ARCHIVO), Buffer.alloc(64));
  escribirMontaje(raiz, HUELLA);
  writeFileSync(
    path.join(carpeta, "momentos.json"),
    JSON.stringify({ video: "fuente.mp4", slug: SLUG, momentos: [{ inicio: 0, fin: 30, titulo: "Un clip", marca_agua: true }] }),
  );
  const db = path.join(raiz, "workspace", "panel.db");
  process.env["STUDIO_ROOT"] = raiz;
  process.env["PANEL_DB"] = db;
  process.env["PANEL_GHL_SCRIPT"] = GHL_FALSO;
  configurarGhl(true);
  return {
    raiz,
    db,
    limpiar: () => rmSync(raiz, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 }),
  };
}

export function escribirMontaje(raiz: string, huella: string): void {
  const carpeta = path.join(raiz, "workspace", "clips", SLUG);
  writeFileSync(
    path.join(carpeta, "montaje.json"),
    JSON.stringify({
      video: "fuente.mp4",
      clips: [{ numero: 1, titulo: "Un clip", archivo: ARCHIVO, inicio: 0, fin: 30, duracion: 28.5, silencio_sacado: 1.5, huella }],
    }),
  );
}

/** Fake keys in the environment (never real ones), or none. */
export function configurarGhl(con: boolean): void {
  const claves: Record<string, string> = {
    GHL_API_KEY: "clave-de-prueba",
    GHL_LOCATION_ID: "subcuenta-de-prueba",
    GHL_USER_ID: "usuario-de-prueba",
    GHL_SOCIAL_ACCOUNTS: "tiktok=id-tt,youtube=id-yt,instagram=id-ig",
  };
  for (const [nombre, valor] of Object.entries(claves)) {
    if (con) process.env[nombre] = valor;
    else delete process.env[nombre];
  }
}

/** The fake's answers for the next call. */
export function falso(o: { ensayo?: number; confirmar?: number; dormir?: number; listar?: string; registro?: string }): void {
  const fijar = (nombre: string, valor: string | number | undefined) => {
    if (valor === undefined) delete process.env[nombre];
    else process.env[nombre] = String(valor);
  };
  fijar("GHL_FALSO_ENSAYO", o.ensayo);
  fijar("GHL_FALSO_CONFIRMAR", o.confirmar);
  fijar("GHL_FALSO_DORMIR", o.dormir);
  fijar("GHL_FALSO_LISTAR", o.listar);
  fijar("GHL_FALSO_REGISTRO", o.registro);
}
