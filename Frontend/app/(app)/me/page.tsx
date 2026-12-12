"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { Apple, Dumbbell } from "lucide-react";
import { api, apiBlobUrl } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import type { Attendance, MyProfile, Payment } from "@/lib/types";
import { inr, num } from "@/lib/types";
import { Badge, Card, ErrorBox, PageHeader, Table, errorText } from "@/components/ui";

export default function MePage() {
  const { t } = useI18n();
  const [profile, setProfile] = useState<MyProfile | null>(null);
  const [qr, setQr] = useState("");
  const [visits, setVisits] = useState<Attendance[]>([]);
  const [payments, setPayments] = useState<Payment[]>([]);
  const [error, setError] = useState("");

  useEffect(() => {
    Promise.all([api<MyProfile>("/me/profile"), apiBlobUrl("/me/qr.svg"), api<Attendance[]>("/me/attendance?limit=10"), api<Payment[]>("/me/payments?limit=10")])
      .then(([p, q, a, pay]) => { setProfile(p); setQr(q); setVisits(a); setPayments(pay); })
      .catch((e) => setError(errorText(e)));
  }, []);

  const ms = profile?.membership;
  return (
    <section>
      <PageHeader title={t("me.title")} sub={t("me.sub")} />
      <ErrorBox message={error} />
      <div className="grid gap-4 lg:grid-cols-[320px_1fr]">
        <Card className="flex flex-col items-center p-5 text-center">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          {qr ? <img src={qr} alt="My check-in QR code" className="h-56 w-56" /> : <div className="h-56 w-56 animate-pulse rounded-md bg-slate-100" />}
          <div className="mt-3 text-lg font-bold">{profile?.member.name}</div>
          <div className="text-sm text-muted">{profile?.gym.name}</div>
          {ms ? (
            <div className="mt-3">
              <Badge tone={ms.days_left < 0 ? "bad" : ms.days_left <= 7 ? "warn" : "good"}>{ms.plan_name} · {ms.days_left < 0 ? "expired" : `${ms.days_left} days left`}</Badge>
              <div className="mt-1 text-xs text-muted">Valid till {ms.expiry_date}</div>
            </div>
          ) : <Badge tone="bad">No membership</Badge>}
        </Card>
        <div className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-2">
            <Link href="/nutrition"><Card className="flex items-center gap-3 p-4 hover:border-brand"><Apple className="text-brand" />{t("nutrition.title")}</Card></Link>
            <Link href="/strength"><Card className="flex items-center gap-3 p-4 hover:border-brand"><Dumbbell className="text-brand" />{t("strength.title")}</Card></Link>
          </div>
          <Card className="overflow-hidden">
            <div className="border-b border-border px-4 py-3 font-bold">Recent visits</div>
            <Table head={[t("date"), "Minutes"]} minWidth={0}>
              {visits.map((v) => <tr key={v.id} className="border-t border-border"><td className="p-3">{new Date(v.check_in_time).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" })}</td><td className="p-3">{v.duration_minutes ?? "—"}</td></tr>)}
            </Table>
          </Card>
          <Card className="overflow-hidden">
            <div className="border-b border-border px-4 py-3 font-bold">Payments</div>
            <Table head={[t("date"), "Paid", "Due"]} minWidth={0}>
              {payments.map((p) => <tr key={p.id} className="border-t border-border"><td className="p-3">{p.payment_date}</td><td className="p-3">{inr(p.paid_amount)}</td><td className="p-3 text-red-700">{num(p.due_amount) > 0 ? inr(p.due_amount) : "—"}</td></tr>)}
            </Table>
          </Card>
        </div>
      </div>
    </section>
  );
}
