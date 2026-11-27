import { appendFile, mkdir, readFile } from "node:fs/promises";
import path from "node:path";
import { statePath } from "./paths";

/**
 * Every run leaves a line: what was asked, where it ran, how it ended.
 *
 * The panel executes with real tools, so the log is not bookkeeping — it is
 * the record that makes that acceptable. Append-only JSON Lines, one object per
 * line, so a partial write costs one entry instead of the file.
 *
 * It lives in `workspace/.panel/`, which git ignores: this is what one machine
 * did, not what the studio is.
 */

/** Who asked for the run. Today only the panel's own screens. */
export type OrigenCorrida = "panel";

export type Corrida = {
  ts: string;
  jobId: string;
  origen: OrigenCorrida;
  capacidad: string | null;
  /** Absolute working directory, which decides what the run could see. */
  cwd: string;
  prompt: string;
  /**
   * How the ENGINE ended, which is not the same as whether the work got done.
   * A run where the capability explained that it could not proceed still ends
   * "ok": the subprocess did its job. Judging task success from outside would
   * mean guessing, and a log that guesses is worse than one with a known limit.
   */
  resultado: "ok" | "error";
  durationMs?: number;
  detalle?: string;
};

const FILE = "bitacora.jsonl";
/** Enough to reconstruct intent without turning the log into a transcript. */
const PROMPT_CAP = 2000;

export async function anotarCorrida(entry: Omit<Corrida, "ts">): Promise<void> {
  const target = statePath(FILE);
  const record: Corrida = {
    ts: new Date().toISOString(),
    ...entry,
    prompt:
      entry.prompt.length > PROMPT_CAP
        ? `${entry.prompt.slice(0, PROMPT_CAP)}…[recortado]`
        : entry.prompt,
  };

  try {
    await mkdir(path.dirname(target), { recursive: true });
    await appendFile(target, `${JSON.stringify(record)}\n`, "utf8");
  } catch (error) {
    // A run must not fail because its log line could not be written; the run
    // already happened. The loss is said in the server log.
    console.warn(`[bitácora] no se pudo anotar la corrida ${entry.jobId}: ${(error as Error).message}`);
  }
}

/** The most recent runs, newest first. */
export async function leerBitacora(limit = 50): Promise<Corrida[]> {
  let raw: string;
  try {
    raw = await readFile(statePath(FILE), "utf8");
  } catch (error) {
    if ((error as NodeJS.ErrnoException).code === "ENOENT") return [];
    throw error;
  }

  const entries: Corrida[] = [];
  for (const line of raw.split("\n")) {
    if (line.trim() === "") continue;
    try {
      entries.push(JSON.parse(line) as Corrida);
    } catch (error) {
      // A truncated last line is expected on an append-only file: skipped.
      if (!(error instanceof SyntaxError)) throw error;
    }
  }

  return entries.reverse().slice(0, limit);
}
