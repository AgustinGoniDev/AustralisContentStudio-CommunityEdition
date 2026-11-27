import { Publicar } from "@/components/publicar/Publicar";
import { Ruta } from "@/components/primitivas";
import { leerEstadoPublicar } from "@/lib/modulos/publicar.repo";

export const dynamic = "force-dynamic";

/**
 * Publicar: the clips a person approved for their current render, and where
 * each network stands. The server runs every dry run before it reserves or
 * sends anything, and refuses with the reason when one does not pass.
 */
export default async function PublicarPage() {
  const estado = await leerEstadoPublicar();
  return (
    <div className="mx-auto w-full max-w-5xl px-1 py-4">
      <h1 className="text-2xl font-semibold tracking-tight">Publicar</h1>
      <p className="mt-2 max-w-2xl text-[13px] leading-relaxed text-os-mut">
        Los clips aprobados, para publicarlos ahora o programarlos en el Social Planner de GoHighLevel: TikTok, YouTube Shorts e
        Instagram. Cada red se manda una sola vez por clip. Cada botón dice qué sale y cuándo, y el panel ensaya con{" "}
        <Ruta>tools/ghl/ghl.py</Ruta> antes de mandar nada.
      </p>
      <div className="mt-6">
        <Publicar inicial={estado} />
      </div>
    </div>
  );
}
