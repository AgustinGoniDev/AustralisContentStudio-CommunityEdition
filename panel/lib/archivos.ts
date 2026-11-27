import { rename, rm, writeFile } from "node:fs/promises";

/**
 * Writing a file so that a reader never sees it half written: to a sibling,
 * then renamed over the target.
 *
 * One helper for every writer in the panel, because they all failed the same
 * way. On Windows a rename onto a file that another process holds open fails:
 * a sync client (OneDrive, Dropbox) opens a file the moment it changes, and
 * the editor polls the progress and the plan every two seconds. A run died on `EPERM: operation not permitted, rename
 * '...progreso.json.<pid>.tmp' -> '...progreso.json'` over a file that only
 * reports progress. The lock lasts milliseconds, so the rename is retried for a
 * couple of seconds before it is reported.
 */

/** What Windows answers while another process holds the target open. */
const BLOQUEADO = new Set(["EPERM", "EBUSY", "EACCES"]);

/** Ten tries, 100 ms apart and growing to 300: about two seconds in all. */
const INTENTOS = 10;
const ESPERA_MIN_MS = 100;
const ESPERA_MAX_MS = 300;

function esperar(ms: number): Promise<void> {
  return new Promise((resolver) => setTimeout(resolver, ms));
}

function codigoDe(error: unknown): string | undefined {
  return (error as NodeJS.ErrnoException | undefined)?.code;
}

/**
 * Staging names are unique per call, not only per process: two writes to the
 * same file from one process -- progress lines arrive faster than a retried
 * rename finishes -- would otherwise write the same sibling and rename it
 * from under each other.
 */
let secuencia = 0;

function nombreTemporal(destino: string): string {
  secuencia = (secuencia + 1) % 1_000_000;
  return `${destino}.${process.pid}.${secuencia}.tmp`;
}

/**
 * Deletes the staging file after a failure and rethrows the failure. A
 * cleanup that also fails is said in the same error, never swallowed.
 */
async function limpiarYFallar(temporal: string, error: unknown): Promise<never> {
  try {
    await rm(temporal, { force: true });
  } catch (limpieza) {
    const motivo = error instanceof Error ? error.message : String(error);
    const deLimpieza = limpieza instanceof Error ? limpieza.message : String(limpieza);
    throw new Error(`${motivo} (además, quedó el temporal ${temporal}: ${deLimpieza})`, { cause: error });
  }
  throw error;
}

/**
 * `rename`, retried while the target is locked. Any other error, or a lock
 * that outlasts the retries, deletes `desde` and is thrown as it came.
 */
export async function renombrarConReintento(desde: string, hacia: string): Promise<void> {
  for (let intento = 1; ; intento++) {
    try {
      await rename(desde, hacia);
      return;
    } catch (error) {
      const codigo = codigoDe(error);
      if (codigo === undefined || !BLOQUEADO.has(codigo) || intento >= INTENTOS) {
        return limpiarYFallar(desde, error);
      }
      await esperar(Math.min(ESPERA_MAX_MS, ESPERA_MIN_MS + (intento - 1) * 25));
    }
  }
}

/** Writes `contenido` to `destino` atomically. See the module comment. */
export async function escribirAtomico(destino: string, contenido: string): Promise<void> {
  const temporal = nombreTemporal(destino);
  try {
    await writeFile(temporal, contenido, "utf8");
  } catch (error) {
    return limpiarYFallar(temporal, error);
  }
  await renombrarConReintento(temporal, destino);
}
