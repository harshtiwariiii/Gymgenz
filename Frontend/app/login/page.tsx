"use client";

import { useState } from "react";
import Link from "next/link";
import { AuthCard } from "@/components/auth-card";
import { Button, ErrorBox, Field, Input } from "@/components/ui";
import { api, login } from "@/lib/api";
import { homeFor } from "@/lib/session";
import type { User } from "@/lib/types";

const DEMO = process.env.NODE_ENV !== "production";

export default function LoginPage() {
  const [email, setEmail] = useState(DEMO ? "owner@gymflow.example.com" : "");
  const [password, setPassword] = useState(DEMO ? "password123" : "");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setLoading(true);
    setError("");
    try {
      await login(email, password);
      const me = await api<User>("/auth/me");
      // Full navigation so the session provider loads the new user.
      window.location.href = homeFor(me.role.name);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Login failed. Is the API running?");
    } finally {
      setLoading(false);
    }
  }

  return (
    <AuthCard title="GymFlow" sub="Sign in to your gym · अपने जिम में लॉग इन करें">
      <ErrorBox message={error} />
      <form onSubmit={submit} className="space-y-4">
        <Field label="Email"><Input type="email" autoComplete="username" required value={email} onChange={(e) => setEmail(e.target.value)} /></Field>
        <Field label="Password"><Input type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} /></Field>
        <Button className="w-full" disabled={loading}>{loading ? "Signing in…" : "Sign in"}</Button>
      </form>
      <div className="mt-4 flex justify-between text-sm">
        <Link href="/forgot-password" className="font-semibold text-brand underline">Forgot password?</Link>
        <Link href="/" className="text-muted underline">GymFlow website</Link>
      </div>
      {DEMO ? (
        <p className="mt-4 text-xs text-muted">Local demo logins (password123): owner@, reception@, trainer@, member@, admin@gymflow.example.com</p>
      ) : null}
    </AuthCard>
  );
}
