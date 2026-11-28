import "server-only";
import { z } from "zod";
import { estadoGhl, scriptGhl } from "../entorno";
import { correrScript, type ResultadoPython } from "../python";
import { rutaClip } from "./clips.repo";
import { clipAprobado } from "./curar.repo";
import { fallos, salidas } from "./publicar.repo";
import {
  RED_NOMBRE,
  idPieza,
  idSalida,
  partesDeSalida,
  type Cuando,
  type PedidoPublicarClip,
  type RedClip,
  type RespuestaPublicar,
  type ResultadoRed,
  type Salida,
} from "./publicar";

/**
 * Sending an approved clip to GoHighLevel's Social Planner, through the
 * repository's own CLI (`tools/ghl/ghl.py social publicar`).
 *
 * The order is what keeps a half-done request from sending anything:
 *
 *   1. The clip is approved for the render on disk (its `huella`).
 *   2. GoHighLevel is configured, and every network asked for is free.
 *   3. Every dry run: ghl.py without `--confirmar` has to answer as one (exit
 *      2) with the exact arguments that will be confirmed. A failure answers
 *      4xx naming the network; nothing was reserved or sent.
 *   4. Each network is reserved in its own row, `clip:<slug>:<n>@<red>`, with
 *      `insertarSiFalta`, as `programando`. A row that exists is another
 *      request's, and nothing goes out for it.
 *   5. The same command with `--confirmar`, one network after the other.
 *   6. Exit 0: the row becomes `programado` or `publicado`, with the post id.
 *      Exit 2, 3 or 4 is known to have sent nothing: the failure is logged and
 *      the row is released. Exit 1 or no answer may have created the post: the
 *      row goes to `revisar` until a person checks the Social Planner.
 *
 * From step 5 on, each network has its own result: a failure in one never
 * rolls back another.
 */

/** How long the CLI gets: a dry run touches no network; uploading a clip can be slow. */
function tiempos(): { ensayo: number; confirmar: number } {
  const forzado = Number(process.env["PANEL_GHL_TIMEOUT_MS"]);
  if (Number.isFinite(forzado) && forzado > 0) return { ensayo: forzado, confirmar: forzado };
  return { ensayo: 60_000, confirmar: 10 * 60_000 };
}

/** What `ghl.py --format json` prints after a dry run (exit 2). */
const EnsayoGhlSchema = z.looseObject({
  accion: z.string(),
  confirmado: z.literal(false),
  cuerpo: z.record(z.string(), z.unknown()),
  resumen: z.array(z.string()).optional(),
});

/** What it prints after a confirmed write (exit 0). */
const CreadoGhlSchema = z.looseObject({
  id: z.string().min(1).max(100),
  estado: z.string(),
});

/** A refusal before anything went out, with the network it is about when there is one. */
export class ErrorPublicar extends Error {
  readonly status: number;
  readonly detalle: string | undefined;
  readonly red: RedClip | null;

  constructor(status: number, message: string, detalle?: string, red: RedClip | null = null) {
    super(message);
    this.name = "ErrorPublicar";
    this.status = status;
    this.detalle = detalle;
    this.red = red;
  }
}

/* ------------------------------------------------------------ argumentos --- */

/**
 * The `social publicar` arguments, without `--format` and `--confirmar`. Now is
 * `--estado published` with no date; later is `--estado scheduled --fecha`. A
 * clip always goes as `--tipo reel`: YouTube takes it as a Short and Instagram
 * as a reel. Free text goes as `--opcion=valor`, so a caption that opens with
 * a dash is not read as another option.
 */
export function argumentosSocial(o: { red: RedClip; cuando: Cuando; archivo: string; texto: string; tituloYt?: string | undefined }): string[] {
  return [
    "social",
    "publicar",
    "--cuentas",
    o.red,
    ...(o.cuando.tipo === "ahora" ? ["--estado", "published"] : ["--estado", "scheduled", "--fecha", o.cuando.fecha]),
    "--tipo",
    "reel",
    "--archivo",
    o.archivo,
    `--texto=${o.texto}`,
    ...(o.tituloYt ? [`--titulo-yt=${o.tituloYt}`] : []),
  ];
}

/* -------------------------------------------------------------------- CLI --- */

function correrGhl(argumentos: string[], timeoutMs: number): Promise<ResultadoPython> {
  return correrScript(scriptGhl(), argumentos, { timeoutMs, codigosEsperados: [0, 1, 2, 3, 4] });
}

function parsear<T>(stdout: string, schema: z.ZodType<T>, que: string, red: RedClip): T {
  let json: unknown;
  try {
    json = JSON.parse(stdout);
  } catch (error) {
    throw new ErrorPublicar(502, `ghl.py no devolvió JSON en ${que}.`, `${(error as Error).message}\n${stdout.slice(0, 1000)}`, red);
  }
  const r = schema.safeParse(json);
  if (!r.success) throw new ErrorPublicar(502, `La salida de ghl.py en ${que} no tiene la forma esperada.`, r.error.message.slice(0, 1000), red);
  return r.data;
}

