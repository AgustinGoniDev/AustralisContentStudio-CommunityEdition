import assert from "node:assert/strict";
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { after, test } from "node:test";

import { carpetasLocales, conHerramientasLocales, ES_WINDOWS } from "../lib/procesos";

/** The studio's own tools in `.tools/` go first on the PATH the panel uses and passes on. */

const raiz = mkdtempSync(path.join(tmpdir(), "studio-procesos-test-"));
writeFileSync(path.join(raiz, ".studio-root"), "raíz de prueba\n");
process.env["STUDIO_ROOT"] = raiz;

after(() => {
  rmSync(raiz, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 });
});

/** An environment with only the given variables (and the NODE_ENV the types require). */
function entorno(valores: Record<string, string>): NodeJS.ProcessEnv {
  return { NODE_ENV: "test", ...valores };
}

test("sin .tools/ el entorno queda igual", () => {
  const env = entorno({ PATH: "/usr/bin" });
  assert.deepEqual(carpetasLocales(), []);
  assert.equal(conHerramientasLocales(env), env);
});

test("con .tools/ sus carpetas van primero, una sola vez, con el nombre de variable que ya había", () => {
  const bin = path.join(raiz, ".tools", "bin");
  const node = ES_WINDOWS ? path.join(raiz, ".tools", "node") : path.join(raiz, ".tools", "node", "bin");
  mkdirSync(bin, { recursive: true });
  mkdirSync(node, { recursive: true });
  assert.deepEqual(carpetasLocales(), [bin, node]);

  const conPath = conHerramientasLocales(entorno({ Path: ["/a", "/b"].join(path.delimiter), OTRA: "x" }));
  assert.equal(conPath["PATH"], undefined);
  assert.equal(conPath["Path"], [bin, node, "/a", "/b"].join(path.delimiter));
  assert.equal(conPath["OTRA"], "x");

  const repetido = conHerramientasLocales(entorno({ PATH: [node, "/a"].join(path.delimiter) }));
  assert.equal(repetido["PATH"], [bin, node, "/a"].join(path.delimiter));
});
