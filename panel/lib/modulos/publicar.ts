import { z } from "zod";

/**
 * Publishing an approved clip to GoHighLevel's Social Planner: TikTok, YouTube
 * Shorts and Instagram, one network at a time, now or scheduled.
 *
 * Pure half: the networks, the request, the row that holds each network of a
 * clip, and the labels. The flow lives in `publicar.ghl.ts` and the store in
 * `publicar.repo.ts`.
 */

/** The networks a clip can go to, as GHL_SOCIAL_ACCOUNTS aliases. */
export const REDES_CLIP = ["tiktok", "youtube", "instagram"] as const;
export type RedClip = (typeof REDES_CLIP)[number];

export const RED_NOMBRE: Record<RedClip, string> = {
  tiktok: "TikTok",
  youtube: "YouTube Shorts",
  instagram: "Instagram",
};

/**
 * Instagram through GoHighLevel (`--tipo reel`) has never been confirmed with a
 * real account. The screen and the docs say so until a person tries it.
 */
export const SIN_PROBAR: Partial<Record<RedClip, string>> = {
  instagram: "sin probar con una cuenta real",
};

export const LARGO_TITULO_YT = 100;

/* ------------------------------------------------------------ las salidas --- */

/** "clip:<slug>:<n>": one clip of one video, as the publication rows name it. */
export function idPieza(slug: string, numeroClip: number): string {
  return `clip:${slug}:${numeroClip}`;
}

/** "clip:<slug>:<n>@<red>": the row that holds one network of one clip. */
export function idSalida(slug: string, numeroClip: number, red: RedClip): string {
  return `${idPieza(slug, numeroClip)}@${red}`;
}

/** "clip:<slug>:<n>@<red>" back into its parts. Null for anything else. */
export function partesDeSalida(id: string): { slug: string; numeroClip: number; red: RedClip } | null {
  const m = /^clip:([A-Za-z0-9._-]{1,200}):(\d{1,2})@(tiktok|youtube|instagram)$/.exec(id);
  if (!m?.[1] || !m[2] || !m[3]) return null;
  return { slug: m[1], numeroClip: Number(m[2]), red: m[3] as RedClip };
}

/**
 * Where one network of one clip stands.
 *
 *   - `programando`: the reservation taken before ghl.py is confirmed. A row
 *     left in it means a run did not finish.
 *   - `programado` / `publicado`: GoHighLevel returned the post's id.
 *   - `revisar`: ghl.py failed in a way after which the post may exist (exit 1
 *     or no answer). The network stays taken until a person checks the Social
 *     Planner and frees it.
 *
 * A network with no row is free.
 */
export const ESTADOS_SALIDA = ["programando", "programado", "publicado", "revisar"] as const;
export type EstadoSalida = (typeof ESTADOS_SALIDA)[number];

export const ESTADO_SALIDA_NOMBRE: Record<EstadoSalida | "libre", string> = {
  libre: "libre",
  programando: "programando",
  programado: "programado",
  publicado: "publicado",
  revisar: "revisar",
};

export const SalidaSchema = z.object({
  piezaId: z.string().min(1).max(300),
  red: z.enum(REDES_CLIP),
  estado: z.enum(ESTADOS_SALIDA),
  /** The render that was sent: the approval was for it. */
  huella: z.string().max(64),
  archivo: z.string().max(200),
  texto: z.string().max(5000),
  tituloYt: z.string().max(LARGO_TITULO_YT).optional(),
  /** ISO date-time it was scheduled for. Absent when it went out at once. */
  fecha: z.string().max(40).optional(),
  ghlPostId: z.string().max(100).optional(),
  /** Why the network is in `revisar`. */
  motivo: z.string().max(4000).optional(),
  decididoEn: z.string().max(40),
});
export type Salida = z.infer<typeof SalidaSchema>;

/**
 * A confirmation that failed in a way known to have sent nothing (exit 2, 3 or
 * 4), which released the network. History, one document per attempt.
 */
