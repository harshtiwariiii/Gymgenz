import Link from "next/link";
import { Bell, Check, Dumbbell, QrCode, Wallet } from "lucide-react";
import { Logo } from "@/components/logo";

const POINTS = [
  { icon: Wallet, text: "Renewals, UPI and dues in one ledger" },
  { icon: Bell, text: "WhatsApp reminders written for you, in Hindi or English" },
  { icon: QrCode, text: "QR check-in at the desk in one scan" },
  { icon: Dumbbell, text: "Calorie and strength trackers for every member" },
];

/**
 * Frame for sign-in, sign-up, forgot-password and reset-password: the form on the
 * right, and on large screens a dark brand panel on the left.
 */
export function AuthCard({ title, sub, children, wide = false }: { title: string; sub: string; children: React.ReactNode; wide?: boolean }) {
  return (
    <main className="grid min-h-screen bg-canvas lg:grid-cols-[1fr_1.05fr]">
      <aside className="relative hidden overflow-hidden border-r border-white/[0.06] bg-glow lg:flex lg:flex-col lg:justify-between lg:p-12" aria-label="About GymFlow">
        <div className="bg-grid pointer-events-none absolute inset-0" aria-hidden />
        <Link href="/" aria-label="GymFlow home" className="relative w-fit"><Logo size={38} /></Link>
        <div className="relative max-w-md">
          <h2 className="text-4xl font-extrabold leading-tight tracking-tight text-ink">
            Your gym&apos;s register, <span className="text-gradient">on your phone.</span>
          </h2>
          <p className="mt-3 text-lg text-zinc-400" lang="hi">रजिस्टर, रिन्यूअल और बकाया, सब एक जगह।</p>
          <ul className="mt-8 space-y-4">
            {POINTS.map((p) => (
              <li key={p.text} className="flex items-center gap-3 text-zinc-300">
                <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-ember/10 text-ember-text ring-1 ring-ember/20"><p.icon size={18} aria-hidden /></span>
                {p.text}
              </li>
            ))}
          </ul>
        </div>
        <div className="relative flex items-center gap-2 text-sm text-zinc-400">
          <Check size={16} className="text-ember-text" aria-hidden />Each gym sees only its own data. Daily backups.
        </div>
      </aside>
      <div className="relative flex items-center justify-center px-4 py-10 sm:px-8">
        <div className="pointer-events-none absolute inset-0 bg-glow opacity-60 lg:hidden" aria-hidden />
        <div className={`relative w-full animate-fade-up ${wide ? "max-w-xl" : "max-w-md"}`}>
          <Link href="/" aria-label="GymFlow home" className="mb-8 block w-fit lg:hidden"><Logo size={36} /></Link>
          <h1 className="text-3xl font-bold tracking-tight text-ink">{title}</h1>
          <p className="mt-1.5 text-muted">{sub}</p>
          <div className="mt-8">{children}</div>
        </div>
      </div>
    </main>
  );
}
