import assert from "node:assert/strict";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { after, before, test } from "node:test";
import { z } from "zod";

import { cerrarDb, coleccion, estadoDb } from "../lib/db";

/** The `coleccion()` API over SQLite: the same contract the panel had over Postgres. */

const carpeta = mkdtempSync(path.join(tmpdir(), "studio-db-test-"));
const Schema = z.object({ nombre: z.string(), orden: z.union([z.number(), z.string()]).optional() });
const cosas = coleccion("prueba.cosas", Schema);
const otras = coleccion("prueba.otras", Schema);

before(() => {
  process.env["PANEL_DB"] = path.join(carpeta, "panel.db");
});

after(() => {
  cerrarDb();
  rmSync(carpeta, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 });
});

test("guardar, obtener, listar y contar, por colección", async () => {
  assert.equal(estadoDb().estado, "conectada");
  const primero = await cosas.guardar("a", { nombre: "uno", orden: 3 });
  assert.equal(primero.id, "a");
  assert.equal(primero.nombre, "uno");
  await new Promise((r) => setTimeout(r, 5));
  await cosas.guardar("b", { nombre: "dos", orden: "12" });
  await otras.guardar("a", { nombre: "de otra colección" });

  assert.equal((await cosas.obtener("a"))?.nombre, "uno");
  assert.equal(await cosas.obtener("zzz"), null);
  assert.deepEqual((await cosas.listar()).map((d) => d.id), ["b", "a"], "lo último actualizado primero");
  assert.equal(await cosas.contar(), 2);
  assert.equal(await otras.contar(), 1);
});

test("guardar reemplaza y conserva la fecha de creación", async () => {
  const antes = await cosas.obtener("a");
  await new Promise((r) => setTimeout(r, 5));
  const despues = await cosas.guardar("a", { nombre: "uno bis" });
  assert.equal(despues.nombre, "uno bis");
  assert.equal(despues.creado, antes?.creado);
  assert.notEqual(despues.actualizado, antes?.actualizado);
});

test("insertarSiFalta devuelve null cuando el id está tomado y no lo pisa", async () => {
  const nuevo = await cosas.insertarSiFalta("c", { nombre: "tres" });
  assert.equal(nuevo?.nombre, "tres");
  assert.equal(await cosas.insertarSiFalta("c", { nombre: "otro" }), null);
  assert.equal((await cosas.obtener("c"))?.nombre, "tres");
});

test("maximoEntero salta lo que no es entero", async () => {
  await cosas.guardar("d", { nombre: "cuatro", orden: "no es número" });
  assert.equal(await cosas.maximoEntero("orden"), 12);
  assert.equal(await otras.maximoEntero("orden"), null);
  await assert.rejects(cosas.maximoEntero("orden; DROP TABLE entidades"), /Nombre de campo inválido/);
});

test("borrar dice si había algo", async () => {
  assert.equal(await cosas.borrar("c"), true);
  assert.equal(await cosas.borrar("c"), false);
});

test("el esquema se aplica al guardar y al leer", async () => {
  await assert.rejects(cosas.guardar("e", { nombre: 5 } as unknown as { nombre: string }));
});

test("los datos sobreviven a cerrar y abrir el archivo", async () => {
  cerrarDb();
  assert.equal((await cosas.obtener("a"))?.nombre, "uno bis");
});
