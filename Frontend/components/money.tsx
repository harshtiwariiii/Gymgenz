"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { Copy, MessageCircle, QrCode } from "lucide-react";
import { api, post } from "@/lib/api";
import { said } from "@/lib/api-hindi";
import { shortDay } from "@/lib/home";
import { useI18n, useWords } from "@/lib/i18n";
import { useSession } from "@/lib/session";
import type { Invoice, Payment, Receipt } from "@/lib/types";
import { inr, num } from "@/lib/types";
import { ListRow } from "@/components/list";
import { Badge, Button, Chips, ErrorBox, Field, Input, SectionTitle, buttonClass, cn, errorText } from "@/components/ui";

const words = {
  en: {
    cash: "Cash", upi: "UPI", card: "Card", bank: "Bank", method: "Paid by", now: "Money taken now (₹)", reference: "UPI / receipt reference (optional)", refHint: "The same reference can't be saved twice.", date: "Date",
    save: "Save payment", cancel: "Cancel", close: "Close", left: "{amount} will still be due.", showQr: "Show UPI QR", scan: "Ask them to scan this and pay {amount}. Check that the money arrived, then save.",
    collect: "Take payment", bill: "Bill", billed: "{date}", of: "of {amount}", due: "{amount} due", paid: "Paid", receipt: "Receipt", undo: "Undo",
    voided: "Cancelled entry", refunded: "Money returned", collected: "Rest was paid later", restOf: "Rest of an earlier payment",
    whatsapp: "Send on WhatsApp", copy: "Copy", copied: "Copied", noConsent: "They haven't agreed to WhatsApp messages. You can copy the text.",
    voidTitle: "Undo {amount} from {name}?", voidText: "It stays in the list, crossed out, and stops counting as income.", why: "Reason (kept in the activity log)", whyPlace: "Typed the wrong amount", returned: "Money was given back", backText: "It comes off today's money, and the day it was paid stays as it was.", voidDo: "Undo this payment",
    offAsk: "Write off", offTitle: "Write off {amount} from {name}?", offText: "Use this when nobody will pay it. It leaves the unpaid bills and can't be brought back. What was already paid stays.", offPlace: "Moved to another city",
    what: "What is it for?", whatPlace: "Personal training, protein, locker…", total: "Full price (₹)",
  },
  hi: {
    cash: "कैश", upi: "UPI", card: "कार्ड", bank: "बैंक", method: "कैसे दिए", now: "अभी कितने पैसे लिए (₹)", reference: "UPI / रसीद नंबर (ज़रूरी नहीं)", refHint: "एक ही नंबर दो बार सेव नहीं होगा।", date: "तारीख",
    save: "पेमेंट सेव करें", cancel: "रद्द करें", close: "बंद करें", left: "{amount} अभी बाकी रहेंगे।", showQr: "UPI QR दिखाएँ", scan: "उनसे यह स्कैन करके {amount} देने को कहें। पैसे आ गए, यह देखकर सेव करें।",
    collect: "पैसे लें", bill: "बिल", billed: "{date}", of: "{amount} में से", due: "{amount} बाकी", paid: "मिले", receipt: "रसीद", undo: "वापस लें",
    voided: "रद्द की गई एंट्री", refunded: "पैसे लौटाए", collected: "बाकी पैसे बाद में मिले", restOf: "पहले के बाकी पैसे",
    whatsapp: "WhatsApp पर भेजें", copy: "कॉपी करें", copied: "कॉपी हो गया", noConsent: "इन्होंने WhatsApp मैसेज के लिए हाँ नहीं कहा है। आप टेक्स्ट कॉपी कर सकते हैं।",
    voidTitle: "{name} के {amount} की एंट्री रद्द करें?", voidText: "यह सूची में कटी हुई दिखेगी और कमाई में नहीं गिनी जाएगी।", why: "वजह (एक्टिविटी लॉग में रहेगी)", whyPlace: "गलत रकम लिख दी", returned: "पैसे लौटा दिए", backText: "यह रकम आज के पैसों में से घटेगी। जिस दिन मिली थी, उस दिन का हिसाब वैसा ही रहेगा।", voidDo: "एंट्री रद्द करें",
    offAsk: "माफ़ करें", offTitle: "{name} के {amount} माफ़ करें?", offText: "जब ये पैसे अब मिलने वाले न हों। बिल बाकी की सूची से हट जाएगा और वापस नहीं आएगा। जो पैसे मिल चुके हैं, वे बने रहेंगे।", offPlace: "दूसरे शहर चले गए",
    what: "किस चीज़ के पैसे?", whatPlace: "पर्सनल ट्रेनिंग, प्रोटीन, लॉकर…", total: "पूरा दाम (₹)",
  },
};
export const METHODS = ["cash", "upi", "card", "bank"] as const;
export type Method = (typeof METHODS)[number];
export const useMoneyWords = () => useWords(words);

