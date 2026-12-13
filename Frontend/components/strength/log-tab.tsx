"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { CalendarDays, CheckCircle2, CircleX, Pencil, Plus, Repeat, Scale, Sparkles, Trash2, Trophy } from "lucide-react";
import { api, del, patch, post, put } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import type { Exercise, PersonalRecord, QuickLine, QuickLogResult, StrengthInsights, WorkoutSet } from "@/lib/types";
import { num } from "@/lib/types";
import { Badge, Button, Card, Field, Input, Notice, Select, Textarea, errorText } from "@/components/ui";
import { memberQuery } from "@/components/member-picker";
import { dayLabel, kg, today, useMuscleName } from "@/components/strength/common";

// Rep-max formulas lose accuracy past ~12 reps, so the server counts more reps as 12 (a safe lower bound).
const EPLEY_MAX_REPS = 12;
const e1rmOf = (weight: number, reps: number) => (reps > 1 ? weight * (1 + Math.min(reps, EPLEY_MAX_REPS) / 30) : weight);
const MUSCLE_KEYS = ["chest", "back", "shoulders", "biceps", "triceps", "forearms", "quads", "hamstrings", "glutes", "calves", "core"];
const EQUIPMENT = ["barbell", "dumbbell", "machine", "cable", "bodyweight", "kettlebell", "band", "other"];
const EXAMPLES = ["bench 60x8x3", "squat 100 5x5", "pullup +10x8", "ohp 40x8,8,6", "bw 72.5"];
const BODY_NAMES: Record<string, string> = { weight_kg: "Body weight", waist_cm: "Waist", chest_cm: "Chest", arm_cm: "Arm", thigh_cm: "Thigh" };

type Props = { memberId: string; staff: boolean; version: number; onChanged: () => void; onError: (m: string) => void };

export function LogTab({ memberId, staff, version, onChanged, onError }: Props) {
  const { t } = useI18n();
  const [sets, setSets] = useState<WorkoutSet[]>([]);
  const [records, setRecords] = useState<PersonalRecord[]>([]);
  const [bodyWeight, setBodyWeight] = useState<string | null>(null);
  const muscleName = useMuscleName();

  const load = useCallback(async () => {
    try {
      const [s, ins] = await Promise.all([
        api<WorkoutSet[]>(`/strength/sets?${memberQuery(memberId, "")}`),
        api<StrengthInsights>(`/strength/insights?weeks=4${memberQuery(memberId, "&")}`),
      ]);
      setSets(s);
      setRecords(ins.records);
      setBodyWeight(ins.body_weight_kg);
    } catch (e) {
      onError(errorText(e));
    }
  }, [memberId, onError]);

  useEffect(() => {
    load();
  }, [load, version]);

  return (
    <div className="space-y-4">
      <QuickLog memberId={memberId} onSaved={onChanged} onError={onError} />
      <details className="group rounded-xl border border-border bg-panel">
        <summary className="cursor-pointer select-none p-4 font-bold text-ink">
          Pick from the list instead <span className="ml-1 text-xs font-semibold text-brand group-open:hidden">Open</span>
        </summary>
        <div className="border-t border-border p-4">
          <LogSets memberId={memberId} bodyWeight={bodyWeight} records={records} muscleName={muscleName} onLogged={onChanged} onError={onError} />
        </div>
      </details>
      {staff ? <GymExercises muscleName={muscleName} onError={onError} /> : null}

      <h2 className="pt-4 text-lg font-bold text-ink">{t("strength.recent")}</h2>
      <RecentSets sets={sets} muscleName={muscleName} onChanged={onChanged} onError={onError} />
    </div>
  );
}

type SetGroup = { key: string; day: string; name: string; muscle: string; weight: number; load: number; reps: number; e1rm: string; ids: string[] };

