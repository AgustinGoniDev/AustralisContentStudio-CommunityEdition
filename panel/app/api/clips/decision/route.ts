import { stat } from "node:fs/promises";
import { NextResponse } from "next/server";
import { estadoDb } from "@/lib/db";
import { rutaClip } from "@/lib/modulos/clips.repo";
import { DecisionClipSchema, idDecision } from "@/lib/modulos/curar";
import { decisionesClips, huellaDelRender } from "@/lib/modulos/curar.repo";

export const runtime = "nodejs";

/**
 * POST /api/clips/decision  { slug, archivo, veredicto, nota? }
 *
 * The verdict is recorded against a clip that actually exists on disk, and
 * bound to the render it judged: the `huella` montar.py wrote for that file is
 * read from montaje.json here, on the server. A `huella` sent by the client is
 * ignored: it could only repeat what the screen was shown.
 */
export async function POST(request: Request): Promise<Response> {
  const db = estadoDb();
  if (db.estado !== "conectada") return NextResponse.json({ error: db.detalle }, { status: 503 });

  let body: unknown;
  try {
    body = await request.json();
  } catch (error) {
    return NextResponse.json({ error: `El cuerpo tiene que ser JSON: ${(error as Error).message}` }, { status: 400 });
  }

  const lectura = DecisionClipSchema.safeParse({ ...(typeof body === "object" && body !== null ? body : {}), decididoEn: new Date().toISOString() });
  if (!lectura.success) {
    return NextResponse.json(
      { error: "Datos inválidos.", detalle: lectura.error.issues.map((i) => `${i.path.join(".")}: ${i.message}`) },
      { status: 400 },
    );
  }
  const { huella: _delCliente, ...pedido } = lectura.data;

  const ruta = rutaClip(pedido.slug, pedido.archivo);
  if (!ruta) return NextResponse.json({ error: "Ese clip no existe." }, { status: 404 });
  try {
    if (!(await stat(ruta)).isFile()) return NextResponse.json({ error: "Ese clip no existe." }, { status: 404 });
  } catch (error) {
    if ((error as NodeJS.ErrnoException).code === "ENOENT") return NextResponse.json({ error: "Ese clip no existe." }, { status: 404 });
    throw error;
  }

  const huella = await huellaDelRender(pedido.slug, pedido.archivo);
  const data = huella !== null ? { ...pedido, huella } : pedido;
  const doc = await decisionesClips.guardar(idDecision(data.slug, data.archivo), data);
  return NextResponse.json(doc, { status: 201 });
}
