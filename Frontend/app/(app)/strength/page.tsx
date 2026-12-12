"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { Plus, Trash2, TrendingDown, TrendingUp } from "lucide-react";
import { api, del, post } from "@/lib/api";
import { MUSCLE_NAMES, useI18n } from "@/lib/i18n";
import type { Exercise, ExerciseProgress, StrengthProgress, WorkoutSet } from "@/lib/types";
import { num } from "@/lib/types";
import { Badge, Button, Card, ErrorBox, Field, Input, PageHeader, Select, Table, errorText } from "@/components/ui";
import { MemberPicker, memberQuery, useMemberChoice } from "@/components/member-picker";
import { LineChart } from "@/components/line-chart";

const today = () => new Date().toLocaleDateString("en-CA");
const kg = (v: number | string | null | undefined) => `${num(v).toLocaleString("en-IN", { maximumFractionDigits: 1 })} kg`;
const signed = (v: number, unit: string) => `${v > 0 ? "+" : ""}${v.toLocaleString("en-IN", { maximumFractionDigits: 2 })}${unit}`;

function GainBadge({ pct }: { pct: string | null }) {
  if (pct === null) return <Badge>—</Badge>;
  const v = num(pct);
  const Icon = v >= 0 ? TrendingUp : TrendingDown;
  return (
    <Badge tone={v > 0 ? "good" : v < 0 ? "bad" : "neutral"}>
      <Icon size={12} className="mr-1" aria-hidden />
      {signed(v, "% / wk")}
    </Badge>
  );
}

export default function StrengthPage() {
  const { t, lang } = useI18n();
  const { staff, members, memberId, setMemberId, ready } = useMemberChoice();
  const [weeks, setWeeks] = useState(8);
  const [progress, setProgress] = useState<StrengthProgress | null>(null);
  const [sets, setSets] = useState<WorkoutSet[]>([]);
  const [error, setError] = useState("");
  const muscleName = useCallback((m: string) => MUSCLE_NAMES[m]?.[lang] ?? m, [lang]);

  const load = useCallback(async () => {
    if (!ready) return;
    try {
      const q = memberQuery(memberId, "&");
      const [p, s] = await Promise.all([api<StrengthProgress>(`/strength/progress?weeks=${weeks}${q}`), api<WorkoutSet[]>(`/strength/sets?${memberQuery(memberId, "")}`)]);
      setProgress(p);
      setSets(s);
      setError("");
    } catch (e) {
      setError(errorText(e));
    }
  }, [memberId, ready, weeks]);

  useEffect(() => {
    load();
  }, [load]);

  return (
    <section>
      <PageHeader
        title={t("strength.title")}
        sub={t("strength.sub")}
        action={
          <div className="flex flex-wrap gap-2">
            {staff ? <MemberPicker members={members} value={memberId} onChange={setMemberId} /> : null}
            <Select className="w-32" value={weeks} onChange={(e) => setWeeks(Number(e.target.value))} aria-label="Weeks">
              {[4, 8, 12, 26].map((w) => <option key={w} value={w}>{w} weeks</option>)}
            </Select>
          </div>
        }
      />
      <ErrorBox message={error} />
      <LogSets memberId={memberId} muscleName={muscleName} onLogged={load} onError={setError} />

      <h2 className="mb-3 mt-6 text-lg font-bold text-ink">{t("strength.byMuscle")}</h2>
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
                {m.exercises} exercise{m.exercises > 1 ? "s" : ""} · last week {last ? `${kg(last.volume_kg)} volume, ${last.sets} sets` : "—"}
              </div>
              {last?.avg_change_pct !== null && last?.avg_change_pct !== undefined ? (
                <div className="mt-1 text-xs font-semibold text-ink">vs previous week: {signed(num(last.avg_change_pct), "%")}</div>
              ) : null}
            </Card>
          );
        })}
      </div>

      <h2 className="mb-3 mt-6 text-lg font-bold text-ink">{t("strength.byExercise")}</h2>
      <div className="grid gap-4 lg:grid-cols-2">
        {progress?.exercises.map((ex) => <ExerciseCard key={ex.exercise_id} ex={ex} muscleName={muscleName} />)}
      </div>
      <p className="mt-3 text-xs text-muted">
        Strength = estimated one-rep max (e1RM) = weight × (1 + reps ÷ 30), the best set of each week. Weekly gain = (latest − first) ÷ weeks between them.
      </p>

      <h2 className="mb-3 mt-6 text-lg font-bold text-ink">{t("strength.recent")}</h2>
      <Card className="overflow-hidden">
        <Table head={[t("date"), "Exercise", "Weight", "Reps", "e1RM", ""]}>
          {sets.map((s) => (
            <tr key={s.id} className="border-t border-border">
              <td className="p-3">{s.performed_on}</td>
              <td className="p-3 font-semibold">{s.exercise_name} <span className="text-xs font-normal text-muted">{muscleName(s.primary_muscle)}</span></td>
              <td className="p-3">{kg(s.weight_kg)}</td>
              <td className="p-3">{s.reps}</td>
              <td className="p-3">{kg(s.e1rm_kg)}</td>
              <td className="p-3 text-right">
                <button
                  className="rounded-md p-1 text-muted hover:bg-red-50 hover:text-red-700"
                  aria-label="Delete set"
                  onClick={async () => {
                    try {
                      await del(`/strength/sets/${s.id}`);
                      load();
                    } catch (e) {
                      setError(errorText(e));
                    }
                  }}
                >
                  <Trash2 size={15} />
                </button>
              </td>
            </tr>
          ))}
        </Table>
      </Card>
    </section>
  );
}

