"use client";

import { useCallback, useEffect, useState } from "react";
import { IndianRupee, KeyRound, Plus, X } from "lucide-react";
import { api, patch, post } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import type { AppMeta, GymStats, Lead } from "@/lib/types";
import { Badge, Button, Card, ErrorBox, Field, Input, Notice, PageHeader, Select, Table, errorText } from "@/components/ui";

const blank = { name: "", owner_name: "", email: "", mobile: "", city: "", language: "hi", subscription_tier: "free", owner_email: "", owner_password: "" };

export default function AdminPage() {
  const { t } = useI18n();
  const [gyms, setGyms] = useState<GymStats[]>([]);
  const [form, setForm] = useState(blank);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [paying, setPaying] = useState<GymStats | null>(null);
  const [tiering, setTiering] = useState<{ gym: GymStats; tier: string } | null>(null);
  const [resetting, setResetting] = useState<GymStats | null>(null);
  // Plans, prices and GymFlow payments only matter once pricing is switched on (PRICING_ENABLED).
  const [pricing, setPricing] = useState(false);

  const load = useCallback(() => api<GymStats[]>("/gyms?limit=200").then(setGyms).catch((e) => setError(errorText(e))), []);
  useEffect(() => { load(); }, [load]);
  useEffect(() => { api<AppMeta>("/public/meta").then((m) => setPricing(m.pricing_enabled)).catch(() => undefined); }, []);

  async function onboard(event: React.FormEvent) {
    event.preventDefault();
    try {
      const gym = await post<GymStats>("/gyms/onboard", { ...form, city: form.city || null });
      setNotice(`${gym.name} is live. The owner can sign in as ${form.owner_email}.`);
      setForm(blank);
      load();
    } catch (e) {
      setError(errorText(e));
    }
  }

  const set = (k: keyof typeof blank) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => setForm({ ...form, [k]: e.target.value });

  return (
    <section>
      <PageHeader title={t("admin.title")} sub={t("admin.sub")} />
      <ErrorBox message={error} />
      <Notice message={notice} />
      <Card className="mb-4 p-4">
        <form onSubmit={onboard} className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          <Field label="Gym name"><Input required value={form.name} onChange={set("name")} /></Field>
          <Field label="Gym email"><Input required type="email" autoComplete="off" value={form.email} onChange={set("email")} /></Field>
          <Field label="Gym mobile"><Input required value={form.mobile} onChange={set("mobile")} /></Field>
          <Field label="City"><Input value={form.city} onChange={set("city")} /></Field>
          <Field label="Language"><Select value={form.language} onChange={set("language")}><option value="hi">Hindi</option><option value="en">English</option></Select></Field>
          {pricing ? <Field label="Plan"><Select value={form.subscription_tier} onChange={set("subscription_tier")}><option value="free">Starter (free)</option><option value="basic">Basic ₹299</option><option value="pro">Pro ₹599</option></Select></Field> : null}
          <Field label="Owner name"><Input required value={form.owner_name} onChange={set("owner_name")} /></Field>
          <Field label="Owner login email"><Input required type="email" autoComplete="off" value={form.owner_email} onChange={set("owner_email")} /></Field>
          <Field label="Owner first password"><Input required minLength={8} type="password" autoComplete="new-password" value={form.owner_password} onChange={set("owner_password")} /></Field>
          <div className="sm:col-span-2 lg:col-span-3"><Button type="submit"><Plus size={16} />Onboard gym</Button></div>
        </form>
      </Card>
      {tiering ? <SetTier {...tiering} onDone={(msg) => { setTiering(null); if (msg) setNotice(msg); load(); }} onError={setError} /> : null}
      {resetting ? <OwnerPassword gym={resetting} onDone={(msg) => { setResetting(null); if (msg) setNotice(msg); }} onError={setError} /> : null}
      {!pricing ? <Notice message="Pricing is off (pilot): every gym has every feature with no limits. Set PRICING_ENABLED=true on the API and NEXT_PUBLIC_PRICING_ENABLED=true on the website to show plans again." /> : null}
      {paying ? <RecordSubscription gym={paying} onDone={(msg) => { setPaying(null); if (msg) setNotice(msg); load(); }} onError={setError} /> : null}
      <Card className="overflow-hidden">
        <Table head={pricing ? ["Gym", "City", "Plan", "Paid until", "Members", "Active memberships", "Status", ""] : ["Gym", "City", "Joined", "Members", "Active memberships", "Status", ""]} minWidth={pricing ? 920 : 760}>
          {gyms.map((g) => (
            <tr key={g.id} className="border-t border-border">
              <td className="p-3 font-semibold">{g.name}<div className="text-sm font-normal text-muted">{g.owner_name}, {g.mobile}</div></td>
              <td className="p-3">{g.city ?? "—"}</td>
              {pricing ? (
                <>
                  <td className="p-3">
                    <Select className="h-8 w-28" value={g.subscription_tier} onChange={(e) => setTiering({ gym: g, tier: e.target.value })} aria-label={`Plan for ${g.name}`}>
                      <option value="free">Starter</option><option value="basic">Basic</option><option value="pro">Pro</option>
                    </Select>
                  </td>
                  <td className="p-3 text-sm">{g.subscription_valid_until ?? (g.subscription_tier === "free" ? "—" : "No end date")}</td>
                </>
              ) : <td className="p-3 text-sm">{g.created_at ? new Date(g.created_at).toLocaleDateString("en-IN", { dateStyle: "medium" }) : "—"}</td>}
              <td className="p-3">{g.member_count}</td>
              <td className="p-3">{g.active_memberships}</td>
              <td className="p-3"><Badge tone={g.status === "active" ? "good" : "bad"}>{g.status}</Badge></td>
              <td className="p-3 text-right">
                {pricing ? <Button variant="ghost" className="mr-1 h-8 px-2 text-sm" onClick={() => setPaying(g)}><IndianRupee size={14} />Payment</Button> : null}
                <Button variant="ghost" className="mr-1 h-8 px-2 text-sm" onClick={() => setResetting(g)} aria-label={`Reset owner password for ${g.name}`}><KeyRound size={14} />Owner password</Button>
                <Button variant={g.status === "active" ? "danger" : "ghost"} className="h-8 px-2 text-sm" onClick={async () => { await patch(`/gyms/${g.id}/status?status=${g.status === "active" ? "suspended" : "active"}`, {}).catch((err) => setError(errorText(err))); load(); }}>
                  {g.status === "active" ? "Suspend" : "Reactivate"}
                </Button>
              </td>
            </tr>
          ))}
        </Table>
      </Card>
      <Leads onError={setError} />
    </section>
  );
}

