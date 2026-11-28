import assert from "node:assert/strict";
import { after, before, test } from "node:test";

import { POST } from "../app/api/clips/decision/route";
import { cerrarDb } from "../lib/db";
import { idDecision } from "../lib/modulos/curar";
import { decisionesClips } from "../lib/modulos/curar.repo";
import { ARCHIVO, HUELLA, SLUG, crearEstudio, escribirMontaje, type Estudio } from "./apoyo";

/**
 * The verdict route as the editor calls it: the note typed with a verdict is
 * stored, and judging the clip again keeps the earlier verdict and its note in
 * `historial`, which `tools/content/feedback.py clips` reads.
 */

let estudio: Estudio;

before(() => {
  estudio = crearEstudio();
});

after(() => {
  cerrarDb();
  estudio.limpiar();
});

function decidir(cuerpo: Record<string, unknown>): Promise<Response> {
  return POST(
    new Request("http://127.0.0.1/api/clips/decision", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(cuerpo),
    }),
  );
}

test("la nota del veredicto se guarda, y el veredicto siguiente la conserva en el historial", async () => {
  const rechazo = await decidir({ slug: SLUG, archivo: ARCHIVO, veredicto: "rechazado", nota: "arranca tarde", huella: "del-cliente" });
  assert.equal(rechazo.status, 201);
  const guardada = await decisionesClips.obtener(idDecision(SLUG, ARCHIVO));
  assert.equal(guardada?.nota, "arranca tarde");
  assert.equal(guardada?.huella, HUELLA, "la huella sale de montaje.json, no del pedido");

  escribirMontaje(estudio.raiz, "otra-huella");
  const aprobacion = await decidir({
    slug: SLUG,
    archivo: ARCHIVO,
    veredicto: "aprobado",
    nota: "",
    historial: [{ veredicto: "aprobado", nota: "inventada" }],
  });
  assert.equal(aprobacion.status, 201);
  const final = await decisionesClips.obtener(idDecision(SLUG, ARCHIVO));
  assert.equal(final?.veredicto, "aprobado");
  assert.equal(final?.huella, "otra-huella");
  assert.deepEqual(
    final?.historial?.map((d) => [d.veredicto, d.nota, d.huella]),
    [["rechazado", "arranca tarde", HUELLA]],
  );
  escribirMontaje(estudio.raiz, HUELLA);
});
