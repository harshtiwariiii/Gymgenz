"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { Printer, RefreshCw } from "lucide-react";
import { api, apiBlobUrl, patch, post } from "@/lib/api";
import { clock, dayOf } from "@/lib/home";
import { useI18n, useWords } from "@/lib/i18n";
import { useSession } from "@/lib/session";
import type { JoinApproved, JoinRequest, JoinSettings, Plan } from "@/lib/types";
import { inr, num } from "@/lib/types";
import { Avatar } from "@/components/avatar";
import { Loading } from "@/components/list";
import { Button, Card, Chips, ErrorBox, Field, Input, PageHeader, SectionTitle, Select, buttonClass, errorText } from "@/components/ui";

const words = {
  en: {
    title: "Joining forms", sub: "New people fill in the form on their own phone. You check it and start their plan.",
    empty: "No forms are waiting.", emptyOn: "Put the poster at the desk. Forms appear here as soon as someone sends one.",
    sent: "Sent {when}", goal: "Wants to", gain: "gain weight", lose: "lose weight", maintain: "stay fit", address: "Address", emergency: "Emergency", email: "App login", whatsapp: "WhatsApp reminders", yes: "yes", no: "no",
    dup: "This mobile number already belongs to {name}.", dupOpen: "Open their profile", taken: "This email already has a GymFlow login, so no new login will be made. Give them one from their profile with another email.",
    name: "Name", plan: "Plan", noPlan: "No plan now", took: "Money taken now (₹)", method: "Paid by", cash: "Cash", upi: "UPI", card: "Card", bank: "Bank", ref: "UPI reference (optional)",
    accept: "Accept and add member", reject: "Reject", sure: "Reject the form from {name}? Their details will be deleted.",
    done: "{name} is a member now.", doneLogin: "They can sign in with {email}.", doneDue: "{amount} is still due.", photo: "Take their photo", next: "Done",
    form: "The form's QR code", off: "The form is off. Switch it on to get a poster for the desk.", on: "Switch the form on", turnOff: "Switch off", print: "Print the poster", fresh: "New code", freshSure: "Make a new code? The poster you printed will stop working.", ownerOnly: "Ask the owner to switch the form on.",
    poster1: "Join on your phone.", poster2: "Scan with your camera", local: "The code points to {url}. It opens on other phones only when GymFlow runs on a public web address.",
  },
  hi: {
    title: "जॉइनिंग फॉर्म", sub: "नए लोग अपने फ़ोन पर फॉर्म भरते हैं। आप जाँचकर प्लान शुरू करते हैं।",
    empty: "कोई फॉर्म बाकी नहीं है।", emptyOn: "पोस्टर डेस्क पर लगाएँ। कोई फॉर्म भरेगा तो यहीं दिखेगा।",
    sent: "{when} को भेजा", goal: "चाहते हैं", gain: "वज़न बढ़ाना", lose: "वज़न घटाना", maintain: "फिट रहना", address: "पता", emergency: "इमरजेंसी", email: "ऐप लॉगिन", whatsapp: "WhatsApp रिमाइंडर", yes: "हाँ", no: "नहीं",
    dup: "यह मोबाइल नंबर पहले से {name} का है।", dupOpen: "उनकी प्रोफ़ाइल खोलें", taken: "इस ईमेल का GymFlow लॉगिन पहले से है, इसलिए नया लॉगिन नहीं बनेगा। प्रोफ़ाइल से दूसरे ईमेल पर लॉगिन दें।",
    name: "नाम", plan: "प्लान", noPlan: "अभी कोई प्लान नहीं", took: "अभी कितने पैसे लिए (₹)", method: "कैसे दिए", cash: "कैश", upi: "UPI", card: "कार्ड", bank: "बैंक", ref: "UPI रेफरेंस (ज़रूरी नहीं)",
    accept: "मंज़ूर करें, सदस्य बनाएँ", reject: "मना करें", sure: "{name} का फॉर्म मना करें? उनकी जानकारी हटा दी जाएगी।",
    done: "{name} अब सदस्य हैं।", doneLogin: "वे {email} से लॉगिन कर सकते हैं।", doneDue: "{amount} अभी बाकी है।", photo: "फ़ोटो लें", next: "हो गया",
    form: "फॉर्म का QR कोड", off: "फॉर्म बंद है। चालू करें, तो डेस्क के लिए पोस्टर मिलेगा।", on: "फॉर्म चालू करें", turnOff: "बंद करें", print: "पोस्टर प्रिंट करें", fresh: "नया कोड", freshSure: "नया कोड बनाएँ? छपा हुआ पोस्टर काम करना बंद कर देगा।", ownerOnly: "मालिक से फॉर्म चालू करने को कहें।",
    poster1: "अपने फ़ोन से जॉइन करें।", poster2: "कैमरे से स्कैन करें", local: "कोड {url} खोलता है। दूसरे फ़ोन पर तभी खुलेगा जब GymFlow इंटरनेट के पते पर चलेगा।",
  },
};
type Words = ReturnType<typeof useWords<keyof typeof words.en>>;

