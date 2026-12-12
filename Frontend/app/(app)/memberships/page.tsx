"use client";

import { useCallback, useEffect, useState } from "react";
import { api, post } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { useSession } from "@/lib/session";
import type { Member, Membership, Plan } from "@/lib/types";
import { inr } from "@/lib/types";
import { Badge, Button, Card, ErrorBox, Field, Input, Notice, PageHeader, Select, Table, errorText } from "@/components/ui";

export default function MembershipsPage() {
  const { t } = useI18n();
  const { user } = useSession();
  const canAssign = user?.role.name === "gym_owner" || user?.role.name === "receptionist";
  const [plans, setPlans] = useState<Plan[]>([]);
  const [rows, setRows] = useState<Membership[]>([]);
  const [members, setMembers] = useState<Member[]>([]);
  const [expiringOnly, setExpiringOnly] = useState(false);
  const [form, setForm] = useState({ member_id: "", plan_id: "", start_date: new Date().toLocaleDateString("en-CA") });
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const load = useCallback(async () => {
    try {
      const [p, ms] = await Promise.all([api<Plan[]>("/membership-plans"), api<Membership[]>(`/memberships?limit=200${expiringOnly ? "&expiring_within_days=7" : ""}`)]);
      setPlans(p);
      setRows(ms);
    } catch (e) {
      setError(errorText(e));
    }
  }, [expiringOnly]);

  useEffect(() => { load(); }, [load]);
  useEffect(() => {
    if (!canAssign) return;
    api<Member[]>("/members?status=active&limit=200").then((m) => {
      setMembers(m);
      setForm((f) => ({ ...f, member_id: f.member_id || m[0]?.id || "" }));
    }).catch(() => undefined);
  }, [canAssign]);
  useEffect(() => { setForm((f) => ({ ...f, plan_id: f.plan_id || plans[0]?.id || "" })); }, [plans]);

  async function assign(event: React.FormEvent) {
    event.preventDefault();
    try {
      const ms = await post<Membership>("/memberships", form);
      setNotice(`${ms.member_name}: ${ms.plan_name} until ${ms.expiry_date}. Record the payment in Payments.`);
      load();
    } catch (e) {
      setError(errorText(e));
    }
  }

  return (
    <section>
      <PageHeader title={t("memberships.title")} sub={t("memberships.sub")} />
      <ErrorBox message={error} />
      <Notice message={notice} />
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {plans.map((p) => (
          <Card key={p.id} className="p-4">
            <div className="font-bold">{p.name}</div>
            <div className="mt-2 text-2xl font-bold">{inr(p.price)}</div>
            <div className="text-sm text-muted">{p.duration_months} month{p.duration_months > 1 ? "s" : ""}</div>
          </Card>
        ))}
      </div>
      {canAssign ? (
        <Card className="mt-4 p-4">
          <form onSubmit={assign} className="grid gap-3 sm:grid-cols-4 sm:items-end">
            <Field label={t("member")}><Select value={form.member_id} onChange={(e) => setForm({ ...form, member_id: e.target.value })}>{members.map((m) => <option key={m.id} value={m.id}>{m.name}</option>)}</Select></Field>
            <Field label="Plan"><Select value={form.plan_id} onChange={(e) => setForm({ ...form, plan_id: e.target.value })}>{plans.map((p) => <option key={p.id} value={p.id}>{p.name} · {inr(p.price)}</option>)}</Select></Field>
            <Field label="Start date"><Input type="date" value={form.start_date} onChange={(e) => setForm({ ...form, start_date: e.target.value })} /></Field>
            <Button type="submit" disabled={!form.member_id || !form.plan_id}>Assign / renew</Button>
          </form>
        </Card>
      ) : null}
      <div className="mb-2 mt-5 flex items-center gap-2 text-sm font-semibold">
        <input id="exp" type="checkbox" checked={expiringOnly} onChange={(e) => setExpiringOnly(e.target.checked)} />
        <label htmlFor="exp">Only those ending in the next 7 days</label>
      </div>
      <Card className="overflow-hidden">
        <Table head={[t("member"), "Plan", "Start", "Ends", "Days left", "Status"]}>
          {rows.map((m) => (
            <tr key={m.id} className="border-t border-border">
              <td className="p-3 font-semibold">{m.member_name}</td>
              <td className="p-3">{m.plan_name}</td>
              <td className="p-3">{m.start_date}</td>
              <td className="p-3">{m.expiry_date}</td>
              <td className="p-3">{m.days_left < 0 ? "—" : m.days_left}</td>
              <td className="p-3"><Badge tone={m.days_left < 0 || m.status === "expired" ? "bad" : m.days_left <= 7 ? "warn" : "good"}>{m.days_left < 0 ? "expired" : m.days_left <= 7 ? "expiring" : m.status}</Badge></td>
            </tr>
          ))}
        </Table>
      </Card>
    </section>
  );
}
