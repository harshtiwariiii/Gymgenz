"use client";

import { useState } from "react";
import Link from "next/link";
import { AuthCard } from "@/components/auth-card";
import { Button, ErrorBox, Field, Input, Notice, errorText } from "@/components/ui";
import { publicPost } from "@/lib/api";

export default function ForgotPasswordPage() {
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
    <AuthCard title="Forgot password" sub="पासवर्ड भूल गए? हम ईमेल पर लिंक भेजेंगे।">
      <ErrorBox message={error} />
      <Notice message={notice} />
      {notice ? null : (
        <form onSubmit={submit} className="space-y-4">
          <Field label="Your login email"><Input type="email" autoComplete="username" required value={email} onChange={(e) => setEmail(e.target.value)} /></Field>
          <Button className="w-full" disabled={sending}>{sending ? "Sending…" : "Email me a reset link"}</Button>
        </form>
      )}
      <div className="mt-4 space-y-2 text-sm text-muted">
        <p>Staff and members without email access: ask your gym owner to set a new password for you. Gym owners can also ask GymFlow support.</p>
        <Link href="/login" className="font-semibold text-brand underline">Back to sign in</Link>
      </div>
    </AuthCard>
  );
}
