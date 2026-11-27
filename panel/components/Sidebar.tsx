"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { MODULOS } from "@/lib/modulos";

/** The navigation, read from the screen registry. Every item leads to a screen that renders. */
export function Sidebar({ onNavigate }: { onNavigate?: () => void }) {
  const pathname = usePathname();

  return (
    <aside className="flex h-full w-(--sidebar-w) shrink-0 flex-col border-r border-os-line bg-os-bg/70 backdrop-blur-[14px]">
      <div className="flex items-center gap-3 px-5 py-5">
        <div className="grid size-9 place-items-center rounded-os-sm bg-os-accent-dim text-base text-os-accent">▲</div>
        <div className="leading-tight">
          <div className="text-[13px] font-semibold tracking-tight">Estudio</div>
          <div className="eyebrow">de contenido</div>
        </div>
      </div>

      <nav className="relative flex-1 overflow-y-auto px-3 pb-4">
        {MODULOS.map((item) => {
          const active = pathname.startsWith(item.href);
          return (
            <Link
              key={item.href}
              href={item.href}
              onClick={onNavigate}
              title={item.hace}
              aria-current={active ? "page" : undefined}
              className={[
                "relative flex items-center gap-3 rounded-os-sm px-3 py-2 text-[13px] transition-colors",
                active ? "bg-os-accent-dim text-os-accent" : "text-os-mut hover:text-os-txt",
              ].join(" ")}
            >
              <span aria-hidden="true" className="w-4 text-center opacity-80">
                {item.icono}
              </span>
              <span className="truncate">{item.nombre}</span>
            </Link>
          );
        })}
      </nav>

      <div className="border-t border-os-line px-5 py-4">
        <div className="eyebrow">local · 127.0.0.1</div>
      </div>
    </aside>
  );
}
