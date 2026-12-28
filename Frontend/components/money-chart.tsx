"use client";

import { useState } from "react";
import { calendarDay } from "@/lib/home";
import { useI18n } from "@/lib/i18n";
import type { MoneyReport } from "@/lib/types";
import { inr, num } from "@/lib/types";
import { METHODS, type Method, useMoneyWords } from "@/components/money";
import { cn } from "@/components/ui";

/** One colour for each way of paying, always the same one. Checked with the data-viz
 * validator on the card colour #18181C: neighbours stay apart for colour-blind eyes. */
const COLOR: Record<Method, string> = { cash: "#3987e5", upi: "#d95926", card: "#1a9c74", bank: "#c98500" };
const HEIGHT = 220;

/** Money received each month, stacked by how it was paid. The table under it has the same numbers. */
export function MoneyChart({ months, label }: { months: MoneyReport["months"]; label: string }) {
  const { lang } = useI18n();
  const w = useMoneyWords();
  const [on, setOn] = useState(months.length - 1);
  const name = (month: string, style: "short" | "long") => calendarDay(`${month}-01`).toLocaleDateString(lang === "hi" ? "hi-IN" : "en-IN", style === "long" ? { month: "long", year: "numeric" } : { month: "short" });
  const top = Math.max(...months.map((m) => num(m.total)), 1);
  // A month that gave back more than it took hangs below the line, in red.
  const low = Math.max(...months.map((m) => -num(m.total)), 0);
  const up = (HEIGHT * top) / (top + low);
  const used = METHODS.filter((k) => months.some((m) => num(m.by_method[k]) !== 0));
  const now = months[Math.min(on, months.length - 1)];

  return (
    <figure aria-label={label}>
      <div className="flex flex-wrap items-end justify-between gap-x-6 gap-y-2" aria-live="polite">
        <div>
          <div className="text-[15px] leading-5 text-soft">{name(now.month, "long")}</div>
          <div className="text-[34px] font-extrabold leading-10 tracking-[-0.8px] tabular-nums">{inr(now.total)}</div>
        </div>
        <ul className="flex flex-wrap gap-x-4 gap-y-1 text-[15px] leading-5">
          {used.map((k) => (
            <li key={k} className="flex items-center gap-2"><span className="size-3 flex-none rounded-[3px]" style={{ background: COLOR[k] }} aria-hidden /><span className="text-soft">{w(k)}</span><span className="font-semibold tabular-nums">{inr(now.by_method[k])}</span></li>
          ))}
        </ul>
      </div>
      <div className="mt-4 flex gap-1 sm:gap-2" onMouseLeave={() => setOn(months.length - 1)}>
        {months.map((m, i) => (
          <button key={m.month} type="button" onMouseEnter={() => setOn(i)} onFocus={() => setOn(i)} onClick={() => setOn(i)} aria-label={`${name(m.month, "long")}: ${inr(m.total)}`} className="group min-w-0 flex-1 rounded-lg text-center">
            <span className="flex items-end justify-center border-b border-[#3B3B44]" style={{ height: up }}>
              <span className={cn("flex w-full max-w-9 flex-col-reverse gap-0.5 overflow-hidden rounded-t transition-opacity", i === on ? "" : "opacity-55 group-hover:opacity-100")} style={{ height: `${(Math.max(0, num(m.total)) / top) * 100}%` }}>
                {METHODS.map((k) => (num(m.by_method[k]) > 0 ? <span key={k} className="block min-h-0.5" style={{ background: COLOR[k], flex: `${num(m.by_method[k])} 1 0` }} /> : null))}
              </span>
            </span>
            {low ? (
              <span className="flex justify-center" style={{ height: HEIGHT - up }}>
                {num(m.total) < 0 ? <span className={cn("block min-h-0.5 w-full max-w-9 rounded-b bg-red-500 transition-opacity", i === on ? "" : "opacity-55 group-hover:opacity-100")} style={{ height: `${(-num(m.total) / low) * 100}%` }} /> : null}
              </span>
            ) : null}
            <span className={cn("block truncate pt-2 text-sm leading-[18px]", i === on ? "font-semibold text-white" : "text-muted")}>{name(m.month, "short")}</span>
          </button>
        ))}
      </div>
    </figure>
  );
}
