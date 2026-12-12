import type { Metadata } from "next";
import Link from "next/link";
import { Check } from "lucide-react";
import { INCLUDED, PLANS } from "@/lib/site";

export const metadata: Metadata = {
  title: "Pricing",
  description: "GymFlow is free for up to 50 members. Basic is ₹299 a month for 300 members, Pro is ₹599 a month with no limits. Paid plans start with a 14-day trial.",
  alternates: { canonical: "/pricing" },
};

export default function PricingPage() {
  return (
    <div className="mx-auto max-w-6xl px-4 py-12">
      <h1 className="text-4xl font-bold text-ink">Pricing</h1>
      <p className="mt-2 max-w-2xl text-lg text-muted">Pay monthly by UPI. Paid plans start with a 14-day trial. If a payment lapses your gym moves to Starter and nothing is deleted.</p>
      <div className="mt-8 grid gap-4 md:grid-cols-3">
        {PLANS.map((p) => (
          <section key={p.code} aria-labelledby={`plan-${p.code}`} className={`flex flex-col rounded-lg border bg-white p-6 ${p.code === "basic" ? "border-2 border-brand" : "border-border"}`}>
            {p.code === "basic" ? <div className="mb-2 w-fit rounded-full bg-teal-50 px-2 py-0.5 text-xs font-semibold text-brand">Most gyms start here</div> : null}
            <h2 id={`plan-${p.code}`} className="text-xl font-bold text-ink">{p.name}</h2>
            <div className="mt-2 text-4xl font-bold text-ink">{p.price ? `₹${p.price}` : "₹0"}<span className="text-base font-normal text-muted"> / month</span></div>
            <p className="mt-2 text-sm text-muted">{p.blurb}</p>
            <ul className="mt-5 space-y-2 text-sm">
              {[p.members, p.staff, ...p.extras].map((item) => (
                <li key={item} className="flex gap-2"><Check size={16} className="mt-0.5 shrink-0 text-brand" aria-hidden />{item}</li>
              ))}
            </ul>
            <div className="mt-auto pt-6">
              <Link href="/contact" className={`block rounded-md px-4 py-2.5 text-center font-semibold ${p.code === "basic" ? "bg-brand text-white hover:bg-teal-800" : "border border-border text-ink hover:border-brand"}`}>
                {p.price ? "Start a 14-day trial" : "Start free"}
              </Link>
            </div>
          </section>
        ))}
      </div>
      <section className="mt-10 rounded-lg border border-border bg-white p-6">
        <h2 className="text-lg font-bold text-ink">In every plan</h2>
        <ul className="mt-3 grid gap-2 text-sm sm:grid-cols-2 lg:grid-cols-3">
          {INCLUDED.map((item) => <li key={item} className="flex gap-2"><Check size={16} className="mt-0.5 shrink-0 text-brand" aria-hidden />{item}</li>)}
        </ul>
      </section>
      <p className="mt-6 text-sm text-muted">Prices are per gym per month. Switching to a bigger plan in the middle of a month keeps the days you already paid for, converted at the new price.</p>
    </div>
  );
}