const addDays = (n: number) => {
  const d = new Date();
  d.setDate(d.getDate() + n);
  return d.toLocaleDateString("en-CA");
};

/** Manual tier change (trial, discount, support case). A paid tier always gets an end date. */
function SetTier({ gym, tier, onDone, onError }: { gym: GymStats; tier: string; onDone: (notice?: string) => void; onError: (m: string) => void }) {
  const [until, setUntil] = useState(addDays(13));

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    try {
      const q = new URLSearchParams({ tier });
      if (tier !== "free") q.set("valid_until", until);
      await patch(`/gyms/${gym.id}/tier?${q}`, {});
      onDone(tier === "free" ? `${gym.name} is on Starter (free).` : `${gym.name} is on ${tier} until ${until} without payment. Record payments with "Payment".`);
    } catch (e) {
      onError(errorText(e));
    }
  }

  return (
    <Card className="mb-4 p-4">
      <form onSubmit={submit} className="flex flex-wrap items-end gap-3">
        <div className="font-bold sm:mr-auto">Move {gym.name} to {tier}</div>
        {tier !== "free" ? <Field label="Free until (max one year)"><Input type="date" required min={addDays(0)} max={addDays(366)} value={until} onChange={(e) => setUntil(e.target.value)} /></Field> : null}
        <Button type="submit">Apply</Button>
        <Button type="button" variant="ghost" onClick={() => onDone()}>Close</Button>
      </form>
    </Card>
  );
}

/** For an owner locked out without working email: sets a new password and signs them out everywhere. */
function OwnerPassword({ gym, onDone, onError }: { gym: GymStats; onDone: (notice?: string) => void; onError: (m: string) => void }) {
  const [password, setPassword] = useState("");

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    try {
      await post(`/gyms/${gym.id}/owner-password`, { new_password: password });
      onDone(`New password set for ${gym.owner_name}. Share it with them privately; they should change it from My account.`);
    } catch (e) {
      onError(errorText(e));
    }
  }

  return (
    <Card className="mb-4 p-4">
      <form onSubmit={submit} className="flex flex-wrap items-end gap-3">
        <div className="font-bold sm:mr-auto">New password for {gym.owner_name} ({gym.name})</div>
        <Field label="New password (8+ characters)"><Input type="password" autoComplete="new-password" minLength={8} maxLength={128} required value={password} onChange={(e) => setPassword(e.target.value)} /></Field>
        <Button type="submit"><KeyRound size={16} />Set password</Button>
        <Button type="button" variant="ghost" onClick={() => onDone()}>Close</Button>
      </form>
    </Card>
  );
}

