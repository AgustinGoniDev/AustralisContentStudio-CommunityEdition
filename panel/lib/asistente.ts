import "server-only";

import { runClaude } from "./claude";
import { type AsistenteRunOptions, type AsistenteRunResult } from "./cli";
import { runCodex } from "./codex";
import { leerConfig, type Asistente } from "./config";

/**
 * The one question the panel asks a model -- which moments of a transcript
 * stand alone -- goes to the assistant the person uses: `"assistant"` in
 * config.json, `claude` by default and `codex` after `tools/setup/codex.py`.
 * Both providers take the same options and return the same result, and both
 * fail with an `AsistenteError`: the caller does not know which one ran.
 */

export type { AsistenteRunOptions, AsistenteRunResult } from "./cli";
export { AsistenteError } from "./cli";

const PROVEEDORES: Record<Asistente, (options: AsistenteRunOptions) => Promise<AsistenteRunResult>> = {
  claude: runClaude,
  codex: runCodex,
};

export async function runAsistente(
  options: AsistenteRunOptions & { asistente?: Asistente },
): Promise<AsistenteRunResult & { asistente: Asistente }> {
  const asistente = options.asistente ?? leerConfig().asistente;
  const resultado = await PROVEEDORES[asistente](options);
  return { ...resultado, asistente };
}
