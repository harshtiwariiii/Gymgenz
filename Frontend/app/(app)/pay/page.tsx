"use client";

import { useCallback, useEffect, useState } from "react";
import { Copy } from "lucide-react";
import { api, post } from "@/lib/api";
import { said } from "@/lib/api-hindi";
import { shortDay } from "@/lib/home";
import { useI18n, useWords } from "@/lib/i18n";
import type { Claim, MyBilling, PayLink } from "@/lib/types";
import { inr, num } from "@/lib/types";
import { List, ListRow, Loading } from "@/components/list";
import { Badge, Button, Card, ErrorBox, Field, Input, PageHeader, SectionTitle, buttonClass, errorText } from "@/components/ui";

const words = {
  en: {
    title: "Pay", due: "You have {amount} to pay.", clear: "Nothing to pay right now.", off: "This gym hasn't added its UPI id yet, so pay at the desk.",
    bills: "Bills to pay", billed: "Bill of {date}", of: "of {amount}", pay: "Pay", plans: "Renew or change your plan", month: "1 month", months: "{n} months", starts: "starts {date}",
    step1: "Pay {amount}", to: "to {payee}, {upi}", open: "Open my UPI app", other: "Paying from another phone? Scan this code.", copy: "Copy UPI id", copied: "Copied",
    step2: "Then tell the desk", refLabel: "12-digit UPI reference number", refHint: "It is in your UPI app, in the payment's details. It can be called UTR or UPI transaction id.", send: "I have paid", back: "Back",
    badRef: "The UPI reference has 12 digits.", mine: "Payments you sent", pending: "Desk is checking", confirmed: "Received", rejected: "Not found", waiting: "The desk checks it against the gym's bank account. Your plan starts once they confirm.", check: "Desk is checking",
  },
  hi: {
    title: "पैसे दें", due: "आपको {amount} देने हैं।", clear: "अभी कुछ देना बाकी नहीं है।", off: "जिम ने अभी अपनी UPI ID नहीं डाली है, इसलिए डेस्क पर पैसे दें।",
    bills: "बाकी बिल", billed: "{date} का बिल", of: "{amount} में से", pay: "पैसे दें", plans: "प्लान रिन्यू करें या बदलें", month: "1 महीना", months: "{n} महीने", starts: "{date} से शुरू",
    step1: "{amount} दें", to: "{payee} को, {upi}", open: "मेरा UPI ऐप खोलें", other: "दूसरे फ़ोन से दे रहे हैं? यह कोड स्कैन करें।", copy: "UPI ID कॉपी करें", copied: "कॉपी हो गई",
    step2: "फिर डेस्क को बताएँ", refLabel: "12 अंकों का UPI रेफरेंस नंबर", refHint: "यह आपके UPI ऐप में पेमेंट की डिटेल में मिलेगा। इसे UTR या UPI transaction ID भी कहते हैं।", send: "मैंने पैसे दे दिए", back: "वापस",
    badRef: "UPI रेफरेंस में 12 अंक होते हैं।", mine: "आपके भेजे पेमेंट", pending: "डेस्क जाँच रहा है", confirmed: "मिल गया", rejected: "नहीं मिला", waiting: "डेस्क इसे जिम के बैंक खाते से मिलाएगा। पुष्टि होते ही आपका प्लान शुरू होगा।", check: "डेस्क जाँच रहा है",
  },
};
type Item = { invoice_id: string } | { plan_id: string };
const TONE = { pending: "warn", confirmed: "good", rejected: "bad" } as const;

/** The member pays the gym's own UPI id, then sends the reference; the desk confirms it.
 * GymFlow never touches the money and cannot see whether it arrived. */
