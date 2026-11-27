import { NextResponse } from "next/server";
import { leerCalendario } from "@/lib/modulos/calendario.repo";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

/** The longest range one request reads: GoHighLevel returns at most 100 posts per call. */
const MAXIMO_DIAS = 62;

/**
 * GET /api/calendario?desde=<ISO>&hasta=<ISO>
 *
 * The posts of GoHighLevel's Social Planner in the range, next to the
 * networks this panel sent or is sending.
 */
export async function GET(request: Request): Promise<Response> {
  const url = new URL(request.url);
  const desde = new Date(url.searchParams.get("desde") ?? "");
  const hasta = new Date(url.searchParams.get("hasta") ?? "");
  if (Number.isNaN(desde.getTime()) || Number.isNaN(hasta.getTime()) || hasta <= desde) {
    return NextResponse.json({ error: "Hacen falta `desde` y `hasta` como fechas ISO, con `hasta` después de `desde`." }, { status: 400 });
  }
  if (hasta.getTime() - desde.getTime() > MAXIMO_DIAS * 86_400_000) {
    return NextResponse.json({ error: `El rango no puede pasar de ${MAXIMO_DIAS} días.` }, { status: 400 });
  }
  return NextResponse.json(await leerCalendario(desde, hasta));
}
