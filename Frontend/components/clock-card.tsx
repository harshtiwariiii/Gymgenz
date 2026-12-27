"use client";

import { useCallback, useEffect, useState } from "react";
import { api, post } from "@/lib/api";
import { clock } from "@/lib/home";
import { useI18n, useWords } from "@/lib/i18n";
import { useSession } from "@/lib/session";
import type { MyShifts } from "@/lib/types";
import { Button, Card, ErrorBox, errorText } from "@/components/ui";

const words = {
  en: { on: "You are on duty", since: "Since {time}", off: "You are not clocked in", hint: "Clock in when you start, clock out when you leave.", in: "Clock in", out: "Clock out", today: "Today so far: {time}", hm: "{h} h {m} min", m: "{m} min" },
  hi: { on: "आप ड्यूटी पर हैं", since: "{time} से", off: "आपने अभी हाज़िरी नहीं लगाई", hint: "आते समय हाज़िरी लगाएँ, जाते समय छुट्टी दबाएँ।", in: "हाज़िरी लगाएँ", out: "छुट्टी", today: "आज अब तक: {time}", hm: "{h} घंटे {m} मिनट", m: "{m} मिनट" },
};

export function useHours() {
  const w = useWords(words);
  return useCallback((minutes: number) => (minutes >= 60 ? w("hm", { h: Math.floor(minutes / 60), m: minutes % 60 }) : w("m", { m: minutes })), [w]);
}

/** Clock in and out, for receptionists and trainers. */
export function ClockCard({ onChange }: { onChange?: () => void }) {
  const { lang } = useI18n();
  const w = useWords(words);
  const hours = useHours();
  const { user } = useSession();
  const [mine, setMine] = useState<MyShifts | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const load = useCallback(() => api<MyShifts>("/staff-attendance/me").then(setMine).catch((e) => setError(errorText(e))), []);
  useEffect(() => { load(); }, [load]);

  async function tap(action: "clock-in" | "clock-out") {
    setBusy(true);
    setError("");
    try {
      await post(`/staff-attendance/${action}`, {});
      await load();
      onChange?.();
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(false);
    }
  }

  const open = mine?.open_shift;
  return (
    <Card className="p-4">
      <ErrorBox message={error} />
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="min-w-0 flex-1 basis-52">
          <div className="flex items-center gap-2.5 text-xl font-extrabold leading-[26px]">
            {open ? <span className="size-2.5 flex-none rounded-full bg-good" aria-hidden /> : null}
            {mine ? (open ? w("on") : w("off")) : <span className="h-6 w-48 animate-pulse rounded-lg bg-raised motion-reduce:animate-none" />}
          </div>
          <p className="mt-0.5 text-[15px] leading-5 text-soft">
            {open ? w("since", { time: clock(open.started_at, lang, user?.gym?.timezone) }) : w("hint")}
            {mine && mine.minutes_today > 0 ? ` · ${w("today", { time: hours(mine.minutes_today) })}` : ""}
          </p>
        </div>
        <Button className="h-[52px] px-7 text-lg max-sm:w-full" variant={open ? "ghost" : "primary"} disabled={!mine || busy} onClick={() => tap(open ? "clock-out" : "clock-in")}>{open ? w("out") : w("in")}</Button>
      </div>
    </Card>
  );
}
