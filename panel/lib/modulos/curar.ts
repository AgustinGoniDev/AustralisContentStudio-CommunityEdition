import { z } from "zod";

/**
 * Curating clips: a person looks at each cut and says whether it goes out.
 *
 * The verdict is the only thing stored. The clips themselves are files on
 * disk, cut by a script from a plan a model wrote; which ones are worth
 * publishing is a human judgement and it is recorded as one, separately.
 *
 * A verdict is about one render, not about a file name. It stores the `huella`
 * montar.py gave the file it judged, and when the clip is rendered again into
 * something else -- another title, another speed, another closing -- the
 * verdict no longer applies: the clip is back to `pendiente`, and the old
 * verdict travels along as `antes` so the person knows what they thought of the
 * previous cut. Approving a file nobody has watched would be the panel deciding.
 *
 * Pure half: schema and types. The store and the filesystem live in
 * `curar.repo.ts`.
 */

export const VEREDICTOS_CLIP = ["pendiente", "aprobado", "rechazado"] as const;
export type VeredictoClip = (typeof VEREDICTOS_CLIP)[number];

/** How many earlier verdicts of one clip are kept. */
export const HISTORIAL_MAXIMO = 20;

/** An earlier verdict of the same clip: what was decided, with its note, before the current one replaced it. */
export const DecisionAnteriorSchema = z.object({
  veredicto: z.enum(VEREDICTOS_CLIP),
  nota: z.string().max(500).default(""),
  decididoEn: z.string().max(40).default(""),
  huella: z.string().max(64).optional(),
});
export type DecisionAnterior = z.infer<typeof DecisionAnteriorSchema>;

export const DecisionClipSchema = z.object({
  /** The clips folder: workspace/clips/<slug>/ */
  slug: z.string().min(1).max(120),
  /** The .mp4 filename inside it. */
  archivo: z.string().min(1).max(200),
  veredicto: z.enum(VEREDICTOS_CLIP),
  /** Why, in the person's words. Optional, and most useful on a rejection. */
  nota: z.string().max(500).default(""),
  /** ISO timestamp of the last verdict. */
  decididoEn: z.string().max(40).default(""),
  /**
   * The `huella` of the render this verdict judged, read from montaje.json by
   * the server -- never taken from the client, which could only repeat what it
   * was shown. Absent on verdicts stored before this field, and when the
   * montage did not describe the file.
   */
  huella: z.string().max(64).optional(),
  /**
   * The verdicts this one replaced, oldest first, so a note is never lost when
   * the clip is judged again: a rejection with "the title is too long", then a
   * re-render and an approval, keeps the rejection and its note here. Written
   * by the server only; `tools/content/feedback.py` reads it for
   * `mejorar-capacidad`.
   */
  historial: z.array(DecisionAnteriorSchema).max(HISTORIAL_MAXIMO).optional(),
});
export type DecisionClip = z.infer<typeof DecisionClipSchema>;

/**
 * The decision to store when `nueva` replaces `previa`: the previous verdict
 * goes to the end of `historial` when it said something -- a verdict other
 * than `pendiente`, or a note -- and is not the same decision repeated on the
 * same render. Any `historial` in `nueva` is ignored: only the server builds it.
 */
export function conHistorial(previa: DecisionClip | null | undefined, nueva: DecisionClip): DecisionClip {
  const { historial: _delPedido, ...pedido } = nueva;
  if (!previa) return pedido;
  const anterior = previa.historial ?? [];
  const dijoAlgo = previa.veredicto !== "pendiente" || previa.nota.trim() !== "";
  const repetida =
    previa.veredicto === pedido.veredicto && previa.nota === pedido.nota && (previa.huella ?? null) === (pedido.huella ?? null);
  if (!dijoAlgo || repetida) return anterior.length > 0 ? { ...pedido, historial: anterior } : pedido;
  const entrada: DecisionAnterior = {
    veredicto: previa.veredicto,
    nota: previa.nota,
    decididoEn: previa.decididoEn,
    ...(previa.huella !== undefined ? { huella: previa.huella } : {}),
  };
  return { ...pedido, historial: [...anterior, entrada].slice(-HISTORIAL_MAXIMO) };
}

/** One clip as the curation screen sees it: the file plus what is known about it. */
export type ClipCurable = {
  slug: string;
  archivo: string;
  /** From momentos.json, matched by order, when the plan is still there. */
  titulo: string | null;
  razon: string | null;
  arrancaEn: string | null;
  inicio: number | null;
  fin: number | null;
  bytes: number;
  /** The verdict that holds for the file as it is now. See `veredictoVigente`. */
  veredicto: VeredictoClip;
  nota: string;
  /** What was decided about an earlier render of this clip, when this one is still to judge. */
  antes: VeredictoClip | null;
  /** The current render's `huella`, from montaje.json. Null when the montage does not say. */
  huella: string | null;
};

/** Stable id for a decision: the folder and the file. */
export function idDecision(slug: string, archivo: string): string {
  return `${slug}/${archivo}`;
}

/**
 * The verdict that holds for a clip, given what was stored and the render on disk.
 *
 *   - Nothing stored: `pendiente`.
 *   - The montage does not name the current render (no montaje.json, no entry,
 *     or an entry written before montar.py kept a `huella`): the stored verdict
 *     stands. There is nothing to bind it to, and resetting every verdict of a
 *     folder because a file is missing would lose them for no reason.
 *   - Stored against this same `huella`: it stands.
 *   - Stored against another `huella`, or before verdicts kept one: the clip is
 *     `pendiente` again and the old verdict is `antes`.
 */
export function veredictoVigente(
  decision: { veredicto: VeredictoClip; huella?: string | undefined } | undefined,
  huellaActual: string | null,
): { veredicto: VeredictoClip; antes: VeredictoClip | null } {
  if (!decision) return { veredicto: "pendiente", antes: null };
  if (huellaActual === null || decision.huella === huellaActual) {
    return { veredicto: decision.veredicto, antes: null };
  }
  return { veredicto: "pendiente", antes: decision.veredicto === "pendiente" ? null : decision.veredicto };
}
