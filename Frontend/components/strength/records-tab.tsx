"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Dumbbell, Trophy } from "lucide-react";
import { api } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { useSession } from "@/lib/session";
import type { PersonalRecord, StrengthInsights, TrainingProfile } from "@/lib/types";
import { num } from "@/lib/types";
import { Badge, Card, EmptyState, Table, errorText } from "@/components/ui";
import { memberQuery } from "@/components/member-picker";
import { CalendarHeatmap, StatTile, TableToggle } from "@/components/charts";
import { Note, SectionTitle, dayLabel, kg, signed, today, useMuscleName } from "@/components/strength/common";
import { useTr } from "@/lib/hindi";

type Props = { memberId: string; version: number; onError: (m: string) => void; onStart: () => void };

const EXPERIENCE: Record<string, string> = { beginner: "Beginner", intermediate: "Intermediate", advanced: "Advanced" };
const GOAL: Record<string, string> = { gain: "gaining", lose: "losing", maintain: "keeping weight" };

/** Who this is: what the member told us about themselves (all optional). */
function ProfileLine({ profile, own }: { profile: TrainingProfile | null; own: boolean }) {
  const tr = useTr();
  const p = profile;
  const parts = p ? [
    p.experience ? tr(EXPERIENCE[p.experience]) : null,
    p.sex || p.age ? [p.sex ? (p.sex === "female" ? tr("Female") : tr("Male")) : null, p.age ? tr("{n} yrs", { n: p.age }) : null].filter(Boolean).join(", ") : null,
    p.height_cm ? `${p.height_cm} cm` : null,
    p.training_days_per_week ? tr(p.training_days_per_week === 1 ? "aims for 1 day a week" : "aims for {n} days a week", { n: p.training_days_per_week }) : null,
    p.weight_goal ? tr(GOAL[p.weight_goal]) : null,
  ].filter(Boolean) : [];
  if (!parts.length && !own) return null;
  return (
    <p className="mb-4 flex flex-wrap items-center gap-x-2 gap-y-1 text-[15px] text-soft">
      {parts.length ? parts.map((x, i) => <span key={i} className="rounded-full bg-white/5 px-2.5 py-0.5 ring-1 ring-inset ring-white/10">{x}</span>) : <span className="text-muted">{tr("Add your height, age and sex for calorie targets and strength levels.")}</span>}
      {own ? <Link href="/account" className="font-medium text-ember-text hover:underline">{parts.length ? tr("Edit") : tr("Add them in My account")}</Link> : null}
    </p>
  );
}

function Level({ r }: { r: PersonalRecord }) {
  const tr = useTr();
  if (!r.level) return null;
  return <div className="text-sm text-muted"><span className="font-medium text-soft">{tr(r.level)}</span>{r.next_level ? `, ${tr("{level} at {kg}", { level: tr(r.next_level), kg: kg(r.next_level_kg) })}` : ""}</div>;
}

