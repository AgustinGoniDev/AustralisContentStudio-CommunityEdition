import "server-only";

import { existsSync } from "node:fs";
import { mkdir, readFile } from "node:fs/promises";
import path from "node:path";

import { escribirAtomico } from "../archivos";
import { runClaude } from "../claude";
import { leerConfig } from "../config";
import { repoPath, toolPath, workspacePath } from "../paths";
import { lanzar, terminar } from "../procesos";
import { correrPython } from "../python";

import {
  CTA_SEGUNDOS,
  PLACA_SEGUNDOS,
  PlanClipsSchema,
  VELOCIDAD_POR_DEFECTO,
  aplicarAjustes,
  idDeYoutube,
  porQueNoParsea,
  videoYoutubeDe,
  type Opciones,
  type PlanClips,
} from "./clips";
import { escribirPlan, leerMontaje, leerPlan, leerProgreso, rutaPlan, rutaProgreso, rutaSlug } from "./clips.repo";

/**
 * The stages that turn a recording into clips, run as processes: transcribe,
 * choose, prepare, refine, render. Three of them are scripts; only choosing
 * needs judgement, and the model is asked that one question with `runClaude`,
 * which runs with no tools at all. This module writes `momentos.json`; the
 * model only ever returns text.
 *
 * The criteria are the `sacar-clips` skill's, read at run time, and the rules
 * tagged `[clips]` or `[todo]` in `brand/reglas.md` go with them: a rule wins
 * over the skill, as the skill itself says.
 */

const TIEMPO_TRANSCRIBIR = 45 * 60_000;
const TIEMPO_ELEGIR = 10 * 60_000;
const TIEMPO_MINIATURA = 3 * 60_000;
const TIEMPO_AFINAR = 25 * 60_000;
const TIEMPO_MONTAR = 30 * 60_000;

export type PasoPipeline = "transcribir" | "elegir" | "preparar" | "afinar" | "montar";

/** How long the recording is, so the progress bar has something real to divide by. */
function duracionDe(video: string): Promise<number | null> {
  return new Promise((resolver) => {
    const hijo = lanzar("ffprobe", ["-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", video], {
      stdio: ["ignore", "pipe", "ignore"],
    });
    let salida = "";
    const reloj = setTimeout(() => {
      terminar(hijo);
      resolver(null);
    }, 60_000);
    hijo.stdout?.on("data", (trozo: Buffer) => (salida += trozo.toString("utf8")));
    hijo.on("error", (error) => {
      // Without ffprobe there is no total: the bar shows a count instead.
      console.warn(`[clips] ffprobe no arrancó: ${error.message}`);
      clearTimeout(reloj);
      resolver(null);
    });
    hijo.on("close", () => {
      clearTimeout(reloj);
      const numero = Number.parseFloat(salida.trim());
      resolver(Number.isFinite(numero) && numero > 0 ? numero : null);
    });
  });
}

type Progreso = {
  paso: PasoPipeline;
  slug: string;
  iniciado: string;
  actualizado: string;
  estado: "corriendo" | "termino" | "fallo";
  unidad: "clips" | "segundos";
  total: number | null;
  hechos: number;
  salteados: number;
  actual: string | null;
  detalle: string | null;
};

/** The same shape and atomic write as the `Progreso` class of `tools/clips/progreso.py`. */
async function escribirProgreso(slug: string, datos: Partial<Progreso> & { paso: PasoPipeline }): Promise<void> {
  const ruta = rutaProgreso(slug);
  if (!ruta) return;
  const ahora = new Date().toISOString();
  const completo: Progreso = {
    slug,
    iniciado: ahora,
    estado: "corriendo",
    unidad: "segundos",
    total: null,
    hechos: 0,
    salteados: 0,
    actual: null,
    detalle: null,
    ...datos,
    actualizado: ahora,
  };
  await escribirAtomico(ruta, `${JSON.stringify(completo, null, 2)}\n`);
}

