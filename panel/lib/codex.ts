import "server-only";

import { mkdtemp, readFile, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import path from "node:path";

import {
  AsistenteError,
  DEFAULT_TIMEOUT_MS,
  comandoDe,
  recoger,
  ultimaLinea,
  type AsistenteRunOptions,
  type AsistenteRunResult,
} from "./cli";

/**
 * Runs the person's own Codex CLI (`codex exec`, its non-interactive mode)
 * against their saved login, as close as Codex allows to the sealed call of
 * `claude.ts`: text in, text out, nothing read, written or run. It is the
 * `codex` provider of `asistente.ts`, chosen with `"assistant": "codex"` in
 * config.json.
 *
 * What seals it, per the Codex CLI reference:
 *
 *   1. CODEX_API_KEY and OPENAI_API_KEY are removed from the environment, so
 *      the run uses the saved login (the person's plan) and not a metered key
 *      set for something else.
 *   2. No tools: `-c features.shell_tool=false` turns off command execution,
 *      `-c web_search=disabled` removes web search, and `--sandbox read-only`
 *      with `-c approval_policy=never` is the floor if a tool were still there:
 *      nothing can write, and nothing waits for an approval nobody will give.
 *   3. `--ignore-user-config` skips `$CODEX_HOME/config.toml`, so none of the
 *      person's MCP servers or profiles load (the login still does). The
 *      working directory is a fresh temporary folder (`-C`, with
 *      `--skip-git-repo-check` because it is not a repository), so no
 *      AGENTS.md of this repository is read and no project config applies.
 *   4. `--ephemeral` and `-c history.persistence=none` leave no session or
 *      transcript behind.
 *
 * What it cannot seal: a global `~/.codex/AGENTS.md`, if the person has one, is
 * still read; Codex has no flag to skip it without moving the login too.
 *
 * `codex exec` has no system-prompt flag, so the short role goes first on
 * stdin, followed by the content, and the prompt argument is `-` (read stdin).
 * Nothing long or with accents travels on the command line, which matters on
 * Windows, where an npm install of Codex is a `.cmd` run through cmd.exe.
 * `-c` values are plain words because Codex parses them as TOML and falls back
 * to the literal string, so no quotes need to survive cmd.exe either.
 *
 * The answer is the last agent message, which `-o` writes to a file (and which
 * also goes to stdout); progress goes to stderr.
 */

/** The sealed call's arguments. Pure, so the tests can pin them. */
export function argumentosCodex(
  options: Pick<AsistenteRunOptions, "model">,
  rutas: { cwd: string; respuesta: string },
): string[] {
  const args = [
    "exec",
    "--sandbox",
    "read-only",
    "--skip-git-repo-check",
    "--ephemeral",
    "--ignore-user-config",
    "--color",
    "never",
    "-c",
    "features.shell_tool=false",
    "-c",
    "web_search=disabled",
    "-c",
    "approval_policy=never",
    "-c",
    "history.persistence=none",
    "-C",
    rutas.cwd,
    "--output-last-message",
    rutas.respuesta,
  ];
  if (options.model) args.push("--model", options.model);
  args.push("-");
  return args;
}

/** The environment of the call: the parent's, without the metered keys. */
export function entornoCodex(env: NodeJS.ProcessEnv): NodeJS.ProcessEnv {
  const copia: NodeJS.ProcessEnv = { ...env };
  delete copia["CODEX_API_KEY"];
  delete copia["OPENAI_API_KEY"];
  return copia;
}

/** What goes on stdin: the role and rules first, then the content. */
export function entradaCodex(systemPrompt: string, input: string): string {
  return `${systemPrompt.trim()}\n\n${input}`;
}

/** The `codex` program: `STUDIO_CODEX_BIN` if set, else `codex` from the PATH. */
export function comandoCodex(): string {
  return comandoDe("STUDIO_CODEX_BIN", "codex");
}

/** The answer: the file `-o` wrote, else the final message on stdout. Empty is a failure, not an answer. */
export function respuestaCodex(archivo: string | null, stdout: string, stderr: string): string {
  const texto = (archivo ?? "").trim() || stdout.trim();
  if (!texto) {
    const ultima = ultimaLinea(stderr);
    throw new AsistenteError(`Codex terminó sin respuesta${ultima ? `: ${ultima}` : "."}`, {
      code: "empty_response",
      stderr: stderr.slice(0, 800),
    });
  }
  return texto;
}

async function leerSiExiste(ruta: string): Promise<string | null> {
  try {
    return await readFile(ruta, "utf8");
  } catch (error) {
    if ((error as NodeJS.ErrnoException).code === "ENOENT") return null;
    throw error;
  }
}

export async function runCodex(options: AsistenteRunOptions): Promise<AsistenteRunResult> {
  const timeoutMs = options.timeoutMs ?? DEFAULT_TIMEOUT_MS;
  const cwd = await mkdtemp(path.join(tmpdir(), "studio-codex-"));
  const respuesta = path.join(cwd, "respuesta.txt");
  const inicio = Date.now();

  try {
    const { stdout, stderr } = await recoger(comandoCodex(), argumentosCodex(options, { cwd, respuesta }), {
      cwd,
      env: entornoCodex(process.env),
      input: entradaCodex(options.systemPrompt, options.input),
      timeoutMs,
      signal: options.signal,
      siFalta:
        "No encontré el comando `codex`. config.json dice \"assistant\": \"codex\", y el panel usa Codex en la " +
        "terminal para elegir los momentos: instalalo y entrá con tu cuenta, o pedí los clips en el chat.",
    });
    return { text: respuestaCodex(await leerSiExiste(respuesta), stdout, stderr), durationMs: Date.now() - inicio, costUsd: null };
  } finally {
    await rm(cwd, { recursive: true, force: true }).catch((error: unknown) => {
      // A leftover temporary folder is not worth failing a run over; it is said.
      console.warn(`[codex] no se pudo borrar ${cwd}: ${(error as Error).message}`);
    });
  }
}
