"use client";

import { usePathname } from "next/navigation";
import { MODULOS } from "@/lib/modulos";
import { ThemeToggle } from "./ThemeToggle";

export function Topbar({ onOpenNav }: { onOpenNav?: () => void }) {
  const pathname = usePathname();
  const titulo = MODULOS.find((m) => pathname.startsWith(m.href))?.nombre.toLowerCase() ?? pathname.replace("/", "");

  return (
    <header className="sticky top-0 z-10 flex items-center gap-4 border-b border-os-line bg-os-bg/80 px-5 py-3 backdrop-blur-[10px] md:px-8">
      <button
        type="button"
        onClick={onOpenNav}
        aria-label="Abrir la navegación"
        className="rounded-os-sm border border-os-line px-2 py-1 text-os-mut md:hidden"
      >
        ☰
      </button>

      <div className="flex items-baseline gap-2 text-[13px]">
        <span className="text-os-mut2">estudio</span>
        <span className="text-os-mut2" aria-hidden="true">
          /
        </span>
        <span className="font-medium">{titulo}</span>
      </div>

      <div className="ml-auto flex items-center gap-4">
        <ThemeToggle />
      </div>
    </header>
  );
}
