import "server-only";

import { spawn, type ChildProcess, type SpawnOptions } from "node:child_process";
import { existsSync, statSync } from "node:fs";
import path from "node:path";

import { repoRoot } from "./raiz";

/**
 * Launching and ending the processes the panel runs: Python, ffprobe, the
 * Claude CLI. One place for the two things that differ between systems.
 *
 *   - **No shell.** Arguments go to the program as they are, on every system,
 *     so a path with spaces or a caption with line breaks arrives whole and
 *     nothing in it is read as a command. The one exception is a Windows
 *     launcher that is a `.cmd` or `.bat` file, which only cmd.exe can run:
 *     then every argument is quoted.
 *   - **Ending a run ends its children.** On macOS and Linux the child leads a
 *     process group of its own (`detached`), and the whole group is killed, so
 *     the ffmpeg a Python engine started does not keep going. Windows has no
 *     process groups to signal: the child itself is ended -- it is the Python
 *     process, never a shell in between -- and a program it started finishes
 *     the step it was on.
 *   - **The studio's own tools first.** `tools/setup/install.py` leaves ffmpeg,
 *     Node, uv and gh in `.tools/` when the machine does not have them; those
 *     folders go first on the PATH used to find a program and on the PATH its
 *     children inherit, the same order `tools/studio_config.py` uses.
 */

export const ES_WINDOWS = process.platform === "win32";

/** Quoting for cmd.exe, only used for a `.cmd` or `.bat` launcher. */
export function citar(argumento: string): string {
  if (argumento === "") return '""';
  return /[\s"^&|<>()%!]/.test(argumento) ? `"${argumento.replace(/"/g, '""')}"` : argumento;
}

const cacheEjecutables = new Map<string, string | null>();

/** The `.tools/` folders that exist, in the order they go on the PATH. */
export function carpetasLocales(): string[] {
  const raiz = repoRoot();
  const carpetas = [
    path.join(raiz, ".tools", "bin"),
    ES_WINDOWS ? path.join(raiz, ".tools", "node") : path.join(raiz, ".tools", "node", "bin"),
  ];
  return carpetas.filter((carpeta) => existsSync(carpeta));
}

/** The name the PATH variable has in `env`: `Path` on most Windows machines. */
function clavePath(env: NodeJS.ProcessEnv): string {
  return Object.keys(env).find((nombre) => nombre.toUpperCase() === "PATH") ?? "PATH";
}

/**
 * A copy of `env` with the `.tools/` folders first on its PATH. On Windows the
 * variable is usually spelled `Path`: the existing spelling is kept, so the
 * child does not receive two of them.
 */
export function conHerramientasLocales(env: NodeJS.ProcessEnv): NodeJS.ProcessEnv {
  const locales = carpetasLocales();
  if (locales.length === 0) return env;
  const clave = clavePath(env);
  const actuales = (env[clave] ?? "").split(path.delimiter).filter(Boolean);
  const nuevas = locales.filter((carpeta) => !actuales.includes(carpeta));
  return { ...env, [clave]: [...nuevas, ...actuales].join(path.delimiter) };
}

/**
 * The full path of a program found on the PATH, or null. On Windows it tries
 * the extensions of PATHEXT (.exe first), the way a shell would.
 */
export function buscarEnPath(nombre: string): string | null {
  const cache = cacheEjecutables.get(nombre);
  if (cache !== undefined) return cache;
  const entorno = conHerramientasLocales(process.env);
  const carpetas = (entorno[clavePath(entorno)] ?? "").split(path.delimiter).filter(Boolean);
  const extensiones = ES_WINDOWS
    ? (process.env["PATHEXT"] ?? ".EXE;.CMD;.BAT").split(";").map((e) => e.toLowerCase())
    : [""];
  let encontrado: string | null = null;
  buscar: for (const carpeta of carpetas) {
    for (const extension of extensiones) {
      const candidato = path.join(carpeta, nombre + extension);
      if (existsSync(candidato) && statSync(candidato).isFile()) {
        encontrado = candidato;
        break buscar;
      }
    }
  }
  cacheEjecutables.set(nombre, encontrado);
  return encontrado;
}

/** Whether a Windows launcher needs cmd.exe to run. */
function necesitaShell(comando: string): boolean {
  return ES_WINDOWS && /\.(cmd|bat)$/i.test(comando);
}

/**
 * `spawn` with the rules above. `comando` is a full path or a bare name; a
 * bare name is looked up on the PATH first.
 */
export function lanzar(comando: string, argumentos: string[], opciones: SpawnOptions): ChildProcess {
  const ruta = path.isAbsolute(comando) ? comando : (buscarEnPath(comando) ?? comando);
  const shell = necesitaShell(ruta);
  return spawn(shell ? citar(ruta) : ruta, shell ? argumentos.map(citar) : argumentos, {
    ...opciones,
    env: conHerramientasLocales(opciones.env ?? process.env),
    shell,
    windowsHide: true,
    // A process group of its own, so `terminar` can end the whole tree.
    detached: !ES_WINDOWS,
  });
}

/** Ends a child and, outside Windows, every process in its group. */
export function terminar(hijo: ChildProcess): void {
  if (hijo.pid === undefined || hijo.exitCode !== null) return;
  if (!ES_WINDOWS) {
    try {
      process.kill(-hijo.pid, "SIGKILL");
      return;
    } catch (error) {
      // ESRCH: the group already ended. Anything else falls back to the child alone.
      if ((error as NodeJS.ErrnoException).code === "ESRCH") return;
    }
  }
  hijo.kill("SIGKILL");
}
