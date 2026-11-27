import { createReadStream } from "node:fs";
import { stat } from "node:fs/promises";
import { Readable } from "node:stream";
import { rutaClip } from "@/lib/modulos/clips.repo";

export const runtime = "nodejs";

/**
 * GET /api/clips/video?slug=&archivo=
 *
 * Serves one clip to the <video> element, with Range support so the browser
 * can seek. The path is validated by `rutaClip`: slug and file must be plain
 * names and resolve inside `workspace/clips/`, or the answer is 404 -- never a
 * file from anywhere else on the disk.
 */
export async function GET(request: Request): Promise<Response> {
  const url = new URL(request.url);
  const ruta = rutaClip(url.searchParams.get("slug") ?? "", url.searchParams.get("archivo") ?? "");
  if (!ruta) return new Response("No existe.", { status: 404 });

  let tamano: number;
  try {
    tamano = (await stat(ruta)).size;
  } catch (error) {
    if ((error as NodeJS.ErrnoException).code === "ENOENT") return new Response("No existe.", { status: 404 });
    throw error;
  }

  const cabeceras: Record<string, string> = {
    "Content-Type": "video/mp4",
    "Accept-Ranges": "bytes",
    "Cache-Control": "private, max-age=3600",
  };

  const rango = /^bytes=(\d*)-(\d*)$/.exec(request.headers.get("range") ?? "");
  if (rango) {
    const desde = rango[1] ? Number(rango[1]) : 0;
    const hasta = rango[2] ? Math.min(Number(rango[2]), tamano - 1) : tamano - 1;
    if (desde > hasta || desde >= tamano) {
      return new Response(null, { status: 416, headers: { "Content-Range": `bytes */${tamano}` } });
    }
    const flujo = Readable.toWeb(createReadStream(ruta, { start: desde, end: hasta })) as ReadableStream;
    return new Response(flujo, {
      status: 206,
      headers: {
        ...cabeceras,
        "Content-Range": `bytes ${desde}-${hasta}/${tamano}`,
        "Content-Length": String(hasta - desde + 1),
      },
    });
  }

  const flujo = Readable.toWeb(createReadStream(ruta)) as ReadableStream;
  return new Response(flujo, { status: 200, headers: { ...cabeceras, "Content-Length": String(tamano) } });
}
