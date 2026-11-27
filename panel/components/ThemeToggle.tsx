"use client";

import { useEffect, useState } from "react";
import { DEFAULT_THEME, isTheme, THEME_STORAGE_KEY, type Theme } from "@/lib/theme";

export function ThemeToggle() {
  const [theme, setTheme] = useState<Theme>(DEFAULT_THEME);

  useEffect(() => {
    const stamped = document.documentElement.dataset.theme;
    if (isTheme(stamped)) setTheme(stamped);
  }, []);

  const toggle = () => {
    const next: Theme = theme === "dark" ? "light" : "dark";
    setTheme(next);
    document.documentElement.dataset.theme = next;
    try {
      localStorage.setItem(THEME_STORAGE_KEY, next);
    } catch (error) {
      // Blocked storage: the choice does not survive a reload, and the console says why.
      console.warn("No se pudo guardar el tema elegido.", error);
    }
  };

  return (
    <button
      type="button"
      onClick={toggle}
      aria-label={theme === "dark" ? "Cambiar a tema claro" : "Cambiar a tema oscuro"}
      className="rounded-os-sm border border-os-line px-2 py-1 text-os-mut transition-colors hover:border-os-line2 hover:text-os-txt"
    >
      <span aria-hidden="true">{theme === "dark" ? "☾" : "☀"}</span>
    </button>
  );
}
