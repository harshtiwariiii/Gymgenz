"use client";

import { useState } from "react";
import Link from "next/link";
import { CheckCircle2 } from "lucide-react";
import { publicPost } from "@/lib/api";
import { Button, ErrorBox, Field, Input, errorText } from "@/components/ui";

const blank = { name: "", gym_name: "", city: "", phone: "", email: "", members: "", message: "", website: "" };

/** Sends a demo request to POST /public/leads. `website` is a honeypot: hidden from people, filled by bots. */
export function DemoForm() {
  const [form, setForm] = useState(blank);
  const [busy, setBusy] = useState(false);
  const [sent, setSent] = useState(false);
  const [error, setError] = useState("");
  const set = (k: keyof typeof blank) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => setForm({ ...form, [k]: e.target.value });

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      await publicPost("/public/leads", {
        ...form,
        email: form.email || null,
        members: form.members ? Number(form.members) : null,
        message: form.message || null,
        website: form.website || null,
      });
      setSent(true);
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(false);
    }
  }

  if (sent) {
    return (
      <div className="rounded-lg border border-border bg-panel p-6" role="status">
        <CheckCircle2 className="text-ember-text" size={32} aria-hidden />
        <h2 className="mt-3 text-xl font-bold text-ink">Thank you, we&apos;ll call you soon</h2>
        <p className="mt-2 text-muted">We&apos;ll ring {form.phone} to set up a time. Keep your plan names and prices handy.</p>
      </div>
    );
  }

  return (
    <form onSubmit={submit} className="relative grid gap-3 rounded-lg border border-border bg-panel p-6 sm:grid-cols-2">
      <Field label="Your name"><Input required minLength={2} maxLength={120} autoComplete="name" value={form.name} onChange={set("name")} /></Field>
      <Field label="Mobile number"><Input required type="tel" inputMode="tel" minLength={10} maxLength={30} pattern="[0-9+\-\s()]+" autoComplete="tel" placeholder="98765 43210" value={form.phone} onChange={set("phone")} /></Field>
      <Field label="Gym name"><Input required minLength={2} maxLength={160} autoComplete="organization" value={form.gym_name} onChange={set("gym_name")} /></Field>
      <Field label="City"><Input required minLength={2} maxLength={80} autoComplete="address-level2" value={form.city} onChange={set("city")} /></Field>
      <Field label="Email (optional)"><Input type="email" autoComplete="email" value={form.email} onChange={set("email")} /></Field>
      <Field label="Members, roughly (optional)"><Input type="number" min={0} max={100000} inputMode="numeric" value={form.members} onChange={set("members")} /></Field>
      <Field label="Anything we should know? (optional)" className="sm:col-span-2">
        <textarea className="focus-ring min-h-24 w-full rounded-md border border-border px-3 py-2" maxLength={2000} value={form.message} onChange={set("message")} />
      </Field>
      <div aria-hidden className="absolute -left-[10000px] h-px w-px overflow-hidden">
        <label>Website<input tabIndex={-1} autoComplete="off" value={form.website} onChange={set("website")} /></label>
      </div>
      <div className="sm:col-span-2"><ErrorBox message={error} /></div>
      <p className="text-xs text-muted sm:col-span-2">We use these details only to contact you about GymFlow. See our <Link href="/privacy" className="underline">privacy policy</Link>.</p>
      <div className="sm:col-span-2"><Button type="submit" disabled={busy} className="w-full sm:w-auto">{busy ? "Sending…" : "Request a call back"}</Button></div>
    </form>
  );
}
