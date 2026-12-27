"use client";

import { useEffect, useState } from "react";
import { Download } from "lucide-react";
import { api, apiBlobUrl } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { useSession } from "@/lib/session";
import { Button, Card, ErrorBox, PageHeader, errorText } from "@/components/ui";

type Report = { summary: Record<string, number | string>; recommendations: string[] };

export default function ReportsPage() {
  const { t } = useI18n();
  const { user } = useSession();
  const [report, setReport] = useState<Report | null>(null);
  const [error, setError] = useState("");
  useEffect(() => { api<Report>("/reports/business-overview").then(setReport).catch((e) => setError(errorText(e))); }, []);

  async function download() {
    try {
      const url = await apiBlobUrl("/reports/members.csv");
      const a = document.createElement("a");
      a.href = url;
      a.download = "gymflow-members.csv";
      a.click();
      URL.revokeObjectURL(url);
    } catch (e) {
      setError(errorText(e));
    }
  }

  return (
    <section>
      <PageHeader title={t("reports.title")} sub={t("reports.sub")} action={user?.role.name === "gym_owner" ? <Button variant="ghost" onClick={download}><Download size={16} />Members CSV</Button> : null} />
      <ErrorBox message={error} />
      <Card className="p-5">
        <h2 className="font-bold">Do this today</h2>
        <ul className="mt-3 list-disc space-y-2 pl-5 text-sm text-ink">{(report?.recommendations || []).map((item) => <li key={item}>{item}</li>)}</ul>
      </Card>
      <Card className="mt-4 p-5">
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {Object.entries(report?.summary || {}).map(([k, v]) => (
            <div key={k} className="rounded-md border border-border p-3">
              <div className="text-xs font-bold uppercase text-muted">{k.replaceAll("_", " ")}</div>
              <div className="mt-1 text-xl font-bold">{v}</div>
            </div>
          ))}
        </div>
      </Card>
    </section>
  );
}
