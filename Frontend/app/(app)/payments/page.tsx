"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { Ban, HandCoins, Link2, Plus, Printer, X } from "lucide-react";
import { allMembers, api, post } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { useSession } from "@/lib/session";
import type { Invoice, Member, Payment } from "@/lib/types";
import { inr, num } from "@/lib/types";
import { Badge, Button, Card, ErrorBox, Field, Input, Notice, PageHeader, Select, Table, errorText } from "@/components/ui";

const today = () => new Date().toLocaleDateString("en-CA");
const blank = () => ({ member_id: "", invoice_id: "", amount: "", paid_amount: "", payment_method: "upi", reference: "", payment_date: today(), note: "" });

export default function PaymentsPage() {
  const { t } = useI18n();
  const { user } = useSession();
  const isOwner = user?.role.name === "gym_owner";
  const [payments, setPayments] = useState<Payment[]>([]);
  const [invoices, setInvoices] = useState<Invoice[]>([]);
  const [settling, setSettling] = useState<Payment | null>(null);
  const [voiding, setVoiding] = useState<Payment | null>(null);
  const [members, setMembers] = useState<Member[]>([]);
  const [duesOnly, setDuesOnly] = useState(false);
  const [form, setForm] = useState(blank());
  const [upi, setUpi] = useState<{ uri: string; text: string } | null>(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const names = useMemo(() => Object.fromEntries(members.map((m) => [m.id, m])), [members]);

  const load = useCallback(async () => {
    try {
      const [p, inv] = await Promise.all([api<Payment[]>(`/payments?limit=100${duesOnly ? "&has_due=true" : ""}`), api<Invoice[]>("/invoices?unpaid=true&limit=50")]);
      setPayments(p);
      setInvoices(inv);
    } catch (e) {
      setError(errorText(e));
    }
  }, [duesOnly]);
  useEffect(() => { load(); }, [load]);
  useEffect(() => {
    allMembers<Member>().then((m) => {
      setMembers(m);
      setForm((f) => ({ ...f, member_id: f.member_id || m[0]?.id || "" }));
    }).catch(() => undefined);
  }, []);

  const invoice = invoices.find((i) => i.id === form.invoice_id);
  const due = invoice ? num(invoice.due_amount) - num(form.amount) : num(form.amount) - num(form.paid_amount);

  async function record(event: React.FormEvent) {
    event.preventDefault();
    try {
      // Against an invoice the whole entry is what was paid now; the rest stays due on the invoice.
      const paid = invoice ? form.amount : form.paid_amount || form.amount;
      await post("/payments", { ...form, invoice_id: form.invoice_id || null, reference: form.reference || null, note: form.note || null, paid_amount: paid });
      setNotice("Payment recorded.");
      setForm({ ...blank(), member_id: form.member_id });
      load();
    } catch (e) {
      setError(errorText(e));
    }
  }

  async function makeUpiLink(memberId: string, amount: string) {
    try {
      const link = await api<{ upi_uri: string; payee: string }>(`/payments/upi-link?member_id=${memberId}&amount=${amount}`);
      const member = names[memberId];
      const text = `Hi ${member?.name ?? ""}, please pay ${inr(amount)} to ${link.payee} by UPI: ${link.upi_uri}`;
      setUpi({ uri: link.upi_uri, text });
      setError("");
    } catch (e) {
      setError(errorText(e));
    }
  }

  const waLink = (memberId: string, text: string) => {
    const digits = (names[memberId]?.mobile_number ?? "").replace(/\D/g, "");
    const number = digits.length === 10 ? `91${digits}` : digits;
    return `https://wa.me/${number}?text=${encodeURIComponent(text)}`;
  };

  return (
    <section>
      <PageHeader title={t("payments.title")} sub={t("payments.sub")} />
      <ErrorBox message={error} />
      <Notice message={notice} />
      <Card className="mb-4 p-4">
        <form onSubmit={record} className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4 lg:items-end">
          <Field label={t("member")}><Select value={form.member_id} onChange={(e) => setForm({ ...form, member_id: e.target.value, invoice_id: "" })}>{members.map((m) => <option key={m.id} value={m.id}>{m.name}</option>)}</Select></Field>
          <Field label={invoice ? "Paid now (₹)" : "Amount (₹)"}>
            <Input required type="number" min={0} max={invoice ? num(invoice.due_amount) : undefined} step="0.01" value={form.amount} onChange={(e) => setForm({ ...form, amount: e.target.value })} />
          </Field>
          {invoice ? null : (
            <Field label="Paid now (₹)"><Input type="number" min={0} step="0.01" placeholder="Full amount" value={form.paid_amount} onChange={(e) => setForm({ ...form, paid_amount: e.target.value })} /></Field>
          )}
          <Field label="Method">
            <Select value={form.payment_method} onChange={(e) => setForm({ ...form, payment_method: e.target.value })}>
              <option value="upi">UPI</option><option value="cash">Cash</option><option value="card">Card</option><option value="bank">Bank transfer</option>
            </Select>
          </Field>
          <Field label="UPI / receipt reference"><Input value={form.reference} onChange={(e) => setForm({ ...form, reference: e.target.value })} placeholder="Optional, stops duplicates" /></Field>
          <Field label={t("date")}><Input type="date" value={form.payment_date} onChange={(e) => setForm({ ...form, payment_date: e.target.value })} /></Field>
          {form.invoice_id ? (
            <div className="text-xs font-semibold text-ember-text">For invoice {invoice?.invoice_number} ({inr(invoice?.due_amount)} due) <button type="button" className="ml-1 underline" onClick={() => setForm({ ...form, invoice_id: "" })}>remove</button></div>
          ) : null}
          <div className="text-sm font-semibold">{(invoice || form.paid_amount) && due > 0 ? <span className="text-red-400">Due after this: {inr(due)}</span> : <span className="text-muted">No due</span>}</div>
          <div className="flex gap-2">
            <Button type="submit" disabled={!form.member_id || !form.amount}><Plus size={16} />Record</Button>
            <Button type="button" variant="ghost" disabled={!form.member_id || !(num(form.amount) > 0)} onClick={() => makeUpiLink(form.member_id, form.amount)}><Link2 size={16} />UPI link</Button>
          </div>
        </form>
        {upi ? (
          <div className="mt-4 rounded-md border border-border bg-white/[0.03] p-3 text-sm">
            <div className="break-all font-mono text-xs">{upi.uri}</div>
            <div className="mt-2 flex flex-wrap gap-2">
              <a className="font-semibold text-ember-text underline" href={upi.uri}>Open in UPI app</a>
              <a className="font-semibold text-ember-text underline" href={waLink(form.member_id, upi.text)} target="_blank" rel="noreferrer">Send on WhatsApp</a>
            </div>
          </div>
        ) : null}
      </Card>
      {voiding ? <VoidPayment payment={voiding} name={names[voiding.member_id]?.name ?? ""} onDone={(msg) => { setVoiding(null); if (msg) setNotice(msg); load(); }} onError={setError} /> : null}
      {settling ? <SettleDue payment={settling} name={names[settling.member_id]?.name ?? ""} onDone={(msg) => { setSettling(null); if (msg) setNotice(msg); load(); }} onError={setError} /> : null}
      {invoices.length ? (
        <>
          <h2 className="mb-2 text-lg font-bold">Unpaid invoices</h2>
          <Card className="mb-4 overflow-hidden">
            <Table head={["Invoice", t("member"), "Issued", "Amount", "Still due", "Status", ""]} minWidth={760}>
              {invoices.map((i) => (
                <tr key={i.id} className="border-t border-border">
                  <td className="p-3 font-mono text-xs">{i.invoice_number}</td>
                  <td className="p-3 font-semibold">{i.member_name}</td>
                  <td className="p-3">{i.issued_on ?? "—"}</td>
                  <td className="p-3">{inr(i.amount)}</td>
                  <td className="p-3 font-semibold text-red-400">{inr(i.due_amount)}</td>
                  <td className="p-3"><Badge tone={i.status === "partial" ? "warn" : "neutral"}>{i.status}</Badge></td>
                  <td className="p-3 text-right">
                    <div className="flex justify-end gap-1">
                      <Link href={`/invoices/${i.id}`} className="inline-flex h-8 items-center gap-1 rounded-md border border-border px-2 text-xs font-semibold hover:bg-white/5"><Printer size={14} />Print</Link>
                      <Button variant="ghost" className="h-8 px-2 text-xs" onClick={() => { setForm({ ...blank(), member_id: i.member_id, invoice_id: i.id, amount: String(num(i.due_amount)) }); window.scrollTo({ top: 0, behavior: "smooth" }); }}>
                        Record payment
                      </Button>
                    </div>
                  </td>
                </tr>
              ))}
            </Table>
          </Card>
        </>
      ) : null}
      <div className="mb-2 flex items-center gap-2 text-sm font-semibold">
        <input id="dues" type="checkbox" checked={duesOnly} onChange={(e) => setDuesOnly(e.target.checked)} />
        <label htmlFor="dues">Only payments with dues</label>
      </div>
      <Card className="overflow-hidden">
        <Table head={[t("date"), t("member"), "Method", "Amount", "Paid", "Due", ""]} minWidth={760}>
          {payments.map((p) => {
            const isVoid = p.status === "void";
            return (
              <tr key={p.id} className={`border-t border-border ${isVoid ? "text-muted line-through decoration-zinc-500" : ""}`}>
                <td className="p-3">{p.payment_date}</td>
                <td className="p-3 font-semibold">{names[p.member_id]?.name ?? "—"}</td>
                <td className="p-3">
                  <Badge>{p.payment_method.toUpperCase()}</Badge>
                  {isVoid ? <span className="ml-1 no-underline"><Badge tone="bad">{p.refunded ? "Refunded" : "Voided"}</Badge></span> : null}
                  {p.invoice_id ? <Link href={`/invoices/${p.invoice_id}`} className="ml-1 text-xs text-ember-text underline">invoice</Link> : null}
                </td>
                <td className="p-3">{inr(p.amount)}</td>
                <td className="p-3 text-ember-text">{inr(p.paid_amount)}</td>
                <td className="p-3 font-semibold text-red-400">{num(p.due_amount) > 0 ? inr(p.due_amount) : "—"}</td>
                <td className="p-3 text-right">
                  <div className="flex justify-end gap-1">
                    {!isVoid && num(p.due_amount) > 0 ? (
                      <>
                        <Button variant="ghost" className="h-8 px-2 text-xs" onClick={() => makeUpiLink(p.member_id, p.due_amount)}>Ask for due</Button>
                        <Button className="h-8 px-2 text-xs" onClick={() => setSettling(p)}><HandCoins size={14} />Collect due</Button>
                      </>
                    ) : p.settles_payment_id ? <span className="self-center text-xs text-muted">Due collected</span> : null}
                    {isOwner && !isVoid ? (
                      <Button variant="danger" className="h-8 px-2 text-xs" onClick={() => setVoiding(p)} aria-label="Void or refund"><Ban size={14} /></Button>
                    ) : null}
                  </div>
                  {isVoid && p.void_reason ? <div className="mt-1 text-xs no-underline">{p.void_reason}</div> : null}
                </td>
              </tr>
            );
          })}
        </Table>
      </Card>
    </section>
  );
}

/** Collect (part of) what is still owed on an earlier payment. The dashboard's dues go down by this amount. */
function SettleDue({ payment, name, onDone, onError }: { payment: Payment; name: string; onDone: (notice?: string) => void; onError: (m: string) => void }) {
  const [form, setForm] = useState({ paid_amount: String(num(payment.due_amount)), payment_method: "cash", reference: "", payment_date: today() });

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    try {
      await post(`/payments/${payment.id}/settle`, { ...form, reference: form.reference || null });
      const left = num(payment.due_amount) - num(form.paid_amount);
      onDone(left > 0 ? `Collected ${inr(form.paid_amount)} from ${name}. ${inr(left)} is still due.` : `Collected ${inr(form.paid_amount)} from ${name}. Nothing is due now.`);
    } catch (e) {
      onError(errorText(e));
    }
  }

  return (
    <Card className="mb-4 p-4">
      <div className="mb-3 flex items-center justify-between">
        <div className="font-bold">Collect due from {name}: {inr(payment.due_amount)} left from {payment.payment_date}</div>
        <Button variant="ghost" onClick={() => onDone()}><X size={16} />Close</Button>
      </div>
      <form onSubmit={submit} className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5 lg:items-end">
        <Field label="Collected now (₹)"><Input type="number" required min={0.01} max={num(payment.due_amount)} step="0.01" value={form.paid_amount} onChange={(e) => setForm({ ...form, paid_amount: e.target.value })} /></Field>
        <Field label="Method">
          <Select value={form.payment_method} onChange={(e) => setForm({ ...form, payment_method: e.target.value })}>
            <option value="cash">Cash</option><option value="upi">UPI</option><option value="card">Card</option><option value="bank">Bank transfer</option>
          </Select>
        </Field>
        <Field label="UPI / receipt reference"><Input value={form.reference} onChange={(e) => setForm({ ...form, reference: e.target.value })} placeholder="Optional" /></Field>
        <Field label="Date"><Input type="date" value={form.payment_date} onChange={(e) => setForm({ ...form, payment_date: e.target.value })} /></Field>
        <Button type="submit"><HandCoins size={16} />Record</Button>
      </form>
    </Card>
  );
}

