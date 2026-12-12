"use client";

import { useState } from "react";
import { Download, KeyRound, Trash2 } from "lucide-react";
import { downloadFile, post } from "@/lib/api";
import { useSession } from "@/lib/session";
import { Button, Card, ErrorBox, Field, Input, Notice, PageHeader, errorText } from "@/components/ui";

export default function AccountPage() {
  const { user } = useSession();
  const [form, setForm] = useState({ current_password: "", new_password: "", again: "" });
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const isMember = user?.role.name === "member";

  async function change(event: React.FormEvent) {
    event.preventDefault();
    setError("");
    if (form.new_password !== form.again) return setError("The two new passwords are different.");
    try {
      await post("/auth/change-password", { current_password: form.current_password, new_password: form.new_password });
      setForm({ current_password: "", new_password: "", again: "" });
      setNotice("Password changed. Every other phone and computer was signed out.");
    } catch (e) {
      setError(errorText(e));
    }
  }

  async function requestErasure() {
    if (!window.confirm("Ask the gym to delete your data? Your login will stop working once they do it.")) return;
    try {
      const r = await post<{ detail: string }>("/me/erasure-request", {});
      setNotice(r.detail);
    } catch (e) {
      setError(errorText(e));
    }
  }

  return (
    <section>
      <PageHeader title="My account" sub={user ? `${user.name} · ${user.email}` : undefined} />
      <ErrorBox message={error} />
      <Notice message={notice} />
      <Card className="max-w-xl p-4">
        <h2 className="mb-3 flex items-center gap-2 font-bold"><KeyRound size={18} />Change password</h2>
        <form onSubmit={change} className="space-y-3">
          <Field label="Current password"><Input type="password" autoComplete="current-password" required value={form.current_password} onChange={(e) => setForm({ ...form, current_password: e.target.value })} /></Field>
          <Field label="New password (8+ characters)"><Input type="password" autoComplete="new-password" minLength={8} required value={form.new_password} onChange={(e) => setForm({ ...form, new_password: e.target.value })} /></Field>
          <Field label="New password again"><Input type="password" autoComplete="new-password" minLength={8} required value={form.again} onChange={(e) => setForm({ ...form, again: e.target.value })} /></Field>
          <Button type="submit">Change password</Button>
        </form>
      </Card>
      {isMember ? (
        <Card className="mt-4 max-w-xl p-4">
          <h2 className="mb-1 font-bold">My data</h2>
          <p className="mb-3 text-sm text-muted">
            Under India&apos;s data protection law (DPDP Act 2023) you can get a copy of your data and ask for it to be deleted.
            The gym keeps payment amounts and dates without your name, because tax law requires it.
          </p>
          <div className="flex flex-wrap gap-2">
            <Button variant="ghost" onClick={() => downloadFile("/me/export", "my-gymflow-data.json").catch((e) => setError(errorText(e)))}><Download size={16} />Download my data</Button>
            <Button variant="danger" onClick={requestErasure}><Trash2 size={16} />Ask the gym to delete my data</Button>
          </div>
        </Card>
      ) : null}
    </section>
  );
}
