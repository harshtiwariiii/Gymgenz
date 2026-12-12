import type { Metadata } from "next";
import Link from "next/link";
import { Apple, BadgeIndianRupee, Bell, Check, Dumbbell, FileText, Languages, QrCode, ShieldCheck, Smartphone, Users, WifiOff } from "lucide-react";
import { PLANS } from "@/lib/site";

export const metadata: Metadata = {
  title: { absolute: "GymFlow · Gym software for small-city gyms in India" },
  description: "Run your gym from your phone: members, renewals, UPI and dues, WhatsApp reminders, QR check-in, GST invoices, plus calorie and strength trackers for your members. Free for up to 50 members.",
  alternates: { canonical: "/" },
};

const FEATURES = [
  { icon: Users, title: "Members and renewals", text: "Add a member in seconds, assign a plan, renew from the day the old one ends. Freeze a plan when someone travels; the days are added back." },
  { icon: BadgeIndianRupee, title: "Payments and dues", text: "Cash, UPI or card. Part payments, a clear dues list, and one ledger, so the dashboard and the invoices always agree. Mistakes are voided, never deleted." },
  { icon: Bell, title: "WhatsApp reminders", text: "Every morning GymFlow lists who is due for renewal and writes the message in Hindi or English. One tap opens it in WhatsApp, only for members who agreed to get reminders." },
  { icon: QrCode, title: "QR check-in", text: "Each member has a QR code on their phone. Scan at the desk to check in; lost or shared codes can be replaced in one tap." },
  { icon: Apple, title: "Calorie tracker by bowl grams", text: "Members log dal, roti, rice or paneer by the grams in their own bowl and see calories, protein, carbs and fat. Edit the grams any time." },
  { icon: Dumbbell, title: "Strength tracker", text: "Every exercise and every muscle, week by week: estimated one-rep max, volume and the average gain per week from a best-fit trend line." },
  { icon: FileText, title: "GST invoices", text: "Add your GSTIN and invoices show CGST and SGST with SAC 999723, numbered per financial year. Print or save as PDF." },
  { icon: Languages, title: "Hindi and English", text: "Owners, staff and members pick their language. Built for small-city gyms, not adapted from a big-city product." },
  { icon: ShieldCheck, title: "Privacy built in", text: "Members can download their data or ask for it to be deleted, as the DPDP Act expects. Every money action is in an audit trail." },
];

const STEPS = [
  { title: "Book a demo", text: "Tell us your gym's name, city and size. We call you back and set it up with you." },
  { title: "Add your members", text: "Type them in or send us your register or Excel sheet. Plans and prices are yours to set." },
  { title: "Run the desk from a phone", text: "Check-ins, payments and renewals from any phone or laptop. Members get their own login." },
];

const FAQ = [
  { q: "Do I need a computer?", a: "No. GymFlow works in the browser of any phone, and can be added to the home screen like an app. A laptop at the desk works too." },
  { q: "Is my members' data safe?", a: "Each gym only ever sees its own data, logins are protected against guessing, and backups run every day. Members can export or delete their data." },
  { q: "What happens after the free plan?", a: "Starter is free for up to 50 members, with no time limit. Paid plans start with a 14-day trial and are paid monthly by UPI. If a payment lapses you drop back to Starter; nothing is deleted." },
  { q: "Can trainers log workouts for members?", a: "Yes. Trainers log sets for any member, and members can log their own food and workouts from their phone." },
  { q: "Do you send WhatsApp messages from my number?", a: "Reminders open in WhatsApp ready to send, from the gym's own number, so members see a name they know." },
];

