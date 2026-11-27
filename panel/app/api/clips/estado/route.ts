import { NextResponse } from "next/server";
import { leerTrabajo } from "@/lib/modulos/clips.repo";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

/**
 * GET /api/clips/estado?slug=
 *
 * The whole state of one video in one answer: the plan and the mtime it was
 * read at, the progress file, the montage, the clips on disk and whether the
 * source video is on this machine. The editor polls it -- every two seconds
 * while a run is on, far less often at rest -- because the panel, montar.py
 * and a person in a terminal all write into that folder.
 */
export async function GET(request: Request): Promise<Response> {
  const slug = new URL(request.url).searchParams.get("slug") ?? "";
  if (!slug) return NextResponse.json({ error: "Falta el slug." }, { status: 400 });
  const trabajo = await leerTrabajo(slug);
  if (!trabajo) return NextResponse.json({ error: "No existe ese video." }, { status: 404 });
  return NextResponse.json(trabajo);
}