/** The last 14 days, by day; identical sets in a row fold into one line ("3 × 60 kg × 8"). */
function RecentSets({ sets, muscleName, onChanged, onError }: { sets: WorkoutSet[]; muscleName: (m: string) => string; onChanged: () => void; onError: (m: string) => void }) {
  const days = useMemo(() => {
    const out: [string, SetGroup[]][] = [];
    for (const s of sets) {
      if (out.length === 0 || out[out.length - 1][0] !== s.performed_on) out.push([s.performed_on, []]);
      const groups = out[out.length - 1][1];
      const prev = groups[groups.length - 1];
      if (prev && prev.name === s.exercise_name && prev.weight === num(s.weight_kg) && prev.reps === s.reps) prev.ids.push(s.id);
      else groups.push({ key: s.id, day: s.performed_on, name: s.exercise_name, muscle: s.primary_muscle, weight: num(s.weight_kg), load: num(s.load_kg ?? s.weight_kg), reps: s.reps, e1rm: s.e1rm_kg, ids: [s.id] });
    }
    return out;
  }, [sets]);

  if (sets.length === 0) return <Card><p className="p-4 text-sm text-muted">No sets in the last 14 days yet. Type your first workout above.</p></Card>;
  return (
    <Card className="divide-y divide-border">
      {days.map(([day, groups]) => (
        <div key={day} className="p-4">
          <div className="text-xs font-semibold uppercase tracking-wide text-muted">{dayLabel(day)} · {groups.reduce((n, g) => n + g.ids.length, 0)} sets</div>
          <ul className="mt-2 space-y-2">
            {groups.map((g) => (
              <li key={g.key} className="flex items-center gap-3 text-sm">
                <div className="min-w-0 flex-1">
                  <span className="font-semibold text-ink">{g.name}</span> <span className="text-xs text-muted">{muscleName(g.muscle)}</span>
                  <div className="text-zinc-300" style={{ fontVariantNumeric: "tabular-nums" }}>
                    {g.ids.length > 1 ? `${g.ids.length} × ` : ""}
                    {g.load !== g.weight ? `BW${g.weight > 0 ? ` +${kg(g.weight, 2)}` : ""} (${kg(g.load)})` : kg(g.weight, 2)} × {g.reps}
                    <span className="text-muted"> · e1RM {kg(g.e1rm)}</span>
                  </div>
                </div>
                <button
                  className="rounded-md p-1.5 text-muted hover:bg-red-500/10 hover:text-red-300"
                  aria-label={`Delete one ${g.name} set`}
                  title="Delete one set"
                  onClick={async () => {
                    try {
                      await del(`/strength/sets/${g.ids[0]}`);
                      onChanged();
                    } catch (e) {
                      onError(errorText(e));
                    }
                  }}
                >
                  <Trash2 size={15} />
                </button>
              </li>
            ))}
          </ul>
        </div>
      ))}
    </Card>
  );
}

/** "3 × 60 kg × 8" for runs of identical sets; bodyweight sets show the load lifted. */
function summarize(sets: QuickLine["sets"]) {
  const parts: string[] = [];
  let i = 0;
  while (i < sets.length) {
    let j = i;
    while (j + 1 < sets.length && sets[j + 1].weight_kg === sets[i].weight_kg && sets[j + 1].reps === sets[i].reps) j++;
    const s = sets[i];
    const w = num(s.weight_kg);
    const load = num(s.load_kg);
    const what = load !== w ? `${w > 0 ? `BW +${w} kg` : "BW"} (${kg(load)})` : kg(w, 2);
    parts.push(`${j > i ? `${j - i + 1} × ` : ""}${what} × ${s.reps}`);
    i = j + 1;
  }
  return parts.join(", ");
}

