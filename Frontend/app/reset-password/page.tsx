"use client";

import { Suspense, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { AuthCard } from "@/components/auth-card";
import { PasswordInput, PasswordMeter } from "@/components/password-input";
import { Button, ErrorBox, Field, Notice, errorText } from "@/components/ui";
import { publicPost } from "@/lib/api";

function ResetForm() {
  const token = useSearchParams().get("token") ?? "";
  const [password, setPassword] = useState("");
  const [again, setAgain] = useState("");
  const [error, setError] = useState("");
  const [done, setDone] = useState(false);
  const [busy, setBusy] = useState(false);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (password !== again) return setError("The two passwords are different.");
    setBusy(true);
    setError("");
    try {
      await publicPost("/auth/reset-password", { token, new_password: password });
      setDone(true);
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(false);
    }
  }

  if (!token) return <ErrorBox message="This link is incomplete. Open the link from the email again, or ask for a new one." />;
  if (done) {
    return (
      <>
        <Notice message="Password changed. You were signed out on every other device." />
        <Link href="/login" className="inline-flex h-12 w-full items-center justify-center rounded-lg bg-brand font-semibold text-brand-ink hover:bg-brand-hover">Sign in</Link>
      </>
    );
  }
  return (
    <>
      <ErrorBox message={error} />
      <form onSubmit={submit} className="space-y-4">
        <div>
          <Field label="New password (8+ characters)"><PasswordInput autoComplete="new-password" minLength={8} maxLength={128} required autoFocus className="h-12" value={password} onChange={(e) => setPassword(e.target.value)} /></Field>
          <PasswordMeter password={password} />
        </div>
        <Field label="Type it again"><PasswordInput autoComplete="new-password" minLength={8} maxLength={128} required className="h-12" value={again} onChange={(e) => setAgain(e.target.value)} /></Field>
        <Button className="h-12 w-full text-base" disabled={busy}>{busy ? "Saving…" : "Set new password"}</Button>
      </form>
    </>
  );
}

export default function ResetPasswordPage() {
  return (
    <AuthCard title="Choose a new password" sub="नया पासवर्ड चुनें">
      <Suspense fallback={null}>
        <ResetForm />
      </Suspense>
    </AuthCard>
  );
}
