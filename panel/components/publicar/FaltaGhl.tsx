import { Ruta } from "@/components/primitivas";

/** What GoHighLevel is missing, and where it gets connected. Shown by Publicar and Calendario. */
export function FaltaGhl({ faltan, que }: { faltan: string[]; que: string }) {
  return (
    <div className="rounded-os border border-os-line bg-os-warn-dim px-4 py-3 text-[13px] leading-relaxed text-os-warn">
      <p className="font-medium">GoHighLevel no está configurado: {que}.</p>
      <ul className="mt-2 list-disc space-y-1 pl-5 text-[12px]">
        {faltan.map((f) => (
          <li key={f}>{f}</li>
        ))}
      </ul>
      <p className="mt-2 text-[12px]">
        Se conecta pidiendo «conectá GoHighLevel» en el chat del estudio (<Ruta>/conectar</Ruta>). Las claves van en <Ruta>.env</Ruta>, desde el
        editor. Los clips siguen andando sin esto.
      </p>
    </div>
  );
}
