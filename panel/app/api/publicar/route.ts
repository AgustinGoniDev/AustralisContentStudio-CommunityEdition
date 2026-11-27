import { NextResponse } from "next/server";
import { anotarCorrida } from "@/lib/bitacora";
import { estadoDb } from "@/lib/db";
import { PublicarClipSchema } from "@/lib/modulos/publicar";
import { ErrorPublicar, liberarSalida, publicarClip } from "@/lib/modulos/publicar.ghl";
import { leerEstadoPublicar } from "@/lib/modulos/publicar.repo";
import { repoPath } from "@/lib/paths";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

/**
 *   GET    /api/publicar                     -> the approved clips, their networks and what GoHighLevel needs
 *   POST   /api/publicar { slug, numeroClip, destinos, cuando }  -> publish or schedule (publicar.ghl.ts)
 *   DELETE /api/publicar?id=clip:<slug>:<n>@<red>             -> free a network in «revisar»
 *
 * The POST answers 4xx when it refused before anything went out, and 200 with
 * one result per network once something was reserved.
 */

function respuestaDeError(error: unknown): Response {
  if (error instanceof ErrorPublicar) {
    return NextResponse.json({ error: error.message, detalle: error.detalle ?? null, red: error.red }, { status: error.status });
  }
  console.error(`[publicar] ${(error as Error).stack ?? String(error)}`);
  return NextResponse.json({ error: (error as Error).message }, { status: 500 });
}

export async function GET(): Promise<Response> {
  return NextResponse.json(await leerEstadoPublicar());
}

export async function POST(request: Request): Promise<Response> {
  const db = estadoDb();
  if (db.estado !== "conectada") return NextResponse.json({ error: db.detalle }, { status: 503 });

  let body: unknown;
  try {
    body = await request.json();
  } catch (error) {
    return NextResponse.json({ error: `El cuerpo tiene que ser JSON: ${(error as Error).message}` }, { status: 400 });
  }
  const lectura = PublicarClipSchema.safeParse(body);
  if (!lectura.success) {
    return NextResponse.json(
      { error: "Datos inválidos.", detalle: lectura.error.issues.map((i) => `${i.path.join(".")}: ${i.message}`).join(" · ") },
      { status: 400 },
    );
  }

  const empezado = Date.now();
  try {
    const respuesta = await publicarClip(lectura.data);
    await anotarCorrida({
      jobId: respuesta.piezaId,
      origen: "panel",
      capacidad: "publicar-clip",
      cwd: repoPath(),
      prompt: `Publicar ${respuesta.piezaId} en ${respuesta.resultados.map((r) => r.red).join(", ")}`,
      resultado: respuesta.resultados.every((r) => r.ok) ? "ok" : "error",
      durationMs: Date.now() - empezado,
      detalle: respuesta.resultados.map((r) => `${r.red}: ${r.estado}`).join("; "),
    });
    return NextResponse.json(respuesta);
  } catch (error) {
    return respuestaDeError(error);
  }
}

export async function DELETE(request: Request): Promise<Response> {
  const id = new URL(request.url).searchParams.get("id") ?? "";
  try {
    await liberarSalida(id);
    return NextResponse.json({ liberada: id });
  } catch (error) {
    return respuestaDeError(error);
  }
}
