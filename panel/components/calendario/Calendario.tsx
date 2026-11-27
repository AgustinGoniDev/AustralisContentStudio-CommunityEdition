"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { FaltaGhl } from "@/components/publicar/FaltaGhl";
import { Badge, Vacio, type Tono } from "@/components/primitivas";
import { diaIso, lunesDe, type ItemCalendario } from "@/lib/modulos/calendario";
import type { LecturaCalendario } from "@/lib/modulos/calendario.repo";

/**
 * A week in seven columns, or four weeks as a list. Asks the server for the
 * range on every change; nothing is cached here, because the Social Planner
 * can change from GoHighLevel's own screens.
 */

type Vista = "semana" | "lista";

const DIAS = ["lun", "mar", "mié", "jue", "vie", "sáb", "dom"];

const TONO: Record<string, Tono> = {
  published: "ok",
  publicado: "ok",
  scheduled: "info",
  programado: "info",
  programando: "info",
  failed: "falla",
  revisar: "aviso",
  draft: "neutro",
};

function sumarDias(fecha: Date, dias: number): Date {
  const d = new Date(fecha);
  d.setDate(d.getDate() + dias);
  return d;
}

function hora(iso: string | null): string {
  if (!iso) return "";
  return new Date(iso).toLocaleTimeString("es", { hour: "2-digit", minute: "2-digit" });
}

function diaLargo(fecha: Date): string {
  return fecha.toLocaleDateString("es", { weekday: "long", day: "numeric", month: "long" });
}