function ExerciseCard({ ex, muscleName }: { ex: ExerciseProgress; muscleName: (m: string) => string }) {
  return (
    <Card className="p-4">
      <div className="flex items-start justify-between gap-2">
        <div>
          <div className="font-bold text-ink">{ex.exercise_name}</div>
          <div className="text-xs text-muted">{muscleName(ex.primary_muscle)} · {kg(ex.first_e1rm_kg)} → {kg(ex.latest_e1rm_kg)}</div>
        </div>
        <div className="text-right">
          <GainBadge pct={ex.avg_weekly_gain_pct} />
          {ex.avg_weekly_gain_kg !== null ? <div className="mt-1 text-xs font-semibold text-ink">{signed(num(ex.avg_weekly_gain_kg), " kg / wk")}</div> : null}
        </div>
      </div>
      <div className="mt-3">
        <LineChart
          ariaLabel={`${ex.exercise_name} best estimated one-rep max by week`}
          unit="kg"
          height={110}
          points={ex.weeks.map((w) => ({ label: w.week_start.slice(5), value: num(w.best_e1rm_kg), tooltip: `Week of ${w.week_start}: e1RM ${kg(w.best_e1rm_kg)}, top set ${kg(w.top_weight_kg)}, ${w.sets} sets` }))}
        />
      </div>
      <Table head={["Week", "e1RM", "Top", "Volume", "Change"]} minWidth={0}>
        {ex.weeks.map((w) => (
          <tr key={w.week_start} className="border-t border-border">
            <td className="p-2">{w.week_start.slice(5)}</td>
            <td className="p-2 font-semibold">{kg(w.best_e1rm_kg)}</td>
            <td className="p-2">{kg(w.top_weight_kg)}</td>
            <td className="p-2">{kg(w.volume_kg)}</td>
            <td className={`p-2 ${w.change_kg === null ? "text-muted" : num(w.change_kg) >= 0 ? "text-brand" : "text-red-700"}`}>
              {w.change_kg === null ? "—" : `${signed(num(w.change_kg), " kg")} (${signed(num(w.change_pct), "%")})`}
            </td>
          </tr>
        ))}
      </Table>
    </Card>
  );
}

function LogSets({ memberId, muscleName, onLogged, onError }: { memberId: string; muscleName: (m: string) => string; onLogged: () => void; onError: (m: string) => void }) {
  const { t } = useI18n();
  const [exercises, setExercises] = useState<Exercise[]>([]);
  const [muscle, setMuscle] = useState("chest");
  const [exerciseId, setExerciseId] = useState("");
  const [weight, setWeight] = useState("20");
  const [reps, setReps] = useState("8");
  const [count, setCount] = useState("3");
  const [day, setDay] = useState(today());

  useEffect(() => {
    api<Exercise[]>("/strength/exercises").then(setExercises).catch(() => setExercises([]));
  }, []);
  const muscles = useMemo(() => Array.from(new Set(exercises.map((e) => e.primary_muscle))), [exercises]);
  const options = exercises.filter((e) => e.primary_muscle === muscle);
  useEffect(() => {
    if (!options.some((o) => o.id === exerciseId)) setExerciseId(options[0]?.id ?? "");
  }, [options, exerciseId]);

  const e1rm = num(reps) > 1 ? num(weight) * (1 + num(reps) / 30) : num(weight);
  const selected = options.find((o) => o.id === exerciseId);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    try {
      await post("/strength/sets", { exercise_id: exerciseId, weight_kg: weight, reps: Number(reps), sets: Number(count), performed_on: day, ...(memberId ? { member_id: memberId } : {}) });
      onLogged();
    } catch (e) {
      onError(errorText(e));
    }
  }

  return (
    <Card className="p-4">
      <h2 className="mb-3 font-bold text-ink">{t("strength.log")}</h2>
      <form onSubmit={submit} className="grid gap-3 sm:grid-cols-3 lg:grid-cols-[1fr_1.4fr_0.7fr_0.6fr_0.6fr_1fr_auto] lg:items-end">
        <Field label="Muscle">
          <Select value={muscle} onChange={(e) => setMuscle(e.target.value)}>
            {muscles.map((m) => <option key={m} value={m}>{muscleName(m)}</option>)}
          </Select>
        </Field>
        <Field label="Exercise">
          <Select value={exerciseId} onChange={(e) => setExerciseId(e.target.value)} required>
            {options.map((o) => <option key={o.id} value={o.id}>{o.name}</option>)}
          </Select>
        </Field>
        <Field label={selected?.equipment === "bodyweight" ? "Added kg" : "Weight kg"}>
          <Input type="number" min={0} max={500} step={0.25} value={weight} onChange={(e) => setWeight(e.target.value)} required />
        </Field>
        <Field label="Reps">
          <Input type="number" min={1} max={50} value={reps} onChange={(e) => setReps(e.target.value)} required />
        </Field>
        <Field label="Sets">
          <Input type="number" min={1} max={10} value={count} onChange={(e) => setCount(e.target.value)} required />
        </Field>
        <Field label={t("date")}>
          <Input type="date" max={today()} value={day} onChange={(e) => setDay(e.target.value)} required />
        </Field>
        <Button type="submit" disabled={!exerciseId}><Plus size={16} />e1RM {e1rm.toFixed(1)}</Button>
      </form>
    </Card>
  );
}
