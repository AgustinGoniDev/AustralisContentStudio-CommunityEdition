import { randomUUID } from "node:crypto";
import { mkdir, readFile, readdir } from "node:fs/promises";
import path from "node:path";
import { escribirAtomico } from "./archivos";
import { statePath } from "./paths";

/**
 * Long runs return a job id immediately and the client polls for the result.
 *
 * Jobs are written to disk rather than held in a module-level map, so a run
 * survives a server restart and a Next.js dev reload. The in-process map only
 * tracks the abort controllers of runs that are still executing — those
 * genuinely cannot outlive the process, and a job left `running` by a crash is
 * reconciled on read.
 */

export type JobStatus = "running" | "done" | "error";

export type Job = {
  id: string;
  kind: string;
  status: JobStatus;
  createdAt: string;
  updatedAt: string;
  /** Present when done. */
  output?: string;
  /** Present when errored. */
  error?: { message: string; code: string };
  /**
   * What the engine reported about the run itself, when it reports it.
   * `costUsd` is the Claude CLI's list-price estimate: informational on a
   * subscription.
   */
  costUsd?: number | null;
  sessionId?: string | null;
  durationMs?: number;
  meta?: Record<string, unknown>;
  /**
   * Which process instance owns this run. Stamped at creation and compared on
   * read; see `reconcile`. Absent on jobs written before this field existed,
   * which are treated the old way.
   */
  duenio?: { pid: number; iniciado: number };
};

/** What the engine reports back when a run finishes. */
export type JobResultado = {
  output: string;
  costUsd?: number | null;
  sessionId?: string | null;
  durationMs?: number;
};

const live = new Map<string, AbortController>();

function jobFile(id: string): string {
  return statePath("jobs", `${id}.json`);
}

/** Rejects ids that could escape the jobs directory. */
function assertSafeId(id: string): void {
  if (!/^[0-9a-f-]{36}$/i.test(id)) throw new Error("Job id inválido.");
}

async function write(job: Job): Promise<void> {
  const target = jobFile(job.id);
  await mkdir(path.dirname(target), { recursive: true });
  // Write to a sibling and rename: a reader never sees a half-written file.
  await escribirAtomico(target, JSON.stringify(job, null, 2));
}

/**
 * When this process started, in epoch milliseconds.
 *
 * Derived from `process.uptime()` rather than recorded in a module constant on
 * purpose: a module constant is re-initialised by a Next.js dev reload, which
 * is exactly the event this has to see through.
 */
function arranqueDeEsteProceso(): number {
  return Math.round(Date.now() - process.uptime() * 1000);
}

export async function createJob(kind: string, meta?: Record<string, unknown>): Promise<Job> {
  const now = new Date().toISOString();
  const job: Job = {
    id: randomUUID(),
    kind,
    status: "running",
    createdAt: now,
    updatedAt: now,
    ...(meta ? { meta } : {}),
    duenio: { pid: process.pid, iniciado: arranqueDeEsteProceso() },
  };
  await write(job);
  return job;
}

export async function completeJob(id: string, resultado: JobResultado): Promise<void> {
  // Raw, not reconciled: a run that is finishing right now would otherwise be
  // read back as the orphan error reconcile invents, and that error would be
  // written into the finished job -- a job that succeeded, saved with a failure
  // stuck to it.
  const job = await leerCrudo(id);
  if (!job) return;
  live.delete(id);
  await write({
    ...job,
    status: "done",
    output: resultado.output,
    costUsd: resultado.costUsd ?? null,
    sessionId: resultado.sessionId ?? null,
    ...(resultado.durationMs !== undefined ? { durationMs: resultado.durationMs } : {}),
    updatedAt: new Date().toISOString(),
  });
}

export async function failJob(id: string, message: string, code: string): Promise<void> {
  // Raw for the same reason as completeJob: the real reason a run failed must
  // not be overwritten by the guess reconcile makes about it.
  const job = await leerCrudo(id);
  if (!job) return;
  live.delete(id);
  await write({
    ...job,
    status: "error",
    error: { message, code },
    updatedAt: new Date().toISOString(),
  });
}

/** The job exactly as it is on disk. Never reconciled. */
async function leerCrudo(id: string): Promise<Job | null> {
  assertSafeId(id);
  try {
    return JSON.parse(await readFile(jobFile(id), "utf8")) as Job;
  } catch (error) {
    if ((error as NodeJS.ErrnoException).code === "ENOENT") return null;
    throw error;
  }
}

export async function readJob(id: string): Promise<Job | null> {
  const job = await leerCrudo(id);
  return job ? reconcile(job) : null;
}

export async function listJobs(limit = 50): Promise<Job[]> {
  let names: string[];
  try {
    names = await readdir(statePath("jobs"));
  } catch (error) {
    if ((error as NodeJS.ErrnoException).code === "ENOENT") return [];
    throw error;
  }

  const jobs: Job[] = [];
  for (const name of names) {
    if (!name.endsWith(".json")) continue;
    try {
      const raw = await readFile(statePath("jobs", name), "utf8");
      jobs.push(reconcile(JSON.parse(raw) as Job));
    } catch (error) {
      // A corrupt or half-written job file must not break the whole listing.
      // It is said in the server log and left out.
      console.warn(`[jobs] ${name} no se pudo leer: ${(error as Error).message}`);
    }
  }

  return jobs
    .sort((a, b) => b.createdAt.localeCompare(a.createdAt))
    .slice(0, limit);
}

export function trackLive(id: string, controller: AbortController): void {
  live.set(id, controller);
}

export function cancelJob(id: string): boolean {
  const controller = live.get(id);
  if (!controller) return false;
  controller.abort();
  live.delete(id);
  return true;
}

/**
 * A job marked `running` that no live process owns was orphaned by a restart.
 * Reporting it as running forever would leave the UI spinning.
 *
 * The `live` map alone is not the test, and that was a real bug: `next dev`
 * reloads a module on every edit, which empties the map while the subprocess it
 * was tracking keeps running. A ten-minute render was reported as interrupted
 * seconds after it started, and the panel then lied about the one thing it
 * exists to report.
 *
 * So the owner is compared instead: same pid AND same process start time. The
 * start time is what makes it correct on Windows, which recycles pids -- a new
 * process can legitimately get the pid of the one that died. `process.kill(pid,
 * 0)` was rejected for exactly that reason: it answers "some process has this
 * pid", which is not the question.
 *
 * The 5s tolerance absorbs the drift of deriving a start instant from
 * `process.uptime()`, which is measured, not stamped.
 */
const TOLERANCIA_ARRANQUE_MS = 5000;

function reconcile(job: Job): Job {
  if (job.status !== "running" || live.has(job.id)) return job;

  const duenio = job.duenio;
  if (
    duenio &&
    duenio.pid === process.pid &&
    Math.abs(duenio.iniciado - arranqueDeEsteProceso()) <= TOLERANCIA_ARRANQUE_MS
  ) {
    return job;
  }

  return {
    ...job,
    status: "error",
    error: {
      message: "La corrida se interrumpió porque el panel se reinició.",
      code: "orphaned",
    },
  };
}
