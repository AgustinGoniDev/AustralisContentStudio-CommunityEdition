import Link from "next/link";
import { Card } from "@/components/Card";
import { Arranque } from "@/components/clips/Arranque";
import { Badge, Encabezado, Punto, Ruta, Vacio, type Tono } from "@/components/primitivas";
import { PASO_ETIQUETA, type PasoClips } from "@/lib/modulos/clips";
import { listarTrabajos, listarVideosFuente } from "@/lib/modulos/clips.repo";

export const dynamic = "force-dynamic";

const PASO_TONO: Record<PasoClips, Tono> = {
  sin_transcripcion: "neutro",
  para_elegir: "aviso",
  para_cortar: "info",
  cortado: "ok",
};

/**
 * Choose a recording, or open one already worked on. The recordings are a
 * list and not a path to type: one wrong character in a path starts a run
 * that fails minutes later.
 */
export default async function ContenidoPage() {
  const [trabajos, fuentes] = await Promise.all([listarTrabajos(), listarVideosFuente()]);

  return (
    <div className="mx-auto w-full max-w-4xl px-1 py-4">
      <h1 className="text-2xl font-semibold tracking-tight">Clips</h1>
      <p className="mt-2 max-w-2xl text-[13px] leading-relaxed text-os-mut">
        Elegí una grabación y el panel la transcribe, elige los momentos que se sostienen solos con los criterios de{" "}
        <Ruta>sacar-clips</Ruta>, los afina y los monta. Después revisás cada clip y decidís cuáles salen.
      </p>

      <div className="mt-5">
        {fuentes.videos.length === 0 ? (
          <Vacio titulo="No hay grabaciones para elegir">
            El panel busca videos en las carpetas de <Ruta>config.json</Ruta>: <Ruta>folders.clips_source</Ruta> (la grabación
            vertical) y <Ruta>folders.recordings</Ruta>.{" "}
            {fuentes.carpetas.length === 0
              ? "Ninguna está configurada."
              : fuentes.carpetas.map((c) => (
                  <span key={c.ruta} className="mr-2">
                    <Ruta>{c.ruta}</Ruta>
                    {c.existe ? " (vacía)" : " (no existe)"}
                  </span>
                ))}
          </Vacio>
        ) : (
          <Arranque videos={fuentes.videos} existentes={trabajos.map((trabajo) => trabajo.slug)} />
        )}
      </div>

      <div className="mt-10">
        <Encabezado cuenta={trabajos.length}>Videos</Encabezado>
        {trabajos.length === 0 ? (
          <Vacio titulo="Todavía no hay ninguno">
            Cada video que se procesa queda en <Ruta>workspace/clips/&lt;nombre&gt;/</Ruta>, también los que se sacan con{" "}
            <Ruta>sacar-clips</Ruta> desde Claude Code.
          </Vacio>
        ) : (
          <ul className="space-y-2">
            {trabajos.map((trabajo) => (
              <li key={trabajo.slug}>
                <Link href={`/contenido/${trabajo.slug}`} className="block">
                  <Card spot={false} className="px-4! py-3! transition-colors hover:border-os-line2">
                    <div className="flex flex-wrap items-center gap-3">
                      <Punto tono={PASO_TONO[trabajo.paso]} />
                      <span className="text-[14px] font-semibold tracking-tight">{trabajo.slug}</span>
                      <Badge tono={PASO_TONO[trabajo.paso]}>{PASO_ETIQUETA[trabajo.paso]}</Badge>
                      <span className="tnum ml-auto font-mono text-[11px] text-os-mut2">
                        {trabajo.clips.length} {trabajo.clips.length === 1 ? "clip" : "clips"}
                      </span>
                    </div>
                  </Card>
                </Link>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}
