import "server-only";
import { coleccion, estadoDb } from "../db";
import { estadoGhl, type EstadoGhl } from "../entorno";
import { clipsAprobados, type ClipAprobado } from "./curar.repo";
import { FalloSchema, REDES_CLIP, SalidaSchema, idSalida, type Fallo, type RedClip, type Salida } from "./publicar";

/** One row per network of each clip: "clip:<slug>:<n>@<red>". */
export const salidas = coleccion("publicar.salidas", SalidaSchema);

/** The confirmations that failed knowing nothing was sent, which released their network. */
export const fallos = coleccion("publicar.fallos", FalloSchema);

/** One approved clip on the screen, with where each network stands. */
export type ClipEnPublicar = ClipAprobado & {
  piezaId: string;
  salidas: Partial<Record<RedClip, Salida & { id: string }>>;
  /** The last failure of each network, when it released the network. */
  fallos: Partial<Record<RedClip, Fallo>>;
};

/** What the screen reads: the approved clips, their networks, and what GoHighLevel needs. */
export type EstadoPublicar = {
  clips: ClipEnPublicar[];
  ghl: EstadoGhl;
  /** Why the approvals could not be read, or null. */
  sinBase: string | null;
};

export async function leerEstadoPublicar(): Promise<EstadoPublicar> {
  const ghl = estadoGhl();
  const db = estadoDb();
  if (db.estado !== "conectada") return { clips: [], ghl, sinBase: db.detalle };

  const [aprobados, filas, historial] = await Promise.all([clipsAprobados(), salidas.listar(), fallos.listar()]);
  const porId = new Map(filas.map((f) => [f.id, f]));
  // `listar` is newest first: the first failure of each network is its last one.
  const ultimoFallo = new Map<string, Fallo>();
  for (const f of historial) {
    const clave = `${f.piezaId}@${f.red}`;
    if (!ultimoFallo.has(clave)) ultimoFallo.set(clave, f);
  }

  const clips = aprobados.map((clip): ClipEnPublicar => {
    const piezaId = `clip:${clip.slug}:${clip.numeroClip}`;
    const deLaPieza: ClipEnPublicar["salidas"] = {};
    const fallosDeLaPieza: ClipEnPublicar["fallos"] = {};
    for (const red of REDES_CLIP) {
      const fila = porId.get(idSalida(clip.slug, clip.numeroClip, red));
      if (fila) deLaPieza[red] = fila;
      const fallo = ultimoFallo.get(`${piezaId}@${red}`);
      if (fallo && !fila) fallosDeLaPieza[red] = fallo;
    }
    return { ...clip, piezaId, salidas: deLaPieza, fallos: fallosDeLaPieza };
  });
  return { clips, ghl, sinBase: null };
}
