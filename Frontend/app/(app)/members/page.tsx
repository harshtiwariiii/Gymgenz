"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { Archive, Camera, Download, ImageIcon, KeyRound, Loader2, Plus, QrCode, RefreshCw, Search, Trash2, X } from "lucide-react";
import { allMembers, api, apiBlobUrl, del, downloadFile, patch, post } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { photoBody, shrink, useCanTakePhoto } from "@/lib/photo";
import { useSession } from "@/lib/session";
import type { Member } from "@/lib/types";
import { Avatar } from "@/components/avatar";
import { Badge, Button, Card, ErrorBox, Field, Input, Notice, PageHeader, Select, Table, errorText } from "@/components/ui";

const empty = { name: "", mobile_number: "", email: "", address: "", emergency_contact: "", join_date: new Date().toLocaleDateString("en-CA"), whatsapp_consent: true, body_weight_kg: "" };

export default function MembersPage() {
  const { t } = useI18n();
  const { user } = useSession();
  const canEdit = user?.role.name === "gym_owner" || user?.role.name === "receptionist";
  const isOwner = user?.role.name === "gym_owner";
  const [erasing, setErasing] = useState<Member | null>(null);
  const [members, setMembers] = useState<Member[]>([]);
  const [q, setQ] = useState("");
  const [status, setStatus] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [form, setForm] = useState<typeof empty | null>(null);
  const [qr, setQr] = useState<{ id: string; name: string; url: string } | null>(null);
  const [loginFor, setLoginFor] = useState<Member | null>(null);
  const [photoFor, setPhotoFor] = useState<Member | null>(null);

  const load = useCallback(async (search = q, st = status) => {
    try {
      const params = new URLSearchParams();
      if (search) params.set("q", search);
      if (st) params.set("status", st);
      setMembers(await allMembers<Member>(params.toString()));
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
      const body = { ...form, email: form.email || null, address: form.address || null, emergency_contact: form.emergency_contact || null, body_weight_kg: form.body_weight_kg || null };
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
      setQr({ id: m.id, name: m.name, url: await apiBlobUrl(`/members/${m.id}/qr.svg`) });
    } catch (e) {
      setError(errorText(e));
    }
  }

  async function rotateQr() {
    if (!qr) return;
    try {
      await post(`/members/${qr.id}/qr/rotate`, {});
      URL.revokeObjectURL(qr.url);
      setQr({ ...qr, url: await apiBlobUrl(`/members/${qr.id}/qr.svg`) });
      setNotice(`${qr.name} has a new QR code. The old one no longer checks in.`);
    } catch (e) {
      setError(errorText(e));
    }
  }

  async function exportData(m: Member) {
    try {
      await downloadFile(`/members/${m.id}/export`, `member-${m.id}.json`);
    } catch (e) {
      setError(errorText(e));
    }
  }

  async function erase(m: Member) {
    try {
      await post(`/members/${m.id}/erase`, {});
      setErasing(null);
      setNotice("Personal data removed. Invoices and payments keep amounts and dates only.");
      load();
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
            <Field label="Email (optional)"><Input type="email" autoComplete="off" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} /></Field>
            <Field label="Address"><Input value={form.address} onChange={(e) => setForm({ ...form, address: e.target.value })} /></Field>
            <Field label="Emergency contact"><Input value={form.emergency_contact} onChange={(e) => setForm({ ...form, emergency_contact: e.target.value })} /></Field>
            <Field label="Join date"><Input type="date" required value={form.join_date} onChange={(e) => setForm({ ...form, join_date: e.target.value })} /></Field>
            <Field label="Body weight kg (optional)"><Input type="number" min={21} max={399} step={0.1} value={form.body_weight_kg} onChange={(e) => setForm({ ...form, body_weight_kg: e.target.value })} /></Field>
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
          <img src={qr.url} alt={`QR code for ${qr.name}`} className="h-40 w-40 rounded-lg bg-white p-2" />
          <div className="flex-1">
            <div className="font-bold">{qr.name}</div>
            <p className="text-sm text-muted">Print this or send it to the member. Scanning it at the desk checks them in.</p>
          </div>
          {canEdit ? <Button variant="ghost" onClick={rotateQr} title="Lost card or a shared screenshot"><RefreshCw size={16} />New code</Button> : null}
          <Button variant="ghost" onClick={() => setQr(null)}><X size={16} />Close</Button>
        </Card>
      ) : null}
      {erasing ? (
        <Card className="mb-4 border-red-500/40 p-4">
          <div className="font-bold">Delete {erasing.name}&apos;s personal data?</div>
          <p className="mt-1 text-sm text-muted">This can&apos;t be undone. Name, contact details, food and workout logs, the login and the QR code are removed. Invoices and payments stay with amounts and dates only, because accounts must be kept for tax. Download the data first if the member asked for a copy.</p>
          <div className="mt-3 flex gap-2">
            <Button variant="danger" onClick={() => erase(erasing)}><Trash2 size={15} />Delete permanently</Button>
            <Button variant="ghost" onClick={() => setErasing(null)}>{t("cancel")}</Button>
          </div>
        </Card>
      ) : null}
      {loginFor ? <LoginPanel member={loginFor} onDone={(msg) => { setLoginFor(null); if (msg) setNotice(msg); load(); }} onError={setError} /> : null}
      {photoFor ? (
        <PhotoPanel
          key={photoFor.id}
          member={photoFor}
          onSaved={(m, msg) => { setPhotoFor(m); setError(""); setNotice(msg); setMembers((all) => all.map((x) => (x.id === m.id ? m : x))); }}
          onClose={() => setPhotoFor(null)}
          onError={setError}
        />
      ) : null}
      <Card className="overflow-hidden">
        <Table head={["Name", "Mobile", "Joined", "Status", "App login", ""]} minWidth={820}>
          {members.map((m) => (
            <tr key={m.id} className="border-t border-border">
              <td className="p-3">
                <div className="flex items-center gap-3">
                  <Avatar name={m.name} photoId={m.photo_id} memberId={m.id} size={36} />
                  <div className="min-w-0">
                    <div className="font-semibold">{m.name}</div>
                    <div className="text-xs font-normal text-muted">{m.email}</div>
                  </div>
                </div>
              </td>
              <td className="p-3">{m.mobile_number}</td>
              <td className="p-3">{m.join_date}</td>
              <td className="p-3">
                {m.erased_at ? <Badge tone="neutral">data deleted</Badge> : <Badge tone={m.status === "active" ? "good" : m.status === "inactive" ? "warn" : "neutral"}>{m.status}</Badge>}
                {m.erasure_requested_at && !m.erased_at ? <div className="mt-1"><Badge tone="bad">asked to delete data</Badge></div> : null}
              </td>
              <td className="p-3">
                {m.staff_login ? <span title="A staff login that trains here too. They manage it on their own account page."><Badge tone="neutral">Staff</Badge></span>
                  : m.has_login ? <Badge tone={m.login_active ? "good" : "warn"}>{m.login_active ? "On" : "Off"}</Badge> : <span className="text-xs text-muted">None</span>}
              </td>
              <td className="p-3">
                <div className="flex justify-end gap-1">
                  {m.erased_at ? null : <Button variant="ghost" className="h-8 px-2" onClick={() => showQr(m)} aria-label={`QR for ${m.name}`}><QrCode size={15} /></Button>}
                  {isOwner && !m.erased_at ? (
                    <>
                      <Button variant="ghost" className="h-8 px-2" onClick={() => exportData(m)} aria-label={`Download ${m.name}'s data`} title="Download all data (DPDP)"><Download size={15} /></Button>
                      <Button variant="ghost" className="h-8 px-2 text-red-400" onClick={() => setErasing(m)} aria-label={`Delete ${m.name}'s personal data`} title="Delete personal data (DPDP)"><Trash2 size={15} /></Button>
                    </>
                  ) : null}
                  {canEdit && m.status !== "archived" && !m.erased_at ? (
                    <>
                      {m.staff_login ? null : <Button variant="ghost" className="h-8 px-2" onClick={() => setPhotoFor(m)} aria-label={`Photo of ${m.name}`} title={m.photo_id ? "Change photo" : "Add photo"}><Camera size={15} /></Button>}
                      {m.staff_login ? null : <Button variant="ghost" className="h-8 px-2" onClick={() => setLoginFor(m)} aria-label={`App login for ${m.name}`}><KeyRound size={15} /></Button>}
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

/** Give a member their own login, reset the password, or switch the login off. */
function LoginPanel({ member, onDone, onError }: { member: Member; onDone: (notice?: string) => void; onError: (m: string) => void }) {
  const [email, setEmail] = useState(member.email ?? "");
  const [password, setPassword] = useState("");

  async function run(action: () => Promise<unknown>, notice: string) {
    try {
      await action();
      onDone(notice);
    } catch (e) {
      onError(errorText(e));
    }
  }

  return (
    <Card className="mb-4 p-4">
      <div className="mb-3 flex items-center justify-between">
        <div>
          <div className="font-bold">App login for {member.name}</div>
          <p className="text-sm text-muted">
            {member.has_login
              ? "Resetting the password or switching the login off signs the member out on every phone."
              : "The member signs in to see their card and membership, and to track calories and strength."}
          </p>
        </div>
        <Button variant="ghost" onClick={() => onDone()}><X size={16} />Close</Button>
      </div>
      {member.has_login ? (
        <div className="flex flex-wrap items-end gap-2">
          <Field label="New password (8+ characters)" className="min-w-56 flex-1">
            <Input type="password" minLength={8} autoComplete="new-password" value={password} onChange={(e) => setPassword(e.target.value)} />
          </Field>
          <Button disabled={password.length < 8} onClick={() => run(() => patch(`/members/${member.id}/login`, { password }), `Password reset for ${member.name}. Share it with them in person.`)}>Reset password</Button>
          <Button
            variant={member.login_active ? "danger" : "ghost"}
            onClick={() => run(() => patch(`/members/${member.id}/login`, { is_active: !member.login_active }), member.login_active ? `${member.name} can no longer sign in.` : `${member.name} can sign in again.`)}
          >
            {member.login_active ? "Switch login off" : "Switch login on"}
          </Button>
        </div>
      ) : (
        <form
          className="flex flex-wrap items-end gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            run(() => post(`/members/${member.id}/login`, { email, password }), `${member.name} can now sign in as ${email}.`);
          }}
        >
          <Field label="Login email" className="min-w-56 flex-1"><Input type="email" autoComplete="off" required value={email} onChange={(e) => setEmail(e.target.value)} /></Field>
          <Field label="First password (8+ characters)" className="min-w-56 flex-1">
            <Input type="password" required minLength={8} autoComplete="new-password" value={password} onChange={(e) => setPassword(e.target.value)} />
          </Field>
          <Button type="submit"><KeyRound size={16} />Create login</Button>
        </form>
      )}
    </Card>
  );
}

/** The front desk adds, changes or removes a member's photo: the same one the member
 * sees on My account. Phones and tablets get the camera and the gallery as two buttons. */
function PhotoPanel({ member, onSaved, onClose, onError }: {
  member: Member;
  onSaved: (member: Member, notice: string) => void;
  onClose: () => void;
  onError: (message: string) => void;
}) {
  const file = useRef<HTMLInputElement>(null);
  const camera = useRef<HTMLInputElement>(null);
  const canTakePhoto = useCanTakePhoto();
  const [busy, setBusy] = useState(false);

  async function send(action: () => Promise<Member>, notice: string) {
    setBusy(true);
    try {
      onSaved(await action(), notice);
    } catch (e) {
      onError(errorText(e));
    } finally {
      setBusy(false);
    }
  }

  async function choose(event: React.ChangeEvent<HTMLInputElement>) {
    const picked = event.target.files?.[0];
    event.target.value = "";
    if (!picked) return;
    const blob = await shrink(picked);
    await send(() => api<Member>(`/members/${member.id}/photo`, photoBody(blob)), `Photo saved for ${member.name}.`);
  }

  return (
    <Card className="mb-4 flex flex-col gap-4 p-4 sm:flex-row sm:items-center">
      <div className="relative self-start sm:self-auto">
        <Avatar name={member.name} photoId={member.photo_id} memberId={member.id} size={96} alt={member.photo_id ? `Photo of ${member.name}` : ""} />
        {busy ? <span className="absolute inset-0 grid place-items-center rounded-full bg-black/60"><Loader2 className="animate-spin text-ember-text" size={26} aria-label="Saving" /></span> : null}
      </div>
      <div className="min-w-0 flex-1">
        <div className="font-bold">Photo of {member.name}</div>
        <p className="mt-1 max-w-prose text-sm text-muted">
          Only with the member&apos;s OK. It helps the desk match a face to a QR card at check-in.
          {member.has_login ? " The member sees the same photo on My account and can change or remove it there." : ""}
          {" "}GymFlow keeps a square copy and drops everything else in the file, including where it was taken.
        </p>
      </div>
      <div className="flex flex-wrap gap-2 sm:flex-col">
        <input ref={file} type="file" accept="image/*" className="sr-only" onChange={choose} aria-label={`Choose a photo of ${member.name}`} tabIndex={-1} />
        <input ref={camera} type="file" accept="image/*" capture="environment" className="sr-only" onChange={choose} aria-label={`Take a photo of ${member.name}`} tabIndex={-1} />
        {canTakePhoto ? (
          <>
            <Button onClick={() => camera.current?.click()} disabled={busy}><Camera size={16} />Take photo</Button>
            <Button variant="ghost" onClick={() => file.current?.click()} disabled={busy}><ImageIcon size={16} />Choose from gallery</Button>
          </>
        ) : (
          <Button onClick={() => file.current?.click()} disabled={busy}><Camera size={16} />{member.photo_id ? "Change photo" : "Choose photo"}</Button>
        )}
        {member.photo_id ? (
          <Button variant="ghost" disabled={busy} onClick={() => window.confirm(`Remove ${member.name}'s photo?`) && send(() => api<Member>(`/members/${member.id}/photo`, { method: "DELETE" }), `Photo removed for ${member.name}.`)}>
            <Trash2 size={16} />Remove
          </Button>
        ) : null}
        <Button variant="ghost" onClick={onClose}><X size={16} />Close</Button>
      </div>
    </Card>
  );
}
