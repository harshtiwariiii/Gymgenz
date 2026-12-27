"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowRight, Loader2 } from "lucide-react";
import { AuthCard } from "@/components/auth-card";
import { PasswordInput } from "@/components/password-input";
import { Button, ErrorBox, Field, Input } from "@/components/ui";
import { api, login } from "@/lib/api";
import { homeFor } from "@/lib/session";
import { SITE } from "@/lib/site";
import type { User } from "@/lib/types";

const DEMO = process.env.NODE_ENV !== "production";
const DEMO_LOGINS = [
  ["Owner", "owner@gymflow.example.com"],
  ["Front desk", "reception@gymflow.example.com"],
  ["Trainer", "trainer@gymflow.example.com"],
  ["Member", "member@gymflow.example.com"],
  ["Admin", "admin@gymflow.example.com"],
] as const;

export default function LoginPage() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  // Already signed in (for example, opened from the home screen): go straight to the app.
  useEffect(() => {
    api<User>("/auth/me").then((me) => window.location.replace(homeFor(me.role.name))).catch(() => undefined);
  }, []);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setLoading(true);
    setError("");
    try {
      await login(email.trim(), password);
      const me = await api<User>("/auth/me");
      // Full navigation so the session provider loads the new user.
      window.location.href = homeFor(me.role.name);
    } catch (err) {
      setError(err instanceof Error && err.message !== "Failed to fetch" ? err.message : "Can't reach GymFlow. Check your internet and try again.");
      setLoading(false);
    }
  }

  return (
    <AuthCard title="Welcome back" sub="Sign in to your gym · अपने जिम में लॉग इन करें">
      <ErrorBox message={error} />
      <form onSubmit={submit} className="space-y-4">
        <Field label="Email">
          <Input type="email" inputMode="email" autoComplete="username" autoFocus required placeholder="you@yourgym.in" value={email} onChange={(e) => setEmail(e.target.value)} className="h-12" />
        </Field>
        <Field label="Password">
          <PasswordInput autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} className="h-12" />
        </Field>
        <div className="flex justify-end text-sm">
          <Link href="/forgot-password" className="font-medium text-ember-text hover:underline">Forgot password?</Link>
        </div>
        <Button className="h-12 w-full text-base" disabled={loading}>
          {loading ? <><Loader2 size={18} className="animate-spin" />Signing in…</> : <>Sign in<ArrowRight size={18} /></>}
        </Button>
      </form>

      {SITE.signupEnabled ? (
        <div className="mt-8 rounded-xl border border-border bg-panel p-4 text-sm">
          <div className="font-semibold text-ink">New to GymFlow?</div>
          <p className="mt-0.5 text-muted">Gym owners can create their gym in two minutes{SITE.pricingEnabled ? "" : ", free during the pilot"}.</p>
          <Link href="/signup" className="mt-2 inline-flex items-center gap-1 font-semibold text-ember-text hover:underline">Create your gym <ArrowRight size={15} /></Link>
        </div>
      ) : null}
      <p className="mt-6 text-sm text-muted">Staff and members: your gym gives you your login. <Link href="/" className="text-zinc-300 underline hover:text-ink">GymFlow website</Link></p>

      {DEMO ? (
        <div className="mt-6 rounded-xl border border-dashed border-white/15 p-4">
          <div className="text-xs font-semibold uppercase tracking-wide text-zinc-400">Local demo logins · password123</div>
          <div className="mt-2 flex flex-wrap gap-2">
            {DEMO_LOGINS.map(([label, demoEmail]) => (
              <button key={demoEmail} type="button" className="rounded-full border border-border bg-raised px-3 py-1 text-xs font-medium text-zinc-300 transition hover:border-ember/50 hover:text-ink" onClick={() => { setEmail(demoEmail); setPassword("password123"); }}>
                {label}
              </button>
            ))}
          </div>
        </div>
      ) : null}
    </AuthCard>
  );
}
