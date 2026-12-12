import Link from "next/link";
import { Activity } from "lucide-react";
import { SITE } from "@/lib/site";

const LINKS = [
  { href: "/#features", label: "Features" },
  { href: "/pricing", label: "Pricing" },
  { href: "/contact", label: "Contact" },
];

export function SiteHeader() {
  return (
    <header className="sticky top-0 z-20 border-b border-border bg-white/90 backdrop-blur">
      <div className="mx-auto flex h-16 max-w-6xl items-center gap-4 px-4">
        <Link href="/" className="flex items-center gap-2 font-bold text-ink">
          <span className="flex h-9 w-9 items-center justify-center rounded-md bg-brand text-white"><Activity size={20} /></span>
          {SITE.name}
        </Link>
        <nav aria-label="Main" className="ml-auto hidden items-center gap-6 text-sm font-semibold text-muted sm:flex">
          {LINKS.map((l) => <Link key={l.href} href={l.href} className="hover:text-ink">{l.label}</Link>)}
        </nav>
        <Link href="/login" className="ml-auto rounded-md border border-border px-3 py-2 text-sm font-semibold text-ink hover:border-brand sm:ml-0">Sign in</Link>
        <Link href="/contact" className="hidden rounded-md bg-brand px-3 py-2 text-sm font-semibold text-white hover:bg-teal-800 sm:block">Book a demo</Link>
      </div>
    </header>
  );
}

export function SiteFooter() {
  return (
    <footer className="mt-16 border-t border-border bg-white">
      <div className="mx-auto grid max-w-6xl gap-8 px-4 py-10 text-sm sm:grid-cols-3">
        <div>
          <div className="font-bold text-ink">{SITE.name}</div>
          <p className="mt-2 text-muted">Gym software for small-city gyms in India: members, renewals, UPI, WhatsApp reminders, calories and strength.</p>
        </div>
        <nav aria-label="Product" className="flex flex-col gap-2 text-muted">
          <Link href="/#features" className="hover:text-ink">Features</Link>
          <Link href="/pricing" className="hover:text-ink">Pricing</Link>
          <Link href="/contact" className="hover:text-ink">Book a demo</Link>
          <Link href="/login" className="hover:text-ink">Sign in</Link>
        </nav>
        <nav aria-label="Legal" className="flex flex-col gap-2 text-muted">
          <Link href="/privacy" className="hover:text-ink">Privacy policy</Link>
          <Link href="/terms" className="hover:text-ink">Terms of service</Link>
          <Link href="/delete-account" className="hover:text-ink">Delete your account or data</Link>
          {SITE.supportEmail ? <a href={`mailto:${SITE.supportEmail}`} className="hover:text-ink">{SITE.supportEmail}</a> : null}
        </nav>
      </div>
      <div className="border-t border-border py-4 text-center text-xs text-muted">© {new Date().getFullYear()} {SITE.company}</div>
    </footer>
  );
}

/** Shared frame for the legal pages. */
export function LegalPage({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <article className="mx-auto max-w-3xl px-4 py-12 text-ink [&_h2]:mb-2 [&_h2]:mt-8 [&_h2]:text-lg [&_h2]:font-bold [&_li]:mt-1 [&_p]:mt-3 [&_p]:leading-7 [&_ul]:mt-3 [&_ul]:list-disc [&_ul]:pl-6">
      <h1 className="text-3xl font-bold">{title}</h1>
      <div className="mt-2 text-sm text-muted">Last updated {SITE.legalUpdated}</div>
      {children}
    </article>
  );
}

export function contactLine() {
  if (SITE.supportEmail) return <a className="font-semibold text-brand underline" href={`mailto:${SITE.supportEmail}`}>{SITE.supportEmail}</a>;
  return <Link className="font-semibold text-brand underline" href="/contact">our contact page</Link>;
}
