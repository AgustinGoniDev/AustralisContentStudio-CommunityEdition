import "server-only";
import { coleccion } from "../db";
import { clipsEfectivos } from "./clips";
import { leerMontaje, leerPlan, listarTrabajos } from "./clips.repo";
import { DecisionClipSchema, idDecision, veredictoVigente, type VeredictoClip } from "./curar";

/**
 * The verdict a person gave each clip, in the database. The clips themselves
 * are files; which ones are worth publishing is a human judgement, recorded
 * apart and bound to the render it judged (`huella`).
 */

export const decisionesClips = coleccion("clips.decisiones", DecisionClipSchema);

/** The `huella` montar.py gave a clip file, or null when the montage does not say. */
export async function huellaDelRender(slug: string, archivo: string): Promise<string | null> {
  const montaje = await leerMontaje(slug);
  return montaje?.clips.find((c) => c.archivo === archivo)?.huella ?? null;
}

/** A clip's verdict as the editor holds it. */
export type VeredictoDeClip = {
  archivo: string;
  veredicto: VeredictoClip;
  nota: string;
  antes: VeredictoClip | null;
  huella: string | null;
};

/**
 * The verdict that holds for each clip of one video, as it is on disk now. A
 * verdict stored against another render comes back as `pendiente`, with the
 * old one in `antes`.
 */
export async function veredictosDe(slug: string, archivos: string[]): Promise<VeredictoDeClip[]> {
  const montaje = await leerMontaje(slug);
  const huellas = new Map((montaje?.clips ?? []).map((c) => [c.archivo, c.huella ?? null]));
  const resultado: VeredictoDeClip[] = [];
  for (const archivo of archivos) {
    const d = await decisionesClips.obtener(idDecision(slug, archivo));
    const huella = huellas.get(archivo) ?? null;
    const vigente = veredictoVigente(d ?? undefined, huella);
    resultado.push({ archivo, veredicto: vigente.veredicto, nota: d?.nota ?? "", antes: vigente.antes, huella });
  }
  return resultado;
}

/** One clip approved for the render on disk: what the publishing screen lists. */
export type ClipAprobado = {
  slug: string;
  /** 1-based position in the plan, the same as `montaje.numero`. */
  numeroClip: number;
  archivo: string;
  titulo: string;
  huella: string;
  duracion: number | null;
  nota: string;
  aprobadoEn: string;
};

/**
 * Every clip whose verdict is `aprobado` for its current render. A clip
 * rendered again after the approval is not here until a person approves the
 * new file: approving what nobody watched would be the panel deciding.
 */
export async function clipsAprobados(): Promise<ClipAprobado[]> {
  const decisiones = new Map((await decisionesClips.listar()).map((d) => [idDecision(d.slug, d.archivo), d]));
  const aprobados: ClipAprobado[] = [];
  for (const trabajo of await listarTrabajos()) {
    if (trabajo.clips.length === 0) continue;
    const montaje = await leerMontaje(trabajo.slug);
    let plan = null;
    try {
      plan = (await leerPlan(trabajo.slug))?.plan ?? null;
    } catch (error) {
      // A broken plan does not hide the clips: the montage still names them.
      console.warn(`[publicar] el plan de ${trabajo.slug} no se puede leer: ${(error as Error).message}`);
    }
    for (const clip of clipsEfectivos({ plan, montaje, archivos: trabajo.clips })) {
      const huella = clip.montaje?.huella;
      const d = decisiones.get(idDecision(trabajo.slug, clip.archivo));
      if (!huella || !d || d.huella !== huella || d.veredicto !== "aprobado") continue;
      aprobados.push({
        slug: trabajo.slug,
        numeroClip: clip.numero,
        archivo: clip.archivo,
        titulo: clip.momento?.titulo ?? clip.montaje?.titulo ?? clip.archivo,
        huella,
        duracion: clip.montaje?.duracion ?? null,
        nota: d.nota,
        aprobadoEn: d.decididoEn,
      });
    }
  }
  return aprobados.sort((a, b) => b.aprobadoEn.localeCompare(a.aprobadoEn));
}

/** The clip a publication names, if it is approved for its current render. */
export async function clipAprobado(slug: string, numeroClip: number): Promise<ClipAprobado | null> {
  return (await clipsAprobados()).find((c) => c.slug === slug && c.numeroClip === numeroClip) ?? null;
}
