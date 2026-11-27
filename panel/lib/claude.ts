import "server-only";

import { mkdtemp, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import path from "node:path";

import { lanzar, terminar } from "./procesos";

/**
 * Runs the person's own Claude Code CLI as a subprocess against their
 * logged-in subscription, sealed so that it can only turn text into text. The
 * clips pipeline uses it for the one step that needs judgement: choosing the
 * moments of a transcript.
 *
 * Four details make it sealed, and they are a set:
 *
 *   1. ANTHROPIC_API_KEY is removed from the environment, which forces the
 *      subscription rather than a metered key set for something else.
 *   2. `--tools ""` removes every built-in tool. The subprocess reads nothing,
 *      writes nothing and runs nothing.
 *   3. The working directory is a fresh temporary folder, so no CLAUDE.md of
 *      this repository is picked up.
 *   4. `--restricted` ignores the user, project and local settings files, and
 *      `--strict-mcp-config` with no configuration loads no MCP server.
 *
 * Long context goes in `input`, on stdin, never in `systemPrompt`: the system
 * prompt travels as a command-line argument, and Windows caps its length.
 */

export type ClaudeRunOptions = {
  /** Short role and rules. Keep it well under a few hundred characters. */
  systemPrompt: string;
  /** The actual content. Arrives on stdin, so it can be as long as needed. */
  input: string;
  /** Model alias. Defaults to the CLI's. */
  model?: string;
  /** Hard ceiling on a single run. The process is ended when it elapses. */
  timeoutMs?: number;
  signal?: AbortSignal;
};

export type ClaudeRunResult = {
  text: string;
  durationMs: number;
  /** List-price estimate reported by the CLI. Informational on a subscription. */
  costUsd: number | null;
};

export class ClaudeError extends Error {
  constructor(
    message: string,
    readonly detail: { code: string; stderr?: string | undefined; exitCode?: number | null },
  ) {
    super(message);
    this.name = "ClaudeError";
  }
}

const DEFAULT_TIMEOUT_MS = 180_000;

/** Shape of `--output-format json`. Only the fields relied on are declared. */
type CliEnvelope = {
  result?: unknown;
  is_error?: unknown;
  subtype?: unknown;
  duration_ms?: unknown;
  total_cost_usd?: unknown;
};

export async function runClaude(options: ClaudeRunOptions): Promise<ClaudeRunResult> {
  const timeoutMs = options.timeoutMs ?? DEFAULT_TIMEOUT_MS;
  const cwd = await mkdtemp(path.join(tmpdir(), "studio-claude-"));

  try {
    const args = [
      "-p",
      "--system-prompt",
      options.systemPrompt,
      "--tools",
      "",
      "--restricted",
      "--strict-mcp-config",
      "--no-session-persistence",
      "--output-format",
      "json",
    ];
    if (options.model) args.push("--model", options.model);

    const env: NodeJS.ProcessEnv = { ...process.env };
    delete env["ANTHROPIC_API_KEY"];

    const raw = await recoger("claude", args, {
      cwd,
      env,
      input: options.input,
      timeoutMs,
      signal: options.signal,
    });

    let envelope: CliEnvelope;
    try {
      envelope = JSON.parse(raw) as CliEnvelope;
    } catch (error) {
      throw new ClaudeError("La respuesta del CLI no vino en JSON.", {
        code: "bad_json",
        stderr: `${(error as Error).message}: ${raw.slice(0, 800)}`,
      });
    }

    if (envelope.is_error === true || envelope.subtype !== "success") {
      throw new ClaudeError("La corrida terminó con error.", {
        code: typeof envelope.subtype === "string" ? envelope.subtype : "unknown",
        stderr: typeof envelope.result === "string" ? envelope.result : undefined,
      });
    }

    return {
      text: typeof envelope.result === "string" ? envelope.result : "",
      durationMs: typeof envelope.duration_ms === "number" ? envelope.duration_ms : 0,
      costUsd: typeof envelope.total_cost_usd === "number" ? envelope.total_cost_usd : null,
    };
  } finally {
    await rm(cwd, { recursive: true, force: true }).catch((error: unknown) => {
      // A leftover temporary folder is not worth failing a run over; it is said.
      console.warn(`[claude] no se pudo borrar ${cwd}: ${(error as Error).message}`);
    });
  }
}

function recoger(
  command: string,
  args: string[],
  options: {
    cwd: string;
    env: NodeJS.ProcessEnv;
    input: string;
    timeoutMs: number;
    signal?: AbortSignal | undefined;
  },
): Promise<string> {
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
          new ClaudeError(`La corrida pasó el límite de ${Math.round(options.timeoutMs / 1000)} s.`, {
            code: "timeout",
            stderr: stderr.slice(0, 800),
          }),
        ),
      );
    }, options.timeoutMs);

    const onAbort = () => {
      terminar(child);
      finish(() => reject(new ClaudeError("La corrida fue cancelada.", { code: "aborted" })));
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
          new ClaudeError(
            error.code === "ENOENT"
              ? "No encontré el comando `claude`. ¿Está instalado Claude Code?"
              : `No pude ejecutar el CLI: ${error.message}`,
            { code: error.code ?? "spawn_failed" },
          ),
        ),
      );
    });

    child.on("close", (exitCode) => {
      finish(() => {
        if (exitCode === 0) {
          resolve(stdout);
          return;
        }
        reject(
          new ClaudeError(`El CLI terminó con código ${exitCode}.`, {
            code: "non_zero_exit",
            exitCode,
            stderr: stderr.slice(0, 800),
          }),
        );
      });
    });

    child.stdin?.write(options.input);
    child.stdin?.end();
  });
}