function QuickLog({ memberId, onSaved, onError }: { memberId: string; onSaved: () => void; onError: (m: string) => void }) {
  const [text, setText] = useState("");
  const [day, setDay] = useState(today());
  const [preview, setPreview] = useState<QuickLogResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState("");
  const ticket = useRef(0);
  const box = useRef<HTMLTextAreaElement>(null);
  const member = useMemo(() => (memberId ? { member_id: memberId } : {}), [memberId]);

  useEffect(() => {
    if (!text.trim()) {
      setPreview(null);
      return;
    }
    const mine = ++ticket.current;
    const timer = setTimeout(async () => {
      try {
        const result = await post<QuickLogResult>("/strength/quick-log", { text, performed_on: day, dry_run: true, ...member });
        if (mine === ticket.current) setPreview(result);
      } catch (e) {
        if (mine === ticket.current) onError(errorText(e));
      }
    }, 300);
    return () => clearTimeout(timer);
  }, [text, day, member, onError]);

  const lines = preview?.lines ?? [];
  const setCount = lines.reduce((n, l) => n + (l.error ? 0 : l.sets.length), 0);
  const bodyCount = lines.filter((l) => l.kind === "body" && !l.error).length;
  const canSave = !!preview && preview.errors === 0 && setCount + bodyCount > 0 && !busy;

  async function save() {
    if (!canSave) return;
    setBusy(true);
    try {
      const result = await post<QuickLogResult>("/strength/quick-log", { text, performed_on: day, dry_run: false, ...member });
      const parts = [result.sets_saved ? `${result.sets_saved} set${result.sets_saved === 1 ? "" : "s"}` : "", result.body_saved ? "body entry" : ""].filter(Boolean);
      setDone(`Saved ${parts.join(" and ")}.${result.new_prs.length ? ` New record: ${result.new_prs.join(", ")}!` : ""}`);
      setText("");
      setPreview(null);
      onSaved();
    } catch (e) {
      onError(errorText(e));
    } finally {
      setBusy(false);
    }
  }

  async function repeatLast() {
    try {
      const last = await api<{ performed_on: string | null; text: string }>(`/strength/quick-log/last${memberQuery(memberId)}`);
      if (!last.text) {
        onError("No workout saved yet, so there is nothing to repeat.");
        return;
      }
      setText(`# Last workout, ${dayLabel(last.performed_on as string)}. Change any number, then save.\n${last.text}`);
      setDone("");
      box.current?.focus();
    } catch (e) {
      onError(errorText(e));
    }
  }

  function insert(example: string) {
    setText((v) => (v.trim() ? `${v.replace(/\s*$/, "")}\n${example}` : example));
    box.current?.focus();
  }

  return (
    <Card className="p-4 sm:p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="flex items-center gap-2 text-lg font-bold text-ink"><Sparkles size={18} className="text-brand" aria-hidden />Type your workout</h2>
          <p className="mt-0.5 text-sm text-muted">One exercise per line. It works out the sets, your strength and any new record as you type.</p>
        </div>
        <Button variant="ghost" onClick={repeatLast}><Repeat size={15} />Repeat last workout</Button>
      </div>
      <Notice message={done} />
      <div className="mt-3 grid gap-3 lg:grid-cols-[1fr_1fr]">
        <div>
          <Textarea
            ref={box}
            value={text}
            onChange={(e) => {
              setText(e.target.value);
              setDone("");
            }}
            onKeyDown={(e) => {
              if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) {
                e.preventDefault();
                save();
              }
            }}
            rows={7}
            spellCheck={false}
            autoCapitalize="none"
            autoCorrect="off"
            aria-label="Workout, one exercise per line"
            placeholder={"bench 60x8x3\nsquat 100 5x5\npullup +10x8,8,6\nbw 72.5"}
            className="min-h-40 font-mono text-[15px] leading-6"
          />
          <div className="mt-2 flex flex-wrap items-center gap-1.5">
            {EXAMPLES.map((ex) => (
              <button key={ex} type="button" onClick={() => insert(ex)} className="rounded-full border border-border px-2.5 py-1 font-mono text-xs text-zinc-300 hover:border-brand/50 hover:text-brand">
                {ex}
              </button>
            ))}
          </div>
          <div className="mt-3 flex flex-wrap items-end gap-2">
            <Field label="Day" className="w-full sm:w-44">
              <Input type="date" max={today()} value={day} onChange={(e) => setDay(e.target.value)} />
            </Field>
            <Button onClick={save} disabled={!canSave} className="w-full sm:w-auto">
              <Plus size={16} />
              {setCount + bodyCount ? `Save ${setCount ? `${setCount} set${setCount === 1 ? "" : "s"}` : ""}${setCount && bodyCount ? " + body" : bodyCount ? "body entry" : ""}` : "Save"}
            </Button>
          </div>
          {preview && preview.errors > 0 ? <p className="mt-2 text-xs text-red-300">Fix the line{preview.errors > 1 ? "s" : ""} marked in red to save. Nothing is saved until every line reads right.</p> : null}
          <details className="mt-3 text-xs text-muted">
            <summary className="cursor-pointer font-semibold text-zinc-300">How to type it</summary>
            <ul className="mt-2 space-y-1 font-mono">
              <li>bench 60x8 <span className="font-sans">· one set, 60 kg × 8</span></li>
              <li>bench 60x8x3 <span className="font-sans">· 3 sets of 60 × 8</span></li>
              <li>bench 60x8,8,7 <span className="font-sans">· 3 sets at 60: 8, 8, 7 reps</span></li>
              <li>squat 100 5x5 <span className="font-sans">· 5 sets of 5 at 100 kg</span></li>
              <li>pullup x8 / 3x8 / +10x8 <span className="font-sans">· bodyweight; “+” adds kg on a belt</span></li>
              <li>bench 135lb x5 <span className="font-sans">· pounds become kg</span></li>
              <li>bw 72.5 · waist 81 · arm 35 <span className="font-sans">· body weight and tape (cm, or “in”)</span></li>
              <li>yesterday / 12/12 / mon <span className="font-sans">· lines below are for that day</span></li>
            </ul>
            <p className="mt-2">Short names work: bp, ohp, dl, rdl, pulldown, curl, pushdown, calf. Ctrl + Enter saves.</p>
          </details>
        </div>
        <div aria-live="polite" className="min-h-24 rounded-lg border border-dashed border-border p-3">
          {lines.length === 0 ? <p className="text-sm text-muted">Your sets show up here as you type, with what you lifted last time and what to try next.</p> : null}
          <ul className="space-y-2">
            {lines.map((l) => <PreviewLine key={`${l.line_no}${l.text}`} line={l} />)}
          </ul>
        </div>
      </div>
    </Card>
  );
}

