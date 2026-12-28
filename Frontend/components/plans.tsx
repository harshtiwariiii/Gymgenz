"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { api, post } from "@/lib/api";
import { calendarDay, shortDay } from "@/lib/home";
import { useI18n, useWords } from "@/lib/i18n";
import { useSession } from "@/lib/session";
import type { Invoice, Membership, Payment, Plan } from "@/lib/types";
import { inr, num } from "@/lib/types";
import { ListRow } from "@/components/list";
import { TakePayment } from "@/components/money";
import { Badge, Button, ErrorBox, Field, Input, Select, errorText } from "@/components/ui";

const words = {
  en: {
    plan: "Plan", start: "Start on (empty: right after the current plan)", discount: "Discount (₹)", sell: "Start plan", renew: "Renew plan", cancel: "Cancel", noPlans: "No plan is on sale. Switch one on in Memberships.",
    sold: "{plan} runs till {date}. Now take the money:", month: "1 month", months: "{n} months",
    active: "Active", ending: "Ends in {n} days", lastDay: "Ends today", lastDays1: "Ends tomorrow", expired: "Ended", frozen: "On hold till {date}", cancelled: "Cancelled", starts: "Starts {date}",
    dates: "{from} to {to}", hold: "Hold", unhold: "End hold", stop: "Cancel plan", holdDays: "Hold for how many days?", holdHint: "1 to 90 days. The plan's end date moves by the same number.", holdDo: "Hold the plan",
    why: "Why is it being cancelled?", whyHint: "The unpaid part of its bill is closed. To give money back, undo the payment in Payments.", stopDo: "Cancel this plan", close: "Close",
  },
  hi: {
    plan: "प्लान", start: "शुरू की तारीख (खाली: अभी के प्लान के ठीक बाद)", discount: "छूट (₹)", sell: "प्लान शुरू करें", renew: "प्लान रिन्यू करें", cancel: "रद्द करें", noPlans: "कोई प्लान चालू नहीं है। सदस्यता पेज में एक प्लान चालू करें।",
    sold: "{plan} {date} तक चलेगा। अब पैसे लें:", month: "1 महीना", months: "{n} महीने",
    active: "चालू", ending: "{n} दिन में खत्म", lastDay: "आज खत्म", lastDays1: "कल खत्म", expired: "खत्म", frozen: "{date} तक रुका हुआ", cancelled: "रद्द", starts: "{date} से शुरू",
    dates: "{from} से {to}", hold: "रोकें", unhold: "फिर चालू करें", stop: "प्लान रद्द करें", holdDays: "कितने दिन रोकना है?", holdHint: "1 से 90 दिन। प्लान की आखिरी तारीख उतने ही दिन आगे बढ़ेगी।", holdDo: "प्लान रोकें",
    why: "क्यों रद्द कर रहे हैं?", whyHint: "बिल का बाकी हिस्सा बंद हो जाएगा। पैसे लौटाने हों तो भुगतान पेज में उस पेमेंट को वापस लें।", stopDo: "यह प्लान रद्द करें", close: "बंद करें",
  },
};
export const usePlanWords = () => useWords(words);
export const useDuration = () => {
  const w = usePlanWords();
  return (months: number) => (months === 1 ? w("month") : w("months", { n: months }));
};
const localToday = (zone?: string) => new Date().toLocaleDateString("en-CA", { timeZone: zone });

export function PlanBadge({ m }: { m: Membership }) {
  const { lang } = useI18n();
  const w = usePlanWords();
  const today = localToday(useSession().user?.gym?.timezone);
  if (m.status === "cancelled") return <Badge>{w("cancelled")}</Badge>;
  if (m.days_left < 0) return <Badge tone="bad">{w("expired")}</Badge>;
  if (m.frozen_until && m.frozen_until >= today) return <Badge>{w("frozen", { date: shortDay(m.frozen_until, lang) })}</Badge>;
  if (m.start_date > today) return <Badge>{w("starts", { date: shortDay(m.start_date, lang) })}</Badge>;
  if (m.days_left > 7) return <Badge tone="good">{w("active")}</Badge>;
  return <Badge tone="warn">{m.days_left === 0 ? w("lastDay") : m.days_left === 1 ? w("lastDays1") : w("ending", { n: m.days_left })}</Badge>;
}

