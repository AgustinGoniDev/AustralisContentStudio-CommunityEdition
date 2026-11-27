import { z } from "zod";
import { RED_NOMBRE, partesDeSalida, type EstadoSalida, type RedClip } from "./publicar";

/**
 * The calendar: what GoHighLevel's Social Planner has in a date range
 * (`ghl.py social listar --format json`), next to what this panel sent or is
 * sending. Pure half: the shape of the answer and the merge. Reading lives in
 * `calendario.repo.ts`.
 */

/** One post as `social listar` returns it. Only the fields used are declared. */
export const PostGhlSchema = z.looseObject({
  _id: z.string().optional(),
  platform: z.string().optional(),
  status: z.string().optional(),
  publishedAt: z.union([z.string(), z.number()]).nullable().optional(),
  scheduleDate: z.union([z.string(), z.number()]).nullable().optional(),
  summary: z.string().nullable().optional(),
});

export const ListarGhlSchema = z.looseObject({
  total: z.number().optional(),
  posts: z.array(PostGhlSchema),
});
export type PostGhl = z.infer<typeof PostGhlSchema>;

/** A row of this panel, as the calendar needs it. */
export type SalidaLocal = {
  id: string;
  estado: EstadoSalida;
  fecha?: string | undefined;
  decididoEn: string;
  ghlPostId?: string | undefined;
  texto: string;
};

export type ItemCalendario = {
  /** The post id in GoHighLevel, or the panel's row id when there is none yet. */
  id: string;
  /** The network as GoHighLevel names it (or the panel's alias). */
  red: string;
  /** published, scheduled, draft, failed... as GoHighLevel says; or the panel's state. */
  estado: string;
  /** ISO instant, or null when the post has no date. */
  cuando: string | null;
  texto: string;
  /** Sent by this panel: the clip it came from. */
  clip: { slug: string; numeroClip: number } | null;
  /** Only in the panel: GoHighLevel does not list it (yet, or any more). */
  soloLocal: boolean;
};

/** A date as GoHighLevel sends it: ISO text or epoch milliseconds. */
export function instanteDe(valor: string | number | null | undefined): string | null {
  if (valor === null || valor === undefined || valor === "") return null;
  const fecha = typeof valor === "number" ? new Date(valor) : new Date(valor);
  return Number.isNaN(fecha.getTime()) ? null : fecha.toISOString();
}

function nombreRed(red: string): string {
  return red in RED_NOMBRE ? RED_NOMBRE[red as RedClip] : red;
}

/**
 * The calendar's items: every post GoHighLevel listed, marked with its clip
 * when this panel sent it, plus the panel's rows GoHighLevel did not list
 * (a reservation, a network to check, a post outside the range it returned).
 * Rows dated outside [desde, hasta] are left out; so are posts with no date.
 */
export function armarCalendario(posts: PostGhl[], locales: SalidaLocal[], desde: Date, hasta: Date): ItemCalendario[] {
  const porPost = new Map(locales.filter((l) => l.ghlPostId).map((l) => [l.ghlPostId as string, l]));
  const vistos = new Set<string>();
  const items: ItemCalendario[] = [];
  const enRango = (iso: string | null) => iso !== null && Date.parse(iso) >= desde.getTime() && Date.parse(iso) <= hasta.getTime();

  for (const post of posts) {
    const cuando = instanteDe(post.publishedAt ?? post.scheduleDate);
    if (!enRango(cuando)) continue;
    const local = post._id ? porPost.get(post._id) : undefined;
    if (local) vistos.add(local.id);
    const partes = local ? partesDeSalida(local.id) : null;
    items.push({
      id: post._id ?? `${post.platform ?? "?"}-${cuando}`,
      red: nombreRed((post.platform ?? "").toLowerCase() || "desconocida"),
      estado: post.status ?? "sin estado",
      cuando,
      texto: post.summary ?? "",
      clip: partes ? { slug: partes.slug, numeroClip: partes.numeroClip } : null,
      soloLocal: false,
    });
  }

  for (const local of locales) {
    if (vistos.has(local.id)) continue;
    const partes = partesDeSalida(local.id);
    const cuando = local.fecha ?? local.decididoEn;
    if (!partes || !enRango(cuando)) continue;
    items.push({
      id: local.ghlPostId ?? local.id,
      red: RED_NOMBRE[partes.red],
      estado: local.estado,
      cuando,
      texto: local.texto,
      clip: { slug: partes.slug, numeroClip: partes.numeroClip },
      soloLocal: true,
    });
  }

  return items.sort((a, b) => (a.cuando ?? "").localeCompare(b.cuando ?? ""));
}

/** Monday 00:00 of the week of `fecha`, in this computer's time. */
export function lunesDe(fecha: Date): Date {
  const d = new Date(fecha.getFullYear(), fecha.getMonth(), fecha.getDate());
  const dia = (d.getDay() + 6) % 7;
  d.setDate(d.getDate() - dia);
  return d;
}

/** "AAAA-MM-DD" of a date, in this computer's time. */
export function diaIso(fecha: Date): string {
  const dos = (n: number) => String(n).padStart(2, "0");
  return `${fecha.getFullYear()}-${dos(fecha.getMonth() + 1)}-${dos(fecha.getDate())}`;
}
