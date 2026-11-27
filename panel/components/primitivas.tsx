/**
 * The small pieces every screen is built from.
 *
 * No internal imports on purpose: this file can be read on its own, and a
 * screen that needs a dot or a badge does not pull half the app with it.
 * Nothing here holds state; they are shapes, not behaviour.
 */

export type Tono = "ok" | "aviso" | "falla" | "neutro" | "info";

const TONO_TEXTO: Record<Tono, string> = {
  ok: "text-os-accent",
  aviso: "text-os-warn",
  falla: "text-os-danger",
  info: "text-os-info",
  neutro: "text-os-mut",
};

const TONO_FONDO: Record<Tono, string> = {
  ok: "bg-os-accent",
  aviso: "bg-os-warn",
  falla: "bg-os-danger",
  info: "bg-os-info",
  neutro: "bg-os-mut2",
};

/** A status dot. `pulse` is only for something actually happening right now. */
export function Punto({ tono, pulse = false }: { tono: Tono; pulse?: boolean }) {
  return (
    <span className="relative inline-grid size-2 shrink-0 place-items-center">
      <span
        aria-hidden="true"
        className={`size-2 rounded-full ${TONO_FONDO[tono]} ${pulse ? "pulse-ring" : ""}`}
      />
    </span>
  );
}

export function Badge({
  children,
  tono = "neutro",
}: {
  children: React.ReactNode;
  tono?: Tono;
}) {
  return (
    <span
      className={`inline-flex items-center rounded-full border border-os-line bg-os-panel px-2 py-0.5 font-mono text-[10px] tracking-[0.12em] uppercase ${TONO_TEXTO[tono]}`}
    >
      {children}
    </span>
  );
}

/** A section heading with an optional count and an optional right-hand slot. */
export function Encabezado({
  children,
  cuenta,
  acciones,
}: {
  children: React.ReactNode;
  cuenta?: number;
  acciones?: React.ReactNode;
}) {
  return (
    <div className="mb-4 flex items-baseline justify-between gap-4 border-b border-os-line pb-2">
      <h2 className="flex items-baseline gap-2 text-[13px] font-semibold tracking-tight">
        {children}
        {cuenta !== undefined && (
          <span className="tnum font-mono text-[11px] font-normal text-os-mut2">{cuenta}</span>
        )}
      </h2>
      {acciones}
    </div>
  );
}

/** A keyboard key, for shortcuts shown in the interface. */
export function Tecla({ children }: { children: React.ReactNode }) {
  return (
    <kbd className="rounded border border-os-line2 bg-os-panel2 px-1.5 py-0.5 font-mono text-[10px] text-os-mut">
      {children}
    </kbd>
  );
}

/**
 * A horizontal proportion bar. Takes real counts only — there is no default
 * and no generated series, so a caller cannot accidentally draw a shape that
 * no data supports.
 */
export function Barras({
  datos,
  max,
}: {
  datos: Array<{ etiqueta: string; valor: number }>;
  max?: number;
}) {
  if (datos.length === 0) return null;
  const techo = max ?? Math.max(...datos.map((d) => d.valor), 1);

  return (
    <ul className="space-y-2">
      {datos.map((dato) => (
        <li key={dato.etiqueta} className="grid grid-cols-[1fr_auto] items-center gap-x-3">
          <div className="min-w-0">
            <div className="mb-1 flex items-baseline justify-between gap-2">
              <span className="truncate text-[12px] text-os-txt">{dato.etiqueta}</span>
            </div>
            <div
              className="h-1 overflow-hidden rounded-full bg-os-panel2"
              role="presentation"
            >
              <div
                className="h-full rounded-full bg-os-accent-soft"
                style={{ width: `${Math.max(2, (dato.valor / techo) * 100)}%` }}
              />
            </div>
          </div>
          <span className="tnum font-mono text-[12px] text-os-mut">{dato.valor}</span>
        </li>
      ))}
    </ul>
  );
}

/**
 * What a screen shows when it has nothing to show.
 *
 * Required rather than optional: an empty section says it is empty and how it
 * gets filled. It never renders a placeholder shape that reads as data.
 */
export function Vacio({
  titulo,
  children,
}: {
  titulo: string;
  children: React.ReactNode;
}) {
  return (
    <div className="rounded-os border border-dashed border-os-line px-5 py-6">
      <div className="text-[13px] font-medium text-os-txt">{titulo}</div>
      <div className="mt-1 text-[12px] leading-relaxed text-os-mut">{children}</div>
    </div>
  );
}

/**
 * The class of a text input or a select. A string and not a component: the
 * fields that use it differ in type, size and events, and all they share is
 * how they look.
 */
export const campo =
  "w-full rounded-os-sm border border-os-line bg-os-bg2 px-3 py-2 text-[13px] text-os-txt outline-none transition-colors placeholder:text-os-mut2 focus:border-os-accent-soft";

/** A monospace path or command, shown inline. */
export function Ruta({ children }: { children: React.ReactNode }) {
  return (
    <code className="rounded bg-os-panel2 px-1.5 py-0.5 font-mono text-[11px] break-all text-os-mut">
      {children}
    </code>
  );
}
