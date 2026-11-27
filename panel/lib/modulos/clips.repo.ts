import "server-only";
import { existsSync } from "node:fs";
import { readFile, readdir, stat } from "node:fs/promises";
import path from "node:path";
import { escribirAtomico } from "../archivos";
import { leerConfig } from "../config";
import { estadoFfmpeg } from "../entorno";
import { listJobs } from "../jobs";
import { clipsPath, relativa, repoPath } from "../paths";
import {
  MontajeSchema,
  PlanClipsSchema,
  ProgresoSchema,
  esClip,
  pasoDe,
  porQueNoParsea,
  type CatalogoLlamados,
  type EstadoTrabajo,
  type Montaje,
  type PlanClips,
  type ProgresoClips,
  type Trabajo,
} from "./clips";

/**
 * The clips pipeline as files on disk, in `workspace/clips/<slug>/`.
 *
 * Nothing here is in the database, on purpose: the plan, the progress and the
 * montage are files the Python tools write and a person can open in an editor.
 * Only the verdict on a finished clip is a row (`curar.repo.ts`).
 */

/** Only what a folder or file name can be. Anything else is a traversal attempt. */
const SEGURO = /^[A-Za-z0-9._-]{1,200}$/;

/**
 * Resolves a path inside one video's folder, refusing anything that escapes.
 * The regex alone is not the guard -- `..` matches it -- the resolve-and-prefix
 * check is what closes it.
 */
function rutaEn(slug: string, ...dentro: string[]): string | null {
  if (!SEGURO.test(slug) || dentro.some((s) => !SEGURO.test(s))) return null;
  const raiz = path.resolve(clipsPath());
  const abs = path.resolve(raiz, slug, ...dentro);
  return abs.startsWith(raiz + path.sep) ? abs : null;
}

export function rutaSlug(slug: string): string | null {
  return rutaEn(slug);
}

export function rutaPlan(slug: string): string | null {
  return rutaEn(slug, "momentos.json");
}

export function rutaProgreso(slug: string): string | null {
  return rutaEn(slug, "progreso.json");
}

export function rutaMontaje(slug: string): string | null {
  return rutaEn(slug, "montaje.json");
}

/** Resolves a clip on disk, refusing anything that escapes the clips folder or is not an .mp4. */
export function rutaClip(slug: string, archivo: string): string | null {
  if (!archivo.toLowerCase().endsWith(".mp4")) return null;
  return rutaEn(slug, archivo);
}

function codigo(error: unknown): string | undefined {
  return (error as NodeJS.ErrnoException | undefined)?.code;
}

/* -------------------------------------------------------------- lecturas --- */

/**
 * The plan and the mtime it was read at. `visto` is the optimistic lock: a
 * person in a terminal can be rewriting momentos.json while a title is edited
 * here, and the panel must not win that race by being last. Throws on a
 * malformed file: "el archivo está roto" is not "no hay momentos".
 */
export async function leerPlan(slug: string): Promise<{ plan: PlanClips; visto: string } | null> {
  const ruta = rutaPlan(slug);
  if (!ruta) return null;
  let crudo: string;
  let visto: string;
  try {
    crudo = await readFile(ruta, "utf8");
    visto = (await stat(ruta)).mtime.toISOString();
  } catch (error) {
    if (codigo(error) === "ENOENT") return null;
    throw error;
  }
  return { plan: PlanClipsSchema.parse(JSON.parse(crudo)), visto };
}

export type ResultadoEscritura = "ok" | "cambio" | "no_existe";

/** Writes the plan back, atomically, refusing to overwrite a file that moved underneath. */
export async function escribirPlan(slug: string, plan: PlanClips, visto: string): Promise<ResultadoEscritura> {
  const ruta = rutaPlan(slug);
  if (!ruta) return "no_existe";
  let actual: string;
  try {
    actual = (await stat(ruta)).mtime.toISOString();
  } catch (error) {
    if (codigo(error) === "ENOENT") return "no_existe";
    throw error;
  }
  if (actual !== visto) return "cambio";
  await escribirAtomico(ruta, `${JSON.stringify(plan, null, 2)}\n`);
  return "ok";
}

/**
 * The progress file, or null. A file that is missing, half written or off the
 * schema is reported as no progress: it is a hint about a run, not the run.
 */
