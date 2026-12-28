import { cn } from "@/components/ui";

/** GymFlow mark: a pulse line on a dark red tile. Same shape as public/icon.svg. */
export function LogoMark({ size = 36, className }: { size?: number; className?: string }) {
  return (
    <svg width={size} height={size} viewBox="0 0 64 64" className={cn("shrink-0", className)} aria-hidden>
      <rect width="64" height="64" rx="16" fill="#B00000" />
      <path d="M12 34h9l5-13 10 24 5-11h11" fill="none" stroke="#fff" strokeWidth="5.5" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

export function Logo({ size = 36, className, sub }: { size?: number; className?: string; sub?: string }) {
  return (
    <span className={cn("flex items-center gap-2.5", className)}>
      <LogoMark size={size} />
      <span className="min-w-0 leading-tight">
        <span className="block text-lg font-extrabold tracking-tight text-ink">GymFlow</span>
        {sub ? <span className="block truncate text-xs font-medium text-muted">{sub}</span> : null}
      </span>
    </span>
  );
}
