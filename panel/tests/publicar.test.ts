import assert from "node:assert/strict";
import { readFileSync, rmSync } from "node:fs";
import path from "node:path";
import { after, before, beforeEach, describe, test } from "node:test";

import { cerrarDb } from "../lib/db";
import { idDecision } from "../lib/modulos/curar";
import { decisionesClips } from "../lib/modulos/curar.repo";
import { idSalida, type PedidoPublicarClip } from "../lib/modulos/publicar";
import { ErrorPublicar, liberarSalida, publicarClip } from "../lib/modulos/publicar.ghl";
import { fallos, leerEstadoPublicar, salidas } from "../lib/modulos/publicar.repo";
import { ARCHIVO, HUELLA, SLUG, configurarGhl, crearEstudio, escribirMontaje, falso, type Estudio } from "./apoyo";

/**
 * The publish flow against the fake ghl.py: approval for the current render,
 * the dry run that must exit 2, the reservation, the confirmation, and what
 * each exit code leaves behind. No test reaches a real account.
 */

let estudio: Estudio;
const ID_TT = idSalida(SLUG, 1, "tiktok");
const ID_YT = idSalida(SLUG, 1, "youtube");

function pedido(extra: Partial<PedidoPublicarClip> = {}): PedidoPublicarClip {
  return { slug: SLUG, numeroClip: 1, destinos: { tiktok: { texto: "Un clip" } }, cuando: { tipo: "ahora" }, ...extra };
}

async function aprobar(huella = HUELLA): Promise<void> {
  await decisionesClips.guardar(idDecision(SLUG, ARCHIVO), {
    slug: SLUG,
    archivo: ARCHIVO,
    veredicto: "aprobado",
    nota: "",
    decididoEn: new Date().toISOString(),
    huella,
  });
}

async function rechaza(promesa: Promise<unknown>, status: number, texto: RegExp): Promise<void> {
  await assert.rejects(promesa, (error: unknown) => {
    assert.ok(error instanceof ErrorPublicar, `se esperaba ErrorPublicar y llegó ${String(error)}`);
    assert.equal(error.status, status);
    assert.match(`${error.message} ${error.detalle ?? ""}`, texto);
    return true;
  });
}

before(() => {
  estudio = crearEstudio();
});

after(() => {
  cerrarDb();
  estudio.limpiar();
});

beforeEach(async () => {
  falso({});
  configurarGhl(true);
  escribirMontaje(estudio.raiz, HUELLA);
  for (const fila of await salidas.listar()) await salidas.borrar(fila.id);
  for (const fila of await fallos.listar()) await fallos.borrar(fila.id);
  for (const fila of await decisionesClips.listar()) await decisionesClips.borrar(fila.id);
});

describe("antes de reservar", () => {
  test("un clip sin aprobar no se publica", async () => {
    await rechaza(publicarClip(pedido()), 409, /no está aprobado/);
    assert.equal(await salidas.contar(), 0);
  });

  test("un clip rehecho después de aprobarlo no se publica", async () => {
    await aprobar();
    escribirMontaje(estudio.raiz, "otrahuella000000");
    await rechaza(publicarClip(pedido()), 409, /no está aprobado/);
  });

  test("sin GoHighLevel configurado dice qué falta y no corre nada", async () => {
    await aprobar();
    configurarGhl(false);
    const registro = path.join(estudio.raiz, "registro-sin-ghl.jsonl");
    falso({ registro });
    await rechaza(publicarClip(pedido()), 503, /GHL_API_KEY/);
    assert.throws(() => readFileSync(registro, "utf8"), /ENOENT/);
    const estado = await leerEstadoPublicar();
    assert.equal(estado.ghl.listo, false);
    assert.ok(estado.ghl.faltan.some((f) => f.includes("GHL_SOCIAL_ACCOUNTS")));
  });

  test("un ensayo que no sale con 2 frena todo y no reserva nada", async () => {
    await aprobar();
    falso({ ensayo: 1 });
    await rechaza(publicarClip(pedido()), 502, /ensayo no pasó/);
    assert.equal(await salidas.contar(), 0);
    falso({ ensayo: 0 });
    await rechaza(publicarClip(pedido()), 500, /código 0 en un ensayo/);
    assert.equal(await salidas.contar(), 0);
  });
});

