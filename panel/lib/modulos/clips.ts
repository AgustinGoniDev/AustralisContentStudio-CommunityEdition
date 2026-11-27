import { z, ZodError } from "zod";

/**
 * Clips: the shape of the files the pipeline leaves in `workspace/clips/<slug>/`.
 *
 * The pipeline is three steps and the middle one writes a file a person can
 * read and correct (`momentos.json`). That makes its state legible from the
 * outside: a folder with no plan is waiting on a choice; one with a plan and
 * no .mp4 is waiting on a render. Nothing here infers progress -- it describes
 * which files exist and what they contain.
 *
 * The fields are the ones `tools/clips/montar.py` reads, documented in the
 * `armar-clips` skill. Pure half: schemas, types and arithmetic. The
 * filesystem lives in `clips.repo.ts`.
 */

/* --------------------------------------------------------------- youtube --- */

const FORMA_ID_YOUTUBE = /^[A-Za-z0-9_-]{11}$/;
const HOSTS_YOUTUBE = new Set(["youtube.com", "m.youtube.com", "music.youtube.com"]);

/**
 * The video id of a YouTube link, or null when the link is not a video. The
 * same rules as `id_de_youtube` in `tools/clips/miniatura.py`, which is what
 * montar.py uses before it renders: a link this accepts and the script refuses
 * would pass the panel and fail the render.
 */
export function idDeYoutube(url: string): string | null {
  const texto = url.trim();
  if (texto === "") return null;
  const absoluta = texto.includes("://") ? texto : `https://${texto}`;
  if (!URL.canParse(absoluta)) return null;
  const partes = new URL(absoluta);
  let host = partes.hostname.toLowerCase();
  if (host.startsWith("www.")) host = host.slice(4);
  let candidato = "";
  if (host === "youtu.be") {
    candidato = partes.pathname.replace(/^\/+/, "").split("/")[0] ?? "";
  } else if (HOSTS_YOUTUBE.has(host)) {
    if (partes.pathname.replace(/\/+$/, "") === "/watch") {
      candidato = partes.searchParams.get("v") ?? "";
    } else {
      candidato = /^\/shorts\/([^/]+)/.exec(partes.pathname)?.[1] ?? "";
    }
  }
  return FORMA_ID_YOUTUBE.test(candidato) ? candidato : null;
}

/* ------------------------------------------------------- valores de montar --- */

/** montar.py's defaults (`VELOCIDAD_POR_DEFECTO`, `subtitular.CTA_PLACA_SEGUNDOS`, `PLACA_SEGUNDOS`). */
export const VELOCIDAD_POR_DEFECTO = 1.1;
export const CTA_SEGUNDOS = 3.5;
export const PLACA_SEGUNDOS = 3;

/** A clip's speed, baked into the file. The same bounds for the video and for one clip. */
const VelocidadSchema = z.number().min(0.5).max(2);

/** How late the image arrives relative to the voice, in seconds. montar.py refuses anything outside ±0.5. */
const RetrasoImagenSchema = z.number().min(-0.5).max(0.5);

/** The word of the callout: 2 to 12 capital letters, as `FORMA_PALABRA` in `tools/clips/llamados.py`. */
export const PalabraLlamadoSchema = z.string().regex(/^[A-ZÁÉÍÓÚÑÜ]{2,12}$/, "La palabra del llamado va en mayúsculas, de 2 a 12 letras.");

/**
 * The full video's link. The empty string is accepted because montar.py reads
 * it as "no link" and a person clearing the field by hand writes exactly that.
 */
export const VideoYoutubeSchema = z
  .string()
  .max(500)
  .refine((valor) => valor.trim() === "" || idDeYoutube(valor) !== null, {
    message: "no es un link de un video de YouTube (youtu.be/<id>, youtube.com/watch?v=<id> o youtube.com/shorts/<id>)",
  });

/** Seconds of the callout box and of the thumbnail tail. montar.py only refuses zero or less. */
const SegundosCierreSchema = z.number().positive().max(180);

/** The link in `opciones`, trimmed, or null when there is none. */
export function videoYoutubeDe(opciones: { video_youtube?: string | undefined } | undefined): string | null {
  const valor = opciones?.video_youtube?.trim() ?? "";
  return valor === "" ? null : valor;
}

/* ------------------------------------------------------------------ plan --- */

/**
 * One moment, as the `armar-clips` skill documents it. `looseObject` because
 * momentos.json is a human artefact: a key this file never modelled (`frase`,
 * `tarjetas`, `correcciones`...) must survive the panel's next save.
 */
