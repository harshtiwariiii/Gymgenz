"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { CalendarDays, CheckCircle2, ChevronDown, CircleX, Pencil, Plus, Repeat, Scale, Sparkles, Trash2, Trophy } from "lucide-react";
import { api, del, patch, post } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import type { Exercise, PersonalRecord, QuickLine, QuickLogResult, StrengthInsights, WorkoutSet } from "@/lib/types";
import { num } from "@/lib/types";
import { EQUIPMENT, MUSCLES } from "@/lib/strength";
import { Badge, Button, Card, Field, Input, Notice, Select, Textarea, errorText } from "@/components/ui";
import { memberQuery } from "@/components/member-picker";
import { dayLabel, kg, today, useMuscleName } from "@/components/strength/common";
import { LogWorkout } from "@/components/strength/log-workout";
import { useTr } from "@/lib/hindi";
const EXAMPLES = ["bench 60x8x3", "squat 100 5x5", "pullup +10x8", "ohp 40x8,8,6", "bw 72.5"];
const BODY_NAMES: Record<string, string> = { weight_kg: "Body weight", waist_cm: "Waist", chest_cm: "Chest", arm_cm: "Arm", thigh_cm: "Thigh" };

type Props = { memberId: string; staff: boolean; version: number; onChanged: () => void; onError: (m: string) => void };

export function LogTab({ memberId, staff, version, onChanged, onError }: Props) {
  const { t } = useI18n();
  const [sets, setSets] = useState<WorkoutSet[]>([]);
  const [records, setRecords] = useState<PersonalRecord[]>([]);
  const [bodyWeight, setBodyWeight] = useState<string | null>(null);
  const [loadedFor, setLoadedFor] = useState<string | null>(null);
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
      setLoadedFor(memberId);
    } catch (e) {
      onError(errorText(e));
    }
  }, [memberId, onError]);

  useEffect(() => {
    load();
  }, [load, version]);

  // Phone: the screen, typing, the gym's exercises, recent sets. Laptop: the screen
  // (at most 480 px wide) with recent sets beside it, the rest below.
  return (
    <div className="grid gap-4 lg:grid-cols-[minmax(0,480px)_minmax(0,1fr)] lg:items-start">
      <div className="-mx-4 min-w-0 sm:mx-0 lg:col-start-1 lg:row-start-1">
        <LogWorkout
          key={memberId || "me"}
          memberId={memberId}
          coach={staff}
          version={version}
          ready={loadedFor === memberId}
          recentSets={loadedFor === memberId ? sets : []}
          records={loadedFor === memberId ? records : []}
          bodyWeight={loadedFor === memberId ? bodyWeight : null}
          onChanged={onChanged}
          onError={onError}
        />
      </div>
      <details className="group min-w-0 lg:col-span-2">
        <summary className="flex min-h-11 cursor-pointer select-none list-none items-center justify-between gap-3 rounded-xl border border-border bg-panel p-4 text-ink [&::-webkit-details-marker]:hidden">
          <span>
            <span className="block font-bold">{t("log.typeInstead")}</span>
            <span className="block text-sm font-medium text-muted">{t("log.typeInsteadHint")}</span>
          </span>
          <ChevronDown size={18} aria-hidden className="flex-none text-muted group-open:rotate-180" />
        </summary>
        <div className="mt-3">
          <QuickLog memberId={memberId} onSaved={onChanged} onError={onError} />
        </div>
      </details>
      {staff ? (
        <div className="min-w-0 lg:col-span-2">
          <GymExercises muscleName={muscleName} onChanged={onChanged} onError={onError} />
        </div>
      ) : null}
      <div className="min-w-0 lg:col-start-2 lg:row-start-1">
        <h2 className="mb-3 text-lg font-bold text-ink">{t("strength.recent")}</h2>
        <RecentSets sets={sets} muscleName={muscleName} onChanged={onChanged} onError={onError} />
      </div>
    </div>
  );
}

type SetGroup = { key: string; day: string; exerciseId: string; name: string; muscle: string; weight: number; load: number; reps: number; e1rm: string; ids: string[] };

