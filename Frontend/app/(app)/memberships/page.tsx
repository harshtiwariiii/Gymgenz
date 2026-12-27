"use client";

import { useCallback, useEffect, useState } from "react";
import { Pencil, Plus } from "lucide-react";
import { api, patch, post } from "@/lib/api";
import { useI18n, useWords } from "@/lib/i18n";
import { useSession } from "@/lib/session";
import type { Member, Membership, Plan } from "@/lib/types";
import { inr, num } from "@/lib/types";
import { List, Loading } from "@/components/list";
import { MemberSearch } from "@/components/member-search";
import { MembershipRow, SellPlan, useDuration } from "@/components/plans";
import { Badge, Button, Card, Chips, ErrorBox, Field, Input, Notice, PageHeader, SectionTitle, cn, errorText } from "@/components/ui";

const words = {
  en: {
    plans: "Your plans", add: "New plan", edit: "Change", off: "Not on sale", name: "Plan name", price: "Price (₹)", months: "How many months", onSale: "On sale: shown in the joining form, the app and at the desk", save: "Save", cancel: "Cancel",
    note: "A new price counts from the next sale. Plans already sold keep theirs.", saved: "{name} saved.", sell: "Start or renew a plan", for: "Plan for {name}", change: "Someone else", sold: "Plan started for {name}.",
    ending: "Ending in 7 days", running: "Running", ended: "Ended", cancelled: "Cancelled", none: "Nobody here.", more: "Show more",
  },
  hi: {
    plans: "आपके प्लान", add: "नया प्लान", edit: "बदलें", off: "अभी बंद", name: "प्लान का नाम", price: "दाम (₹)", months: "कितने महीने", onSale: "चालू: जॉइनिंग फॉर्म, ऐप और डेस्क पर दिखेगा", save: "सेव करें", cancel: "रद्द करें",
    note: "नया दाम अगली बिक्री से लगेगा। बिक चुके प्लान का दाम वही रहेगा।", saved: "{name} सेव हो गया।", sell: "प्लान शुरू या रिन्यू करें", for: "{name} के लिए प्लान", change: "कोई और", sold: "{name} का प्लान शुरू हो गया।",
    ending: "7 दिन में खत्म", running: "चालू", ended: "खत्म हो चुके", cancelled: "रद्द", none: "यहाँ कोई नहीं है।", more: "और देखें",
  },
};
type View = "ending" | "running" | "ended" | "cancelled";
const QUERY: Record<View, string> = { ending: "expiring_within_days=7", running: "ended=false", ended: "ended=true", cancelled: "cancelled=true" };
const PAGE = 50;

