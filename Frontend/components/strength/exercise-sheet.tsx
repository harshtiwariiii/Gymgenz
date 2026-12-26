"use client";

import { useEffect, useId, useMemo, useRef, useState } from "react";
import { Pencil } from "lucide-react";
import { del, patch, post } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import type { Exercise } from "@/lib/types";
import { EQUIPMENT, MUSCLES } from "@/lib/strength";
import { errorText } from "@/components/ui";
import { memberQuery } from "@/components/member-picker";
import { useEquipmentName, useMuscleName } from "@/components/strength/common";

type Props = {
  exercises: Exercise[];
  currentId: string;
  /** Owner or trainer: "add" makes an exercise for the gym's list, not a private one. */
  coach: boolean;
  /** The member opened by a coach; sent as member_id when changing that member's own exercise. */
  memberId: string;
  onPick: (exercise: Exercise) => void;
  onCreated: (exercise: Exercise) => void;
  onUpdated: (exercise: Exercise) => void;
  onDeleted: (exerciseId: string) => void;
  onClose: () => void;
};

const FOCUSABLE = 'button:not([disabled]), input:not([disabled]), [href], [tabindex]:not([tabindex="-1"])';

/**
 * "Change": pick an exercise, or add one. A member's (or front desk's) new exercise is
 * private; the server decides that from who is signed in. Own exercises can be changed or
 * deleted here: by their member, or by a coach for the member they opened. Focus stays
 * inside the sheet while it is open and goes back to where it was when it closes.
 */
