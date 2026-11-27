import { Calendario } from "@/components/calendario/Calendario";
import { estadoGhl } from "@/lib/entorno";

export const dynamic = "force-dynamic";

/**
 * The calendar: what GoHighLevel's Social Planner has, by week or as a list,
 * next to what this panel sent. Reading needs only the key and the subaccount.
 */
export default function CalendarioPage() {
  const ghl = estadoGhl();
  return (
    <div className="mx-auto w-full max-w-6xl px-1 py-4">
      <h1 className="text-2xl font-semibold tracking-tight">Calendario</h1>
      <p className="mt-2 max-w-2xl text-[13px] leading-relaxed text-os-mut">
        Lo programado y lo publicado en el Social Planner de GoHighLevel, con la hora de esta computadora. Lo que salió desde el panel
        dice de qué clip viene.
      </p>
      <div className="mt-6">
        <Calendario faltan={ghl.faltan} />
      </div>
    </div>
  );
}
