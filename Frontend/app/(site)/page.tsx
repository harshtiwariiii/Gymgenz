import type { Metadata } from "next";
import Link from "next/link";
import {
  Apple, ArrowRight, BadgeIndianRupee, Bell, CalendarClock, Check, ChevronDown, Dumbbell, FileText, IndianRupee,
  Languages, QrCode, ShieldCheck, Smartphone, Sparkles, TrendingUp, UserCheck, Users, Wallet, WifiOff,
} from "lucide-react";
import { INCLUDED, PLANS, SITE, START_HREF } from "@/lib/site";

const pilot = !SITE.pricingEnabled;

export const metadata: Metadata = {
  title: { absolute: "GymFlow · Gym software for small-city gyms in India" },
  description: pilot
    ? "Run your gym from your phone: members, renewals, UPI and dues, WhatsApp reminders, QR check-in, GST invoices, plus calorie and strength trackers for your members. Free during our pilot with local gyms."
    : "Run your gym from your phone: members, renewals, UPI and dues, WhatsApp reminders, QR check-in, GST invoices, plus calorie and strength trackers for your members. Free for up to 50 members.",
  alternates: { canonical: "/" },
};

const FEATURES = [
  { icon: Users, title: "Members and renewals", text: "Add a member in seconds, assign a plan, renew from the day the old one ends. Freeze a plan when someone travels; the days are added back." },
  { icon: BadgeIndianRupee, title: "Payments and dues", text: "Cash, UPI or card. Part payments, a clear dues list, and one ledger, so the dashboard and the invoices always agree. Mistakes are voided, never deleted." },
  { icon: Bell, title: "WhatsApp reminders", text: "Every morning GymFlow lists who is due for renewal and writes the message in Hindi or English. One tap opens it in WhatsApp, only for members who agreed." },
  { icon: QrCode, title: "QR check-in", text: "Each member has a QR code on their phone. Scan at the desk to check in; lost or shared codes can be replaced in one tap." },
  { icon: FileText, title: "GST invoices", text: "Add your GSTIN and invoices show CGST and SGST with SAC 999723, numbered per financial year. Print or save as PDF." },
  { icon: ShieldCheck, title: "Staff logins and audit", text: "Front desk and trainers get their own logins with only what their job needs. Every money action is in an activity log." },
];

const STEPS = [
  { title: "Create your gym", text: "Gym name, city, your mobile and a password. Two minutes, from your phone. Four example plans are ready to edit." },
  { title: "Add your members", text: "Type them in at the desk, or send us your register or Excel sheet and we help bring them in." },
  { title: "Run the desk from a phone", text: "Check-ins, payments, dues and renewals from any phone or laptop. Members get their own login." },
];

const FAQ = [
  { q: "Do I need a computer?", a: "No. GymFlow works in the browser of any phone, and can be added to the home screen like an app. A laptop at the desk works too." },
  pilot
    ? { q: "Is it really free?", a: "Yes. While we pilot GymFlow with local gyms it is free, with every feature and no member limit. No card or UPI is asked for. If paid plans come later, we will tell you at least 30 days before, and nothing you have entered is deleted." }
    : { q: "What happens after the free plan?", a: "Starter is free for up to 50 members, with no time limit. Paid plans start with a 14-day trial and are paid monthly by UPI. If a payment lapses you drop back to Starter; nothing is deleted." },
  { q: "Is my members' data safe?", a: "Each gym only ever sees its own data, logins are protected against guessing, and backups run every day. Members can export or delete their data." },
  { q: "Can trainers log workouts for members?", a: "Yes. Trainers log sets for any member, and members can log their own food and workouts from their phone." },
  { q: "Do you send WhatsApp messages from my number?", a: "Reminders open in WhatsApp ready to send, from the gym's own number, so members see a name they know." },
  { q: "Is there a mobile app?", a: "GymFlow installs from the browser to your home screen today, with an offline screen when the network drops. Android and iPhone apps are planned, with the same login." },
];

const ROLES = [
  { who: "Owner", what: "Money, renewals and dues" },
  { who: "Front desk", what: "Check-ins and payments" },
  { who: "Trainer", what: "Workouts for members" },
  { who: "Member", what: "QR card, food and strength" },
];