/** The last 14 days, by day; identical sets in a row fold into one line ("3 × 60 kg × 8").
 * Identical means the e1RM too: sets with a different "how many more" answer stay apart. */
function RecentSets({ sets, muscleName, onChanged, onError }: { sets: WorkoutSet[]; muscleName: (m: string) => string; onChanged: () => void; onError: (m: string) => void }) {
  const tr = useTr();
  const { t } = useI18n();
  const [editing, setEditing] = useState<string | null>(null);
  const [weight, setWeight] = useState("");
  const [reps, setReps] = useState("");
  const days = useMemo(() => {
    const out: [string, SetGroup[]][] = [];
    for (const s of sets) {
      if (out.length === 0 || out[out.length - 1][0] !== s.performed_on) out.push([s.performed_on, []]);
      const groups = out[out.length - 1][1];
      const prev = groups[groups.length - 1];
      if (prev && prev.exerciseId === s.exercise_id && prev.weight === num(s.weight_kg) && prev.reps === s.reps && num(prev.e1rm) === num(s.e1rm_kg)) prev.ids.push(s.id);
      else groups.push({ key: s.id, day: s.performed_on, exerciseId: s.exercise_id, name: s.exercise_name, muscle: s.primary_muscle, weight: num(s.weight_kg), load: num(s.load_kg ?? s.weight_kg), reps: s.reps, e1rm: s.e1rm_kg, ids: [s.id] });
    }
    return out;
  }, [sets]);

  if (sets.length === 0) return <Card><p className="p-4 text-[15px] text-muted">{tr("No sets in the last 14 days yet. Type your first workout above.")}</p></Card>;
  return (
    <Card className="divide-y divide-border">
      {days.map(([day, groups]) => (
        <div key={day} className="p-4">
          <div className="text-sm font-semibold  text-muted">{dayLabel(day)}, {tr("{n} sets", { n: groups.reduce((n, g) => n + g.ids.length, 0) })}</div>
          <ul className="mt-2 space-y-2">
            {groups.map((g) => editing === g.ids[0] ? (
              <li key={g.key} className="text-[15px]">
                <form
                  className="flex flex-wrap items-end gap-2"
                  onSubmit={async (event) => {
                    event.preventDefault();
                    try {
                      await patch(`/strength/sets/${g.ids[0]}`, { weight_kg: weight, reps: Number(reps) });
                      setEditing(null);
                      onChanged();
                    } catch (e) {
                      onError(errorText(e));
                    }
                  }}
                >
                  <span className="w-full font-semibold text-ink">{g.name}</span>
                  <Field label={t("log.weightField")} className="w-28">
                    <Input type="number" min={0} max={500} step={0.25} required value={weight} onChange={(e) => setWeight(e.target.value)} />
                  </Field>
                  <Field label={t("log.repsField")} className="w-20">
                    <Input type="number" min={1} max={50} step={1} required value={reps} onChange={(e) => setReps(e.target.value)} />
                  </Field>
                  <Button type="submit">{t("save")}</Button>
                  <Button type="button" variant="ghost" onClick={() => setEditing(null)}>{t("cancel")}</Button>
                </form>
              </li>
            ) : (
              <li key={g.key} className="flex items-center gap-1 text-[15px]">
                <div className="min-w-0 flex-1">
                  <span className="font-semibold text-ink">{g.name}</span> <span className="text-sm text-muted">{muscleName(g.muscle)}</span>
                  <div className="text-soft" style={{ fontVariantNumeric: "tabular-nums" }}>
                    {g.ids.length > 1 ? `${g.ids.length} × ` : ""}
                    {g.load !== g.weight ? `BW${g.weight > 0 ? ` +${kg(g.weight, 2)}` : ""} (${kg(g.load)})` : kg(g.weight, 2)} × {g.reps}
                    <span className="text-muted">, e1RM {kg(g.e1rm)}</span>
                  </div>
                </div>
                <button
                  className="grid size-11 flex-none place-items-center rounded-xl text-muted hover:bg-white/5 hover:text-ink"
                  aria-label={t("recent.editOne").replace("{name}", g.name)}
                  onClick={() => {
                    setEditing(g.ids[0]);
                    setWeight(String(g.weight));
                    setReps(String(g.reps));
                  }}
                >
                  <Pencil size={15} />
                </button>
                <button
                  className="grid size-11 flex-none place-items-center rounded-xl text-muted hover:bg-red-500/10 hover:text-red-300"
                  aria-label={tr("Delete one {name} set", { name: g.name })}
                  title={tr("Delete one set")}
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
  const tr = useTr();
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
      const parts = [result.sets_saved ? result.sets_saved === 1 ? tr("1 set") : tr("{n} sets", { n: result.sets_saved }) : "", result.body_saved ? tr("body entry") : ""].filter(Boolean);
      setDone(tr("Saved: {what}.", { what: parts.join(", ") }) + (result.new_prs.length ? ` ${tr("New record: {names}!", { names: result.new_prs.join(", ") })}` : ""));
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
        onError(tr("No workout saved yet, so there is nothing to repeat."));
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
          <h2 className="flex items-center gap-2 text-lg font-bold text-ink"><Sparkles size={18} className="text-ember-text" aria-hidden />{tr("Type your workout")}</h2>
          <p className="mt-0.5 text-[15px] text-muted">{tr("One exercise per line. It works out the sets, your strength and any new record as you type.")}</p>
        </div>
        <Button variant="ghost" onClick={repeatLast}><Repeat size={15} />{tr("Repeat last workout")}</Button>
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
            aria-label={tr("Workout, one exercise per line")}
            placeholder={"bench 60x8x3\nsquat 100 5x5\npullup +10x8,8,6\nbw 72.5"}
            className="min-h-40 font-mono text-[15px] leading-6"
          />
          <div className="mt-2 flex flex-wrap items-center gap-1.5">
            {EXAMPLES.map((ex) => (
              <button key={ex} type="button" onClick={() => insert(ex)} className="rounded-full border border-border px-2.5 py-1 font-mono text-sm text-soft hover:border-ember/50 hover:text-ember-text">
                {ex}
              </button>
            ))}
          </div>
          <div className="mt-3 flex flex-wrap items-end gap-2">
            <Field label={tr("Day")} className="w-full sm:w-44">
              <Input type="date" max={today()} value={day} onChange={(e) => setDay(e.target.value)} />
            </Field>
            <Button onClick={save} disabled={!canSave} className="w-full sm:w-auto">
              <Plus size={16} />
              {setCount + bodyCount ? tr("Save {what}", { what: [setCount === 1 ? tr("1 set") : setCount ? tr("{n} sets", { n: setCount }) : "", bodyCount ? tr("body entry") : ""].filter(Boolean).join(" + ") }) : tr("Save")}
            </Button>
          </div>
          {preview && preview.errors > 0 ? <p className="mt-2 text-sm text-red-300">{tr("Fix the lines marked in red to save. Nothing is saved until every line reads right.")}</p> : null}
          <details className="mt-3 text-sm text-muted">
            <summary className="cursor-pointer font-semibold text-soft">{tr("How to type it")}</summary>
            <ul className="mt-2 space-y-1 font-mono">
              <li>bench 60x8 <span className="font-sans">{tr("· one set, 60 kg × 8")}</span></li>
              <li>bench 60x8x3 <span className="font-sans">{tr("· 3 sets of 60 × 8")}</span></li>
              <li>bench 60x8,8,7 <span className="font-sans">{tr("· 3 sets at 60: 8, 8, 7 reps")}</span></li>
              <li>squat 100 5x5 <span className="font-sans">{tr("· 5 sets of 5 at 100 kg")}</span></li>
              <li>pullup x8 / 3x8 / +10x8 <span className="font-sans">{tr("· bodyweight; “+” adds kg on a belt")}</span></li>
              <li>bench 135lb x5 <span className="font-sans">{tr("· pounds become kg")}</span></li>
              <li>bw 72.5, waist 81, arm 35 <span className="font-sans">{tr("· body weight and tape (cm, or “in”)")}</span></li>
              <li>yesterday / 12/12 / mon <span className="font-sans">{tr("· lines below are for that day")}</span></li>
            </ul>
            <p className="mt-2">{tr("Short names work: bp, ohp, dl, rdl, pulldown, curl, pushdown, calf. Ctrl + Enter saves.")}</p>
          </details>
        </div>
        <div aria-live="polite" className="min-h-24 rounded-xl border border-dashed border-border p-3">
          {lines.length === 0 ? <p className="text-[15px] text-muted">{tr("Your sets show up here as you type, with what you lifted last time and what to try next.")}</p> : null}
          <ul className="space-y-2">
            {lines.map((l) => <PreviewLine key={`${l.line_no}${l.text}`} line={l} />)}
          </ul>
        </div>
      </div>
    </Card>
  );
}

function PreviewLine({ line }: { line: QuickLine }) {
  const tr = useTr();
  const muscleName = useMuscleName();
  if (line.kind === "date") {
    return <li className="flex items-center gap-2 text-sm font-semibold  text-muted"><CalendarDays size={14} aria-hidden />{dayLabel(line.performed_on)}</li>;
  }
  if (line.error) {
    return (
      <li className="flex gap-2 text-[15px]">
        <CircleX size={16} className="mt-0.5 shrink-0 text-red-400" aria-hidden />
        <div><span className="font-mono text-soft">{line.text}</span><div className="text-red-300">{line.error}</div></div>
      </li>
    );
  }
  if (line.kind === "body") {
    const [key, value] = Object.entries(line.body ?? {})[0] ?? ["", ""];
    return (
      <li className="flex gap-2 text-[15px]">
        <Scale size={16} className="mt-0.5 shrink-0 text-ember-text" aria-hidden />
        <div><span className="font-semibold text-ink">{tr(BODY_NAMES[key] ?? key)}</span> <span className="text-soft">{num(value)} {key === "weight_kg" ? "kg" : "cm"}</span>
          <span className="text-muted">, {dayLabel(line.performed_on)}</span>{line.note ? <div className="text-sm text-muted">{line.note}</div> : null}</div>
      </li>
    );
  }
  const best = Math.max(...line.sets.map((s) => num(s.e1rm_kg)));
  return (
    <li className="flex gap-2 text-[15px]">
      <CheckCircle2 size={16} className="mt-0.5 shrink-0 text-ember-text" aria-hidden />
      <div className="min-w-0">
        <div className="flex flex-wrap items-center gap-x-2">
          <span className="font-semibold text-ink">{line.exercise_name}</span>
          <span className="text-sm text-muted">{muscleName(line.primary_muscle ?? "")}</span>
          {line.new_pr ? <Badge tone="good"><Trophy size={11} className="mr-1" aria-hidden />{tr("New record")}</Badge> : null}
        </div>
        <div className="text-soft">{summarize(line.sets)} <span className="text-muted">· strength {kg(best)}</span></div>
        {line.note ? <div className="text-sm text-muted">{line.note}</div> : null}
        {line.last ? <div className="text-sm text-muted">{tr("Last {sets}", { sets: line.last })}{line.next ? <>, <span className="text-soft">{tr("try {sets}", { sets: line.next })}</span></> : null}</div> : null}
      </div>
    </li>
  );
}

const blankExercise = { name: "", primary_muscle: "chest", secondary_muscles: [] as string[], equipment: "barbell" };

/** Coaches add exercises their gym uses, with the muscles they help, and edit or delete unused ones. */
function GymExercises({ muscleName, onChanged, onError }: { muscleName: (m: string) => string; onChanged: () => void; onError: (m: string) => void }) {
  const tr = useTr();
  const [open, setOpen] = useState(false);
  const [list, setList] = useState<Exercise[]>([]);
  const [form, setForm] = useState(blankExercise);
  const [editing, setEditing] = useState<string | null>(null);

  const load = useCallback(() => api<Exercise[]>("/strength/exercises").then((all) => setList(all.filter((e) => e.gym_id && !e.member_id))).catch(() => undefined), []);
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
      onChanged();
    } catch (e) {
      onError(errorText(e));
    }
  }

  return (
    <Card className="p-4">
      <button className="flex w-full items-center justify-between text-left font-bold text-ink" onClick={() => setOpen(!open)} aria-expanded={open}>
        {tr("Your gym's exercises")} <span className="text-sm font-semibold text-ember-text">{open ? tr("Hide") : tr("Add machines and moves your gym has")}</span>
      </button>
      {open ? (
        <>
          <form onSubmit={save} className="mt-3 space-y-3">
            <div className="grid gap-2 sm:grid-cols-3">
              <Field label={tr("Name")}><Input required minLength={2} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} /></Field>
              <Field label={tr("Main muscle")}>
                <Select value={form.primary_muscle} onChange={(e) => setForm({ ...form, primary_muscle: e.target.value, secondary_muscles: form.secondary_muscles.filter((m) => m !== e.target.value) })}>
                  {MUSCLES.map((m) => <option key={m} value={m}>{muscleName(m)}</option>)}
                </Select>
              </Field>
              <Field label={tr("Equipment")}>
                <Select value={form.equipment} onChange={(e) => setForm({ ...form, equipment: e.target.value })}>{EQUIPMENT.map((q) => <option key={q} value={q}>{q}</option>)}</Select>
              </Field>
            </div>
            <fieldset>
              <legend className="text-[15px] font-semibold text-ink">{tr("Helper muscles (count at half weight, up to 4)")}</legend>
              <div className="mt-1 flex flex-wrap gap-2">
                {MUSCLES.filter((m) => m !== form.primary_muscle).map((m) => (
                  <label key={m} className={`cursor-pointer rounded-full border px-3 py-1 text-sm font-semibold ${form.secondary_muscles.includes(m) ? "border-ember bg-ember/10 text-ember-text" : "border-border text-muted"}`}>
                    <input type="checkbox" className="sr-only" checked={form.secondary_muscles.includes(m)} onChange={() => toggleHelper(m)} />
                    {muscleName(m)}
                  </label>
                ))}
              </div>
            </fieldset>
            <div className="flex gap-2">
              <Button type="submit">{editing ? tr("Save changes") : <><Plus size={16} />{tr("Add exercise")}</>}</Button>
              {editing ? <Button type="button" variant="ghost" onClick={() => { setEditing(null); setForm(blankExercise); }}>{tr("Cancel")}</Button> : null}
            </div>
          </form>
          <ul className="mt-3 divide-y divide-border">
            {list.map((ex) => (
              <li key={ex.id} className="flex items-center gap-2 py-2 text-[15px]">
                <span className="flex-1 font-semibold">{ex.name}</span>
                <span className="text-sm text-muted">{muscleName(ex.primary_muscle)}{ex.secondary_muscles.length ? ` + ${ex.secondary_muscles.map(muscleName).join(", ")}` : ""}, {ex.equipment}</span>
                <button className="rounded-xl p-1 text-muted hover:bg-white/5" aria-label={tr("Edit {name}", { name: ex.name })} onClick={() => { setEditing(ex.id); setForm({ name: ex.name, primary_muscle: ex.primary_muscle, secondary_muscles: ex.secondary_muscles, equipment: ex.equipment }); }}><Pencil size={14} /></button>
                <button
                  className="rounded-xl p-1 text-muted hover:bg-red-500/10 hover:text-red-300"
                  aria-label={tr("Delete {name}", { name: ex.name })}
                  onClick={async () => {
                    try {
                      await del(`/strength/exercises/${ex.id}`);
                      load();
                      onChanged();
                    } catch (e) {
                      onError(errorText(e));
                    }
                  }}
                >
                  <Trash2 size={14} />
                </button>
              </li>
            ))}
            {list.length === 0 ? <li className="py-2 text-[15px] text-muted">{tr("No gym exercises yet. The shared list has 28.")}</li> : null}
          </ul>
        </>
      ) : null}
    </Card>
  );
}
