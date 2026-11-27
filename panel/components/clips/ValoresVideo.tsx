"use client";

import { VELOCIDADES, velocidadTexto } from "@/components/clips/formato";
import { Badge, campo } from "@/components/primitivas";
import {
  CTA_SEGUNDOS,
  PLACA_SEGUNDOS,
  VELOCIDAD_POR_DEFECTO,
  idDeYoutube,
  type AjusteOpciones,
  type Opciones,
} from "@/lib/modulos/clips";

/**
 * What belongs to the whole video and not to one clip: the default speed, the
 * sync correction of the recording, the link to the full video and how long
 * the closing lasts. Folded away by default, because it is set once per
 * recording and every change to it renders every clip again.
 *
 * The fields hold text, not numbers: the text is parsed once, on save, and
 * anything that does not parse is said next to the button instead of being
 * rounded into something nobody typed.
 */

/** Pending changes to the video's options, as typed. Only the fields actually touched. */
export type EdicionVideo = {
  velocidad?: string;
  retrasoMs?: string;
  videoYoutube?: string;
  ctaSegundos?: string;
  placaSegundos?: string;
};

type Campos = Required<EdicionVideo>;

/** What the file says, written the way the fields show it. */
export function valoresGuardados(opciones: Opciones | undefined): Campos {
  return {
    velocidad: String(opciones?.velocidad ?? VELOCIDAD_POR_DEFECTO),
    retrasoMs: String(Math.round((opciones?.retraso_imagen ?? 0) * 1000)),
    videoYoutube: opciones?.video_youtube ?? "",
    ctaSegundos: String(opciones?.cta_segundos ?? CTA_SEGUNDOS),
    placaSegundos: String(opciones?.placa_segundos ?? PLACA_SEGUNDOS),
  };
}

/** The edit with a change applied, keeping only the fields that differ from the file. */
export function editarVideo(previa: EdicionVideo, cambio: EdicionVideo, opciones: Opciones | undefined): EdicionVideo {
  const guardados = valoresGuardados(opciones);
  const propuesta: EdicionVideo = { ...previa, ...cambio };
  const resultado: EdicionVideo = {};
  for (const clave of Object.keys(propuesta) as (keyof EdicionVideo)[]) {
    const valor = propuesta[clave];
    if (valor !== undefined && valor !== guardados[clave]) resultado[clave] = valor;
  }
  return resultado;
}

/**
 * The edit as the plan route takes it, or the reasons it cannot be saved. The
 * sync correction is typed in milliseconds and stored in seconds, as montar.py
 * reads it. Zero and an emptied link are sent as null, which removes the key.
 */
export function opcionesDeEdicion(edicion: EdicionVideo): { opciones: AjusteOpciones; problemas: string[] } {
  const opciones: AjusteOpciones = {};
  const problemas: string[] = [];

  if (edicion.velocidad !== undefined) opciones.velocidad = Number(edicion.velocidad);

  if (edicion.retrasoMs !== undefined) {
    const texto = edicion.retrasoMs.trim().replace(",", ".");
    const ms = texto === "" ? 0 : Number(texto);
    if (!Number.isFinite(ms) || Math.abs(ms) > 500) {
      problemas.push("La corrección de sincro va en milisegundos, entre -500 y 500.");
    } else {
      opciones.retraso_imagen = Math.round(ms) === 0 ? null : Math.round(ms) / 1000;
    }
  }

  if (edicion.videoYoutube !== undefined) {
    const link = edicion.videoYoutube.trim();
    if (link === "") opciones.video_youtube = null;
    else if (idDeYoutube(link) === null) problemas.push("El link no es de un video de YouTube.");
    else opciones.video_youtube = link;
  }

  for (const [clave, nombre, destino] of [
    ["ctaSegundos", "La caja del llamado", "cta_segundos"],
    ["placaSegundos", "La cola con la miniatura", "placa_segundos"],
  ] as const) {
    const texto = edicion[clave];
    if (texto === undefined) continue;
    const segundos = Number(texto.trim().replace(",", "."));
    if (texto.trim() === "" || !Number.isFinite(segundos) || segundos <= 0 || segundos > 180) {
      problemas.push(`${nombre} tiene que durar más de 0 segundos y no más de 180.`);
    } else {
      opciones[destino] = segundos;
    }
  }

  return { opciones, problemas };
}