export async function leerProgreso(slug: string): Promise<ProgresoClips | null> {
  const ruta = rutaProgreso(slug);
  if (!ruta) return null;
  let crudo: string;
  try {
    crudo = await readFile(ruta, "utf8");
  } catch (error) {
    if (codigo(error) === "ENOENT") return null;
    throw error;
  }
  try {
    return ProgresoSchema.parse(JSON.parse(crudo));
  } catch (error) {
    console.warn(`[clips] progreso.json de ${slug} no se pudo leer: ${porQueNoParsea(error).slice(0, 200)}`);
    return null;
  }
}

/** The montage, or null when it is missing or unreadable (the clips are then shown as files). */
export async function leerMontaje(slug: string): Promise<Montaje | null> {
  const ruta = rutaMontaje(slug);
  if (!ruta) return null;
  let crudo: string;
  try {
    crudo = await readFile(ruta, "utf8");
  } catch (error) {
    if (codigo(error) === "ENOENT") return null;
    throw error;
  }
  try {
    return MontajeSchema.parse(JSON.parse(crudo));
  } catch (error) {
    console.warn(`[clips] montaje.json de ${slug} no se pudo leer: ${porQueNoParsea(error).slice(0, 200)}`);
    return null;
  }
}

/** The numbered .mp4 files in a folder, sorted the way they were cut. */
async function clipsEn(dir: string): Promise<string[]> {
  try {
    return (await readdir(dir)).filter(esClip).sort((a, b) => a.localeCompare(b));
  } catch (error) {
    if (codigo(error) === "ENOENT") return [];
    throw error;
  }
}

/* -------------------------------------------------------------- llamados --- */

/**
 * The callout catalog, `brand/llamados.json`, as the editor offers it: the
 * words and the default for clips. montar.py validates it again before it
 * renders (`tools/clips/llamados.py`); this only lists what is there.
 */
export async function leerLlamados(): Promise<CatalogoLlamados> {
  let crudo: string;
  try {
    crudo = await readFile(repoPath("brand", "llamados.json"), "utf8");
  } catch (error) {
    if (codigo(error) === "ENOENT") return { palabras: [], porDefecto: null, problema: null };
    throw error;
  }
  try {
    const datos = JSON.parse(crudo) as { por_defecto?: { clips?: unknown }; llamados?: Array<{ palabra?: unknown }> };
    const palabras = (Array.isArray(datos.llamados) ? datos.llamados : [])
      .map((l) => (typeof l.palabra === "string" ? l.palabra.trim() : ""))
      .filter(Boolean);
    const defecto = typeof datos.por_defecto?.clips === "string" ? datos.por_defecto.clips : null;
    return { palabras, porDefecto: defecto && palabras.includes(defecto) ? defecto : null, problema: null };
  } catch (error) {
    return { palabras: [], porDefecto: null, problema: `brand/llamados.json no se puede leer: ${(error as Error).message}` };
  }
}

/* --------------------------------------------------------------- corrida --- */

/** A pipeline run of this video going on now, from the job registry. */
export async function jobCorriendoPara(slug: string): Promise<EstadoTrabajo["jobCorriendo"]> {
  for (const job of await listJobs(50)) {
    if (job.status !== "running" || job.meta?.["slug"] !== slug) continue;
    const capacidad = typeof job.meta["capacidad"] === "string" ? job.meta["capacidad"] : null;
    const numero = typeof job.meta["numero"] === "number" ? job.meta["numero"] : null;
    return { id: job.id, capacidad, desde: job.createdAt, numero };
  }
  return null;
}

/* --------------------------------------------------------------- estados --- */

/**
 * Everything the editor of one video needs, in one read. Used by both the page
 * and the polling route, so the two cannot drift into different answers.
 */
