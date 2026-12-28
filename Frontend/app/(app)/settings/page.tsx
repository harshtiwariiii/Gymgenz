"use client";

import { useCallback, useEffect, useState } from "react";
import { Check, Sparkles, UserPlus } from "lucide-react";
import { api, patch, post } from "@/lib/api";
import { activityName } from "@/lib/activity";
import { clock, dayOf } from "@/lib/home";
import { useTr } from "@/lib/hindi";
import { useI18n, useWords } from "@/lib/i18n";
import { useSession } from "@/lib/session";
import type { AuditEntry, Gym, StaffUser, Subscription, Tier } from "@/lib/types";
import { Avatar } from "@/components/avatar";
import { List, ListRow, Loading } from "@/components/list";
import { PasswordInput } from "@/components/password-input";
import { Badge, Button, Card, ErrorBox, Field, Input, Notice, PageHeader, SectionTitle, Select, errorText } from "@/components/ui";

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

const words = {
  en: {
    person: "Name", name: "Gym name", mobile: "Mobile", address: "Address", city: "City", zone: "Time zone", language: "Language for members and staff", upi: "UPI id for payments", upiHint: "Members pay this id from their app. Like yourgym@okaxis.", gstin: "GSTIN (leave empty if not registered)",
    gst: "GST rate (%)", prices: "Plan prices", incl: "Include GST (₹999 = ₹846.61 + GST)", excl: "GST added on top (₹999 + GST)", block: "Stop check-in when a plan has ended or is on hold. Otherwise the desk only sees a warning.", saved: "Saved.",
    staff: "Staff logins", staffText: "{n} working logins. When someone leaves, switch their login off: they are signed out at once.", add: "Add staff", email: "Email", first: "First password (8+ characters)", role: "Role", reception: "Front desk", trainer: "Trainer", create: "Create login", cancel: "Cancel",
    created: "{name} can sign in as {email}. Tell them the password in person.", newPass: "New password", newFor: "New password for {name}", set: "Set password", setDone: "New password set for {name}. Tell them in person.", off: "Switch off", on: "Switch on", isOff: "Off", offDone: "{name} is signed out and can't sign in.", onDone: "{name} can sign in again.",
    roleDone: "The role of {name} is changed.", noStaff: "No staff logins yet.", log: "Activity log", logText: "Who added or changed members, payments and settings. Newest first.", system: "GymFlow", logEmpty: "Nothing yet.", more: "Show more",
  },
  hi: {
    person: "नाम", name: "जिम का नाम", mobile: "मोबाइल", address: "पता", city: "शहर", zone: "टाइम ज़ोन", language: "सदस्यों और स्टाफ की भाषा", upi: "पैसे लेने की UPI ID", upiHint: "सदस्य अपने ऐप से इसी ID पर पैसे देते हैं। जैसे yourgym@okaxis.", gstin: "GSTIN (रजिस्टर नहीं है तो खाली छोड़ें)",
    gst: "GST दर (%)", prices: "प्लान के दाम", incl: "GST शामिल है (₹999 = ₹846.61 + GST)", excl: "GST ऊपर से (₹999 + GST)", block: "प्लान खत्म या रुका हो तो चेक-इन रोकें। नहीं तो डेस्क को सिर्फ़ चेतावनी दिखेगी।", saved: "सेव हो गया।",
    staff: "स्टाफ के लॉगिन", staffText: "{n} चालू लॉगिन। कोई काम छोड़े तो उनका लॉगिन बंद करें, वे तुरंत लॉगआउट हो जाएँगे।", add: "स्टाफ जोड़ें", email: "ईमेल", first: "पहला पासवर्ड (8+ अक्षर)", role: "काम", reception: "रिसेप्शन", trainer: "ट्रेनर", create: "लॉगिन बनाएँ", cancel: "रद्द करें",
    created: "{name} अब {email} से लॉगिन कर सकते हैं। पासवर्ड उन्हें सामने बताएँ।", newPass: "नया पासवर्ड", newFor: "{name} का नया पासवर्ड", set: "पासवर्ड सेट करें", setDone: "{name} का नया पासवर्ड सेट हो गया। उन्हें सामने बताएँ।", off: "बंद करें", on: "चालू करें", isOff: "बंद", offDone: "{name} लॉगआउट हो गए और अब लॉगिन नहीं कर सकते।", onDone: "{name} फिर लॉगिन कर सकते हैं।",
    roleDone: "{name} का काम बदल दिया।", noStaff: "अभी कोई स्टाफ लॉगिन नहीं है।", log: "एक्टिविटी लॉग", logText: "किसने सदस्य, भुगतान या सेटिंग जोड़ी या बदली। नया सबसे ऊपर।", system: "GymFlow", logEmpty: "अभी कुछ नहीं है।", more: "और देखें",
  },
};

