"use client";

import { useEffect, useState } from "react";
import { hace } from "@/components/clips/formato";
import { Badge, Punto, type Tono } from "@/components/primitivas";
import type { EstadoTrabajo, ProgresoClips } from "@/lib/modulos/clips";

/**
 * The strip on top of the editor while a run is going, read off progreso.json.
 *
 * It only exists while something is happening or after something broke. A run
 * that finished says nothing here: the result of a finished run is the clips
 * themselves, and a permanent "terminó" banner is noise on every later visit.
 *
 * Three rules shape what it draws, so the strip never shows more than it knows:
 *
 *   - **No estimated time remaining.** The file says how many clips are done,
 *     not how long the next one takes. Elapsed time is shown because elapsed
 *     time is measured.
 *   - **No bar without a real total.** Choosing and tuning report no
 *     denominator, so those stages get a pulse and whatever count exists --
 *     drawing a proportion there would be drawing an invented one.
 *   - **The pulse means something is happening.** A file nobody has touched in
 *     five minutes stops pulsing and says how old it is.
 */

/**
 * Stage names, looked up in a plain map instead of an exhaustive Record.
 *
 * `paso` is a word the python tools write into the file, and the set of words
 * grows there before it grows here. A stage this map has not heard of is shown
 * verbatim rather than mapped onto the wrong label.
 */
const ETAPA: Record<string, string> = {
  transcribir: "Transcribiendo",
  elegir: "Eligiendo momentos",
  preparar: "Preparando el cierre",
  afinar: "Afinando",
  montar: "Generando",
};

const SIN_NOVEDADES_MS = 5 * 60 * 1000;

const ESTADO_TONO: Record<ProgresoClips["estado"], Tono> = {
  corriendo: "info",
  termino: "ok",
  fallo: "falla",
};

export function Progreso({
  progreso,
  jobCorriendo,
}: {
  progreso: ProgresoClips | null;
  jobCorriendo: EstadoTrabajo["jobCorriendo"];
}) {
  // Relative times are computed on the client only: rendering them on the
  // server too would hydrate a "hace 40 s" over a "hace 41 s" and React would
  // report a mismatch. Until this is set, the clauses that need a clock are
  // simply not there.
  const [ahora, setAhora] = useState<number | null>(null);
  useEffect(() => {
    setAhora(Date.now());
    const id = setInterval(() => setAhora(Date.now()), 1000);
    return () => clearInterval(id);
  }, []);

  // A single-clip run says which clip, so the strip is not read as the whole
  // video being rendered again.
  const rotulo =
    jobCorriendo?.numero !== null && jobCorriendo?.numero !== undefined
      ? `Rehaciendo el clip ${jobCorriendo.numero}`
      : null;

  // A progress file last written before the running job started belongs to an
  // earlier run: until this run writes its own, the strip shows the run itself
  // and not that run's "terminó", which used to hide it for the first seconds.
  const deOtraCorrida =
    progreso !== null &&
    jobCorriendo !== null &&
    Date.parse(progreso.actualizado) < Math.floor(Date.parse(jobCorriendo.desde) / 1000) * 1000;

  if (!progreso || deOtraCorrida) {
    if (!jobCorriendo) return null;
    return (
      <Marco>
        <Punto tono="info" pulse />
        <Badge tono="info">en curso</Badge>
        {rotulo !== null && <span className="text-[12px] text-os-txt">{rotulo}</span>}
        {ahora !== null && (
          <span className="tnum text-[11px] text-os-mut2">
            {hace(ahora - new Date(jobCorriendo.desde).getTime())}
          </span>
        )}
      </Marco>
    );
  }

  if (progreso.estado === "termino") return null;

  const actualizadoMs = new Date(progreso.actualizado).getTime();
  const iniciadoMs = new Date(progreso.iniciado).getTime();
  const quieto =
    progreso.estado === "corriendo" && ahora !== null && ahora - actualizadoMs > SIN_NOVEDADES_MS;
  const tono: Tono = quieto ? "aviso" : ESTADO_TONO[progreso.estado];
  const total = typeof progreso.total === "number" && progreso.total > 0 ? progreso.total : null;
  const etapa = ETAPA[progreso.paso] ?? progreso.paso;

  return (
    <Marco>
      <Punto tono={tono} pulse={progreso.estado === "corriendo" && !quieto} />
      <Badge tono={tono}>{quieto ? "sin novedades" : etapa}</Badge>
      {rotulo !== null && <span className="text-[12px] text-os-txt">{rotulo}</span>}

      {total !== null ? (
        <span className="tnum text-[12px] text-os-txt">
          {progreso.hechos} de {total} {progreso.unidad}
        </span>
      ) : (
        progreso.hechos > 0 && (
          <span className="tnum text-[12px] text-os-txt">
            {progreso.hechos} {progreso.unidad}
          </span>
        )
      )}

      {progreso.salteados > 0 && (
        <span className="tnum text-[11px] text-os-mut2">
          {progreso.salteados} {progreso.salteados === 1 ? "salteado" : "salteados"}
        </span>
      )}

      {ahora !== null && (
        <span className="tnum text-[11px] text-os-mut2">{hace(ahora - iniciadoMs)}</span>
      )}

      {progreso.actual !== null && progreso.actual !== "" && (
        <span className="min-w-0 basis-full truncate text-[12px] text-os-mut">{progreso.actual}</span>
      )}

      {/* A bar needs a denominator that came from the file. The track is the
          same shape `Barras` draws, so a proportion reads the same everywhere;
          what it cannot express is this one's aria contract. */}
      {total !== null && (
        <div
          role="progressbar"
          aria-valuemin={0}
          aria-valuemax={total}
          aria-valuenow={progreso.hechos}
          aria-label={etapa}
          className="h-1 w-full overflow-hidden rounded-full bg-os-panel2"
        >
          <div
            className="h-full rounded-full bg-os-accent-soft transition-[width] duration-500"
            style={{ width: `${Math.min(100, (progreso.hechos / total) * 100)}%` }}
          />
        </div>
      )}

      {progreso.estado === "fallo" && (
        <pre className="max-h-48 w-full overflow-auto text-[12px] leading-relaxed whitespace-pre-wrap text-os-danger">
          {progreso.detalle ?? "Falló y no dejó detalle."}
        </pre>
      )}
    </Marco>
  );
}

function Marco({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex flex-wrap items-center gap-x-3 gap-y-2 rounded-os border border-os-line bg-os-panel px-4 py-3">
      {children}
    </div>
  );
}
