"use client";

import { useCallback, useEffect, useState } from "react";
import { Check, Sparkles, UserPlus } from "lucide-react";
import { api, patch, post } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { useSession } from "@/lib/session";
import type { AuditEntry, Gym, StaffUser, Subscription, Tier } from "@/lib/types";
import { Badge, Button, Card, ErrorBox, Field, Input, Notice, PageHeader, Select, Table, errorText } from "@/components/ui";

const FEATURE_LABELS: Record<string, string> = {
  members: "Members",
  attendance: "QR attendance",
  payments: "Payments",
  nutrition: "Calorie tracker",
  strength: "Strength tracker",
  whatsapp_reminders: "WhatsApp reminders",
  upi_links: "UPI payment links",
  reports_export: "CSV export"
};

const usage = (used: number, limit: number | null) => (limit === null ? `${used} (no limit)` : `${used} of ${limit}`);

const ZONES = ["Asia/Kolkata", "Asia/Kathmandu", "Asia/Dhaka", "Asia/Dubai", "Asia/Singapore", "Europe/London", "UTC"];

export default function SettingsPage() {
  const { t } = useI18n();
  const { reload } = useSession();
  const [gym, setGym] = useState<Gym | null>(null);
  const [tiers, setTiers] = useState<Tier[]>([]);
  const [sub, setSub] = useState<Subscription | null>(null);
  const [audit, setAudit] = useState<AuditEntry[]>([]);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    api<Gym>("/gyms/me").then(setGym).catch((e) => setError(errorText(e)));
    api<Tier[]>("/gyms/tiers").then(setTiers).catch(() => undefined);
    api<Subscription>("/gyms/me/subscription").then(setSub).catch(() => undefined);
    api<AuditEntry[]>("/audit?limit=50").then(setAudit).catch(() => undefined);
  }, []);

  async function save(event: React.FormEvent) {
    event.preventDefault();
    if (!gym) return;
    try {
      const { name, mobile, address, city, timezone, language, upi_id, gstin, gst_rate, prices_include_gst, block_expired_checkin } = gym;
      setGym(await patch<Gym>("/gyms/me", {
        name, mobile, address, city, timezone, language, upi_id: upi_id || null,
        gstin: gstin ? gstin.trim().toUpperCase() : null, gst_rate, prices_include_gst, block_expired_checkin
      }));
      setNotice("Saved.");
      reload();
    } catch (e) {
      setError(errorText(e));
    }
  }

  if (!gym) return <ErrorBox message={error} />;
  return (
    <section>
      <PageHeader title={t("settings.title")} sub={t("settings.sub")} />
      <ErrorBox message={error} />
      <Notice message={notice} />
      <Card className="p-4">
        <form onSubmit={save} className="grid gap-3 sm:grid-cols-2">
          <Field label="Gym name"><Input value={gym.name} onChange={(e) => setGym({ ...gym, name: e.target.value })} /></Field>
          <Field label="Mobile"><Input value={gym.mobile} onChange={(e) => setGym({ ...gym, mobile: e.target.value })} /></Field>
          <Field label="Address"><Input value={gym.address ?? ""} onChange={(e) => setGym({ ...gym, address: e.target.value })} /></Field>
          <Field label="City"><Input value={gym.city ?? ""} onChange={(e) => setGym({ ...gym, city: e.target.value })} /></Field>
          <Field label="Timezone"><Select value={gym.timezone} onChange={(e) => setGym({ ...gym, timezone: e.target.value })}>{ZONES.map((z) => <option key={z}>{z}</option>)}</Select></Field>
          <Field label="Default language"><Select value={gym.language} onChange={(e) => setGym({ ...gym, language: e.target.value as "en" | "hi" })}><option value="en">English</option><option value="hi">हिंदी (Hindi)</option></Select></Field>
          <Field label="UPI id for payments (e.g. yourgym@okaxis)"><Input value={gym.upi_id ?? ""} onChange={(e) => setGym({ ...gym, upi_id: e.target.value })} /></Field>
          <Field label="GSTIN (leave empty if not registered)">
            <Input value={gym.gstin ?? ""} maxLength={15} placeholder="09ABCDE1234F1Z5" onChange={(e) => setGym({ ...gym, gstin: e.target.value })} />
          </Field>
          {gym.gstin ? (
            <>
              <Field label="GST rate (%)"><Input type="number" min={0} max={28} step="0.01" value={gym.gst_rate} onChange={(e) => setGym({ ...gym, gst_rate: e.target.value })} /></Field>
              <Field label="Plan prices">
                <Select value={gym.prices_include_gst ? "incl" : "excl"} onChange={(e) => setGym({ ...gym, prices_include_gst: e.target.value === "incl" })}>
                  <option value="incl">Include GST (₹999 = ₹846.61 + GST)</option>
                  <option value="excl">GST added on top (₹999 + GST)</option>
                </Select>
              </Field>
            </>
          ) : null}
          <label className="flex items-center gap-2 text-sm font-medium text-zinc-300 sm:col-span-2">
            <input type="checkbox" checked={gym.block_expired_checkin} onChange={(e) => setGym({ ...gym, block_expired_checkin: e.target.checked })} />
            Refuse check-in when a membership has expired or is frozen (otherwise the desk sees a warning)
          </label>
          <div className="flex items-end"><Button type="submit">{t("save")}</Button></div>
        </form>
      </Card>
      <StaffLogins limit={sub?.staff_limit ?? null} onError={setError} onNotice={setNotice} />

      {sub && !sub.pricing_enabled ? <PilotPlan sub={sub} /> : null}
      {sub?.pricing_enabled ? (<>
      <h2 className="mb-3 mt-6 text-lg font-bold">Plan</h2>
      {sub ? (
        <Card className="mb-3 p-4">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-lg font-bold">{sub.tier_name}</span>
            {sub.effective_tier !== sub.tier ? <Badge tone="bad">Ended, Starter limits apply</Badge> : null}
            {sub.valid_until ? (
              <Badge tone={sub.days_left !== null && sub.days_left <= 7 ? "warn" : "good"}>
                {sub.days_left !== null && sub.days_left >= 0 ? `Paid until ${sub.valid_until} (${sub.days_left} days left)` : `Ended on ${sub.valid_until}`}
              </Badge>
            ) : null}
          </div>
          <div className="mt-2 text-sm text-muted">Members: {usage(sub.member_count, sub.member_limit)} · Staff logins: {usage(sub.staff_count, sub.staff_limit)}</div>
          <div className="mt-1 text-xs text-muted">Included now: {sub.features.map((f) => FEATURE_LABELS[f] ?? f).join(" · ")}</div>
        </Card>
      ) : null}
      <div className="grid gap-3 md:grid-cols-3">
        {tiers.map((tier) => (
          <Card key={tier.code} className={`p-4 ${tier.code === gym.subscription_tier ? "border-ember" : ""}`}>
            <div className="flex items-center justify-between"><div className="font-bold">{tier.name}</div>{tier.code === gym.subscription_tier ? <Badge tone="good">Current</Badge> : null}</div>
            <div className="mt-2 text-2xl font-bold">{tier.price_inr_per_month ? `₹${tier.price_inr_per_month}/mo` : "Free"}</div>
            <div className="text-sm text-muted">
              {tier.member_limit ? `Up to ${tier.member_limit} members` : "Unlimited members"} · {tier.staff_limit === null ? "unlimited staff" : `${tier.staff_limit} staff login${tier.staff_limit > 1 ? "s" : ""}`}
            </div>
            <div className="mt-2 text-xs text-muted">{tier.features.map((f) => FEATURE_LABELS[f] ?? f).join(" · ")}</div>
            {sub?.pay_links[tier.code] ? (
              <a className="mt-3 inline-flex h-9 items-center rounded-lg bg-brand px-3 text-sm font-semibold text-brand-ink hover:bg-brand-hover" href={sub.pay_links[tier.code]}>
                Pay ₹{tier.price_inr_per_month} for 1 month by UPI
              </a>
            ) : null}
          </Card>
        ))}
      </div>
      <p className="mt-2 text-xs text-muted">
        After paying by UPI, send the UPI reference number to GymFlow support on WhatsApp. Your plan is extended for the months you paid, usually the same day.
      </p>
      </>) : null}

      <h2 className="mb-3 mt-6 text-lg font-bold">Activity log</h2>
      <p className="mb-2 text-sm text-muted">Who added, changed or archived members, payments and settings. Newest first.</p>
      <Card className="overflow-hidden">
        <Table head={["When", "Who", "What", "Details"]} minWidth={720}>
          {audit.map((a) => (
            <tr key={a.id} className="border-t border-border">
              <td className="p-3 whitespace-nowrap text-xs">{a.created_at ? new Date(a.created_at).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" }) : "—"}</td>
              <td className="p-3 font-semibold">{a.actor_name ?? "System"}</td>
              <td className="p-3"><Badge>{a.action.replaceAll(".", " ")}</Badge></td>
              <td className="p-3 text-xs text-muted">{a.detail ?? ""}</td>
            </tr>
          ))}
        </Table>
        {audit.length ? null : <div className="border-t border-border p-4 text-sm text-muted">Nothing yet. Changes to members, payments and settings will show here.</div>}
      </Card>
    </section>
  );
}