export const MomentoSchema = z
  .looseObject({
    inicio: z.number().nonnegative(),
    fin: z.number().nonnegative(),
    titulo: z.string().min(1).max(200),
    razon: z.string().max(1000).optional(),
    arranca_en: z.string().max(500).optional(),
    /** Absent means included. Written by the panel, honoured by montar.py. */
    incluido: z.boolean().optional(),
    /** This clip's own speed. It wins over `opciones.velocidad`. */
    velocidad: VelocidadSchema.optional(),
    /** The catalog word the closing box asks for, or false: no callout. Absent: the catalog's default. */
    llamado: z.union([z.string().min(1).max(20), z.literal(false)]).optional(),
    /** False: the clip goes out without the watermark. Absent or true: with it. */
    marca_agua: z.boolean().optional(),
    /** True: the clip ends with the full video's thumbnail. */
    miniatura: z.boolean().optional(),
    /**
     * The stretches a moment is made of, when it is not one. Glued in this
     * order, which may be out of time order on purpose. `inicio` and `fin`
     * hold the envelope.
     */
    tramos: z
      .array(
        z
          .tuple([z.number().nonnegative(), z.number().nonnegative()])
          .refine(([desde, hasta]) => hasta > desde, { message: "cada tramo tiene que terminar después de empezar" }),
      )
      .optional(),
  })
  .refine((m) => m.fin > m.inicio, { message: "fin tiene que ser mayor que inicio" });

/** What montar.py needs that is not per moment, carried inside the plan file. */
export const OpcionesSchema = z.looseObject({
  /** The video's speed: the default for every clip that does not carry its own. */
  velocidad: VelocidadSchema.optional(),
  titulo_arriba: z.number().int().min(0).max(900).optional(),
  /** Sync correction for the recording. The audio, and with it the subtitles, never moves. */
  retraso_imagen: RetrasoImagenSchema.optional(),
  /** The full video's link: needed only by a clip that ends with its thumbnail. */
  video_youtube: VideoYoutubeSchema.optional(),
  /** Seconds of the callout box over the last seconds of voice. */
  cta_segundos: SegundosCierreSchema.optional(),
  /** Seconds of the tail with the thumbnail, in the clips that carry it. */
  placa_segundos: SegundosCierreSchema.optional(),
});

export const PlanClipsSchema = z.looseObject({
  video: z.string().min(1),
  slug: z.string().min(1).max(120),
  opciones: OpcionesSchema.optional(),
  momentos: z.array(MomentoSchema).max(50),
});

export type Momento = z.infer<typeof MomentoSchema>;
export type Opciones = z.infer<typeof OpcionesSchema>;
export type PlanClips = z.infer<typeof PlanClipsSchema>;

/* ---------------------------------------------------------------- ajustes --- */

/**
 * One moment's edit from the editor. A strict `object`: this is a request the
 * panel builds, so an unmodelled key in it is a bug, not content to keep.
 */
export const AjusteMomentoSchema = z
  .object({
    indice: z.number().int().min(0).max(49),
    titulo: z.string().min(1).max(200).optional(),
    incluido: z.boolean().optional(),
    /** `null` takes the clip back to the video's speed: the key is removed. */
    velocidad: VelocidadSchema.nullable().optional(),
    /** A catalog word, false for no callout, or null for the catalog's default (the key is removed). */
    llamado: z.union([PalabraLlamadoSchema, z.literal(false)]).nullable().optional(),
    marca_agua: z.boolean().optional(),
  })
  .refine(
    (a) =>
      a.titulo !== undefined ||
      a.incluido !== undefined ||
      a.velocidad !== undefined ||
      a.llamado !== undefined ||
      a.marca_agua !== undefined,
    { message: "Un ajuste tiene que cambiar algo." },
  );

/** The plan-wide options a save may touch. `null` clears the sync correction and the link. */
export const AjusteOpcionesSchema = z.object({
  velocidad: VelocidadSchema.optional(),
  titulo_arriba: z.number().int().min(0).max(900).optional(),
  retraso_imagen: RetrasoImagenSchema.nullable().optional(),
  video_youtube: VideoYoutubeSchema.nullable().optional(),
  cta_segundos: SegundosCierreSchema.optional(),
  placa_segundos: SegundosCierreSchema.optional(),
});

export const AjustarPlanSchema = z
  .object({
    slug: z.string().min(1).max(120),
    /** mtime the client read. The write is refused if the file moved underneath. */
    visto: z.string().max(40),
    ajustes: z.array(AjusteMomentoSchema).max(50).default([]),
    opciones: AjusteOpcionesSchema.optional(),
  })
  .refine((c) => c.ajustes.length > 0 || c.opciones !== undefined, {
    message: "Un cambio tiene que tocar algún momento o alguna opción.",
  });

