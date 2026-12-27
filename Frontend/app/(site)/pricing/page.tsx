import type { Metadata } from "next";
import Link from "next/link";
import { redirect } from "next/navigation";
import { Check } from "lucide-react";
import { INCLUDED, PLANS, SITE, START_HREF } from "@/lib/site";

// Closed during the pilot: NEXT_PUBLIC_PRICING_ENABLED=true (and PRICING_ENABLED on the API) opens it.
export const metadata: Metadata = SITE.pricingEnabled
  ? {
      title: "Pricing",
      description: "GymFlow is free for up to 50 members. Basic is ₹299 a month for 300 members, Pro is ₹599 a month with no limits. Paid plans start with a 14-day trial.",
      alternates: { canonical: "/pricing" },
    }
  : { title: "Pricing", robots: { index: false } };

export default function PricingPage() {
  if (!SITE.pricingEnabled) redirect(START_HREF);
  return (
    <div className="mx-auto max-w-6xl px-4 py-16">
      <div className="text-xs font-bold uppercase tracking-[0.18em] text-ember-text">Pricing</div>
      <h1 className="mt-2 text-4xl font-extrabold tracking-tight text-ink sm:text-5xl">Simple monthly pricing</h1>
      <p className="mt-3 max-w-2xl text-lg text-muted">Pay monthly by UPI. Paid plans start with a 14-day trial. If a payment lapses your gym moves to Starter and nothing is deleted.</p>
      <div className="mt-10 grid gap-4 md:grid-cols-3">
        {PLANS.map((p) => {
          const featured = p.code === "basic";
          return (
            <section key={p.code} aria-labelledby={`plan-${p.code}`} className={`flex flex-col rounded-2xl border bg-panel p-6 ${featured ? "border-ember/50 shadow-lift" : "border-border"}`}>
              {featured ? <div className="mb-3 w-fit rounded-full bg-ember/15 px-2.5 py-0.5 text-xs font-semibold text-ember-text">Most gyms start here</div> : null}
              <h2 id={`plan-${p.code}`} className="text-xl font-bold text-ink">{p.name}</h2>
              <div className="mt-2 text-4xl font-extrabold text-ink">{p.price ? `₹${p.price}` : "₹0"}<span className="text-base font-normal text-muted"> / month</span></div>
              <p className="mt-2 text-sm text-muted">{p.blurb}</p>
              <ul className="mt-5 space-y-2 text-sm text-zinc-300">
                {[p.members, p.staff, ...p.extras].map((item) => (
                  <li key={item} className="flex gap-2"><Check size={16} className="mt-0.5 shrink-0 text-ember-text" aria-hidden />{item}</li>
                ))}
              </ul>
              <div className="mt-auto pt-6">
                <Link href={START_HREF} className={`block rounded-xl px-4 py-3 text-center font-semibold transition ${featured ? "bg-brand text-brand-ink hover:bg-brand-hover" : "border border-border text-ink hover:border-white/25"}`}>
                  {p.price ? "Start a 14-day trial" : "Start free"}
                </Link>
              </div>
            </section>
          );
        })}
      </div>
      <section className="mt-8 rounded-2xl border border-border bg-panel p-6">
        <h2 className="text-lg font-bold text-ink">In every plan</h2>
        <ul className="mt-3 grid gap-2 text-sm text-zinc-300 sm:grid-cols-2 lg:grid-cols-3">
          {INCLUDED.map((item) => <li key={item} className="flex gap-2"><Check size={16} className="mt-0.5 shrink-0 text-ember-text" aria-hidden />{item}</li>)}
        </ul>
      </section>
      <p className="mt-6 text-sm text-muted">Prices are per gym per month. Switching to a bigger plan in the middle of a month keeps the days you already paid for, converted at the new price.</p>
    </div>
  );
}
