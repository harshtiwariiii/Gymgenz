"use client";

import { useCallback, useEffect, useId, useLayoutEffect, useRef, useState } from "react";
import { Pencil } from "lucide-react";
import { api, del, patch, post, put } from "@/lib/api";
import { anek } from "@/lib/fonts";
import { fill, useI18n } from "@/lib/i18n";
import type { Exercise, ExerciseLastTime, PersonalRecord, WorkoutSet } from "@/lib/types";
import { num } from "@/lib/types";
import { createSpring, type Spring } from "@/lib/spring";
import { clampReps, clampWeight, estimate1rm, MAX_REPS, MAX_WEIGHT_KG, oneDecimal, plainKg, platesPerSide, weightStep } from "@/lib/strength";
import { errorText } from "@/components/ui";
import { memberQuery } from "@/components/member-picker";
import { today, useEquipmentName } from "@/components/strength/common";
import { BarPicture } from "@/components/strength/bar-picture";
import { ExerciseSheet } from "@/components/strength/exercise-sheet";
import { WeightRuler } from "@/components/strength/weight-ruler";

const REST_SECONDS = 90;
const START_WEIGHT: Record<string, number> = { barbell: 20, dumbbell: 10, kettlebell: 12, machine: 20, cable: 20 };

type Props = {
  /** "" = the signed-in member's own record; coaches always name the member. */
  memberId: string;
  /** Owner or trainer. */
  coach: boolean;
  version: number;
  /** The log tab's data has loaded for this member (recent sets, records, body weight). */
  ready: boolean;
  /** The last 14 days, newest first. */
  recentSets: WorkoutSet[];
  records: PersonalRecord[];
  bodyWeight: string | null;
  onChanged: () => void;
  onError: (message: string) => void;
};

/**
 * The "Log workout" screen: one exercise, one set at a time. Every set is saved the moment
 * it is done and shown only once the server has it; nothing about the workout is kept on
 * the device.
 */