export default function JoiningPage() {
  const { user } = useSession();
  const w = useWords(words);
  const owner = user?.role.name === "gym_owner";
  const [rows, setRows] = useState<JoinRequest[] | null>(null);
  const [plans, setPlans] = useState<Plan[]>([]);
  const [settings, setSettings] = useState<JoinSettings | null>(null);
  const [qr, setQr] = useState("");
  const [done, setDone] = useState<(JoinApproved & { email: string | null }) | null>(null);
  const [error, setError] = useState("");
  const fail = (e: unknown) => setError(errorText(e));

  const load = useCallback(() => { api<JoinRequest[]>("/join-requests").then(setRows).catch(fail); }, []);
  useEffect(() => {
    load();
    api<Plan[]>("/membership-plans").then((all) => setPlans(all.filter((p) => p.is_active))).catch(fail);
    api<JoinSettings>("/join-requests/form").then(setSettings).catch(fail);
    // Someone may be filling in the form at the desk right now.
    const timer = setInterval(() => { if (document.visibilityState === "visible") load(); }, 15_000);
    return () => clearInterval(timer);
  }, [load]);

  const code = settings?.enabled ? settings.code : null;
  useEffect(() => {
    if (!code) return setQr("");
    let url = "";
    let gone = false;
    apiBlobUrl("/join-requests/form/qr.svg").then((made) => { url = made; if (gone) URL.revokeObjectURL(made); else setQr(made); }).catch(fail);
    return () => { gone = true; if (url) URL.revokeObjectURL(url); };
  }, [code]);

  const change = (action: () => Promise<JoinSettings>) => action().then(setSettings).catch(fail);
  const local = !!settings?.url && /\/\/(localhost|127\.|192\.168\.|10\.)/.test(settings.url);

  return (
    <section>
      <div className="print:hidden">
        <PageHeader title={w("title")} sub={w("sub")} />
        <ErrorBox message={error} />
        <div className="grid items-start gap-4 lg:grid-cols-[1fr_360px]">
          <div className="space-y-4">
            {done ? (
              <Card className="p-4 ring-2 ring-good" role="status">
                <SectionTitle>{w("done", { name: done.member.name })}</SectionTitle>
                <p className="mt-1 text-[15px] leading-5 text-soft">
                  {[done.login_created && done.email ? w("doneLogin", { email: done.email }) : "", num(done.due_amount) > 0 ? w("doneDue", { amount: inr(done.due_amount) }) : ""].filter(Boolean).join(" ")}
                </p>
                <div className="mt-3 flex flex-wrap gap-2">
                  <Link href={`/members/${done.member.id}?photo=1`} className={buttonClass()}>{w("photo")}</Link>
                  <Button variant="ghost" onClick={() => setDone(null)}>{w("next")}</Button>
                </div>
              </Card>
            ) : null}
            {rows === null ? <Card className="p-4"><Loading /></Card> : rows.length === 0 ? (
              <Card className="p-4">
                <SectionTitle>{w("empty")}</SectionTitle>
                {settings?.enabled ? <p className="mt-1 text-[15px] leading-5 text-soft">{w("emptyOn")}</p> : null}
              </Card>
            ) : rows.map((r) => (
              <Request key={r.id} r={r} plans={plans} w={w} onError={setError}
                onDone={(result) => { setDone(result ? { ...result, email: r.email } : null); setError(""); load(); window.scrollTo({ top: 0, behavior: "smooth" }); }} />
            ))}
          </div>

          <Card className="p-4">
            <SectionTitle>{w("form")}</SectionTitle>
            {settings?.enabled ? (
              <>
                {/* eslint-disable-next-line @next/next/no-img-element */}
                {qr ? <img src={qr} alt={w("form")} className="mt-3 aspect-square w-full rounded-2xl bg-white p-3" /> : <div className="mt-3 aspect-square w-full animate-pulse rounded-2xl bg-raised" />}
                <p className="mt-2 break-all text-sm leading-[18px] text-muted">{local ? w("local", { url: settings.url ?? "" }) : settings.url}</p>
                <div className="mt-3 flex flex-wrap gap-2">
                  <Button onClick={() => window.print()}><Printer size={16} aria-hidden />{w("print")}</Button>
                  {owner ? (
                    <>
                      <Button variant="ghost" onClick={() => window.confirm(w("freshSure")) && change(() => post<JoinSettings>("/join-requests/form/new-code", {}))}><RefreshCw size={16} aria-hidden />{w("fresh")}</Button>
                      <Button variant="ghost" onClick={() => change(() => patch<JoinSettings>("/join-requests/form", { enabled: false }))}>{w("turnOff")}</Button>
                    </>
                  ) : null}
                </div>
              </>
            ) : settings ? (
              <>
                <p className="mt-1 text-[15px] leading-5 text-soft">{owner ? w("off") : w("ownerOnly")}</p>
                {owner ? <Button className="mt-3" onClick={() => change(() => patch<JoinSettings>("/join-requests/form", { enabled: true }))}>{w("on")}</Button> : null}
              </>
            ) : <Loading rows={2} />}
          </Card>
        </div>
      </div>

      {/* The poster: only on paper. */}
      {qr ? (
        <div className="print-paper hidden min-h-[95vh] flex-col items-center justify-center text-center print:flex">
          <div className="text-5xl font-extrabold leading-tight">{user?.gym?.name}</div>
          <div className="mt-3 text-3xl font-bold">{w("poster1")}</div>
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={qr} alt="" className="my-8 w-[120mm]" />
          <div className="text-3xl font-bold">{w("poster2")}</div>
        </div>
      ) : null}
    </section>
  );
}

