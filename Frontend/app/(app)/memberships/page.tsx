"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Card } from "@/components/ui";

type Plan = { id: string; name: string; duration_months: number; price: number; is_active: boolean };
type Membership = { id: string; member_id: string; plan_id: string; start_date: string; expiry_date: string; status: string };

export default function MembershipsPage() {
  const [plans, setPlans] = useState<Plan[]>([]);
  const [memberships, setMemberships] = useState<Membership[]>([]);
  useEffect(() => {
    api<Plan[]>("/membership-plans").then(setPlans).catch(console.error);
    api<Membership[]>("/memberships").then(setMemberships).catch(console.error);
  }, []);
  return (
    <section>
      <h1 className="text-2xl font-bold">Memberships</h1>
      <p className="mb-5 text-sm text-muted">Plans, expiry windows, and renewal readiness.</p>
      <div className="grid gap-4 lg:grid-cols-4">{plans.map((p) => <Card key={p.id} className="p-4"><div className="font-bold">{p.name}</div><div className="mt-2 text-2xl font-bold">₹{Number(p.price).toLocaleString()}</div><div className="text-sm text-muted">{p.duration_months} month duration</div></Card>)}</div>
      <Card className="mt-5 overflow-hidden"><table className="w-full text-left text-sm"><thead className="bg-slate-50 text-xs uppercase text-muted"><tr><th className="p-3">Member</th><th className="p-3">Plan</th><th className="p-3">Start</th><th className="p-3">Expiry</th><th className="p-3">Status</th></tr></thead><tbody>{memberships.map((m) => <tr key={m.id} className="border-t border-border"><td className="p-3 font-mono text-xs">{m.member_id.slice(0, 8)}</td><td className="p-3 font-mono text-xs">{m.plan_id.slice(0, 8)}</td><td className="p-3">{m.start_date}</td><td className="p-3">{m.expiry_date}</td><td className="p-3 font-semibold">{m.status}</td></tr>)}</tbody></table></Card>
    </section>
  );
}