function PreviewLine({ line }: { line: QuickLine }) {
  const muscleName = useMuscleName();
  if (line.kind === "date") {
    return <li className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-muted"><CalendarDays size={14} aria-hidden />{dayLabel(line.performed_on)}</li>;
  }
  if (line.error) {
    return (
      <li className="flex gap-2 text-sm">
        <CircleX size={16} className="mt-0.5 shrink-0 text-red-400" aria-hidden />
        <div><span className="font-mono text-zinc-300">{line.text}</span><div className="text-red-300">{line.error}</div></div>
      </li>
    );
  }
  if (line.kind === "body") {
    const [key, value] = Object.entries(line.body ?? {})[0] ?? ["", ""];
    return (
      <li className="flex gap-2 text-sm">
        <Scale size={16} className="mt-0.5 shrink-0 text-brand" aria-hidden />
        <div><span className="font-semibold text-ink">{BODY_NAMES[key] ?? key}</span> <span className="text-zinc-300">{num(value)} {key === "weight_kg" ? "kg" : "cm"}</span>
          <span className="text-muted"> · {dayLabel(line.performed_on)}</span>{line.note ? <div className="text-xs text-muted">{line.note}</div> : null}</div>
      </li>
    );
  }
  const best = Math.max(...line.sets.map((s) => num(s.e1rm_kg)));
  return (
    <li className="flex gap-2 text-sm">
      <CheckCircle2 size={16} className="mt-0.5 shrink-0 text-brand" aria-hidden />
      <div className="min-w-0">
        <div className="flex flex-wrap items-center gap-x-2">
          <span className="font-semibold text-ink">{line.exercise_name}</span>
          <span className="text-xs text-muted">{muscleName(line.primary_muscle ?? "")}</span>
          {line.new_pr ? <Badge tone="good"><Trophy size={11} className="mr-1" aria-hidden />New record</Badge> : null}
        </div>
        <div className="text-zinc-300">{summarize(line.sets)} <span className="text-muted">· strength {kg(best)}</span></div>
        {line.note ? <div className="text-xs text-muted">{line.note}</div> : null}
        {line.last ? <div className="text-xs text-muted">Last {line.last}{line.next ? <> · <span className="text-zinc-300">try {line.next}</span></> : null}</div> : null}
      </div>
    </li>
  );
}