/** The criteria for choosing a moment: the section of the `sacar-clips` skill, read at run time. */
export function seccionDeCriterios(texto: string): string {
  const desde = texto.indexOf("### Qué se aprueba");
  const hasta = texto.indexOf("### Y recién ahora");
  if (desde === -1 || hasta === -1 || hasta <= desde) {
    throw new Error(
      "No pude leer los criterios de elección en .claude/skills/sacar-clips/SKILL.md: " +
        "cambiaron los títulos de sección y el pedido quedaría sin criterio.",
    );
  }
  return texto.slice(desde, hasta).trim();
}

/** The rules of `brand/reglas.md` that apply to clips: the `[clips]` and `[todo]` lines, outside comments. */
export function reglasDeClips(texto: string): string[] {
  const sinComentarios = texto.replace(/<!--[\s\S]*?-->/g, "");
  return sinComentarios
    .split(/\r?\n/)
    .map((linea) => linea.trim())
    .filter((linea) => /^[-*]\s*\[(clips|todo)\]/i.test(linea))
    .map((linea) => linea.replace(/^[-*]\s*/, ""));
}

async function reglas(): Promise<string[]> {
  try {
    return reglasDeClips(await readFile(repoPath("brand", "reglas.md"), "utf8"));
  } catch (error) {
    if ((error as NodeJS.ErrnoException).code === "ENOENT") return [];
    throw error;
  }
}

/** Strips a ```json fence, which the model adds often enough to matter. */
export function pelarJson(texto: string): string {
  const limpio = texto.trim();
  const cerca = /^```(?:json)?\s*\n([\s\S]*?)\n```$/.exec(limpio);
  return (cerca?.[1] ?? limpio).trim();
}

async function elegirMomentos(slug: string, video: string, transcripcion: string, signal: AbortSignal): Promise<PlanClips> {
  const criterios = seccionDeCriterios(await readFile(repoPath(".claude", "skills", "sacar-clips", "SKILL.md"), "utf8"));
  const propias = await reglas();

  // The system prompt travels as a command-line argument and stays short.
  // Everything long -- criteria, rules and transcript -- goes through stdin.
  const resultado = await runClaude({
    systemPrompt:
      "Sos un editor de contenido. Elegís los momentos de un video largo que se sostienen solos. " +
      "Respondés únicamente con JSON, sin texto alrededor.",
    input: [
      "Elegí los momentos de esta transcripción que funcionan como clip suelto.",
      "",
      criterios,
      "",
      ...(propias.length > 0
        ? ["Reglas de la persona. Si una choca con los criterios de arriba, gana la regla:", ...propias.map((r) => `- ${r}`), ""]
        : []),
      "Respondé SOLO con un objeto JSON de esta forma, sin explicar nada:",
      '{"momentos":[{"inicio":124.0,"fin":168.5,"titulo":"...","razon":"...","arranca_en":"..."}]}',
      "",
      "- `inicio` y `fin` en segundos, tomados de los tiempos de la transcripción.",
      "- `titulo`: corto, en mayúsculas y minúsculas normales, sin comillas.",
      "- `razon`: por qué ese momento se sostiene solo.",
      "- `arranca_en`: la primera frase del clip, textual.",
      "- La cantidad sale de «Cuántos». Si no hay ninguno que aguante, devolvé una lista vacía.",
      "",
      "TRANSCRIPCIÓN:",
      transcripcion,
    ].join("\n"),
    timeoutMs: TIEMPO_ELEGIR,
    signal,
  });

  let crudo: unknown;
  try {
    crudo = JSON.parse(pelarJson(resultado.text));
  } catch (error) {
    throw new Error(`La elección no volvió en JSON (${(error as Error).message}): ${resultado.text.slice(0, 300)}`);
  }
  const lista = (crudo as { momentos?: unknown }).momentos;
  const momentos = Array.isArray(lista)
    ? lista.map((m: unknown) => (typeof m === "object" && m !== null ? { ...m, marca_agua: true } : m))
    : [];
  return PlanClipsSchema.parse({ video, slug, momentos });
}

