"use client";

import { useCallback, useEffect, useState } from "react";
import { ChevronLeft, ChevronRight } from "lucide-react";
import { api, post } from "@/lib/api";
import { shortDay } from "@/lib/home";
import { useI18n, useWords } from "@/lib/i18n";
import type { DayMoney, DeskClaim, Invoice, Member, Payment } from "@/lib/types";
import { inr, num } from "@/lib/types";
import { Avatar } from "@/components/avatar";
import { List, ListRow, Loading } from "@/components/list";
import { MemberSearch } from "@/components/member-search";
import { BillRow, METHODS, PaymentRow, ReceiptBox, TakePayment, useMoneyWords } from "@/components/money";
import { Button, Card, Chips, ErrorBox, Field, Input, Notice, PageHeader, SectionTitle, errorText } from "@/components/ui";

const words = {
  en: {
    claims: "Check these UPI payments", claimsText: "Members sent these from their app. Look for the reference number in the gym's bank or UPI app before you confirm.", confirm: "Money arrived", missing: "Not found",
    why: "What should the member know?", whyPlace: "This reference isn't in our account", send: "Tell the member", cancel: "Cancel", confirmed: "{name}: {amount} saved.", confirmedPlan: "{name}: {amount} saved. The plan runs till {date}.",
    take: "Take a payment", who: "Who is paying?", noBills: "{name} has no unpaid bills.", other: "Something else", change: "Someone else", saved: "{name} paid {amount}.",
    bills: "Unpaid bills", noUnpaid: "Every bill is paid.", all: "Payments", dues: "With money due", none: "No payments yet.", more: "Show older",
    dayToday: "Money today", dayOn: "Money on {date}", before: "Day before", after: "Day after", entries: "{n} payments", voided: "{n} cancelled, not counted", back: "{amount} given back", nothing: "Nothing came in on this day.",
  },
  hi: {
    claims: "ये UPI पेमेंट जाँचें", claimsText: "सदस्यों ने ये ऐप से भेजे हैं। पुष्टि से पहले रेफरेंस नंबर जिम के बैंक या UPI ऐप में देख लें।", confirm: "पैसे आ गए", missing: "नहीं मिला",
    why: "सदस्य को क्या बताना है?", whyPlace: "यह रेफरेंस हमारे खाते में नहीं दिखा", send: "सदस्य को बताएँ", cancel: "रद्द करें", confirmed: "{name}: {amount} सेव हो गए।", confirmedPlan: "{name}: {amount} सेव हो गए। प्लान {date} तक चलेगा।",
    take: "पैसे लें", who: "कौन दे रहा है?", noBills: "{name} का कोई बिल बाकी नहीं है।", other: "किसी और चीज़ के पैसे", change: "कोई और", saved: "{name} ने {amount} दिए।",
    bills: "बाकी बिल", noUnpaid: "सब बिल चुका दिए गए हैं।", all: "भुगतान", dues: "जिनमें पैसे बाकी हैं", none: "अभी कोई भुगतान नहीं।", more: "पुराने देखें",
    dayToday: "आज के पैसे", dayOn: "{date} के पैसे", before: "एक दिन पहले", after: "एक दिन बाद", entries: "{n} भुगतान", voided: "{n} रद्द, गिने नहीं गए", back: "{amount} लौटाए", nothing: "इस दिन कुछ नहीं आया।",
  },
};
const PAGE = 30;