export type AjusteMomento = z.infer<typeof AjusteMomentoSchema>;
export type AjusteOpciones = z.infer<typeof AjusteOpcionesSchema>;
export type AjustarPlan = z.infer<typeof AjustarPlanSchema>;

/* -------------------------------------------------------------- progreso --- */

/**
 * What the pipeline and montar.py write while they run (`progreso.json`, the
 * contract of `tools/clips/progreso.py`), so the run is visible from outside.
 */
export const ProgresoSchema = z.looseObject({
  paso: z.enum(["transcribir", "elegir", "preparar", "afinar", "montar"]),
  slug: z.string().min(1).max(120),
  iniciado: z.string().max(40),
  actualizado: z.string().max(40),
  estado: z.enum(["corriendo", "termino", "fallo"]),
  unidad: z.enum(["clips", "segundos"]),
  total: z.number().nonnegative().nullable().optional(),
  hechos: z.number().nonnegative(),
  salteados: z.number().int().nonnegative().default(0),
  actual: z.string().max(300).nullable().default(null),
  detalle: z.string().max(2000).nullable().default(null),
});

export type ProgresoClips = z.infer<typeof ProgresoSchema>;

/* --------------------------------------------------------------- montaje --- */

/**
 * The plan a clip was rendered from, as montar.py read it: the moment and the
 * video's options, with the values it resolved written in. Records of anything
 * and not the plan's own schemas: one odd key in an old snapshot must not make
 * the whole montage unreadable.
 */
export const OrigenClipSchema = z.looseObject({
  momento: z.record(z.string(), z.unknown()),
  opciones: z.record(z.string(), z.unknown()),
});

/** One rendered clip, as montar.py describes it in `montaje.json`. */
export const MontajeClipSchema = z.looseObject({
  /** 1-based position in the plan. The clip's identity across re-renders. */
  numero: z.number().int(),
  titulo: z.string(),
  archivo: z.string(),
  inicio: z.number(),
  fin: z.number(),
  /** Seconds of the finished file. */
  duracion: z.number(),
  silencio_sacado: z.number(),
  cortado_por_hueco: z.number().nullable().optional(),
  tramos: z.array(z.array(z.number())).optional(),
  /** What produced this file, hashed. Changes exactly when the file does. */
  huella: z.string().optional(),
  velocidad: z.number().optional(),
  retraso_imagen: z.number().optional(),
  origen: OrigenClipSchema.optional(),
  /** "llamado" when the closing box asks for a word; null without one. */
  cierre: z.string().nullable().optional(),
  llamado: z.string().optional(),
  frase: z.string().optional(),
  miniatura: z.boolean().optional(),
  marca_agua: z.boolean().optional(),
  avisos: z.array(z.string()).optional(),
});

export const MontajeSchema = z.looseObject({
  video: z.string(),
  pista_audio: z.number().optional(),
  clips: z.array(MontajeClipSchema),
});

export type MontajeClip = z.infer<typeof MontajeClipSchema>;
export type Montaje = z.infer<typeof MontajeSchema>;

/* ----------------------------------------------------------------- pasos --- */

export type PasoClips = "sin_transcripcion" | "para_elegir" | "para_cortar" | "cortado";

/** A clip is a file the cutter wrote: "01-<titulo>.mp4". The source video in the folder is not. */
const NOMBRE_CLIP = /^\d{2}-.+\.mp4$/i;

export function esClip(nombre: string): boolean {
  return NOMBRE_CLIP.test(nombre);
}

/** Which step a folder is on, read off what is in it. */
export function pasoDe(input: { tienePlan: boolean; momentos: number; clips: number }): PasoClips {
  if (input.clips > 0) return "cortado";
  if (input.momentos > 0) return "para_cortar";
  return input.tienePlan ? "para_elegir" : "sin_transcripcion";
}

export const PASO_ETIQUETA: Record<PasoClips, string> = {
  sin_transcripcion: "falta transcribir",
  para_elegir: "falta elegir momentos",
  para_cortar: "listo para cortar",
  cortado: "cortado",
};

/* --------------------------------------------------------------- trabajo --- */

/** One video folder as the listing sees it. */
export type Trabajo = {
  slug: string;
  paso: PasoClips;
  momentos: Momento[];
  clips: string[];
  /** ISO timestamp of the most recent change in the folder. */
  actualizado: string | null;
};

/** Why a plan could not be read, with the path, so the screen can say both. */
export type PlanRoto = { ruta: string; detalle: string };

