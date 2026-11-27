"use client";

/**
 * The base surface of the product. `spot` wires the cursor position into the
 * CSS custom properties that drive the spotlight gradients in globals.css.
 */
export function Card({
  children,
  className = "",
  spot = true,
}: {
  children: React.ReactNode;
  className?: string;
  spot?: boolean;
}) {
  const track = (event: React.MouseEvent<HTMLDivElement>) => {
    if (!spot) return;
    const rect = event.currentTarget.getBoundingClientRect();
    event.currentTarget.style.setProperty("--mx", `${event.clientX - rect.left}px`);
    event.currentTarget.style.setProperty("--my", `${event.clientY - rect.top}px`);
  };

  return (
    <div
      onMouseMove={track}
      className={[
        spot ? "spot" : "",
        "rounded-os border border-os-line bg-os-panel p-5 md:p-6",
        className,
      ].join(" ")}
    >
      {children}
    </div>
  );
}

export function CardTitle({ children }: { children: React.ReactNode }) {
  return <h2 className="text-[15px] font-semibold tracking-tight">{children}</h2>;
}

export function CardDesc({ children }: { children: React.ReactNode }) {
  return <p className="mt-1 text-[13px] leading-relaxed text-os-mut">{children}</p>;
}
