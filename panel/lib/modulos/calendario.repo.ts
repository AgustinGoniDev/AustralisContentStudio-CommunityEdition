import "server-only";
import { estadoDb } from "../db";
import { estadoGhl, scriptGhl } from "../entorno";
import { correrScript } from "../python";
import { ListarGhlSchema, armarCalendario, type ItemCalendario, type PostGhl } from "./calendario";
import { salidas } from "./publicar.repo";

export type LecturaCalendario = {
  items: ItemCalendario[];
  /** Why GoHighLevel was not read: what is missing, or how it failed. Null when it answered. */
  sinGhl: { tipo: "falta_configurar" | "error"; detalle: string } | null;
  /** GoHighLevel returned as many posts as asked: there may be more in the range. */
  parcial: boolean;
};

const LIMITE = 100;

/** An instant as ghl.py reads it: ISO with its offset, without milliseconds. */
function isoParaGhl(fecha: Date): string {
  return fecha.toISOString().replace(/\.\d{3}Z$/, "+00:00");
}

/**
 * The posts between `desde` and `hasta`: GoHighLevel's, read with `ghl.py
 * social listar`, and the panel's own rows. Without GoHighLevel configured the
 * panel's rows are still shown, and the screen says what is missing.
 */
export async function leerCalendario(desde: Date, hasta: Date): Promise<LecturaCalendario> {
  const db = estadoDb();
  const locales = db.estado === "conectada" ? await salidas.listar() : [];

  const ghl = estadoGhl();
  // Reading needs only the key and the subaccount; the rest is for publishing.
  const faltanParaLeer = ghl.faltan.filter((f) => !f.includes("GHL_USER_ID") && !f.includes("GHL_SOCIAL_ACCOUNTS"));
  if (faltanParaLeer.length > 0) {
    return { items: armarCalendario([], locales, desde, hasta), sinGhl: { tipo: "falta_configurar", detalle: faltanParaLeer.join("\n") }, parcial: false };
  }

  let posts: PostGhl[] = [];
  let sinGhl: LecturaCalendario["sinGhl"] = null;
  try {
    const r = await correrScript(
      scriptGhl(),
      ["social", "listar", "--desde", isoParaGhl(desde), "--hasta", isoParaGhl(hasta), "--limit", String(LIMITE), "--format", "json"],
      { timeoutMs: 60_000, codigosEsperados: [0, 1, 3] },
    );
    if (r.codigo === 3) sinGhl = { tipo: "falta_configurar", detalle: r.stderr.trim() };
    else if (r.codigo !== 0) sinGhl = { tipo: "error", detalle: r.stderr.trim() || `ghl.py salió con código ${r.codigo}.` };
    else {
      const lectura = ListarGhlSchema.safeParse(JSON.parse(r.stdout));
      if (lectura.success) posts = lectura.data.posts;
      else sinGhl = { tipo: "error", detalle: `La salida de ghl.py no tiene la forma esperada: ${lectura.error.message.slice(0, 300)}` };
    }
  } catch (error) {
    sinGhl = { tipo: "error", detalle: (error as Error).message };
  }

  return { items: armarCalendario(posts, locales, desde, hasta), sinGhl, parcial: posts.length >= LIMITE };
}
