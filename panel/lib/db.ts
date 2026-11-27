import "server-only";
import { mkdirSync } from "node:fs";
import path from "node:path";
import { DatabaseSync } from "node:sqlite";
import type { ZodType } from "zod";
import { workspacePath } from "./paths";

/**
 * Where the panel keeps what a person decided: a clip's verdict, a network's
 * reservation and how its publication ended.
 *
 * One SQLite file, `workspace/panel.db`, and one table for every module. Each
 * row is a document (`data`, JSON text) in a named collection. A module
 * declares a zod schema for its documents and gets a typed repository; the
 * table never changes shape when a module adds a field. At this scale -- one
 * person, hundreds of rows -- a document store is the whole database.
 *
 * `node:sqlite` comes with Node (22.13 and later): nothing to install, compile
 * or start. Every statement is synchronous and the process is one, so two
 * requests cannot interleave inside one call; `insertarSiFalta` is still a
 * single `INSERT ... ON CONFLICT DO NOTHING`, so it would hold with two
 * processes on the same file too. WAL mode lets a reader and a writer share
 * the file.
 *
 * `PANEL_DB` points at another file, for the tests.
 */

let base: DatabaseSync | null = null;
let rutaAbierta: string | null = null;

export function rutaDb(): string {
  const forzada = process.env["PANEL_DB"]?.trim();
  return forzada ? path.resolve(forzada) : workspacePath("panel.db");
}

function abrir(): DatabaseSync {
  const ruta = rutaDb();
  if (base && rutaAbierta === ruta) return base;
  if (base) base.close();
  mkdirSync(path.dirname(ruta), { recursive: true });
  const nueva = new DatabaseSync(ruta);
  nueva.exec(`
    PRAGMA journal_mode = WAL;
    PRAGMA busy_timeout = 3000;
    CREATE TABLE IF NOT EXISTS entidades (
      coleccion   TEXT NOT NULL,
      id          TEXT NOT NULL,
      data        TEXT NOT NULL,
      creado      TEXT NOT NULL,
      actualizado TEXT NOT NULL,
      PRIMARY KEY (coleccion, id)
    );
    CREATE INDEX IF NOT EXISTS entidades_por_fecha ON entidades (coleccion, actualizado DESC);
  `);
  base = nueva;
  rutaAbierta = ruta;
  return nueva;
}

/** Closes the file. For the tests, which open one database per case. */
export function cerrarDb(): void {
  base?.close();
  base = null;
  rutaAbierta = null;
}

export type EstadoDb =
  | { estado: "conectada"; detalle: string }
  | { estado: "error"; detalle: string };

/** Whether the database can be opened. Never throws: a screen says so instead. */
export function estadoDb(): EstadoDb {
  try {
    abrir().prepare("SELECT 1").get();
    return { estado: "conectada", detalle: `SQLite en ${rutaDb()}.` };
  } catch (error) {
    return { estado: "error", detalle: `No pude abrir la base del panel (${rutaDb()}): ${(error as Error).message}` };
  }
}

/** A stored document: what the module declared, plus what the store adds. */
export type Documento<T> = T & {
  id: string;
  creado: string;
  actualizado: string;
};

type Fila = { id: string; data: string; creado: string; actualizado: string };

function esFila(valor: unknown): valor is Fila {
  if (typeof valor !== "object" || valor === null) return false;
  const v = valor as Record<string, unknown>;
  return (
    typeof v["id"] === "string" &&
    typeof v["data"] === "string" &&
    typeof v["creado"] === "string" &&
    typeof v["actualizado"] === "string"
  );
}

/**
 * A typed repository over one collection.
 *
 * Every read parses through the schema, so a document written by an older
 * version of a module either still validates or fails loudly here, at the
 * boundary, never as `undefined` three screens later. The methods are async,
 * as they were over Postgres, so the callers do not depend on the store.
 */
