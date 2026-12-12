"use client";

import { useState } from "react";
import { Activity } from "lucide-react";
import { Button, Card, ErrorBox, Field, Input } from "@/components/ui";
import { API_BASE, api, setTokens } from "@/lib/api";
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
      const response = await fetch(`${API_BASE}/auth/login`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, password })
      });
      if (response.status === 429) throw new Error("Too many attempts. Wait 15 minutes and try again.");
      if (!response.ok) throw new Error("Wrong email or password.");
      const data = await response.json();
      setTokens(data.access_token, data.refresh_token);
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
    <main className="grid min-h-screen place-items-center bg-surface px-4">
      <Card className="w-full max-w-md p-6">
        <div className="mb-6 flex items-center gap-3">
          <div className="flex h-11 w-11 items-center justify-center rounded-md bg-brand text-white"><Activity /></div>
          <div>
            <h1 className="text-2xl font-bold text-ink">GymFlow</h1>
            <p className="text-sm text-muted">Sign in to your gym · अपने जिम में लॉग इन करें</p>
          </div>
        </div>
        <ErrorBox message={error} />
        <form onSubmit={submit} className="space-y-4">
          <Field label="Email"><Input type="email" autoComplete="username" required value={email} onChange={(e) => setEmail(e.target.value)} /></Field>
          <Field label="Password"><Input type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} /></Field>
          <Button className="w-full" disabled={loading}>{loading ? "Signing in…" : "Sign in"}</Button>
        </form>
        {DEMO ? (
          <p className="mt-4 text-xs text-muted">Local demo logins (password123): owner@, reception@, trainer@, member@, admin@gymflow.example.com</p>
        ) : null}
      </Card>
    </main>
  );
}
