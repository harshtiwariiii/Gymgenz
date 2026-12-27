"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { api, patch, post } from "@/lib/api";
import { useWords } from "@/lib/i18n";
import type { Member } from "@/lib/types";
import { num } from "@/lib/types";
import { Button, ErrorBox, Field, Input, errorText } from "@/components/ui";

const words = {
  en: { same: "This mobile number already belongs to {name}.", openSame: "Open their profile", name: "Full name", mobile: "Mobile number", email: "Email (optional)", address: "Address (optional)", emergency: "Emergency contact (optional)", joined: "Joining date", weight: "Body weight, kg (optional)", whatsapp: "They agree to get reminders on WhatsApp", save: "Save", add: "Add member", cancel: "Cancel" },
  hi: { same: "यह मोबाइल नंबर पहले से {name} का है।", openSame: "उनकी प्रोफ़ाइल खोलें", name: "पूरा नाम", mobile: "मोबाइल नंबर", email: "ईमेल (ज़रूरी नहीं)", address: "पता (ज़रूरी नहीं)", emergency: "इमरजेंसी नंबर (ज़रूरी नहीं)", joined: "जॉइन करने की तारीख", weight: "वज़न, kg (ज़रूरी नहीं)", whatsapp: "वे WhatsApp पर रिमाइंडर के लिए राज़ी हैं", save: "सेव करें", add: "सदस्य जोड़ें", cancel: "रद्द करें" },
};

/** Add a member, or correct their details. */
export function MemberForm({ member, onSaved, onCancel }: { member?: Member; onSaved: (member: Member) => void; onCancel: () => void }) {
  const w = useWords(words);
  const [form, setForm] = useState({
    name: member?.name ?? "", mobile_number: member?.mobile_number ?? "", email: member?.email ?? "", address: member?.address ?? "", emergency_contact: member?.emergency_contact ?? "",
    join_date: member?.join_date ?? new Date().toLocaleDateString("en-CA"), body_weight_kg: member?.body_weight_kg ? String(num(member.body_weight_kg)) : "", whatsapp_consent: member?.whatsapp_consent ?? false,
  });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const set = (k: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement>) => setForm({ ...form, [k]: e.target.value });

  async function save(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    const body = { ...form, email: form.email.trim() || null, address: form.address.trim() || null, emergency_contact: form.emergency_contact.trim() || null, body_weight_kg: form.body_weight_kg || null };
    try {
      onSaved(member ? await patch<Member>(`/members/${member.id}`, body) : await post<Member>("/members", body));
    } catch (e) {
      setError(errorText(e));
      setBusy(false);
    }
  }

  // The same number may belong to a family member, so this warns and does not refuse.
  const digits = form.mobile_number.replace(/\D/g, "").slice(-10);
  const [same, setSame] = useState<{ digits: string; member: Member } | null>(null);
  useEffect(() => {
    if (digits.length < 10) return;
    let latest = true;
    const timer = setTimeout(() => {
      api<Member[]>(`/members?limit=5&q=${digits}`)
        .then((rows) => { const other = rows.find((r) => r.id !== member?.id); if (latest) setSame(other ? { digits, member: other } : null); })
        .catch(() => undefined); // only a hint
    }, 300);
    return () => { latest = false; clearTimeout(timer); };
  }, [digits, member?.id]);

  return (
    <form onSubmit={save}>
      <ErrorBox message={error} />
      <div className="grid gap-3 sm:grid-cols-2">
        <Field label={w("name")}><Input required maxLength={140} autoComplete="off" value={form.name} onChange={set("name")} /></Field>
        <Field label={w("mobile")}><Input required type="tel" inputMode="tel" maxLength={30} autoComplete="off" placeholder="98765 43210" value={form.mobile_number} onChange={set("mobile_number")} /></Field>
        {same && same.digits === digits ? (
          <p role="status" className="border-l-4 border-record pl-3 text-[15px] font-semibold leading-5 sm:col-span-2">{w("same", { name: same.member.name })} <Link href={`/members/${same.member.id}`} className="underline underline-offset-4">{w("openSame")}</Link></p>
        ) : null}
        <Field label={w("email")}><Input type="email" autoComplete="off" value={form.email} onChange={set("email")} /></Field>
        <Field label={w("emergency")}><Input maxLength={80} autoComplete="off" value={form.emergency_contact} onChange={set("emergency_contact")} /></Field>
        <Field label={w("address")} className="sm:col-span-2"><Input autoComplete="off" value={form.address} onChange={set("address")} /></Field>
        <Field label={w("joined")}><Input type="date" required value={form.join_date} onChange={set("join_date")} /></Field>
        <Field label={w("weight")}><Input type="number" inputMode="decimal" min={21} max={399} step={0.1} value={form.body_weight_kg} onChange={set("body_weight_kg")} /></Field>
      </div>
      <label className="mt-3 flex min-h-11 items-center gap-3 text-[15px] font-medium leading-5"><input type="checkbox" className="size-5 flex-none" checked={form.whatsapp_consent} onChange={(e) => setForm({ ...form, whatsapp_consent: e.target.checked })} />{w("whatsapp")}</label>
      <div className="mt-3 flex flex-wrap gap-2"><Button type="submit" disabled={busy}>{member ? w("save") : w("add")}</Button><Button type="button" variant="ghost" onClick={onCancel}>{w("cancel")}</Button></div>
    </form>
  );
}