export type ResultadoPipeline = { resumen: string; momentos: number; reanalizado: boolean };

type OpcionesPipeline = {
  slug: string;
  video?: string | undefined;
  signal: AbortSignal;
  reanalizar?: boolean | undefined;
  /** The one clip to render, 1-based as `montaje.numero`. Absent: every included clip. */
  numero?: number | undefined;
  /** The full video's link, typed when the run was launched. Goes into the plan's `opciones`. */
  videoYoutube?: string | undefined;
};

function mensajeDe(error: unknown): string {
  return error instanceof Error ? error.message : "Error desconocido.";
}

/**
 * Runs the whole thing. When a plan already exists it is NOT chosen again:
 * that would overwrite the titles a person corrected, and rendering is already
 * incremental. Choosing again is an explicit `reanalizar`, and even then the
 * video's `opciones` survive. With `numero`, only that clip is rendered.
 */
export async function correrPipeline(opciones: OpcionesPipeline): Promise<ResultadoPipeline> {
  const desde = Math.floor(Date.now() / 1000) * 1000;
  try {
    return await correrPasos(opciones);
  } catch (error) {
    try {
      await cerrarProgresoConFallo(opciones.slug, desde, mensajeDe(error));
    } catch (cierre) {
      throw new Error(`${mensajeDe(error)} (además, no se pudo cerrar progreso.json: ${mensajeDe(cierre)})`, { cause: error });
    }
    throw error;
  }
}

/** Marks as failed the progress this run left open, so the button does not stay locked. */
async function cerrarProgresoConFallo(slug: string, desde: number, mensaje: string): Promise<void> {
  const abierto = await leerProgreso(slug);
  if (!abierto || abierto.estado !== "corriendo") return;
  if (!(Date.parse(abierto.actualizado) >= desde)) return;
  await escribirProgreso(slug, {
    paso: abierto.paso,
    iniciado: abierto.iniciado,
    unidad: abierto.unidad,
    total: abierto.total ?? null,
    hechos: abierto.hechos,
    salteados: abierto.salteados,
    actual: abierto.actual,
    estado: "fallo",
    detalle: mensaje.slice(0, 2000),
  });
}

async function leerPlanOFallar(slug: string): Promise<{ plan: PlanClips; visto: string } | null> {
  try {
    return await leerPlan(slug);
  } catch (error) {
    throw new Error(`El plan de ${slug} no se puede leer: ${porQueNoParsea(error)}`, { cause: error });
  }
}