/** During the pilot: no plans or prices, just what is included and how big the gym is. */
function PilotPlan({ sub }: { sub: Subscription }) {
  return (
    <Card className="mt-6 overflow-hidden border-ember/30">
      <div className="flex flex-wrap items-center gap-3 border-b border-border bg-ember/[0.06] px-4 py-3">
        <Sparkles size={18} className="text-ember-text" aria-hidden />
        <div className="font-bold text-ink">Pilot gym: everything included, free</div>
        <Badge tone="good">No limits</Badge>
      </div>
      <div className="p-4">
        <div className="text-sm text-muted">{sub.member_count} members · {sub.staff_count} staff logins. Thank you for testing GymFlow with us; tell us anything that should work better.</div>
        <ul className="mt-3 grid gap-1.5 text-sm text-zinc-300 sm:grid-cols-2 lg:grid-cols-4">
          {sub.features.map((f) => <li key={f} className="flex items-center gap-2"><Check size={15} className="text-ember-text" aria-hidden />{FEATURE_LABELS[f] ?? f}</li>)}
        </ul>
      </div>
    </Card>
  );
}

const blankStaff = { name: "", email: "", password: "", role: "receptionist" };

/** Receptionist and trainer logins. Switching one off or setting a new password signs that person out at once. */
function StaffLogins({ limit, onError, onNotice }: { limit: number | null; onError: (m: string) => void; onNotice: (m: string) => void }) {
  const [staff, setStaff] = useState<StaffUser[]>([]);
  const [form, setForm] = useState<typeof blankStaff | null>(null);
  const [resetFor, setResetFor] = useState<StaffUser | null>(null);
  const [password, setPassword] = useState("");
  const load = useCallback(() => api<StaffUser[]>("/users").then((u) => setStaff(u.filter((x) => x.role.name !== "gym_owner"))).catch((e) => onError(errorText(e))), [onError]);
  useEffect(() => { load(); }, [load]);

  async function run(action: () => Promise<unknown>, message: string): Promise<boolean> {
    try {
      await action();
      onNotice(message);
      load();
      return true;
    } catch (e) {
      onError(errorText(e));
      return false;
    }
  }

  const active = staff.filter((s) => s.is_active).length;
  return (
    <>
      <div className="mb-3 mt-6 flex flex-wrap items-end justify-between gap-2">
        <div>
          <h2 className="text-lg font-bold">Staff logins</h2>
          <p className="text-sm text-muted">{active} active{limit === null ? "" : ` of ${limit} on your plan`}. When someone leaves, switch their login off: they are signed out at once.</p>
        </div>
        <Button variant="ghost" onClick={() => setForm(form ? null : { ...blankStaff })}><UserPlus size={16} />Add staff</Button>
      </div>
      {form ? (
        <Card className="mb-3 p-4">
          <form
            className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5 lg:items-end"
            onSubmit={(e) => { e.preventDefault(); run(() => post("/users", form), `${form.name} can now sign in as ${form.email}.`).then((ok) => ok && setForm(null)); }}
          >
            <Field label="Name"><Input required minLength={2} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} /></Field>
            <Field label="Login email"><Input required type="email" autoComplete="off" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} /></Field>
            <Field label="First password"><Input required type="password" minLength={8} autoComplete="new-password" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} /></Field>
            <Field label="Role"><Select value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })}><option value="receptionist">Front desk</option><option value="trainer">Trainer</option></Select></Field>
            <Button type="submit">Create login</Button>
          </form>
        </Card>
      ) : null}
      {resetFor ? (
        <Card className="mb-3 flex flex-wrap items-end gap-2 p-4">
          <Field label={`New password for ${resetFor.name}`} className="min-w-56 flex-1"><Input type="password" minLength={8} autoComplete="new-password" value={password} onChange={(e) => setPassword(e.target.value)} /></Field>
          <Button disabled={password.length < 8} onClick={() => run(() => patch(`/users/${resetFor.id}`, { password }), `New password set for ${resetFor.name}. Tell them in person.`).then((ok) => { if (ok) { setResetFor(null); setPassword(""); } })}>Set password</Button>
          <Button variant="ghost" onClick={() => setResetFor(null)}>Cancel</Button>
        </Card>
      ) : null}
      <Card className="overflow-hidden">
        <Table head={["Name", "Email", "Role", "Login", ""]} minWidth={720}>
          {staff.map((s) => (
            <tr key={s.id} className="border-t border-border">
              <td className="p-3 font-semibold">{s.name}</td>
              <td className="p-3 text-xs">{s.email}</td>
              <td className="p-3">
                <Select className="h-8 w-36" value={s.role.name} aria-label={`Role for ${s.name}`} onChange={(e) => run(() => patch(`/users/${s.id}`, { role: e.target.value }), `${s.name} is now ${e.target.value === "trainer" ? "a trainer" : "front desk"}.`)}>
                  <option value="receptionist">Front desk</option><option value="trainer">Trainer</option>
                </Select>
              </td>
              <td className="p-3"><Badge tone={s.is_active ? "good" : "warn"}>{s.is_active ? "On" : "Off"}</Badge></td>
              <td className="p-3 text-right">
                <Button variant="ghost" className="mr-1 h-8 px-2 text-xs" onClick={() => setResetFor(s)}>New password</Button>
                <Button variant={s.is_active ? "danger" : "ghost"} className="h-8 px-2 text-xs" onClick={() => run(() => patch(`/users/${s.id}`, { is_active: !s.is_active }), s.is_active ? `${s.name} is signed out and can't sign in.` : `${s.name} can sign in again.`)}>
                  {s.is_active ? "Switch off" : "Switch on"}
                </Button>
              </td>
            </tr>
          ))}
        </Table>
      </Card>
    </>
  );
}
