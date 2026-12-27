"use client";

import { useState } from "react";
import { Eye, EyeOff } from "lucide-react";
import { Input, cn } from "@/components/ui";
import { useTr } from "@/lib/hindi";

/** Password box with a show / hide button (people type on small phone keyboards). */
export function PasswordInput({ className, ...props }: Omit<React.InputHTMLAttributes<HTMLInputElement>, "type">) {
  const tr = useTr();
  const [show, setShow] = useState(false);
  return (
    <div className="relative">
      <Input {...props} type={show ? "text" : "password"} className={cn("pr-11", className)} />
      <button
        type="button"
        onClick={() => setShow((s) => !s)}
        className="absolute inset-y-0 right-0 flex w-11 items-center justify-center rounded-r-lg text-muted transition hover:text-ink"
        aria-label={show ? tr("Hide password") : tr("Show password")}
        aria-pressed={show}
      >
        {show ? <EyeOff size={17} /> : <Eye size={17} />}
      </button>
    </div>
  );
}

/** 0 to 4: length and character variety. A hint for people, not a rule (the API asks for 8+). */
export function passwordScore(pw: string): number {
  if (pw.length < 8) return pw.length ? 1 : 0;
  let score = 2;
  if (pw.length >= 12) score++;
  const kinds = [/[a-z]/, /[A-Z]/, /\d/, /[^A-Za-z0-9]/].filter((r) => r.test(pw)).length;
  if (kinds >= 3) score++;
  return Math.min(score, 4);
}

const LABELS = ["", "Too short", "Okay", "Good", "Strong"];
const COLORS = ["bg-white/10", "bg-red-400", "bg-amber-300", "bg-good/60", "bg-good"];

export function PasswordMeter({ password }: { password: string }) {
  const tr = useTr();
  const score = passwordScore(password);
  return (
    <div className="mt-2" aria-live="polite">
      <div className="flex gap-1" aria-hidden>
        {[1, 2, 3, 4].map((i) => <div key={i} className={cn("h-1 flex-1 rounded-full transition", i <= score ? COLORS[score] : "bg-white/10")} />)}
      </div>
      {password ? <div className="mt-1 text-xs text-muted">{[LABELS[score], score < 2 ? "use 8 or more characters" : score < 4 ? "longer, with numbers and symbols, is stronger" : ""].filter(Boolean).map((part) => tr(part)).join(", ")}</div> : null}
    </div>
  );
}