const isMethod = (m: string): m is Method => (METHODS as readonly string[]).includes(m);
const today = (zone?: string) => new Date().toLocaleDateString("en-CA", { timeZone: zone });

/** Money for an unpaid bill, for the rest of an earlier payment, or for something else. */
export type Target = { kind: "invoice"; invoice: Invoice } | { kind: "payment"; payment: Payment } | { kind: "other"; member_id: string; member_name: string };

export function TakePayment({ target, onSaved, onCancel }: { target: Target; onSaved: (payment: Payment) => void; onCancel: () => void }) {
  const w = useMoneyWords();
  const zone = useSession().user?.gym?.timezone;
  const memberId = target.kind === "invoice" ? target.invoice.member_id : target.kind === "payment" ? target.payment.member_id : target.member_id;
  const owed = target.kind === "invoice" ? num(target.invoice.due_amount) : target.kind === "payment" ? num(target.payment.due_amount) : null;
  const [form, setForm] = useState({ paid: owed === null ? "" : String(owed), total: "", note: "", method: "cash" as Method, reference: "", date: today(zone) });
  const [qr, setQr] = useState<{ svg: string; amount: string } | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const price = owed ?? (num(form.total) || num(form.paid));
  const left = price - num(form.paid);

  async function save(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    const how = { payment_method: form.method, reference: form.reference.trim() || null, payment_date: form.date };
    try {
      onSaved(
        target.kind === "payment"
          ? await post<Payment>(`/payments/${target.payment.id}/settle`, { ...how, paid_amount: form.paid })
          : await post<Payment>("/payments", {
              ...how, member_id: memberId, invoice_id: target.kind === "invoice" ? target.invoice.id : null, note: form.note.trim() || null,
              // On a bill, this entry is only what was paid now; the rest stays due on the bill.
              amount: target.kind === "invoice" ? form.paid : String(price), paid_amount: form.paid,
            }),
      );
    } catch (e) {
      setError(errorText(e));
      setBusy(false);
    }
  }

  async function showQr() {
    setError("");
    try {
      const link = await api<{ qr_svg: string }>(`/payments/upi-link?member_id=${memberId}&amount=${form.paid}`);
      setQr({ svg: link.qr_svg, amount: form.paid });
    } catch (e) {
      setError(errorText(e));
    }
  }

  return (
    <form onSubmit={save} className="mt-3 rounded-2xl bg-canvas p-4">
      <ErrorBox message={error} />
      <div className="grid gap-3 sm:grid-cols-2">
        {target.kind === "other" ? (
          <>
            <Field label={w("what")} className="sm:col-span-2"><Input required maxLength={300} placeholder={w("whatPlace")} value={form.note} onChange={(e) => setForm({ ...form, note: e.target.value })} /></Field>
            <Field label={w("total")}><Input type="number" inputMode="decimal" min={0} step="0.01" value={form.total} placeholder={form.paid} onChange={(e) => setForm({ ...form, total: e.target.value })} /></Field>
          </>
        ) : null}
        <Field label={w("now")}><Input required type="number" inputMode="decimal" min={0.01} max={owed ?? (num(form.total) || undefined)} step="0.01" value={form.paid} onChange={(e) => setForm({ ...form, paid: e.target.value })} /></Field>
        <Field label={w("date")}><Input required type="date" max={today(zone)} value={form.date} onChange={(e) => setForm({ ...form, date: e.target.value })} /></Field>
        <Chips className="sm:col-span-2" label={w("method")} value={form.method} onChange={(method) => setForm({ ...form, method })} options={METHODS.map((m) => ({ value: m, label: w(m) }))} />
        {form.method === "cash" ? null : <Field className="sm:col-span-2" label={w("reference")} hint={w("refHint")}><Input maxLength={120} autoComplete="off" value={form.reference} onChange={(e) => setForm({ ...form, reference: e.target.value })} /></Field>}
      </div>
      {form.method === "upi" && qr && qr.amount === form.paid ? (
        <div className="mt-4 flex flex-wrap items-center gap-4">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={`data:image/svg+xml;charset=utf-8,${encodeURIComponent(qr.svg)}`} alt={w("showQr")} className="size-48 flex-none rounded-2xl bg-white p-2" />
          <p className="min-w-40 flex-1 text-[15px] leading-5 text-soft">{w("scan", { amount: inr(qr.amount) })}</p>
        </div>
      ) : null}
      {num(form.paid) > 0 && left > 0.004 ? <p className="mt-3 text-[15px] font-semibold text-record">{w("left", { amount: inr(left) })}</p> : null}
      <div className="mt-4 flex flex-wrap gap-2">
        <Button type="submit" disabled={busy}>{w("save")}</Button>
        {form.method === "upi" ? <Button type="button" variant="ghost" disabled={!(num(form.paid) > 0)} onClick={showQr}><QrCode size={16} aria-hidden />{w("showQr")}</Button> : null}
        <Button type="button" variant="ghost" onClick={onCancel}>{w("cancel")}</Button>
      </div>
    </form>
  );
}

