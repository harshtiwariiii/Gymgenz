"use client";

import { useEffect, useState } from "react";
import { BarChart3 } from "lucide-react";
import { api } from "@/lib/api";
import { Card } from "@/components/ui";

type Report = { summary: Record<string, number>; recommendations: string[] };

export default function ReportsPage() {
  const [report, setReport] = useState<Report | null>(null);
  useEffect(() => { api<Report>("/reports/business-overview").then(setReport).catch(console.error); }, []);
  return (
    <section>
      <h1 className="text-2xl font-bold">Reports</h1>
      <p className="mb-5 text-sm text-muted">Operational insights for renewals, inactivity, and revenue.</p>
      <Card className="p-5"><BarChart3 className="mb-4 text-brand" /><div className="grid gap-3 sm:grid-cols-3">{Object.entries(report?.summary || {}).map(([k, v]) => <div key={k} className="rounded-md border border-border p-3"><div className="text-xs font-bold uppercase text-muted">{k.replaceAll("_", " ")}</div><div className="mt-1 text-xl font-bold">{v}</div></div>)}</div></Card>
      <Card className="mt-4 p-5"><h2 className="font-bold">Recommended actions</h2><ul className="mt-3 list-disc space-y-2 pl-5 text-sm text-muted">{(report?.recommendations || []).map((item) => <li key={item}>{item}</li>)}</ul></Card>
    </section>
  );
}
