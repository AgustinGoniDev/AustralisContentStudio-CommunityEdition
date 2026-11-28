import assert from "node:assert/strict";
import { chmodSync, existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { after, afterEach, before, test } from "node:test";

import { runAsistente } from "../lib/asistente";
import { argumentosClaude, entornoClaude, respuestaClaude } from "../lib/claude";
import { AsistenteError } from "../lib/cli";
import { argumentosCodex, entornoCodex, entradaCodex, respuestaCodex, runCodex } from "../lib/codex";
import { asistenteDe, leerConfig } from "../lib/config";

/**
 * The two providers of the clip choice: the arguments of each sealed call,
 * pinned, and both run end to end against a fake CLI (a `.cmd` launcher on
 * Windows, as an npm install of Codex is, so the quoting through cmd.exe is
 * exercised too). No test calls a model.
 */

const FALSO = path.resolve(import.meta.dirname, "fixtures", "asistente_falso.mjs");
const ES_WINDOWS = process.platform === "win32";

let carpeta: string;
let lanzador: string;
let registro: string;
const VARIABLES = ["STUDIO_ROOT", "STUDIO_ASSISTANT", "STUDIO_CLAUDE_BIN", "STUDIO_CODEX_BIN", "FALSO_REGISTRO", "FALSO_RESPUESTA", "FALSO_SALIDA", "FALSO_STDERR", "FALSO_VACIO"];
const guardadas = new Map(VARIABLES.map((nombre) => [nombre, process.env[nombre]]));

function escribirConfig(datos: Record<string, unknown>): void {
  writeFileSync(path.join(carpeta, "config.json"), JSON.stringify(datos));
}

function registrado(): { args: string[]; entrada: string; cwd: string; claves: string[] } {
  return JSON.parse(readFileSync(registro, "utf8")) as { args: string[]; entrada: string; cwd: string; claves: string[] };
}

before(() => {
  carpeta = mkdtempSync(path.join(tmpdir(), "studio-asistente-test-"));
  writeFileSync(path.join(carpeta, ".studio-root"), "raíz de prueba\n");
  escribirConfig({ language: "es" });
  // A launcher with a space in its folder, as a home folder can have.
  const bin = path.join(carpeta, "con espacio");
  mkdirSync(bin, { recursive: true });
  if (ES_WINDOWS) {
    lanzador = path.join(bin, "asistente-falso.cmd");
    writeFileSync(lanzador, `@echo off\r\n"${process.execPath}" "${FALSO}" %*\r\n`);
  } else {
    lanzador = path.join(bin, "asistente-falso");
    writeFileSync(lanzador, `#!/bin/sh\nexec "${process.execPath}" "${FALSO}" "$@"\n`);
    chmodSync(lanzador, 0o755);
  }
  registro = path.join(carpeta, "registro.json");
  process.env["STUDIO_ROOT"] = carpeta;
  process.env["STUDIO_CLAUDE_BIN"] = lanzador;
  process.env["STUDIO_CODEX_BIN"] = lanzador;
  process.env["FALSO_REGISTRO"] = registro;
});

afterEach(() => {
  for (const nombre of ["FALSO_RESPUESTA", "FALSO_SALIDA", "FALSO_STDERR", "FALSO_VACIO", "STUDIO_ASSISTANT"]) delete process.env[nombre];
  escribirConfig({ language: "es" });
});

after(() => {
  for (const [nombre, valor] of guardadas) {
    if (valor === undefined) delete process.env[nombre];
    else process.env[nombre] = valor;
  }
  rmSync(carpeta, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 });
});

test("claude: la llamada sellada de siempre", () => {
  assert.deepEqual(argumentosClaude({ systemPrompt: "Rol" }), [
    "-p",
    "--system-prompt",
    "Rol",
    "--tools",
    "",
    "--restricted",
    "--strict-mcp-config",
    "--no-session-persistence",
    "--output-format",
    "json",
  ]);
  assert.deepEqual(argumentosClaude({ systemPrompt: "Rol", model: "sonnet" }).slice(-2), ["--model", "sonnet"]);
  const entorno = entornoClaude({ NODE_ENV: "test", ANTHROPIC_API_KEY: "x", PATH: "p" });
  assert.equal("ANTHROPIC_API_KEY" in entorno, false);
  assert.equal(entorno["PATH"], "p");
});

test("codex: exec de solo lectura, sin herramientas, sin configuración del usuario y con la entrada por stdin", () => {
  const rutas = { cwd: "/tmp/studio-codex-1", respuesta: "/tmp/studio-codex-1/respuesta.txt" };
  assert.deepEqual(argumentosCodex({}, rutas), [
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
    "/tmp/studio-codex-1",
    "--output-last-message",
    "/tmp/studio-codex-1/respuesta.txt",
    "-",
  ]);
  const conModelo = argumentosCodex({ model: "gpt-5" }, rutas);
  assert.deepEqual(conModelo.slice(-3), ["--model", "gpt-5", "-"], "el prompt (-) va al final");
  const entorno = entornoCodex({ NODE_ENV: "test", CODEX_API_KEY: "x", OPENAI_API_KEY: "y", ANTHROPIC_API_KEY: "z" });
  assert.deepEqual(Object.keys(entorno), ["NODE_ENV", "ANTHROPIC_API_KEY"]);
  assert.equal(entradaCodex("  Rol.  ", "Contenido"), "Rol.\n\nContenido");
});

