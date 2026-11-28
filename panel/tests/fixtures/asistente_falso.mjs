#!/usr/bin/env node
/**
 * A fake of the `claude` and `codex` CLIs for the provider tests. It never
 * calls a model or reaches the network.
 *
 * With `exec` as its first argument it answers like `codex exec`: the final
 * message to the file named by `--output-last-message` and to stdout.
 * Otherwise it answers like `claude -p --output-format json`: one envelope on
 * stdout. What it answers is chosen by environment variables:
 *
 *   FALSO_RESPUESTA   the model's text. By default, an empty plan.
 *   FALSO_SALIDA      the exit code. By default, 0.
 *   FALSO_STDERR      a line written to stderr.
 *   FALSO_VACIO       "1": no answer at all (no file, nothing on stdout).
 *   FALSO_REGISTRO    a file where it writes what it received: argv, stdin,
 *                     working directory and which metered keys it could see.
 */

import { writeFileSync } from "node:fs";

const args = process.argv.slice(2);
let entrada = "";
process.stdin.setEncoding("utf8");
for await (const trozo of process.stdin) entrada += trozo;

if (process.env.FALSO_REGISTRO) {
  writeFileSync(
    process.env.FALSO_REGISTRO,
    JSON.stringify({
      args,
      entrada,
      cwd: process.cwd(),
      claves: ["ANTHROPIC_API_KEY", "CODEX_API_KEY", "OPENAI_API_KEY"].filter((nombre) => process.env[nombre] !== undefined),
    }),
  );
}

const respuesta = process.env.FALSO_RESPUESTA ?? '{"momentos":[],"nota":""}';
const salida = Number(process.env.FALSO_SALIDA ?? "0");
const vacio = process.env.FALSO_VACIO === "1";
if (process.env.FALSO_STDERR) process.stderr.write(`${process.env.FALSO_STDERR}\n`);

if (args[0] === "exec") {
  const indice = args.indexOf("--output-last-message");
  if (!vacio && salida === 0 && indice >= 0) writeFileSync(args[indice + 1], respuesta);
  if (!vacio) process.stdout.write(`${respuesta}\n`);
} else if (!vacio) {
  process.stdout.write(
    JSON.stringify({ type: "result", subtype: "success", is_error: false, result: respuesta, duration_ms: 12, total_cost_usd: 0.01 }),
  );
}
process.exitCode = salida;
