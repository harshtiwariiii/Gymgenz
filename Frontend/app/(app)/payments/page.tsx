"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { Payment } from "@/lib/types";
import { Card } from "@/components/ui";

export default function PaymentsPage() {
  const [payments, setPayments] = useState<Payment[]>([]);
  useEffect(() => { api<Payment[]>("/payments").then(setPayments).catch(console.error); }, []);
  return (
    <section>
      <h1 className="text-2xl font-bold">Payments</h1>
      <p className="mb-5 text-sm text-muted">Manual payment tracking for cash, UPI, card, and bank payments.</p>
      <Card className="overflow-hidden"><table className="w-full text-left text-sm"><thead className="bg-slate-50 text-xs uppercase text-muted"><tr><th className="p-3">Date</th><th className="p-3">Method</th><th className="p-3">Amount</th><th className="p-3">Paid</th><th className="p-3">Due</th></tr></thead><tbody>{payments.map((p) => <tr key={p.id} className="border-t border-border"><td className="p-3">{p.payment_date}</td><td className="p-3 font-semibold">{p.payment_method}</td><td className="p-3">₹{Number(p.amount).toLocaleString()}</td><td className="p-3 text-brand">₹{Number(p.paid_amount).toLocaleString()}</td><td className="p-3 text-red-700">₹{Number(p.due_amount).toLocaleString()}</td></tr>)}</tbody></table></Card>
    </section>
  );
}
