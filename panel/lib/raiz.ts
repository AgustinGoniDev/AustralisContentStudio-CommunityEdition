import { existsSync } from "node:fs";
import path from "node:path";

/**
 * The panel lives inside the studio it operates, so every path is resolved
 * from the repository root rather than configured.
 *
 * The root is the first folder, walking up from the working directory, that
 * holds `.studio-root`: the same marker `tools/studio_config.py` looks for.
 * Walking up survives being started from `panel/` (`npm run dev`), from the
 * root (`npm --prefix panel run dev`) or from an editor's own working
 * directory. `STUDIO_ROOT` overrides the walk, for the tests.
 */

export const MARCADOR_RAIZ = ".studio-root";

let cacheada: string | null = null;

export function repoRoot(): string {
  const forzada = process.env["STUDIO_ROOT"]?.trim();
  if (forzada) return path.resolve(forzada);
  if (cacheada) return cacheada;

  let dir = process.cwd();
  for (;;) {
    if (existsSync(path.join(dir, MARCADOR_RAIZ))) {
      cacheada = dir;
      return dir;
    }
    const padre = path.dirname(dir);
    // path.dirname of a filesystem root returns itself, which ends the walk.
    if (padre === dir) break;
    dir = padre;
  }

  throw new Error(
    `No encontré la raíz del estudio: subí desde ${process.cwd()} sin dar con ${MARCADOR_RAIZ}. ` +
      "El panel se corre dentro del repositorio.",
  );
}