/** The receipt text, ready for WhatsApp. The desk taps send; GymFlow sends nothing itself. */
export function ReceiptBox({ paymentId, onClose }: { paymentId: string; onClose?: () => void }) {
  const w = useMoneyWords();
  const [receipt, setReceipt] = useState<Receipt | null>(null);
  const [error, setError] = useState("");
  const [copied, setCopied] = useState(false);
  useEffect(() => {
    setReceipt(null);
    api<Receipt>(`/payments/${paymentId}/receipt`).then(setReceipt).catch((e) => setError(errorText(e)));
  }, [paymentId]);
  return (
    <div className="mt-3 rounded-2xl bg-canvas p-4">
      <ErrorBox message={error} />
      {receipt ? (
        <>
          <p className="whitespace-pre-line break-words text-[15px] leading-[22px]">{receipt.message}</p>
          {receipt.whatsapp_link ? null : <p className="mt-2 text-sm leading-[18px] text-muted">{w("noConsent")}</p>}
          <div className="mt-3 flex flex-wrap gap-2">
            {receipt.whatsapp_link ? <a href={receipt.whatsapp_link} target="_blank" rel="noreferrer" className={buttonClass()}><MessageCircle size={16} aria-hidden />{w("whatsapp")}</a> : null}
            <Button variant="ghost" onClick={() => navigator.clipboard?.writeText(receipt.message).then(() => setCopied(true)).catch(() => undefined)}><Copy size={16} aria-hidden />{copied ? w("copied") : w("copy")}</Button>
            {onClose ? <Button variant="ghost" onClick={onClose}>{w("close")}</Button> : null}
          </div>
        </>
      ) : error ? null : <div className="h-24 animate-pulse rounded-xl bg-raised motion-reduce:animate-none" />}
    </div>
  );
}

