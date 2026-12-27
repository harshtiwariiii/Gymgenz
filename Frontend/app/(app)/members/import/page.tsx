"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowLeft, Download } from "lucide-react";
import { api, post } from "@/lib/api";
import { shortDay } from "@/lib/home";
import { said } from "@/lib/api-hindi";
import { useI18n, useWords } from "@/lib/i18n";
import type { ImportResult, Plan } from "@/lib/types";
import { inr } from "@/lib/types";
import { Badge, Button, Card, ErrorBox, Field, Notice, PageHeader, SectionTitle, Select, Table, Textarea, buttonClass, errorText } from "@/components/ui";

const words = {
  en: {
    title: "Bring members from Excel", sub: "Nothing is saved until you have checked the list.", back: "Members",
    step1: "Copy your list", how: "In Excel or Google Sheets, select the rows with the heading row on top, copy, and paste below. Or choose a CSV file.",
    cols: "Name and Mobile are needed. Email, Address, Join date, Plan, Expiry and Due are read when they are there. Dates are day first: 31/12/2026.",
    place: "Name\tMobile\tPlan\tExpiry\tDue", paste: "Your list", file: "Choose a CSV file", sample: "Sample file", plan: "Plan for rows that have an expiry date but no plan", noPlan: "Leave them out", consent: "These members agreed to WhatsApp reminders", check: "Check the list",
    ok: "{n} ready", dup: "{n} already here", bad: "{n} with a mistake", ignored: "Columns that were not read: {names}", save: "Add these {n}", saved: "Added: {n}.", see: "See members",
    line: "Row", name: "Name", mobile: "Mobile", planCol: "Plan", ends: "Ends", due: "Due", result: "Result", stOk: "Ready", stAdded: "Added", stDup: "Already here", stBad: "Mistake", fix: "Rows with a mistake are left out. Fix them in Excel and paste again; people already added are skipped.",
  },
  hi: {
    title: "Excel से सदस्य लाएँ", sub: "आपके जाँचने से पहले कुछ सेव नहीं होगा।", back: "सदस्य",
    step1: "अपनी सूची कॉपी करें", how: "Excel या Google Sheets में ऊपर की हेडिंग समेत सब लाइनें चुनें, कॉपी करें और नीचे पेस्ट करें। या CSV फ़ाइल चुनें।",
    cols: "Name और Mobile ज़रूरी हैं। Email, Address, Join date, Plan, Expiry और Due हों तो वे भी पढ़े जाते हैं। तारीख में दिन पहले: 31/12/2026।",
    place: "Name\tMobile\tPlan\tExpiry\tDue", paste: "आपकी सूची", file: "CSV फ़ाइल चुनें", sample: "नमूना फ़ाइल", plan: "जिन लाइनों में आखिरी तारीख है पर प्लान नहीं, उनका प्लान", noPlan: "उन्हें छोड़ दें", consent: "ये सदस्य WhatsApp रिमाइंडर के लिए राज़ी हैं", check: "सूची जाँचें",
    ok: "{n} तैयार", dup: "{n} पहले से हैं", bad: "{n} में गलती", ignored: "ये कॉलम नहीं पढ़े गए: {names}", save: "{n} सदस्य जोड़ें", saved: "{n} सदस्य जुड़ गए।", see: "सदस्य देखें",
    line: "लाइन", name: "नाम", mobile: "मोबाइल", planCol: "प्लान", ends: "खत्म", due: "बाकी", result: "नतीजा", stOk: "तैयार", stAdded: "जुड़ गए", stDup: "पहले से हैं", stBad: "गलती", fix: "गलती वाली लाइनें छोड़ दी जाती हैं। Excel में ठीक करके फिर पेस्ट करें, जो जुड़ चुके हैं वे दोबारा नहीं जुड़ेंगे।",
  },
};
const SAMPLE = "Name,Mobile,Email,Join date,Plan,Expiry,Due\nAsha Verma,98000 00001,,01/06/2026,Monthly,31/12/2026,0\nVikram Singh,98000 00002,,15/08/2026,Quarterly,14/02/2027,500\n";