async function correrPasos(opciones: OpcionesPipeline): Promise<ResultadoPipeline> {
  const { slug, signal } = opciones;
  const carpeta = rutaSlug(slug);
  const plan = rutaPlan(slug);
  if (!carpeta || !plan) throw new Error(`Nombre de video inválido: ${slug}`);
  await mkdir(carpeta, { recursive: true });

  const existente = await leerPlanOFallar(slug);
  const hayPlan = existente !== null && !opciones.reanalizar;
  const numero = opciones.numero;
  if (numero !== undefined && !hayPlan) {
    throw new Error(`Para rehacer el clip ${numero} hace falta el plan del video, y ${slug} no tiene uno.`);
  }

  const video = hayPlan && existente ? existente.plan.video : (opciones.video ?? "");
  if (!video) throw new Error("Hace falta decir qué video, porque este nombre no tiene plan todavía.");

  const link = opciones.videoYoutube?.trim() || null;
  const hechos: string[] = [];

  if (!hayPlan) {
    // ---------------------------------------------------------- 1. transcribir
    const { idioma } = leerConfig();
    const duracion = await duracionDe(video);
    await escribirProgreso(slug, { paso: "transcribir", unidad: "segundos", total: duracion, actual: "leyendo lo que se dijo" });

    let ultimo = 0;
    const transcripcion = await correrPython(
      [toolPath("transcribir", "transcribir.py"), video, "--idioma", idioma, "--palabras", "--json", path.join(carpeta, "palabras.json")],
      {
        timeoutMs: TIEMPO_TRANSCRIBIR,
        signal,
        // Every line is `[12.4s -> 16.1s] what was said`: the second number is how far it got.
        onLinea: (linea) => {
          const marca = /->\s*([\d.]+)s\]/.exec(linea);
          if (!marca?.[1]) return;
          const fin = Number.parseFloat(marca[1]);
          if (!Number.isFinite(fin) || fin <= ultimo) return;
          ultimo = fin;
          escribirProgreso(slug, {
            paso: "transcribir",
            unidad: "segundos",
            total: duracion,
            hechos: Math.round(fin),
            actual: "leyendo lo que se dijo",
          }).catch((error: unknown) => console.warn(`[clips] progreso de ${slug}: ${mensajeDe(error)}`));
        },
      },
    );
    await mkdir(workspacePath("transcripts"), { recursive: true });
    await escribirAtomico(workspacePath("transcripts", `${slug}.txt`), transcripcion.stdout);
    hechos.push("transcrito");

    // --------------------------------------------------------------- 2. elegir
    await escribirProgreso(slug, { paso: "elegir", unidad: "clips", total: null, actual: "eligiendo los momentos que se sostienen solos" });
    const elegido = await elegirMomentos(slug, video, transcripcion.stdout, signal);
    if (elegido.momentos.length === 0) {
      await escribirProgreso(slug, {
        paso: "elegir",
        estado: "termino",
        unidad: "clips",
        total: 0,
        detalle: "Ningún momento de este video se sostiene solo.",
      });
      return { resumen: "No salió ningún momento que se sostenga solo.", momentos: 0, reanalizado: true };
    }
    // The video's values, written out as the skill asks, so the plan says what it was made with.
    const base: Opciones = { velocidad: VELOCIDAD_POR_DEFECTO, cta_segundos: CTA_SEGUNDOS, placa_segundos: PLACA_SEGUNDOS };
    const previas: Opciones = { ...base, ...existente?.plan.opciones };
    const conLink = link !== null ? { ...previas, video_youtube: link } : previas;
    const nuevo = PlanClipsSchema.parse({ ...elegido, opciones: conLink });
    await escribirAtomico(plan, `${JSON.stringify(nuevo, null, 2)}\n`);
    hechos.push(`${nuevo.momentos.length} momentos elegidos`);
  } else if (link !== null) {
    await fijarVideoYoutube(slug, link);
  }

  // ---------------------------------------------------------------- 3. preparar
  hechos.push(...(await prepararMiniatura(slug, carpeta, numero, signal)));

  // ------------------------------------------------------------------ 4. afinar
  // afinar.py is incremental: it only transcribes the stretches palabras_medium.json does not cover.
  await escribirProgreso(slug, { paso: "afinar", unidad: "clips", total: null, actual: "transcribiendo fino los tramos elegidos" });
  await correrPython([toolPath("clips", "afinar.py"), "--plan", plan], { timeoutMs: TIEMPO_AFINAR, signal });
  hechos.push("transcripción fina");

  // ------------------------------------------------------------------ 5. montar
  // `--palabras` explicit: afinar.py writes palabras_medium.json and montar.py
  // reads palabras.json by default, which exists and is the rough one.
  const huellaAntes = numero !== undefined ? await huellaDelClip(slug, numero) : null;
  await correrPython(
    [
      toolPath("clips", "montar.py"),
      "--plan",
      plan,
      "--palabras",
      path.join(carpeta, "palabras_medium.json"),
      "--salida",
      carpeta,
      ...(numero !== undefined ? ["--momento", String(numero)] : []),
    ],
    { timeoutMs: TIEMPO_MONTAR, signal },
  );
  if (numero === undefined) {
    hechos.push("clips generados");
  } else {
    const huellaDespues = await huellaDelClip(slug, numero);
    hechos.push(huellaDespues !== null && huellaDespues === huellaAntes ? `clip ${numero} sin cambios` : `clip ${numero} rehecho`);
  }

  const final = await leerPlanOFallar(slug);
  return { resumen: hechos.join(", "), momentos: final?.plan.momentos.length ?? 0, reanalizado: !hayPlan };
}

