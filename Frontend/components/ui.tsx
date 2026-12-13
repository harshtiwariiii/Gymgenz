import { forwardRef } from "react";
import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function Button({ className, variant = "primary", ...props }: React.ButtonHTMLAttributes<HTMLButtonElement> & { variant?: "primary" | "ghost" | "danger" }) {
  return (
    <button
      className={cn(
        "inline-flex h-10 items-center justify-center gap-2 rounded-lg px-4 text-sm font-semibold transition active:scale-[0.98] disabled:cursor-not-allowed disabled:opacity-50 disabled:active:scale-100",
        variant === "primary" && "bg-brand text-brand-ink shadow-[0_0_0_1px_rgba(196,240,77,0.4)] hover:bg-brand-hover",
        variant === "ghost" && "border border-border bg-raised text-ink hover:border-white/20 hover:bg-white/[0.07]",
        variant === "danger" && "border border-red-500/30 bg-red-500/10 text-red-300 hover:bg-red-500/20",
        className
      )}
      {...props}
    />
  );
}

const control = "focus-ring block h-10 w-full rounded-lg border border-border bg-raised px-3 text-sm font-normal text-ink placeholder:text-zinc-400 transition hover:border-white/20 disabled:opacity-60";

export function Input({ className, ...props }: React.InputHTMLAttributes<HTMLInputElement>) {
  return <input className={cn(control, className)} {...props} />;
}

export function Select({ className, ...props }: React.SelectHTMLAttributes<HTMLSelectElement>) {
  return <select className={cn(control, "pr-8", className)} {...props} />;
}

export const Textarea = forwardRef<HTMLTextAreaElement, React.TextareaHTMLAttributes<HTMLTextAreaElement>>(function Textarea({ className, ...props }, ref) {
  return <textarea ref={ref} className={cn(control, "h-auto min-h-24 py-2", className)} {...props} />;
});

export function Field({ label, children, className, hint }: { label: string; children: React.ReactNode; className?: string; hint?: string }) {
  return (
    <label className={cn("block text-sm font-medium text-zinc-300", className)}>
      {label}
      <div className="mt-1.5">{children}</div>
      {hint ? <div className="mt-1 text-xs font-normal text-muted">{hint}</div> : null}
    </label>
  );
}

export function Card({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return <div className={cn("rounded-xl border border-border bg-panel shadow-soft", className)} {...props} />;
}

export function PageHeader({ title, sub, action }: { title: string; sub?: string; action?: React.ReactNode }) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-ink sm:text-3xl">{title}</h1>
        {sub ? <p className="mt-1 text-sm text-muted">{sub}</p> : null}
      </div>
      {action}
    </div>
  );
}

export function ErrorBox({ message }: { message: string }) {
  if (!message) return null;
  return <div className="mb-4 rounded-lg border border-red-500/30 bg-red-500/10 px-4 py-3 text-sm font-medium text-red-300" role="alert">{message}</div>;
}

export function Notice({ message }: { message: string }) {
  if (!message) return null;
  return <div className="mb-4 rounded-lg border border-brand/30 bg-brand/10 px-4 py-3 text-sm font-medium text-brand" role="status">{message}</div>;
}

const badgeTones = {
  good: "bg-brand/15 text-brand ring-1 ring-inset ring-brand/25",
  warn: "bg-amber-400/10 text-amber-300 ring-1 ring-inset ring-amber-400/25",
  bad: "bg-red-500/10 text-red-300 ring-1 ring-inset ring-red-500/25",
  neutral: "bg-white/5 text-zinc-300 ring-1 ring-inset ring-white/10"
};

export function Badge({ tone = "neutral", children }: { tone?: keyof typeof badgeTones; children: React.ReactNode }) {
  return <span className={cn("inline-flex items-center rounded-full px-2 py-0.5 text-xs font-semibold", badgeTones[tone])}>{children}</span>;
}

export function Table({ head, children, minWidth = 640 }: { head: string[]; children: React.ReactNode; minWidth?: number }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left text-sm" style={{ minWidth }}>
        <thead className="bg-white/[0.03] text-xs uppercase tracking-wide text-muted">
          <tr>{head.map((h) => <th key={h} className="p-3 font-semibold">{h}</th>)}</tr>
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
      <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-brand/10 text-brand ring-1 ring-brand/20"><Icon size={22} /></div>
      <div className="mt-3 font-semibold text-ink">{title}</div>
      <p className="mt-1 max-w-sm text-sm text-muted">{text}</p>
      {action ? <div className="mt-4">{action}</div> : null}
    </div>
  );
}

export const errorText = (e: unknown) => (e instanceof Error ? e.message : "Something went wrong");