export default function LandingPage() {
  return (
    <>
      <section className="border-b border-border bg-white">
        <div className="mx-auto grid max-w-6xl items-center gap-10 px-4 py-14 lg:grid-cols-[1.1fr_0.9fr] lg:py-20">
          <div>
            <p className="text-sm font-semibold uppercase tracking-wide text-brand">For gyms in small cities across India</p>
            <h1 className="mt-3 text-4xl font-bold leading-tight text-ink sm:text-5xl">Your gym&apos;s register, renewals and dues, on your phone.</h1>
            <p className="mt-2 text-lg text-muted" lang="hi">रजिस्टर, रिन्यूअल और बकाया, सब आपके फ़ोन पर।</p>
            <p className="mt-5 max-w-xl text-lg leading-8 text-muted">
              GymFlow keeps members, payments and renewals in one place, reminds members on WhatsApp, and gives them a calorie and strength tracker they&apos;ll actually open.
            </p>
            <div className="mt-8 flex flex-wrap gap-3">
              <Link href="/contact" className="rounded-md bg-brand px-5 py-3 font-semibold text-white hover:bg-teal-800">Book a free demo</Link>
              <Link href="/pricing" className="rounded-md border border-border bg-white px-5 py-3 font-semibold text-ink hover:border-brand">See pricing</Link>
            </div>
            <ul className="mt-6 flex flex-wrap gap-x-6 gap-y-2 text-sm text-muted">
              <li className="flex items-center gap-1.5"><Check size={16} className="text-brand" />Free for up to 50 members</li>
              <li className="flex items-center gap-1.5"><Check size={16} className="text-brand" />Paid plans from ₹299 a month</li>
              <li className="flex items-center gap-1.5"><Check size={16} className="text-brand" />Hindi and English</li>
            </ul>
          </div>
          <ProductPreview />
        </div>
      </section>

      <section id="features" className="mx-auto max-w-6xl scroll-mt-20 px-4 py-16">
        <h2 className="text-3xl font-bold text-ink">Everything the front desk does, and what members want</h2>
        <p className="mt-2 max-w-2xl text-muted">The owner sees money and renewals. The receptionist checks people in. Trainers log workouts. Members track food and strength.</p>
        <div className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {FEATURES.map((f) => (
            <div key={f.title} className="rounded-lg border border-border bg-white p-5">
              <f.icon className="text-brand" size={24} aria-hidden />
              <h3 className="mt-3 font-bold text-ink">{f.title}</h3>
              <p className="mt-1 text-sm leading-6 text-muted">{f.text}</p>
            </div>
          ))}
        </div>
      </section>

      <section className="border-y border-border bg-white">
        <div className="mx-auto grid max-w-6xl gap-8 px-4 py-14 md:grid-cols-3">
          {STEPS.map((s, i) => (
            <div key={s.title}>
              <div className="flex h-9 w-9 items-center justify-center rounded-full bg-teal-50 font-bold text-brand">{i + 1}</div>
              <h3 className="mt-3 text-lg font-bold text-ink">{s.title}</h3>
              <p className="mt-1 text-muted">{s.text}</p>
            </div>
          ))}
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-4 py-16">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <h2 className="text-3xl font-bold text-ink">Simple monthly pricing</h2>
            <p className="mt-2 text-muted">Every plan has members, check-in, payments, GST invoices, and the calorie and strength trackers.</p>
          </div>
          <Link href="/pricing" className="font-semibold text-brand underline">Compare plans</Link>
        </div>
        <div className="mt-6 grid gap-4 md:grid-cols-3">
          {PLANS.map((p) => (
            <div key={p.code} className={`rounded-lg border bg-white p-5 ${p.code === "basic" ? "border-brand" : "border-border"}`}>
              <div className="font-bold text-ink">{p.name}</div>
              <div className="mt-2 text-3xl font-bold text-ink">{p.price ? `₹${p.price}` : "Free"}<span className="text-base font-normal text-muted">{p.price ? " / month" : ""}</span></div>
              <div className="mt-1 text-sm text-muted">{p.members} · {p.staff}</div>
            </div>
          ))}
        </div>
      </section>

      <section className="border-y border-border bg-white">
        <div className="mx-auto grid max-w-6xl gap-10 px-4 py-14 lg:grid-cols-2">
          <div>
            <h2 className="text-3xl font-bold text-ink">Made for the phones and networks you have</h2>
            <ul className="mt-5 space-y-4 text-muted">
              <li className="flex gap-3"><Smartphone className="mt-0.5 shrink-0 text-brand" size={20} aria-hidden /><span>Install it from the browser to the home screen. An Android and iPhone app is on the way, with the same login.</span></li>
              <li className="flex gap-3"><WifiOff className="mt-0.5 shrink-0 text-brand" size={20} aria-hidden /><span>Light pages that load on slow 4G. If the network drops, you see a clear offline screen, not a broken page.</span></li>
              <li className="flex gap-3"><ShieldCheck className="mt-0.5 shrink-0 text-brand" size={20} aria-hidden /><span>Staff get their own logins with only what their job needs. The owner can switch a login off the day someone leaves.</span></li>
            </ul>
          </div>
          <div>
            <h2 className="text-3xl font-bold text-ink">Questions owners ask</h2>
            <dl className="mt-5 divide-y divide-border">
              {FAQ.map((f) => (
                <div key={f.q} className="py-3">
                  <dt className="font-semibold text-ink">{f.q}</dt>
                  <dd className="mt-1 text-sm leading-6 text-muted">{f.a}</dd>
                </div>
              ))}
            </dl>
          </div>
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-4 py-16 text-center">
        <h2 className="text-3xl font-bold text-ink">See it with your own gym&apos;s plans</h2>
        <p className="mx-auto mt-2 max-w-xl text-muted">A 20-minute call on your phone. We set up your plans and first members with you.</p>
        <Link href="/contact" className="mt-6 inline-block rounded-md bg-brand px-6 py-3 font-semibold text-white hover:bg-teal-800">Book a free demo</Link>
      </section>
    </>
  );
}

