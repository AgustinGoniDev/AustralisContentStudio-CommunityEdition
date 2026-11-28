import "server-only";
import { existsSync } from "node:fs";
import path from "node:path";
import { leerConfiguracion } from "./env-raiz";
import { REDES_CLIP, type RedClip } from "./modulos/publicar";
import { toolPath } from "./paths";
import { lanzar, terminar } from "./procesos";

/**
 * What this machine has for the two things the panel launches: ffmpeg for the
 * clips, and GoHighLevel for publishing. Probed, never read from a document.
 * The full check of the machine is `/chequeo` in the studio's chat
 * (`tools/setup/check.py`); this is only what a screen needs to say before
 * offering a button that would fail.
 */

/* ---------------------------------------------------------------- ffmpeg --- */

export type EstadoFfmpeg = { conectada: boolean; detalle: string; remedio: string | null };

const VIGENCIA_MS = 5 * 60_000;
let ffmpegCache: { estado: EstadoFfmpeg; hasta: number } | null = null;

function probarFfmpeg(): Promise<EstadoFfmpeg> {
  return new Promise((resolver) => {
    let salida = "";
    const hijo = lanzar("ffmpeg", ["-hide_banner", "-version"], { stdio: ["ignore", "pipe", "ignore"] });
    const reloj = setTimeout(() => {
      terminar(hijo);
      resolver({ conectada: false, detalle: "ffmpeg no respondió en 15 segundos.", remedio: "Pedí «revisá mi máquina» en el chat del estudio." });
    }, 15_000);
    hijo.stdout?.on("data", (trozo: Buffer) => (salida += trozo.toString("utf8")));
    hijo.on("error", (error: NodeJS.ErrnoException) => {
      clearTimeout(reloj);
      resolver({
        conectada: false,
        detalle: error.code === "ENOENT" ? "ffmpeg no está en el PATH." : `ffmpeg no arrancó: ${error.message}`,
        remedio: "Pedí «revisá mi máquina» en el chat del estudio: lo instala.",
      });
    });
    hijo.on("close", (codigo) => {
      clearTimeout(reloj);
      const version = salida.split(/\r?\n/)[0]?.trim() ?? "";
      resolver(
        codigo === 0
          ? { conectada: true, detalle: version || "ffmpeg responde.", remedio: null }
          : { conectada: false, detalle: `ffmpeg salió con código ${codigo}.`, remedio: "Pedí «revisá mi máquina» en el chat del estudio." },
      );
    });
  });
}

/** ffmpeg as last probed, probed again once the answer is five minutes old. */
export async function estadoFfmpeg(): Promise<EstadoFfmpeg> {
  if (ffmpegCache && ffmpegCache.hasta > Date.now()) return ffmpegCache.estado;
  const estado = await probarFfmpeg();
  ffmpegCache = { estado, hasta: Date.now() + VIGENCIA_MS };
  return estado;
}

/* ----------------------------------------------------------- GoHighLevel --- */

export type EstadoGhl = {
  /** Everything needed to publish is there. */
  listo: boolean;
  /** What is missing, one sentence each, for the screen. Empty when `listo`. */
  faltan: string[];
  /** The networks of `REDES_CLIP` that GHL_SOCIAL_ACCOUNTS names. */
  redes: RedClip[];
  /** The script the panel runs. */
  script: string;
};

/**
 * The GoHighLevel CLI the panel runs. `PANEL_GHL_SCRIPT` points at another
 * one: the test double the tests use, so no test can reach a real account.
 */
export function scriptGhl(): string {
  const forzado = process.env["PANEL_GHL_SCRIPT"]?.trim();
  return forzado ? path.resolve(forzado) : toolPath("ghl", "ghl.py");
}

/** The aliases of a "nombre=id,nombre=id" value. The ids are not read. */
export function aliasDeCuentas(valor: string | undefined): string[] {
  return (valor ?? "")
    .split(",")
    .map((item) => item.trim())
    .filter((item) => item.includes("="))
    .map((item) => item.slice(0, item.indexOf("=")).trim())
    .filter(Boolean);
}

/**
 * Whether publishing can be offered, and if not, what is missing. Only asks
 * whether each key has a value; no value is read out or shown.
 */
export function estadoGhl(): EstadoGhl {
  const script = scriptGhl();
  const faltan: string[] = [];
  if (!existsSync(script)) faltan.push("La herramienta de GoHighLevel (tools/ghl/ghl.py) no está en esta copia.");
  const claves: Array<[string, string]> = [
    ["GHL_API_KEY", "la clave de la integración privada"],
    ["GHL_LOCATION_ID", "el id de la subcuenta"],
    ["GHL_USER_ID", "el id del usuario que firma las publicaciones"],
  ];
  for (const [nombre, que] of claves) {
    if (!leerConfiguracion(nombre)) faltan.push(`Falta ${nombre} en .env: ${que}.`);
  }
  const alias = aliasDeCuentas(leerConfiguracion("GHL_SOCIAL_ACCOUNTS"));
  const redes = REDES_CLIP.filter((red) => alias.includes(red));
  if (redes.length === 0) {
    faltan.push(
      "Falta GHL_SOCIAL_ACCOUNTS en .env con al menos una de estas cuentas: tiktok, youtube o instagram " +
        "(la lista sale de `python tools/ghl/ghl.py social cuentas --format plain`).",
    );
  }
  return { listo: faltan.length === 0, faltan, redes, script };
}
