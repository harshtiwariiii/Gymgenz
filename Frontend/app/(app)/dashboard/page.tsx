"use client";

import { useEffect, useState } from "react";
import { AlertTriangle, CalendarClock, CreditCard, IndianRupee, QrCode, UserCheck, Users, Wallet } from "lucide-react";
import { api } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import type { DashboardSummary } from "@/lib/types";
import { inr } from "@/lib/types";
import { Card, ErrorBox, PageHeader, errorText } from "@/components/ui";

const TILES = [
  { key: "active_members", label: "Active members", icon: UserCheck, money: false },
  { key: "todays_attendance", label: "Check-ins today", icon: QrCode, money: false },
  { key: "expiring_memberships", label: "Expiring in 7 days", icon: CalendarClock, money: false },
  { key: "inactive_members", label: "No visit in 14 days", icon: AlertTriangle, money: false },
  { key: "revenue_this_month", label: "Collected this month", icon: IndianRupee, money: true },
  { key: "dues_outstanding", label: "Dues outstanding", icon: Wallet, money: true },
  { key: "revenue", label: "Collected all time", icon: CreditCard, money: true },
  { key: "total_members", label: "Total members", icon: Users, money: false }
] as const;

export default function DashboardPage() {
  const { t } = useI18n();
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api<DashboardSummary>("/dashboard/summary").then(setSummary).catch((e) => setError(errorText(e)));
  }, []);

  return (
    <section>
      <PageHeader title={t("dashboard.title")} sub={t("dashboard.sub")} />
      <ErrorBox message={error} />
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {TILES.map(({ key, label, icon: Icon, money }) => (
          <Card key={key} className="p-5">
            <div className="flex items-center justify-between">
              <div className="text-sm font-semibold text-muted">{label}</div>
              <Icon className="text-brand" size={20} aria-hidden />
            </div>
            <div className="mt-4 text-3xl font-bold text-ink">{summary ? (money ? inr(summary[key]) : summary[key]) : "—"}</div>
          </Card>
        ))}
      </div>
    </section>
  );
}
