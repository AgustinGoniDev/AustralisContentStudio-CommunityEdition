import path from "node:path";
import { repoRoot } from "./raiz";

/**
 * Every path the panel reads or writes, resolved from the repository root.
 *
 * What the panel itself keeps -- the runs it launched, its log and its
 * database -- lives in `workspace/`, which git ignores: it is what this
 * machine did, not what the studio is.
 */

export { repoRoot };

/** A path inside the repository. */
export function repoPath(...segmentos: string[]): string {
  return path.join(repoRoot(), ...segmentos);
}

/** A path inside `workspace/`. */
export function workspacePath(...segmentos: string[]): string {
  return repoPath("workspace", ...segmentos);
}

/** Where each video's clip folder lives: `workspace/clips/<slug>/`. */
export function clipsPath(...segmentos: string[]): string {
  return workspacePath("clips", ...segmentos);
}

/** The panel's own run state: the job files and the run log. */
export function statePath(...segmentos: string[]): string {
  return workspacePath(".panel", ...segmentos);
}

/** A repository engine: `tools/<motor>/<archivo>`. */
export function toolPath(...segmentos: string[]): string {
  return repoPath("tools", ...segmentos);
}

/** Repo-relative with forward slashes, for a message that names a file the person can open. */
export function relativa(absoluta: string): string {
  return path.relative(repoRoot(), absoluta).split(path.sep).join("/");
}
