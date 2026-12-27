"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import type { ExerciseProgress, StrengthInsights, StrengthProgress } from "@/lib/types";
import { num } from "@/lib/types";
import { Card, Select, Table, errorText } from "@/components/ui";
import { memberQuery } from "@/components/member-picker";
import { MeterList, SplitBar, StatTile, TableToggle, VIZ } from "@/components/charts";
import { LineChart } from "@/components/line-chart";
import { GainBadge, Note, SectionTitle, dayLabel, dayNumber, kg, monthLabel, signed, useMuscleName } from "@/components/strength/common";
import { useTr } from "@/lib/hindi";

export const RANGES = [
  { weeks: 4, label: "Last month" },
  { weeks: 8, label: "Last 2 months" },
  { weeks: 13, label: "Last 3 months" },
  { weeks: 26, label: "Last 6 months" },
  { weeks: 52, label: "Last year" },
  { weeks: 520, label: "All time" },
];

type Props = { memberId: string; version: number; onError: (m: string) => void };

export function ProgressTab({ memberId, version, onError }: Props) {
  const tr = useTr();
  const { t } = useI18n();
  const muscleName = useMuscleName();
  const [weeks, setWeeks] = useState(13);
  const [progress, setProgress] = useState<StrengthProgress | null>(null);
  const [insights, setInsights] = useState<StrengthInsights | null>(null);
  const [basis, setBasis] = useState<"avg" | "week">("avg");
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    let live = true;
    setLoading(true);
    Promise.all([
      api<StrengthProgress>(`/strength/progress?weeks=${weeks}${memberQuery(memberId, "&")}`),
      api<StrengthInsights>(`/strength/insights?weeks=${Math.min(Math.max(weeks, 4), 52)}${memberQuery(memberId, "&")}`),
    ])
      .then(([p, i]) => {
        if (!live) return;
        setProgress(p);
        setInsights(i);
      })
      .catch((e) => live && onError(errorText(e)))
      .finally(() => live && setLoading(false));
    return () => {
      live = false;
    };
  }, [memberId, weeks, version, onError]);

  const gains = (progress?.exercises ?? []).map((e) => e.avg_weekly_gain_pct).filter((v): v is string => v !== null).map(num);
  const avgGain = gains.length ? gains.reduce((a, b) => a + b, 0) / gains.length : null;
  const thisMonth = insights?.monthly[insights.monthly.length - 1];
  const monthIsNow = thisMonth?.month === new Date().toLocaleDateString("en-CA").slice(0, 7);

  return (
    <div className={loading && progress ? "opacity-60 transition-opacity" : "transition-opacity"}>
      <div className="flex flex-wrap items-center gap-2">
        <Select className="w-44" value={weeks} onChange={(e) => setWeeks(Number(e.target.value))} aria-label={tr("Time range")}>
          {RANGES.map((r) => <option key={r.weeks} value={r.weeks}>{tr(r.label)}</option>)}
        </Select>
        {progress ? <span className="text-sm text-muted">{tr("From the week of {day}", { day: dayLabel(progress.from_week) })}</span> : null}
      </div>

      <div className="mt-4 grid grid-cols-2 gap-3 lg:grid-cols-4">
        <StatTile label={tr("Training streak")} value={tr("{n} wk", { n: insights?.streak_weeks ?? 0 })}
          sub={insights?.days_target && insights.days_target > 1 ? tr("weeks in a row with {n}+ days", { n: insights.days_target }) : tr("weeks in a row with training")} />
        <StatTile label={tr("This week")}
          value={insights?.days_target ? tr("{n} of {target}", { n: insights.days_this_week, target: insights.days_target }) : tr(insights?.days_this_week === 1 ? "1 day" : "{n} days", { n: insights?.days_this_week ?? 0 })}
          sub={tr("about {n} days a week lately", { n: num(insights?.avg_days_per_week).toLocaleString("en-IN") })} />
        <StatTile label={tr("New records")} value={String(monthIsNow ? thisMonth?.prs ?? 0 : 0)} sub={tr("this month")} />
        <StatTile
          label={tr("Strength gain")}
          value={avgGain === null ? "—" : signed(avgGain, "%", 1)}
          sub={tr("a week, average of your exercises")}
          delta={avgGain === null ? null : { text: avgGain > 0 ? tr("getting stronger") : avgGain < 0 ? tr("slipping") : tr("holding"), tone: avgGain > 0 ? "good" : avgGain < 0 ? "bad" : "neutral", dir: avgGain > 0 ? "up" : avgGain < 0 ? "down" : "flat" }}
        />
      </div>

      <SectionTitle
        action={
          <div className="flex rounded-xl border border-border p-0.5 text-sm font-semibold" role="group" aria-label={tr("Sets basis")}>
            {(["avg", "week"] as const).map((b) => (
              <button key={b} onClick={() => setBasis(b)} aria-pressed={basis === b} className={`rounded-xl px-2.5 py-1 ${basis === b ? "bg-white/10 text-ink" : "text-muted hover:text-ink"}`}>
                {b === "avg" ? tr("4-week average") : tr("This week")}
              </button>
            ))}
          </div>
        }
      >
        {t("strength.sets")}
      </SectionTitle>
      <Card className="p-4">
        {insights && insights.muscle_sets.length ? (
          <MeterList
            unit={tr("hard sets a week")}
            target={insights.target_sets}
            rows={insights.muscle_sets.map((m) => {
              const value = basis === "avg" ? num(m.avg_4w) : num(m.this_week);
              const status = value < insights.target_sets[0] ? "low" : value > insights.target_sets[1] ? "high" : "good";
              return { key: m.muscle, name: muscleName(m.muscle), value, secondary: basis === "avg" ? tr("this week {n}", { n: num(m.this_week) }) : tr("4-wk avg {n}", { n: num(m.avg_4w) }), status };
            })}
          />
        ) : <p className="text-[15px] text-muted">{t("noData")}</p>}
        <p className="mt-3 text-sm text-muted">{tr("A set counts 1 for its main muscle and ½ for each helper (bench press: chest 1, triceps and shoulders ½). 10 to 20 hard sets a week per muscle is where most people grow best.")}</p>
      </Card>

      {insights && insights.balance.length ? (
        <div className="mt-4 grid gap-3 md:grid-cols-2">
          {insights.balance.map((b) => (
            <Card key={b.name} className="p-4">
              <div className="mb-2 text-[15px] font-bold text-ink">{b.name === "push_pull" ? tr("Push vs pull") : tr("Quads vs hamstrings")} <span className="font-normal text-muted">{tr("sets, last 4 weeks")}</span></div>
              <SplitBar parts={b.name === "push_pull"
                ? [{ name: tr("Push"), value: b.a, color: VIZ.series1 }, { name: tr("Pull"), value: b.b, color: VIZ.series2 }]
                : [{ name: tr("Quads"), value: b.a, color: VIZ.series1 }, { name: tr("Hamstrings"), value: b.b, color: VIZ.series2 }]}
              />
              <div className="mt-3"><Note tone={b.tone}>{tr(b.text)}</Note></div>
            </Card>
          ))}
        </div>
      ) : null}

      <SectionTitle>{t("strength.byMuscle")}</SectionTitle>
      {progress && progress.muscles.length === 0 ? <p className="text-[15px] text-muted">{t("noData")}</p> : null}
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {progress?.muscles.map((m) => {
          const last = m.weeks[m.weeks.length - 1];
          return (
            <Card key={m.muscle} className="p-4">
              <div className="flex items-start justify-between gap-2">
                <div className="font-bold text-ink">{muscleName(m.muscle)}</div>
                <GainBadge pct={m.avg_weekly_gain_pct} />
              </div>
              <div className="mt-2 text-sm text-muted">
                {tr("Main exercises: {n}", { n: m.exercises })}{m.assisting_exercises ? `, ${tr("helping: {n}", { n: m.assisting_exercises })}` : ""}{last ? `, ${tr("last week: {kg}, {n} sets", { kg: kg(last.volume_kg, 0), n: last.sets })}` : ""}
              </div>
              {last?.avg_change_pct !== null && last?.avg_change_pct !== undefined ? (
                <div className="mt-1 text-sm font-semibold text-ink">{tr("vs previous week:")} {signed(num(last.avg_change_pct), "%")}</div>
              ) : null}
            </Card>
          );
        })}
      </div>

      <SectionTitle>{t("strength.byExercise")}</SectionTitle>
      <div className="grid gap-4 lg:grid-cols-2">
        {progress?.exercises.map((ex) => <ExerciseCard key={ex.exercise_id} ex={ex} muscleName={muscleName} bodyWeight={num(progress.body_weight_kg)} />)}
      </div>
      <p className="mt-3 text-sm text-muted">{t("strength.formulaNote")}</p>

      {insights && insights.monthly.length ? (
        <>
          <SectionTitle>{tr("Month by month")}</SectionTitle>
          <Card className="overflow-hidden">
            <Table head={[tr("Month"), tr("Training days"), tr("Sets"), tr("Volume"), tr("New records")]} minWidth={480}>
              {[...insights.monthly].reverse().map((m) => (
                <tr key={m.month} className="border-t border-border" style={{ fontVariantNumeric: "tabular-nums" }}>
                  <td className="p-3 font-semibold">{monthLabel(m.month)}</td>
                  <td className="p-3">{m.training_days}</td>
                  <td className="p-3">{m.sets}</td>
                  <td className="p-3">{kg(m.volume_kg, 0)}</td>
                  <td className="p-3">{m.prs}</td>
                </tr>
              ))}
            </Table>
          </Card>
        </>
      ) : null}
    </div>
  );
}

