"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { Link2, Plus } from "lucide-react";
import { api, post } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import type { Member, Payment } from "@/lib/types";
import { inr, num } from "@/lib/types";
import { Badge, Button, Card, ErrorBox, Field, Input, Notice, PageHeader, Select, Table, errorText } from "@/components/ui";

const blank = () => ({ member_id: "", amount: "", paid_amount: "", payment_method: "upi", reference: "", payment_date: new Date().toLocaleDateString("en-CA"), note: "" });

export default function PaymentsPage() {
  const { t } = useI18n();
  const [payments, setPayments] = useState<Payment[]>([]);
  const [members, setMembers] = useState<Member[]>([]);
  const [duesOnly, setDuesOnly] = useState(false);
  const [form, setForm] = useState(blank());
  const [upi, setUpi] = useState<{ uri: string; text: string } | null>(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const names = useMemo(() => Object.fromEntries(members.map((m) => [m.id, m])), [members]);

  const load = useCallback(async () => {
    try {
      setPayments(await api<Payment[]>(`/payments?limit=100${duesOnly ? "&has_due=true" : ""}`));
    } catch (e) {
      setError(errorText(e));
    }
  }, [duesOnly]);
  useEffect(() => { load(); }, [load]);
  useEffect(() => {
    api<Member[]>("/members?limit=200").then((m) => {
      setMembers(m);
      setForm((f) => ({ ...f, member_id: f.member_id || m[0]?.id || "" }));
    }).catch(() => undefined);
  }, []);

  const due = num(form.amount) - num(form.paid_amount);

  async function record(event: React.FormEvent) {
    event.preventDefault();
    try {
      await post("/payments", { ...form, reference: form.reference || null, note: form.note || null, paid_amount: form.paid_amount || form.amount });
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
          <Field label={t("member")}><Select value={form.member_id} onChange={(e) => setForm({ ...form, member_id: e.target.value })}>{members.map((m) => <option key={m.id} value={m.id}>{m.name}</option>)}</Select></Field>
          <Field label="Amount (₹)"><Input required type="number" min={0} step="0.01" value={form.amount} onChange={(e) => setForm({ ...form, amount: e.target.value })} /></Field>
          <Field label="Paid now (₹)"><Input type="number" min={0} step="0.01" placeholder="Full amount" value={form.paid_amount} onChange={(e) => setForm({ ...form, paid_amount: e.target.value })} /></Field>
          <Field label="Method">
            <Select value={form.payment_method} onChange={(e) => setForm({ ...form, payment_method: e.target.value })}>
              <option value="upi">UPI</option><option value="cash">Cash</option><option value="card">Card</option><option value="bank">Bank transfer</option>
            </Select>
          </Field>
          <Field label="UPI / receipt reference"><Input value={form.reference} onChange={(e) => setForm({ ...form, reference: e.target.value })} placeholder="Optional, stops duplicates" /></Field>
          <Field label={t("date")}><Input type="date" value={form.payment_date} onChange={(e) => setForm({ ...form, payment_date: e.target.value })} /></Field>
          <div className="text-sm font-semibold">{form.paid_amount && due > 0 ? <span className="text-red-700">Due after this: {inr(due)}</span> : <span className="text-muted">No due</span>}</div>
          <div className="flex gap-2">
            <Button type="submit" disabled={!form.member_id || !form.amount}><Plus size={16} />Record</Button>
            <Button type="button" variant="ghost" disabled={!form.member_id || !(num(form.amount) > 0)} onClick={() => makeUpiLink(form.member_id, form.amount)}><Link2 size={16} />UPI link</Button>
          </div>
        </form>
        {upi ? (
          <div className="mt-4 rounded-md border border-border bg-slate-50 p-3 text-sm">
            <div className="break-all font-mono text-xs">{upi.uri}</div>
            <div className="mt-2 flex flex-wrap gap-2">
              <a className="font-semibold text-brand underline" href={upi.uri}>Open in UPI app</a>
              <a className="font-semibold text-brand underline" href={waLink(form.member_id, upi.text)} target="_blank" rel="noreferrer">Send on WhatsApp</a>
            </div>
          </div>
        ) : null}
      </Card>
      <div className="mb-2 flex items-center gap-2 text-sm font-semibold">
        <input id="dues" type="checkbox" checked={duesOnly} onChange={(e) => setDuesOnly(e.target.checked)} />
        <label htmlFor="dues">Only payments with dues</label>
      </div>
      <Card className="overflow-hidden">
        <Table head={[t("date"), t("member"), "Method", "Amount", "Paid", "Due", ""]} minWidth={760}>
          {payments.map((p) => (
            <tr key={p.id} className="border-t border-border">
              <td className="p-3">{p.payment_date}</td>
              <td className="p-3 font-semibold">{names[p.member_id]?.name ?? "—"}</td>
              <td className="p-3"><Badge>{p.payment_method.toUpperCase()}</Badge></td>
              <td className="p-3">{inr(p.amount)}</td>
              <td className="p-3 text-brand">{inr(p.paid_amount)}</td>
              <td className="p-3 font-semibold text-red-700">{num(p.due_amount) > 0 ? inr(p.due_amount) : "—"}</td>
              <td className="p-3 text-right">{num(p.due_amount) > 0 ? <Button variant="ghost" className="h-8 px-2 text-xs" onClick={() => makeUpiLink(p.member_id, p.due_amount)}>Ask for due</Button> : null}</td>
            </tr>
          ))}
        </Table>
      </Card>
    </section>
  );
}