export default function LandingPage() {
  return (
    <>
      {/* Hero */}
      <section className="relative overflow-hidden bg-glow">
        <div className="bg-grid pointer-events-none absolute inset-0" aria-hidden />
        <div className="relative mx-auto grid max-w-6xl items-center gap-12 px-4 pb-20 pt-14 lg:grid-cols-[1.05fr_0.95fr] lg:pb-28 lg:pt-20">
          <div className="animate-fade-up">
            <Link href={START_HREF} className="inline-flex items-center gap-2 rounded-full border border-ember/30 bg-ember/10 px-3 py-1 text-xs font-semibold text-ember-text transition hover:bg-ember/15">
              <Sparkles size={14} aria-hidden />
              {pilot ? "Free pilot for gyms in small cities" : "Free for up to 50 members"}
              <ArrowRight size={13} aria-hidden />
            </Link>
            <h1 className="mt-5 text-4xl font-extrabold leading-[1.05] tracking-tight text-ink sm:text-6xl">
              Run your gym<br />from <span className="text-gradient">your phone.</span>
            </h1>
            <p className="mt-3 text-lg font-medium text-zinc-400" lang="hi">रजिस्टर, रिन्यूअल और बकाया, सब आपके फ़ोन पर।</p>
            <p className="mt-5 max-w-xl text-lg leading-8 text-muted">
              Members, renewals, UPI and dues in one place. WhatsApp reminders that write themselves. And a calorie and strength tracker your members will actually open.
            </p>
            <div className="mt-8 flex flex-wrap gap-3">
              <Link href={START_HREF} className="inline-flex items-center gap-2 rounded-xl bg-brand px-6 py-3.5 font-semibold text-brand-ink shadow-lift transition hover:bg-brand-hover">
                {SITE.signupEnabled ? "Create your gym free" : "Book a free demo"} <ArrowRight size={18} aria-hidden />
              </Link>
              {SITE.signupEnabled ? (
                <Link href="/contact" className="inline-flex items-center gap-2 rounded-xl border border-border bg-white/[0.03] px-6 py-3.5 font-semibold text-ink transition hover:border-white/25 hover:bg-white/[0.06]">
                  Book a demo call
                </Link>
              ) : null}
            </div>
            <ul className="mt-7 grid max-w-lg grid-cols-2 gap-x-6 gap-y-2 text-sm text-zinc-400">
              {(pilot
                ? ["Free during the pilot", "Every feature included", "No card or UPI needed", "Hindi and English"]
                : ["Free for up to 50 members", "Paid plans from ₹299 a month", "No card needed to start", "Hindi and English"]
              ).map((item) => (
                <li key={item} className="flex items-center gap-2"><Check size={16} className="shrink-0 text-ember-text" aria-hidden />{item}</li>
              ))}
            </ul>
          </div>
          <HeroPreview />
        </div>
      </section>

      {/* Who it's for */}
      <section className="border-y border-white/[0.06] bg-panel/60">
        <div className="mx-auto grid max-w-6xl grid-cols-2 gap-px px-4 md:grid-cols-4">
          {ROLES.map((r) => (
            <div key={r.who} className="px-2 py-6 text-center">
              <div className="text-sm font-bold text-ink">{r.who}</div>
              <div className="mt-0.5 text-xs text-muted">{r.what}</div>
            </div>
          ))}
        </div>
      </section>

      {/* Features */}
      <section id="features" className="mx-auto max-w-6xl scroll-mt-20 px-4 py-20">
        <SectionHead kicker="For the front desk" title="Everything the desk does, in one app" text="The owner sees money and renewals. The front desk checks people in and takes payments. Nothing is lost in a notebook again." />
        <div className="mt-10 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {FEATURES.map((f) => (
            <div key={f.title} className="group rounded-2xl border border-border bg-panel p-6 transition hover:-translate-y-0.5 hover:border-ember/40">
              <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-ember/10 text-ember-text ring-1 ring-ember/20 transition group-hover:bg-brand group-hover:text-brand-ink">
                <f.icon size={22} aria-hidden />
              </div>
              <h3 className="mt-4 font-bold text-ink">{f.title}</h3>
              <p className="mt-1.5 text-sm leading-6 text-muted">{f.text}</p>
            </div>
          ))}
        </div>
      </section>

      {/* For members */}
      <section id="members" className="scroll-mt-20 border-y border-white/[0.06] bg-panel/40">
        <div className="mx-auto max-w-6xl px-4 py-20">
          <SectionHead kicker="For your members" title="A reason to open the app every day" text="Members who track their food and see their strength go up stay longer. GymFlow gives them both, free with their membership." />
          <div className="mt-10 grid gap-4 lg:grid-cols-2">
            <div className="rounded-2xl border border-border bg-panel p-6">
              <div className="flex items-center gap-3"><Apple className="text-ember-text" aria-hidden /><h3 className="text-lg font-bold text-ink">Calorie tracker by bowl grams</h3></div>
              <p className="mt-2 text-sm leading-6 text-muted">Dal, roti, rice or paneer, logged by the grams in their own bowl. Calories, protein, carbs and fat, and a daily target. Edit the grams any time.</p>
              <FoodPreview />
            </div>
            <div className="rounded-2xl border border-border bg-panel p-6">
              <div className="flex items-center gap-3"><Dumbbell className="text-ember-text" aria-hidden /><h3 className="text-lg font-bold text-ink">Strength tracker, per muscle, per week</h3></div>
              <p className="mt-2 text-sm leading-6 text-muted">Every exercise and every muscle, week by week: estimated one-rep max, volume and the average gain per week from a best-fit trend line.</p>
              <StrengthPreview />
            </div>
          </div>
        </div>
      </section>

      {/* How it works */}
      <section id="how" className="mx-auto max-w-6xl scroll-mt-20 px-4 py-20">
        <SectionHead kicker="How it works" title="Live at your desk today" />
        <ol className="mt-10 grid gap-4 md:grid-cols-3">
          {STEPS.map((s, i) => (
            <li key={s.title} className="relative rounded-2xl border border-border bg-panel p-6">
              <div className="text-5xl font-extrabold text-white/[0.07]" aria-hidden>0{i + 1}</div>
              <h3 className="mt-2 text-lg font-bold text-ink">{s.title}</h3>
              <p className="mt-1.5 text-sm leading-6 text-muted">{s.text}</p>
            </li>
          ))}
        </ol>
      </section>

      {/* Pilot or pricing */}
      {pilot ? <PilotOffer /> : <PricingTeaser />}

      {/* Phones + FAQ */}
      <section id="faq" className="mx-auto grid max-w-6xl scroll-mt-20 gap-12 px-4 py-20 lg:grid-cols-[0.9fr_1.1fr]">
        <div>
          <SectionHead kicker="Built for India" title="Made for the phones and networks you have" />
          <ul className="mt-8 space-y-5 text-muted">
            <li className="flex gap-4"><Smartphone className="mt-0.5 shrink-0 text-ember-text" size={22} aria-hidden /><span>Install it from the browser to the home screen. Android and iPhone apps are planned, with the same login.</span></li>
            <li className="flex gap-4"><WifiOff className="mt-0.5 shrink-0 text-ember-text" size={22} aria-hidden /><span>Light pages that load on slow 4G. If the network drops, you see a clear offline screen, not a broken page.</span></li>
            <li className="flex gap-4"><Languages className="mt-0.5 shrink-0 text-ember-text" size={22} aria-hidden /><span>Owners, staff and members each pick Hindi or English.</span></li>
            <li className="flex gap-4"><ShieldCheck className="mt-0.5 shrink-0 text-ember-text" size={22} aria-hidden /><span>Members can download their data or ask for it to be deleted, as the DPDP Act expects.</span></li>
          </ul>
        </div>
        <div>
          <h2 className="text-2xl font-bold tracking-tight text-ink">Questions owners ask</h2>
          <div className="mt-6 divide-y divide-border rounded-2xl border border-border bg-panel">
            {FAQ.map((f) => (
              <details key={f.q} className="group px-5 py-4">
                <summary className="flex cursor-pointer list-none items-center justify-between gap-4 font-semibold text-ink [&::-webkit-details-marker]:hidden">
                  {f.q}
                  <ChevronDown size={18} className="shrink-0 text-muted transition group-open:rotate-180" aria-hidden />
                </summary>
                <p className="mt-2 text-sm leading-6 text-muted">{f.a}</p>
              </details>
            ))}
          </div>
        </div>
      </section>

      {/* Final call to action */}
      <section className="mx-auto max-w-6xl px-4 pb-20">
        <div className="relative overflow-hidden rounded-3xl border border-ember/25 bg-glow px-6 py-14 text-center">
          <div className="bg-grid pointer-events-none absolute inset-0" aria-hidden />
          <div className="relative">
            <h2 className="text-3xl font-extrabold tracking-tight text-ink sm:text-4xl">Put your gym&apos;s register in your pocket</h2>
            <p className="mx-auto mt-3 max-w-xl text-muted">{SITE.signupEnabled ? "Create your gym in two minutes, or book a call and we set it up with you." : "A 20-minute call on your phone. We set up your plans and first members with you."}</p>
            <div className="mt-7 flex flex-wrap justify-center gap-3">
              <Link href={START_HREF} className="inline-flex items-center gap-2 rounded-xl bg-brand px-6 py-3.5 font-semibold text-brand-ink shadow-lift transition hover:bg-brand-hover">
                {SITE.signupEnabled ? "Create your gym free" : "Book a free demo"} <ArrowRight size={18} aria-hidden />
              </Link>
              {SITE.signupEnabled ? <Link href="/contact" className="inline-flex items-center rounded-xl border border-border px-6 py-3.5 font-semibold text-ink transition hover:border-white/25">Book a demo call</Link> : null}
            </div>
          </div>
        </div>
      </section>
    </>
  );
}

