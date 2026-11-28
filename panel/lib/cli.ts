import "server-only";

import { existsSync } from "node:fs";

import { buscarEnPath, lanzar, terminar } from "./procesos";

/**
 * What the two assistant CLIs share when the panel runs one: the error type,
 * finding the program, and running it with the input on stdin, a hard time
 * limit and cancellation. `claude.ts` and `codex.ts` build the arguments and
 * read the answer; `asistente.ts` picks one from config.json.
 */

export type AsistenteRunOptions = {
  /** Short role and rules. Keep it well under a few hundred characters. */
  systemPrompt: string;
  /** The actual content. Arrives on stdin, so it can be as long as needed. */
  input: string;
  /** Model name or alias. Defaults to the CLI's. */
  model?: string;
  /** Hard ceiling on a single run. The process is ended when it elapses. */
  timeoutMs?: number;
  signal?: AbortSignal;
};

export type AsistenteRunResult = {
  text: string;
  durationMs: number;
  /** List-price estimate when the CLI reports one. Informational on a subscription. */
  costUsd: number | null;
};

export class AsistenteError extends Error {
  constructor(
    message: string,
    readonly detail: { code: string; stderr?: string | undefined; exitCode?: number | null },
  ) {
    super(message);
    this.name = "AsistenteError";
  }
}

export const DEFAULT_TIMEOUT_MS = 180_000;

/**
 * The program to run: the variable that forces one (a full path, as the tests
 * use for a fake CLI), else `nombre` on the PATH, else the first of
 * `alternativas` (full paths where an installer leaves it) that exists, else
 * the bare name, so the failure says the program is missing.
 */
export function comandoDe(variable: string, nombre: string, alternativas: string[] = []): string {
  const forzado = process.env[variable]?.trim();
  if (forzado) return forzado;
  return buscarEnPath(nombre) ?? alternativas.find((ruta) => existsSync(ruta)) ?? nombre;
}

/** The last non-empty line of a stream, short, for an error message. */
export function ultimaLinea(texto: string): string {
  const lineas = texto.split(/\r?\n/).map((l) => l.trim()).filter(Boolean);
  return (lineas.at(-1) ?? "").slice(0, 300);
}

export function recoger(
  command: string,
  args: string[],
  options: {
    cwd: string;
    env: NodeJS.ProcessEnv;
    input: string;
    timeoutMs: number;
    signal?: AbortSignal | undefined;
    /** What to tell the person when the program is not installed. */
    siFalta: string;
  },
): Promise<{ stdout: string; stderr: string }> {
  return new Promise((resolve, reject) => {
    const child = lanzar(command, args, { cwd: options.cwd, env: options.env, stdio: ["pipe", "pipe", "pipe"] });

    let stdout = "";
    let stderr = "";
    let settled = false;

    const finish = (fn: () => void) => {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      options.signal?.removeEventListener("abort", onAbort);
      fn();
    };

    const timer = setTimeout(() => {
      terminar(child);
      finish(() =>
        reject(
          new AsistenteError(`La corrida pasó el límite de ${Math.round(options.timeoutMs / 1000)} s.`, {
            code: "timeout",
            stderr: stderr.slice(0, 800),
          }),
        ),
      );
    }, options.timeoutMs);

    const onAbort = () => {
      terminar(child);
      finish(() => reject(new AsistenteError("La corrida fue cancelada.", { code: "aborted" })));
    };
    options.signal?.addEventListener("abort", onAbort, { once: true });

    child.stdout?.on("data", (chunk: Buffer) => {
      stdout += chunk.toString("utf8");
    });
    child.stderr?.on("data", (chunk: Buffer) => {
      stderr += chunk.toString("utf8");
    });

    child.on("error", (error: NodeJS.ErrnoException) => {
      finish(() =>
        reject(
          new AsistenteError(error.code === "ENOENT" ? options.siFalta : `No pude ejecutar el CLI: ${error.message}`, {
            code: error.code ?? "spawn_failed",
          }),
        ),
      );
    });

    child.on("close", (exitCode) => {
      finish(() => {
        if (exitCode === 0) {
          resolve({ stdout, stderr });
          return;
        }
        const ultima = ultimaLinea(stderr);
        reject(
          new AsistenteError(`El CLI terminó con código ${exitCode}${ultima ? `: ${ultima}` : "."}`, {
            code: "non_zero_exit",
            exitCode,
            stderr: stderr.slice(0, 800),
          }),
        );
      });
    });

    // A CLI that exits before reading its whole input closes the pipe: that is
    // its exit code's story, told in `close`, not a second failure.
    child.stdin?.on("error", (error: NodeJS.ErrnoException) => {
      if (error.code !== "EPIPE" && error.code !== "EOF") console.warn(`[asistente] stdin: ${error.message}`);
    });
    child.stdin?.write(options.input);
    child.stdin?.end();
  });
}