export function ExerciseSheet({ exercises, currentId, coach, memberId, onPick, onCreated, onUpdated, onDeleted, onClose }: Props) {
  const { t } = useI18n();
  const muscleName = useMuscleName();
  const equipmentName = useEquipmentName();
  const titleId = useId();
  const [mode, setMode] = useState<"list" | "add" | "edit">("list");
  const [editing, setEditing] = useState<Exercise | null>(null);
  const [query, setQuery] = useState("");
  const [name, setName] = useState("");
  const [muscle, setMuscle] = useState("chest");
  const [equipment, setEquipment] = useState("barbell");
  const [busy, setBusy] = useState<"" | "add" | "save" | "delete">("");
  const [error, setError] = useState("");
  const dialog = useRef<HTMLElement>(null);
  const close = useRef(onClose);

  useEffect(() => {
    close.current = onClose;
  }, [onClose]);

  useEffect(() => {
    const opener = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    const overflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        event.preventDefault();
        close.current();
        return;
      }
      const box = dialog.current;
      if (event.key !== "Tab" || !box) return;
      const items = Array.from(box.querySelectorAll<HTMLElement>(FOCUSABLE));
      if (items.length === 0) return;
      const first = items[0];
      const last = items[items.length - 1];
      const inside = box.contains(document.activeElement);
      if (event.shiftKey && (document.activeElement === first || !inside)) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && (document.activeElement === last || !inside)) {
        event.preventDefault();
        first.focus();
      }
    };
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("keydown", onKey);
      document.body.style.overflow = overflow;
      opener?.focus();
    };
  }, []);

  useEffect(() => {
    dialog.current?.querySelector<HTMLElement>("input")?.focus();
  }, [mode]);

  const list = useMemo(() => {
    const q = query.trim().toLowerCase();
    const ordered = [...exercises.filter((e) => e.member_id), ...exercises.filter((e) => !e.member_id)];
    return q ? ordered.filter((e) => e.name.toLowerCase().includes(q) || (e.name_hi ?? "").toLowerCase().includes(q)) : ordered;
  }, [exercises, query]);

  function openForm(next: "add" | "edit", ex: Exercise | null) {
    setEditing(ex);
    setName(ex ? ex.name : query.trim());
    setMuscle(ex ? ex.primary_muscle : "chest");
    setEquipment(ex ? ex.equipment : "barbell");
    setError("");
    setMode(next);
  }

  function backToList() {
    setEditing(null);
    setError("");
    setMode("list");
  }

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (busy || name.trim().length < 2) return;
    const body = { name: name.trim(), primary_muscle: muscle, equipment };
    setBusy(editing ? "save" : "add");
    setError("");
    try {
      if (editing) {
        onUpdated(await patch<Exercise>(`/strength/exercises/${editing.id}${memberQuery(memberId)}`, body));
        setBusy("");
        backToList();
      } else {
        onCreated(await post<Exercise>("/strength/exercises", body));
      }
    } catch (e) {
      setError(errorText(e)); // numbers and name stay as typed, to fix and try again
      setBusy("");
    }
  }

  async function remove() {
    if (busy || !editing) return;
    setBusy("delete");
    setError("");
    try {
      await del(`/strength/exercises/${editing.id}${memberQuery(memberId)}`);
      onDeleted(editing.id);
      setBusy("");
      backToList();
    } catch (e) {
      setError(errorText(e)); // for example: logged sets use it, so it stays
      setBusy("");
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 bg-black/60"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <section
        ref={dialog}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        className="absolute inset-x-0 bottom-0 mx-auto flex h-[min(672px,88dvh)] w-full max-w-[480px] animate-sheet-up flex-col gap-3 rounded-t-[28px] bg-smoke px-[22px] pb-[max(20px,env(safe-area-inset-bottom))] pt-5 motion-reduce:animate-none"
      >
        <div className="flex items-center justify-between gap-3">
          <h2 id={titleId} className="m-0 min-w-0 text-[26px] font-extrabold leading-[34px] tracking-[-0.6px]" style={{ fontStretch: "112%" }}>
            {mode === "list" ? t("log.choose") : mode === "edit" ? (coach ? t("log.editTheirsTitle") : t("log.editOwnTitle")) : coach ? t("log.gymTitle") : t("log.ownTitle")}
          </h2>
          <button type="button" onClick={mode === "edit" ? backToList : onClose} className="h-11 flex-none !rounded-[22px] bg-[#2C2C33] px-4 text-base font-semibold">
            {mode === "edit" ? t("log.back") : t("log.close")}
          </button>
        </div>

        {mode === "list" ? (
          <>
            <input
              type="search"
              aria-label={t("log.searchExercises")}
              placeholder={t("search")}
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              className="h-[54px] w-full flex-none rounded-[27px] border-0 bg-[#2C2C33] px-5 text-lg text-white placeholder:text-soft"
            />
            <ul className="min-h-0 flex-1 overflow-y-auto">
              {list.map((ex) => (
                <li key={ex.id} className="flex items-center gap-1 border-b border-[#2F3038]">
                  <button
                    type="button"
                    onClick={() => onPick(ex)}
                    aria-current={ex.id === currentId ? "true" : undefined}
                    className="flex min-h-16 min-w-0 flex-1 items-center justify-between gap-3 py-2 text-left"
                  >
                    <span className="min-w-0">
                      <span className="block text-[19px] font-bold leading-6">{ex.name}</span>
                      <span className="block text-sm font-medium leading-[18px] text-soft">
                        {muscleName(ex.primary_muscle)}, {equipmentName(ex.equipment).toLowerCase()}
                      </span>
                    </span>
                    {ex.member_id ? (
                      <span className="flex-none rounded-full bg-key px-2.5 pb-0.5 pt-1 text-sm font-bold text-white">{coach ? t("log.theirs") : t("log.yours")}</span>
                    ) : null}
                  </button>
                  {ex.member_id ? (
                    <button
                      type="button"
                      onClick={() => openForm("edit", ex)}
                      aria-label={t("log.editExercise").replace("{name}", () => ex.name)}
                      className="grid size-11 flex-none place-items-center !rounded-[22px] text-soft hover:bg-key hover:text-white"
                    >
                      <Pencil aria-hidden className="size-5" />
                    </button>
                  ) : null}
                </li>
              ))}
              {list.length === 0 ? <li className="py-4 text-[15px] leading-5 text-soft">{t("log.noMatch")}</li> : null}
            </ul>
            <button
              type="button"
              onClick={() => openForm("add", null)}
              className="min-h-[58px] flex-none !rounded-[29px] bg-white px-4 text-lg font-extrabold text-ember-ink"
            >
              {coach ? t("log.addGym") : t("log.addOwn")}
            </button>
          </>
        ) : (
          <form onSubmit={submit} className="flex min-h-0 flex-1 flex-col gap-3">
            {/* 5 px each side: room for the 3 px focus ring and its 2 px gap, which the scroll box would cut off. */}
            <div className="-mx-[5px] flex min-h-0 flex-1 flex-col gap-3 overflow-y-auto px-[5px]">
              <label className="flex flex-col gap-[5px] text-[15px] leading-5 text-soft">
                {t("log.name")}
                <input
                  value={name}
                  onChange={(event) => setName(event.target.value)}
                  required
                  minLength={2}
                  maxLength={120}
                  autoComplete="off"
                  className="h-[54px] w-full rounded-2xl border-0 bg-[#2C2C33] px-4 text-lg font-semibold text-white"
                />
              </label>
              <Chips label={t("log.mainMuscle")} options={MUSCLES} value={muscle} onChange={setMuscle} nameOf={muscleName} />
              <Chips label={t("log.equipment")} options={EQUIPMENT} value={equipment} onChange={setEquipment} nameOf={equipmentName} />
              <p className="mt-auto text-sm leading-[19px] text-soft">{mode === "edit" ? t("log.editNote") : coach ? t("log.gymNote") : t("log.ownNote")}</p>
            </div>
            {mode === "edit" || error ? (
              <div className="flex flex-none items-center justify-between gap-3">
                {error ? <p role="alert" className="min-w-0 text-[15px] leading-5 text-red-300">{error}</p> : <span />}
                {mode === "edit" ? (
                  <button
                    type="button"
                    onClick={remove}
                    aria-busy={busy === "delete"}
                    className="h-11 flex-none !rounded-[22px] bg-key px-4 text-[15px] font-semibold"
                  >
                    {t("log.deleteExercise")}
                  </button>
                ) : null}
              </div>
            ) : null}
            <button
              type="submit"
              aria-busy={busy === "add" || busy === "save"}
              disabled={name.trim().length < 2}
              className="min-h-[60px] flex-none !rounded-[30px] bg-ember px-4 text-xl font-extrabold text-ember-ink disabled:opacity-60"
            >
              {busy === "add" || busy === "save" ? t("log.saving") : mode === "edit" ? t("log.saveExercise") : t("log.addStart")}
            </button>
          </form>
        )}
      </section>
    </div>
  );
}

function Chips({ label, options, value, onChange, nameOf }: { label: string; options: string[]; value: string; onChange: (v: string) => void; nameOf: (v: string) => string }) {
  const id = useId();
  return (
    <div role="group" aria-labelledby={id}>
      <span id={id} className="text-[15px] leading-5 text-soft">{label}</span>
      <div className="mt-[5px] flex flex-wrap gap-2">
        {options.map((option) => (
          <button
            key={option}
            type="button"
            aria-pressed={value === option}
            onClick={() => onChange(option)}
            className={`h-11 !rounded-[22px] px-4 text-base font-semibold ${value === option ? "bg-white text-ember-ink" : "bg-[#2C2C33] text-white"}`}
          >
            {nameOf(option)}
          </button>
        ))}
      </div>
    </div>
  );
}