export default function PaymentsPage() {
  const { t, lang } = useI18n();
  const w = useWords(words);
  const [claims, setClaims] = useState<DeskClaim[]>([]);
  const [bills, setBills] = useState<Invoice[] | null>(null);
  const [payments, setPayments] = useState<Payment[] | null>(null);
  const [filter, setFilter] = useState<"all" | "dues">("all");
  const [count, setCount] = useState(PAGE);
  const [receiptFor, setReceiptFor] = useState<Payment | null>(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [round, setRound] = useState(0); // a change here loads the lists again

  const load = useCallback(async () => {
    try {
      const [c, b, p] = await Promise.all([
        api<DeskClaim[]>("/payment-claims"), api<Invoice[]>("/invoices?unpaid=true&limit=100"),
        api<Payment[]>(`/payments?limit=${count}${filter === "dues" ? "&has_due=true" : ""}`),
      ]);
      setClaims(c);
      setBills(b);
      setPayments(p);
    } catch (e) {
      setError(errorText(e));
    }
  }, [filter, count]);
  useEffect(() => { load(); }, [load, round]);

  const saved = (p?: Payment) => {
    setError("");
    setNotice(p ? w("saved", { name: p.member_name, amount: inr(p.paid_amount) }) : "");
    setReceiptFor(p ?? null);
    setRound((r) => r + 1);
    if (p) window.scrollTo({ top: 0, behavior: "smooth" });
  };

  async function confirm(c: DeskClaim) {
    try {
      const done = await post<{ payment: Payment; membership_ends: string | null }>(`/payment-claims/${c.id}/confirm`, {});
      saved(done.payment);
      const about = { name: c.member_name, amount: inr(c.amount) };
      setNotice(done.membership_ends ? w("confirmedPlan", { ...about, date: shortDay(done.membership_ends, lang) }) : w("confirmed", about));
    } catch (e) {
      setError(errorText(e));
    }
  }

  return (
    <section>
      <PageHeader title={t("payments.title")} sub={t("payments.sub")} />
      <ErrorBox message={error} />
      <Notice message={notice} />
      {receiptFor ? <Card className="mb-4 p-1 pt-0"><ReceiptBox paymentId={receiptFor.id} onClose={() => setReceiptFor(null)} /></Card> : null}
      <div className="grid items-start gap-4 xl:grid-cols-[1fr_440px]">
        <div className="space-y-4 xl:order-2">
          {claims.length ? (
            <Card className="px-4 pb-2 pt-4 ring-2 ring-record">
              <SectionTitle>{w("claims")}</SectionTitle>
              <p className="text-[15px] leading-5 text-soft">{w("claimsText")}</p>
              <List className="mt-1">{claims.map((c) => <ClaimRow key={c.id} claim={c} onConfirm={() => confirm(c)} onRejected={() => { setNotice(""); setRound((r) => r + 1); }} />)}</List>
            </Card>
          ) : null}
          <NewPayment key={round} onSaved={saved} />
          <Card className="px-4 pb-2 pt-4">
            <SectionTitle>{w("bills")}</SectionTitle>
            {bills === null ? <Loading /> : bills.length === 0 ? <p className="pb-2 pt-1 text-[15px] text-soft">{w("noUnpaid")}</p> : <List>{bills.map((i) => <BillRow key={i.id} invoice={i} name onSaved={saved} onClosed={() => saved()} />)}</List>}
          </Card>
        </div>
        <div className="space-y-4">
          <DayCard round={round} />
          <Card className="px-4 pb-2 pt-4">
            <Chips label={w("all")} value={filter} onChange={(f) => { setFilter(f); setCount(PAGE); }} options={[{ value: "all", label: w("all") }, { value: "dues", label: w("dues") }]} />
            {payments === null ? <Loading rows={5} /> : payments.length === 0 ? <p className="py-4 text-[15px] text-soft">{w("none")}</p> : (
              <List className="mt-1">{payments.map((p) => <PaymentRow key={p.id} payment={p} name onChanged={saved} />)}</List>
            )}
            {payments && payments.length === count && count < 200 ? <Button variant="ghost" className="mb-2 mt-1 w-full" onClick={() => setCount(Math.min(200, count + 50))}>{w("more")}</Button> : null}
          </Card>
        </div>
      </div>
    </section>
  );
}

/** What came in on one day, by method: the cash line is what the box should hold. */
function DayCard({ round }: { round: number }) {
  const { lang } = useI18n();
  const w = useWords(words);
  const m = useMoneyWords();
  const [back, setBack] = useState(0); // days before today
  const [data, setData] = useState<DayMoney | null>(null);
  const [error, setError] = useState("");
  const today = data?.today;

  useEffect(() => {
    let live = true;
    const day = back && today ? new Date(Date.parse(`${today}T00:00:00Z`) - back * 86400000).toISOString().slice(0, 10) : "";
    api<DayMoney>(`/payments/day${day ? `?day=${day}` : ""}`).then((d) => { if (live) { setData(d); setError(""); } }).catch((e) => { if (live) setError(errorText(e)); });
    return () => { live = false; };
  }, [back, today, round]);

  if (!data) return <Card className="p-4">{error ? <ErrorBox message={error} /> : <Loading rows={2} />}</Card>;
  return (
    <Card className="p-4">
      <ErrorBox message={error} />
      <div className="flex items-center gap-2">
        <div className="min-w-0 flex-1" aria-live="polite">
          <p className="text-[15px] leading-5 text-soft">{data.day === data.today ? w("dayToday") : w("dayOn", { date: shortDay(data.day, lang) })}</p>
          <p className="text-[34px] font-extrabold leading-10 tabular-nums">{inr(data.total)}</p>
        </div>
        <Button variant="ghost" className="!px-3" aria-label={w("before")} onClick={() => setBack(back + 1)}><ChevronLeft size={20} aria-hidden /></Button>
        <Button variant="ghost" className="!px-3" aria-label={w("after")} disabled={back === 0} onClick={() => setBack(back - 1)}><ChevronRight size={20} aria-hidden /></Button>
      </div>
      {data.payments || num(data.refunded) ? (
        <dl className="mt-2 flex flex-wrap gap-x-6 gap-y-1 text-[17px] leading-6">
          {METHODS.filter((k) => data.by_method[k]).map((k) => <div key={k} className="flex gap-2"><dt className="text-soft">{m(k)}</dt><dd className="font-bold tabular-nums">{inr(data.by_method[k])}</dd></div>)}
        </dl>
      ) : null}
      <p className="mt-1 text-[15px] leading-5 text-muted">{data.payments ? "" : `${w("nothing")} `}{[data.payments ? w("entries", { n: data.payments }) : "", num(data.refunded) ? w("back", { amount: inr(data.refunded) }) : "", data.voided ? w("voided", { n: data.voided }) : ""].filter(Boolean).join(", ")}</p>
    </Card>
  );
}

function ClaimRow({ claim: c, onConfirm, onRejected }: { claim: DeskClaim; onConfirm: () => Promise<void>; onRejected: () => void }) {
  const { lang } = useI18n();
  const w = useWords(words);
  const [busy, setBusy] = useState(false);
  const [asking, setAsking] = useState(false);
  const [reason, setReason] = useState("");
  const [error, setError] = useState("");
  return (
    <ListRow title={c.member_name} sub={<>{c.what}, {shortDay(c.paid_on, lang)}<br /><span className="select-all font-semibold tabular-nums text-white">UPI {c.reference}</span></>}
      side={<div className="text-xl font-extrabold tabular-nums">{inr(c.amount)}</div>}
      actions={asking ? null : (
        <>
          <Button className="max-sm:flex-1" disabled={busy} onClick={async () => { setBusy(true); await onConfirm(); setBusy(false); }}>{w("confirm")}</Button>
          <Button variant="ghost" className="max-sm:flex-1" disabled={busy} onClick={() => setAsking(true)}>{w("missing")}</Button>
        </>
      )}
    >
      {asking ? (
        <form className="mt-3 rounded-2xl bg-canvas p-4" onSubmit={async (e) => { e.preventDefault(); try { await post(`/payment-claims/${c.id}/reject`, { reason }); onRejected(); } catch (x) { setError(errorText(x)); } }}>
          <ErrorBox message={error} />
          <Field label={w("why")}><Input required minLength={2} maxLength={255} value={reason} placeholder={w("whyPlace")} onChange={(e) => setReason(e.target.value)} /></Field>
          <div className="mt-3 flex flex-wrap gap-2"><Button type="submit">{w("send")}</Button><Button type="button" variant="ghost" onClick={() => setAsking(false)}>{w("cancel")}</Button></div>
        </form>
      ) : null}
    </ListRow>
  );
}

/** Find the person first, then their bills. */
function NewPayment({ onSaved }: { onSaved: (payment: Payment) => void }) {
  const w = useWords(words);
  const [member, setMember] = useState<Member | null>(null);
  const [bills, setBills] = useState<Invoice[] | null>(null);
  const [other, setOther] = useState(false);
  const [error, setError] = useState("");

  async function pick(m: Member) {
    setMember(m);
    setBills(null);
    setOther(false);
    try {
      setBills(await api<Invoice[]>(`/invoices?unpaid=true&member_id=${m.id}`));
    } catch (e) {
      setError(errorText(e));
    }
  }

  return (
    <Card className="p-4">
      <SectionTitle className="mb-2">{w("take")}</SectionTitle>
      <ErrorBox message={error} />
      {!member ? <MemberSearch label={w("who")} onPick={pick} /> : (
        <>
          <div className="flex items-center gap-3">
            <Avatar name={member.name} photoId={member.photo_id} memberId={member.id} size={44} />
            <div className="min-w-0 flex-1 break-words text-lg font-bold leading-[22px]">{member.name}</div>
            <Button variant="ghost" onClick={() => setMember(null)}>{w("change")}</Button>
          </div>
          {bills === null ? (error ? null : <Loading rows={1} />) : bills.length ? <List className="mt-2">{bills.map((i) => <BillRow key={i.id} invoice={i} onSaved={onSaved} onClosed={() => pick(member)} />)}</List> : <p className="mt-3 text-[15px] text-soft">{w("noBills", { name: member.name })}</p>}
          {other ? <TakePayment target={{ kind: "other", member_id: member.id, member_name: member.name }} onCancel={() => setOther(false)} onSaved={onSaved} /> : <Button variant="ghost" className="mt-3" onClick={() => setOther(true)}>{w("other")}</Button>}
        </>
      )}
    </Card>
  );
}
