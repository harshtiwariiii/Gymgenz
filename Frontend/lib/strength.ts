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

/** The API's full lists (schemas.py Muscle and Equipment). */
export const MUSCLES = ["chest", "back", "shoulders", "biceps", "triceps", "forearms", "quads", "hamstrings", "glutes", "calves", "core"];
export const EQUIPMENT = ["barbell", "dumbbell", "machine", "cable", "bodyweight", "kettlebell", "band", "other"];

/** The API's limits for one set. */
export const MAX_WEIGHT_KG = 500;
export const MAX_REPS = 50;
export const clampWeight = (kg: number) => Math.min(MAX_WEIGHT_KG, Math.max(0, Math.round(kg * 100) / 100));
export const clampReps = (reps: number) => Math.min(MAX_REPS, Math.max(1, Math.round(reps)));

/** Weight buttons step 1 kg for dumbbells and kettlebells (one hand each), else 2.5 kg. */
export const weightStep = (equipment: string) => (equipment === "dumbbell" || equipment === "kettlebell" ? 1 : 2.5);

/** 67.5 -> "67.5", 20 -> "20", 1.25 -> "1.25". */
export const plainKg = (kg: number) => String(Number(kg.toFixed(2)));
/** One decimal, without a trailing ".0": 79.66 -> "79.7", 80 -> "80". */
export const oneDecimal = (kg: number) => String(Math.round(kg * 10 + 1e-7) / 10);

export const BAR_KG = 20;
const PLATES_CENTI = [2500, 2000, 1500, 1000, 500, 250, 125];

/**
 * Plates on each side of a 20 kg bar, biggest first ([] is the bare bar), from plates of
 * 25, 20, 15, 10, 5, 2.5 and 1.25 kg. null when the weight is under 20 kg or can't be
 * made exactly. Works in hundredths of a kilo so 0.1 + 0.2 never gets in the way.
 */
export function platesPerSide(kg: number): number[] | null {
  const total = Math.round(kg * 100);
  if (!Number.isFinite(kg) || Math.abs(kg * 100 - total) > 1e-6 || total < BAR_KG * 100 || (total - BAR_KG * 100) % 2 !== 0) return null;
  let side = (total - BAR_KG * 100) / 2;
  const plates: number[] = [];
  for (const plate of PLATES_CENTI) {
    while (side >= plate) {
      plates.push(plate / 100);
      side -= plate;
    }
  }
  return side === 0 ? plates : null;
}

/**
 * The 3D bar pictures in public/bar: 20 to 120 kg in 2.5 kg steps, named kg x 10
 * (bar-675.jpg is 67.5 kg). Between two pictures the lower one; under 20 the bare bar;
 * above 120 the 120 one.
 */
export const BAR_STEPS = 41;
export function barStep(kg: number): number {
  const clamped = Math.min(120, Math.max(BAR_KG, kg));
  return Math.min(BAR_STEPS - 1, Math.floor((clamped - BAR_KG) / 2.5 + 1e-9));
}
export const barPicture = (step: number) => `/bar/bar-${200 + step * 25}.jpg`;