const usage = (used: number, limit: number | null) => (limit === null ? `${used} (no limit)` : `${used} of ${limit}`);

const ZONES = ["Asia/Kolkata", "Asia/Kathmandu", "Asia/Dhaka", "Asia/Dubai", "Asia/Singapore", "Europe/London", "UTC"];

export default function SettingsPage() {
  const { t, lang } = useI18n();
  const w = useWords(words);
  const { reload, user } = useSession();
  const [logCount, setLogCount] = useState(10);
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
      setNotice(w("saved"));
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
          <Field label={w("name")}><Input value={gym.name} onChange={(e) => setGym({ ...gym, name: e.target.value })} /></Field>
          <Field label={w("mobile")}><Input value={gym.mobile} onChange={(e) => setGym({ ...gym, mobile: e.target.value })} /></Field>
          <Field label={w("address")}><Input value={gym.address ?? ""} onChange={(e) => setGym({ ...gym, address: e.target.value })} /></Field>
          <Field label={w("city")}><Input value={gym.city ?? ""} onChange={(e) => setGym({ ...gym, city: e.target.value })} /></Field>
          <Field label={w("zone")}><Select value={gym.timezone} onChange={(e) => setGym({ ...gym, timezone: e.target.value })}>{ZONES.map((z) => <option key={z}>{z}</option>)}</Select></Field>
          <Field label={w("language")}><Select value={gym.language} onChange={(e) => setGym({ ...gym, language: e.target.value as "en" | "hi" })}><option value="en">English</option><option value="hi">हिंदी (Hindi)</option></Select></Field>
          <Field label={w("upi")} hint={w("upiHint")}><Input value={gym.upi_id ?? ""} onChange={(e) => setGym({ ...gym, upi_id: e.target.value })} /></Field>
          <Field label={w("gstin")}>
            <Input value={gym.gstin ?? ""} maxLength={15} placeholder="09ABCDE1234F1Z5" onChange={(e) => setGym({ ...gym, gstin: e.target.value })} />
          </Field>
          {gym.gstin ? (
            <>
              <Field label={w("gst")}><Input type="number" min={0} max={28} step="0.01" value={gym.gst_rate} onChange={(e) => setGym({ ...gym, gst_rate: e.target.value })} /></Field>
              <Field label={w("prices")}>
                <Select value={gym.prices_include_gst ? "incl" : "excl"} onChange={(e) => setGym({ ...gym, prices_include_gst: e.target.value === "incl" })}>
                  <option value="incl">{w("incl")}</option>
                  <option value="excl">{w("excl")}</option>
                </Select>
              </Field>
            </>
          ) : null}
          <label className="flex min-h-11 items-center gap-3 text-[15px] font-medium leading-5 sm:col-span-2">
            <input type="checkbox" className="size-5 flex-none" checked={gym.block_expired_checkin} onChange={(e) => setGym({ ...gym, block_expired_checkin: e.target.checked })} />
            {w("block")}
          </label>
          <div className="flex items-end"><Button type="submit">{t("save")}</Button></div>
        </form>
      </Card>
      <StaffLogins onError={setError} onNotice={setNotice} />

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
          <div className="mt-2 text-[15px] text-muted">Members: {usage(sub.member_count, sub.member_limit)}, Staff logins: {usage(sub.staff_count, sub.staff_limit)}</div>
          <div className="mt-1 text-sm text-muted">Included now: {sub.features.map((f) => FEATURE_LABELS[f] ?? f).join(", ")}</div>
        </Card>
      ) : null}
      <div className="grid gap-3 md:grid-cols-3">
        {tiers.map((tier) => (
          <Card key={tier.code} className={`p-4 ${tier.code === gym.subscription_tier ? "border-ember" : ""}`}>
            <div className="flex items-center justify-between"><div className="font-bold">{tier.name}</div>{tier.code === gym.subscription_tier ? <Badge tone="good">Current</Badge> : null}</div>
            <div className="mt-2 text-2xl font-bold">{tier.price_inr_per_month ? `₹${tier.price_inr_per_month}/mo` : "Free"}</div>
            <div className="text-[15px] text-muted">
              {tier.member_limit ? `Up to ${tier.member_limit} members` : "Unlimited members"}, {tier.staff_limit === null ? "unlimited staff" : `${tier.staff_limit} staff login${tier.staff_limit > 1 ? "s" : ""}`}
            </div>
            <div className="mt-2 text-sm text-muted">{tier.features.map((f) => FEATURE_LABELS[f] ?? f).join(", ")}</div>
            {sub?.pay_links[tier.code] ? (
              <a className="mt-3 inline-flex h-9 items-center rounded-xl bg-brand px-3 text-[15px] font-semibold text-brand-ink hover:bg-brand-hover" href={sub.pay_links[tier.code]}>
                Pay ₹{tier.price_inr_per_month} for 1 month by UPI
              </a>
            ) : null}
          </Card>
        ))}
      </div>
      <p className="mt-2 text-sm text-muted">
        After paying by UPI, send the UPI reference number to GymFlow support on WhatsApp. Your plan is extended for the months you paid, usually the same day.
      </p>
      </>) : null}

      <Card className="mt-4 px-4 pb-2 pt-4">
        <SectionTitle>{w("log")}</SectionTitle>
        <p className="text-[15px] leading-5 text-soft">{w("logText")}</p>
        {audit.length === 0 ? <p className="py-3 text-[15px] text-muted">{w("logEmpty")}</p> : (
          <List className="mt-1">
            {audit.slice(0, logCount).map((a) => (
              <ListRow key={a.id} title={activityName(a.action, lang)} sub={<>{a.detail ? <span className="block break-words">{a.detail}</span> : null}{a.actor_name ?? w("system")}</>}
                side={a.created_at ? <span className="text-muted">{dayOf(a.created_at, lang, user?.gym?.timezone)}, {clock(a.created_at, lang, user?.gym?.timezone)}</span> : null} />
            ))}
          </List>
        )}
        {audit.length > logCount ? <Button variant="ghost" className="mb-2 w-full" onClick={() => setLogCount(50)}>{w("more")}</Button> : null}
      </Card>
    </section>
  );
}