/** One unpaid bill, with the form to take the money right under it. */
export function BillRow({ invoice: i, name, onSaved, onClosed }: { invoice: Invoice; name?: boolean; onSaved: (payment: Payment) => void; onClosed: () => void }) {
  const { lang } = useI18n();
  const w = useMoneyWords();
  const owner = useSession().user?.role.name === "gym_owner";
  const [open, setOpen] = useState<"collect" | "off" | null>(null);
  const about = [said(i.description ?? "", lang), i.issued_on ? shortDay(i.issued_on, lang) : ""];
  return (
    <ListRow
      title={name ? <Link href={`/members/${i.member_id}`} className="hover:underline">{i.member_name}</Link> : said(i.description ?? "", lang) || i.invoice_number}
      sub={<>{(name ? about : about.slice(1)).filter(Boolean).join(", ")}, <Link href={`/invoices/${i.id}`} className="underline underline-offset-4">{w("bill")} {i.invoice_number}</Link></>}
      side={<><div className="text-lg font-extrabold tabular-nums">{inr(i.due_amount)}</div>{num(i.due_amount) < num(i.amount) ? <div className="text-soft">{w("of", { amount: inr(i.amount) })}</div> : null}</>}
      actions={open ? null : (
        <>
          <Button variant="ghost" className="max-sm:flex-1" onClick={() => setOpen("collect")}>{w("collect")}</Button>
          {owner ? <Button variant="ghost" className="max-sm:flex-1" onClick={() => setOpen("off")}>{w("offAsk")}</Button> : null}
        </>
      )}
    >
      {open === "collect" ? <TakePayment target={{ kind: "invoice", invoice: i }} onCancel={() => setOpen(null)} onSaved={(p) => { setOpen(null); onSaved(p); }} /> : null}
      {open === "off" ? <WriteOff invoice={i} onCancel={() => setOpen(null)} onDone={() => { setOpen(null); onClosed(); }} /> : null}
    </ListRow>
  );
}

/** Owner only: nobody will pay the rest of this bill. */
function WriteOff({ invoice: i, onDone, onCancel }: { invoice: Invoice; onDone: () => void; onCancel: () => void }) {
  const w = useMoneyWords();
  const [reason, setReason] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    try {
      await post(`/invoices/${i.id}/write-off`, { reason });
      onDone();
    } catch (e) {
      setError(errorText(e));
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} className="mt-3 rounded-2xl bg-canvas p-4">
      <SectionTitle>{w("offTitle", { amount: inr(i.due_amount), name: i.member_name })}</SectionTitle>
      <p className="mb-3 text-[15px] leading-5 text-soft">{w("offText")}</p>
      <ErrorBox message={error} />
      <Field label={w("why")}><Input required minLength={2} maxLength={255} value={reason} onChange={(e) => setReason(e.target.value)} placeholder={w("offPlace")} /></Field>
      <div className="mt-3 flex flex-wrap gap-2">
        <Button type="submit" variant="danger" disabled={busy}>{w("offAsk")}</Button>
        <Button type="button" variant="ghost" onClick={onCancel}>{w("cancel")}</Button>
      </div>
    </form>
  );
}

