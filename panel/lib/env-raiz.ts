import "server-only";
import { readFileSync } from "node:fs";
import { repoPath } from "./paths";

/**
 * The repository `.env`: the keys of this machine, next to the code that uses
 * them and out of git.
 *
 * The panel only asks whether a key has a value -- to say what is missing
 * before offering to publish -- and never shows one. The tools read the same
 * file with the same rules (`studio_config.secret`, `tools/ghl/_config.py`):
 * the environment first, then the file, a blank value counts as missing, and a
 * pair of matching quotes around a value is removed.
 */

function quitarComillas(valor: string): string {
  if (valor.length >= 2 && valor[0] === valor[valor.length - 1] && (valor[0] === '"' || valor[0] === "'")) {
    return valor.slice(1, -1);
  }
  return valor;
}

/** One key from the repository .env, or undefined when the file or the key is not there. */
export function leerClaveDelEnv(nombre: string): string | undefined {
  let contenido: string;
  try {
    contenido = readFileSync(repoPath(".env"), "utf8").replace(/^﻿/, "");
  } catch (error) {
    // No .env on this machine is a normal state: every key is absent.
    if ((error as NodeJS.ErrnoException).code === "ENOENT") return undefined;
    throw error;
  }
  for (const linea of contenido.split(/\r?\n/)) {
    let limpia = linea.trim();
    if (limpia === "" || limpia.startsWith("#")) continue;
    if (limpia.startsWith("export ")) limpia = limpia.slice("export ".length).trim();
    const corte = limpia.indexOf("=");
    if (corte < 0 || limpia.slice(0, corte).trim() !== nombre) continue;
    return quitarComillas(limpia.slice(corte + 1).trim());
  }
  return undefined;
}

/** The environment first, then the repository .env. An empty or blank value counts as missing. */
export function leerConfiguracion(nombre: string): string | undefined {
  const delEntorno = process.env[nombre]?.trim();
  if (delEntorno) return delEntorno;
  const delArchivo = leerClaveDelEnv(nombre)?.trim();
  return delArchivo ? delArchivo : undefined;
}