/** During the pilot: no plans or prices, just what is included and how big the gym is. */
function PilotPlan({ sub }: { sub: Subscription }) {
  const tr = useTr();
  return (
    <Card className="mt-6 overflow-hidden border-ember/30">
      <div className="flex flex-wrap items-center gap-3 border-b border-border bg-ember/[0.06] px-4 py-3">
        <Sparkles size={18} className="text-ember-text" aria-hidden />
        <div className="font-bold text-ink">{tr("Pilot gym: everything included, free")}</div>
        <Badge tone="good">{tr("No limits")}</Badge>
      </div>
      <div className="p-4">
        <div className="text-[15px] text-muted">{tr("{members} members, {staff} staff logins.", { members: sub.member_count, staff: sub.staff_count })} {tr("Thank you for testing GymFlow with us; tell us anything that should work better.")}</div>
        <ul className="mt-3 grid gap-1.5 text-[15px] text-soft sm:grid-cols-2 lg:grid-cols-4">
          {sub.features.map((f) => <li key={f} className="flex items-center gap-2"><Check size={15} className="text-ember-text" aria-hidden />{tr(FEATURE_LABELS[f] ?? f)}</li>)}
        </ul>
      </div>
    </Card>
  );
}

const blankStaff = { name: "", email: "", password: "", role: "receptionist" };

