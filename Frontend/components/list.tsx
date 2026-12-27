import { cn } from "@/components/ui";

/** Rows of people or payments. On a phone the buttons drop under the text instead of squeezing it. */
export function List({ children, className }: { children: React.ReactNode; className?: string }) {
  return <ul className={cn("divide-y divide-border", className)}>{children}</ul>;
}

export function ListRow({ lead, title, sub, side, actions, children }: {
  lead?: React.ReactNode;
  title: React.ReactNode;
  sub?: React.ReactNode;
  side?: React.ReactNode;
  actions?: React.ReactNode;
  children?: React.ReactNode;
}) {
  return (
    <li className="py-3">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-3">
        {lead}
        <div className="min-w-0 flex-1 basis-40">
          <div className="break-words text-[17px] font-semibold leading-[22px]">{title}</div>
          {sub ? <div className="break-words text-[15px] leading-5 text-soft">{sub}</div> : null}
        </div>
        {side ? <div className="text-right text-[15px] leading-5">{side}</div> : null}
        {actions ? <div className="flex flex-wrap gap-2 max-sm:w-full">{actions}</div> : null}
      </div>
      {children}
    </li>
  );
}

export const Loading = ({ rows = 3 }: { rows?: number }) => (
  <div className="space-y-3 py-3" aria-hidden>
    {Array.from({ length: rows }, (_, i) => <div key={i} className="h-11 animate-pulse rounded-xl bg-raised motion-reduce:animate-none" />)}
  </div>
);
