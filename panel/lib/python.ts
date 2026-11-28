import "server-only";

import { existsSync } from "node:fs";
import { mkdtemp, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import path from "node:path";

import { repoPath, repoRoot } from "./paths";
import { buscarEnPath, ES_WINDOWS, lanzar, terminar } from "./procesos";

/**
 * Runs the repository's own Python tools from the panel: transcribing,
 * refining and rendering clips, and the GoHighLevel CLI.
 */

/* ------------------------------------------------------- el intérprete --- */

/**
 * Which Python runs the tools, in order:
 *
 *   1. `STUDIO_PYTHON`, when it is set.
 *   2. The repository's virtual environment, `.venv/` (`uv sync` or
 *      `python -m venv .venv`), because that is where the dependencies are.
 *   3. `python3`, `python` and, on Windows, `py`, the first one that answers
 *      `--version` with a Python 3. Answering matters: on Windows, `python3`
 *      can be the Microsoft Store shortcut, which exists and runs nothing.
 *
 * Found once per process.
 */
let interprete: Promise<string> | null = null;

export function rutaDelVenv(): string {
  return ES_WINDOWS ? repoPath(".venv", "Scripts", "python.exe") : repoPath(".venv", "bin", "python");
}

function respondeComoPython3(comando: string): Promise<boolean> {
  return new Promise((resolver) => {
    let salida = "";
    const hijo = lanzar(comando, ["--version"], { stdio: ["ignore", "pipe", "pipe"] });
    const reloj = setTimeout(() => {
      terminar(hijo);
      resolver(false);
    }, 15_000);
    hijo.stdout?.on("data", (trozo: Buffer) => (salida += trozo.toString("utf8")));
    hijo.stderr?.on("data", (trozo: Buffer) => (salida += trozo.toString("utf8")));
    hijo.on("error", () => {
      clearTimeout(reloj);
      resolver(false);
    });
    hijo.on("close", (codigo) => {
      clearTimeout(reloj);
      resolver(codigo === 0 && /^Python 3\./m.test(salida.trim()));
    });
  });
}

async function elegirInterprete(): Promise<string> {
  const forzado = process.env["STUDIO_PYTHON"]?.trim();
  if (forzado) return forzado;
  const venv = rutaDelVenv();
  if (existsSync(venv)) return venv;
  const candidatos = ES_WINDOWS ? ["python3", "python", "py"] : ["python3", "python"];
  for (const nombre of candidatos) {
    const ruta = buscarEnPath(nombre);
    if (ruta && (await respondeComoPython3(ruta))) return ruta;
  }
  throw new Error(
    "No encontré Python 3: ni el entorno .venv/ del repositorio ni python3, python o py en el PATH. " +
      "Pedí «revisá mi máquina» en el chat del estudio para ver qué falta.",
  );
}

export function obtenerPython(): Promise<string> {
  if (!interprete) {
    interprete = elegirInterprete().catch((error: unknown) => {
      // Not cached: installing Python and trying again must work without a restart.
      interprete = null;
      throw error;
    });
  }
  return interprete;
}

/* --------------------------------------------------------------- correr --- */

export type ResultadoPython = { stdout: string; stderr: string; codigo: number };

export type OpcionesPython = {
  timeoutMs: number;
  signal?: AbortSignal | undefined;
  onLinea?: (linea: string) => void;
  /** Like `onLinea`, for stderr: where most tools say how far they got. */
  onLineaError?: (linea: string) => void;
  /**
   * Exit codes that resolve instead of rejecting. Defaults to `[0]`.
   *
   * Some tools use the exit code as an answer: `ghl.py` exits 2 after a dry
   * run and 3 when a key is missing. A caller that needs to tell those apart
   * declares them here and reads `codigo` from the result.
   */
  codigosEsperados?: readonly number[];
};

/** Splits a stream into lines as it arrives and hands each non-empty one over. */
function porLineas(entregar: (linea: string) => void): (texto: string) => void {
  let pendiente = "";
  return (texto) => {
    pendiente += texto;
    const lineas = pendiente.split(/\r?\n/);
    // The last piece may be half a line: it waits for the next chunk.
    pendiente = lineas.pop() ?? "";
    for (const linea of lineas) if (linea.trim()) entregar(linea);
  };
}

/**
 * Runs one Python script with the repository root as its working directory,
 * the same place a person runs it from in the terminal.
 *
 * PYTHONUNBUFFERED is what makes `onLinea` arrive line by line instead of in
 * 8 KB bursts. Any exit code outside `codigosEsperados` rejects with the last
 * lines of stderr, which is where these tools say what went wrong.
 */
export async function correrPython(argumentos: string[], opciones: OpcionesPython): Promise<ResultadoPython> {
  const python = await obtenerPython();
  const esperados = opciones.codigosEsperados ?? [0];

  return new Promise((resolver, rechazar) => {
    const hijo = lanzar(python, argumentos, {
      cwd: repoRoot(),
      env: { ...process.env, PYTHONUNBUFFERED: "1", PYTHONIOENCODING: "utf-8" },
      stdio: ["ignore", "pipe", "pipe"],
    });

    let stdout = "";
    let stderr = "";
    let cerrado = false;
    const lineaDeSalida = opciones.onLinea ? porLineas(opciones.onLinea) : null;
    const lineaDeError = opciones.onLineaError ? porLineas(opciones.onLineaError) : null;

    const terminarUnaVez = (): boolean => {
      if (cerrado) return true;
      cerrado = true;
      clearTimeout(temporizador);
      opciones.signal?.removeEventListener("abort", alAbortar);
      return false;
    };

    const temporizador = setTimeout(() => {
      if (terminarUnaVez()) return;
      terminar(hijo);
      rechazar(new Error(`El paso tardó más de ${Math.max(1, Math.round(opciones.timeoutMs / 60_000))} minutos.`));
    }, opciones.timeoutMs);

    const alAbortar = () => {
      if (terminarUnaVez()) return;
      terminar(hijo);
      rechazar(new Error("La corrida se canceló."));
    };
    opciones.signal?.addEventListener("abort", alAbortar);

    hijo.stdout?.on("data", (trozo: Buffer) => {
      const texto = trozo.toString("utf8");
      stdout += texto;
      lineaDeSalida?.(texto);
    });
    hijo.stderr?.on("data", (trozo: Buffer) => {
      const texto = trozo.toString("utf8");
      stderr += texto;
      lineaDeError?.(texto);
    });

    hijo.on("error", (error) => {
      if (terminarUnaVez()) return;
      rechazar(error);
    });

    hijo.on("close", (codigo) => {
      if (terminarUnaVez()) return;
      if (codigo !== null && esperados.includes(codigo)) {
        resolver({ stdout, stderr, codigo });
        return;
      }
      const ultimas = stderr.trim().split(/\r?\n/).slice(-6).join("\n");
      rechazar(new Error(ultimas || `El paso salió con código ${codigo}.`));
    });
  });
}

/**
 * Loads the argv from a JSON file and runs the script as `__main__`, so its
 * exit code is the script's own (SystemExit propagates).
 */
const ARRANQUE =
  "import json,runpy,sys; a=json.load(open(sys.argv[1],encoding='utf-8')); sys.argv=a; runpy.run_path(a[0],run_name='__main__')";

/**
 * Runs a Python script with its argv passed through a temporary JSON file.
 *
 * A caption has line breaks and free text written by a person. Without a
 * shell it would arrive whole anyway; the file keeps it that way on any
 * launcher, and keeps it out of the process list.
 */
export async function correrScript(
  script: string,
  argumentos: string[],
  opciones: OpcionesPython,
): Promise<ResultadoPython> {
  const dir = await mkdtemp(path.join(tmpdir(), "studio-argv-"));
  const archivo = path.join(dir, "argv.json");
  try {
    await writeFile(archivo, JSON.stringify([script, ...argumentos]), "utf8");
    return await correrPython(["-c", ARRANQUE, archivo], opciones);
  } finally {
    await rm(dir, { recursive: true, force: true });
  }
}
