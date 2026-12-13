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
        <Select className="w-44" value={weeks} onChange={(e) => setWeeks(Number(e.target.value))} aria-label="Time range">
          {RANGES.map((r) => <option key={r.weeks} value={r.weeks}>{r.label}</option>)}
        </Select>
        {progress ? <span className="text-xs text-muted">From the week of {dayLabel(progress.from_week)}</span> : null}
      </div>

      <div className="mt-4 grid grid-cols-2 gap-3 lg:grid-cols-4">
        <StatTile label="Training streak" value={`${insights?.streak_weeks ?? 0} wk`}
          sub={insights?.days_target && insights.days_target > 1 ? `weeks in a row with ${insights.days_target}+ days` : "weeks in a row with training"} />
        <StatTile label="This week"
          value={insights?.days_target ? `${insights.days_this_week} of ${insights.days_target}` : `${insights?.days_this_week ?? 0} day${insights?.days_this_week === 1 ? "" : "s"}`}
          sub={`${insights?.days_target ? "training days · " : ""}about ${num(insights?.avg_days_per_week).toLocaleString("en-IN")} a week lately`} />
        <StatTile label="New records" value={String(monthIsNow ? thisMonth?.prs ?? 0 : 0)} sub="this month" />
        <StatTile
          label="Strength gain"
          value={avgGain === null ? "—" : signed(avgGain, "%", 1)}
          sub="a week, average of your exercises"
          delta={avgGain === null ? null : { text: avgGain > 0 ? "getting stronger" : avgGain < 0 ? "slipping" : "holding", tone: avgGain > 0 ? "good" : avgGain < 0 ? "bad" : "neutral", dir: avgGain > 0 ? "up" : avgGain < 0 ? "down" : "flat" }}
        />
      </div>

      <SectionTitle
        action={
          <div className="flex rounded-lg border border-border p-0.5 text-xs font-semibold" role="group" aria-label="Sets basis">
            {(["avg", "week"] as const).map((b) => (
              <button key={b} onClick={() => setBasis(b)} aria-pressed={basis === b} className={`rounded-md px-2.5 py-1 ${basis === b ? "bg-white/10 text-ink" : "text-muted hover:text-ink"}`}>
                {b === "avg" ? "4-week average" : "This week"}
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
            unit="hard sets a week"
            target={insights.target_sets}
            rows={insights.muscle_sets.map((m) => {
              const value = basis === "avg" ? num(m.avg_4w) : num(m.this_week);
              const status = value < insights.target_sets[0] ? "low" : value > insights.target_sets[1] ? "high" : "good";
              return { key: m.muscle, name: muscleName(m.muscle), value, secondary: basis === "avg" ? `this week ${num(m.this_week)}` : `4-wk avg ${num(m.avg_4w)}`, status };
            })}
          />
        ) : <p className="text-sm text-muted">{t("noData")}</p>}
        <p className="mt-3 text-xs text-muted">A set counts 1 for its main muscle and ½ for each helper (bench press: chest 1, triceps and shoulders ½). 10 to 20 hard sets a week per muscle is where most people grow best.</p>
      </Card>

      {insights && insights.balance.length ? (
        <div className="mt-4 grid gap-3 md:grid-cols-2">
          {insights.balance.map((b) => (
            <Card key={b.name} className="p-4">
              <div className="mb-2 text-sm font-bold text-ink">{b.name === "push_pull" ? "Push vs pull" : "Quads vs hamstrings"} <span className="font-normal text-muted">· sets, last 4 weeks</span></div>
              <SplitBar parts={b.name === "push_pull"
                ? [{ name: "Push", value: b.a, color: VIZ.series1 }, { name: "Pull", value: b.b, color: VIZ.series2 }]
                : [{ name: "Quads", value: b.a, color: VIZ.series1 }, { name: "Hamstrings", value: b.b, color: VIZ.series2 }]}
              />
              <div className="mt-3"><Note tone={b.tone}>{b.text}</Note></div>
            </Card>
          ))}
        </div>
      ) : null}

      <SectionTitle>{t("strength.byMuscle")}</SectionTitle>
      {progress && progress.muscles.length === 0 ? <p className="text-sm text-muted">{t("noData")}</p> : null}
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {progress?.muscles.map((m) => {
          const last = m.weeks[m.weeks.length - 1];
          return (
            <Card key={m.muscle} className="p-4">
              <div className="flex items-start justify-between gap-2">
                <div className="font-bold text-ink">{muscleName(m.muscle)}</div>
                <GainBadge pct={m.avg_weekly_gain_pct} />
              </div>
              <div className="mt-2 text-xs text-muted">
                {m.exercises} main exercise{m.exercises === 1 ? "" : "s"}
                {m.assisting_exercises ? ` + ${m.assisting_exercises} helping` : ""} · last week {last ? `${kg(last.volume_kg, 0)} volume, ${last.sets} sets` : "—"}
              </div>
              {last?.avg_change_pct !== null && last?.avg_change_pct !== undefined ? (
                <div className="mt-1 text-xs font-semibold text-ink">vs previous week: {signed(num(last.avg_change_pct), "%")}</div>
              ) : null}
            </Card>
          );
        })}
      </div>

      <SectionTitle>{t("strength.byExercise")}</SectionTitle>
      <div className="grid gap-4 lg:grid-cols-2">
        {progress?.exercises.map((ex) => <ExerciseCard key={ex.exercise_id} ex={ex} muscleName={muscleName} bodyWeight={num(progress.body_weight_kg)} />)}
      </div>
      <p className="mt-3 text-xs text-muted">
        Strength = estimated one-rep max (e1RM) = load × (1 + reps ÷ 30), the best set of each week; sets above 12 reps count as 12. Load = the weight, plus body weight for
        pull-ups, dips and push-ups. Weekly gain = the slope of a best-fit line through all the weekly bests, so one very good or bad week doesn&apos;t swing it.
      </p>

      {insights && insights.monthly.length ? (
        <>
          <SectionTitle>Month by month</SectionTitle>
          <Card className="overflow-hidden">
            <Table head={["Month", "Training days", "Sets", "Volume", "New records"]} minWidth={480}>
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
  const latest = num(ex.latest_e1rm_kg);
  const recent = ex.weeks.slice(-8).reverse();
  return (
    <Card className="p-4">
      <div className="flex items-start justify-between gap-2">
        <div>
          <div className="font-bold text-ink">{ex.exercise_name}</div>
          <div className="text-xs text-muted">
            {muscleName(ex.primary_muscle)} · {kg(ex.first_e1rm_kg)} → {kg(ex.latest_e1rm_kg)}
            {bodyWeight ? ` · ${(latest / bodyWeight).toFixed(2)}× body weight` : ""}
          </div>
        </div>
        <div className="text-right">
          <GainBadge pct={ex.avg_weekly_gain_pct} />
          {ex.avg_weekly_gain_kg !== null ? <div className="mt-1 text-xs font-semibold text-ink">{signed(num(ex.avg_weekly_gain_kg), " kg / wk")}</div> : null}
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
            tooltip: `Week of ${dayLabel(w.week_start)}`,
            value: num(w.best_e1rm_kg),
            rows: [[kg(w.top_weight_kg), "top set"], [String(w.sets), "sets"]],
          }))}
        />
      </div>
      <TableToggle label={ex.weeks.length > 8 ? `Show the numbers (last 8 of ${ex.weeks.length} weeks)` : "Show the numbers"}>
        <Table head={["Week", "e1RM", "Top", "Volume", "Change"]} minWidth={0}>
          {recent.map((w) => (
            <tr key={w.week_start} className="border-t border-border" style={{ fontVariantNumeric: "tabular-nums" }}>
              <td className="p-2">{dayLabel(w.week_start)}</td>
              <td className="p-2 font-semibold">{kg(w.best_e1rm_kg)}</td>
              <td className="p-2">{kg(w.top_weight_kg)}</td>
              <td className="p-2">{kg(w.volume_kg, 0)}</td>
              <td className={`p-2 ${w.change_kg === null ? "text-muted" : num(w.change_kg) >= 0 ? "text-brand" : "text-red-400"}`}>
                {w.change_kg === null ? "—" : `${signed(num(w.change_kg), " kg")} (${signed(num(w.change_pct), "%")})`}
              </td>
            </tr>
          ))}
        </Table>
      </TableToggle>
    </Card>
  );
}
