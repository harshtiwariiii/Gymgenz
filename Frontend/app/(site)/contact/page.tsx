import type { Metadata } from "next";
import { SITE } from "@/lib/site";
import { DemoForm } from "./demo-form";

export const metadata: Metadata = {
  title: "Book a demo",
  description: "Tell us about your gym and we'll call you back to set up GymFlow with your plans and first members.",
  alternates: { canonical: "/contact" },
};

export default function ContactPage() {
  return (
    <div className="mx-auto grid max-w-5xl gap-10 px-4 py-12 lg:grid-cols-[1fr_1.2fr]">
      <div>
        <h1 className="text-4xl font-bold text-ink">Book a free demo</h1>
        <p className="mt-3 text-lg text-muted">Leave your details and we&apos;ll call you back, usually within one working day, in Hindi or English.</p>
        <ul className="mt-6 space-y-2 text-muted">
          <li>· A 20-minute call on your phone</li>
          <li>· We set up your plans and prices with you</li>
          <li>· Send us your register or Excel sheet and we help bring members in</li>
        </ul>
        {SITE.supportEmail || SITE.supportPhone ? (
          <div className="mt-8 rounded-lg border border-border bg-panel p-4 text-sm">
            <div className="font-semibold text-ink">Or reach us directly</div>
            {SITE.supportPhone ? <div className="mt-1"><a className="text-ember-text underline" href={`tel:${SITE.supportPhone.replace(/\s/g, "")}`}>{SITE.supportPhone}</a></div> : null}
            {SITE.supportEmail ? <div className="mt-1"><a className="text-ember-text underline" href={`mailto:${SITE.supportEmail}`}>{SITE.supportEmail}</a></div> : null}
          </div>
        ) : null}
      </div>
      <DemoForm />
    </div>
  );
}
