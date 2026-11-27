import assert from "node:assert/strict";
import { writeFileSync } from "node:fs";
import path from "node:path";
import { after, before, test } from "node:test";

import { cerrarDb } from "../lib/db";
import { armarCalendario, lunesDe } from "../lib/modulos/calendario";
import { leerCalendario } from "../lib/modulos/calendario.repo";
import { idSalida } from "../lib/modulos/publicar";
import { salidas } from "../lib/modulos/publicar.repo";
import { ARCHIVO, HUELLA, SLUG, configurarGhl, crearEstudio, falso, type Estudio } from "./apoyo";

/** The calendar from a simulated `social listar` answer, next to the panel's own rows. */

let estudio: Estudio;
const desde = new Date("2026-12-07T00:00:00Z");
const hasta = new Date("2026-12-14T00:00:00Z");

const RESPUESTA = {
  total: 3,
  posts: [
    { _id: "post-tiktok", platform: "tiktok", status: "scheduled", scheduleDate: "2026-12-09T21:30:00.000Z", summary: "Un clip" },
    { _id: "post-ajeno", platform: "instagram", status: "published", publishedAt: "2026-12-08T12:00:00.000Z", summary: "Desde GoHighLevel" },
    { _id: "post-fuera", platform: "youtube", status: "scheduled", scheduleDate: "2026-12-20T10:00:00.000Z", summary: "Fuera de rango" },
  ],
};

before(async () => {
  estudio = crearEstudio();
  const ruta = path.join(estudio.raiz, "listar.json");
  writeFileSync(ruta, JSON.stringify(RESPUESTA));
  falso({ listar: ruta });
  await salidas.guardar(idSalida(SLUG, 1, "tiktok"), {
    piezaId: `clip:${SLUG}:1`,
    red: "tiktok",
    estado: "programado",
    huella: HUELLA,
    archivo: ARCHIVO,
    texto: "Un clip",
    fecha: "2026-12-09T21:30:00.000Z",
    ghlPostId: "post-tiktok",
    decididoEn: "2026-12-01T10:00:00.000Z",
  });
  await salidas.guardar(idSalida(SLUG, 1, "youtube"), {
    piezaId: `clip:${SLUG}:1`,
    red: "youtube",
    estado: "revisar",
    huella: HUELLA,
    archivo: ARCHIVO,
    texto: "Un clip",
    fecha: "2026-12-10T15:00:00.000Z",
    decididoEn: "2026-12-01T10:00:00.000Z",
  });
});

after(() => {
  cerrarDb();
  estudio.limpiar();
});

test("dibuja los posts de GoHighLevel del rango, con el clip de los que mandó el panel", async () => {
  const lectura = await leerCalendario(desde, hasta);
  assert.equal(lectura.sinGhl, null);
  assert.deepEqual(
    lectura.items.map((i) => [i.id, i.red, i.estado, i.clip?.numeroClip ?? null, i.soloLocal]),
    [
      ["post-ajeno", "Instagram", "published", null, false],
      ["post-tiktok", "TikTok", "scheduled", 1, false],
      [idSalida(SLUG, 1, "youtube"), "YouTube Shorts", "revisar", 1, true],
    ],
  );
});

test("sin GoHighLevel muestra lo del panel y dice qué falta", async () => {
  configurarGhl(false);
  try {
    const lectura = await leerCalendario(desde, hasta);
    assert.equal(lectura.sinGhl?.tipo, "falta_configurar");
    assert.match(lectura.sinGhl?.detalle ?? "", /GHL_API_KEY/);
    assert.equal(lectura.items.every((i) => i.soloLocal), true);
    assert.equal(lectura.items.length, 2);
  } finally {
    configurarGhl(true);
  }
});

test("armarCalendario acepta fechas en milisegundos y ordena por fecha", () => {
  const items = armarCalendario(
    [
      { _id: "b", platform: "tiktok", status: "scheduled", scheduleDate: Date.parse("2026-12-11T10:00:00Z") },
      { _id: "a", platform: "youtube", status: "published", publishedAt: "2026-12-07T09:00:00Z" },
      { _id: "sin-fecha", platform: "youtube", status: "draft" },
    ],
    [],
    desde,
    hasta,
  );
  assert.deepEqual(items.map((i) => i.id), ["a", "b"]);
});

test("lunesDe da el lunes de la semana", () => {
  const lunes = lunesDe(new Date(2026, 11, 10, 15, 0));
  assert.equal(lunes.getDay(), 1);
  assert.equal(lunes.getDate(), 7);
});
