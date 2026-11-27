"use client";

import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { Badge, Punto, campo } from "@/components/primitivas";
import { idDeYoutube } from "@/lib/modulos/clips";

/**
 * Pick a recording on this machine and ask for its clips.
 *
 * The name is a field and not a derivation the person cannot see, because it is
 * the folder every later screen is addressed by. It is filled in from the
 * filename so the common case is one click, and it stays editable so a
 * recording can be filed under the name the person actually uses
 * (`<AAAA-MM-DD>-<tema>`, as `sacar-clips` names its folders).
 *
 * The link to the full video on YouTube is optional and goes into the new
 * plan. A clip only needs it to end with the full video's thumbnail
 * (`miniatura: true`); it can be added later from the video's screen.
 *
 * After the engine accepts the run the folder does not exist yet, so this does
 * not navigate into a page that would 404. It asks the server again until the
 * folder shows up in the list and then goes there -- waiting on the thing
 * itself rather than on a guessed delay.
 */

/** Only what a folder name can be, per the repository's own guard. */
const SEGURO = /^[A-Za-z0-9._-]{1,120}$/;

/** How many times to ask again for the folder before giving up. Two minutes. */
const ESPERAS = 60;

/** The folder name a recording gets by default: its filename, made safe. */
export function nombreDe(ruta: string): string {
  const base = ruta.split(/[\\/]/).pop() ?? "";
  return base
    .replace(/\.[^.]+$/, "")
    .replace(/[^A-Za-z0-9._-]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 120);
}

/** The filename on its own. The full path is noise on a screen that lists one folder. */
function soloNombre(ruta: string): string {
  return ruta.split(/[\\/]/).pop() ?? ruta;
}

export function Arranque({
  videos,
  existentes,
}: {
  /** Absolute paths, as the engine takes them. */
  videos: string[];
  /** The folders that already exist, to wait for a new one and to flag a collision. */
  existentes: string[];
}) {
  const router = useRouter();
  const [video, setVideo] = useState(videos[0] ?? "");
  const [nombre, setNombre] = useState(() => nombreDe(videos[0] ?? ""));
  const [link, setLink] = useState("");
  const [lanzando, setLanzando] = useState(false);
  const [fallo, setFallo] = useState<string | null>(null);
  const [esperando, setEsperando] = useState<string | null>(null);

  // Bounded, because a run that dies before writing anything would otherwise
  // leave this asking the server forever. Giving up puts the form back rather
  // than leaving a spinner over nothing.
  const intentos = useRef(0);
  useEffect(() => {
    if (esperando === null) return;
    if (existentes.includes(esperando)) {
      router.push(`/contenido/${esperando}`);
      return;
    }
    if (intentos.current >= ESPERAS) {
      setEsperando(null);
      return;
    }
    intentos.current += 1;
    const id = setTimeout(() => router.refresh(), 2000);
    return () => clearTimeout(id);
  }, [esperando, existentes, router]);

  const linkLimpio = link.trim();
  const linkValido = linkLimpio === "" || idDeYoutube(linkLimpio) !== null;
  const valido = SEGURO.test(nombre) && linkValido;
  const motivo = !SEGURO.test(nombre)
    ? "El nombre solo admite letras, números, punto, guion y guion bajo."
    : !linkValido
      ? "El link no es de un video de YouTube."
      : undefined;

  const generar = async () => {
    if (lanzando || !valido || video === "") return;
    setLanzando(true);
    setFallo(null);
    try {
      const r = await fetch("/api/clips/generar", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ slug: nombre, video, ...(linkLimpio !== "" ? { videoYoutube: linkLimpio } : {}) }),
      });
      const json = (await r.json().catch((error: unknown) => ({ error: `Respuesta ilegible (${String(error)})` }))) as {
        jobId?: string;
        error?: string;
      };
      if (!r.ok || !json.jobId) {
        setFallo(json.error ?? `Error ${r.status}`);
        return;
      }
      setEsperando(nombre);
      router.refresh();
    } catch (error) {
      setFallo(`No pude hablar con el panel: ${error instanceof Error ? error.message : String(error)}`);
    } finally {
      setLanzando(false);
    }
  };

  return (
    <div className="flex flex-col gap-2">
      <div className="flex flex-wrap items-center gap-2">
        <select
          value={video}
          onChange={(e) => {
            setVideo(e.target.value);
            setNombre(nombreDe(e.target.value));
          }}
          className="min-w-0 flex-1 rounded-os-sm border border-os-line bg-os-bg2 px-3 py-2 text-[13px] text-os-txt outline-none transition-colors focus:border-os-accent-soft"
        >
          {videos.map((ruta) => (
            <option key={ruta} value={ruta}>
              {soloNombre(ruta)}
            </option>
          ))}
        </select>

        <input
          value={nombre}
          onChange={(e) => setNombre(e.target.value)}
          maxLength={120}
          placeholder="Nombre"
          title="Con este nombre queda archivado el video"
          className="w-52 rounded-os-sm border border-os-line bg-os-bg2 px-3 py-2 font-mono text-[12px] text-os-txt outline-none transition-colors placeholder:text-os-mut2 focus:border-os-accent-soft"
        />

        {existentes.includes(nombre) && <Badge tono="info">ya existe</Badge>}

        {esperando !== null ? (
          <span className="flex items-center gap-2 px-2 text-[12px] text-os-mut">
            <Punto tono="info" pulse />
            en curso
          </span>
        ) : (
          <button
            type="button"
            onClick={() => void generar()}
            disabled={lanzando || !valido || video === ""}
            title={motivo}
            className="rounded-os-sm bg-os-accent px-4 py-2 text-[13px] font-medium text-os-on-accent transition-colors hover:bg-os-accent-hover disabled:cursor-not-allowed disabled:opacity-40"
          >
            {lanzando ? "Arrancando…" : "Hacer los clips"}
          </button>
        )}
      </div>

      <div className="flex flex-wrap items-center gap-2">
        <input
          value={link}
          onChange={(e) => setLink(e.target.value)}
          maxLength={500}
          placeholder="Link del video en YouTube (opcional)"
          aria-label="Link del video en YouTube"
          title="Opcional. Hace falta solo para el clip que termina con la miniatura del video completo."
          className={`min-w-0 flex-1 ${campo}`}
        />
        {!linkValido && <Badge tono="aviso">no es un link de YouTube</Badge>}
      </div>

      {fallo && (
        <p className="rounded-os-sm border border-os-line bg-os-warn-dim px-3 py-2 text-[12px] text-os-warn">
          {fallo}
        </p>
      )}
    </div>
  );
}