/** A drawn preview of the member screens, with example numbers (not real members). */
function ProductPreview() {
  return (
    <figure className="mx-auto w-full max-w-sm" aria-label="Example of the member screens">
      <div className="rounded-[2rem] border border-border bg-surface p-4 shadow-soft">
        <div className="rounded-xl bg-white p-4">
          <div className="flex items-center justify-between">
            <div className="font-bold text-ink">Today&apos;s food</div>
            <span className="rounded-full bg-teal-50 px-2 py-0.5 text-xs font-semibold text-brand">1,420 / 2,200 kcal</span>
          </div>
          <ul className="mt-3 space-y-2 text-sm">
            {[["Dal (toor)", "180 g", "209 kcal"], ["Roti", "120 g", "356 kcal"], ["Paneer bhurji", "150 g", "389 kcal"]].map(([food, g, kcal]) => (
              <li key={food} className="flex items-center justify-between rounded-md border border-border px-3 py-2">
                <span className="text-ink">{food}</span>
                <span className="text-muted">{g} · {kcal}</span>
              </li>
            ))}
          </ul>
        </div>
        <div className="mt-3 rounded-xl bg-white p-4">
          <div className="font-bold text-ink">Strength · Chest</div>
          <div className="mt-1 text-sm text-muted">Bench press, estimated 1RM</div>
          <svg viewBox="0 0 240 70" className="mt-2 w-full" role="img" aria-label="Example line rising week by week">
            <line x1="0" y1="66" x2="240" y2="66" stroke="#d9e2e7" strokeWidth="1" />
            <polyline points="8,56 48,52 88,47 128,44 168,36 208,30 232,26" fill="none" stroke="#0f766e" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
            <circle cx="232" cy="26" r="4" fill="#0f766e" stroke="#fff" strokeWidth="2" />
          </svg>
          <div className="mt-1 text-sm font-semibold text-brand">+1.2 kg a week</div>
        </div>
      </div>
      <figcaption className="mt-2 text-center text-xs text-muted">Example screens with sample numbers</figcaption>
    </figure>
  );
}
