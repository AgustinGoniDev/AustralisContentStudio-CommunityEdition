import { NextResponse } from "next/server";
import { AjustarPlanSchema, aplicarAjustes, porQueNoParsea } from "@/lib/modulos/clips";
import { escribirPlan, leerPlan } from "@/lib/modulos/clips.repo";

export const runtime = "nodejs";

/**
 * POST /api/clips/plan
 *   { slug, visto, ajustes?: [{ indice, titulo?, incluido?, velocidad?, llamado?, marca_agua? }], opciones? }
 *
 * Edits what montar.py reads out of the plan: per moment its title, its own
 * speed, its callout, its watermark and whether it gets cut; per video the
 * options the panel cannot pass as flags. Under the optimistic lock of
 * `visto`: a plan rewritten underneath answers 409 instead of being erased.
 *
 * No database check: the plan is a file, and cutting clips needs no database.
 */
export async function POST(request: Request): Promise<Response> {
  let body: unknown;
  try {
    body = await request.json();
  } catch (error) {
    return NextResponse.json({ error: `El cuerpo tiene que ser JSON: ${(error as Error).message}` }, { status: 400 });
  }

  const lectura = AjustarPlanSchema.safeParse(body);
  if (!lectura.success) {
    return NextResponse.json(
      { error: "Datos inválidos.", detalle: lectura.error.issues.map((i) => `${i.path.join(".")}: ${i.message}`) },
      { status: 400 },
    );
  }
  const { slug, visto, ajustes, opciones } = lectura.data;

  let leido: Awaited<ReturnType<typeof leerPlan>>;
  try {
    leido = await leerPlan(slug);
  } catch (error) {
    // The file is there and does not parse: writing over it would erase whatever is in it.
    return NextResponse.json({ error: `El plan está mal formado y no lo voy a sobrescribir: ${porQueNoParsea(error)}` }, { status: 409 });
  }
  if (!leido) return NextResponse.json({ error: "Ese video no tiene un plan todavía." }, { status: 404 });

  if (ajustes.some((a) => a.indice >= leido.plan.momentos.length)) {
    return NextResponse.json({ error: "El plan cambió abajo: tiene menos momentos que los que estabas editando. Recargá." }, { status: 409 });
  }

  const resultado = await escribirPlan(slug, aplicarAjustes(leido.plan, ajustes, opciones), visto);
  if (resultado === "no_existe") return NextResponse.json({ error: "Ese video no tiene un plan todavía." }, { status: 404 });
  if (resultado === "cambio") {
    return NextResponse.json(
      { error: "El plan cambió abajo mientras editabas: lo reescribió otra corrida o alguien a mano. Recargá para ver lo que hay ahora." },
      { status: 409 },
    );
  }

  const despues = await leerPlan(slug);
  return NextResponse.json({ plan: despues?.plan ?? null, visto: despues?.visto ?? null });
}
