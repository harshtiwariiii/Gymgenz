import type { Lang } from "@/lib/i18n";
import type { MyHome } from "@/lib/types";

/** Dates from the API ("2026-12-23") are calendar days, not moments: new Date("2026-12-23")
 * would read UTC midnight and can show the day before. */
export function calendarDay(iso: string): Date {
  const [y, m, d] = iso.slice(0, 10).split("-").map(Number);
  return new Date(y, m - 1, d);
}
export const daysBetween = (from: string, to: string) => Math.round((calendarDay(to).getTime() - calendarDay(from).getTime()) / 86_400_000);

const locale = (lang: Lang) => (lang === "hi" ? "hi-IN" : "en-IN");
export const longDay = (iso: string, lang: Lang) => calendarDay(iso).toLocaleDateString(locale(lang), { weekday: "long", day: "numeric", month: "short" });
export const shortDay = (iso: string, lang: Lang) => calendarDay(iso).toLocaleDateString(locale(lang), { day: "numeric", month: "short" });
export const weekday = (iso: string, lang: Lang) => calendarDay(iso).toLocaleDateString(locale(lang), { weekday: "long" });
/** A moment (check-in, message) on the gym's clock. */
export const clock = (at: string, lang: Lang, timeZone?: string) => new Date(at).toLocaleTimeString(locale(lang), { hour: "numeric", minute: "2-digit", timeZone });
export const dayOf = (at: string, lang: Lang, timeZone?: string) => new Date(at).toLocaleDateString(locale(lang), { weekday: "short", day: "numeric", month: "short", timeZone });

export type HeadlineKey =
  | "home.first1" | "home.first2" | "home.full1" | "home.full2" | "home.one1" | "home.more1" | "home.more2" | "home.dayIn" | "home.daysIn"
  | "home.monday" | "home.late1" | "home.late2" | "home.new1" | "home.new2" | "home.keep";

/** The two headline lines, and the number for "{n}". */
export function headline(home: MyHome): { top: HeadlineKey; bottom: HeadlineKey; n: number } {
  const { visits } = home;
  const done = visits.week_days.length;
  const daysIn = done === 1 ? "home.dayIn" : "home.daysIn";
  if (visits.total_days === 0) return { top: "home.first1", bottom: "home.first2", n: 0 };
  if (!visits.days_target) return done ? { top: daysIn, bottom: "home.keep", n: done } : { top: "home.new1", bottom: "home.new2", n: 0 };
  const left = visits.days_target - done;
  if (left <= 0) return { top: "home.full1", bottom: "home.full2", n: done };
  // Days still to come this week (Monday first), today too if not checked in yet.
  const today = (calendarDay(home.today).getDay() + 6) % 7;
  const chances = 6 - today + (home.checked_in_at ? 0 : 1);
  if (left > chances) return done ? { top: daysIn, bottom: "home.monday", n: done } : { top: "home.late1", bottom: "home.late2", n: 0 };
  return { top: left === 1 ? "home.one1" : "home.more1", bottom: "home.more2", n: left };
}

export type Curve = { path: (x: (weeks: number) => number, y: (kg: number) => number) => string; at: (weeks: number) => number; span: number; low: number; high: number };

/** A smooth line through the weekly bests, spaced by date, and the height of that same line
 * at any point, so a dot that follows the finger never leaves it. */
export function curveThrough(points: { week: number; kg: number }[]): Curve {
  const n = points.length;
  const slope = (i: number) => {
    const a = points[Math.max(0, i - 1)];
    const b = points[Math.min(n - 1, i + 1)];
    return b.week === a.week ? 0 : (b.kg - a.kg) / (b.week - a.week);
  };
  const handles = (i: number) => {
    const third = (points[i + 1].week - points[i].week) / 3;
    return [points[i].kg + slope(i) * third, points[i + 1].kg - slope(i + 1) * third, third] as const;
  };
  return {
    span: points[n - 1].week,
    low: Math.min(...points.map((p) => p.kg)),
    high: Math.max(...points.map((p) => p.kg)),
    path: (x, y) =>
      points
        .map((p, i) => {
          if (!i) return `M${x(p.week)} ${y(p.kg)}`;
          const [c1, c2, third] = handles(i - 1);
          return `C${x(points[i - 1].week + third)} ${y(c1)} ${x(p.week - third)} ${y(c2)} ${x(p.week)} ${y(p.kg)}`;
        })
        .join(" "),
    at: (weeks) => {
      let i = 0;
      while (i < n - 2 && weeks > points[i + 1].week) i++;
      if (n < 2) return points[0].kg;
      const [c1, c2, third] = handles(i);
      const f = Math.min(1, Math.max(0, (weeks - points[i].week) / (third * 3)));
      const g = 1 - f;
      return g * g * g * points[i].kg + 3 * g * g * f * c1 + 3 * g * f * f * c2 + f * f * f * points[i + 1].kg;
    },
  };
}
