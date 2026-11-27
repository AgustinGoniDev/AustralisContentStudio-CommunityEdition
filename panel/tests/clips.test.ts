import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import path from "node:path";
import { test } from "node:test";

import {
  aplicarAjustes,
  clipsEfectivos,
  estadoDelRender,
  idDeYoutube,
  type MontajeClip,
  type PlanClips,
} from "../lib/modulos/clips";
import { pelarJson, reglasDeClips, seccionDeCriterios } from "../lib/modulos/clips.pipeline";
import { veredictoVigente } from "../lib/modulos/curar";

/** The pure half of the clips modules, against the fields montar.py reads. */

const plan: PlanClips = {
  video: "fuente.mp4",
  slug: "prueba",
  opciones: { velocidad: 1.1, cta_segundos: 3.5, placa_segundos: 3 },
  momentos: [
    { inicio: 0, fin: 30, titulo: "Uno", marca_agua: true, frase_propia: "se conserva" },
    { inicio: 40, fin: 70, titulo: "Dos", llamado: false },
  ],
};

test("aplicarAjustes escribe en forma canónica y conserva lo que no modela", () => {
  const nuevo = aplicarAjustes(plan, [
    { indice: 0, llamado: "VIDEO", marca_agua: true, velocidad: 1.25 },
    { indice: 1, llamado: null, marca_agua: false, incluido: false },
  ]);
  assert.equal(nuevo.momentos[0]?.llamado, "VIDEO");
  assert.equal("marca_agua" in (nuevo.momentos[0] ?? {}), false, "marca_agua: true es el valor por omisión");
  assert.equal(nuevo.momentos[0]?.["frase_propia"], "se conserva");
  assert.equal("llamado" in (nuevo.momentos[1] ?? {}), false, "llamado: null vuelve al del catálogo");
  assert.equal(nuevo.momentos[1]?.marca_agua, false);
  assert.equal(nuevo.momentos[1]?.incluido, false);
  const conLink = aplicarAjustes(plan, [], { video_youtube: " https://youtu.be/AbC123xyz_- ", retraso_imagen: null });
  assert.equal(conLink.opciones?.video_youtube, "https://youtu.be/AbC123xyz_-");
  const sinLink = aplicarAjustes(conLink, [], { video_youtube: "" });
  assert.equal(sinLink.opciones?.video_youtube, undefined);
});

test("estadoDelRender compara lo que montar.py quema, con sus valores por omisión", () => {
  const momento = plan.momentos[0];
  assert.ok(momento);
  const clip: MontajeClip = {
    numero: 1,
    titulo: "Uno",
    archivo: "01-uno.mp4",
    inicio: 0,
    fin: 30,
    duracion: 27,
    silencio_sacado: 3,
    // montar.py writes the values it resolved into the snapshot.
    origen: { momento: { ...momento }, opciones: { velocidad: 1.1, cta_segundos: 3.5, placa_segundos: 3 } },
  };
  assert.equal(estadoDelRender(momento, undefined, clip), "al_dia", "un valor por omisión ausente es igual al escrito");
  assert.equal(estadoDelRender({ ...momento, titulo: "Otro" }, plan.opciones, clip), "desactualizado");
  assert.equal(estadoDelRender({ ...momento, llamado: false }, plan.opciones, clip), "desactualizado");
  assert.equal(estadoDelRender({ ...momento, razon: "otra razón" }, plan.opciones, clip), "al_dia");
  assert.equal(estadoDelRender(momento, plan.opciones, { ...clip, origen: undefined }), "sin_datos");
});

test("clipsEfectivos deja afuera un .mp4 que el montaje no nombra", () => {
  const clips = clipsEfectivos({
    plan,
    montaje: { video: "f", clips: [{ numero: 1, titulo: "Uno", archivo: "01-uno.mp4", inicio: 0, fin: 30, duracion: 27, silencio_sacado: 3 }] },
    archivos: ["01-uno.mp4", "02-viejo.mp4", "fuente.mp4"],
  });
  assert.deepEqual(clips.map((c) => c.archivo), ["01-uno.mp4"]);
});

test("un veredicto vale para el render que juzgó", () => {
  assert.deepEqual(veredictoVigente({ veredicto: "aprobado", huella: "h1" }, "h1"), { veredicto: "aprobado", antes: null });
  assert.deepEqual(veredictoVigente({ veredicto: "aprobado", huella: "h1" }, "h2"), { veredicto: "pendiente", antes: "aprobado" });
  assert.deepEqual(veredictoVigente(undefined, "h1"), { veredicto: "pendiente", antes: null });
});

test("los criterios salen de la skill sacar-clips del repositorio", () => {
  const skill = readFileSync(path.resolve(import.meta.dirname, "..", "..", ".claude", "skills", "sacar-clips", "SKILL.md"), "utf8");
  const criterios = seccionDeCriterios(skill);
  assert.match(criterios, /^### Qué se aprueba/);
  assert.match(criterios, /### Cuántos/);
  assert.doesNotMatch(criterios, /transcripción fina/);
  assert.throws(() => seccionDeCriterios("# otra cosa"), /cambiaron los títulos/);
});

test("las reglas de clips salen de brand/reglas.md, sin los comentarios", () => {
  const texto = "# Reglas\n<!--\n- [clips] de ejemplo\n-->\n- [clips] El título nunca pasa de seis palabras.\n- [todo] Nunca nombrar a un cliente.\n- [email] No aplica.\n";
  assert.deepEqual(reglasDeClips(texto), ["[clips] El título nunca pasa de seis palabras.", "[todo] Nunca nombrar a un cliente."]);
});

test("pelarJson saca la cerca de código e idDeYoutube lee los tres formatos", () => {
  assert.equal(pelarJson('```json\n{"momentos":[]}\n```'), '{"momentos":[]}');
  assert.equal(idDeYoutube("youtu.be/AbC123xyz_-?si=x"), "AbC123xyz_-");
  assert.equal(idDeYoutube("https://www.youtube.com/watch?v=AbC123xyz_-&t=3"), "AbC123xyz_-");
  assert.equal(idDeYoutube("https://youtube.com/shorts/AbC123xyz_-"), "AbC123xyz_-");
  assert.equal(idDeYoutube("https://ejemplo.com/AbC123xyz_-"), null);
});