function SectionHead({ kicker, title, text }: { kicker: string; title: string; text?: string }) {
  return (
    <div className="max-w-2xl">
      <div className="text-xs font-bold uppercase tracking-[0.18em] text-ember-text">{kicker}</div>
      <h2 className="mt-2 text-3xl font-bold tracking-tight text-ink sm:text-4xl">{title}</h2>
      {text ? <p className="mt-3 text-lg leading-8 text-muted">{text}</p> : null}
    </div>
  );
}

function PilotOffer() {
  return (
    <section className="border-y border-white/[0.06] bg-panel/40">
      <div className="mx-auto grid max-w-6xl items-center gap-10 px-4 py-20 lg:grid-cols-2">
        <div>
          <SectionHead kicker="Pilot" title="Free while we pilot with local gyms" text="We are building GymFlow with gym owners in small cities. Join the pilot: every feature, no member limit, no card or UPI asked for. Tell us what to fix and we fix it." />
          <Link href={START_HREF} className="mt-7 inline-flex items-center gap-2 rounded-xl bg-brand px-6 py-3.5 font-semibold text-brand-ink transition hover:bg-brand-hover">
            Join the pilot <ArrowRight size={18} aria-hidden />
          </Link>
        </div>
        <div className="rounded-2xl border border-ember/30 bg-panel p-6 shadow-lift">
          <div className="flex items-baseline justify-between">
            <div className="font-bold text-ink">Pilot gym</div>
            <div className="text-3xl font-extrabold text-ember-text">Free</div>
          </div>
          <div className="mt-1 text-sm text-muted">Unlimited members · unlimited staff logins</div>
          <ul className="mt-5 grid gap-2.5 text-sm text-zinc-300 sm:grid-cols-2">
            {[...INCLUDED, "WhatsApp renewal reminders", "UPI payment links", "Excel (CSV) export"].map((item) => (
              <li key={item} className="flex gap-2"><Check size={16} className="mt-0.5 shrink-0 text-ember-text" aria-hidden />{item}</li>
            ))}
          </ul>
        </div>
      </div>
    </section>
  );
}

