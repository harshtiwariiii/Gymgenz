"use client";

import { useEffect, useState } from "react";
import { Download } from "lucide-react";
import { api, downloadFile } from "@/lib/api";
import { calendarDay } from "@/lib/home";
import { useI18n, useWords } from "@/lib/i18n";
import type { DashboardSummary, MoneyReport } from "@/lib/types";
import { inr, num } from "@/lib/types";
import { List, ListRow, Loading } from "@/components/list";
import { METHODS, useMoneyWords } from "@/components/money";
import { MoneyChart } from "@/components/money-chart";
import { Button, Card, Chips, ErrorBox, PageHeader, SectionTitle, Table, errorText } from "@/components/ui";

const words = {
  en: {
    money: "Money received", six: "6 months", twelve: "12 months", span: "How far back", none: "No payments in these months yet.", vs: "{amount} more than {month}", less: "{amount} less than {month}", same: "Same as {month}",
    month: "Month", total: "Total", joined: "New members", due: "Still to collect", active: "Active members", quiet: "Not seen in 14 days", plans: "Plans people buy", plansText: "Members on each plan today, and sales in the last 90 days.", on: "{n} on it now", sold: "{n} sold", csv: "Members (Excel)", payCsv: "Payments (Excel)",
    note: "Cancelled entries are left out. Returned money comes off the month it was given back. This month counts up to today.",
  },
  hi: {
    money: "कितने पैसे आए", six: "6 महीने", twelve: "12 महीने", span: "कितने पुराने", none: "इन महीनों में अभी कोई भुगतान नहीं।", vs: "{month} से {amount} ज़्यादा", less: "{month} से {amount} कम", same: "{month} के बराबर",
    month: "महीना", total: "कुल", joined: "नए सदस्य", due: "अभी लेने बाकी", active: "एक्टिव सदस्य", quiet: "14 दिन से नहीं दिखे", plans: "कौन सा प्लान बिकता है", plansText: "आज हर प्लान पर कितने सदस्य हैं, और पिछले 90 दिन की बिक्री।", on: "अभी {n} सदस्य", sold: "{n} बिके", csv: "सदस्य (Excel)", payCsv: "भुगतान (Excel)",
    note: "रद्द एंट्री इसमें नहीं हैं। लौटाए गए पैसे उसी महीने में घटते हैं जिसमें लौटाए गए। इस महीने का हिसाब आज तक का है।",
  },
};

export default function ReportsPage() {
  const { t, lang } = useI18n();
  const w = useWords(words);
  const m = useMoneyWords();
  const [span, setSpan] = useState<"6" | "12">("6");
  const [report, setReport] = useState<MoneyReport | null>(null);
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [error, setError] = useState("");
  const fail = (e: unknown) => setError(errorText(e));
  useEffect(() => { api<MoneyReport>(`/reports/money?months=${span}`).then(setReport).catch(fail); }, [span]);
  useEffect(() => { api<DashboardSummary>("/dashboard/summary").then(setSummary).catch(fail); }, []);

  const monthName = (month: string) => calendarDay(`${month}-01`).toLocaleDateString(lang === "hi" ? "hi-IN" : "en-IN", { month: "short", year: "numeric" });
  const any = report?.months.some((x) => Object.keys(x.by_method).length > 0);
  // The running month is not over, so the two full months before it are compared.
  const [before, last] = report ? report.months.slice(-3, -1) : [];
  const change = before && last ? num(last.total) - num(before.total) : 0;
  const facts = summary ? [[w("due"), inr(summary.dues_outstanding)], [w("active"), String(summary.active_members)], [w("quiet"), String(summary.inactive_members)]] : [];

  return (
    <section>
      <PageHeader title={t("reports.title")} sub={t("reports.sub")} action={(
        <div className="flex flex-wrap gap-2">
          <Button variant="ghost" onClick={() => downloadFile(`/reports/payments.csv?months=${span}`, "gymflow-payments.csv").catch(fail)}><Download size={16} aria-hidden />{w("payCsv")}</Button>
          <Button variant="ghost" onClick={() => downloadFile("/reports/members.csv", "gymflow-members.csv").catch(fail)}><Download size={16} aria-hidden />{w("csv")}</Button>
        </div>
      )} />
      <ErrorBox message={error} />
      <div className="grid items-start gap-4 xl:grid-cols-[1fr_400px]">
        <Card className="p-4 sm:p-5">
          <SectionTitle className="mb-3 flex-wrap" side={<Chips label={w("span")} value={span} onChange={setSpan} options={[{ value: "6", label: w("six") }, { value: "12", label: w("twelve") }]} />}>{w("money")}</SectionTitle>
          {!report ? <Loading rows={5} /> : !any ? <p className="text-[15px] text-soft">{w("none")}</p> : (
            <>
              <MoneyChart key={span} months={report.months} label={w("money")} />
              {before && last && num(before.total) > 0 ? (
                <p className="mt-4 text-[17px] font-semibold leading-6">{monthName(last.month)}: {change === 0 ? w("same", { month: monthName(before.month) }) : w(change > 0 ? "vs" : "less", { amount: inr(Math.abs(change)), month: monthName(before.month) })}</p>
              ) : null}
              <div className="-mx-4 mt-3 sm:-mx-5">
                <Table head={[w("month"), ...METHODS.map((k) => m(k)), w("total"), w("joined")]} minWidth={560}>
                  {[...report.months].reverse().map((x) => (
                    <tr key={x.month} className="border-t border-border tabular-nums">
                      <td className="p-3">{monthName(x.month)}</td>
                      {METHODS.map((k) => <td key={k} className="p-3 text-soft">{num(x.by_method[k]) ? inr(x.by_method[k]) : "0"}</td>)}
                      <td className="p-3 font-bold">{inr(x.total)}</td><td className="p-3">{x.joined}</td>
                    </tr>
                  ))}
                </Table>
              </div>
              <p className="mt-2 text-sm leading-[18px] text-muted">{w("note")}</p>
            </>
          )}
        </Card>
        <div className="space-y-4">
          <Card className="px-4 py-2">
            {summary ? <dl className="divide-y divide-border">{facts.map(([label, value]) => <div key={label} className="flex items-center justify-between gap-4 py-3"><dt className="text-[15px] leading-5 text-soft">{label}</dt><dd className="text-2xl font-extrabold tabular-nums">{value}</dd></div>)}</dl> : <Loading />}
          </Card>
          <Card className="px-4 pb-2 pt-4">
            <SectionTitle>{w("plans")}</SectionTitle>
            <p className="text-[15px] leading-5 text-soft">{w("plansText")}</p>
            {report ? <List className="mt-1">{report.plans.map((p) => <ListRow key={p.plan_id} title={p.name} sub={w("on", { n: p.active_members })} side={<span className="text-lg font-bold tabular-nums">{w("sold", { n: p.sold_90_days })}</span>} />)}</List> : <Loading />}
          </Card>
        </div>
      </div>
    </section>
  );
}