/** Receptionist and trainer logins. Switching one off or setting a new password signs that person out at once. */
function StaffLogins({ onError, onNotice }: { onError: (m: string) => void; onNotice: (m: string) => void }) {
  const { t } = useI18n();
  const w = useWords(words);
  const [staff, setStaff] = useState<StaffUser[] | null>(null);
  const [form, setForm] = useState<typeof blankStaff | null>(null);
  const [resetFor, setResetFor] = useState<StaffUser | null>(null);
  const [password, setPassword] = useState("");
  const load = useCallback(() => api<StaffUser[]>("/users").then((u) => setStaff(u.filter((x) => x.role.name !== "gym_owner"))).catch((e) => onError(errorText(e))), [onError]);
  useEffect(() => { load(); }, [load]);

  async function run(action: () => Promise<unknown>, message: string): Promise<boolean> {
    try {
      await action();
      onError("");
      onNotice(message);
      load();
      return true;
    } catch (e) {
      onError(errorText(e));
      window.scrollTo({ top: 0, behavior: "smooth" });
      return false;
    }
  }

  return (
    <Card className="mt-4 px-4 pb-2 pt-4">
      <SectionTitle side={<Button variant="ghost" aria-expanded={!!form} onClick={() => setForm(form ? null : blankStaff)}><UserPlus size={16} aria-hidden />{w("add")}</Button>}>{w("staff")}</SectionTitle>
      <p className="mt-1 text-[15px] leading-5 text-soft">{w("staffText", { n: staff?.filter((x) => x.is_active).length ?? 0 })}</p>
      {form ? (
        <form className="mt-3 rounded-2xl bg-canvas p-4" onSubmit={async (e) => { e.preventDefault(); if (await run(() => post("/users", form), w("created", { name: form.name, email: form.email }))) setForm(null); }}>
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label={w("person")}><Input required maxLength={140} autoComplete="off" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} /></Field>
            <Field label={w("role")}><Select value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })}><option value="receptionist">{w("reception")}</option><option value="trainer">{w("trainer")}</option></Select></Field>
            <Field label={w("email")}><Input type="email" required autoComplete="off" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} /></Field>
            <Field label={w("first")}><PasswordInput required minLength={8} maxLength={128} autoComplete="new-password" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} /></Field>
          </div>
          <div className="mt-3 flex flex-wrap gap-2"><Button type="submit">{w("create")}</Button><Button type="button" variant="ghost" onClick={() => setForm(null)}>{w("cancel")}</Button></div>
        </form>
      ) : null}
      {staff === null ? <Loading rows={2} /> : staff.length === 0 ? <p className="py-3 text-[15px] text-muted">{w("noStaff")}</p> : (
        <List className="mt-1">
          {staff.map((s) => (
            <ListRow key={s.id} lead={<Avatar name={s.name} size={44} />} title={s.name} sub={s.email} side={s.is_active ? null : <Badge tone="warn">{w("isOff")}</Badge>}
              actions={
                <>
                  <Select className="h-11 w-36 max-sm:w-full" value={s.role.name} aria-label={`${w("role")}: ${s.name}`} onChange={(e) => run(() => patch(`/users/${s.id}`, { role: e.target.value }), w("roleDone", { name: s.name }))}>
                    <option value="receptionist">{w("reception")}</option><option value="trainer">{w("trainer")}</option>
                  </Select>
                  <Button variant="ghost" className="max-sm:flex-1" onClick={() => { setResetFor(resetFor?.id === s.id ? null : s); setPassword(""); }}>{w("newPass")}</Button>
                  <Button variant={s.is_active ? "danger" : "ghost"} className="max-sm:flex-1" onClick={() => run(() => patch(`/users/${s.id}`, { is_active: !s.is_active }), w(s.is_active ? "offDone" : "onDone", { name: s.name }))}>{s.is_active ? w("off") : w("on")}</Button>
                </>
              }
            >
              {resetFor?.id === s.id ? (
                <form className="mt-3 rounded-2xl bg-canvas p-4" onSubmit={async (e) => { e.preventDefault(); if (await run(() => patch(`/users/${s.id}`, { password }), w("setDone", { name: s.name }))) { setResetFor(null); setPassword(""); } }}>
                  <Field label={w("newFor", { name: s.name })}><PasswordInput required minLength={8} maxLength={128} autoComplete="new-password" value={password} onChange={(e) => setPassword(e.target.value)} /></Field>
                  <div className="mt-3 flex flex-wrap gap-2"><Button type="submit">{w("set")}</Button><Button type="button" variant="ghost" onClick={() => setResetFor(null)}>{w("cancel")}</Button></div>
                </form>
              ) : null}
            </ListRow>
          ))}
        </List>
      )}
    </Card>
  );
}