export function PaymentRow({ payment: p, name, onChanged }: { payment: Payment; name?: boolean; onChanged: (payment?: Payment) => void }) {
  const { lang } = useI18n();
  const w = useMoneyWords();
  const owner = useSession().user?.role.name === "gym_owner";
  const [open, setOpen] = useState<"receipt" | "collect" | "void" | null>(null);
  const gone = p.status === "void";
  const due = !gone && num(p.due_amount) > 0;
  const method = isMethod(p.payment_method) ? w(p.payment_method) : p.payment_method;
  const sub = [shortDay(p.payment_date, lang), method, p.reference ?? "", p.settles_payment_id ? w("restOf") : said(p.note ?? "", lang)].filter(Boolean).join(", ");
  return (
    <ListRow
      title={<span className={cn(gone && "text-muted line-through")}>{name ? <Link href={`/members/${p.member_id}`} className="hover:underline">{p.member_name}</Link> : inr(p.paid_amount)}</span>}
      sub={<>{sub}{p.invoice_id ? <>, <Link href={`/invoices/${p.invoice_id}`} className="underline underline-offset-4">{w("bill")}</Link></> : null}{gone && p.void_reason ? <>, {p.void_reason}</> : null}</>}
      side={
        <span className="flex flex-wrap items-center justify-end gap-2">
          {due ? <Badge tone="warn">{w("due", { amount: inr(p.due_amount) })}</Badge> : null}
          {gone ? <Badge>{p.refunded ? w("refunded") : w("voided")}</Badge> : null}
          {name ? <span className={cn("text-lg font-extrabold tabular-nums", gone && "text-muted line-through")}>{inr(p.paid_amount)}</span> : null}
        </span>
      }
      actions={gone ? null : (
        <>
          {due ? <Button variant="ghost" className="max-sm:flex-1" onClick={() => setOpen(open === "collect" ? null : "collect")}>{w("collect")}</Button> : null}
          <Button variant="ghost" className="max-sm:flex-1" aria-expanded={open === "receipt"} onClick={() => setOpen(open === "receipt" ? null : "receipt")}>{w("receipt")}</Button>
          {owner ? <Button variant="ghost" className="max-sm:flex-1" aria-expanded={open === "void"} onClick={() => setOpen(open === "void" ? null : "void")}>{w("undo")}</Button> : null}
        </>
      )}
    >
      {open === "receipt" ? <ReceiptBox paymentId={p.id} onClose={() => setOpen(null)} /> : null}
      {open === "collect" ? <TakePayment target={{ kind: "payment", payment: p }} onCancel={() => setOpen(null)} onSaved={(saved) => { setOpen(null); onChanged(saved); }} /> : null}
      {open === "void" ? <UndoPayment payment={p} onCancel={() => setOpen(null)} onDone={() => { setOpen(null); onChanged(); }} /> : null}
    </ListRow>
  );
}

/** Owner only: a payment entered by mistake, or money given back. It stays in the list, crossed out. */
function UndoPayment({ payment, onDone, onCancel }: { payment: Payment; onDone: () => void; onCancel: () => void }) {
  const w = useMoneyWords();
  const [reason, setReason] = useState("");
  const [refunded, setRefunded] = useState(false);
  const [error, setError] = useState("");

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    try {
      await post(`/payments/${payment.id}/void`, { reason, refunded });
      onDone();
    } catch (e) {
      setError(errorText(e));
    }
  }

  return (
    <form onSubmit={submit} className="mt-3 rounded-2xl bg-canvas p-4">
      <SectionTitle>{w("voidTitle", { amount: inr(payment.paid_amount), name: payment.member_name })}</SectionTitle>
      <p className="mb-3 text-[15px] leading-5 text-soft">{refunded ? w("backText") : w("voidText")}</p>
      <ErrorBox message={error} />
      <Field label={w("why")}><Input required minLength={2} maxLength={255} value={reason} onChange={(e) => setReason(e.target.value)} placeholder={w("whyPlace")} /></Field>
      <label className="mt-3 flex min-h-11 items-center gap-3 text-[15px] font-medium"><input type="checkbox" className="size-5" checked={refunded} onChange={(e) => setRefunded(e.target.checked)} />{w("returned")}</label>
      <div className="mt-2 flex flex-wrap gap-2">
        <Button type="submit" variant="danger">{w("voidDo")}</Button>
        <Button type="button" variant="ghost" onClick={onCancel}>{w("cancel")}</Button>
      </div>
    </form>
  );
}