/** What an exit code means, in a sentence for the screen. */
function porCodigo(codigo: number, stderr: string): string {
  const detalle = stderr.trim();
  if (codigo === 3) return `Falta configurar GoHighLevel en esta máquina. ${detalle}`.trim();
  if (codigo === 4) return `GoHighLevel rechazó la publicación: no se creó nada. ${detalle}`.trim();
  if (codigo === 2) return "ghl.py respondió como ensayo a una confirmación: no se mandó nada.";
  return detalle || `ghl.py terminó con código ${codigo}.`;
}

/** The dry run: exit 2 or the network is refused, before anything is reserved. */
async function ensayar(red: RedClip, argumentos: string[]): Promise<void> {
  const r = await correrGhl([...argumentos, "--format", "json"], tiempos().ensayo);
  if (r.codigo === 0) {
    throw new ErrorPublicar(500, `${RED_NOMBRE[red]}: ghl.py terminó con código 0 en un ensayo, que no debía mandar nada. Revisar en GoHighLevel.`, undefined, red);
  }
  if (r.codigo !== 2) {
    throw new ErrorPublicar(r.codigo === 3 ? 503 : 502, `${RED_NOMBRE[red]}: el ensayo no pasó. ${porCodigo(r.codigo, r.stderr)}`, r.stderr.trim(), red);
  }
  parsear(r.stdout, EnsayoGhlSchema, "el ensayo", red);
}

/** Exit 2, 3 and 4 are proof that nothing went out. Exit 1 is not: ghl.py uses it after a POST too. */
function seSabeQueNoSalioNada(codigo: number): boolean {
  return codigo === 2 || codigo === 3 || codigo === 4;
}

/** Logs a failure that sent nothing and frees the network. */
async function liberarConFallo(id: string, reserva: Salida, codigo: number, mensaje: string): Promise<void> {
  const ocurridoEn = new Date().toISOString();
  await fallos.guardar(`${id}|${ocurridoEn}`, {
    piezaId: reserva.piezaId,
    red: reserva.red,
    codigo,
    error: mensaje.slice(0, 4000),
    fecha: reserva.fecha ?? "",
    ocurridoEn,
  });
  await salidas.borrar(id);
}

/** Leaves the network taken, in `revisar`, with why. */
async function dejarEnRevisar(id: string, reserva: Salida, motivo: string): Promise<void> {
  await salidas.guardar(id, { ...reserva, estado: "revisar", motivo: motivo.slice(0, 4000), decididoEn: new Date().toISOString() });
}

const REVISAR =
  "No se sabe si el post se creó. Revisá el Social Planner de GoHighLevel antes de volver a intentar; si no está, liberá la red.";

/** Step 5 and 6 for one reserved network. Never throws: every outcome is a result. */
async function confirmar(id: string, reserva: Salida, argumentos: string[], final: "programado" | "publicado"): Promise<ResultadoRed> {
  const red = reserva.red;
  let r: ResultadoPython;
  try {
    r = await correrGhl([...argumentos, "--format", "json", "--confirmar"], tiempos().confirmar);
  } catch (error) {
    // A timeout or a killed process: the POST may have gone out.
    const motivo = `${REVISAR} (${(error as Error).message})`;
    await dejarEnRevisar(id, reserva, motivo);
    return { red, ok: false, estado: "revisar", mensaje: motivo, ghlPostId: null };
  }

  if (r.codigo !== 0) {
    const mensaje = porCodigo(r.codigo, r.stderr);
    if (seSabeQueNoSalioNada(r.codigo)) {
      await liberarConFallo(id, reserva, r.codigo, mensaje);
      return { red, ok: false, estado: "libre", mensaje: `${mensaje} La red quedó libre.`, ghlPostId: null };
    }
    const motivo = `${REVISAR} ${mensaje}`;
    await dejarEnRevisar(id, reserva, motivo);
    return { red, ok: false, estado: "revisar", mensaje: motivo, ghlPostId: null };
  }

  // Created. From here on the post exists: any failure keeps the network taken.
  let creado: z.infer<typeof CreadoGhlSchema>;
  try {
    creado = parsear(r.stdout, CreadoGhlSchema, "la publicación", red);
  } catch (error) {
    const motivo = `ghl.py terminó bien pero no se pudo leer el id del post. ${REVISAR} ${(error as Error).message}`;
    await dejarEnRevisar(id, reserva, motivo);
    return { red, ok: false, estado: "revisar", mensaje: motivo, ghlPostId: null };
  }
  await salidas.guardar(id, { ...reserva, estado: final, ghlPostId: creado.id, decididoEn: new Date().toISOString() });
  return {
    red,
    ok: true,
    estado: final,
    mensaje: final === "publicado" ? "Enviado a GoHighLevel para publicar ahora." : `Programado en GoHighLevel para el ${reserva.fecha ?? ""}.`,
    ghlPostId: creado.id,
  };
}

/** One confirmation per network at a time inside this process. */
const enCurso = new Set<string>();

/* ---------------------------------------------------------------- entrada --- */

