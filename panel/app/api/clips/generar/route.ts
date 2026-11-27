import { NextResponse } from "next/server";
import { z } from "zod";

import { anotarCorrida } from "@/lib/bitacora";
import { completeJob, createJob, failJob, trackLive } from "@/lib/jobs";
import { VideoYoutubeSchema, porQueNoParsea } from "@/lib/modulos/clips";
import { correrPipeline } from "@/lib/modulos/clips.pipeline";
import { jobCorriendoPara, leerPlan, leerProgreso, listarVideosFuente, rutaSlug } from "@/lib/modulos/clips.repo";
import { repoPath } from "@/lib/paths";

export const runtime = "nodejs";

/**
 * POST /api/clips/generar { slug, video?, reanalizar?, numero?, videoYoutube? }
 *
 * Turns a recording into clips. Fire-and-forget: the client gets a job id and
 * polls `/api/clips/estado`, which reads the progress file the pipeline
 * writes. One run per video at a time: two runs over the same folder would
 * both write momentos.json, montaje.json and the same .mp4 files.
 */

const PedidoSchema = z
  .object({
    slug: z.string().min(1).max(120),
    /** Only needed the first time: after that the plan already names the video. */
    video: z.string().min(1).optional(),
    /** Throws away the current plan and chooses again. Off by default. */
    reanalizar: z.boolean().optional(),
    /** Redo only this clip, 1-based as `montaje.numero`. Absent: every included clip. */
    numero: z.number().int().min(1).max(50).optional(),
    /** The full video's link, typed at launch. Goes into the plan's `opciones`. */
    videoYoutube: VideoYoutubeSchema.optional(),
  })
  .refine((p) => !(p.numero !== undefined && p.reanalizar === true), {
    message: "Rehacer un clip y volver a elegir los momentos no van en la misma corrida.",
  });

/** How long a progress file saying `corriendo` is believed without a job behind it. */
const PROGRESO_VIGENTE_MS = 5 * 60 * 1000;

export async function POST(request: Request): Promise<NextResponse> {
  let cuerpo: unknown;
  try {
    cuerpo = await request.json();
  } catch (error) {
    return NextResponse.json({ error: `El cuerpo tiene que ser JSON: ${(error as Error).message}` }, { status: 400 });
  }

  const lectura = PedidoSchema.safeParse(cuerpo);
  if (!lectura.success) {
    return NextResponse.json({ error: "Datos inválidos.", detalle: lectura.error.issues.map((i) => i.message) }, { status: 400 });
  }
  const pedido = lectura.data;

  if (!rutaSlug(pedido.slug)) {
    return NextResponse.json({ error: "Ese nombre de video no es válido: solo letras, números, punto, guion y guion bajo." }, { status: 400 });
  }

  const [corriendo, progreso] = await Promise.all([jobCorriendoPara(pedido.slug), leerProgreso(pedido.slug)]);
  if (corriendo) {
    const que = corriendo.numero !== null ? `se está rehaciendo el clip ${corriendo.numero}` : "hay una corrida en marcha";
    return NextResponse.json({ error: `Para este video ya ${que}. Esperá a que termine.`, jobId: corriendo.id }, { status: 409 });
  }
  if (progreso?.estado === "corriendo" && Date.now() - Date.parse(progreso.actualizado) < PROGRESO_VIGENTE_MS) {
    return NextResponse.json(
      { error: "Hay un montaje en marcha para este video, lanzado desde afuera del panel. Esperá a que termine." },
      { status: 409 },
    );
  }

  if (pedido.numero !== undefined) {
    let momentos: number;
    try {
      const leido = await leerPlan(pedido.slug);
      if (!leido) {
        return NextResponse.json({ error: `Este video no tiene plan todavía: no hay un clip ${pedido.numero} para rehacer.` }, { status: 409 });
      }
      momentos = leido.plan.momentos.length;
    } catch (error) {
      return NextResponse.json({ error: `El plan de este video no se puede leer: ${porQueNoParsea(error)}` }, { status: 409 });
    }
    if (pedido.numero > momentos) {
      return NextResponse.json({ error: `El plan tiene ${momentos} momentos: no hay un clip ${pedido.numero}.` }, { status: 400 });
    }
  }

  // The recordings live outside the repository on purpose, so they cannot be
  // checked by prefix: the video has to be one the panel itself offers.
  if (pedido.video) {
    const { videos } = await listarVideosFuente();
    if (!videos.includes(pedido.video)) {
      return NextResponse.json({ error: "Ese video no está en las carpetas de grabaciones de config.json." }, { status: 404 });
    }
  }

  const videoYoutube = pedido.videoYoutube?.trim() || undefined;
  const job = await createJob("clips.pipeline", {
    slug: pedido.slug,
    capacidad: "generar-clips",
    ...(pedido.numero !== undefined ? { numero: pedido.numero } : {}),
  });
  const controller = new AbortController();
  trackLive(job.id, controller);

  const prompt = pedido.numero !== undefined ? `Rehacer el clip ${pedido.numero} de ${pedido.slug}` : `Generar los clips de ${pedido.slug}`;
  const empezado = Date.now();
  const anotar = (resultado: "ok" | "error", detalle: string) =>
    anotarCorrida({
      jobId: job.id,
      origen: "panel",
      capacidad: "generar-clips",
      cwd: repoPath(),
      prompt,
      resultado,
      durationMs: Date.now() - empezado,
      detalle,
    });

  correrPipeline({
    slug: pedido.slug,
    video: pedido.video,
    reanalizar: pedido.reanalizar,
    numero: pedido.numero,
    videoYoutube,
    signal: controller.signal,
  })
    .then(async (resultado) => {
      await completeJob(job.id, { output: resultado.resumen, durationMs: Date.now() - empezado });
      await anotar("ok", resultado.resumen);
    })
    .catch(async (error: unknown) => {
      const mensaje = error instanceof Error ? error.message : "Error desconocido.";
      console.error(`[clips] la corrida ${job.id} de ${pedido.slug} falló: ${mensaje}`);
      await failJob(job.id, mensaje, "pipeline");
      await anotar("error", mensaje);
    });

  return NextResponse.json({ jobId: job.id }, { status: 202 });
}