function Request({ r, plans, w, onDone, onError }: { r: JoinRequest; plans: Plan[]; w: Words; onDone: (result: JoinApproved | null) => void; onError: (message: string) => void }) {
  const { lang } = useI18n();
  const zone = useSession().user?.gym?.timezone;
  const [form, setForm] = useState({ name: r.name, plan_id: r.plan_id ?? "", paid_amount: "", payment_method: "cash" as "cash" | "upi" | "card" | "bank", reference: "" });
  const [busy, setBusy] = useState(false);
  const plan = plans.find((p) => p.id === form.plan_id);

  async function run<T>(action: () => Promise<T>, then: (value: T) => void) {
    setBusy(true);
    try {
      then(await action());
    } catch (e) {
      onError(errorText(e));
      setBusy(false);
    }
  }

  const accept = () => post<JoinApproved>(`/join-requests/${r.id}/approve`, {
    name: form.name, plan_id: form.plan_id || null, paid_amount: form.plan_id && num(form.paid_amount) > 0 ? form.paid_amount : null,
    payment_method: form.payment_method, reference: form.reference.trim() || null,
  });
  const facts = [
    [w("goal"), r.weight_goal ? w(r.weight_goal) : ""], [w("address"), r.address ?? ""], [w("emergency"), r.emergency_contact ?? ""], [w("email"), r.email ?? ""], [w("whatsapp"), r.whatsapp_consent ? w("yes") : w("no")],
  ].filter(([, value]) => value);

  return (
    <Card className="p-4">
      <form onSubmit={(e) => { e.preventDefault(); run(accept, onDone); }}>
        <div className="flex items-center gap-3">
          <Avatar name={r.name} size={48} />
          <div className="min-w-0">
            <h2 className="break-words text-2xl font-extrabold leading-7">{r.name}</h2>
            <p className="text-[15px] leading-5 text-soft"><a href={`tel:${r.mobile_number}`} className="font-semibold text-white">{r.mobile_number}</a> · {w("sent", { when: `${dayOf(r.created_at, lang, zone)}, ${clock(r.created_at, lang, zone)}` })}</p>
          </div>
        </div>
        {r.existing_member_id ? <p className="mt-3 border-l-4 border-record pl-3 text-[15px] font-semibold leading-5">{w("dup", { name: r.existing_member_name ?? "" })} <Link href={`/members/${r.existing_member_id}`} className="underline underline-offset-4">{w("dupOpen")}</Link></p> : null}
        {r.email_taken ? <p className="mt-3 border-l-4 border-record pl-3 text-[15px] leading-5">{w("taken")}</p> : null}
        <dl className="mt-3 grid gap-x-6 gap-y-1.5 text-[15px] leading-5 sm:grid-cols-2">
          {facts.map(([label, value]) => <div key={label} className="flex gap-2"><dt className="flex-none text-muted">{label}</dt><dd className="min-w-0 break-words">{value}</dd></div>)}
        </dl>
        <div className="mt-4 grid gap-3 sm:grid-cols-2">
          <Field label={w("name")}><Input required minLength={2} maxLength={140} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} /></Field>
          <Field label={w("plan")}>
            <Select value={form.plan_id} onChange={(e) => setForm({ ...form, plan_id: e.target.value })}>
              <option value="">{w("noPlan")}</option>
              {plans.map((p) => <option key={p.id} value={p.id}>{p.name} · {inr(p.price)}</option>)}
            </Select>
          </Field>
          {plan ? (
            <>
              <Field label={w("took")}><Input type="number" inputMode="decimal" min={0} step="0.01" placeholder={String(num(plan.price))} value={form.paid_amount} onChange={(e) => setForm({ ...form, paid_amount: e.target.value })} /></Field>
              {form.payment_method !== "cash" ? <Field label={w("ref")}><Input maxLength={120} value={form.reference} onChange={(e) => setForm({ ...form, reference: e.target.value })} /></Field> : null}
              <Chips className="sm:col-span-2" label={w("method")} value={form.payment_method} onChange={(payment_method) => setForm({ ...form, payment_method })} options={(["cash", "upi", "card", "bank"] as const).map((m) => ({ value: m, label: w(m) }))} />
            </>
          ) : null}
        </div>
        <div className="mt-4 flex flex-wrap gap-2">
          <Button type="submit" disabled={busy}>{w("accept")}</Button>
          <Button type="button" variant="ghost" disabled={busy} onClick={() => window.confirm(w("sure", { name: r.name })) && run(() => post(`/join-requests/${r.id}/reject`, {}), () => onDone(null))}>{w("reject")}</Button>
        </div>
      </form>
    </Card>
  );
}
