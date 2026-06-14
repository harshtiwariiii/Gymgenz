"use client";

import { useEffect, useState } from "react";
import { AlertTriangle, CalendarClock, CreditCard, UserCheck, Users, QrCode } from "lucide-react";
import { api } from "@/lib/api";
import type { DashboardSummary } from "@/lib/types";
import { Card } from "@/components/ui";

const items = [
  ["total_members", "Total Members", Users],
  ["active_members", "Active Members", UserCheck],
  ["expiring_memberships", "Expiring", CalendarClock],
  ["revenue", "Revenue", CreditCard],
  ["todays_attendance", "Today Attendance", QrCode],
  ["inactive_members", "Inactive", AlertTriangle]
] as const;

export default function DashboardPage() {
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api<DashboardSummary>("/dashboard/summary").then(setSummary).catch((e) => setError(e.message));
  }, []);

  return (
    <section>
      <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-ink">Dashboard</h1>
          <p className="text-sm text-muted">Live operating snapshot for owners and front desk teams.</p>
        </div>
      </div>
      {error ? <Card className="mb-4 border-red-200 bg-red-50 p-4 text-red-700">{error}</Card> : null}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        {items.map(([key, label, Icon]) => (
          <Card key={key} className="p-5">
            <div className="flex items-center justify-between">
              <div className="text-sm font-semibold text-muted">{label}</div>
              <Icon className="text-brand" size={20} />
            </div>
            <div className="mt-4 text-3xl font-bold text-ink">
              {summary ? (key === "revenue" ? `₹${summary[key].toLocaleString()}` : summary[key]) : "—"}
            </div>
          </Card>
        ))}
      </div>
    </section>
  );
}
