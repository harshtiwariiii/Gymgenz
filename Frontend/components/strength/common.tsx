"use client";

import { useCallback } from "react";
import { AlertTriangle, CheckCircle2, Info, TrendingDown, TrendingUp } from "lucide-react";
import { useTr } from "@/lib/hindi";
import { MUSCLE_NAMES, useI18n } from "@/lib/i18n";
import { num, type Dec, type Tone } from "@/lib/types";
import { Badge } from "@/components/ui";
import { VIZ } from "@/components/charts";

export const today = () => new Date().toLocaleDateString("en-CA");
export const kg = (v: Dec | number | null | undefined, digits = 1) => `${num(v).toLocaleString("en-IN", { maximumFractionDigits: digits })} kg`;
/** Body weight always with one decimal: 58.0 kg. */
export const bodyKg = (v: Dec | number | null | undefined) => `${num(v).toLocaleString("en-IN", { minimumFractionDigits: 1, maximumFractionDigits: 1 })} kg`;
export const signed = (v: number, unit: string, digits = 2) => `${v > 0 ? "+" : ""}${v.toLocaleString("en-IN", { maximumFractionDigits: digits })}${unit}`;
/** Short month name in the language the page is showing. */
const monthName = (m: number) => new Date(2000, m - 1, 1).toLocaleDateString(document.documentElement.lang === "hi" ? "hi-IN" : "en-US", { month: "short" });
/** "2026-12-10" -> "10 Dec" (add the year when it isn't this year). */
export const dayLabel = (iso: string) => {
  const [y, m, d] = iso.split("-").map(Number);
  return `${d} ${monthName(m)}${y !== new Date().getFullYear() ? ` ${y}` : ""}`;
};
export const monthLabel = (ym: string) => {
  const [y, m] = ym.split("-").map(Number);
  return `${monthName(m)} ${y}`;
};
/** Days since 1970 for a date string, for the time axis of charts. */
export const dayNumber = (iso: string) => Math.round(new Date(`${iso}T00:00:00Z`).getTime() / 86400000);

export function useMuscleName() {
  const { lang } = useI18n();
  return useCallback((m: string) => MUSCLE_NAMES[m]?.[lang] ?? m, [lang]);
}

const EQUIPMENT_KEYS = {
  barbell: "equip.barbell",
  dumbbell: "equip.dumbbell",
  machine: "equip.machine",
  cable: "equip.cable",
  bodyweight: "equip.bodyweight",
  kettlebell: "equip.kettlebell",
  band: "equip.band",
  other: "equip.other",
} as const;

export function useEquipmentName() {
  const { t } = useI18n();
  return useCallback((e: string) => (e in EQUIPMENT_KEYS ? t(EQUIPMENT_KEYS[e as keyof typeof EQUIPMENT_KEYS]) : e), [t]);
}

export function GainBadge({ pct, unit }: { pct: Dec | null; unit?: string }) {
  const tr = useTr();
  if (pct === null) return <Badge>—</Badge>;
  const v = num(pct);
  const Icon = v >= 0 ? TrendingUp : TrendingDown;
  return (
    <Badge tone={v > 0 ? "good" : v < 0 ? "bad" : "neutral"}>
      <Icon size={12} className="mr-1" aria-hidden />
      {signed(v, unit ?? `% ${tr("/ wk")}`)}
    </Badge>
  );
}

const TONE_ICON = { good: CheckCircle2, warn: AlertTriangle, info: Info };
const TONE_COLOR = { good: VIZ.good, warn: VIZ.warning, info: VIZ.muted };

/** A coach's note: status icon plus words, so the colour never carries the meaning alone. */
export function Note({ tone, children }: { tone: Tone; children: React.ReactNode }) {
  const Icon = TONE_ICON[tone];
  return (
    <div className="flex gap-2.5 rounded-xl border border-border bg-white/[0.02] p-3 text-[15px] text-soft">
      <Icon size={17} color={TONE_COLOR[tone]} className="mt-0.5 shrink-0" aria-hidden />
      <div>{children}</div>
    </div>
  );
}

export function SectionTitle({ children, action }: { children: React.ReactNode; action?: React.ReactNode }) {
  return (
    <div className="mb-3 mt-8 flex flex-wrap items-end justify-between gap-2">
      <h2 className="text-lg font-bold text-ink">{children}</h2>
      {action}
    </div>
  );
}