/** Owner only: a payment entered by mistake, or money given back. It stays in the list, struck out. */
function VoidPayment({ payment, name, onDone, onError }: { payment: Payment; name: string; onDone: (notice?: string) => void; onError: (m: string) => void }) {
  const [reason, setReason] = useState("");
  const [refunded, setRefunded] = useState(false);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    try {
      await post(`/payments/${payment.id}/void`, { reason, refunded });
      onDone(`${inr(payment.paid_amount)} from ${name} ${refunded ? "marked refunded" : "voided"}. It no longer counts in revenue${payment.invoice_id ? " and is due again on the invoice" : ""}.`);
    } catch (e) {
      onError(errorText(e));
    }
  }

  return (
    <Card className="mb-4 border-red-500/30 p-4">
      <div className="mb-3 flex items-center justify-between">
        <div className="font-bold">Void {inr(payment.paid_amount)} from {name} ({payment.payment_date})</div>
        <Button variant="ghost" onClick={() => onDone()}><X size={16} />Close</Button>
      </div>
      <form onSubmit={submit} className="grid gap-3 sm:grid-cols-[1fr_auto_auto] sm:items-end">
        <Field label="Reason (kept in the activity log)"><Input required minLength={2} maxLength={255} value={reason} onChange={(e) => setReason(e.target.value)} placeholder="Typed the wrong amount / money returned to member" /></Field>
        <label className="flex h-10 items-center gap-2 text-sm font-semibold">
          <input type="checkbox" checked={refunded} onChange={(e) => setRefunded(e.target.checked)} />
          Money was given back
        </label>
        <Button type="submit" variant="danger"><Ban size={16} />{refunded ? "Mark refunded" : "Void payment"}</Button>
      </form>
    </Card>
  );
}
