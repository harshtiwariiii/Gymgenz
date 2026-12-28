"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowRight, Building2, Loader2, UserRound } from "lucide-react";
import { AuthCard } from "@/components/auth-card";
import { PasswordInput, PasswordMeter } from "@/components/password-input";
import { Button, ErrorBox, Field, Input, cn, errorText } from "@/components/ui";
import { api, publicPost } from "@/lib/api";
import { useTr } from "@/lib/hindi";
import { homeFor } from "@/lib/session";
import { SITE } from "@/lib/site";
import type { User } from "@/lib/types";

const blank = { gym_name: "", city: "", owner_name: "", mobile: "", email: "", password: "", language: "hi" as "hi" | "en", website: "" };

/** Gym owners create their gym and owner login (POST /auth/signup), then land on the dashboard. */
export default function SignupPage() {
  const tr = useTr();
  const [form, setForm] = useState(blank);
  const [terms, setTerms] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const set = (k: keyof typeof blank) => (e: React.ChangeEvent<HTMLInputElement>) => setForm({ ...form, [k]: e.target.value });

  useEffect(() => {
    api<User>("/auth/me").then((me) => window.location.replace(homeFor(me.role.name))).catch(() => undefined);
  }, []);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (!terms) return setError("Please accept the terms and privacy policy to continue.");
    setBusy(true);
    setError("");
    try {
      await publicPost("/auth/signup", { ...form, email: form.email.trim(), accept_terms: true, website: form.website || null });
      window.location.href = "/dashboard?welcome=1";
    } catch (e) {
      const msg = errorText(e);
      setError(msg === "Failed to fetch" ? "Can't reach GymFlow. Check your internet and try again." : msg);
      setBusy(false);
    }
  }

  if (!SITE.signupEnabled) {
    return (
      <AuthCard title={tr("Get GymFlow for your gym")} sub={tr("We set up every new gym with the owner on a short call.")}>
        <Link href="/contact" className="inline-flex h-12 w-full items-center justify-center gap-2 rounded-full bg-brand font-semibold text-brand-ink hover:bg-brand-hover">{tr("Book a free demo")} <ArrowRight size={18} /></Link>
        <p className="mt-6 text-[15px] text-muted">{tr("Already have a login?")} <Link href="/login" className="font-semibold text-ember-text hover:underline">{tr("Sign in")}</Link></p>
      </AuthCard>
    );
  }

  return (
    <AuthCard
      wide
      title={tr("Create your gym")}
      sub={tr(SITE.pricingEnabled ? "Two minutes, from your phone. Starter is free for up to 50 members." : "Two minutes, from your phone. Free during the pilot, every feature included.")}
    >
      <ErrorBox message={error && tr(error)} />
      <form onSubmit={submit} className="relative space-y-6">
        <fieldset className="rounded-xl border border-border bg-panel p-4 sm:p-5">
          <legend className="flex items-center gap-2 px-1 text-[15px] font-semibold text-ink"><Building2 size={16} className="text-ember-text" aria-hidden />{tr("Your gym")}</legend>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label={tr("Gym name")}><Input required minLength={2} maxLength={160} autoComplete="organization" placeholder="Shakti Fitness" value={form.gym_name} onChange={set("gym_name")} /></Field>
            <Field label={tr("City")}><Input required minLength={2} maxLength={80} autoComplete="address-level2" placeholder="Bareilly" value={form.city} onChange={set("city")} /></Field>
          </div>
          <div className="mt-4">
            <div className="text-[15px] font-medium text-soft" id="lang-label">{tr("Language for members and staff")}</div>
            <div className="mt-1.5 grid grid-cols-2 gap-2" role="radiogroup" aria-labelledby="lang-label">
              {([["hi", "हिंदी"], ["en", "English"]] as const).map(([code, label]) => (
                <button
                  key={code}
                  type="button"
                  role="radio"
                  aria-checked={form.language === code}
                  onClick={() => setForm({ ...form, language: code })}
                  className={cn("h-10 rounded-xl border text-[15px] font-semibold transition", form.language === code ? "border-ember/60 bg-ember/10 text-ember-text" : "border-border bg-raised text-soft hover:border-white/20")}
                >
                  {label}
                </button>
              ))}
            </div>
          </div>
        </fieldset>

        <fieldset className="rounded-xl border border-border bg-panel p-4 sm:p-5">
          <legend className="flex items-center gap-2 px-1 text-[15px] font-semibold text-ink"><UserRound size={16} className="text-ember-text" aria-hidden />{tr("You, the owner")}</legend>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label={tr("Your name")}><Input required minLength={2} maxLength={120} autoComplete="name" value={form.owner_name} onChange={set("owner_name")} /></Field>
            <Field label={tr("Mobile number")}><Input required type="tel" inputMode="tel" minLength={10} maxLength={20} pattern="[0-9+\-\s()]+" autoComplete="tel" placeholder="98765 43210" value={form.mobile} onChange={set("mobile")} /></Field>
            <Field label={tr("Email (your login)")} className="sm:col-span-2"><Input required type="email" inputMode="email" autoComplete="email" placeholder="you@yourgym.in" value={form.email} onChange={set("email")} /></Field>
            <div className="sm:col-span-2">
              <Field label={tr("Password (8+ characters)")}>
                <PasswordInput required minLength={8} maxLength={128} autoComplete="new-password" value={form.password} onChange={set("password")} />
              </Field>
              <PasswordMeter password={form.password} />
            </div>
          </div>
        </fieldset>

        {/* Honeypot: hidden from people, filled by bots. */}
        <div aria-hidden className="absolute -left-[10000px] h-px w-px overflow-hidden">
          <label>Website<input tabIndex={-1} autoComplete="off" value={form.website} onChange={set("website")} /></label>
        </div>

        <label className="flex items-start gap-3 text-[15px] text-soft">
          <input type="checkbox" className="mt-0.5 h-4 w-4" checked={terms} onChange={(e) => setTerms(e.target.checked)} />
          <span>{tr("I agree to the")} <Link href="/terms" target="_blank" className="text-ember-text underline">{tr("terms of service")}</Link> {tr("and the")} <Link href="/privacy" target="_blank" className="text-ember-text underline">{tr("privacy policy")}</Link>{tr(", and I will get members' consent before sending them reminders.")}</span>
        </label>

        <Button className="h-12 w-full text-base" disabled={busy}>
          {busy ? <><Loader2 size={18} className="animate-spin" />{tr("Creating your gym…")}</> : <>{tr("Create my gym")}<ArrowRight size={18} /></>}
        </Button>
      </form>
      <div className="mt-6 flex flex-wrap justify-between gap-2 text-[15px] text-muted">
        <span>{tr("Already have a login?")} <Link href="/login" className="font-semibold text-ember-text hover:underline">{tr("Sign in")}</Link></span>
        <Link href="/contact" className="text-soft underline hover:text-ink">{tr("Prefer a call? Book a demo")}</Link>
      </div>
    </AuthCard>
  );
}
