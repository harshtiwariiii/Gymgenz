"use client";

import { useEffect, useState } from "react";
import { api, patch } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { useSession } from "@/lib/session";
import type { Gym, Tier } from "@/lib/types";
import { Badge, Button, Card, ErrorBox, Field, Input, Notice, PageHeader, Select, errorText } from "@/components/ui";

const ZONES = ["Asia/Kolkata", "Asia/Kathmandu", "Asia/Dhaka", "Asia/Dubai", "Asia/Singapore", "Europe/London", "UTC"];

export default function SettingsPage() {
  const { t } = useI18n();
  const { reload } = useSession();
  const [gym, setGym] = useState<Gym | null>(null);
  const [tiers, setTiers] = useState<Tier[]>([]);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    api<Gym>("/gyms/me").then(setGym).catch((e) => setError(errorText(e)));
    api<Tier[]>("/gyms/tiers").then(setTiers).catch(() => undefined);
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
      <div className="grid gap-3 md:grid-cols-3">
        {tiers.map((tier) => (
          <Card key={tier.code} className={`p-4 ${tier.code === gym.subscription_tier ? "border-brand" : ""}`}>
            <div className="flex items-center justify-between"><div className="font-bold">{tier.name}</div>{tier.code === gym.subscription_tier ? <Badge tone="good">Current</Badge> : null}</div>
            <div className="mt-2 text-2xl font-bold">{tier.price_inr_per_month ? `₹${tier.price_inr_per_month}/mo` : "Free"}</div>
            <div className="text-sm text-muted">{tier.member_limit ? `Up to ${tier.member_limit} members` : "Unlimited members"}</div>
            <div className="mt-2 text-xs text-muted">{tier.features.map((f) => f.replaceAll("_", " ")).join(" · ")}</div>
          </Card>
        ))}
      </div>
      <p className="mt-2 text-xs text-muted">To change plan, contact GymFlow support. Online billing comes with Razorpay in a later release.</p>
    </section>
  );
}
