"use client";

import { useCallback, useEffect, useState } from "react";
import { Plus } from "lucide-react";
import { api, patch, post } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import type { GymStats } from "@/lib/types";
import { Badge, Button, Card, ErrorBox, Field, Input, Notice, PageHeader, Select, Table, errorText } from "@/components/ui";

const blank = { name: "", owner_name: "", email: "", mobile: "", city: "", language: "hi", subscription_tier: "free", owner_email: "", owner_password: "" };

export default function AdminPage() {
  const { t } = useI18n();
  const [gyms, setGyms] = useState<GymStats[]>([]);
  const [form, setForm] = useState(blank);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const load = useCallback(() => api<GymStats[]>("/gyms?limit=200").then(setGyms).catch((e) => setError(errorText(e))), []);
  useEffect(() => { load(); }, [load]);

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
          <Field label="Gym email"><Input required type="email" value={form.email} onChange={set("email")} /></Field>
          <Field label="Gym mobile"><Input required value={form.mobile} onChange={set("mobile")} /></Field>
          <Field label="City"><Input value={form.city} onChange={set("city")} /></Field>
          <Field label="Language"><Select value={form.language} onChange={set("language")}><option value="hi">Hindi</option><option value="en">English</option></Select></Field>
          <Field label="Plan"><Select value={form.subscription_tier} onChange={set("subscription_tier")}><option value="free">Starter (free)</option><option value="basic">Basic ₹299</option><option value="pro">Pro ₹599</option></Select></Field>
          <Field label="Owner name"><Input required value={form.owner_name} onChange={set("owner_name")} /></Field>
          <Field label="Owner login email"><Input required type="email" value={form.owner_email} onChange={set("owner_email")} /></Field>
          <Field label="Owner first password"><Input required minLength={8} type="password" value={form.owner_password} onChange={set("owner_password")} /></Field>
          <div className="sm:col-span-2 lg:col-span-3"><Button type="submit"><Plus size={16} />Onboard gym</Button></div>
        </form>
      </Card>
      <Card className="overflow-hidden">
        <Table head={["Gym", "City", "Plan", "Members", "Active memberships", "Status", ""]} minWidth={820}>
          {gyms.map((g) => (
            <tr key={g.id} className="border-t border-border">
              <td className="p-3 font-semibold">{g.name}<div className="text-xs font-normal text-muted">{g.owner_name} · {g.mobile}</div></td>
              <td className="p-3">{g.city ?? "—"}</td>
              <td className="p-3">
                <Select className="h-8 w-28" value={g.subscription_tier} onChange={async (e) => { await patch(`/gyms/${g.id}/tier?tier=${e.target.value}`, {}).catch((err) => setError(errorText(err))); load(); }} aria-label={`Plan for ${g.name}`}>
                  <option value="free">Starter</option><option value="basic">Basic</option><option value="pro">Pro</option>
                </Select>
              </td>
              <td className="p-3">{g.member_count}</td>
              <td className="p-3">{g.active_memberships}</td>
              <td className="p-3"><Badge tone={g.status === "active" ? "good" : "bad"}>{g.status}</Badge></td>
              <td className="p-3 text-right">
                <Button variant={g.status === "active" ? "danger" : "ghost"} className="h-8 px-2 text-xs" onClick={async () => { await patch(`/gyms/${g.id}/status?status=${g.status === "active" ? "suspended" : "active"}`, {}).catch((err) => setError(errorText(err))); load(); }}>
                  {g.status === "active" ? "Suspend" : "Reactivate"}
                </Button>
              </td>
            </tr>
          ))}
        </Table>
      </Card>
    </section>
  );
}