/** The callout catalog as the editor offers it: the words, and the default for clips. */
export type CatalogoLlamados = { palabras: string[]; porDefecto: string | null; problema: string | null };

/** Everything the editor of one video needs, in one poll. */
export type EstadoTrabajo = {
  slug: string;
  paso: PasoClips;
  plan: PlanClips | null;
  /** mtime of momentos.json in ISO. What a later write has to still match. */
  visto: string | null;
  planRoto: PlanRoto | null;
  progreso: ProgresoClips | null;
  montaje: Montaje | null;
  /** Numbered .mp4 files actually on disk, sorted. */
  clips: string[];
  /** The video the plan points at, verbatim. */
  fuente: string | null;
  fuenteExiste: boolean;
  ffmpeg: { conectada: boolean; detalle: string; remedio: string | null } | null;
  /** A pipeline run of this video going on right now. `numero` is the one clip being redone, or null. */
  jobCorriendo: { id: string; capacidad: string | null; desde: string; numero: number | null } | null;
  llamados: CatalogoLlamados;
};

/* --------------------------------------------------------------- errores --- */

/** Why a file did not parse, in lines a person can act on. */
export function porQueNoParsea(error: unknown): string {
  if (error instanceof ZodError) {
    return error.issues.map((i) => `${i.path.join(".") || "(raíz)"}: ${i.message}`).join("\n");
  }
  return error instanceof Error ? error.message : String(error);
}

/* ------------------------------------------------------------ aritmética --- */

/** Absent `incluido` means included, so this counts what montar.py would cut. */
export function cuentaIncluidos(momentos: Momento[]): number {
  return momentos.filter((m) => m.incluido !== false).length;
}

/**
 * The plan with the adjustments applied, as a new object. Moments nobody
 * touched keep every key, modelled or not. Writes are canonical: a value that
 * means "the default" removes the key (`incluido: true`, `velocidad: null`,
 * `llamado: null`, `marca_agua: true`, an empty link), so two plans that render
 * the same clip look the same on disk.
 */
export function aplicarAjustes(plan: PlanClips, ajustes: AjusteMomento[], opciones?: AjusteOpciones): PlanClips {
  const porIndice = new Map(ajustes.map((a) => [a.indice, a]));
  const { opciones: previas, ...resto } = plan;
  const fusionadas = opciones ? fusionarOpciones(previas, opciones) : previas;
  return {
    ...resto,
    ...(fusionadas !== undefined ? { opciones: fusionadas } : {}),
    momentos: plan.momentos.map((momento, indice) => {
      const ajuste = porIndice.get(indice);
      if (!ajuste) return momento;
      const siguiente: Momento = { ...momento };
      if (ajuste.titulo !== undefined) siguiente.titulo = ajuste.titulo;
      if (ajuste.incluido === true) delete siguiente.incluido;
      else if (ajuste.incluido === false) siguiente.incluido = false;
      if (ajuste.velocidad === null) delete siguiente.velocidad;
      else if (ajuste.velocidad !== undefined) siguiente.velocidad = ajuste.velocidad;
      if (ajuste.llamado === null) delete siguiente.llamado;
      else if (ajuste.llamado !== undefined) siguiente.llamado = ajuste.llamado;
      if (ajuste.marca_agua === true) delete siguiente.marca_agua;
      else if (ajuste.marca_agua === false) siguiente.marca_agua = false;
      return siguiente;
    }),
  };
}

function fusionarOpciones(previas: Opciones | undefined, cambios: AjusteOpciones): Opciones | undefined {
  const fusion: Record<string, unknown> = { ...previas };
  for (const [clave, valor] of Object.entries(cambios)) {
    if (valor === undefined) continue;
    if (valor === null || (typeof valor === "string" && clave === "video_youtube" && valor.trim() === "")) {
      delete fusion[clave];
    } else {
      fusion[clave] = typeof valor === "string" && clave === "video_youtube" ? valor.trim() : valor;
    }
  }
  return Object.keys(fusion).length > 0 ? OpcionesSchema.parse(fusion) : undefined;
}

/* ------------------------------------------------------------ al día --- */

export type EstadoRender = "al_dia" | "desactualizado" | "sin_datos";

type Registro = Record<string, unknown>;

/**
 * What montar.py renders out of one moment and the video's options, resolved
 * the way it resolves them, so a change only counts when it would change the
 * file. A default and an absent key resolve to the same value.
 */