function PricingTeaser() {
  return (
    <section className="border-y border-white/[0.06] bg-panel/40">
      <div className="mx-auto max-w-6xl px-4 py-20">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <SectionHead kicker="Pricing" title="Simple monthly pricing" text="Every plan has members, check-in, payments, GST invoices, and the calorie and strength trackers." />
          <Link href="/pricing" className="font-semibold text-ember-text underline">Compare plans</Link>
        </div>
        <div className="mt-8 grid gap-4 md:grid-cols-3">
          {PLANS.map((p) => (
            <div key={p.code} className={`rounded-2xl border bg-panel p-6 ${p.code === "basic" ? "border-ember/50 shadow-lift" : "border-border"}`}>
              <div className="font-bold text-ink">{p.name}</div>
              <div className="mt-2 text-3xl font-extrabold text-ink">{p.price ? `₹${p.price}` : "Free"}<span className="text-base font-normal text-muted">{p.price ? " / month" : ""}</span></div>
              <div className="mt-1 text-sm text-muted">{p.members} · {p.staff}</div>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}

/** Drawn example of the owner dashboard and member screen. Sample numbers, not real gyms. */
function HeroPreview() {
  const tiles = [
    { icon: UserCheck, label: "Check-ins today", value: "42" },
    { icon: IndianRupee, label: "Collected this month", value: "₹48,500" },
    { icon: CalendarClock, label: "Expiring in 7 days", value: "6" },
    { icon: Wallet, label: "Dues outstanding", value: "₹7,200" },
  ];
  return (
    <figure className="relative mx-auto w-full max-w-md animate-fade-up [animation-delay:120ms] lg:max-w-none" aria-label="Example of the GymFlow owner dashboard">
      <div className="absolute -inset-6 rounded-[2.5rem] bg-ember/10 blur-3xl" aria-hidden />
      <div className="relative rounded-3xl border border-white/10 bg-panel/90 p-4 backdrop-blur">
        <div className="flex items-center gap-1.5 px-1 pb-3" aria-hidden>
          <span className="h-2.5 w-2.5 rounded-full bg-white/15" /><span className="h-2.5 w-2.5 rounded-full bg-white/15" /><span className="h-2.5 w-2.5 rounded-full bg-white/15" />
          <span className="ml-3 text-xs text-zinc-400">Dashboard · Your gym</span>
        </div>
        <div className="grid grid-cols-2 gap-3">
          {tiles.map((t) => (
            <div key={t.label} className="rounded-2xl border border-border bg-raised p-4">
              <div className="flex items-center justify-between text-xs font-medium text-muted">{t.label}<t.icon size={15} className="text-ember-text" aria-hidden /></div>
              <div className="mt-2 text-2xl font-bold text-ink">{t.value}</div>
            </div>
          ))}
        </div>
        <div className="mt-3 rounded-2xl border border-border bg-raised p-4">
          <div className="flex items-center justify-between">
            <div className="text-sm font-semibold text-ink">Renewals due this week</div>
            <span className="rounded-full bg-[#25D366]/15 px-2 py-0.5 text-[11px] font-semibold text-[#5ee08f]">WhatsApp ready</span>
          </div>
          <ul className="mt-3 space-y-2 text-sm">
            {[["Rahul S.", "Quarterly · ends Thu"], ["Priya K.", "Monthly · ends Fri"], ["Aman V.", "Annual · ends Sat"]].map(([name, plan]) => (
              <li key={name} className="flex items-center justify-between rounded-xl bg-white/[0.03] px-3 py-2">
                <span className="text-ink">{name}</span><span className="text-xs text-muted">{plan}</span>
              </li>
            ))}
          </ul>
        </div>
      </div>
      <figcaption className="mt-3 text-center text-xs text-zinc-400">Example screen with sample numbers</figcaption>
    </figure>
  );
}

function FoodPreview() {
  return (
    <div className="mt-5 rounded-xl border border-border bg-raised p-4" aria-label="Example food log">
      <div className="flex items-center justify-between">
        <div className="text-sm font-semibold text-ink">Today&apos;s food</div>
        <span className="rounded-full bg-ember/15 px-2 py-0.5 text-xs font-semibold text-ember-text">1,420 / 2,200 kcal</span>
      </div>
      <div className="mt-3 h-2 rounded-full bg-white/5"><div className="h-2 w-[65%] rounded-full bg-gradient-to-r from-brand to-ember" /></div>
      <ul className="mt-3 space-y-2 text-sm">
        {[["Dal (toor)", "180 g", "209 kcal"], ["Roti", "120 g", "356 kcal"], ["Paneer bhurji", "150 g", "389 kcal"]].map(([food, g, kcal]) => (
          <li key={food} className="flex items-center justify-between rounded-lg bg-white/[0.03] px-3 py-2">
            <span className="text-ink">{food}</span>
            <span className="text-xs text-muted">{g} · {kcal}</span>
          </li>
        ))}
      </ul>
      <div className="mt-2 text-center text-[11px] text-zinc-400">Sample numbers</div>
    </div>
  );
}

function StrengthPreview() {
  return (
    <div className="mt-5 rounded-xl border border-border bg-raised p-4" aria-label="Example strength chart">
      <div className="flex items-center justify-between">
        <div className="text-sm font-semibold text-ink">Chest · Bench press</div>
        <span className="inline-flex items-center gap-1 rounded-full bg-ember/15 px-2 py-0.5 text-xs font-semibold text-ember-text"><TrendingUp size={12} aria-hidden />+1.2 kg / week</span>
      </div>
      <div className="mt-1 text-xs text-muted">Estimated one-rep max, last 7 weeks</div>
      <svg viewBox="0 0 240 80" className="mt-3 w-full" role="img" aria-label="Example line rising week by week">
        <defs>
          <linearGradient id="hero-area" x1="0" x2="0" y1="0" y2="1">
            <stop offset="0%" stopColor="#FF4A26" stopOpacity="0.35" />
            <stop offset="100%" stopColor="#FF4A26" stopOpacity="0" />
          </linearGradient>
        </defs>
        <line x1="0" y1="74" x2="240" y2="74" stroke="#252a31" strokeWidth="1" />
        <path d="M8 62 L48 58 L88 52 L128 48 L168 40 L208 33 L232 28 L232 74 L8 74 Z" fill="url(#hero-area)" />
        <polyline points="8,62 48,58 88,52 128,48 168,40 208,33 232,28" fill="none" stroke="#FF4A26" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" />
        <circle cx="232" cy="28" r="4.5" fill="#FF4A26" stroke="#0e1013" strokeWidth="2" />
      </svg>
      <div className="mt-1 text-center text-[11px] text-zinc-400">Sample numbers</div>
    </div>
  );
}