export function Calendario({ faltan }: { faltan: string[] }) {
  const [vista, setVista] = useState<Vista>("semana");
  const [lunes, setLunes] = useState<Date | null>(null);
  const [lectura, setLectura] = useState<LecturaCalendario | null>(null);
  const [cargando, setCargando] = useState(false);
  const [fallo, setFallo] = useState<string | null>(null);

  // The week is computed on the client: it is this computer's calendar, not the server's.
  useEffect(() => setLunes(lunesDe(new Date())), []);

  const dias = vista === "semana" ? 7 : 28;

  const cargar = useCallback(async (desde: Date, cuantos: number, signal: AbortSignal) => {
    setCargando(true);
    setFallo(null);
    try {
      const hasta = sumarDias(desde, cuantos);
      const r = await fetch(`/api/calendario?desde=${encodeURIComponent(desde.toISOString())}&hasta=${encodeURIComponent(hasta.toISOString())}`, {
        signal,
      });
      const json = (await r.json()) as LecturaCalendario & { error?: string };
      if (!r.ok) setFallo(json.error ?? `Error ${r.status}`);
      else setLectura(json);
    } catch (error) {
      if (!(error instanceof DOMException && error.name === "AbortError")) {
        setFallo(`No pude leer el calendario: ${error instanceof Error ? error.message : String(error)}`);
      }
    } finally {
      setCargando(false);
    }
  }, []);

  useEffect(() => {
    if (!lunes) return;
    const controller = new AbortController();
    void cargar(lunes, dias, controller.signal);
    return () => controller.abort();
  }, [lunes, dias, cargar]);

  if (!lunes) return null;
  const items = lectura?.items ?? [];
  const porDia = new Map<string, ItemCalendario[]>();
  for (const item of items) {
    if (!item.cuando) continue;
    const clave = diaIso(new Date(item.cuando));
    porDia.set(clave, [...(porDia.get(clave) ?? []), item]);
  }
  const fin = sumarDias(lunes, dias - 1);

  return (
    <div className="flex flex-col gap-4">
      {lectura?.sinGhl?.tipo === "falta_configurar" && (
        <FaltaGhl faltan={faltan.length > 0 ? faltan : [lectura.sinGhl.detalle]} que="el calendario muestra solo lo que salió desde el panel" />
      )}
      {lectura?.sinGhl?.tipo === "error" && (
        <p className="rounded-os-sm border border-os-line bg-os-warn-dim px-3 py-2 text-[12px] text-os-warn">
          GoHighLevel no respondió: {lectura.sinGhl.detalle}
        </p>
      )}
      {lectura?.parcial && (
        <p className="text-[12px] text-os-warn">GoHighLevel devolvió el máximo de 100 publicaciones: puede haber más en este rango.</p>
      )}
      {fallo && <p className="text-[12px] text-os-danger">{fallo}</p>}

      <div className="flex flex-wrap items-center gap-2">
        <button type="button" onClick={() => setLunes(sumarDias(lunes, -7))} className="rounded-os-sm border border-os-line px-3 py-1.5 text-[13px]">
          ← Anterior
        </button>
        <button type="button" onClick={() => setLunes(lunesDe(new Date()))} className="rounded-os-sm border border-os-line px-3 py-1.5 text-[13px]">
          Esta semana
        </button>
        <button type="button" onClick={() => setLunes(sumarDias(lunes, 7))} className="rounded-os-sm border border-os-line px-3 py-1.5 text-[13px]">
          Siguiente →
        </button>
        <span className="text-[13px] text-os-mut">
          {lunes.toLocaleDateString("es", { day: "numeric", month: "short" })} a {fin.toLocaleDateString("es", { day: "numeric", month: "short", year: "numeric" })}
        </span>
        {cargando && <Badge tono="info">leyendo</Badge>}
        <div className="ml-auto flex gap-1">
          {(["semana", "lista"] as const).map((v) => (
            <button
              key={v}
              type="button"
              onClick={() => setVista(v)}
              aria-pressed={vista === v}
              className={`rounded-os-sm px-3 py-1.5 text-[13px] ${vista === v ? "bg-os-accent-dim text-os-accent" : "border border-os-line text-os-mut"}`}
            >
              {v === "semana" ? "Semana" : "Lista (4 semanas)"}
            </button>
          ))}
        </div>
      </div>

      {vista === "semana" ? (
        <div className="grid gap-2 md:grid-cols-7">
          {DIAS.map((nombre, i) => {
            const dia = sumarDias(lunes, i);
            const delDia = porDia.get(diaIso(dia)) ?? [];
            return (
              <div key={nombre} className="min-h-32 rounded-os-sm border border-os-line bg-os-panel p-2" data-dia={diaIso(dia)}>
                <div className="eyebrow mb-2">
                  {nombre} {dia.getDate()}
                </div>
                <ul className="flex flex-col gap-1.5">
                  {delDia.map((item) => (
                    <li key={`${item.id}-${item.red}`} title={item.texto} className="rounded border border-os-line px-2 py-1 text-[11px] leading-snug">
                      <div className="flex items-center gap-1">
                        <span className="tnum font-mono text-os-mut2">{hora(item.cuando)}</span>
                        <span className="truncate font-medium text-os-txt">{item.red}</span>
                      </div>
                      <Badge tono={TONO[item.estado] ?? "neutro"}>{item.estado}</Badge>
                      {item.clip && <div className="truncate text-os-mut">clip {item.clip.numeroClip} · {item.clip.slug}</div>}
                    </li>
                  ))}
                </ul>
              </div>
            );
          })}
        </div>
      ) : items.length === 0 ? (
        <Vacio titulo="Nada en estas cuatro semanas">Lo que se programe en GoHighLevel, desde el panel o desde su pantalla, aparece acá.</Vacio>
      ) : (
        <ul className="flex flex-col gap-2">
          {items.map((item) => (
            <li key={`${item.id}-${item.red}`} className="flex flex-wrap items-center gap-3 rounded-os-sm border border-os-line px-3 py-2 text-[13px]">
              <span className="w-56 text-os-mut">
                {item.cuando ? `${diaLargo(new Date(item.cuando))}, ${hora(item.cuando)}` : "sin fecha"}
              </span>
              <span className="w-32 font-medium">{item.red}</span>
              <Badge tono={TONO[item.estado] ?? "neutro"}>{item.estado}</Badge>
              {item.soloLocal && <Badge tono="neutro">solo en el panel</Badge>}
              <span className="min-w-0 flex-1 truncate text-os-mut">{item.texto}</span>
              {item.clip && (
                <Link href={`/contenido/${item.clip.slug}`} className="text-[12px] text-os-accent underline underline-offset-2">
                  clip {item.clip.numeroClip}
                </Link>
              )}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
