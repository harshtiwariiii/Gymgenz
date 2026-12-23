/**
 * Estimated one-rep max (e1RM), the same formula as the server (strength_service.py):
 * the mean of Epley and Brzycki over the reps done plus the reps the member could still
 * do ("How many more could you do?", 0 to 3; empty counts as 0), at most 12 reps:
 *
 *   r    = min(reps + repsLeft, 12)
 *   e1RM = load × ((1 + r/30) + 36/(37 − r)) / 2        (the load itself when r ≤ 1)
 *
 * Rep-max formulas lose accuracy past about 12 reps, so more count as 12 (a safe lower
 * bound). The server's stored number is the one that counts; this is for live previews.
 */
export const MAX_COUNTED_REPS = 12;

export function estimate1rm(load: number, reps: number, repsLeft?: number | null): number {
  const r = Math.min(reps + (repsLeft ?? 0), MAX_COUNTED_REPS);
  if (r <= 1) return load;
  return (load * ((1 + r / 30) + 36 / (37 - r))) / 2;
}
