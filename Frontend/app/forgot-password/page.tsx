"use client";

import { useState } from "react";
import Link from "next/link";
import { AuthCard } from "@/components/auth-card";
import { Button, ErrorBox, Field, Input, Notice, errorText } from "@/components/ui";
import { publicPost } from "@/lib/api";
import { useTr } from "@/lib/hindi";

export default function ForgotPasswordPage() {
  const tr = useTr();
  const [email, setEmail] = useState("");
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [sending, setSending] = useState(false);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setSending(true);
    setError("");
    try {
      const r = await publicPost<{ detail: string }>("/auth/forgot-password", { email });
      setNotice(r.detail);
    } catch (e) {
      setError(errorText(e));
    } finally {
      setSending(false);
    }
  }

  return (
    <AuthCard title={tr("Forgot your password?")} sub={tr("We will email you a link to set a new one.")}>
      <ErrorBox message={error} />
      <Notice message={notice && tr(notice)} />
      {notice ? null : (
        <form onSubmit={submit} className="space-y-4">
          <Field label={tr("Your login email")}><Input type="email" inputMode="email" autoComplete="username" autoFocus required placeholder="you@yourgym.in" className="h-12" value={email} onChange={(e) => setEmail(e.target.value)} /></Field>
          <Button className="h-12 w-full text-base" disabled={sending}>{sending ? tr("Sending…") : tr("Email me a reset link")}</Button>
        </form>
      )}
      <div className="mt-6 space-y-3 text-[15px] text-muted">
        <p>{tr("Staff and members without email access: ask your gym owner to set a new password for you. Gym owners can also ask GymFlow support.")}</p>
        <Link href="/login" className="inline-block font-semibold text-ember-text hover:underline">← {tr("Back to sign in")}</Link>
      </div>
    </AuthCard>
  );
}