export function ValoresVideo({
  opciones,
  edicion,
  incluidos,
  abierto,
  problemas,
  bloqueo,
  lanzando,
  onToggle,
  onCambio,
  onGuardarYRehacer,
}: {
  opciones: Opciones | undefined;
  edicion: EdicionVideo;
  /** How many clips a change here renders again. */
  incluidos: number;
  abierto: boolean;
  problemas: string[];
  bloqueo: { porque: string; aviso: string | null } | null;
  lanzando: boolean;
  onToggle: (abierto: boolean) => void;
  onCambio: (cambio: EdicionVideo) => void;
  onGuardarYRehacer: () => void;
}) {
  const guardados = valoresGuardados(opciones);
  const valor = { ...guardados, ...edicion };
  const sucio = Object.keys(edicion).length > 0;
  const id = idDeYoutube(valor.videoYoutube);
  const linkMalo = valor.videoYoutube.trim() !== "" && id === null;

  // The plan is hand-editable: a speed this list does not offer is shown as it is.
  const velocidadActual = Number(valor.velocidad);
  const velocidades = VELOCIDADES.includes(velocidadActual) ? VELOCIDADES : [...VELOCIDADES, velocidadActual].sort((a, b) => a - b);
  const cuantos = incluidos === 1 ? "al único clip" : `a los ${incluidos} clips`;

  return (
    <details open={abierto} onToggle={(e) => onToggle(e.currentTarget.open)} className="group rounded-os border border-os-line bg-os-panel">
      <summary className="flex cursor-pointer list-none flex-wrap items-center gap-2 px-4 py-3 text-[13px] font-medium text-os-txt">
        <span aria-hidden="true" className="text-os-mut2 transition-transform group-open:rotate-90">
          ›
        </span>
        Valores del video: se aplican {cuantos}
        {sucio && <Badge tono="aviso">sin guardar</Badge>}
      </summary>

      <div className="flex flex-col gap-4 border-t border-os-line px-4 py-4">
        <div className="grid gap-3 sm:grid-cols-2">
          <label className="block">
            <span className="eyebrow">Velocidad por defecto</span>
            <select
              value={valor.velocidad}
              onChange={(e) => onCambio({ velocidad: e.target.value })}
              title="La de cada clip que no tenga la suya"
              className={`mt-1 ${campo}`}
            >
              {velocidades.map((v) => (
                <option key={v} value={String(v)}>
                  {velocidadTexto(v)}
                </option>
              ))}
            </select>
          </label>

          <label className="block">
            <span className="eyebrow">Corrección de sincro (ms)</span>
            <input
              value={valor.retrasoMs}
              onChange={(e) => onCambio({ retrasoMs: e.target.value })}
              inputMode="numeric"
              maxLength={6}
              title="Cuánto llega tarde la imagen respecto de la voz en la grabación. El audio y los subtítulos no se mueven."
              className={`mt-1 ${campo} tnum`}
            />
          </label>
        </div>

        <div className="grid gap-3 sm:grid-cols-[1fr_auto]">
          <label className="block">
            <span className="eyebrow">Link del video en YouTube</span>
            <input
              value={valor.videoYoutube}
              onChange={(e) => onCambio({ videoYoutube: e.target.value })}
              maxLength={500}
              placeholder="https://youtu.be/…"
              title="Hace falta solo para el clip que termina con la miniatura del video completo"
              className={`mt-1 ${campo}`}
            />
            {linkMalo && <span className="mt-1 block text-[12px] text-os-warn">No es un link de un video de YouTube.</span>}
          </label>
          {id !== null && (
            // A plain <img>: a remote preview this small does not need the image optimizer.
            <img
              src={`https://i.ytimg.com/vi/${id}/mqdefault.jpg`}
              alt="Miniatura del video en YouTube"
              width={160}
              height={90}
              className="rounded-os-sm border border-os-line"
            />
          )}
        </div>

        <div className="grid gap-3 sm:grid-cols-2">
          <label className="block">
            <span className="eyebrow">Caja del llamado (s)</span>
            <input
              value={valor.ctaSegundos}
              onChange={(e) => onCambio({ ctaSegundos: e.target.value })}
              inputMode="decimal"
              maxLength={6}
              title="Cuánto dura la caja que pide comentar la palabra, al final de la voz"
              className={`mt-1 ${campo} tnum`}
            />
          </label>
          <label className="block">
            <span className="eyebrow">Cola con la miniatura (s)</span>
            <input
              value={valor.placaSegundos}
              onChange={(e) => onCambio({ placaSegundos: e.target.value })}
              inputMode="decimal"
              maxLength={6}
              title="Cuánto dura el final con la miniatura del video completo, en los clips que la llevan"
              className={`mt-1 ${campo} tnum`}
            />
          </label>
        </div>

        <p className="rounded-os-sm border border-os-line bg-os-warn-dim px-3 py-2 text-[12px] leading-relaxed text-os-warn">
          Guardar acá rehace {incluidos === 1 ? "el clip" : `los ${incluidos} clips`} y {incluidos === 1 ? "lo devuelve" : "los devuelve"} a pendientes.
        </p>

        {problemas.length > 0 && (
          <ul className="space-y-1 text-[12px] text-os-warn">
            {problemas.map((problema) => (
              <li key={problema}>{problema}</li>
            ))}
          </ul>
        )}

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={onGuardarYRehacer}
            disabled={bloqueo !== null || lanzando || problemas.length > 0}
            title={bloqueo?.porque ?? (problemas.length > 0 ? problemas.join(" ") : undefined)}
            className="rounded-os-sm bg-os-accent px-4 py-2 text-[13px] font-medium text-os-on-accent transition-colors hover:bg-os-accent-hover disabled:cursor-not-allowed disabled:opacity-40"
          >
            {lanzando ? "Arrancando…" : "Guardar y rehacer todos"}
          </button>
          {bloqueo?.aviso && <Badge tono="aviso">{bloqueo.aviso}</Badge>}
        </div>
      </div>
    </details>
  );
}