function LogSets({ memberId, bodyWeight, records, muscleName, onLogged, onError }: {
  memberId: string; bodyWeight: string | null; records: PersonalRecord[]; muscleName: (m: string) => string; onLogged: () => void; onError: (m: string) => void;
}) {
  const { t } = useI18n();
  const [exercises, setExercises] = useState<Exercise[]>([]);
  const [muscle, setMuscle] = useState("chest");
  const [exerciseId, setExerciseId] = useState("");
  const [weight, setWeight] = useState("20");
  const [reps, setReps] = useState("8");
  const [count, setCount] = useState("3");
  const [day, setDay] = useState(today());
  const [bw, setBw] = useState("");
  useEffect(() => setBw(bodyWeight ? String(num(bodyWeight)) : ""), [bodyWeight]);

  useEffect(() => {
    api<Exercise[]>("/strength/exercises").then(setExercises).catch(() => setExercises([]));
  }, []);
  const muscles = useMemo(() => Array.from(new Set(exercises.map((e) => e.primary_muscle))), [exercises]);
  const options = useMemo(() => exercises.filter((e) => e.primary_muscle === muscle), [exercises, muscle]);
  useEffect(() => {
    if (!options.some((o) => o.id === exerciseId)) setExerciseId(options[0]?.id ?? "");
  }, [options, exerciseId]);

  const selected = options.find((o) => o.id === exerciseId);
  const record = records.find((r) => r.exercise_id === exerciseId);
  // Pre-fill what to try next from the last session of this exercise.
  useEffect(() => {
    if (record?.next) {
      setWeight(String(num(record.next.weight_kg)));
      setReps(String(record.next.reps));
    }
  }, [record]);
  const bodyweightMove = selected?.equipment === "bodyweight";
  const e1rm = e1rmOf(num(weight) + (bodyweightMove ? num(bodyWeight) : 0), num(reps));

  async function saveBodyWeight() {
    try {
      await put("/strength/body-weight", { body_weight_kg: bw, ...(memberId ? { member_id: memberId } : {}) });
      onLogged();
    } catch (e) {
      onError(errorText(e));
    }
  }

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
    <div>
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
        <Field label={bodyweightMove ? "Added kg" : "Weight kg"}>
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
        <Button type="submit" disabled={!exerciseId || (bodyweightMove && !bodyWeight)}><Plus size={16} />e1RM {e1rm.toFixed(1)}</Button>
      </form>
      {record ? (
        <p className="mt-2 text-xs text-muted">
          Last time ({dayLabel(record.last_on)}): <span className="font-mono text-zinc-300">{record.last_sets}</span> · best {kg(record.best_e1rm_kg)}
          {record.next ? <> · filled in: <span className="text-zinc-300">{record.next.text}</span>{record.next.alt ? `, ${record.next.alt}` : ""}</> : null}
        </p>
      ) : null}
      {bodyweightMove || !bodyWeight ? (
        <div className="mt-3 flex flex-wrap items-end gap-2 rounded-md bg-white/[0.03] p-3">
          <Field label="Body weight kg" className="w-40">
            <Input type="number" min={21} max={399} step={0.1} value={bw} onChange={(e) => setBw(e.target.value)} />
          </Field>
          <Button variant="ghost" disabled={!(num(bw) > 20)} onClick={saveBodyWeight}>{t("save")}</Button>
          <p className="flex-1 text-xs text-muted">
            {bodyweightMove
              ? `${selected?.name} lifts your body weight, so strength = (body weight + added kg). ${bodyWeight ? "" : "Save your body weight first."}`
              : "Save your body weight to track push-ups, pull-ups and dips."}
          </p>
        </div>
      ) : null}
    </div>
  );
}

const blankExercise = { name: "", primary_muscle: "chest", secondary_muscles: [] as string[], equipment: "barbell" };