function entradasDelRender(momento: Registro, opciones: Registro): Registro {
  const tramos = Array.isArray(momento["tramos"]) && momento["tramos"].length > 0 ? momento["tramos"] : null;
  const conLlamado = momento["llamado"] !== false;
  const conMiniatura = momento["miniatura"] === true;
  const link = typeof opciones["video_youtube"] === "string" ? idDeYoutube(opciones["video_youtube"]) : null;
  return {
    incluido: momento["incluido"] !== false,
    titulo: momento["titulo"] ?? null,
    rangos: tramos ?? [[momento["inicio"] ?? null, momento["fin"] ?? null]],
    velocidad: momento["velocidad"] ?? opciones["velocidad"] ?? VELOCIDAD_POR_DEFECTO,
    retraso_imagen: opciones["retraso_imagen"] ?? 0,
    titulo_arriba: opciones["titulo_arriba"] ?? null,
    titulo_estilo: opciones["titulo_estilo"] ?? null,
    titulo_resaltar: momento["titulo_resaltar"] ?? null,
    llamado: conLlamado ? { palabra: momento["llamado"] ?? null, frase: momento["frase"] ?? null, segundos: opciones["cta_segundos"] ?? CTA_SEGUNDOS } : false,
    miniatura: conMiniatura ? { video: link, segundos: opciones["placa_segundos"] ?? PLACA_SEGUNDOS } : false,
    marca_agua: momento["marca_agua"] !== false,
    saturacion: momento["saturacion"] ?? 1,
    tarjetas: momento["tarjetas"] ?? null,
    correcciones: momento["correcciones"] ?? null,
  };
}

/** Deep equality over JSON values. Key order does not matter; a missing key equals `undefined`. */
function iguales(a: unknown, b: unknown): boolean {
  if (a === b) return true;
  if (Array.isArray(a) || Array.isArray(b)) {
    return Array.isArray(a) && Array.isArray(b) && a.length === b.length && a.every((v, i) => iguales(v, b[i]));
  }
  if (typeof a !== "object" || typeof b !== "object" || a === null || b === null) return false;
  const ra = a as Registro;
  const rb = b as Registro;
  const claves = new Set([...Object.keys(ra), ...Object.keys(rb)]);
  for (const clave of claves) {
    if (!iguales(ra[clave], rb[clave])) return false;
  }
  return true;
}

/**
 * Whether a rendered clip still answers to the plan as it is now: the snapshot
 * montar.py left in `origen` against the current moment and options.
 * "sin_datos" when there is nothing to compare, which is not "al día".
 */
export function estadoDelRender(
  momento: Momento | null | undefined,
  opciones: Opciones | undefined,
  clip: MontajeClip | null | undefined,
): EstadoRender {
  if (!momento || !clip?.origen) return "sin_datos";
  const antes = entradasDelRender(clip.origen.momento, clip.origen.opciones);
  const ahora = entradasDelRender(momento, opciones ?? {});
  return iguales(antes, ahora) ? "al_dia" : "desactualizado";
}

/* ------------------------------------------------------ lista efectiva --- */

/** One clip as the screen should list it: its place in the plan, its render, its file. */
export type ClipEfectivo = {
  /** 1-based position in the plan, the same as `MontajeClip.numero` and the file's prefix. */
  numero: number;
  archivo: string;
  momento: Momento | null;
  /** Null only when montaje.json is missing or unreadable. */
  montaje: MontajeClip | null;
};

/**
 * The clips worth showing, in plan order: each moment's entry in the montage,
 * kept only when its file is on disk. A numbered .mp4 that no entry names is a
 * leftover of an older plan and is left out. Without a readable montage, the
 * disk listing as it is.
 */
export function clipsEfectivos(input: { plan: PlanClips | null; montaje: Montaje | null; archivos: string[] }): ClipEfectivo[] {
  const { plan, montaje } = input;
  const archivos = input.archivos.filter(esClip);

  if (montaje === null) {
    return [...archivos]
      .sort((a, b) => a.localeCompare(b))
      .map((archivo) => {
        const numero = Number.parseInt(archivo.slice(0, 2), 10);
        return { numero, archivo, momento: plan?.momentos[numero - 1] ?? null, montaje: null };
      });
  }

  const enDisco = new Set(archivos);
  const porNumero = new Map(montaje.clips.map((clip) => [clip.numero, clip]));
  const numeros = plan ? plan.momentos.map((_, indice) => indice + 1) : [...porNumero.keys()].sort((a, b) => a - b);

  const clips: ClipEfectivo[] = [];
  for (const numero of numeros) {
    const entrada = porNumero.get(numero);
    if (!entrada || !enDisco.has(entrada.archivo)) continue;
    clips.push({ numero, archivo: entrada.archivo, momento: plan?.momentos[numero - 1] ?? null, montaje: entrada });
  }
  return clips;
}