export default function ImportPage() {
  const { lang } = useI18n();
  const w = useWords(words);
  const [text, setText] = useState("");
  const [plans, setPlans] = useState<Plan[]>([]);
  const [plan, setPlan] = useState("");
  const [consent, setConsent] = useState(false);
  const [result, setResult] = useState<ImportResult | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => { api<Plan[]>("/membership-plans").then(setPlans).catch((e) => setError(errorText(e))); }, []);

  async function run(dry_run: boolean) {
    setBusy(true);
    setError("");
    try {
      setResult(await post<ImportResult>("/members/import", { text, dry_run, default_plan_id: plan || null, whatsapp_consent: consent }));
    } catch (e) {
      setResult(null);
      setError(errorText(e));
    } finally {
      setBusy(false);
    }
  }
  // The list on screen must be the one that gets saved, so any change asks for a new check.
  const change = (action: () => void) => { action(); setResult(null); };

  function sample() {
    const url = URL.createObjectURL(new Blob([SAMPLE], { type: "text/csv" }));
    const a = document.createElement("a");
    a.href = url;
    a.download = "gymflow-members-sample.csv";
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 10_000);
  }

  return (
    <section className="max-w-5xl">
      <Link href="/members" className="mb-3 inline-flex min-h-11 items-center gap-1.5 text-[15px] font-semibold text-soft hover:text-white"><ArrowLeft size={16} aria-hidden />{w("back")}</Link>
      <PageHeader title={w("title")} sub={w("sub")} />
      <ErrorBox message={error} />
      {result?.saved ? (
        <><Notice message={w("saved", { n: result.ok })} /><Link href="/members" className={buttonClass("primary", "mb-4")}>{w("see")}</Link></>
      ) : (
        <Card className="mb-4 p-4">
          <SectionTitle>{w("step1")}</SectionTitle>
          <p className="mt-1 text-[15px] leading-5 text-soft">{w("how")}</p>
          <p className="mt-1 text-[15px] leading-5 text-muted">{w("cols")}</p>
          <Textarea className="mt-3 min-h-40 whitespace-pre font-mono text-sm" aria-label={w("paste")} placeholder={w("place")} spellCheck={false} value={text} onChange={(e) => change(() => setText(e.target.value))} />
          <div className="mt-3 flex flex-wrap gap-2">
            <label className={buttonClass("ghost", "cursor-pointer focus-within:ring-2 focus-within:ring-white")}>
              {w("file")}
              <input type="file" accept=".csv,.txt,text/csv" className="sr-only" onChange={async (e) => { const f = e.target.files?.[0]; e.target.value = ""; if (f) { const body = await f.text(); change(() => setText(body)); } }} />
            </label>
            <Button variant="ghost" onClick={sample}><Download size={16} aria-hidden />{w("sample")}</Button>
          </div>
          <Field label={w("plan")} className="mt-4 max-w-md">
            <Select value={plan} onChange={(e) => change(() => setPlan(e.target.value))}><option value="">{w("noPlan")}</option>{plans.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}</Select>
          </Field>
          <label className="mt-3 flex min-h-11 items-center gap-3 text-[15px] font-medium leading-5"><input type="checkbox" className="size-5 flex-none" checked={consent} onChange={(e) => change(() => setConsent(e.target.checked))} />{w("consent")}</label>
          <Button className="mt-3" disabled={busy || !text.trim()} onClick={() => run(true)}>{w("check")}</Button>
        </Card>
      )}

      {result ? (
        <Card className="pt-4">
          <div className="px-4">
            <div className="flex flex-wrap items-center gap-2" role="status">
              <Badge tone="good">{w("ok", { n: result.ok })}</Badge>
              {result.duplicates ? <Badge>{w("dup", { n: result.duplicates })}</Badge> : null}
              {result.errors ? <Badge tone="bad">{w("bad", { n: result.errors })}</Badge> : null}
            </div>
            {result.ignored_columns.length ? <p className="mt-2 text-[15px] leading-5 text-soft">{w("ignored", { names: result.ignored_columns.join(", ") })}</p> : null}
            {result.errors ? <p className="mt-2 text-[15px] leading-5 text-soft">{w("fix")}</p> : null}
            {!result.saved && result.ok ? <Button className="mt-3" disabled={busy} onClick={() => run(false)}>{w("save", { n: result.ok })}</Button> : null}
          </div>
          <Table head={[w("line"), w("name"), w("mobile"), w("planCol"), w("ends"), w("due"), w("result")]} minWidth={760}>
            {result.rows.map((r) => (
              <tr key={r.line} className="border-t border-border align-top">
                <td className="p-3 tabular-nums text-muted">{r.line}</td><td className="p-3 font-semibold">{r.name}</td><td className="p-3 tabular-nums">{r.mobile_number}</td>
                <td className="p-3">{r.plan}</td><td className="p-3">{r.expiry_date ? `${shortDay(r.expiry_date, lang)} ${r.expiry_date.slice(0, 4)}` : ""}</td><td className="p-3 tabular-nums">{r.due ? inr(r.due) : ""}</td>
                <td className="p-3"><Badge tone={r.status === "ok" ? "good" : r.status === "error" ? "bad" : "neutral"}>{r.status === "ok" ? (result.saved ? w("stAdded") : w("stOk")) : r.status === "error" ? w("stBad") : w("stDup")}</Badge>{r.message ? <div className="mt-1 max-w-xs text-sm leading-[18px] text-soft">{said(r.message, lang)}</div> : null}</td>
              </tr>
            ))}
          </Table>
        </Card>
      ) : null}
    </section>
  );
}
