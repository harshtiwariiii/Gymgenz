"use client";

import { useEffect, useState } from "react";
import { Dumbbell, Trophy } from "lucide-react";
import { api } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import type { StrengthInsights } from "@/lib/types";
import { num } from "@/lib/types";
import { Badge, Card, EmptyState, Table, errorText } from "@/components/ui";
import { memberQuery } from "@/components/member-picker";
import { CalendarHeatmap, StatTile, TableToggle } from "@/components/charts";
import { Note, SectionTitle, dayLabel, kg, signed, today, useMuscleName } from "@/components/strength/common";

type Props = { memberId: string; version: number; onError: (m: string) => void; onStart: () => void };

export function RecordsTab({ memberId, version, onError, onStart }: Props) {
  const { t } = useI18n();
  const muscleName = useMuscleName();
  const [data, setData] = useState<StrengthInsights | null>(null);

  useEffect(() => {
    let live = true;
    api<StrengthInsights>(`/strength/insights?weeks=12${memberQuery(memberId, "&")}`)
      .then((d) => live && setData(d))
      .catch((e) => live && onError(errorText(e)));
    return () => {
      live = false;
    };
  }, [memberId, version, onError]);

  if (data && data.records.length === 0) {
    return (
      <Card>
        <EmptyState icon={Dumbbell} title="No records yet" text="Log a few workouts and your best lifts, streaks and coach's notes show up here." action={<button className="text-sm font-semibold text-brand" onClick={onStart}>Type your first workout</button>} />
      </Card>
    );
  }
  const trainingDays = data?.calendar.filter((d) => d.sets > 0) ?? [];
  return (
    <div>
      <h2 className="mb-3 text-lg font-bold text-ink">{t("strength.tips")}</h2>
      <div className="grid gap-2 md:grid-cols-2">
        {data?.tips.map((tip, i) => <Note key={`${tip.kind}${i}`} tone={tip.tone}>{tip.text}</Note>)}
        {data && data.tips.length === 0 ? <Note tone="good">Nothing to fix. Keep adding a rep or a little weight each week.</Note> : null}
      </div>

      <SectionTitle>{t("strength.prs")}</SectionTitle>
      <div className="space-y-2 sm:hidden">
        {data?.records.map((r) => (
          <Card key={r.exercise_id} className="p-4">
            <div className="flex flex-wrap items-center gap-1.5">
              <span className="font-semibold text-ink">{r.exercise_name}</span>
              {r.new_pr ? <Badge tone="good"><Trophy size={11} className="mr-1" aria-hidden />New</Badge> : null}
              {r.plateau ? <Badge tone="warn">Stuck 3 wk</Badge> : null}
            </div>
            <div className="text-xs text-muted">{muscleName(r.primary_muscle)} · {r.sessions} session{r.sessions === 1 ? "" : "s"}</div>
            <dl className="mt-3 grid grid-cols-2 gap-x-3 gap-y-2 text-sm" style={{ fontVariantNumeric: "tabular-nums" }}>
              <div><dt className="text-xs text-muted">Best (e1RM)</dt><dd className="font-semibold text-ink">{kg(r.best_e1rm_kg)} <span className="text-xs font-normal text-muted">{dayLabel(r.best_on)}</span></dd></div>
              <div><dt className="text-xs text-muted">Best set</dt><dd>{r.best_set}</dd></div>
              <div><dt className="text-xs text-muted">Since start</dt><dd>{r.gain_pct === null ? "—" : signed(num(r.gain_pct), "%", 1)} <span className="text-xs text-muted">from {kg(r.first_e1rm_kg)}</span></dd></div>
              <div><dt className="text-xs text-muted">× body weight</dt><dd>{r.relative_to_bw ? `${num(r.relative_to_bw).toFixed(2)}×` : "—"}</dd></div>
            </dl>
            {r.next ? <div className="mt-3 rounded-md bg-white/[0.03] px-3 py-2 text-sm"><span className="text-xs text-muted">Next time </span><span className="text-ink">{r.next.text}</span>{r.next.alt ? <div className="text-xs text-muted">{r.next.alt}</div> : null}</div> : null}
          </Card>
        ))}
      </div>
      <Card className="hidden overflow-hidden sm:block">
        <Table head={["Exercise", "Best (e1RM)", "Best set", "Heaviest", "Since start", "× body wt", "Next time"]} minWidth={860}>
          {data?.records.map((r) => (
            <tr key={r.exercise_id} className="border-t border-border align-top" style={{ fontVariantNumeric: "tabular-nums" }}>
              <td className="p-3">
                <div className="font-semibold text-ink">{r.exercise_name}</div>
                <div className="mt-0.5 flex flex-wrap items-center gap-1 text-xs text-muted">
                  {muscleName(r.primary_muscle)} · {r.sessions} session{r.sessions === 1 ? "" : "s"}
                  {r.new_pr ? <Badge tone="good"><Trophy size={11} className="mr-1" aria-hidden />New</Badge> : null}
                  {r.plateau ? <Badge tone="warn">Stuck 3 wk</Badge> : null}
                </div>
              </td>
              <td className="p-3"><div className="font-semibold text-ink">{kg(r.best_e1rm_kg)}</div><div className="text-xs text-muted">{dayLabel(r.best_on)}</div></td>
              <td className="p-3">{r.best_set}</td>
              <td className="p-3">{kg(r.heaviest_kg, 2)} × {r.heaviest_reps}<div className="text-xs text-muted">{dayLabel(r.heaviest_on)}</div></td>
              <td className="p-3">{r.gain_pct === null ? "—" : <span className="font-semibold text-ink">{signed(num(r.gain_pct), "%", 1)}</span>}<div className="text-xs text-muted">from {kg(r.first_e1rm_kg)}</div></td>
              <td className="p-3">{r.relative_to_bw ? `${num(r.relative_to_bw).toFixed(2)}×` : "—"}</td>
              <td className="p-3">{r.next ? <><div className="text-ink">{r.next.text}</div>{r.next.alt ? <div className="text-xs text-muted">{r.next.alt}</div> : null}</> : "—"}</td>
            </tr>
          ))}
        </Table>
      </Card>
      <p className="mt-2 text-xs text-muted">Best = estimated one-rep max from any set. × body wt = that best divided by your body weight on the day. Next time: one more rep until about 12, then the smallest jump in weight.</p>

      <SectionTitle>{t("strength.calendar")}</SectionTitle>
      <div className="grid gap-3 lg:grid-cols-[1fr_16rem]">
        <Card className="p-4">
          {data ? <CalendarHeatmap from={data.calendar_from} today={today()} days={data.calendar} ariaLabel={`Training days over the last 26 weeks: ${trainingDays.length} days with training`} /> : null}
          <TableToggle label="Show training days as a list">
            <Table head={["Day", "Sets"]} minWidth={0}>
              {[...trainingDays].reverse().map((d) => (
                <tr key={d.day} className="border-t border-border"><td className="p-2">{dayLabel(d.day)}</td><td className="p-2">{d.sets}</td></tr>
              ))}
            </Table>
          </TableToggle>
        </Card>
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-1">
          <StatTile label="Streak" value={`${data?.streak_weeks ?? 0} week${data?.streak_weeks === 1 ? "" : "s"}`} sub="in a row with training" />
          <StatTile label="Last trained" value={data?.last_trained ? dayLabel(data.last_trained) : "—"} sub={`${trainingDays.length} training days in 26 weeks`} />
        </div>
      </div>

      {data && data.neglected.length ? (
        <>
          <SectionTitle>No direct work for 2 weeks</SectionTitle>
          <div className="flex flex-wrap gap-2">
            {data.neglected.map((n) => (
              <span key={n.muscle} className="rounded-full border border-border bg-white/[0.03] px-3 py-1 text-xs text-zinc-300">
                <span className="font-semibold text-ink">{muscleName(n.muscle)}</span> · {n.last_on ? `${n.days_ago} days ago` : "never"}
              </span>
            ))}
          </div>
        </>
      ) : null}
    </div>
  );
}
