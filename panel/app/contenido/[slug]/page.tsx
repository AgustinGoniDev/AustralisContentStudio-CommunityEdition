import Link from "next/link";
import { notFound } from "next/navigation";
import { Editor } from "@/components/clips/Editor";
import { estadoDb } from "@/lib/db";
import { leerTrabajo } from "@/lib/modulos/clips.repo";
import { veredictosDe } from "@/lib/modulos/curar.repo";

export const dynamic = "force-dynamic";

/**
 * The editor of one video. Two reads from two places: the folder says what
 * exists, the database says what somebody already decided about it. A verdict
 * holds for the render it judged: a clip cut again comes back as pending.
 */
export default async function VideoPage({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  const trabajo = await leerTrabajo(slug);
  if (!trabajo) notFound();

  const db = estadoDb();
  const conDb = db.estado === "conectada";
  const veredictos = conDb ? await veredictosDe(slug, trabajo.clips) : [];

  return (
    <div className="mx-auto w-full max-w-6xl px-1 py-4">
      <Link href="/contenido" className="eyebrow hover:text-os-accent">
        ← Clips
      </Link>
      <Editor inicial={trabajo} veredictos={veredictos} puedeDecidir={conDb} motivoSinDecidir={conDb ? null : db.detalle} />
    </div>
  );
}
