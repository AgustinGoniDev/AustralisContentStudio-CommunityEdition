import type { Route } from "next";

/**
 * Every screen of the panel, declared once. The sidebar reads from here, so
 * adding a screen is editing one array. The order is the order shown.
 */
export type Modulo<T extends string = string> = {
  href: T;
  nombre: string;
  /** Single glyph, shown next to the name. */
  icono: string;
  /** What the screen does for the person, in one sentence. */
  hace: string;
};

export const MODULOS: Modulo<Route>[] = [
  {
    href: "/contenido",
    nombre: "Clips",
    icono: "▶",
    hace: "De un video largo a los clips que se sostienen solos: elegir el video, corregir, montar y decidir cuáles salen.",
  },
  {
    href: "/publicar",
    nombre: "Publicar",
    icono: "▣",
    hace: "Los clips aprobados, para publicarlos o programarlos en TikTok, YouTube Shorts e Instagram por GoHighLevel.",
  },
  {
    href: "/calendario",
    nombre: "Calendario",
    icono: "▦",
    hace: "Lo programado y lo publicado en GoHighLevel, por semana o en lista.",
  },
];