export default function MembershipsPage() {
  const { t } = useI18n();
  const w = useWords(words);
  const duration = useDuration();
  const role = useSession().user?.role.name;
  const owner = role === "gym_owner";
  const canSell = owner || role === "receptionist";
  const [plans, setPlans] = useState<Plan[] | null>(null);
  const [rows, setRows] = useState<Membership[] | null>(null);
  const [view, setView] = useState<View>("ending");
  const [count, setCount] = useState(PAGE);
  const [editing, setEditing] = useState<Plan | "new" | null>(null);
  const [member, setMember] = useState<Member | null>(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const loadPlans = useCallback(() => { api<Plan[]>("/membership-plans").then(setPlans).catch((e) => setError(errorText(e))); }, []);
  const loadRows = useCallback(() => {
    api<Membership[]>(`/memberships?${QUERY[view]}&limit=${count}`)
      .then(setRows).catch((e) => setError(errorText(e)));
  }, [view, count]);
  useEffect(() => { loadPlans(); }, [loadPlans]);
  useEffect(() => { loadRows(); }, [loadRows]);

  return (
    <section>
      <PageHeader title={t("memberships.title")} sub={t("memberships.sub")} />
      <ErrorBox message={error} />
      <Notice message={notice} />
      <div className="grid items-start gap-4 xl:grid-cols-[1fr_440px]">
        <div className="space-y-4 xl:order-2">
          {canSell ? (
            <Card className="p-4">
              <SectionTitle className="mb-2" side={member ? <Button variant="ghost" onClick={() => setMember(null)}>{w("change")}</Button> : null}>{member ? w("for", { name: member.name }) : w("sell")}</SectionTitle>
              {member && plans ? (
                <SellPlan key={member.id} memberId={member.id} plans={plans} renewing={false} onClose={() => setMember(null)}
                  onChanged={() => { setNotice(w("sold", { name: member.name })); setMember(null); loadRows(); }} />
              ) : <MemberSearch onPick={setMember} />}
            </Card>
          ) : null}
          <Card className="px-4 pb-2 pt-4">
            <SectionTitle side={owner ? <Button variant="ghost" onClick={() => setEditing("new")}><Plus size={16} aria-hidden />{w("add")}</Button> : null}>{w("plans")}</SectionTitle>
            {editing === "new" ? <PlanForm plan={null} onCancel={() => setEditing(null)} onSaved={(p) => { setEditing(null); setNotice(w("saved", { name: p.name })); loadPlans(); }} /> : null}
            {plans === null ? <Loading /> : (
              <List className="mt-1">
                {plans.map((p) => (
                  <li key={p.id} className="py-3">
                    <div className="flex items-center gap-3">
                      <div className={cn("min-w-0 flex-1", !p.is_active && "opacity-60")}>
                        <div className="break-words text-[17px] font-semibold leading-[22px]">{p.name}</div>
                        <div className="text-[15px] leading-5 text-soft">{duration(p.duration_months)}</div>
                      </div>
                      {p.is_active ? null : <Badge>{w("off")}</Badge>}
                      <div className="text-xl font-extrabold tabular-nums">{inr(p.price)}</div>
                      {owner ? <Button variant="ghost" className="size-11 p-0" aria-label={`${w("edit")}: ${p.name}`} onClick={() => setEditing(p)}><Pencil size={16} className="!mt-0" /></Button> : null}
                    </div>
                    {editing !== "new" && editing?.id === p.id ? <PlanForm plan={p} onCancel={() => setEditing(null)} onSaved={(saved) => { setEditing(null); setNotice(w("saved", { name: saved.name })); loadPlans(); }} /> : null}
                  </li>
                ))}
              </List>
            )}
          </Card>
        </div>
        <Card className="px-4 pb-2 pt-4">
          <Chips label={t("memberships.title")} value={view} onChange={(v) => { setView(v); setCount(PAGE); setRows(null); }} options={(["ending", "running", "ended", "cancelled"] as const).map((v) => ({ value: v, label: w(v) }))} />
          {rows === null ? <Loading rows={5} /> : rows.length === 0 ? <p className="py-4 text-[15px] text-soft">{w("none")}</p> : (
            <List className="mt-1">{rows.map((m) => <MembershipRow key={m.id} m={m} name canSell={canSell} onChanged={loadRows} />)}</List>
          )}
          {rows && rows.length === count && count < 200 ? <Button variant="ghost" className="mb-2 mt-1 w-full" onClick={() => setCount(Math.min(200, count + 50))}>{w("more")}</Button> : null}
        </Card>
      </div>
    </section>
  );
}

/** Name, price, on or off. The length is fixed once a plan exists: add a new plan for another length. */
function PlanForm({ plan, onSaved, onCancel }: { plan: Plan | null; onSaved: (plan: Plan) => void; onCancel: () => void }) {
  const w = useWords(words);
  const [form, setForm] = useState({ name: plan?.name ?? "", price: plan ? String(num(plan.price)) : "", duration_months: "1", is_active: plan?.is_active ?? true });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function save(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    const body = { name: form.name, price: form.price, is_active: form.is_active };
    try {
      onSaved(plan ? await patch<Plan>(`/membership-plans/${plan.id}`, body) : await post<Plan>("/membership-plans", { ...body, duration_months: Number(form.duration_months) }));
    } catch (e) {
      setError(errorText(e));
      setBusy(false);
    }
  }

  return (
    <form onSubmit={save} className="mt-3 rounded-2xl bg-canvas p-4">
      <ErrorBox message={error} />
      <div className="grid gap-3 sm:grid-cols-2">
        <Field label={w("name")} className={plan ? undefined : "sm:col-span-2"}><Input required maxLength={80} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} /></Field>
        {plan ? null : <Field label={w("months")}><Input required type="number" inputMode="numeric" min={1} max={24} value={form.duration_months} onChange={(e) => setForm({ ...form, duration_months: e.target.value })} /></Field>}
        <Field label={w("price")}><Input required type="number" inputMode="decimal" min={0} step="0.01" value={form.price} onChange={(e) => setForm({ ...form, price: e.target.value })} /></Field>
      </div>
      <label className="mt-3 flex min-h-11 items-center gap-3 text-[15px] font-medium leading-5"><input type="checkbox" className="size-5 flex-none" checked={form.is_active} onChange={(e) => setForm({ ...form, is_active: e.target.checked })} />{w("onSale")}</label>
      {plan ? <p className="text-sm leading-[18px] text-muted">{w("note")}</p> : null}
      <div className="mt-3 flex flex-wrap gap-2"><Button type="submit" disabled={busy}>{w("save")}</Button><Button type="button" variant="ghost" onClick={onCancel}>{w("cancel")}</Button></div>
    </form>
  );
}