/** Start or renew a plan, then take the money for its bill in the same place. */
export function SellPlan({ memberId, plans, renewing, onSold, onChanged, onClose }: { memberId: string; plans: Plan[]; renewing: boolean; onSold?: () => void; onChanged: (payment?: Payment) => void; onClose: () => void }) {
  const { lang } = useI18n();
  const w = usePlanWords();
  const duration = useDuration();
  const owner = useSession().user?.role.name === "gym_owner";
  const open = plans.filter((p) => p.is_active);
  const [form, setForm] = useState({ plan_id: open[0]?.id ?? "", start_date: "", discount: "" });
  const [sold, setSold] = useState<{ membership: Membership; bill: Invoice | null } | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => { if (!form.plan_id && open[0]) setForm({ ...form, plan_id: open[0].id }); }, [form, open]);

  async function sell(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const membership = await post<Membership>("/memberships", { member_id: memberId, plan_id: form.plan_id, start_date: form.start_date || null, ...(num(form.discount) > 0 ? { discount: form.discount } : {}) });
      const bills = await api<Invoice[]>(`/invoices?unpaid=true&member_id=${memberId}`).catch(() => []);
      const bill = bills.find((i) => i.membership_id === membership.id) ?? null;
      if (!bill) return onChanged(); // free, or fully discounted
      setSold({ membership, bill });
      onSold?.();
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(false);
    }
  }

  if (sold?.bill) {
    return (
      <div className="mt-3">
        <p className="text-[17px] font-semibold leading-6" role="status">{w("sold", { plan: sold.membership.plan_name, date: shortDay(sold.membership.expiry_date, lang) })}</p>
        <TakePayment target={{ kind: "invoice", invoice: sold.bill }} onSaved={onChanged} onCancel={() => onChanged()} />
      </div>
    );
  }
  if (!open.length) return <p className="mt-3 text-[15px] text-soft">{w("noPlans")}</p>;
  return (
    <form onSubmit={sell} className="mt-3 rounded-2xl bg-canvas p-4">
      <ErrorBox message={error} />
      <div className="grid gap-3 sm:grid-cols-2">
        <Field label={w("plan")} className={owner ? undefined : "sm:col-span-2"}><Select value={form.plan_id} onChange={(e) => setForm({ ...form, plan_id: e.target.value })}>{open.map((p) => <option key={p.id} value={p.id}>{p.name}, {duration(p.duration_months)}, {inr(p.price)}</option>)}</Select></Field>
        {owner ? <Field label={w("discount")}><Input type="number" inputMode="decimal" min={0} max={num(open.find((p) => p.id === form.plan_id)?.price)} step="0.01" value={form.discount} onChange={(e) => setForm({ ...form, discount: e.target.value })} /></Field> : null}
        <Field label={w("start")} className="sm:col-span-2"><Input type="date" value={form.start_date} onChange={(e) => setForm({ ...form, start_date: e.target.value })} /></Field>
      </div>
      <div className="mt-4 flex flex-wrap gap-2">
        <Button type="submit" disabled={busy || !form.plan_id}>{renewing ? w("renew") : w("sell")}</Button>
        <Button type="button" variant="ghost" onClick={onClose}>{w("cancel")}</Button>
      </div>
    </form>
  );
}

export function MembershipRow({ m, name, canSell, onChanged }: { m: Membership; name?: boolean; canSell: boolean; onChanged: () => void }) {
  const { lang } = useI18n();
  const w = usePlanWords();
  const { user } = useSession();
  const owner = user?.role.name === "gym_owner";
  const today = localToday(user?.gym?.timezone);
  const [open, setOpen] = useState<"hold" | "stop" | null>(null);
  const [days, setDays] = useState("7");
  const [reason, setReason] = useState("");
  const [error, setError] = useState("");
  const held = !!m.frozen_until && m.frozen_until >= today;
  const live = m.status === "active" && m.days_left >= 0;
  const year = calendarDay(m.start_date).getFullYear() === calendarDay(today).getFullYear() ? "" : ` ${m.start_date.slice(0, 4)}`;

  async function run(path: string, body: object) {
    setError("");
    try {
      await post(`/memberships/${m.id}/${path}`, body);
      setOpen(null);
      onChanged();
    } catch (e) {
      setError(errorText(e));
    }
  }

  return (
    <ListRow
      title={name ? <Link href={`/members/${m.member_id}`} className="hover:underline">{m.member_name}</Link> : m.plan_name}
      sub={[name ? m.plan_name : "", w("dates", { from: shortDay(m.start_date, lang) + year, to: shortDay(m.expiry_date, lang) }), m.cancel_reason ?? ""].filter(Boolean).join(", ")}
      side={<PlanBadge m={m} />}
      actions={canSell && live ? (
        <>
          {held ? <Button variant="ghost" onClick={() => run("unfreeze", {})}>{w("unhold")}</Button> : <Button variant="ghost" aria-expanded={open === "hold"} onClick={() => setOpen(open === "hold" ? null : "hold")}>{w("hold")}</Button>}
          {owner ? <Button variant="ghost" aria-expanded={open === "stop"} onClick={() => setOpen(open === "stop" ? null : "stop")}>{w("stop")}</Button> : null}
        </>
      ) : null}
    >
      {error && !open ? <div className="mt-3"><ErrorBox message={error} /></div> : null}
      {open ? (
        <form className="mt-3 rounded-2xl bg-canvas p-4" onSubmit={(e) => { e.preventDefault(); run(open === "hold" ? "freeze" : "cancel", open === "hold" ? { days: Number(days) } : { reason }); }}>
          <ErrorBox message={error} />
          {open === "hold"
            ? <Field label={w("holdDays")} hint={w("holdHint")}><Input required type="number" inputMode="numeric" min={1} max={90} value={days} onChange={(e) => setDays(e.target.value)} /></Field>
            : <Field label={w("why")} hint={w("whyHint")}><Input required minLength={2} maxLength={255} value={reason} onChange={(e) => setReason(e.target.value)} /></Field>}
          <div className="mt-3 flex flex-wrap gap-2">
            <Button type="submit" variant={open === "stop" ? "danger" : "primary"}>{open === "hold" ? w("holdDo") : w("stopDo")}</Button>
            <Button type="button" variant="ghost" onClick={() => setOpen(null)}>{w("close")}</Button>
          </div>
        </form>
      ) : null}
    </ListRow>
  );
}
