"use client";

import { useEffect, useId, useMemo, useRef, useState } from "react";
import { post } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import type { Exercise } from "@/lib/types";
import { EQUIPMENT, MUSCLES } from "@/lib/strength";
import { errorText } from "@/components/ui";
import { useEquipmentName, useMuscleName } from "@/components/strength/common";

type Props = {
  exercises: Exercise[];
  currentId: string;
  /** Owner or trainer: "add" makes an exercise for the gym's list, not a private one. */
  coach: boolean;
  onPick: (exercise: Exercise) => void;
  onCreated: (exercise: Exercise) => void;
  onClose: () => void;
};

const FOCUSABLE = 'button:not([disabled]), input:not([disabled]), [href], [tabindex]:not([tabindex="-1"])';

/**
 * "Change": pick an exercise, or add one. A member's (or front desk's) new exercise is
 * private; the server decides that from who is signed in. Focus stays inside the sheet
 * while it is open and goes back to where it was when it closes.
 */
export function ExerciseSheet({ exercises, currentId, coach, onPick, onCreated, onClose }: Props) {
  const { t } = useI18n();
  const muscleName = useMuscleName();
  const equipmentName = useEquipmentName();
  const titleId = useId();
  const [mode, setMode] = useState<"list" | "add">("list");
  const [query, setQuery] = useState("");
  const [name, setName] = useState("");
  const [muscle, setMuscle] = useState("chest");
  const [equipment, setEquipment] = useState("barbell");
  const [busy, setBusy] = useState(false);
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

  async function add(event: React.FormEvent) {
    event.preventDefault();
    if (busy || name.trim().length < 2) return;
    setBusy(true);
    setError("");
    try {
      onCreated(await post<Exercise>("/strength/exercises", { name: name.trim(), primary_muscle: muscle, equipment }));
    } catch (e) {
      setError(errorText(e));
      setBusy(false);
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
            {mode === "list" ? t("log.choose") : coach ? t("log.gymTitle") : t("log.ownTitle")}
          </h2>
          <button type="button" onClick={onClose} className="h-11 flex-none !rounded-[22px] bg-[#2C2C33] px-4 text-base font-semibold">
            {t("log.close")}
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
                <li key={ex.id}>
                  <button
                    type="button"
                    onClick={() => onPick(ex)}
                    aria-current={ex.id === currentId ? "true" : undefined}
                    className="flex min-h-16 w-full items-center justify-between gap-3 border-b border-[#2F3038] py-2 text-left"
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
                </li>
              ))}
              {list.length === 0 ? <li className="py-4 text-[15px] leading-5 text-soft">{t("log.noMatch")}</li> : null}
            </ul>
            <button
              type="button"
              onClick={() => {
                setName(query.trim());
                setError("");
                setMode("add");
              }}
              className="min-h-[58px] flex-none !rounded-[29px] bg-white px-4 text-lg font-extrabold text-ember-ink"
            >
              {coach ? t("log.addGym") : t("log.addOwn")}
            </button>
          </>
        ) : (
          <form onSubmit={add} className="flex min-h-0 flex-1 flex-col gap-3">
            <div className="flex min-h-0 flex-1 flex-col gap-3 overflow-y-auto">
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
              <p className="mt-auto text-sm leading-[19px] text-soft">{coach ? t("log.gymNote") : t("log.ownNote")}</p>
            </div>
            {error ? <p role="alert" className="text-[15px] leading-5 text-red-300">{error}</p> : null}
            <button
              type="submit"
              aria-busy={busy}
              disabled={name.trim().length < 2}
              className="min-h-[60px] flex-none !rounded-[30px] bg-ember px-4 text-xl font-extrabold text-ember-ink disabled:opacity-60"
            >
              {busy ? t("log.saving") : t("log.addStart")}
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
