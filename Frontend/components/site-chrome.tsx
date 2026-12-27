import Link from "next/link";
import { ArrowRight, Menu } from "lucide-react";
import { Logo } from "@/components/logo";
import { SITE, START_HREF } from "@/lib/site";

const LINKS = [
  { href: "/#features", label: "Features" },
  { href: "/#members", label: "For members" },
  { href: "/#how", label: "How it works" },
  ...(SITE.pricingEnabled ? [{ href: "/pricing", label: "Pricing" }] : []),
  { href: "/#faq", label: "FAQ" },
  { href: "/contact", label: "Contact" },
];

export function SiteHeader() {
  return (
    <header className="sticky top-0 z-30 border-b border-white/[0.06] bg-canvas/75 backdrop-blur-xl">
      <div className="mx-auto flex h-16 max-w-6xl items-center gap-4 px-4">
        <Link href="/" aria-label="GymFlow home"><Logo size={32} /></Link>
        <nav aria-label="Main" className="ml-8 hidden items-center gap-6 text-sm font-medium text-muted lg:flex">
          {LINKS.map((l) => <Link key={l.href} href={l.href} className="transition hover:text-ink">{l.label}</Link>)}
        </nav>
        <div className="ml-auto flex items-center gap-2">
          <Link href="/login" className="rounded-lg px-3 py-2 text-sm font-semibold text-ink transition hover:bg-white/5">Sign in</Link>
          <Link href={START_HREF} className="hidden items-center gap-1.5 rounded-lg bg-brand px-3.5 py-2 text-sm font-semibold text-brand-ink transition hover:bg-brand-hover sm:inline-flex">
            Start free <ArrowRight size={15} aria-hidden />
          </Link>
          <details className="relative lg:hidden">
            <summary className="flex h-9 w-9 cursor-pointer list-none items-center justify-center rounded-lg border border-border text-ink [&::-webkit-details-marker]:hidden" aria-label="Menu">
              <Menu size={18} />
            </summary>
            <nav aria-label="Mobile" className="absolute right-0 top-11 w-56 rounded-xl border border-border bg-panel p-2">
              {LINKS.map((l) => <Link key={l.href} href={l.href} className="block rounded-lg px-3 py-2 text-sm font-medium text-zinc-300 hover:bg-white/5 hover:text-ink">{l.label}</Link>)}
              <Link href={START_HREF} className="mt-1 block rounded-lg bg-brand px-3 py-2 text-center text-sm font-semibold text-brand-ink">Start free</Link>
            </nav>
          </details>
        </div>
      </div>
    </header>
  );
}

export function SiteFooter() {
  return (
    <footer className="border-t border-white/[0.06] bg-canvas">
      <div className="mx-auto grid max-w-6xl gap-10 px-4 py-12 text-sm sm:grid-cols-2 lg:grid-cols-4">
        <div className="lg:col-span-2">
          <Logo size={30} />
          <p className="mt-3 max-w-sm leading-6 text-muted">Gym software for small-city gyms in India: members, renewals, UPI, WhatsApp reminders, calories and strength.</p>
          <p className="mt-2 text-muted" lang="hi">छोटे शहरों के जिम के लिए बना।</p>
        </div>
        <nav aria-label="Product" className="flex flex-col gap-2.5 text-muted">
          <div className="mb-1 text-xs font-semibold uppercase tracking-wider text-zinc-400">Product</div>
          <Link href="/#features" className="hover:text-ink">Features</Link>
          {SITE.pricingEnabled ? <Link href="/pricing" className="hover:text-ink">Pricing</Link> : null}
          {SITE.signupEnabled ? <Link href="/signup" className="hover:text-ink">Create your gym</Link> : null}
          <Link href="/contact" className="hover:text-ink">Book a demo</Link>
          <Link href="/login" className="hover:text-ink">Sign in</Link>
        </nav>
        <nav aria-label="Legal" className="flex flex-col gap-2.5 text-muted">
          <div className="mb-1 text-xs font-semibold uppercase tracking-wider text-zinc-400">Legal</div>
          <Link href="/privacy" className="hover:text-ink">Privacy policy</Link>
          <Link href="/terms" className="hover:text-ink">Terms of service</Link>
          <Link href="/delete-account" className="hover:text-ink">Delete your account or data</Link>
          {SITE.supportEmail ? <a href={`mailto:${SITE.supportEmail}`} className="hover:text-ink">{SITE.supportEmail}</a> : null}
        </nav>
      </div>
      <div className="border-t border-white/[0.06] py-5 text-center text-xs text-zinc-400">© {new Date().getFullYear()} {SITE.company} · Made in India</div>
    </footer>
  );
}

/** Shared frame for the legal pages. */
export function LegalPage({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <article className="mx-auto max-w-3xl px-4 py-14 text-zinc-300 [&_a]:text-ember-text [&_h2]:mb-2 [&_h2]:mt-10 [&_h2]:text-lg [&_h2]:font-bold [&_h2]:text-ink [&_li]:mt-1.5 [&_p]:mt-3 [&_p]:leading-7 [&_strong]:text-ink [&_ul]:mt-3 [&_ul]:list-disc [&_ul]:pl-6 [&_ul]:marker:text-zinc-600">
      <h1 className="text-3xl font-bold tracking-tight text-ink sm:text-4xl">{title}</h1>
      <div className="mt-2 text-sm text-muted">Last updated {SITE.legalUpdated}</div>
      {children}
    </article>
  );
}

export function contactLine() {
  if (SITE.supportEmail) return <a className="font-semibold text-ember-text underline" href={`mailto:${SITE.supportEmail}`}>{SITE.supportEmail}</a>;
  return <Link className="font-semibold text-ember-text underline" href="/contact">our contact page</Link>;
}