async function huellaDelClip(slug: string, numero: number): Promise<string | null> {
  const montaje = await leerMontaje(slug);
  return montaje?.clips.find((c) => c.numero === numero)?.huella ?? null;
}

/** Writes the link typed at launch into a plan that already exists, under the same lock as the editor. */
async function fijarVideoYoutube(slug: string, link: string): Promise<void> {
  const leido = await leerPlanOFallar(slug);
  if (!leido) throw new Error(`${slug} no tiene plan: no hay dónde guardar el link del video.`);
  if (videoYoutubeDe(leido.plan.opciones) === link) return;
  const resultado = await escribirPlan(slug, aplicarAjustes(leido.plan, [], { video_youtube: link }), leido.visto);
  if (resultado !== "ok") {
    throw new Error(`No se pudo guardar el link del video en el plan de ${slug}: el archivo cambió mientras se escribía. Volvé a correr.`);
  }
}

/** Whether the folder lacks the thumbnail of this link's video: the same test montar.py makes. */
async function faltaMiniatura(carpeta: string, link: string): Promise<boolean> {
  if (!existsSync(path.join(carpeta, "miniatura.jpg"))) return true;
  let datos: unknown;
  try {
    datos = JSON.parse(await readFile(path.join(carpeta, "miniatura.json"), "utf8"));
  } catch (error) {
    if ((error as NodeJS.ErrnoException).code === "ENOENT" || error instanceof SyntaxError) return true;
    throw error;
  }
  const id = typeof datos === "object" && datos !== null ? (datos as { id?: unknown }).id : undefined;
  return id !== idDeYoutube(link);
}

/**
 * The full video's thumbnail, before anything renders, when a clip of this run
 * ends with it (`miniatura: true`). montar.py refuses to start without it.
 * Fetching it needs `yt-dlp` (the `full` extra of pyproject.toml).
 */
async function prepararMiniatura(slug: string, carpeta: string, numero: number | undefined, signal: AbortSignal): Promise<string[]> {
  const leido = await leerPlanOFallar(slug);
  if (!leido) throw new Error(`${slug} no tiene plan: no hay clips que montar.`);
  const { plan } = leido;
  if (numero !== undefined && numero > plan.momentos.length) {
    throw new Error(`El plan de ${slug} tiene ${plan.momentos.length} momentos: no hay un clip ${numero}.`);
  }
  const deLaCorrida = plan.momentos.filter((m, i) => m.incluido !== false && (numero === undefined || i + 1 === numero));
  if (!deLaCorrida.some((m) => m.miniatura === true)) return [];
  const link = videoYoutubeDe(plan.opciones);
  // Without a link montar.py says what is missing, with its own words.
  if (link === null || !(await faltaMiniatura(carpeta, link))) return [];

  await escribirProgreso(slug, { paso: "preparar", unidad: "clips", actual: "bajando la miniatura del video completo" });
  try {
    await correrPython([toolPath("clips", "miniatura.py"), link, carpeta], { timeoutMs: TIEMPO_MINIATURA, signal });
  } catch (error) {
    throw new Error(`No se pudo bajar la miniatura del video completo (${link}): ${porQueNoParsea(error)}`, { cause: error });
  }
  return ["miniatura bajada"];
}