/** Coaches add exercises their gym uses, with the muscles they help, and edit or delete unused ones. */
function GymExercises({ muscleName, onError }: { muscleName: (m: string) => string; onError: (m: string) => void }) {
  const [open, setOpen] = useState(false);
  const [list, setList] = useState<Exercise[]>([]);
  const [form, setForm] = useState(blankExercise);
  const [editing, setEditing] = useState<string | null>(null);

  const load = useCallback(() => api<Exercise[]>("/strength/exercises").then((all) => setList(all.filter((e) => e.gym_id))).catch(() => undefined), []);
  useEffect(() => {
    if (open) load();
  }, [open, load]);

  function toggleHelper(m: string) {
    const has = form.secondary_muscles.includes(m);
    setForm({ ...form, secondary_muscles: has ? form.secondary_muscles.filter((x) => x !== m) : [...form.secondary_muscles, m].slice(0, 4) });
  }

  async function save(event: React.FormEvent) {
    event.preventDefault();
    try {
      if (editing) await patch(`/strength/exercises/${editing}`, form);
      else await post("/strength/exercises", form);
      setForm(blankExercise);
      setEditing(null);
      load();
    } catch (e) {
      onError(errorText(e));
    }
  }

  return (
    <Card className="p-4">
      <button className="flex w-full items-center justify-between text-left font-bold text-ink" onClick={() => setOpen(!open)} aria-expanded={open}>
        Your gym&apos;s exercises <span className="text-xs font-semibold text-brand">{open ? "Hide" : "Add machines and moves your gym has"}</span>
      </button>
      {open ? (
        <>
          <form onSubmit={save} className="mt-3 space-y-3">
            <div className="grid gap-2 sm:grid-cols-3">
              <Field label="Name"><Input required minLength={2} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} /></Field>
              <Field label="Main muscle">
                <Select value={form.primary_muscle} onChange={(e) => setForm({ ...form, primary_muscle: e.target.value, secondary_muscles: form.secondary_muscles.filter((m) => m !== e.target.value) })}>
                  {MUSCLE_KEYS.map((m) => <option key={m} value={m}>{muscleName(m)}</option>)}
                </Select>
              </Field>
              <Field label="Equipment">
                <Select value={form.equipment} onChange={(e) => setForm({ ...form, equipment: e.target.value })}>{EQUIPMENT.map((q) => <option key={q} value={q}>{q}</option>)}</Select>
              </Field>
            </div>
            <fieldset>
              <legend className="text-sm font-semibold text-ink">Helper muscles (count at half weight, up to 4)</legend>
              <div className="mt-1 flex flex-wrap gap-2">
                {MUSCLE_KEYS.filter((m) => m !== form.primary_muscle).map((m) => (
                  <label key={m} className={`cursor-pointer rounded-full border px-3 py-1 text-xs font-semibold ${form.secondary_muscles.includes(m) ? "border-brand bg-brand/10 text-brand" : "border-border text-zinc-400"}`}>
                    <input type="checkbox" className="sr-only" checked={form.secondary_muscles.includes(m)} onChange={() => toggleHelper(m)} />
                    {muscleName(m)}
                  </label>
                ))}
              </div>
            </fieldset>
            <div className="flex gap-2">
              <Button type="submit">{editing ? "Save changes" : <><Plus size={16} />Add exercise</>}</Button>
              {editing ? <Button type="button" variant="ghost" onClick={() => { setEditing(null); setForm(blankExercise); }}>Cancel</Button> : null}
            </div>
          </form>
          <ul className="mt-3 divide-y divide-border">
            {list.map((ex) => (
              <li key={ex.id} className="flex items-center gap-2 py-2 text-sm">
                <span className="flex-1 font-semibold">{ex.name}</span>
                <span className="text-xs text-muted">{muscleName(ex.primary_muscle)}{ex.secondary_muscles.length ? ` + ${ex.secondary_muscles.map(muscleName).join(", ")}` : ""} · {ex.equipment}</span>
                <button className="rounded-md p-1 text-muted hover:bg-white/5" aria-label={`Edit ${ex.name}`} onClick={() => { setEditing(ex.id); setForm({ name: ex.name, primary_muscle: ex.primary_muscle, secondary_muscles: ex.secondary_muscles, equipment: ex.equipment }); }}><Pencil size={14} /></button>
                <button
                  className="rounded-md p-1 text-muted hover:bg-red-500/10 hover:text-red-300"
                  aria-label={`Delete ${ex.name}`}
                  onClick={async () => {
                    try {
                      await del(`/strength/exercises/${ex.id}`);
                      load();
                    } catch (e) {
                      onError(errorText(e));
                    }
                  }}
                >
                  <Trash2 size={14} />
                </button>
              </li>
            ))}
            {list.length === 0 ? <li className="py-2 text-sm text-muted">No gym exercises yet. The shared list has 28.</li> : null}
          </ul>
        </>
      ) : null}
    </Card>
  );
}