describe("la confirmación", () => {
  test("sale con 0: queda publicado con el id del post, y la red no se vuelve a mandar", async () => {
    await aprobar();
    const registro = path.join(estudio.raiz, "registro.jsonl");
    rmSync(registro, { force: true });
    falso({ registro });
    const r = await publicarClip(
      pedido({ destinos: { tiktok: { texto: "Un clip" }, youtube: { texto: "Descripción", titulo: "El título" } } }),
    );
    assert.deepEqual(
      r.resultados.map((x) => [x.red, x.ok, x.estado, x.ghlPostId]),
      [
        ["tiktok", true, "publicado", "post-tiktok"],
        ["youtube", true, "publicado", "post-youtube"],
      ],
    );
    const fila = await salidas.obtener(ID_YT);
    assert.equal(fila?.estado, "publicado");
    assert.equal(fila?.ghlPostId, "post-youtube");
    assert.equal(fila?.huella, HUELLA);

    // Two dry runs, then two confirmations, with the same arguments plus --confirmar.
    const llamadas = readFileSync(registro, "utf8").trim().split("\n").map((l) => JSON.parse(l) as string[]);
    assert.equal(llamadas.length, 4);
    const confirmada = llamadas.find((a) => a.includes("--confirmar") && a.includes("youtube"));
    assert.ok(confirmada);
    assert.ok(confirmada.includes("reel"), "un clip va como --tipo reel");
    assert.ok(confirmada.includes("--titulo-yt=El título"));
    assert.ok(confirmada.some((a) => a.endsWith(ARCHIVO)));

    await rechaza(publicarClip(pedido()), 409, /ya está publicado/);
  });

  test("programado: queda programado con la fecha", async () => {
    await aprobar();
    const fecha = new Date(Date.now() + 3 * 86_400_000).toISOString();
    const r = await publicarClip(pedido({ destinos: { instagram: { texto: "Un reel" } }, cuando: { tipo: "programar", fecha } }));
    assert.equal(r.resultados[0]?.estado, "programado");
    const fila = await salidas.obtener(idSalida(SLUG, 1, "instagram"));
    assert.equal(fila?.fecha, fecha);
  });

  for (const codigo of [2, 3, 4]) {
    test(`sale con ${codigo}: libera la red y anota la falla`, async () => {
      await aprobar();
      falso({ confirmar: codigo });
      const r = await publicarClip(pedido());
      assert.equal(r.resultados[0]?.ok, false);
      assert.equal(r.resultados[0]?.estado, "libre");
      assert.equal(await salidas.obtener(ID_TT), null);
      const anotadas = await fallos.listar();
      assert.equal(anotadas.length, 1);
      assert.equal(anotadas[0]?.codigo, codigo);
      // Free again: the next request goes through.
      falso({});
      const otra = await publicarClip(pedido());
      assert.equal(otra.resultados[0]?.estado, "publicado");
    });
  }

  test("sale con 1: queda en revisar, la red sigue tomada, y se libera a mano", async () => {
    await aprobar();
    falso({ confirmar: 1 });
    const r = await publicarClip(pedido());
    assert.equal(r.resultados[0]?.estado, "revisar");
    const fila = await salidas.obtener(ID_TT);
    assert.equal(fila?.estado, "revisar");
    assert.match(fila?.motivo ?? "", /Revisá el Social Planner/);
    assert.equal(await fallos.contar(), 0);
    await rechaza(publicarClip(pedido()), 409, /ya está revisar/);
    await liberarSalida(ID_TT);
    assert.equal(await salidas.obtener(ID_TT), null);
  });

  test("sin respuesta a tiempo: queda en revisar", async () => {
    await aprobar();
    process.env["PANEL_GHL_TIMEOUT_MS"] = "4000";
    try {
      falso({ dormir: 8 });
      const r = await publicarClip(pedido());
      assert.equal(r.resultados[0]?.estado, "revisar");
      assert.match(r.resultados[0]?.mensaje ?? "", /tardó más/);
      assert.equal((await salidas.obtener(ID_TT))?.estado, "revisar");
    } finally {
      delete process.env["PANEL_GHL_TIMEOUT_MS"];
    }
  });

  test("una red ya reservada por otro pedido no se manda", async () => {
    await aprobar();
    await salidas.insertarSiFalta(ID_TT, {
      piezaId: `clip:${SLUG}:1`,
      red: "tiktok",
      estado: "programando",
      huella: HUELLA,
      archivo: ARCHIVO,
      texto: "otro pedido",
      decididoEn: new Date().toISOString(),
    });
    const registro = path.join(estudio.raiz, "registro-reservada.jsonl");
    falso({ registro });
    await rechaza(publicarClip(pedido()), 409, /ya está programando/);
    assert.throws(() => readFileSync(registro, "utf8"), /ENOENT/);
  });

  test("una red publicada no se libera desde el panel", async () => {
    await aprobar();
    await publicarClip(pedido());
    await rechaza(liberarSalida(ID_TT), 409, /ya tiene el post/);
  });

  test("la pantalla lista el clip aprobado con el estado de cada red", async () => {
    await aprobar();
    falso({ confirmar: 4 });
    await publicarClip(pedido());
    falso({});
    await publicarClip(pedido({ destinos: { youtube: { texto: "d", titulo: "t" } } }));
    const estado = await leerEstadoPublicar();
    assert.equal(estado.clips.length, 1);
    const clip = estado.clips[0];
    assert.ok(clip);
    assert.equal(clip.salidas.youtube?.estado, "publicado");
    assert.equal(clip.salidas.tiktok, undefined);
    assert.equal(clip.fallos.tiktok?.codigo, 4);
  });
});