export function coleccion<T extends Record<string, unknown>>(nombre: string, schema: ZodType<T>) {
  const armar = (fila: unknown): Documento<T> => {
    if (!esFila(fila)) throw new Error(`La colección ${nombre} devolvió una fila sin la forma esperada.`);
    return { ...schema.parse(JSON.parse(fila.data)), id: fila.id, creado: fila.creado, actualizado: fila.actualizado };
  };

  return {
    nombre,

    async listar(): Promise<Documento<T>[]> {
      const filas = abrir()
        .prepare("SELECT id, data, creado, actualizado FROM entidades WHERE coleccion = ? ORDER BY actualizado DESC")
        .all(nombre);
      return filas.map(armar);
    },

    async obtener(id: string): Promise<Documento<T> | null> {
      const fila = abrir()
        .prepare("SELECT id, data, creado, actualizado FROM entidades WHERE coleccion = ? AND id = ?")
        .get(nombre, id);
      return fila === undefined ? null : armar(fila);
    },

    /** Insert or replace. The schema is applied on the way in, too. */
    async guardar(id: string, data: T): Promise<Documento<T>> {
      const limpio = JSON.stringify(schema.parse(data));
      const ahora = new Date().toISOString();
      const fila = abrir()
        .prepare(
          `INSERT INTO entidades (coleccion, id, data, creado, actualizado)
           VALUES (?, ?, ?, ?, ?)
           ON CONFLICT (coleccion, id) DO UPDATE SET data = excluded.data, actualizado = excluded.actualizado
           RETURNING id, data, creado, actualizado`,
        )
        .get(nombre, id, limpio, ahora, ahora);
      return armar(fila);
    },

    /**
     * Insert only when the id is free. Returns the stored document, or null
     * when another row already holds that id -- which is the answer, not an
     * error: a caller claiming an id uses it to learn it lost the race.
     */
    async insertarSiFalta(id: string, data: T): Promise<Documento<T> | null> {
      const limpio = JSON.stringify(schema.parse(data));
      const ahora = new Date().toISOString();
      const fila = abrir()
        .prepare(
          `INSERT INTO entidades (coleccion, id, data, creado, actualizado)
           VALUES (?, ?, ?, ?, ?)
           ON CONFLICT (coleccion, id) DO NOTHING
           RETURNING id, data, creado, actualizado`,
        )
        .get(nombre, id, limpio, ahora, ahora);
      return fila === undefined ? null : armar(fila);
    },

    /**
     * The largest integer stored under a top-level field, or null when no row
     * has one. A value that is not an integer is skipped instead of failing
     * the whole query.
     */
    async maximoEntero(campo: string): Promise<number | null> {
      if (!/^[A-Za-z0-9_]{1,64}$/.test(campo)) throw new Error(`Nombre de campo inválido: ${campo}`);
      const filas = abrir()
        .prepare("SELECT json_extract(data, ?) AS v FROM entidades WHERE coleccion = ?")
        .all(`$.${campo}`, nombre);
      let maximo: number | null = null;
      for (const fila of filas) {
        const valor = (fila as { v?: unknown }).v;
        const texto = typeof valor === "number" || typeof valor === "bigint" || typeof valor === "string" ? String(valor) : null;
        if (texto === null || !/^-?[0-9]{1,18}$/.test(texto)) continue;
        const n = Number(texto);
        maximo = maximo === null ? n : Math.max(maximo, n);
      }
      return maximo;
    },

    async borrar(id: string): Promise<boolean> {
      const r = abrir().prepare("DELETE FROM entidades WHERE coleccion = ? AND id = ?").run(nombre, id);
      return Number(r.changes) > 0;
    },

    async contar(): Promise<number> {
      const fila = abrir().prepare("SELECT count(*) AS n FROM entidades WHERE coleccion = ?").get(nombre);
      return Number((fila as { n?: unknown } | undefined)?.n ?? 0);
    },
  };
}
