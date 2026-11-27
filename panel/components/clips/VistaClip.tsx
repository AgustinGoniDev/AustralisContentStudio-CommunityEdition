"use client";

import Link from "next/link";
import { Card } from "@/components/Card";
import { VELOCIDADES, mmss, velocidadTexto } from "@/components/clips/formato";
import { Badge, Vacio, campo, type Tono } from "@/components/primitivas";
import type { CatalogoLlamados, ClipEfectivo, EstadoRender, Momento } from "@/lib/modulos/clips";
import type { VeredictoClip } from "@/lib/modulos/curar";

/**
 * One clip: the player on the left, and on the right everything decided about
 * it -- what it says, how fast it goes, how it closes, whether it goes at all,
 * and whether it is good enough to publish. "Guardar y rehacer este clip"
 * renders that clip and nothing else.
 *
 * The player does not touch `playbackRate`: the speed is baked into the file.
 */

/** One row of the plan, with its rendered clip when there is one on disk. */
export type Fila = {
  /** 1-based position in the plan, the same as `montaje.numero` and the file's prefix. */
  numero: number;
  momento: Momento | null;
  clip: ClipEfectivo | null;
};

/**
 * Pending changes to one moment. Only the fields that differ from the file.
 * `llamado`: a word, false for none, or null for the catalog's default.
 */
export type EdicionClip = {
  titulo?: string;
  incluido?: boolean;
  velocidad?: number | null;
  llamado?: string | false | null;
  marca_agua?: boolean;
};

/** A clip's verdict as the screen holds it. `antes` is the verdict of an earlier render. */
export type Veredicto = {
  archivo: string;
  veredicto: VeredictoClip;
  nota: string;
  antes: VeredictoClip | null;
  huella: string | null;
};

export const TONO_VEREDICTO: Record<VeredictoClip, Tono> = {
  pendiente: "neutro",
  aprobado: "ok",
  rechazado: "falla",
};

/** Where the player asks for a file. The render's `huella` makes each render its own URL. */
export function fuenteDelClip(slug: string, clip: ClipEfectivo): string {
  const huella = clip.montaje?.huella;
  return (
    `/api/clips/video?slug=${encodeURIComponent(slug)}&archivo=${encodeURIComponent(clip.archivo)}` +
    (huella ? `&v=${encodeURIComponent(huella)}` : "")
  );
}

const SIN_LLAMADO = "__sin__";
const POR_DEFECTO = "__defecto__";

