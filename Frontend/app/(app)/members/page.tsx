"use client";

import { useCallback, useEffect, useState } from "react";
import { Archive, Plus, QrCode, Search, X } from "lucide-react";
import { api, apiBlobUrl, del, patch, post } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { useSession } from "@/lib/session";
import type { Member } from "@/lib/types";
import { Badge, Button, Card, ErrorBox, Field, Input, Notice, PageHeader, Select, Table, errorText } from "@/components/ui";

const empty = { name: "", mobile_number: "", email: "", address: "", emergency_contact: "", join_date: new Date().toLocaleDateString("en-CA"), whatsapp_consent: true };

export default function MembersPage() {
  const { t } = useI18n();
  const { user } = useSession();
  const canEdit = user?.role.name === "gym_owner" || user?.role.name === "receptionist";
  const [members, setMembers] = useState<Member[]>([]);
  const [q, setQ] = useState("");
  const [status, setStatus] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [form, setForm] = useState<typeof empty | null>(null);
  const [qr, setQr] = useState<{ name: string; url: string } | null>(null);

  const load = useCallback(async (search = q, st = status) => {
    try {
      const params = new URLSearchParams({ limit: "200" });
      if (search) params.set("q", search);
      if (st) params.set("status", st);
      setMembers(await api<Member[]>(`/members?${params}`));
    } catch (e) {
      setError(errorText(e));
    }
  }, [q, status]);

  useEffect(() => {
    load("", "");
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function create(event: React.FormEvent) {
    event.preventDefault();
    if (!form) return;
    try {
      const body = { ...form, email: form.email || null, address: form.address || null, emergency_contact: form.emergency_contact || null };
      const m = await post<Member>("/members", body);
      setForm(null);
      setNotice(`${m.name} added. Assign a plan in Memberships.`);
      load();
    } catch (e) {
      setError(errorText(e));
    }
  }

  async function showQr(m: Member) {
    try {
      setQr({ name: m.name, url: await apiBlobUrl(`/members/${m.id}/qr.svg`) });
    } catch (e) {
      setError(errorText(e));
    }
  }

  return (
    <section>
      <PageHeader title={t("members.title")} sub={t("members.sub")} action={canEdit ? <Button onClick={() => setForm(form ? null : { ...empty })}><Plus size={16} />{t("members.new")}</Button> : null} />
      <ErrorBox message={error} />
      <Notice message={notice} />
      {form ? (
        <Card className="mb-4 p-4">
          <form onSubmit={create} className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            <Field label="Name"><Input required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} /></Field>
            <Field label="Mobile"><Input required type="tel" inputMode="tel" value={form.mobile_number} onChange={(e) => setForm({ ...form, mobile_number: e.target.value })} placeholder="98765 43210" /></Field>
            <Field label="Email (optional)"><Input type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} /></Field>
            <Field label="Address"><Input value={form.address} onChange={(e) => setForm({ ...form, address: e.target.value })} /></Field>
            <Field label="Emergency contact"><Input value={form.emergency_contact} onChange={(e) => setForm({ ...form, emergency_contact: e.target.value })} /></Field>
            <Field label="Join date"><Input type="date" required value={form.join_date} onChange={(e) => setForm({ ...form, join_date: e.target.value })} /></Field>
            <label className="flex items-center gap-2 text-sm font-semibold sm:col-span-2">
              <input type="checkbox" checked={form.whatsapp_consent} onChange={(e) => setForm({ ...form, whatsapp_consent: e.target.checked })} />
              Member agrees to get reminders on WhatsApp
            </label>
            <div className="flex gap-2 sm:col-span-2 lg:col-span-1 lg:justify-end">
              <Button type="button" variant="ghost" onClick={() => setForm(null)}>{t("cancel")}</Button>
              <Button type="submit">{t("save")}</Button>
            </div>
          </form>
        </Card>
      ) : null}
      <Card className="mb-4 p-4">
        <form className="flex flex-wrap gap-2" onSubmit={(e) => { e.preventDefault(); load(); }}>
          <Input className="min-w-48 flex-1" placeholder="Search name, mobile, email" value={q} onChange={(e) => setQ(e.target.value)} />
          <Select className="w-40" value={status} onChange={(e) => { setStatus(e.target.value); load(q, e.target.value); }} aria-label="Status">
            <option value="">Active + inactive</option>
            <option value="active">Active</option>
            <option value="inactive">Inactive</option>
            <option value="archived">Archived</option>
          </Select>
          <Button type="submit"><Search size={16} />{t("search")}</Button>
        </form>
      </Card>
      {qr ? (
        <Card className="mb-4 flex flex-wrap items-center gap-4 p-4">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={qr.url} alt={`QR code for ${qr.name}`} className="h-40 w-40" />
          <div className="flex-1">
            <div className="font-bold">{qr.name}</div>
            <p className="text-sm text-muted">Print this or send it to the member. Scanning it at the desk checks them in.</p>
          </div>
          <Button variant="ghost" onClick={() => setQr(null)}><X size={16} />Close</Button>
        </Card>
      ) : null}
      <Card className="overflow-hidden">
        <Table head={["Name", "Mobile", "Joined", "Status", "WhatsApp", ""]} minWidth={760}>
          {members.map((m) => (
            <tr key={m.id} className="border-t border-border">
              <td className="p-3 font-semibold">{m.name}<div className="text-xs font-normal text-muted">{m.email}</div></td>
              <td className="p-3">{m.mobile_number}</td>
              <td className="p-3">{m.join_date}</td>
              <td className="p-3"><Badge tone={m.status === "active" ? "good" : m.status === "inactive" ? "warn" : "neutral"}>{m.status}</Badge></td>
              <td className="p-3">{m.whatsapp_consent ? "Yes" : "No"}</td>
              <td className="p-3">
                <div className="flex justify-end gap-1">
                  <Button variant="ghost" className="h-8 px-2" onClick={() => showQr(m)} aria-label={`QR for ${m.name}`}><QrCode size={15} /></Button>
                  {canEdit && m.status !== "archived" ? (
                    <>
                      <Button variant="ghost" className="h-8 px-2 text-xs" onClick={async () => { await patch(`/members/${m.id}`, { status: m.status === "active" ? "inactive" : "active" }).catch((e) => setError(errorText(e))); load(); }}>
                        {m.status === "active" ? "Mark inactive" : "Mark active"}
                      </Button>
                      <Button variant="danger" className="h-8 px-2" aria-label={`Archive ${m.name}`} onClick={async () => { await del(`/members/${m.id}`).catch((e) => setError(errorText(e))); load(); }}><Archive size={15} /></Button>
                    </>
                  ) : null}
                </div>
              </td>
            </tr>
          ))}
        </Table>
      </Card>
    </section>
  );
}
