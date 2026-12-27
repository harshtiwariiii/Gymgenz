"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { AlertTriangle, ArrowRight, CalendarClock, Check, ClipboardList, CreditCard, IndianRupee, PartyPopper, QrCode, Settings, UserCheck, UserPlus, Users, Wallet } from "lucide-react";
import { api } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { useSession } from "@/lib/session";
import type { DashboardSummary, Gym } from "@/lib/types";
import { inr } from "@/lib/types";
import { Card, ErrorBox, PageHeader, cn, errorText } from "@/components/ui";

const TILES = [
  { key: "active_members", label: "Active members", icon: UserCheck, money: false, tone: "brand" },
  { key: "todays_attendance", label: "Check-ins today", icon: QrCode, money: false, tone: "brand" },
  { key: "expiring_memberships", label: "Expiring in 7 days", icon: CalendarClock, money: false, tone: "warn" },
  { key: "inactive_members", label: "No visit in 14 days", icon: AlertTriangle, money: false, tone: "warn" },
  { key: "revenue_this_month", label: "Collected this month", icon: IndianRupee, money: true, tone: "brand" },
  { key: "dues_outstanding", label: "Dues outstanding", icon: Wallet, money: true, tone: "bad" },
  { key: "revenue", label: "Collected all time", icon: CreditCard, money: true, tone: "brand" },
  { key: "total_members", label: "Total members", icon: Users, money: false, tone: "brand" }
] as const;

const TONE = {
  brand: "bg-brand/10 text-brand ring-brand/20",
  warn: "bg-amber-400/10 text-amber-300 ring-amber-400/20",
  bad: "bg-red-500/10 text-red-300 ring-red-500/20",
};

export default function DashboardPage() {
  const { t } = useI18n();
  const { user } = useSession();
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [gym, setGym] = useState<Gym | null>(null);
  const [error, setError] = useState("");
  const [welcome, setWelcome] = useState(false);

  useEffect(() => {
    setWelcome(new URLSearchParams(window.location.search).get("welcome") === "1");
    api<DashboardSummary>("/dashboard/summary").then(setSummary).catch((e) => setError(errorText(e)));
    api<Gym>("/gyms/me").then(setGym).catch(() => undefined);
  }, []);

  const owner = user?.role.name === "gym_owner";
  const steps = gym && summary ? [
    { done: true, title: "Create your gym", text: "Done. Four example plans are ready.", href: "/memberships", icon: Check },
    { done: false, title: "Check your plans and prices", text: "Rename them or change prices to match your gym.", href: "/memberships", icon: ClipboardList },
    { done: summary.total_members > 0, title: "Add your first member", text: "Name and mobile number are enough to start.", href: "/members", icon: UserPlus },
    { done: !!gym.upi_id, title: "Add your UPI id", text: "So members can pay you from a payment link.", href: "/settings", icon: Settings },
  ] : [];
  const showSetup = owner && summary !== null && (welcome || summary.total_members === 0);

  return (
    <section>
      <PageHeader title={t("dashboard.title")} sub={t("dashboard.sub")} />
      <ErrorBox message={error} />

      {showSetup ? (
        <Card className="mb-6 overflow-hidden border-brand/30">
          <div className="flex items-center gap-3 border-b border-border bg-gradient-to-r from-brand/[0.12] to-transparent px-5 py-4">
            <PartyPopper className="text-brand" size={22} aria-hidden />
            <div>
              <div className="font-bold text-ink">{welcome ? `Welcome to GymFlow${gym ? `, ${gym.name}` : ""}!` : "Get your gym ready"}</div>
              <div className="text-sm text-muted">Three quick steps and your desk is live.</div>
            </div>
          </div>
          <ol className="grid gap-px bg-border sm:grid-cols-2 lg:grid-cols-4">
            {steps.map((s) => (
              <li key={s.title} className="bg-panel">
                <Link href={s.href} className="group flex h-full gap-3 p-4 transition hover:bg-white/[0.03]">
                  <span className={cn("flex h-8 w-8 shrink-0 items-center justify-center rounded-full ring-1", s.done ? "bg-brand text-brand-ink ring-brand" : "bg-white/5 text-zinc-400 ring-white/10")}>
                    {s.done ? <Check size={16} /> : <s.icon size={16} />}
                  </span>
                  <span>
                    <span className={cn("block text-sm font-semibold", s.done ? "text-muted line-through" : "text-ink")}>{s.title}</span>
                    <span className="mt-0.5 block text-xs text-muted">{s.text}</span>
                    {s.done ? null : <span className="mt-2 inline-flex items-center gap-1 text-xs font-semibold text-brand">Open <ArrowRight size={12} className="transition group-hover:translate-x-0.5" /></span>}
                  </span>
                </Link>
              </li>
            ))}
          </ol>
        </Card>
      ) : null}

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {TILES.map(({ key, label, icon: Icon, money, tone }) => (
          <Card key={key} className="p-5 transition hover:border-white/15">
            <div className="flex items-center justify-between">
              <div className="text-sm font-medium text-muted">{label}</div>
              <span className={cn("flex h-9 w-9 items-center justify-center rounded-lg ring-1", TONE[tone])}><Icon size={18} aria-hidden /></span>
            </div>
            <div className="mt-4 text-3xl font-bold tracking-tight text-ink">
              {summary ? (money ? inr(summary[key]) : summary[key]) : <span className="inline-block h-8 w-20 animate-pulse rounded-md bg-white/5" />}
            </div>
          </Card>
        ))}
      </div>
    </section>
  );
}