export function VistaClip({
  slug,
  fila,
  posicion,
  total,
  edicion,
  velocidadVideo,
  llamados,
  estadoRender,
  rehaciendo,
  veredicto,
  nota,
  sonido,
  puedeDecidir,
  decidiendo,
  bloqueo,
  lanzando,
  haySiguiente,
  onSonido,
  onEditar,
  onGuardarYRehacer,
  onNota,
  onDecidir,
  onSiguiente,
}: {
  slug: string;
  fila: Fila;
  posicion: number;
  total: number;
  edicion: EdicionClip | undefined;
  /** The video's speed as saved: what "La del video" means for this clip. */
  velocidadVideo: number;
  llamados: CatalogoLlamados;
  estadoRender: EstadoRender;
  rehaciendo: boolean;
  veredicto: Veredicto | null;
  nota: string;
  sonido: boolean;
  puedeDecidir: boolean;
  decidiendo: boolean;
  bloqueo: { porque: string; aviso: string | null } | null;
  lanzando: boolean;
  haySiguiente: boolean;
  onSonido: (sonido: boolean) => void;
  onEditar: (cambio: EdicionClip) => void;
  onGuardarYRehacer: () => void;
  onNota: (nota: string) => void;
  onDecidir: (veredicto: VeredictoClip) => void;
  onSiguiente: () => void;
}) {
  const { momento, clip } = fila;
  const titulo = edicion?.titulo ?? momento?.titulo ?? clip?.montaje?.titulo ?? clip?.archivo ?? "";
  const incluido = edicion?.incluido ?? momento?.incluido !== false;
  const velocidad = edicion?.velocidad !== undefined ? edicion.velocidad : (momento?.velocidad ?? null);
  const llamado = edicion?.llamado !== undefined ? edicion.llamado : (momento?.llamado ?? null);
  const marcaAgua = edicion?.marca_agua ?? momento?.marca_agua !== false;
  const sucio = edicion !== undefined;
  const tituloVacio = titulo.trim() === "";
  const actual: VeredictoClip = veredicto?.veredicto ?? "pendiente";

  const velocidades = velocidad === null || VELOCIDADES.includes(velocidad) ? VELOCIDADES : [...VELOCIDADES, velocidad].sort((a, b) => a - b);
  // A word written by hand that the catalog does not have is shown as it is; montar.py will refuse it.
  const palabras = typeof llamado === "string" && !llamados.palabras.includes(llamado) ? [...llamados.palabras, llamado] : llamados.palabras;
  const valorLlamado = llamado === false ? SIN_LLAMADO : llamado === null ? POR_DEFECTO : llamado;
  const motivoRehacer = bloqueo?.porque ?? (tituloVacio ? "El título no puede quedar vacío." : undefined);
  const cierre = clip?.montaje ? (clip.montaje.llamado ? `llamado ${clip.montaje.llamado}` : "sin llamado") : null;

  return (
    <div className="flex flex-col gap-5">
      <div className="grid gap-5 lg:grid-cols-[minmax(0,360px)_1fr]">
        {clip ? (
          // `key` forces a fresh element per render: without it the browser keeps playing the previous source.
          <video
            key={fuenteDelClip(slug, clip)}
            src={fuenteDelClip(slug, clip)}
            controls
            autoPlay
            muted={!sonido}
            playsInline
            onVolumeChange={(e) => onSonido(!e.currentTarget.muted)}
            className="max-h-[70vh] w-full rounded-os border border-os-line bg-os-bg2"
          />
        ) : (
          <Vacio titulo={incluido ? "Este momento todavía no tiene clip" : "Este momento no va"}>
            {incluido ? "Se genera con «Guardar y rehacer este clip»." : "Está destildado, así que no se genera. Tildá «Va» y rehacelo para tenerlo."}
          </Vacio>
        )}

        <Card spot={false} className="flex flex-col gap-4">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div className="eyebrow tnum" title={`${posicion + 1} de ${total}`}>
              Clip {String(fila.numero).padStart(2, "0")}
              {clip?.montaje && ` · ${mmss(clip.montaje.duracion)}`}
              {cierre && ` · ${cierre}`}
            </div>
            <div className="flex flex-wrap items-center justify-end gap-1.5">
              {clip && <Badge tono={TONO_VEREDICTO[actual]}>{actual}</Badge>}
              {veredicto?.antes && <Badge tono="neutro">antes: {veredicto.antes}</Badge>}
              {estadoRender === "desactualizado" && <Badge tono="aviso">desactualizado</Badge>}
              {rehaciendo && <Badge tono="info">rehaciendo…</Badge>}
              {sucio && <Badge tono="aviso">sin guardar</Badge>}
            </div>
          </div>

          {clip?.montaje?.avisos?.map((aviso) => (
            <p key={aviso} className="text-[12px] text-os-warn">
              {aviso}
            </p>
          ))}

          {momento ? (
            <>
              <label className="block">
                <span className="eyebrow">Título</span>
                <input value={titulo} onChange={(e) => onEditar({ titulo: e.target.value })} maxLength={200} className={`mt-1 ${campo}`} />
              </label>

              <div className="grid gap-3 sm:grid-cols-2">
                <label className="block">
                  <span className="eyebrow">Velocidad</span>
                  <select
                    value={velocidad === null ? "" : String(velocidad)}
                    onChange={(e) => onEditar({ velocidad: e.target.value === "" ? null : Number(e.target.value) })}
                    className={`mt-1 ${campo}`}
                  >
                    <option value="">La del video ({velocidadTexto(velocidadVideo)})</option>
                    {velocidades.map((v) => (
                      <option key={v} value={String(v)}>
                        {velocidadTexto(v)}
                      </option>
                    ))}
                  </select>
                </label>

                <label className="block">
                  <span className="eyebrow">Llamado del cierre</span>
                  <select
                    value={valorLlamado}
                    onChange={(e) =>
                      onEditar({ llamado: e.target.value === SIN_LLAMADO ? false : e.target.value === POR_DEFECTO ? null : e.target.value })
                    }
                    title="La palabra que la caja del cierre pide comentar, del catálogo de brand/llamados.json"
                    className={`mt-1 ${campo}`}
                  >
                    <option value={POR_DEFECTO}>
                      {llamados.porDefecto ? `El de siempre (${llamados.porDefecto})` : "El de siempre (el catálogo está vacío)"}
                    </option>
                    {palabras.map((palabra) => (
                      <option key={palabra} value={palabra}>
                        {palabra}
                      </option>
                    ))}
                    <option value={SIN_LLAMADO}>Sin llamado</option>
                  </select>
                </label>
              </div>

              <div className="flex flex-wrap items-center gap-5">
                <label className="flex items-center gap-2 text-[13px] text-os-txt" title="Se genera el clip de este momento">
                  <input type="checkbox" checked={incluido} onChange={(e) => onEditar({ incluido: e.target.checked })} className="size-4 accent-[var(--accent)]" />
                  Va
                </label>
                <label className="flex items-center gap-2 text-[13px] text-os-txt" title="La marca de agua de brand/brand.json">
                  <input
                    type="checkbox"
                    checked={marcaAgua}
                    onChange={(e) => onEditar({ marca_agua: e.target.checked })}
                    className="size-4 accent-[var(--accent)]"
                  />
                  Marca de agua
                </label>
              </div>
              {llamados.problema && <p className="text-[12px] text-os-warn">{llamados.problema}</p>}

              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  onClick={onGuardarYRehacer}
                  disabled={bloqueo !== null || lanzando || tituloVacio}
                  title={motivoRehacer}
                  className="rounded-os-sm border border-os-line px-3.5 py-2 text-[13px] font-medium text-os-txt transition-colors hover:border-os-accent-soft disabled:cursor-not-allowed disabled:opacity-40"
                >
                  {lanzando ? "Arrancando…" : "Guardar y rehacer este clip"}
                </button>
                {bloqueo?.aviso && <Badge tono="aviso">{bloqueo.aviso}</Badge>}
              </div>
            </>
          ) : (
            <h2 className="text-[16px] font-semibold tracking-tight">{titulo}</h2>
          )}

          <div className="mt-auto flex flex-col gap-3 border-t border-os-line pt-4">
            {veredicto !== null && veredicto.nota !== "" && <p className="border-l-2 border-os-line pl-3 text-[12px] text-os-mut">{veredicto.nota}</p>}
            <input
              value={nota}
              onChange={(e) => onNota(e.target.value)}
              maxLength={500}
              placeholder="Nota"
              title="Se guarda junto con el veredicto"
              disabled={!clip}
              className={`${campo} disabled:opacity-40`}
            />
            <div className="flex flex-wrap items-center gap-2">
              <Boton onClick={() => onDecidir("rechazado")} disabled={!clip || decidiendo || !puedeDecidir} tecla="J" tono="falla">
                Descartar
              </Boton>
              <Boton onClick={() => onDecidir("aprobado")} disabled={!clip || decidiendo || !puedeDecidir} tecla="K" tono="ok">
                Aprobar
              </Boton>
              <Boton onClick={onSiguiente} disabled={!haySiguiente} tecla="L">
                Siguiente
              </Boton>
            </div>
          </div>
        </Card>
      </div>

      {clip !== null && actual === "aprobado" && (
        <div className="flex flex-wrap items-center gap-2 rounded-os-sm border border-os-line px-4 py-3 text-[13px] text-os-txt">
          <span>Aprobado ·</span>
          <Link href="/publicar" className="text-[13px] font-medium text-os-accent underline underline-offset-2">
            se publica desde Publicar →
          </Link>
        </div>
      )}
    </div>
  );
}

function Boton({
  children,
  onClick,
  disabled,
  tecla,
  tono,
}: {
  children: React.ReactNode;
  onClick: () => void;
  disabled?: boolean;
  /** The key that does the same thing, shown on the button. */
  tecla: string;
  tono?: "ok" | "falla";
}) {
  const color =
    tono === "ok"
      ? "bg-os-accent text-os-on-accent hover:bg-os-accent-hover"
      : tono === "falla"
        ? "border border-os-line text-os-danger hover:border-os-danger"
        : "border border-os-line text-os-mut hover:border-os-line2 hover:text-os-txt";
  return (
    <button
      type="button"
      onClick={onClick}
      // A click does not take the focus: the shortcuts are ignored while a button has it.
      onMouseDown={(e) => e.preventDefault()}
      disabled={disabled}
      className={`inline-flex items-center gap-2 rounded-os-sm px-3.5 py-2 text-[13px] font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-40 ${color}`}
    >
      {children}
      <kbd className="rounded border border-current/30 px-1.5 font-mono text-[10px] opacity-70">{tecla}</kbd>
    </button>
  );
}