test("las respuestas: el sobre de claude, y el archivo o la salida de codex", () => {
  assert.equal(respuestaClaude(JSON.stringify({ subtype: "success", result: "hola", duration_ms: 3 })).text, "hola");
  assert.throws(() => respuestaClaude("no es json"), (e: unknown) => e instanceof AsistenteError && e.detail.code === "bad_json");
  assert.throws(
    () => respuestaClaude(JSON.stringify({ subtype: "error_max_turns", is_error: true })),
    (e: unknown) => e instanceof AsistenteError && e.detail.code === "error_max_turns",
  );
  assert.equal(respuestaCodex(' {"a":1}\n', "otra cosa", ""), '{"a":1}');
  assert.equal(respuestaCodex(null, '{"a":2}\n', ""), '{"a":2}');
  assert.throws(
    () => respuestaCodex("", "  ", "Not logged in"),
    (e: unknown) => e instanceof AsistenteError && e.detail.code === "empty_response" && /Not logged in/.test(e.message),
  );
});

test("el asistente sale de config.json, y STUDIO_ASSISTANT gana en una corrida", () => {
  assert.deepEqual(asistenteDe(undefined), { asistente: "claude", problema: null });
  assert.deepEqual(asistenteDe("codex"), { asistente: "codex", problema: null });
  assert.deepEqual(asistenteDe(" Codex "), { asistente: "codex", problema: null });
  assert.equal(asistenteDe("codex", "claude").asistente, "claude");
  const raro = asistenteDe("gemini");
  assert.equal(raro.asistente, "claude");
  assert.match(raro.problema ?? "", /"claude" o "codex"/);
  escribirConfig({ assistant: "codex" });
  assert.equal(leerConfig().asistente, "codex");
  escribirConfig({ assistant: 3 });
  assert.equal(leerConfig().asistente, "claude");
  assert.match(leerConfig().problema ?? "", /assistant/);
});

test("codex de punta a punta contra el CLI falso: argumentos, stdin, entorno y respuesta", async () => {
  process.env["FALSO_RESPUESTA"] = '{"momentos":[],"nota":"corto"}';
  const viejas = { CODEX_API_KEY: process.env["CODEX_API_KEY"], OPENAI_API_KEY: process.env["OPENAI_API_KEY"] };
  process.env["CODEX_API_KEY"] = "clave-falsa";
  process.env["OPENAI_API_KEY"] = "clave-falsa";
  try {
    const resultado = await runCodex({ systemPrompt: "Elegís momentos. Respondés con JSON.", input: "TRANSCRIPCIÓN: «hola»" });
    assert.equal(resultado.text, '{"momentos":[],"nota":"corto"}');
    assert.equal(resultado.costUsd, null);
    const visto = registrado();
    const cwd = visto.args[visto.args.indexOf("-C") + 1] ?? "";
    assert.deepEqual(visto.args, argumentosCodex({}, { cwd, respuesta: path.join(cwd, "respuesta.txt") }));
    assert.equal(visto.entrada, "Elegís momentos. Respondés con JSON.\n\nTRANSCRIPCIÓN: «hola»");
    assert.deepEqual(visto.claves, [], "sin claves medidas: usa el login guardado");
    assert.equal(path.resolve(visto.cwd), path.resolve(cwd));
    assert.equal(existsSync(cwd), false, "la carpeta temporal se borra");
  } finally {
    for (const [nombre, valor] of Object.entries(viejas)) {
      if (valor === undefined) delete process.env[nombre];
      else process.env[nombre] = valor;
    }
  }
});

test("codex: un código distinto de cero, una respuesta vacía y el CLI que falta fallan con su motivo", async () => {
  process.env["FALSO_SALIDA"] = "1";
  process.env["FALSO_STDERR"] = "Error: not logged in";
  await assert.rejects(
    runCodex({ systemPrompt: "Rol", input: "x" }),
    (e: unknown) => e instanceof AsistenteError && e.detail.code === "non_zero_exit" && /not logged in/.test(e.message),
  );
  process.env["FALSO_SALIDA"] = "0";
  process.env["FALSO_VACIO"] = "1";
  await assert.rejects(
    runCodex({ systemPrompt: "Rol", input: "x" }),
    (e: unknown) => e instanceof AsistenteError && e.detail.code === "empty_response",
  );
  delete process.env["FALSO_VACIO"];
  process.env["STUDIO_CODEX_BIN"] = path.join(carpeta, "no-existe", ES_WINDOWS ? "codex.exe" : "codex");
  try {
    await assert.rejects(
      runCodex({ systemPrompt: "Rol", input: "x" }),
      (e: unknown) => e instanceof AsistenteError && e.detail.code === "ENOENT" && /`codex`/.test(e.message),
    );
  } finally {
    process.env["STUDIO_CODEX_BIN"] = lanzador;
  }
});

test("runAsistente usa el de config.json: claude por omisión, codex si lo dice", async () => {
  process.env["FALSO_RESPUESTA"] = "respuesta";
  const deClaude = await runAsistente({ systemPrompt: "Rol", input: "x" });
  assert.equal(deClaude.asistente, "claude");
  assert.equal(deClaude.text, "respuesta");
  assert.deepEqual(registrado().args, argumentosClaude({ systemPrompt: "Rol" }), "el argumento vacío de --tools llega vacío");
  assert.equal(registrado().entrada, "x");

  escribirConfig({ assistant: "codex" });
  const deCodex = await runAsistente({ systemPrompt: "Rol", input: "x" });
  assert.equal(deCodex.asistente, "codex");
  assert.equal(deCodex.text, "respuesta");
  assert.equal(registrado().args[0], "exec");
});
