"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { Card } from "@/components/Card";
import { mmss } from "@/components/clips/formato";
import { FaltaGhl } from "@/components/publicar/FaltaGhl";
import { Badge, Vacio, campo, type Tono } from "@/components/primitivas";
import {
  ESTADO_SALIDA_NOMBRE,
  LARGO_TITULO_YT,
  REDES_CLIP,
  RED_NOMBRE,
  SIN_PROBAR,
  etiquetaBoton,
  idSalida,
  type EstadoSalida,
  type RedClip,
  type RespuestaPublicar,
} from "@/lib/modulos/publicar";
import type { ClipEnPublicar, EstadoPublicar } from "@/lib/modulos/publicar.repo";

/**
 * The approved clips, one card each, with one chip per network and the form
 * to send the free ones. No preview step: the server runs ghl.py's dry run
 * with the exact arguments before it reserves or sends anything.
 */

const TONO_ESTADO: Record<EstadoSalida | "libre", Tono> = {
  libre: "neutro",
  programando: "info",
  programado: "ok",
  publicado: "ok",
  revisar: "aviso",
};

/** Tomorrow at 10:00 local time, as a datetime-local value. A suggestion the person changes. */
function sugerenciaFecha(): string {
  const d = new Date();
  d.setDate(d.getDate() + 1);
  const dos = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${dos(d.getMonth() + 1)}-${dos(d.getDate())}T10:00`;
}

/** A datetime-local value as an ISO instant with this computer's offset. */
function isoConZona(local: string): string | null {
  const fecha = new Date(local);
  return Number.isNaN(fecha.getTime()) ? null : fecha.toISOString();
}

function fechaLegible(iso: string | undefined): string {
  if (!iso) return "";
  const t = Date.parse(iso);
  return Number.isNaN(t) ? iso : new Date(t).toLocaleString("es", { dateStyle: "medium", timeStyle: "short" });
}

async function leerRespuesta(r: Response): Promise<{ ok: true; datos: unknown } | { ok: false; mensaje: string }> {
  let json: unknown;
  try {
    json = await r.json();
  } catch (error) {
    return { ok: false, mensaje: `El panel respondió ${r.status} sin un cuerpo legible (${String(error)}).` };
  }
  if (r.ok) return { ok: true, datos: json };
  const e = json as { error?: string; detalle?: string | null };
  return { ok: false, mensaje: [e.error ?? `Error ${r.status}`, e.detalle].filter(Boolean).join(" ") };
}

export function Publicar({ inicial }: { inicial: EstadoPublicar }) {
  const router = useRouter();
  const { clips, ghl, sinBase } = inicial;

  return (
    <div className="flex flex-col gap-5">
      {!ghl.listo && <FaltaGhl faltan={ghl.faltan} que="publicar está apagado" />}
      {sinBase && <p className="rounded-os-sm border border-os-line bg-os-warn-dim px-3 py-2 text-[12px] text-os-warn">{sinBase}</p>}
      {clips.length === 0 ? (
        <Vacio titulo="No hay clips aprobados">
          Un clip aparece acá cuando se aprueba en su pantalla, en Clips, para el render que hay en disco. Si se rehace después de
          aprobarlo, vuelve a pendiente.
        </Vacio>
      ) : (
        clips.map((clip) => <TarjetaClip key={clip.piezaId} clip={clip} redesConfiguradas={ghl.listo ? ghl.redes : []} onCambio={() => router.refresh()} />)
      )}
    </div>
  );
}

function TarjetaClip({ clip, redesConfiguradas, onCambio }: { clip: ClipEnPublicar; redesConfiguradas: RedClip[]; onCambio: () => void }) {
  const libres = REDES_CLIP.filter((red) => !clip.salidas[red] && redesConfiguradas.includes(red));
  const [elegidas, setElegidas] = useState<RedClip[]>([]);
  const [textos, setTextos] = useState<Record<RedClip, string>>({ tiktok: clip.titulo, youtube: clip.titulo, instagram: clip.titulo });
  const [tituloYt, setTituloYt] = useState(clip.titulo.slice(0, LARGO_TITULO_YT));
  const [modo, setModo] = useState<"ahora" | "programar">("programar");
  const [fecha, setFecha] = useState(sugerenciaFecha);
  const [enviando, setEnviando] = useState(false);
  const [mensaje, setMensaje] = useState<{ tono: Tono; texto: string } | null>(null);

  const instante = modo === "programar" ? isoConZona(fecha) : null;
  const etiqueta = etiquetaBoton(elegidas, modo === "ahora" ? { tipo: "ahora" } : { tipo: "programar", fecha: new Date(fecha) });
  const invalido = elegidas.length === 0 || (modo === "programar" && instante === null) || elegidas.some((r) => textos[r].trim() === "");

  const alternar = (red: RedClip) => setElegidas((previas) => (previas.includes(red) ? previas.filter((r) => r !== red) : [...previas, red]));

  const enviar = async () => {
    if (invalido || enviando) return;
    setEnviando(true);
    setMensaje(null);
    try {
      const destinos: Record<string, unknown> = {};
      for (const red of elegidas) destinos[red] = red === "youtube" ? { texto: textos.youtube, titulo: tituloYt } : { texto: textos[red] };
      const r = await fetch("/api/publicar", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          slug: clip.slug,
          numeroClip: clip.numeroClip,
          destinos,
          cuando: modo === "ahora" ? { tipo: "ahora" } : { tipo: "programar", fecha: instante },
        }),
      });
      const leida = await leerRespuesta(r);
      if (!leida.ok) {
        setMensaje({ tono: "falla", texto: leida.mensaje });
        return;
      }
      const { resultados } = leida.datos as RespuestaPublicar;
      setMensaje({
        tono: resultados.every((x) => x.ok) ? "ok" : "aviso",
        texto: resultados.map((x) => `${RED_NOMBRE[x.red]}: ${x.mensaje}`).join(" · "),
      });
      setElegidas([]);
      onCambio();
    } catch (error) {
      setMensaje({ tono: "falla", texto: `No pude hablar con el panel: ${error instanceof Error ? error.message : String(error)}` });
    } finally {
      setEnviando(false);
    }
  };

  const liberar = async (red: RedClip) => {
    try {
      const r = await fetch(`/api/publicar?id=${encodeURIComponent(idSalida(clip.slug, clip.numeroClip, red))}`, { method: "DELETE" });
      const leida = await leerRespuesta(r);
      setMensaje(leida.ok ? { tono: "ok", texto: `${RED_NOMBRE[red]} quedó libre.` } : { tono: "falla", texto: leida.mensaje });
      if (leida.ok) onCambio();
    } catch (error) {
      setMensaje({ tono: "falla", texto: `No pude hablar con el panel: ${error instanceof Error ? error.message : String(error)}` });
    }
  };

  return (
    <Card spot={false} className="flex flex-col gap-4">
      <div className="grid gap-4 sm:grid-cols-[140px_1fr]">
        <video
          src={`/api/clips/video?slug=${encodeURIComponent(clip.slug)}&archivo=${encodeURIComponent(clip.archivo)}&v=${clip.huella}`}
          controls
          muted
          playsInline
          preload="metadata"
          className="w-full rounded-os-sm border border-os-line bg-os-bg2"
        />
        <div className="flex min-w-0 flex-col gap-3">
          <div>
            <div className="eyebrow tnum">
              {clip.slug} · clip {String(clip.numeroClip).padStart(2, "0")}
              {clip.duracion !== null && ` · ${mmss(clip.duracion)}`}
            </div>
            <h2 className="mt-1 text-[15px] font-semibold tracking-tight">{clip.titulo}</h2>
            {clip.nota && <p className="mt-1 border-l-2 border-os-line pl-3 text-[12px] text-os-mut">{clip.nota}</p>}
          </div>

          <ul className="flex flex-col gap-1.5">
            {REDES_CLIP.map((red) => {
              const fila = clip.salidas[red];
              const estado = fila?.estado ?? "libre";
              const fallo = clip.fallos[red];
              return (
                <li key={red} className="flex flex-wrap items-center gap-2 text-[12px]">
                  <span className="w-28 text-os-txt">{RED_NOMBRE[red]}</span>
                  <Badge tono={TONO_ESTADO[estado]}>{ESTADO_SALIDA_NOMBRE[estado]}</Badge>
                  {SIN_PROBAR[red] && <Badge tono="aviso">{SIN_PROBAR[red]}</Badge>}
                  {fila?.fecha && <span className="text-os-mut">para el {fechaLegible(fila.fecha)}</span>}
                  {fila?.ghlPostId && <span className="font-mono text-[10px] text-os-mut2">post {fila.ghlPostId}</span>}
                  {(estado === "revisar" || estado === "programando") && (
                    <button type="button" onClick={() => void liberar(red)} className="text-os-accent underline underline-offset-2">
                      Ya revisé GoHighLevel: liberar
                    </button>
                  )}
                  {fila?.motivo && <span className="basis-full text-os-warn">{fila.motivo}</span>}
                  {!fila && fallo && (
                    <span className="basis-full text-os-mut">
                      Último intento ({fechaLegible(fallo.ocurridoEn)}, código {fallo.codigo}): {fallo.error}
                    </span>
                  )}
                </li>
              );
            })}
          </ul>
        </div>
      </div>

      {libres.length > 0 && (
        <div className="flex flex-col gap-3 border-t border-os-line pt-4">
          <div className="flex flex-wrap gap-4">
            {libres.map((red) => (
              <label key={red} className="flex items-center gap-2 text-[13px] text-os-txt">
                <input type="checkbox" checked={elegidas.includes(red)} onChange={() => alternar(red)} className="size-4 accent-[var(--accent)]" />
                {RED_NOMBRE[red]}
              </label>
            ))}
          </div>

          {elegidas.includes("youtube") && (
            <label className="block">
              <span className="eyebrow">Título del Short</span>
              <input value={tituloYt} onChange={(e) => setTituloYt(e.target.value)} maxLength={LARGO_TITULO_YT} className={`mt-1 ${campo}`} />
            </label>
          )}
          {elegidas.map((red) => (
            <label key={red} className="block">
              <span className="eyebrow">Texto para {RED_NOMBRE[red]}</span>
              <textarea
                value={textos[red]}
                onChange={(e) => setTextos((previos) => ({ ...previos, [red]: e.target.value }))}
                maxLength={red === "youtube" ? 5000 : 2200}
                rows={3}
                className={`mt-1 ${campo}`}
              />
            </label>
          ))}

          <div className="flex flex-wrap items-center gap-3">
            <select value={modo} onChange={(e) => setModo(e.target.value === "ahora" ? "ahora" : "programar")} className={`${campo} w-auto`}>
              <option value="programar">Programar</option>
              <option value="ahora">Publicar ahora</option>
            </select>
            {modo === "programar" && (
              <input type="datetime-local" value={fecha} onChange={(e) => setFecha(e.target.value)} className={`${campo} w-auto`} />
            )}
            <button
              type="button"
              onClick={() => void enviar()}
              disabled={invalido || enviando}
              className="rounded-os-sm bg-os-accent px-4 py-2 text-[13px] font-medium text-os-on-accent transition-colors hover:bg-os-accent-hover disabled:cursor-not-allowed disabled:opacity-40"
            >
              {enviando ? "Ensayando y enviando…" : etiqueta}
            </button>
          </div>
        </div>
      )}

      {mensaje && (
        <p
          className={`rounded-os-sm border border-os-line px-3 py-2 text-[12px] ${
            mensaje.tono === "ok" ? "text-os-accent" : mensaje.tono === "falla" ? "text-os-danger" : "bg-os-warn-dim text-os-warn"
          }`}
        >
          {mensaje.texto}
        </p>
      )}
    </Card>
  );
}
