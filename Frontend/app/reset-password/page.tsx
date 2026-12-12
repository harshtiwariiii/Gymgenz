"use client";

import { Suspense, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { AuthCard } from "@/components/auth-card";
import { Button, ErrorBox, Field, Input, Notice, errorText } from "@/components/ui";
import { publicPost } from "@/lib/api";

function ResetForm() {
  const token = useSearchParams().get("token") ?? "";
  const [password, setPassword] = useState("");
  const [again, setAgain] = useState("");
  const [error, setError] = useState("");
  const [done, setDone] = useState(false);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (password !== again) return setError("The two passwords are different.");
    try {
      await publicPost("/auth/reset-password", { token, new_password: password });
      setDone(true);
    } catch (e) {
      setError(errorText(e));
    }
  }

  if (!token) return <ErrorBox message="This link is incomplete. Open the link from the email again, or ask for a new one." />;
  if (done) {
    return (
      <>
        <Notice message="Password changed. You were signed out on every other device." />
        <Link href="/login" className="font-semibold text-brand underline">Sign in</Link>
      </>
    );
  }
  return (
    <>
      <ErrorBox message={error} />
      <form onSubmit={submit} className="space-y-4">
        <Field label="New password (8+ characters)"><Input type="password" autoComplete="new-password" minLength={8} required value={password} onChange={(e) => setPassword(e.target.value)} /></Field>
        <Field label="Type it again"><Input type="password" autoComplete="new-password" minLength={8} required value={again} onChange={(e) => setAgain(e.target.value)} /></Field>
        <Button className="w-full">Set new password</Button>
      </form>
    </>
  );
}

export default function ResetPasswordPage() {
  return (
    <AuthCard title="New password" sub="नया पासवर्ड चुनें">
      <Suspense fallback={null}>
        <ResetForm />
      </Suspense>
    </AuthCard>
  );
}
