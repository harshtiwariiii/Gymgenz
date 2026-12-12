"use client";

import { useEffect, useState } from "react";
import { api, patch } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { useSession } from "@/lib/session";
import type { AuditEntry, Gym, Subscription, Tier } from "@/lib/types";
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
      const { name, mobile, address, city, timezone, language, upi_id } = gym;
      setGym(await patch<Gym>("/gyms/me", { name, mobile, address, city, timezone, language, upi_id: upi_id || null }));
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
          <div className="flex items-end"><Button type="submit">{t("save")}</Button></div>
        </form>
      </Card>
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
          <Card key={tier.code} className={`p-4 ${tier.code === gym.subscription_tier ? "border-brand" : ""}`}>
            <div className="flex items-center justify-between"><div className="font-bold">{tier.name}</div>{tier.code === gym.subscription_tier ? <Badge tone="good">Current</Badge> : null}</div>
            <div className="mt-2 text-2xl font-bold">{tier.price_inr_per_month ? `₹${tier.price_inr_per_month}/mo` : "Free"}</div>
            <div className="text-sm text-muted">
              {tier.member_limit ? `Up to ${tier.member_limit} members` : "Unlimited members"} · {tier.staff_limit === null ? "unlimited staff" : `${tier.staff_limit} staff login${tier.staff_limit > 1 ? "s" : ""}`}
            </div>
            <div className="mt-2 text-xs text-muted">{tier.features.map((f) => FEATURE_LABELS[f] ?? f).join(" · ")}</div>
            {sub?.pay_links[tier.code] ? (
              <a className="mt-3 inline-flex h-9 items-center rounded-md bg-brand px-3 text-sm font-semibold text-white" href={sub.pay_links[tier.code]}>
                Pay ₹{tier.price_inr_per_month} for 1 month by UPI
              </a>
            ) : null}
          </Card>
        ))}
      </div>
      <p className="mt-2 text-xs text-muted">
        After paying by UPI, send the UPI reference number to GymFlow support on WhatsApp. Your plan is extended for the months you paid, usually the same day.
      </p>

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
      </Card>
    </section>
  );
}
