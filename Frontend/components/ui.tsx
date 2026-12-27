import { forwardRef } from "react";
import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";
import { said } from "@/lib/api-hindi";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

/** Anek's letters sit high in their line box; 3px on top puts a button's words in the middle. */
const buttonBase = "inline-flex min-h-11 items-center justify-center gap-2 rounded-full px-5 pt-[3px] text-[15px] font-bold leading-5 transition active:scale-[0.98] disabled:cursor-not-allowed disabled:opacity-45 disabled:active:scale-100 [&>svg]:-mt-[3px] [&>svg]:flex-none";
const buttonTones = {
  primary: "bg-brand text-brand-ink hover:bg-brand-hover",
  ghost: "bg-raised text-ink hover:bg-[#33333B]",
  danger: "bg-red-500/15 text-red-300 hover:bg-red-500/25",
};
export type ButtonTone = keyof typeof buttonTones;
export const buttonClass = (variant: ButtonTone = "primary", className?: string) => cn(buttonBase, buttonTones[variant], className);

export function Button({ className, variant = "primary", ...props }: React.ButtonHTMLAttributes<HTMLButtonElement> & { variant?: ButtonTone }) {
  return <button className={buttonClass(variant, className)} {...props} />;
}

const control = "focus-ring block h-12 w-full rounded-xl border border-border bg-raised px-3.5 pt-[3px] text-base font-medium text-ink placeholder:font-normal placeholder:text-muted transition hover:border-white/25 disabled:opacity-60";

export function Input({ className, ...props }: React.InputHTMLAttributes<HTMLInputElement>) {
  return <input className={cn(control, className)} {...props} />;
}

export function Select({ className, ...props }: React.SelectHTMLAttributes<HTMLSelectElement>) {
  return <select className={cn(control, "pr-8", className)} {...props} />;
}

export const Textarea = forwardRef<HTMLTextAreaElement, React.TextareaHTMLAttributes<HTMLTextAreaElement>>(function Textarea({ className, ...props }, ref) {
  return <textarea ref={ref} className={cn(control, "h-auto min-h-24 py-2.5", className)} {...props} />;
});

export function Field({ label, children, className, hint }: { label: string; children: React.ReactNode; className?: string; hint?: string }) {
  return (
    <label className={cn("block text-[15px] font-medium leading-5 text-soft", className)}>
      {label}
      <div className="mt-1.5">{children}</div>
      {hint ? <div className="mt-1.5 text-sm font-normal leading-[18px] text-muted">{hint}</div> : null}
    </label>
  );
}

export function Card({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return <div className={cn("rounded-[18px] bg-panel", className)} {...props} />;
}

export function PageHeader({ title, sub, action }: { title: string; sub?: string; action?: React.ReactNode }) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 className="text-[32px] font-extrabold leading-[1.05] tracking-[-0.8px] text-ink sm:text-[38px]">{title}</h1>
        {sub ? <p className="mt-1.5 text-base leading-[22px] text-soft">{sub}</p> : null}
      </div>
      {action}
    </div>
  );
}

export function ErrorBox({ message }: { message: string }) {
  if (!message) return null;
  return <div className="mb-4 rounded-2xl bg-red-500/15 px-4 py-3 text-[15px] font-medium leading-5 text-red-200" role="alert">{message}</div>;
}

export function Notice({ message }: { message: string }) {
  if (!message) return null;
  return <div className="mb-4 rounded-2xl bg-good/15 px-4 py-3 text-[15px] font-medium leading-5 text-[#8FE8B6]" role="status">{message}</div>;
}

const badgeTones = {
  good: "bg-good/15 text-[#6FE0A0]",
  warn: "bg-record/15 text-record",
  bad: "bg-red-500/15 text-red-300",
  neutral: "bg-white/[0.08] text-soft"
};

export function Badge({ tone = "neutral", children }: { tone?: keyof typeof badgeTones; children: React.ReactNode }) {
  return <span className={cn("inline-flex items-center whitespace-nowrap rounded-full px-2.5 pb-0.5 pt-1 text-sm font-semibold leading-[18px]", badgeTones[tone])}>{children}</span>;
}

/** A row of choices where one is always on: filters, tabs, a payment method. */
export function Chips<T extends string>({ label, value, options, onChange, className }: { label: string; value: T; options: { value: T; label: React.ReactNode }[]; onChange: (value: T) => void; className?: string }) {
  return (
    <div role="group" aria-label={label} className={cn("flex gap-2 overflow-x-auto pb-1 [scrollbar-width:none]", className)}>
      {options.map((o) => (
        <button key={o.value} type="button" aria-pressed={o.value === value} onClick={() => onChange(o.value)}
          className={cn("h-11 flex-none whitespace-nowrap rounded-full px-[18px] pt-[3px] text-[15px] font-semibold transition", o.value === value ? "bg-white text-canvas" : "bg-raised text-ink hover:bg-[#33333B]")}>
          {o.label}
        </button>
      ))}
    </div>
  );
}

export function SectionTitle({ children, side, className }: { children: React.ReactNode; side?: React.ReactNode; className?: string }) {
  return (
    <div className={cn("flex min-h-9 items-center justify-between gap-3", className)}>
      <h2 className="text-xl font-extrabold leading-[26px] tracking-[-0.4px]">{children}</h2>
      {side}
    </div>
  );
}

export function Table({ head, children, minWidth = 640 }: { head: string[]; children: React.ReactNode; minWidth?: number }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left text-[15px] leading-5" style={{ minWidth }}>
        <thead className="text-sm text-muted">
          <tr>{head.map((h) => <th key={h} className="p-3 pt-4 font-medium">{h}</th>)}</tr>
        </thead>
        <tbody className="[&_tr:hover]:bg-white/[0.02]">{children}</tbody>
      </table>
    </div>
  );
}

/** Shown in place of an empty list, so a new gym knows what to do first. */
export function EmptyState({ icon: Icon, title, text, action }: { icon: React.ComponentType<{ size?: number | string; className?: string }>; title: string; text: string; action?: React.ReactNode }) {
  return (
    <div className="flex flex-col items-center px-6 py-10 text-center">
      <div className="flex h-12 w-12 items-center justify-center rounded-full bg-raised text-soft"><Icon size={22} /></div>
      <div className="mt-3 text-lg font-bold text-ink">{title}</div>
      <p className="mt-1 max-w-sm text-[15px] leading-5 text-soft">{text}</p>
      {action ? <div className="mt-4">{action}</div> : null}
    </div>
  );
}

/** The API's own words for what went wrong, in the app's language. */
export const errorText = (e: unknown) => said(e instanceof Error ? e.message : "Something went wrong", document.documentElement.lang);