export const FalloSchema = z.object({
  piezaId: z.string().min(1).max(300),
  red: z.enum(REDES_CLIP),
  codigo: z.number().int(),
  error: z.string().max(4000),
  fecha: z.string().max(40),
  ocurridoEn: z.string().max(40),
});
export type Fallo = z.infer<typeof FalloSchema>;

/* ---------------------------------------------------------------- pedido --- */

export const CuandoSchema = z.discriminatedUnion("tipo", [
  z.object({ tipo: z.literal("ahora") }),
  /** With an explicit zone (Z or an offset), so the moment is never guessed. */
  z.object({ tipo: z.literal("programar"), fecha: z.iso.datetime({ offset: true }) }),
]);
export type Cuando = z.infer<typeof CuandoSchema>;

const TextoCortoSchema = z.string().trim().min(1, "El texto no puede quedar vacío.").max(2200);

/** One request: which clip, which networks with which text each, and when. */
export const PublicarClipSchema = z
  .object({
    slug: z.string().regex(/^[A-Za-z0-9._-]{1,200}$/),
    numeroClip: z.number().int().min(1).max(50),
    destinos: z.object({
      tiktok: z.object({ texto: TextoCortoSchema }).optional(),
      instagram: z.object({ texto: TextoCortoSchema }).optional(),
      youtube: z
        .object({
          texto: z.string().trim().min(1, "El texto no puede quedar vacío.").max(5000),
          titulo: z.string().trim().min(1, "Falta el título de YouTube.").max(LARGO_TITULO_YT),
        })
        .optional(),
    }),
    cuando: CuandoSchema,
  })
  .superRefine((d, ctx) => {
    if (!d.destinos.tiktok && !d.destinos.youtube && !d.destinos.instagram) {
      ctx.addIssue({ code: "custom", path: ["destinos"], message: "Falta elegir al menos una red." });
    }
    if (d.cuando.tipo !== "programar") return;
    const instante = Date.parse(d.cuando.fecha);
    if (Number.isNaN(instante)) {
      ctx.addIssue({ code: "custom", path: ["cuando", "fecha"], message: "No es una fecha." });
    } else if (instante <= Date.now() + 60_000) {
      ctx.addIssue({ code: "custom", path: ["cuando", "fecha"], message: "La fecha tiene que estar en el futuro." });
    }
  });
export type PedidoPublicarClip = z.infer<typeof PublicarClipSchema>;

/** How one network ended, in the answer to a request. */
export type ResultadoRed = {
  red: RedClip;
  ok: boolean;
  /** Where the network was left. "libre" when a failure released it. */
  estado: EstadoSalida | "libre";
  mensaje: string;
  ghlPostId: string | null;
};

export type RespuestaPublicar = { piezaId: string; resultados: ResultadoRed[] };

/* ---------------------------------------------------------------- textos --- */

/** "vie 10/10 10:00", in this computer's time. */
export function fechaCorta(fecha: Date): string {
  const dias = ["dom", "lun", "mar", "mié", "jue", "vie", "sáb"];
  const dos = (n: number) => String(n).padStart(2, "0");
  return `${dias[fecha.getDay()] ?? ""} ${dos(fecha.getDate())}/${dos(fecha.getMonth() + 1)} ${dos(fecha.getHours())}:${dos(fecha.getMinutes())}`;
}

function enumerar(nombres: string[]): string {
  if (nombres.length <= 1) return nombres.join("");
  return `${nombres.slice(0, -1).join(", ")} y ${nombres.at(-1) ?? ""}`;
}

/** The button's label: exactly what pressing it does. */
export function etiquetaBoton(redes: RedClip[], cuando: { tipo: "ahora" } | { tipo: "programar"; fecha: Date }): string {
  if (redes.length === 0) return "Elegir al menos una red";
  const nombres = enumerar(redes.map((r) => RED_NOMBRE[r]));
  return cuando.tipo === "ahora" ? `Publicar ahora en ${nombres}` : `Programar en ${nombres} para el ${fechaCorta(cuando.fecha)}`;
}