const LEAD_TONE = { new: "warn", contacted: "neutral", won: "good", lost: "bad" } as const;

/** Demo requests from the website's contact form. */
function Leads({ onError }: { onError: (m: string) => void }) {
  const [leads, setLeads] = useState<Lead[]>([]);
  const load = useCallback(() => api<Lead[]>("/leads?limit=200").then(setLeads).catch((e) => onError(errorText(e))), [onError]);
  useEffect(() => { load(); }, [load]);

  async function setStatus(lead: Lead, status: string) {
    try {
      const updated = await patch<Lead>(`/leads/${lead.id}`, { status });
      setLeads((all) => all.map((l) => (l.id === lead.id ? updated : l)));
    } catch (e) {
      onError(errorText(e));
    }
  }

  return (
    <Card className="mt-6 overflow-hidden">
      <div className="border-b border-border px-4 py-3 font-bold">Demo requests from the website</div>
      {leads.length ? (
        <Table head={["When", "Gym", "Contact", "Members", "Message", "Status"]} minWidth={900}>
          {leads.map((l) => (
            <tr key={l.id} className="border-t border-border align-top">
              <td className="p-3 text-sm">{new Date(l.created_at).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" })}</td>
              <td className="p-3 font-semibold">{l.gym_name}<div className="text-sm font-normal text-muted">{l.city}</div></td>
              <td className="p-3">{l.name}<div className="text-sm text-muted">{l.phone}{l.email ? `, ${l.email}` : ""}</div></td>
              <td className="p-3">{l.members ?? "—"}</td>
              <td className="max-w-xs p-3 text-[15px]">{l.message ?? "—"}</td>
              <td className="p-3">
                <div className="flex items-center gap-2">
                  <Badge tone={LEAD_TONE[l.status]}>{l.status}</Badge>
                  <Select className="h-8 w-28" value={l.status} onChange={(e) => setStatus(l, e.target.value)} aria-label={`Status for ${l.gym_name}`}>
                    <option value="new">New</option><option value="contacted">Contacted</option><option value="won">Won</option><option value="lost">Lost</option>
                  </Select>
                </div>
              </td>
            </tr>
          ))}
        </Table>
      ) : <div className="p-4 text-[15px] text-muted">No requests yet. They arrive from the website&apos;s contact page.</div>}
    </Card>
  );
}

const PRICES: Record<string, number> = { basic: 299, pro: 599 };

/** Record a gym's UPI payment to GymFlow; the plan runs to the end of the months paid. */
function RecordSubscription({ gym, onDone, onError }: { gym: GymStats; onDone: (notice?: string) => void; onError: (m: string) => void }) {
  const [form, setForm] = useState({ tier: gym.subscription_tier === "pro" ? "pro" : "basic", months: "1", amount: "299", reference: "", paid_on: new Date().toLocaleDateString("en-CA") });
  const setPlan = (tier: string, months: string) => setForm({ ...form, tier, months, amount: String(PRICES[tier] * (Number(months) || 1)) });

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    try {
      const row = await post<{ valid_until: string }>(`/gyms/${gym.id}/subscription`, { ...form, months: Number(form.months), reference: form.reference || null });
      onDone(`${gym.name} is on ${form.tier} until ${row.valid_until}.`);
    } catch (e) {
      onError(errorText(e));
    }
  }

  return (
    <Card className="mb-4 p-4">
      <div className="mb-3 flex items-center justify-between">
        <div className="font-bold">Subscription payment from {gym.name}</div>
        <Button variant="ghost" onClick={() => onDone()}><X size={16} />Close</Button>
      </div>
      <form onSubmit={submit} className="grid gap-3 sm:grid-cols-2 lg:grid-cols-6 lg:items-end">
        <Field label="Plan"><Select value={form.tier} onChange={(e) => setPlan(e.target.value, form.months)}><option value="basic">Basic ₹299</option><option value="pro">Pro ₹599</option></Select></Field>
        <Field label="Months"><Input type="number" min={1} max={24} required value={form.months} onChange={(e) => setPlan(form.tier, e.target.value)} /></Field>
        <Field label="Amount (₹)"><Input type="number" min={0} step="0.01" required value={form.amount} onChange={(e) => setForm({ ...form, amount: e.target.value })} /></Field>
        <Field label="UPI reference"><Input value={form.reference} onChange={(e) => setForm({ ...form, reference: e.target.value })} placeholder="Stops double entry" /></Field>
        <Field label="Paid on"><Input type="date" required value={form.paid_on} onChange={(e) => setForm({ ...form, paid_on: e.target.value })} /></Field>
        <Button type="submit"><IndianRupee size={16} />Record</Button>
      </form>
    </Card>
  );
}