export default function PayPage() {
  const { lang } = useI18n();
  const w = useWords(words);
  const [bill, setBill] = useState<MyBilling | null>(null);
  const [paying, setPaying] = useState<{ item: Item; link: PayLink } | null>(null);
  const [error, setError] = useState("");
  const load = useCallback(() => { api<MyBilling>("/me/billing").then(setBill).catch((e) => setError(errorText(e))); }, []);
  useEffect(() => { load(); }, [load]);

  async function start(item: Item) {
    setError("");
    try {
      setPaying({ item, link: await post<PayLink>("/me/pay-link", item) });
      window.scrollTo({ top: 0 });
    } catch (e) {
      setError(errorText(e));
    }
  }

  const waiting = (c: (claim: Claim) => boolean) => bill?.claims.some((x) => x.status === "pending" && c(x));
  const sub = bill ? (num(bill.due) > 0 ? w("due", { amount: inr(bill.due) }) : w("clear")) : undefined;

  if (paying) return <PayNow {...paying} onBack={() => setPaying(null)} onSent={() => { setPaying(null); load(); }} />;
  return (
    <section className="mx-auto max-w-2xl">
      <PageHeader title={w("title")} sub={sub} />
      <ErrorBox message={error} />
      {!bill ? (error ? null : <Card className="p-4"><Loading /></Card>) : (
        <div className="space-y-4">
          {!bill.can_pay ? <Card className="p-4 text-[17px] leading-6">{w("off")}</Card> : null}
          {bill.invoices.length ? (
            <Card className="px-4 pb-2 pt-4">
              <SectionTitle>{w("bills")}</SectionTitle>
              <List>
                {bill.invoices.map((i) => (
                  <ListRow key={i.id} title={said(i.description ?? "", lang) || i.invoice_number}
                    sub={[i.issued_on ? w("billed", { date: shortDay(i.issued_on, lang) }) : "", i.invoice_number].filter(Boolean).join(", ")}
                    side={<><div className="text-xl font-extrabold tabular-nums">{inr(i.due_amount)}</div>{num(i.due_amount) < num(i.amount) ? <div className="text-soft">{w("of", { amount: inr(i.amount) })}</div> : null}</>}
                    actions={waiting((c) => c.invoice_id === i.id) ? <Badge tone="warn">{w("check")}</Badge> : bill.can_pay ? <Button className="max-sm:w-full" onClick={() => start({ invoice_id: i.id })}>{w("pay")}</Button> : null} />
                ))}
              </List>
            </Card>
          ) : null}
          {bill.claims.length ? (
            <Card className="px-4 pb-2 pt-4">
              <SectionTitle>{w("mine")}</SectionTitle>
              {waiting(() => true) ? <p className="text-[15px] leading-5 text-soft">{w("waiting")}</p> : null}
              <List>
                {bill.claims.map((c) => (
                  <ListRow key={c.id} title={`${inr(c.amount)}, ${c.what}`} sub={[shortDay(c.paid_on, lang), `UPI ${c.reference}`, said(c.reject_reason ?? "", lang)].filter(Boolean).join(", ")} side={<Badge tone={TONE[c.status]}>{w(c.status)}</Badge>} />
                ))}
              </List>
            </Card>
          ) : null}
          {bill.plans.length ? (
            <Card className="px-4 pb-2 pt-4">
              <SectionTitle>{w("plans")}</SectionTitle>
              <List>
                {bill.plans.map((p) => (
                  <ListRow key={p.id} title={p.name} sub={`${p.duration_months === 1 ? w("month") : w("months", { n: p.duration_months })}, ${w("starts", { date: shortDay(p.starts_on, lang) })}`}
                    side={<div className="text-xl font-extrabold tabular-nums">{inr(p.amount)}</div>}
                    actions={waiting((c) => c.plan_id === p.id) ? <Badge tone="warn">{w("check")}</Badge> : bill.can_pay ? <Button variant="ghost" className="max-sm:w-full" onClick={() => start({ plan_id: p.id })}>{w("pay")}</Button> : null} />
                ))}
              </List>
            </Card>
          ) : null}
        </div>
      )}
    </section>
  );
}

function PayNow({ item, link, onBack, onSent }: { item: Item; link: PayLink; onBack: () => void; onSent: () => void }) {
  const w = useWords(words);
  const [reference, setReference] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [copied, setCopied] = useState(false);

  async function send(event: React.FormEvent) {
    event.preventDefault();
    const digits = reference.replace(/\s/g, "");
    if (!/^\d{12}$/.test(digits)) return setError(w("badRef"));
    setBusy(true);
    setError("");
    try {
      await post("/me/payment-claims", { ...item, amount: link.amount, reference: digits });
      onSent();
    } catch (e) {
      setError(errorText(e));
      setBusy(false);
    }
  }

  return (
    <section className="mx-auto max-w-lg">
      <h1 className="text-[38px] font-extrabold leading-[1.05] tracking-[-1px]">{w("step1", { amount: inr(link.amount) })}</h1>
      <p className="mt-1.5 break-words text-base leading-[22px] text-soft">{w("to", { payee: link.payee, upi: link.upi_id })}</p>
      <Card className="mt-5 p-4">
        <a href={link.upi_uri} className={buttonClass("primary", "h-14 w-full text-lg md:hidden")}>{w("open")}</a>
        <p className="mb-2 mt-4 text-[15px] leading-5 text-soft md:mt-0">{w("other")}</p>
        {/* The API draws this picture itself; as an image it cannot run anything. */}
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img src={`data:image/svg+xml;charset=utf-8,${encodeURIComponent(link.qr_svg)}`} alt={w("other")} className="mx-auto aspect-square w-full max-w-60 rounded-2xl bg-white p-3" />
        <Button variant="ghost" className="mt-3 w-full" onClick={() => navigator.clipboard?.writeText(link.upi_id).then(() => setCopied(true)).catch(() => undefined)}><Copy size={16} aria-hidden />{copied ? w("copied") : w("copy")}</Button>
      </Card>
      <Card className="mt-4 p-4">
        <form onSubmit={send}>
          <SectionTitle className="mb-2">{w("step2")}</SectionTitle>
          <ErrorBox message={error} />
          <Field label={w("refLabel")} hint={w("refHint")}><Input required inputMode="numeric" autoComplete="off" maxLength={16} placeholder="1234 5678 9012" value={reference} onChange={(e) => setReference(e.target.value)} /></Field>
          <Button type="submit" className="mt-4 h-14 w-full text-lg" disabled={busy}>{w("send")}</Button>
        </form>
      </Card>
      <Button variant="ghost" className="mt-4 w-full" onClick={onBack}>{w("back")}</Button>
    </section>
  );
}