export function RecordsTab({ memberId, version, onError, onStart }: Props) {
  const tr = useTr();
  const { t } = useI18n();
  const { user } = useSession();
  const muscleName = useMuscleName();
  const [data, setData] = useState<StrengthInsights | null>(null);
  const own = !memberId || memberId === user?.member_id;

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
        <EmptyState icon={Dumbbell} title={tr("No records yet")} text={tr("Log a few workouts and your best lifts, streaks and coach's notes show up here.")} action={<button className="text-[15px] font-semibold text-ember-text" onClick={onStart}>{tr("Type your first workout")}</button>} />
      </Card>
    );
  }
  const trainingDays = data?.calendar.filter((d) => d.sets > 0) ?? [];
  return (
    <div>
      {data ? <ProfileLine profile={data.profile} own={own} /> : null}
      <h2 className="mb-3 text-lg font-bold text-ink">{t("strength.tips")}</h2>
      <div className="grid gap-2 md:grid-cols-2">
        {data?.tips.map((tip, i) => <Note key={`${tip.kind}${i}`} tone={tip.tone}>{tr(tip.text)}</Note>)}
        {data && data.tips.length === 0 ? <Note tone="good">{tr("Nothing to fix. Keep adding a rep or a little weight each week.")}</Note> : null}
      </div>

      <SectionTitle>{t("strength.prs")}</SectionTitle>
      <div className="space-y-2 sm:hidden">
        {data?.records.map((r) => (
          <Card key={r.exercise_id} className="p-4">
            <div className="flex flex-wrap items-center gap-1.5">
              <span className="font-semibold text-ink">{r.exercise_name}</span>
              {r.new_pr ? <Badge tone="good"><Trophy size={11} className="mr-1" aria-hidden />{tr("New")}</Badge> : null}
              {r.plateau ? <Badge tone="warn">{tr("Stuck 3 wk")}</Badge> : null}
            </div>
            <div className="text-sm text-muted">{muscleName(r.primary_muscle)}, {r.sessions === 1 ? tr("1 session") : tr("{n} sessions", { n: r.sessions })}</div>
            <dl className="mt-3 grid grid-cols-2 gap-x-3 gap-y-2 text-[15px]" style={{ fontVariantNumeric: "tabular-nums" }}>
              <div><dt className="text-sm text-muted">{tr("Best (e1RM)")}</dt><dd className="font-semibold text-ink">{kg(r.best_e1rm_kg)} <span className="text-sm font-normal text-muted">{dayLabel(r.best_on)}</span></dd></div>
              <div><dt className="text-sm text-muted">{tr("Best set")}</dt><dd>{r.best_set}</dd></div>
              <div><dt className="text-sm text-muted">{tr("Since start")}</dt><dd>{r.gain_pct === null ? "—" : signed(num(r.gain_pct), "%", 1)} <span className="text-sm text-muted">{tr("from {kg}", { kg: kg(r.first_e1rm_kg) })}</span></dd></div>
              <div><dt className="text-sm text-muted">{tr("× body weight")}</dt><dd>{r.relative_to_bw ? `${num(r.relative_to_bw).toFixed(2)}×` : "—"}<Level r={r} /></dd></div>
            </dl>
            {r.next ? <div className="mt-3 rounded-xl bg-white/[0.03] px-3 py-2 text-[15px]"><span className="text-sm text-muted">{tr("Next time")} </span><span className="text-ink">{r.next.text}</span>{r.next.alt ? <div className="text-sm text-muted">{tr(r.next.alt)}</div> : null}</div> : null}
          </Card>
        ))}
      </div>
      <Card className="hidden overflow-hidden sm:block">
        <Table head={[tr("Exercise"), tr("Best (e1RM)"), tr("Best set"), tr("Heaviest"), tr("Since start"), tr("× body wt"), tr("Next time")]} minWidth={860}>
          {data?.records.map((r) => (
            <tr key={r.exercise_id} className="border-t border-border align-top" style={{ fontVariantNumeric: "tabular-nums" }}>
              <td className="p-3">
                <div className="font-semibold text-ink">{r.exercise_name}</div>
                <div className="mt-0.5 flex flex-wrap items-center gap-1 text-sm text-muted">
                  {muscleName(r.primary_muscle)}, {r.sessions === 1 ? tr("1 session") : tr("{n} sessions", { n: r.sessions })}
                  {r.new_pr ? <Badge tone="good"><Trophy size={11} className="mr-1" aria-hidden />{tr("New")}</Badge> : null}
                  {r.plateau ? <Badge tone="warn">{tr("Stuck 3 wk")}</Badge> : null}
                </div>
              </td>
              <td className="p-3"><div className="font-semibold text-ink">{kg(r.best_e1rm_kg)}</div><div className="text-sm text-muted">{dayLabel(r.best_on)}</div></td>
              <td className="p-3">{r.best_set}</td>
              <td className="p-3">{kg(r.heaviest_kg, 2)} × {r.heaviest_reps}<div className="text-sm text-muted">{dayLabel(r.heaviest_on)}</div></td>
              <td className="p-3">{r.gain_pct === null ? "—" : <span className="font-semibold text-ink">{signed(num(r.gain_pct), "%", 1)}</span>}<div className="text-sm text-muted">from {kg(r.first_e1rm_kg)}</div></td>
              <td className="p-3">{r.relative_to_bw ? `${num(r.relative_to_bw).toFixed(2)}×` : "—"}<Level r={r} /></td>
              <td className="p-3">{r.next ? <><div className="text-ink">{r.next.text}</div>{r.next.alt ? <div className="text-sm text-muted">{tr(r.next.alt)}</div> : null}</> : "—"}</td>
            </tr>
          ))}
        </Table>
      </Card>
      <p className="mt-2 text-sm text-muted">{tr("Best = estimated one-rep max from any set. × body wt = that best divided by body weight on the day. Next time: one more rep until about 12, then the smallest jump in weight. Level (bench, squat, deadlift, overhead press): rough gym standards for sex and body weight; the weight shown is the best (e1RM) that reaches the next one.")}</p>

      <SectionTitle>{t("strength.calendar")}</SectionTitle>
      <div className="grid gap-3 lg:grid-cols-[1fr_16rem]">
        <Card className="p-4">
          {data ? <CalendarHeatmap from={data.calendar_from} today={today()} days={data.calendar} ariaLabel={`Training days over the last 26 weeks: ${trainingDays.length} days with training`} /> : null}
          <TableToggle label={tr("Show training days as a list")}>
            <Table head={[tr("Day"), tr("Sets")]} minWidth={0}>
              {[...trainingDays].reverse().map((d) => (
                <tr key={d.day} className="border-t border-border"><td className="p-2">{dayLabel(d.day)}</td><td className="p-2">{d.sets}</td></tr>
              ))}
            </Table>
          </TableToggle>
        </Card>
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-1">
          <StatTile label={tr("Streak")} value={tr(data?.streak_weeks === 1 ? "1 week" : "{n} weeks", { n: data?.streak_weeks ?? 0 })} sub={data?.days_target && data.days_target > 1 ? tr("in a row with {n}+ training days", { n: data.days_target }) : tr("in a row with training")} />
          <StatTile label={tr("Last trained")} value={data?.last_trained ? dayLabel(data.last_trained) : "—"} sub={tr("{n} training days in 26 weeks", { n: trainingDays.length })} />
        </div>
      </div>

      {data && data.neglected.length ? (
        <>
          <SectionTitle>{tr("No direct work for 2 weeks")}</SectionTitle>
          <div className="flex flex-wrap gap-2">
            {data.neglected.map((n) => (
              <span key={n.muscle} className="rounded-full border border-border bg-white/[0.03] px-3 py-1 text-sm text-soft">
                <span className="font-semibold text-ink">{muscleName(n.muscle)}</span>, {n.last_on ? tr("{n} days ago", { n: n.days_ago ?? 0 }) : tr("never")}
              </span>
            ))}
          </div>
        </>
      ) : null}
    </div>
  );
}