export async function leerTrabajo(slug: string): Promise<EstadoTrabajo | null> {
  const dir = rutaSlug(slug);
  const ruta = rutaPlan(slug);
  if (!dir || !ruta) return null;
  try {
    if (!(await stat(dir)).isDirectory()) return null;
  } catch (error) {
    if (codigo(error) === "ENOENT") return null;
    throw error;
  }

  let plan: PlanClips | null = null;
  let visto: string | null = null;
  let planRoto: EstadoTrabajo["planRoto"] = null;
  try {
    const leido = await leerPlan(slug);
    if (leido) {
      plan = leido.plan;
      visto = leido.visto;
    }
  } catch (error) {
    // The file is there and unusable. Said as such, with the path: the fix is
    // to open that file, not to run anything again.
    planRoto = { ruta: relativa(ruta), detalle: porQueNoParsea(error).slice(0, 600) };
  }

  const [progreso, montaje, clips, ffmpeg, jobCorriendo, llamados] = await Promise.all([
    leerProgreso(slug),
    leerMontaje(slug),
    clipsEn(dir),
    estadoFfmpeg(),
    jobCorriendoPara(slug),
    leerLlamados(),
  ]);

  const bajado = path.join(dir, "fuente.mp4");
  const fuente = plan?.video ?? montaje?.video ?? (existsSync(bajado) ? bajado : null);

  return {
    slug,
    paso: pasoDe({ tienePlan: plan !== null || planRoto !== null, momentos: plan?.momentos.length ?? 0, clips: clips.length }),
    plan,
    visto,
    planRoto,
    progreso,
    montaje,
    clips,
    fuente,
    fuenteExiste: fuente !== null && existsSync(fuente),
    ffmpeg,
    jobCorriendo,
    llamados,
  };
}

/* -------------------------------------------------------------- listados --- */

/** Every video folder in `workspace/clips/`, newest first. */
export async function listarTrabajos(): Promise<Trabajo[]> {
  const raiz = clipsPath();
  let slugs: string[];
  try {
    slugs = (await readdir(raiz, { withFileTypes: true }))
      .filter((entrada) => entrada.isDirectory() && SEGURO.test(entrada.name))
      .map((entrada) => entrada.name);
  } catch (error) {
    if (codigo(error) === "ENOENT") return [];
    throw error;
  }

  const trabajos = await Promise.all(
    slugs.map(async (slug): Promise<Trabajo> => {
      const dir = path.join(raiz, slug);
      const clips = await clipsEn(dir);
      let tienePlan = false;
      let momentos: Trabajo["momentos"] = [];
      try {
        const leido = await leerPlan(slug);
        if (leido) {
          tienePlan = true;
          momentos = leido.plan.momentos;
        }
      } catch (error) {
        // A broken plan: the folder is still on step 2, and its editor shows the parse error.
        console.warn(`[clips] el plan de ${slug} no se puede leer: ${porQueNoParsea(error).slice(0, 200)}`);
        tienePlan = true;
      }
      const actualizado = (await stat(dir)).mtime.toISOString();
      return { slug, paso: pasoDe({ tienePlan, momentos: momentos.length, clips: clips.length }), momentos, clips, actualizado };
    }),
  );

  return trabajos.sort((a, b) => (b.actualizado ?? "").localeCompare(a.actualizado ?? ""));
}

const EXTENSIONES_VIDEO = [".mp4", ".mkv", ".mov", ".webm", ".avi", ".m4v"];

export type FuentesDeVideo = {
  /** Full paths, newest name first. */
  videos: string[];
  /** The folders that were read, with what happened, for the empty state. */
  carpetas: Array<{ clave: "clips_source" | "recordings"; ruta: string; existe: boolean }>;
};

/**
 * The recordings this machine can cut clips from, as full paths: the vertical
 * recordings of `folders.clips_source` (the normal source, `sacar-clips` step
 * 1) and the recordings of `folders.recordings`, both from config.json.
 * Full paths because the value goes straight to the engine.
 */
export async function listarVideosFuente(): Promise<FuentesDeVideo> {
  const { carpetas } = leerConfig();
  const resultado: FuentesDeVideo = { videos: [], carpetas: [] };
  for (const clave of ["clips_source", "recordings"] as const) {
    const ruta = carpetas[clave];
    if (!ruta) continue;
    let entradas;
    try {
      entradas = await readdir(ruta, { withFileTypes: true });
    } catch (error) {
      if (codigo(error) !== "ENOENT" && codigo(error) !== "ENOTDIR") throw error;
      resultado.carpetas.push({ clave, ruta, existe: false });
      continue;
    }
    resultado.carpetas.push({ clave, ruta, existe: true });
    for (const e of entradas) {
      if (e.isFile() && EXTENSIONES_VIDEO.includes(path.extname(e.name).toLowerCase())) {
        resultado.videos.push(path.join(ruta, e.name));
      }
    }
  }
  resultado.videos = [...new Set(resultado.videos)].sort((a, b) => path.basename(b).localeCompare(path.basename(a)));
  return resultado;
}
