"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { Printer } from "lucide-react";
import { api } from "@/lib/api";
import type { InvoiceDetail } from "@/lib/types";
import { num } from "@/lib/types";
import { Badge, Button, ErrorBox, errorText } from "@/components/ui";

// Invoices always show paise: ₹76.20, not ₹76.2.
const inr = (v: Parameters<typeof num>[0]) => `₹${num(v).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;

/** A printable invoice (A4). With a GSTIN it is a tax invoice with CGST and SGST shown. */
export default function InvoicePage() {
  const { id } = useParams<{ id: string }>();
  const [inv, setInv] = useState<InvoiceDetail | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api<InvoiceDetail>(`/invoices/${id}`).then(setInv).catch((e) => setError(errorText(e)));
  }, [id]);

  if (!inv) return <ErrorBox message={error} />;
  const gst = inv.tax_amount !== null;
  const paid = inv.payments.filter((p) => p.status === "ok").reduce((sum, p) => sum + num(p.paid_amount), 0);
  const rate = num(inv.gst_rate);

  return (
    <section className="mx-auto max-w-3xl">
      <div className="mb-4 flex items-center justify-between print:hidden">
        <Badge tone={inv.status === "paid" ? "good" : inv.status === "pending" || inv.status === "partial" ? "warn" : "neutral"}>{inv.status.replace("_", " ")}</Badge>
        <Button onClick={() => window.print()}><Printer size={16} />Print or save as PDF</Button>
      </div>
      <article className="print-paper rounded-xl border border-border bg-panel p-8 text-[15px] print:rounded-none print:border-0 print:p-0">
        <header className="flex flex-wrap justify-between gap-4 border-b border-border pb-4">
          <div>
            <h1 className="text-xl font-bold">{inv.gym.name}</h1>
            <div className="text-muted">{[inv.gym.address, inv.gym.city].filter(Boolean).join(", ")}</div>
            <div className="text-muted">{inv.gym.mobile}, {inv.gym.email}</div>
            {inv.gym.gstin ? <div className="mt-1 font-semibold">GSTIN: {inv.gym.gstin}</div> : null}
          </div>
          <div className="text-right">
            <div className="text-lg font-bold">{gst ? "Tax invoice" : "Invoice"}</div>
            <div>No. <span className="font-mono">{inv.invoice_number}</span></div>
            <div>Date: {inv.issued_on ?? "—"}</div>
          </div>
        </header>
        <div className="mt-4">
          <div className="text-sm font-semibold uppercase text-muted">Billed to</div>
          <div className="font-semibold">{inv.member.name}</div>
          {inv.member.mobile_number ? <div className="text-muted">{inv.member.mobile_number}</div> : null}
          {inv.member.address ? <div className="text-muted">{inv.member.address}</div> : null}
        </div>
        <table className="mt-6 w-full text-left">
          <thead className="border-b border-border text-sm uppercase text-muted">
            <tr><th className="py-2">Description</th>{gst ? <th className="py-2">SAC</th> : null}<th className="py-2 text-right">Amount</th></tr>
          </thead>
          <tbody>
            <tr className="border-b border-border">
              <td className="py-2">{inv.line}</td>
              {gst ? <td className="py-2">{inv.sac}</td> : null}
              <td className="py-2 text-right">{inr(gst ? inv.taxable_amount : inv.amount)}</td>
            </tr>
          </tbody>
        </table>
        <dl className="ml-auto mt-4 w-full max-w-xs space-y-1">
          {gst ? (
            <>
              <Row label="Taxable value" value={inr(inv.taxable_amount)} />
              <Row label={`CGST ${rate / 2}%`} value={inr(inv.cgst)} />
              <Row label={`SGST ${rate / 2}%`} value={inr(inv.sgst)} />
            </>
          ) : null}
          <Row label="Total" value={inr(inv.amount)} strong />
          <Row label="Paid" value={inr(paid)} />
          <Row label="Balance due" value={inr(inv.due_amount)} strong />
        </dl>
        {inv.payments.length ? (
          <div className="mt-6">
            <div className="text-sm font-semibold uppercase text-muted">Payments</div>
            <ul className="mt-1 space-y-0.5">
              {inv.payments.map((p) => (
                <li key={p.id} className={p.status === "void" ? "text-muted line-through" : ""}>
                  {p.payment_date}, {p.payment_method.toUpperCase()}, {inr(p.paid_amount)}{p.reference ? `, ref ${p.reference}` : ""}{p.status === "void" ? ` (${p.refunded ? "refunded" : "voided"})` : ""}
                </li>
              ))}
            </ul>
          </div>
        ) : null}
        <footer className="mt-8 border-t border-border pt-3 text-sm text-muted">
          {gst ? "Place of supply: same state as the gym (CGST + SGST). " : ""}This is a computer-generated invoice and needs no signature.
        </footer>
      </article>
    </section>
  );
}

function Row({ label, value, strong }: { label: string; value: string; strong?: boolean }) {
  return (
    <div className={`flex justify-between ${strong ? "font-bold" : ""}`}>
      <dt>{label}</dt>
      <dd>{value}</dd>
    </div>
  );
}
