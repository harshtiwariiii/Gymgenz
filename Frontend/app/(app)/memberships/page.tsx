"use client";

import { useCallback, useEffect, useState } from "react";
import { Play, Snowflake, XCircle } from "lucide-react";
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
  const isOwner = user?.role.name === "gym_owner";
  const [plans, setPlans] = useState<Plan[]>([]);
  const [rows, setRows] = useState<Membership[]>([]);
  const [members, setMembers] = useState<Member[]>([]);
  const [expiringOnly, setExpiringOnly] = useState(false);
  const [showCancelled, setShowCancelled] = useState(false);
  const [form, setForm] = useState({ member_id: "", plan_id: "", start_date: "" });
  const [acting, setActing] = useState<{ row: Membership; kind: "freeze" | "cancel" } | null>(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const load = useCallback(async () => {
    try {
      const [p, ms] = await Promise.all([api<Plan[]>("/membership-plans"), api<Membership[]>(`/memberships?limit=200${expiringOnly ? "&expiring_within_days=7" : ""}${showCancelled ? "&include_cancelled=true" : ""}`)]);
      setPlans(p);
      setRows(ms);
    } catch (e) {
      setError(errorText(e));
    }
  }, [expiringOnly, showCancelled]);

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
      const ms = await post<Membership>("/memberships", { ...form, start_date: form.start_date || null });
      setNotice(`${ms.member_name}: ${ms.plan_name} until ${ms.expiry_date}. Record the payment in Payments.`);
      load();
    } catch (e) {
      setError(errorText(e));
    }
  }

  async function unfreeze(row: Membership) {
    try {
      const ms = await post<Membership>(`/memberships/${row.id}/unfreeze`, {});
      setNotice(`${ms.member_name}: freeze ended, now ends ${ms.expiry_date}.`);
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
            <Field label="Start date (empty = renew after current)"><Input type="date" value={form.start_date} onChange={(e) => setForm({ ...form, start_date: e.target.value })} /></Field>
            <Button type="submit" disabled={!form.member_id || !form.plan_id}>Assign / renew</Button>
          </form>
        </Card>
      ) : null}
      <div className="mb-2 mt-5 flex items-center gap-2 text-sm font-semibold">
        <input id="exp" type="checkbox" checked={expiringOnly} onChange={(e) => setExpiringOnly(e.target.checked)} />
        <label htmlFor="exp">Only those ending in the next 7 days</label>
        <input id="cxl" className="ml-4" type="checkbox" checked={showCancelled} onChange={(e) => setShowCancelled(e.target.checked)} />
        <label htmlFor="cxl">Show cancelled</label>
      </div>
      {acting ? <MembershipAction {...acting} onClose={() => setActing(null)} onDone={(msg) => { setActing(null); setNotice(msg); load(); }} /> : null}
      <Card className="overflow-hidden">
        <Table head={[t("member"), "Plan", "Start", "Ends", "Days left", "Status", ...(canAssign ? [""] : [])]} minWidth={760}>
          {rows.map((m) => (
            <tr key={m.id} className="border-t border-border">
              <td className="p-3 font-semibold">{m.member_name}</td>
              <td className="p-3">{m.plan_name}</td>
              <td className="p-3">{m.start_date}</td>
              <td className="p-3">{m.expiry_date}</td>
              <td className="p-3">{m.days_left < 0 ? "—" : m.days_left}</td>
              <td className="p-3"><StatusBadge m={m} /></td>
              {canAssign ? (
                <td className="p-3">
                  {m.status === "active" && m.days_left >= 0 ? (
                    <div className="flex flex-wrap gap-1">
                      {isFrozen(m) ? (
                        <Button variant="ghost" className="h-8 px-2" onClick={() => unfreeze(m)}><Play size={14} />Unfreeze</Button>
                      ) : (
                        <Button variant="ghost" className="h-8 px-2" onClick={() => setActing({ row: m, kind: "freeze" })}><Snowflake size={14} />Freeze</Button>
                      )}
                      {isOwner ? <Button variant="ghost" className="h-8 px-2 text-red-700" onClick={() => setActing({ row: m, kind: "cancel" })}><XCircle size={14} />Cancel</Button> : null}
                    </div>
                  ) : null}
                </td>
              ) : null}
            </tr>
          ))}
        </Table>
      </Card>
    </section>
  );
}

const today = () => new Date().toLocaleDateString("en-CA");
const isFrozen = (m: Membership) => !!m.frozen_until && m.frozen_until >= today();

function StatusBadge({ m }: { m: Membership }) {
  if (m.status === "cancelled") return <Badge tone="neutral">cancelled</Badge>;
  if (isFrozen(m)) return <Badge tone="neutral">frozen until {m.frozen_until}</Badge>;
  if (m.days_left < 0 || m.status === "expired") return <Badge tone="bad">expired</Badge>;
  if (m.start_date > today()) return <Badge tone="neutral">starts {m.start_date}</Badge>;
  return <Badge tone={m.days_left <= 7 ? "warn" : "good"}>{m.days_left <= 7 ? "expiring" : "active"}</Badge>;
}

/** Freeze (1-90 days, extends the end date) or cancel (owner; closes the unpaid invoice). */
function MembershipAction({ row, kind, onClose, onDone }: { row: Membership; kind: "freeze" | "cancel"; onClose: () => void; onDone: (msg: string) => void }) {
  const [days, setDays] = useState(7);
  const [reason, setReason] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      if (kind === "freeze") {
        const ms = await post<Membership>(`/memberships/${row.id}/freeze`, { days });
        onDone(`${ms.member_name}: frozen until ${ms.frozen_until}, now ends ${ms.expiry_date}.`);
      } else {
        const ms = await post<Membership>(`/memberships/${row.id}/cancel`, { reason });
        onDone(`${ms.member_name}: ${ms.plan_name} cancelled. Its unpaid balance was closed; refund any money from Payments.`);
      }
    } catch (e) {
      setError(errorText(e));
      setBusy(false);
    }
  }

  return (
    <Card className="mb-3 p-4">
      <form onSubmit={submit} className="grid gap-3 sm:grid-cols-[1fr_auto_auto] sm:items-end">
        {kind === "freeze" ? (
          <Field label={`Freeze ${row.member_name} for how many days? (1-90, adds to the end date)`}>
            <Input type="number" min={1} max={90} value={days} onChange={(e) => setDays(Number(e.target.value))} required />
          </Field>
        ) : (
          <Field label={`Why cancel ${row.member_name}'s ${row.plan_name}?`}>
            <Input value={reason} onChange={(e) => setReason(e.target.value)} minLength={2} maxLength={255} required />
          </Field>
        )}
        <Button type="submit" variant={kind === "cancel" ? "danger" : "primary"} disabled={busy}>{kind === "freeze" ? "Freeze" : "Cancel membership"}</Button>
        <Button type="button" variant="ghost" onClick={onClose}>Close</Button>
      </form>
      <ErrorBox message={error} />
    </Card>
  );
}
