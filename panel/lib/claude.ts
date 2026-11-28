import "server-only";

import { mkdtemp, rm } from "node:fs/promises";
import { homedir, tmpdir } from "node:os";
import path from "node:path";

import {
  AsistenteError,
  DEFAULT_TIMEOUT_MS,
  comandoDe,
  recoger,
  type AsistenteRunOptions,
  type AsistenteRunResult,
} from "./cli";
import { ES_WINDOWS } from "./procesos";

/**
 * Runs the person's own Claude Code CLI as a subprocess against their
 * logged-in subscription, sealed so that it can only turn text into text. The
 * clips pipeline uses it for the one step that needs judgement: choosing the
 * moments of a transcript. It is the `claude` provider of `asistente.ts`.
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

export type ClaudeRunOptions = AsistenteRunOptions;
export type ClaudeRunResult = AsistenteRunResult;

/** Shape of `--output-format json`. Only the fields relied on are declared. */
type CliEnvelope = {
  result?: unknown;
  is_error?: unknown;
  subtype?: unknown;
  duration_ms?: unknown;
  total_cost_usd?: unknown;
};

/** The sealed call's arguments. Pure, so the tests can pin them. */
export function argumentosClaude(options: Pick<AsistenteRunOptions, "systemPrompt" | "model">): string[] {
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
  return args;
}

/** The environment of the call: the parent's, without the metered key. */
export function entornoClaude(env: NodeJS.ProcessEnv): NodeJS.ProcessEnv {
  const copia: NodeJS.ProcessEnv = { ...env };
  delete copia["ANTHROPIC_API_KEY"];
  return copia;
}

/**
 * The `claude` program: `STUDIO_CLAUDE_BIN` if set, else the official
 * installer's location when it exists (it is not always on the PATH the panel
 * inherits), else `claude` from the PATH.
 */
export function comandoClaude(): string {
  return comandoDe("STUDIO_CLAUDE_BIN", "claude", [path.join(homedir(), ".local", "bin", ES_WINDOWS ? "claude.exe" : "claude")]);
}

/** The answer out of the CLI's JSON envelope, or the reason it is not there. */
export function respuestaClaude(raw: string): ClaudeRunResult {
  let envelope: CliEnvelope;
  try {
    envelope = JSON.parse(raw) as CliEnvelope;
  } catch (error) {
    throw new AsistenteError("La respuesta del CLI no vino en JSON.", {
      code: "bad_json",
      stderr: `${(error as Error).message}: ${raw.slice(0, 800)}`,
    });
  }

  if (envelope.is_error === true || envelope.subtype !== "success") {
    throw new AsistenteError("La corrida terminó con error.", {
      code: typeof envelope.subtype === "string" ? envelope.subtype : "unknown",
      stderr: typeof envelope.result === "string" ? envelope.result : undefined,
    });
  }

  return {
    text: typeof envelope.result === "string" ? envelope.result : "",
    durationMs: typeof envelope.duration_ms === "number" ? envelope.duration_ms : 0,
    costUsd: typeof envelope.total_cost_usd === "number" ? envelope.total_cost_usd : null,
  };
}

export async function runClaude(options: ClaudeRunOptions): Promise<ClaudeRunResult> {
  const timeoutMs = options.timeoutMs ?? DEFAULT_TIMEOUT_MS;
  const cwd = await mkdtemp(path.join(tmpdir(), "studio-claude-"));

  try {
    const { stdout } = await recoger(comandoClaude(), argumentosClaude(options), {
      cwd,
      env: entornoClaude(process.env),
      input: options.input,
      timeoutMs,
      signal: options.signal,
      siFalta: "No encontré el comando `claude`. ¿Está instalado Claude Code en la terminal?",
    });
    return respuestaClaude(stdout);
  } finally {
    await rm(cwd, { recursive: true, force: true }).catch((error: unknown) => {
      // A leftover temporary folder is not worth failing a run over; it is said.
      console.warn(`[claude] no se pudo borrar ${cwd}: ${(error as Error).message}`);
    });
  }
}
