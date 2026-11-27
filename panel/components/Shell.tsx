"use client";

import { useState } from "react";
import { Sidebar } from "./Sidebar";
import { Topbar } from "./Topbar";

export function Shell({ children }: { children: React.ReactNode }) {
  const [navOpen, setNavOpen] = useState(false);

  return (
    <div className="relative flex min-h-dvh">
      {/* Desktop rail */}
      <div className="hidden md:flex">
        <Sidebar />
      </div>

      {/* Mobile drawer */}
      {navOpen && (
        <>
          <button
            type="button"
            aria-label="Cerrar la navegación"
            onClick={() => setNavOpen(false)}
            className="fixed inset-0 z-20 bg-os-bg/70 backdrop-blur-xs md:hidden"
          />
          <div className="fixed inset-y-0 left-0 z-30 md:hidden">
            <Sidebar onNavigate={() => setNavOpen(false)} />
          </div>
        </>
      )}

      <div className="flex min-w-0 flex-1 flex-col">
        <Topbar onOpenNav={() => setNavOpen(true)} />
        <main className="mx-auto w-full max-w-(--content-max) flex-1 px-5 py-7 md:px-8">{children}</main>
      </div>
    </div>
  );
}
