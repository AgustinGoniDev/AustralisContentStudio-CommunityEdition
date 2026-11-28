import "server-only";
import { readFileSync } from "node:fs";
import { homedir } from "node:os";
import path from "node:path";
import { z } from "zod";
import { repoPath } from "./paths";

/**
 * What the panel reads from `config.json`: the language, the time zone and the
 * folders of this machine. The same file and the same rules as
 * `tools/studio_config.py`, which is the reference: a relative folder is
 * resolved from the root, `~` is the home folder, and a variable of the
 * environment with the engines' name (OBS_DIR, CLIPS_FUENTE_DIR) wins over
 * the file for one run.
 *
 * Read on every call, so a value changed in config.json applies without
 * restarting the panel.
 */

const ConfigSchema = z.looseObject({
  language: z.string().max(10).optional(),
  timezone: z.string().max(80).optional(),
  folders: z.record(z.string(), z.unknown()).optional(),
  assistant: z.unknown().optional(),
});

/** The assistant the person uses, and whose CLI the panel runs: `assistant` in config.json. */
export const ASISTENTES = ["claude", "codex"] as const;
export type Asistente = (typeof ASISTENTES)[number];

/**
 * The assistant from config.json's value, with `STUDIO_ASSISTANT` winning for
 * one run, as in `tools/studio_config.py`. Missing is `claude`; anything else
 * is `claude` too, with the reason, so a typo is said and not obeyed.
 */
export function asistenteDe(valor: unknown, delEntorno?: string): { asistente: Asistente; problema: string | null } {
  const crudo = delEntorno?.trim() ? delEntorno : valor;
  if (crudo === undefined || crudo === null || crudo === "") return { asistente: "claude", problema: null };
  const texto = typeof crudo === "string" ? crudo.trim().toLowerCase() : "";
  const conocido = ASISTENTES.find((a) => a === texto);
  if (conocido) return { asistente: conocido, problema: null };
  return {
    asistente: "claude",
    problema: `"assistant" de config.json tiene que ser "claude" o "codex" (dice ${JSON.stringify(crudo)}): uso claude.`,
  };
}

export type ConfigEstudio = {
  idioma: string;
  zonaHoraria: string;
  /** Whose CLI chooses the clip moments: `assistant` in config.json. */
  asistente: Asistente;
  /** Absolute folders, by their key in `folders`. Empty or missing keys are left out. */
  carpetas: Partial<Record<ClaveCarpeta, string>>;
  /** Why config.json could not be read, when it could not. The defaults apply. */
  problema: string | null;
};

export type ClaveCarpeta = "recordings" | "clips_source";

/** The engines' variable name for each folder, as `FOLDER_KEYS` in studio_config.py. */
const VARIABLE_DE: Record<ClaveCarpeta, string> = {
  recordings: "OBS_DIR",
  clips_source: "CLIPS_FUENTE_DIR",
};

const POR_DEFECTO = {
  idioma: "es",
  zonaHoraria: "America/Argentina/Buenos_Aires",
  recordings: "workspace/recordings",
};

function resolver(valor: string): string {
  const expandido = valor.startsWith("~") ? path.join(homedir(), valor.slice(1)) : valor;
  return path.isAbsolute(expandido) ? path.normalize(expandido) : repoPath(expandido);
}

export function leerConfig(): ConfigEstudio {
  let datos: z.infer<typeof ConfigSchema> = {};
  let problema: string | null = null;
  try {
    const lectura = ConfigSchema.safeParse(JSON.parse(readFileSync(repoPath("config.json"), "utf8")));
    if (lectura.success) datos = lectura.data;
    else problema = `config.json no tiene la forma esperada: ${lectura.error.message.slice(0, 200)}`;
  } catch (error) {
    const codigo = (error as NodeJS.ErrnoException).code;
    // A missing file is the defaults, as in studio_config.py; anything else is said.
    if (codigo !== "ENOENT") problema = `No pude leer config.json: ${(error as Error).message}`;
  }

  const carpetas: ConfigEstudio["carpetas"] = {};
  for (const clave of Object.keys(VARIABLE_DE) as ClaveCarpeta[]) {
    const delEntorno = process.env[VARIABLE_DE[clave]]?.trim();
    const delArchivo = datos.folders?.[clave];
    const valor =
      delEntorno ||
      (typeof delArchivo === "string" && delArchivo.trim() !== "" ? delArchivo.trim() : "") ||
      (clave === "recordings" && delArchivo === undefined ? POR_DEFECTO.recordings : "");
    if (valor) carpetas[clave] = resolver(valor);
  }

  const idioma = (process.env["STUDIO_LANGUAGE"] ?? datos.language ?? POR_DEFECTO.idioma).trim().toLowerCase();
  const asistente = asistenteDe(datos.assistant, process.env["STUDIO_ASSISTANT"]);
  return {
    idioma: idioma || POR_DEFECTO.idioma,
    zonaHoraria: datos.timezone?.trim() || POR_DEFECTO.zonaHoraria,
    asistente: asistente.asistente,
    carpetas,
    problema: problema ?? asistente.problema,
  };
}
