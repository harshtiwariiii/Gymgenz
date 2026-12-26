"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { Apple, Bell, Check, Dumbbell, RefreshCw } from "lucide-react";
import { api, apiBlobUrl, post } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { useSession } from "@/lib/session";
import type { Attendance, MyNotification, MyProfile, Payment } from "@/lib/types";
import { inr, num } from "@/lib/types";
import { Avatar } from "@/components/avatar";
import { Badge, Button, Card, ErrorBox, Notice, PageHeader, Table, errorText } from "@/components/ui";

export default function MePage() {
  const { user } = useSession();
  const { t } = useI18n();
  const [profile, setProfile] = useState<MyProfile | null>(null);
  const [qr, setQr] = useState("");
  const [visits, setVisits] = useState<Attendance[]>([]);
  const [payments, setPayments] = useState<Payment[]>([]);
  const [notes, setNotes] = useState<MyNotification[]>([]);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    Promise.all([api<MyProfile>("/me/profile"), apiBlobUrl("/me/qr.svg"), api<Attendance[]>("/me/attendance?limit=10"), api<Payment[]>("/me/payments?limit=10"), api<MyNotification[]>("/me/notifications?limit=20")])
      .then(([p, q, a, pay, n]) => { setProfile(p); setQr(q); setVisits(a); setPayments(pay); setNotes(n); })
      .catch((e) => setError(errorText(e)));
  }, []);

  async function rotateQr() {
    try {
      await post("/me/qr/rotate", {});
      if (qr) URL.revokeObjectURL(qr);
      setQr(await apiBlobUrl("/me/qr.svg"));
      setNotice("New QR code ready. Old screenshots of your code no longer work.");
    } catch (e) {
      setError(errorText(e));
    }
  }

  async function markRead(n: MyNotification) {
    try {
      const updated = await post<MyNotification>(`/me/notifications/${n.id}/read`, {});
      setNotes((all) => all.map((x) => (x.id === n.id ? updated : x)));
    } catch (e) {
      setError(errorText(e));
    }
  }

  const unread = notes.filter((n) => !n.read_at).length;

  const ms = profile?.membership;
  return (
    <section>
      <PageHeader title={t("me.title")} sub={t("me.sub")} />
      <ErrorBox message={error} />
      <Notice message={notice} />
      <div className="grid gap-4 lg:grid-cols-[320px_1fr]">
        <Card className="flex flex-col items-center p-5 text-center">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          {qr ? <img src={qr} alt="My check-in QR code" className="h-60 w-60 rounded-2xl bg-white p-3 shadow-glow" /> : <div className="h-60 w-60 animate-pulse rounded-2xl bg-white/5" />}
          <div className="mt-3 flex items-center gap-3 text-left">
            {user ? <Avatar name={user.name} photoId={user.photo_id} size={48} alt={user.photo_id ? `Photo of ${user.name}` : ""} /> : null}
            <div>
              <div className="text-lg font-bold">{profile?.member.name}</div>
              <div className="text-sm text-muted">{profile?.gym.name}</div>
            </div>
          </div>
          {user && !user.photo_id ? <Link href="/account" className="mt-1 text-xs font-medium text-brand hover:underline">Add a photo so the desk knows it&apos;s you</Link> : null}
          <Button variant="ghost" className="mt-2 h-8 px-2 text-xs" onClick={rotateQr}><RefreshCw size={14} />Get a new code</Button>
          {ms ? (
            <div className="mt-3">
              <Badge tone={ms.days_left < 0 ? "bad" : ms.days_left <= 7 ? "warn" : "good"}>{ms.plan_name} · {ms.days_left < 0 ? "expired" : `${ms.days_left} days left`}</Badge>
              {ms.frozen_until && ms.frozen_until >= new Date().toLocaleDateString("en-CA") ? <div className="mt-1"><Badge tone="neutral">Frozen until {ms.frozen_until}</Badge></div> : null}
              <div className="mt-1 text-xs text-muted">Valid till {ms.expiry_date}</div>
            </div>
          ) : <Badge tone="bad">No membership</Badge>}
        </Card>
        <div className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-2">
            <Link href="/nutrition"><Card className="flex items-center gap-3 p-4 font-semibold transition hover:border-brand/50"><span className="flex h-10 w-10 items-center justify-center rounded-lg bg-brand/10 text-brand ring-1 ring-brand/20"><Apple size={20} /></span>{t("nutrition.title")}</Card></Link>
            <Link href="/strength"><Card className="flex items-center gap-3 p-4 font-semibold transition hover:border-brand/50"><span className="flex h-10 w-10 items-center justify-center rounded-lg bg-brand/10 text-brand ring-1 ring-brand/20"><Dumbbell size={20} /></span>{t("strength.title")}</Card></Link>
          </div>
          <Card className="overflow-hidden">
            <div className="flex items-center gap-2 border-b border-border px-4 py-3 font-bold"><Bell size={16} />Messages from your gym{unread ? <Badge tone="warn">{unread} new</Badge> : null}</div>
            {notes.length ? (
              <ul>
                {notes.map((n) => (
                  <li key={n.id} className={`flex items-start gap-3 border-t border-border p-3 first:border-t-0 ${n.read_at ? "text-muted" : ""}`}>
                    <div className="flex-1">
                      <div className="font-semibold">{n.title}</div>
                      <div className="text-sm">{n.message}</div>
                      {n.created_at ? <div className="mt-0.5 text-xs text-muted">{new Date(n.created_at).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" })}</div> : null}
                    </div>
                    {n.read_at ? null : <Button variant="ghost" className="h-8 px-2 text-xs" onClick={() => markRead(n)}><Check size={14} />Read</Button>}
                  </li>
                ))}
              </ul>
            ) : <div className="p-4 text-sm text-muted">No messages yet.</div>}
          </Card>
          <Card className="overflow-hidden">
            <div className="border-b border-border px-4 py-3 font-bold">Recent visits</div>
            <Table head={[t("date"), "Minutes"]} minWidth={0}>
              {visits.map((v) => <tr key={v.id} className="border-t border-border"><td className="p-3">{new Date(v.check_in_time).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" })}</td><td className="p-3">{v.duration_minutes ?? "—"}</td></tr>)}
            </Table>
          </Card>
          <Card className="overflow-hidden">
            <div className="border-b border-border px-4 py-3 font-bold">Payments</div>
            <Table head={[t("date"), "Paid", "Due"]} minWidth={0}>
              {payments.map((p) => <tr key={p.id} className={`border-t border-border ${p.status === "void" ? "text-muted line-through" : ""}`}><td className="p-3">{p.payment_date}</td><td className="p-3">{inr(p.paid_amount)}{p.status === "void" ? <span className="ml-2 no-underline"><Badge tone="neutral">{p.refunded ? "refunded" : "voided"}</Badge></span> : null}</td><td className="p-3 text-red-400">{p.status !== "void" && num(p.due_amount) > 0 ? inr(p.due_amount) : "—"}</td></tr>)}
            </Table>
          </Card>
        </div>
      </div>
    </section>
  );
}