function ExerciseCard({ ex, muscleName, bodyWeight }: { ex: ExerciseProgress; muscleName: (m: string) => string; bodyWeight: number }) {
  const tr = useTr();
  const latest = num(ex.latest_e1rm_kg);
  const recent = ex.weeks.slice(-8).reverse();
  return (
    <Card className="p-4">
      <div className="flex items-start justify-between gap-2">
        <div>
          <div className="font-bold text-ink">{ex.exercise_name}</div>
          <div className="text-sm text-muted">
            {muscleName(ex.primary_muscle)}, {kg(ex.first_e1rm_kg)} → {kg(ex.latest_e1rm_kg)}
            {bodyWeight ? `, ${(latest / bodyWeight).toFixed(2)}× body weight` : ""}
          </div>
        </div>
        <div className="text-right">
          <GainBadge pct={ex.avg_weekly_gain_pct} />
          {ex.avg_weekly_gain_kg !== null ? <div className="mt-1 text-sm font-semibold text-ink">{signed(num(ex.avg_weekly_gain_kg), ` ${tr("kg / wk")}`)}</div> : null}
        </div>
      </div>
      <div className="mt-3">
        <LineChart
          ariaLabel={`${ex.exercise_name}: best estimated one-rep max each week, from ${kg(ex.first_e1rm_kg)} to ${kg(ex.latest_e1rm_kg)}`}
          unit="kg"
          name="best e1RM"
          height={150}
          points={ex.weeks.map((w) => ({
            x: dayNumber(w.week_start),
            label: dayLabel(w.week_start),
            tooltip: tr("Week of {day}", { day: dayLabel(w.week_start) }),
            value: num(w.best_e1rm_kg),
            rows: [[kg(w.top_weight_kg), tr("top set")], [String(w.sets), tr("sets")]],
          }))}
        />
      </div>
      <TableToggle label={ex.weeks.length > 8 ? tr("Show the numbers (last 8 of {n} weeks)", { n: ex.weeks.length }) : tr("Show the numbers")}>
        <Table head={[tr("Week"), "e1RM", tr("Top"), tr("Volume"), tr("Change")]} minWidth={0}>
          {recent.map((w) => (
            <tr key={w.week_start} className="border-t border-border" style={{ fontVariantNumeric: "tabular-nums" }}>
              <td className="p-2">{dayLabel(w.week_start)}</td>
              <td className="p-2 font-semibold">{kg(w.best_e1rm_kg)}</td>
              <td className="p-2">{kg(w.top_weight_kg)}</td>
              <td className="p-2">{kg(w.volume_kg, 0)}</td>
              <td className={`p-2 ${w.change_kg === null ? "text-muted" : num(w.change_kg) >= 0 ? "text-ember-text" : "text-red-400"}`}>
                {w.change_kg === null ? "—" : `${signed(num(w.change_kg), " kg")} (${signed(num(w.change_pct), "%")})`}
              </td>
            </tr>
          ))}
        </Table>
      </TableToggle>
    </Card>
  );
}