export function LogWorkout({ memberId, coach, version, ready, recentSets, records, bodyWeight, onChanged, onError }: Props) {
  const { t } = useI18n();
  const equipmentName = useEquipmentName();
  const howManyId = useId();
  const [exercises, setExercises] = useState<Exercise[] | null>(null);
  const [exerciseId, setExerciseId] = useState("");
  const [weight, setWeight] = useState(20);
  const [reps, setReps] = useState(8);
  /** Today's sets of this exercise, oldest first, as the server has them. */
  const [sets, setSets] = useState<WorkoutSet[]>([]);
  const [last, setLast] = useState<ExerciseLastTime | null>(null);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [restUntil, setRestUntil] = useState<number | null>(null);
  const [clock, setClock] = useState(0);
  const [busy, setBusy] = useState<"save" | "delete" | "left" | "body" | null>(null);
  const [error, setError] = useState("");
  const [sheetOpen, setSheetOpen] = useState(false);
  const [typing, setTyping] = useState<"weight" | "reps" | null>(null);
  const [draft, setDraft] = useState("");
  const [bodyDraft, setBodyDraft] = useState("");
  /** Bumped by every load and every save: an answer to an older load is out of date. */
  const ticket = useRef(0);
  const prefilledFor = useRef("");
  const tableBox = useRef<HTMLDivElement>(null);
  const heading = useRef<HTMLHeadingElement>(null);
  const weightButton = useRef<HTMLButtonElement>(null);
  const repsButton = useRef<HTMLButtonElement>(null);
  const mainButton = useRef<HTMLButtonElement>(null);
  const nextSetButton = useRef<HTMLButtonElement>(null);
  const weightText = useRef<HTMLSpanElement>(null);
  const pop = useRef<Spring | null>(null);

  const exercise = exercises?.find((e) => e.id === exerciseId);
  const member = memberId ? { member_id: memberId } : {};

  // Shared, the gym's and this member's own exercises.
  useEffect(() => {
    let live = true;
    api<Exercise[]>(`/strength/exercises${memberQuery(memberId)}`)
      .then((list) => {
        if (live) setExercises(list);
      })
      .catch((e) => {
        if (live) {
          setExercises((current) => current ?? []);
          onError(errorText(e));
        }
      });
    return () => {
      live = false;
    };
  }, [memberId, version, onError]);

  // Start with the exercise logged most recently, or the first barbell exercise.
  useEffect(() => {
    if (!exercises || !ready || exercises.some((e) => e.id === exerciseId)) return;
    const known = new Set(exercises.map((e) => e.id));
    const latestRecord = records.filter((r) => known.has(r.exercise_id)).sort((a, b) => b.last_on.localeCompare(a.last_on))[0];
    setExerciseId(
      recentSets.find((s) => known.has(s.exercise_id))?.exercise_id ?? latestRecord?.exercise_id ?? exercises.find((e) => e.equipment === "barbell")?.id ?? exercises[0]?.id ?? "",
    );
  }, [exercises, ready, exerciseId, recentSets, records]);

  // Start weight and reps: what to try next after the last session, as the old form did.
  useEffect(() => {
    if (!exercise || prefilledFor.current === exercise.id) return;
    prefilledFor.current = exercise.id;
    const next = records.find((r) => r.exercise_id === exercise.id)?.next;
    setWeight(next ? clampWeight(num(next.weight_kg)) : START_WEIGHT[exercise.equipment] ?? 0);
    setReps(next ? clampReps(next.reps) : 8);
  }, [exercise, records]);

  const load = useCallback(async () => {
    if (!exerciseId) return;
    const mine = ++ticket.current;
    const day = today();
    try {
      const [todays, lastTime] = await Promise.all([
        api<WorkoutSet[]>(`/strength/sets?date_from=${day}&date_to=${day}${memberQuery(memberId, "&")}`),
        api<ExerciseLastTime>(`/strength/exercises/${exerciseId}/last${memberQuery(memberId)}`),
      ]);
      if (mine !== ticket.current) return;
      setSets(todays.filter((s) => s.exercise_id === exerciseId).reverse());
      setLast(lastTime);
    } catch (e) {
      if (mine === ticket.current) onError(errorText(e));
    }
  }, [exerciseId, memberId, onError]);

  useEffect(() => {
    load();
  }, [load, version]);

  // The rest timer counts down to an end time, so it is still right after the phone was locked.
  useEffect(() => {
    if (restUntil === null) return;
    const tick = () => {
      const now = Date.now();
      setClock(now);
      if (now >= restUntil) setRestUntil(null);
    };
    tick();
    const timer = setInterval(tick, 250);
    document.addEventListener("visibilitychange", tick);
    return () => {
      clearInterval(timer);
      document.removeEventListener("visibilitychange", tick);
    };
  }, [restUntil]);

  // The latest sets stay in view; older ones scroll.
  useEffect(() => {
    const box = tableBox.current;
    if (box) box.scrollTop = box.scrollHeight;
  }, [sets.length, exerciseId]);

  const equipment = exercise?.equipment ?? "";
  const bodyweightMove = equipment === "bodyweight";
  const bodyKg = bodyWeight ? num(bodyWeight) : null;
  const needsBody = bodyweightMove && bodyKg === null;
  const step = weightStep(equipment);
  const editingIndex = editingId ? sets.findIndex((s) => s.id === editingId) : -1;
  const editing = editingIndex >= 0;
  const lastSet = sets.length ? sets[sets.length - 1] : null;
  const restLeft = restUntil === null ? 0 : Math.max(0, Math.ceil((restUntil - clock) / 1000));
  const resting = !editing && restLeft > 0 && !!lastSet;
  const bestBeforeToday = last?.best_e1rm_kg != null ? num(last.best_e1rm_kg) : null;
  const strengthOf = (s: WorkoutSet) => num(s.e1rm_kg);
  /** The best before set i: before today, and today's sets before it. */
  const bestBefore = (i: number) => Math.max(bestBeforeToday ?? 0, ...sets.slice(0, i).map(strengthOf));

  // The record stamp is about the set just done (while resting) or the one being changed,
  // with the numbers the server saved. Never on the first day an exercise is logged.
  const focusIndex = resting ? sets.length - 1 : editing ? editingIndex : -1;
  const focusSet = focusIndex >= 0 ? sets[focusIndex] : null;
  const isRecord = !!focusSet && bestBeforeToday !== null && strengthOf(focusSet) > bestBefore(focusIndex) + 0.005;
  const stampText = focusSet ? fill(t("log.newRecord"), { kg: oneDecimal(strengthOf(focusSet)) }) : "";

  const strengthLine = (kg: number, best: number) =>
    best > 0 ? fill(t("log.strengthRecord"), { kg: oneDecimal(kg), best: oneDecimal(best) }) : fill(t("log.strength"), { kg: oneDecimal(kg) });
  const liveLoad = weight + (bodyweightMove ? bodyKg ?? 0 : 0);
  const note = !exercise
    ? ""
    : resting && lastSet
      ? // Once this set is the record, the stamp says so; "record 47" beside it would read as the old number.
        strengthLine(strengthOf(lastSet), isRecord ? 0 : bestBefore(sets.length - 1))
      : editing
        ? fill(t("log.changingSet"), { n: editingIndex + 1 })
        : strengthLine(estimate1rm(liveLoad, reps), Math.max(bestBeforeToday ?? 0, ...sets.map(strengthOf)));

  // The name stays on one line, as in the design: a long name steps down from 30 (26 on a
  // small phone) to 20 px before it gets "…". Screen readers always get the whole name.
  const exerciseName = exercise?.name ?? "";
  useLayoutEffect(() => {
    const h = heading.current;
    const row = h?.parentElement;
    if (!h || !row) return;
    const fit = () => {
      let size = window.matchMedia("(min-width: 380px)").matches ? 30 : 26;
      h.style.fontSize = `${size}px`;
      while (size > 20 && h.scrollWidth > h.clientWidth) {
        size -= 2;
        h.style.fontSize = `${size}px`;
      }
    };
    fit();
    const watch = new ResizeObserver(fit);
    watch.observe(row);
    document.fonts?.ready.then(fit);
    return () => watch.disconnect();
  }, [exerciseName]);

  // The big number swells a little each time the weight changes.
  useEffect(() => {
    pop.current = createSpring(1, (size) => {
      if (weightText.current) weightText.current.style.transform = size === 1 ? "" : `scale(${size})`;
    }, 420, 22);
    return () => pop.current?.stop();
  }, []);
  const poppedFor = useRef(weight);
  useEffect(() => {
    if (poppedFor.current === weight) return;
    poppedFor.current = weight;
    pop.current?.go(1, 1.6);
  }, [weight]);

  // "Set done" and the rest bar replace each other; keyboard focus moves along instead of
  // dropping to the page.
  const wasResting = useRef(resting);
  useEffect(() => {
    if (wasResting.current === resting) return;
    wasResting.current = resting;
    if (document.activeElement && document.activeElement !== document.body) return;
    (resting ? nextSetButton : mainButton).current?.focus({ preventScroll: true });
  }, [resting]);

  function plateText() {
    if (!exercise) return "";
    if (equipment === "barbell") {
      const plates = platesPerSide(weight);
      if (!plates) return "";
      return plates.length ? fill(t("log.eachSide"), { plates: plates.map(plainKg).join(" + ") }) : t("log.justBar");
    }
    if (equipment === "dumbbell") return t("log.eachDumbbell");
    if (equipment === "kettlebell") return t("log.eachKettlebell");
    if (equipment === "bodyweight") return t("log.addedWeight");
    return equipmentName(equipment);
  }

  const setText = (weightKg: number, setReps: number) =>
    bodyweightMove ? `${t("log.bw")}${weightKg > 0 ? ` +${plainKg(weightKg)}` : ""} × ${setReps}` : `${plainKg(weightKg)} × ${setReps}`;

  async function saveSet() {
    if (!exercise || busy || needsBody) return;
    setBusy("save");
    setError("");
    ++ticket.current;
    try {
      if (editingId) {
        const saved = await patch<WorkoutSet>(`/strength/sets/${editingId}`, { weight_kg: plainKg(weight), reps });
        setSets((list) => list.map((s) => (s.id === saved.id ? saved : s)));
        setEditingId(null);
      } else {
        const [saved] = await post<WorkoutSet[]>("/strength/sets", { exercise_id: exercise.id, weight_kg: plainKg(weight), reps, ...member });
        setSets((list) => [...list, saved]);
        const now = Date.now();
        setClock(now);
        setRestUntil(now + REST_SECONDS * 1000);
      }
      onChanged();
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(null);
    }
  }

  async function deleteSet() {
    if (!editingId || busy) return;
    setBusy("delete");
    setError("");
    ++ticket.current;
    try {
      await del(`/strength/sets/${editingId}`);
      setSets((list) => list.filter((s) => s.id !== editingId));
      setEditingId(null);
      onChanged();
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(null);
    }
  }

  /** "How many more could you do?": a tap saves it, the same tap again clears it. */
  async function answerRepsLeft(value: number) {
    if (!lastSet || busy) return;
    setBusy("left");
    setError("");
    ++ticket.current;
    try {
      const saved = await patch<WorkoutSet>(`/strength/sets/${lastSet.id}`, { reps_left: lastSet.reps_left === value ? null : value });
      setSets((list) => list.map((s) => (s.id === saved.id ? saved : s)));
      onChanged();
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(null);
    }
  }

  async function saveBodyWeight(event: React.FormEvent) {
    event.preventDefault();
    const kg = Number(bodyDraft.replace(",", "."));
    if (busy || !(kg > 20 && kg < 400)) return;
    setBusy("body");
    setError("");
    try {
      await put("/strength/body-weight", { body_weight_kg: String(kg), ...member });
      onChanged();
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(null);
    }
  }

  function editSet(s: WorkoutSet) {
    setEditingId(s.id);
    setWeight(num(s.weight_kg));
    setReps(s.reps);
    setRestUntil(null);
    setTyping(null);
    setError("");
  }

  function pick(next: Exercise) {
    setSheetOpen(false);
    if (next.id === exerciseId) return;
    ++ticket.current;
    setExerciseId(next.id);
    setSets([]);
    setLast(null);
    setEditingId(null);
    setRestUntil(null);
    setTyping(null);
    setError("");
  }

  function startTyping(which: "weight" | "reps") {
    setDraft(which === "weight" ? plainKg(weight) : String(reps));
    setTyping(which);
  }

  function finishTyping(keep: boolean, refocus: boolean) {
    const value = Number(draft.replace(",", ".").trim());
    if (keep && draft.trim() !== "" && Number.isFinite(value)) {
      if (typing === "weight") setWeight(clampWeight(value));
      if (typing === "reps") setReps(clampReps(value));
    }
    const button = typing === "weight" ? weightButton : repsButton;
    setTyping(null);
    if (refocus) requestAnimationFrame(() => button.current?.focus());
  }

  const weightLabel = plainKg(weight);
  // The big number shrinks to fit its column: 78 px when there is room (container query units).
  const weightFont = `min(78px, calc((100cqw - 34px) / ${(0.5 * weightLabel.length + 0.05).toFixed(2)}))`;
  const rows = Math.max(3, sets.length + 1);
  const clockText = `${Math.floor(restLeft / 60)}:${String(restLeft % 60).padStart(2, "0")}`;

  const numberInput = (which: "weight" | "reps") => (
    <input
      autoFocus
      inputMode={which === "weight" ? "decimal" : "numeric"}
      aria-label={which === "weight" ? t("log.weightField") : t("log.repsField")}
      value={draft}
      onChange={(event) => setDraft(event.target.value.replace(/[^\d.,]/g, ""))}
      onBlur={() => finishTyping(true, false)}
      onKeyDown={(event) => {
        if (event.key === "Enter") finishTyping(true, true);
        if (event.key === "Escape") finishTyping(false, true);
      }}
      className={`w-full rounded-2xl border-0 bg-key text-center font-extrabold tabular-nums text-white ${which === "weight" ? "h-[78px] text-[44px]" : "h-[50px] text-[34px]"}`}
    />
  );

  return (
    <section
      aria-labelledby={`${howManyId}-title`}
      className={`${anek.className} relative w-full max-w-[480px] overflow-hidden bg-night sm:rounded-[28px] px-4 pb-5 pt-3.5 text-white min-[380px]:px-[22px] [&_:focus-visible]:[outline-offset:2px] [&_:focus-visible]:[outline:3px_solid_#fff] [&_button]:pt-[5px]`}
    >
      <div className="relative z-[4] flex min-h-[44px] items-center justify-between gap-3">
        <h2
          ref={heading}
          id={`${howManyId}-title`}
          className="m-0 min-w-0 truncate text-[26px] font-extrabold leading-[44px] tracking-[-0.6px] min-[380px]:text-[30px]"
          style={{ fontStretch: "112%" }}
        >
          {exerciseName}
        </h2>
        <button
          type="button"
          onClick={() => setSheetOpen(true)}
          aria-haspopup="dialog"
          disabled={!exercises || busy === "save"}
          className="touch-grow h-11 flex-none !rounded-[22px] bg-white/[.13] px-4 text-[15px] font-semibold disabled:opacity-60"
        >
          {t("log.change")}
        </button>
      </div>

      <div className="relative -mx-4 -mt-2 min-[380px]:-mx-[22px]">
        <BarPicture weight={weight} barbell={equipment === "barbell"} />
        {isRecord && focusSet ? (
          <strong
            key={focusSet.id}
            className="absolute right-4 top-5 z-[5] -rotate-3 animate-stamp rounded-[9px] bg-record px-3.5 pb-[5px] pt-2 text-[19px] font-extrabold leading-[26px] text-ember-ink motion-reduce:animate-none min-[380px]:right-[22px]"
          >
            {stampText}
          </strong>
        ) : null}
      </div>
      <p className="sr-only" aria-live="polite">{isRecord ? stampText : ""}</p>

      <div className="relative z-[4] -mt-8">
        <p className="min-h-5 text-center text-[15px] leading-5 text-soft">{plateText()}</p>

        <div className="mt-1 grid grid-cols-[auto_minmax(0,1fr)_auto] items-center gap-2">
          <RoundButton label={fill(t("log.less"), { step: plainKg(step) })} disabled={!exercise || weight <= 0} onClick={() => setWeight((w) => clampWeight(w - step))}>
            −{plainKg(step)}
          </RoundButton>
          <div className="min-w-0 text-center [container-type:inline-size]">
            {typing === "weight" ? (
              numberInput("weight")
            ) : (
              <button
                ref={weightButton}
                type="button"
                onClick={() => startTyping("weight")}
                disabled={!exercise}
                aria-label={fill(t("log.weightTap"), { kg: weightLabel })}
                className="h-[78px] w-full whitespace-nowrap font-extrabold leading-[80px] tabular-nums"
                style={{ fontSize: weightFont, letterSpacing: "-2px" }}
              >
                <span ref={weightText} className="inline-block">
                  {weightLabel}
                  <span className="text-[22px] font-semibold tracking-normal"> kg</span>
                </span>
              </button>
            )}
          </div>
          <RoundButton label={fill(t("log.more"), { step: plainKg(step) })} disabled={!exercise || weight >= MAX_WEIGHT_KG} onClick={() => setWeight((w) => clampWeight(w + step))}>
            +{plainKg(step)}
          </RoundButton>
        </div>

        <WeightRuler value={weight} step={step} disabled={!exercise} onChange={setWeight} />

        <div className="mt-1 grid grid-cols-[auto_minmax(0,1fr)_auto] items-center gap-2">
          <RoundButton label={t("log.repLess")} disabled={!exercise || reps <= 1} onClick={() => setReps((r) => clampReps(r - 1))}>
            −1
          </RoundButton>
          <div className="min-w-0 text-center">
            {typing === "reps" ? (
              numberInput("reps")
            ) : (
              <button
                ref={repsButton}
                type="button"
                onClick={() => startTyping("reps")}
                disabled={!exercise}
                aria-label={fill(t("log.repsTap"), { n: reps })}
                className="h-[50px] w-full whitespace-nowrap text-[46px] font-extrabold leading-[50px] tabular-nums"
              >
                {reps}
                <span className="text-xl font-semibold"> {t("log.reps")}</span>
              </button>
            )}
          </div>
          <RoundButton label={t("log.repMore")} disabled={!exercise || reps >= MAX_REPS} onClick={() => setReps((r) => clampReps(r + 1))}>
            +1
          </RoundButton>
        </div>

        <div className="mt-2.5">
          {resting ? (
            <div className="relative flex h-[60px] items-center justify-between gap-2 overflow-hidden rounded-[30px] bg-key pl-[22px] pr-2">
              <div aria-hidden className="absolute inset-y-0 left-0 bg-ember/[.32]" style={{ width: `${(restLeft / REST_SECONDS) * 100}%` }} />
              <span className="relative text-[17px]">{t("log.rest")}</span>
              <span role="timer" aria-label={t("log.restLeft")} className="relative text-[32px] font-extrabold leading-9 tabular-nums">
                {clockText}
              </span>
              <button ref={nextSetButton} type="button" onClick={() => setRestUntil(null)} className="relative h-11 flex-none !rounded-[22px] bg-white px-[18px] text-base font-bold text-ember-ink">
                {t("log.nextSet")}
              </button>
            </div>
          ) : (
            <button
              ref={mainButton}
              type="button"
              onClick={saveSet}
              aria-busy={busy === "save"}
              disabled={!exercise || needsBody}
              className="min-h-[60px] touch-grow w-full !rounded-[30px] bg-main px-4 text-xl font-extrabold text-main-ink disabled:opacity-60"
            >
              {busy === "save" ? t("log.saving") : editing ? fill(t("log.saveSet"), { n: editingIndex + 1 }) : t("log.setDone")}
            </button>
          )}
          {error ? (
            <p role="alert" className="mt-2 text-[15px] leading-5 text-red-300">
              {error}
            </p>
          ) : null}
        </div>

        {needsBody && exercise ? (
          <form onSubmit={saveBodyWeight} className="mt-3 rounded-[18px] bg-smoke p-4">
            <p className="text-[15px] leading-5">{fill(t("log.bodyAsk"), { name: exercise.name })}</p>
            <div className="mt-3 flex items-end gap-2">
              <label className="flex min-w-0 flex-1 flex-col gap-1 text-[15px] leading-5 text-soft">
                {t("log.bodyField")}
                <input
                  inputMode="decimal"
                  value={bodyDraft}
                  onChange={(event) => setBodyDraft(event.target.value.replace(/[^\d.,]/g, ""))}
                  className="h-12 w-full rounded-2xl border-0 bg-[#2C2C33] px-4 text-lg font-semibold text-white"
                />
              </label>
              <button type="submit" aria-busy={busy === "body"} className="h-12 flex-none !rounded-3xl bg-white px-5 text-base font-bold text-ember-ink">
                {t("save")}
              </button>
            </div>
          </form>
        ) : (
          <div className="mt-1 flex min-h-[76px] flex-col justify-center gap-1">
            {resting && lastSet ? (
              <>
                <div role="group" aria-labelledby={howManyId} className="flex flex-wrap items-center justify-between gap-x-2 gap-y-2">
                  <span id={howManyId} className="min-w-0 max-w-[8rem] flex-1 basis-[6.5rem] text-[15px] leading-[19px]">
                    {t("log.howMany")}
                  </span>
                  <span className="flex flex-none gap-1.5">
                    {[0, 1, 2, 3].map((value) => (
                      <button
                        key={value}
                        type="button"
                        aria-pressed={lastSet.reps_left === value}
                        aria-label={value === 3 ? t("log.threePlus") : fill(t("log.moreReps"), { n: value })}
                        onClick={() => answerRepsLeft(value)}
                        className={`touch-grow h-11 w-12 !rounded-[22px] p-0 text-[17px] font-bold ${lastSet.reps_left === value ? "bg-white text-ember-ink" : "bg-key text-white"}`}
                      >
                        {value === 3 ? "3+" : value}
                      </button>
                    ))}
                  </span>
                </div>
                <p aria-live="polite" className="text-base leading-[22px]">{note}</p>
              </>
            ) : (
              <div className="flex items-center justify-between gap-3">
                <p className="min-w-0 text-base leading-[22px]">{note}</p>
                {editing ? (
                  <button type="button" onClick={deleteSet} aria-busy={busy === "delete"} className="h-11 flex-none !rounded-[22px] bg-key px-4 text-[15px] font-semibold">
                    {t("log.deleteSet")}
                  </button>
                ) : null}
              </div>
            )}
          </div>
        )}

        <div ref={tableBox} className="mt-1 max-h-[184px] overflow-y-auto rounded-[18px] bg-smoke pb-1.5">
          <table className="w-full border-separate border-spacing-0 text-lg">
            <thead className="sticky top-0 z-[1] bg-smoke">
              <tr className="text-left text-[15px] text-soft">
                <th scope="col" className="w-[22%] pb-0.5 pl-4 pt-2 font-medium">{t("log.colSet")}</th>
                <th scope="col" className="w-[39%] pb-0.5 pt-2 font-medium">{t("log.colLast")}</th>
                <th scope="col" className="w-[39%] pb-0.5 pt-2 font-medium">{t("log.colToday")}</th>
              </tr>
            </thead>
            <tbody>
              {Array.from({ length: rows }, (_, i) => {
                const before = last?.sets[i];
                const saved = sets[i];
                const prev = before ? setText(num(before.weight_kg), before.reps) : i === 0 && last && last.sets.length === 0 ? t("log.new") : "";
                return (
                  <tr key={saved?.id ?? `row-${i}`} className={i === editingIndex ? "bg-white/[.06]" : undefined}>
                    <th scope="row" className="h-11 pl-4 text-left font-medium">{i + 1}</th>
                    <td className="text-soft">{prev}</td>
                    <td>
                      {saved ? (
                        <button
                          type="button"
                          onClick={() => editSet(saved)}
                          aria-pressed={i === editingIndex}
                          aria-label={`${fill(t("log.editSet"), { n: i + 1 })}: ${setText(num(saved.weight_kg), saved.reps)}`}
                          className="flex h-11 w-full items-center justify-between gap-1 p-0 text-left font-bold"
                        >
                          <span className="whitespace-nowrap">{setText(num(saved.weight_kg), saved.reps)}</span>
                          <Pencil size={18} color="#A4A7AF" strokeWidth={2} aria-hidden className="mr-4 flex-none" />
                        </button>
                      ) : i === sets.length ? (
                        editing ? (
                          <button
                            type="button"
                            onClick={() => {
                              setEditingId(null);
                              setError("");
                            }}
                            aria-label={t("log.backToNew")}
                            className="h-11 w-full p-0 text-left font-bold text-ember-text"
                          >
                            {t("log.now")}
                          </button>
                        ) : (
                          <span className="font-bold text-ember-text">{t("log.now")}</span>
                        )
                      ) : null}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        {exercises && exercises.length === 0 ? <p className="mt-3 text-[15px] text-soft">{t("log.noExercises")}</p> : null}
      </div>

      {sheetOpen && exercises ? (
        <ExerciseSheet
          exercises={exercises}
          currentId={exerciseId}
          coach={coach}
          memberId={memberId}
          onPick={pick}
          onCreated={(created) => {
            setExercises((list) => [...(list ?? []), created]);
            pick(created);
          }}
          onUpdated={(changed) => {
            setExercises((list) => (list ?? []).map((e) => (e.id === changed.id ? changed : e)));
            onChanged(); // recent sets show the new name
          }}
          onDeleted={(gone) => {
            setExercises((list) => (list ?? []).filter((e) => e.id !== gone));
            if (gone === exerciseId) {
              // Only possible with no sets logged; start again on another exercise.
              ++ticket.current;
              setExerciseId("");
              setSets([]);
              setLast(null);
              setEditingId(null);
              setRestUntil(null);
              setTyping(null);
              setError("");
            }
            onChanged();
          }}
          onClose={() => setSheetOpen(false)}
        />
      ) : null}
    </section>
  );
}

function RoundButton({ label, disabled, onClick, children }: { label: string; disabled?: boolean; onClick: () => void; children: React.ReactNode }) {
  return (
    <button
      type="button"
      aria-label={label}
      disabled={disabled}
      onClick={onClick}
      className="touch-grow size-14 flex-none !rounded-full bg-key p-0 text-[19px] font-bold text-white disabled:opacity-40 min-[380px]:size-16"
    >
      {children}
    </button>
  );
}
