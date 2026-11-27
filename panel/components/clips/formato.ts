/**
 * The formats the clips screens print, defined once.
 *
 * The time formats used to live inline in three components and had already
 * drifted apart -- one printed `45s`, another `0:45` for the same number.
 * Neither of them ever projects: both take a measurement and format it.
 */

/**
 * The speeds worth offering, for one clip and for the whole video. A list and
 * not a free number because the point is to pick between the few that get
 * used, not to tune a value the schema would then reject.
 */
export const VELOCIDADES = [1, 1.1, 1.2, 1.25, 1.3];

/** A speed as `1,25×`. */
export function velocidadTexto(velocidad: number): string {
  return `${String(velocidad).replace(".", ",")}×`;
}

/** Seconds as `1:07`. Rounded, never negative. */
export function mmss(segundos: number): string {
  const total = Math.max(0, Math.round(segundos));
  const minutos = Math.floor(total / 60);
  return `${minutos}:${String(total % 60).padStart(2, "0")}`;
}

/** Elapsed milliseconds as `40 s`, `4 min`, `2 h 5 min`. A measurement, not an estimate. */
export function hace(ms: number): string {
  const s = Math.max(0, Math.round(ms / 1000));
  if (s < 60) return `${s} s`;
  const m = Math.floor(s / 60);
  if (m < 60) return `${m} min`;
  const h = Math.floor(m / 60);
  return `${h} h ${m % 60} min`;
}