/**
 * Publishes one approved clip to the networks a request names. Throws
 * `ErrorPublicar` for anything refused before something went out; from the
 * reservation on, one result per network.
 */
export async function publicarClip(pedido: PedidoPublicarClip): Promise<RespuestaPublicar> {
  const { slug, numeroClip, destinos, cuando } = pedido;
  const piezaId = idPieza(slug, numeroClip);

  // 1. Approved for the render on disk.
  const clip = await clipAprobado(slug, numeroClip);
  if (!clip) {
    throw new ErrorPublicar(409, "Este clip no está aprobado para el render que hay en disco. Se aprueba en su pantalla, en Clips.");
  }
  const archivo = rutaClip(slug, clip.archivo);
  if (!archivo) throw new ErrorPublicar(409, `El archivo del clip no tiene un nombre válido: ${clip.archivo}.`);

  // 2. GoHighLevel configured, and every network asked for free.
  const ghl = estadoGhl();
  if (!ghl.listo) throw new ErrorPublicar(503, "Falta configurar GoHighLevel. Se conecta pidiendo «conectá GoHighLevel» en el chat del estudio (/conectar).", ghl.faltan.join("\n"));
  const pedidas = (["tiktok", "youtube", "instagram"] as const).filter((red) => destinos[red] !== undefined);
  for (const red of pedidas) {
    if (!ghl.redes.includes(red)) {
      throw new ErrorPublicar(400, `${RED_NOMBRE[red]}: no está en GHL_SOCIAL_ACCOUNTS. Se suma con /conectar.`, undefined, red);
    }
    const id = idSalida(slug, numeroClip, red);
    const fila = await salidas.obtener(id);
    if (fila || enCurso.has(id)) {
      throw new ErrorPublicar(409, `${RED_NOMBRE[red]}: este clip ya está ${fila?.estado ?? "programando"} ahí. Un clip sale una sola vez por red.`, undefined, red);
    }
  }

  // 3. Every dry run, before anything is reserved or sent.
  const planes = pedidas.map((red) => {
    const texto = destinos[red]?.texto ?? "";
    const tituloYt = red === "youtube" ? destinos.youtube?.titulo : undefined;
    return { red, texto, tituloYt, id: idSalida(slug, numeroClip, red), argumentos: argumentosSocial({ red, cuando, archivo, texto, tituloYt }) };
  });
  for (const plan of planes) await ensayar(plan.red, plan.argumentos);

  // 4. Reserve each network. A row that exists is another request's.
  const reservadas: Array<(typeof planes)[number] & { reserva: Salida }> = [];
  const soltar = async () => {
    for (const r of reservadas) {
      await salidas.borrar(r.id);
      enCurso.delete(r.id);
    }
  };
  try {
    for (const plan of planes) {
      const reserva: Salida = {
        piezaId,
        red: plan.red,
        estado: "programando",
        huella: clip.huella,
        archivo: clip.archivo,
        texto: plan.texto,
        ...(plan.tituloYt ? { tituloYt: plan.tituloYt } : {}),
        ...(cuando.tipo === "programar" ? { fecha: cuando.fecha } : {}),
        decididoEn: new Date().toISOString(),
      };
      const guardada = await salidas.insertarSiFalta(plan.id, reserva);
      if (!guardada) {
        throw new ErrorPublicar(409, `${RED_NOMBRE[plan.red]}: otro pedido acaba de tomar esta red para este clip. No se mandó nada.`, undefined, plan.red);
      }
      enCurso.add(plan.id);
      reservadas.push({ ...plan, reserva });
    }
  } catch (error) {
    await soltar();
    if (error instanceof ErrorPublicar) throw error;
    throw new ErrorPublicar(503, "No se pudieron reservar las redes en la base del panel. No se mandó nada.", (error as Error).message);
  }

  // 5 and 6. One network after the other.
  const resultados: ResultadoRed[] = [];
  try {
    for (const r of reservadas) {
      resultados.push(await confirmar(r.id, r.reserva, r.argumentos, cuando.tipo === "ahora" ? "publicado" : "programado"));
    }
  } finally {
    for (const r of reservadas) enCurso.delete(r.id);
  }
  return { piezaId, resultados };
}

/**
 * Frees a network that is in `revisar`, or a `programando` left by a run that
 * did not finish, after a person checked the Social Planner. A published or
 * scheduled network is never freed here: the post is in GoHighLevel.
 */
export async function liberarSalida(id: string): Promise<void> {
  if (!partesDeSalida(id)) throw new ErrorPublicar(404, "Esa red de ese clip no existe.");
  const fila = await salidas.obtener(id);
  if (!fila) throw new ErrorPublicar(404, "Esa red ya está libre.");
  if (fila.estado === "programado" || fila.estado === "publicado") {
    throw new ErrorPublicar(409, "Esta red ya tiene el post en GoHighLevel. Si hay que cancelarlo, se hace allá; el panel no cambia su estado.");
  }
  if (enCurso.has(id)) throw new ErrorPublicar(409, "Esta red se está publicando ahora. Esperá a que termine.");
  await salidas.borrar(id);
}
