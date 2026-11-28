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
import {
  duracionDeTranscripcion,
  explicarSinMomentos,
  instruccionesDeEleccion,
  pedidoDeEleccion,
  pelarJson,
  reglasDeClips,
} from "../lib/modulos/clips.pipeline";
import { HISTORIAL_MAXIMO, conHistorial, veredictoVigente } from "../lib/modulos/curar";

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

test("un veredicto nuevo no pierde la nota del anterior: pasa al historial", () => {
  const base = { slug: "v1", archivo: "01.mp4" };
  const rechazo = { ...base, veredicto: "rechazado" as const, nota: "el título es largo", decididoEn: "2026-11-20T10:00:00Z", huella: "h1" };
  const aprobacion = { ...base, veredicto: "aprobado" as const, nota: "", decididoEn: "2026-11-21T10:00:00Z", huella: "h2" };
  assert.deepEqual(conHistorial(null, aprobacion), aprobacion);
  const segunda = conHistorial(rechazo, aprobacion);
  assert.deepEqual(segunda.historial, [{ veredicto: "rechazado", nota: "el título es largo", decididoEn: "2026-11-20T10:00:00Z", huella: "h1" }]);
  assert.equal(segunda.nota, "");
  // The same decision repeated on the same render is not history; the history already there stays.
  assert.deepEqual(conHistorial(segunda, { ...aprobacion, decididoEn: "2026-11-22T10:00:00Z" }).historial, segunda.historial);
  // A pending verdict without a note said nothing; a history sent by the client is ignored.
  const pendiente = { ...base, veredicto: "pendiente" as const, nota: "", decididoEn: "" };
  const falsa = [{ veredicto: "aprobado" as const, nota: "inventada", decididoEn: "" }];
  assert.equal(conHistorial(pendiente, { ...aprobacion, historial: falsa }).historial, undefined);
  let actual = conHistorial(null, rechazo);
  for (let i = 0; i < HISTORIAL_MAXIMO + 5; i++) {
    actual = conHistorial(actual, { ...rechazo, nota: `nota ${i}`, decididoEn: `2026-11-2${i % 10}` });
  }
  assert.equal(actual.historial?.length, HISTORIAL_MAXIMO);
});

test("la elección lee la skill sacar-clips entera, sin el frontmatter", () => {
  const skill = readFileSync(path.resolve(import.meta.dirname, "..", "..", ".claude", "skills", "sacar-clips", "SKILL.md"), "utf8");
  const cuerpo = instruccionesDeEleccion(skill);
  assert.match(cuerpo, /^# Sacar clips/);
  assert.doesNotMatch(cuerpo, /^name: sacar-clips/m);
  for (const seccion of ["### Qué se aprueba", "### Qué se rechaza", "### Las dos pruebas", "### Cuántos", "### Sé duro"]) {
    assert.ok(cuerpo.includes(seccion), seccion);
  }
  assert.throws(() => instruccionesDeEleccion("# otra cosa\n### Qué se aprueba\n"), /falta ### Qué se rechaza, ### Cuántos/);
});

test("el pedido de la elección lleva la skill, las reglas, el largo y la nota", () => {
  const transcripcion = "[0.0s -> 22.0s] Primera frase.\n[82.7s -> 90.0s] Última frase.";
  assert.equal(duracionDeTranscripcion(transcripcion), 90);
  assert.equal(duracionDeTranscripcion("sin tiempos"), null);
  const pedido = pedidoDeEleccion({ skill: "# Sacar clips\n### Cuántos", reglas: ["[clips] Corto."], transcripcion, duracion: 90 });
  assert.match(pedido, /=== sacar-clips ===\n# Sacar clips\n### Cuántos\n=== fin de sacar-clips ===/);
  assert.match(pedido, /- \[clips\] Corto\./);
  assert.match(pedido, /La grabación dura 1,5 minutos\./);
  assert.match(pedido, /"nota"/);
  assert.ok(pedido.endsWith(transcripcion));
  assert.doesNotMatch(pedidoDeEleccion({ skill: "x", reglas: [], transcripcion: "t", duracion: null }), /Reglas de la persona|La grabación dura/);
});

test("una elección sin momentos se explica, y sugiere una grabación más larga si es corta", () => {
  assert.equal(explicarSinMomentos(null, 1200), "Ningún momento de este video se sostiene solo.");
  const corta = explicarSinMomentos("Todo es motivacional.", 90);
  assert.match(corta, /Todo es motivacional\./);
  assert.match(corta, /dura 1,5 minutos/);
  assert.match(corta, /de 8 a 10 minutos/);
  assert.equal(explicarSinMomentos(null, null), "Ningún momento de este video se sostiene solo.");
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
