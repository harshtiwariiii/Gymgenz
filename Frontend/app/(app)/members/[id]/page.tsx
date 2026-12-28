"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { ArrowLeft, Camera, Download, ImageIcon, MessageCircle, Phone, Printer, RefreshCw } from "lucide-react";
import { api, apiBlobUrl, del, downloadFile, patch, post } from "@/lib/api";
import { clock, dayOf, shortDay } from "@/lib/home";
import { useI18n, useWords } from "@/lib/i18n";
import { telUrl, whatsappUrl } from "@/lib/phone";
import { photoBody, shrink, useCanTakePhoto } from "@/lib/photo";
import { useSession } from "@/lib/session";
import type { Attendance, Invoice, Member, Membership, Payment, Plan } from "@/lib/types";
import { inr, num } from "@/lib/types";
import { Avatar } from "@/components/avatar";
import { List, ListRow, Loading } from "@/components/list";
import { MemberForm } from "@/components/member-form";
import { BillRow, PaymentRow, ReceiptBox, TakePayment } from "@/components/money";
import { PasswordInput } from "@/components/password-input";
import { MembershipRow, SellPlan } from "@/components/plans";
import { Badge, Button, Card, ErrorBox, Field, Input, Notice, SectionTitle, buttonClass, errorText } from "@/components/ui";

const words = {
  en: {
    back: "Members", call: "Call", whatsapp: "WhatsApp", inactive: "Inactive", archived: "Archived", erased: "Personal data deleted", asked: "This member asked for their data to be deleted. Do it under “Data and closing” below.",
    added: "{name} is added. Start a plan next.", plan: "Plan", noPlan: "No plan yet.", start: "Start a plan", renew: "Renew", older: "Show {n} older",
    money: "Money", owes: "{amount} due", clear: "Nothing due", other: "Something else", noPay: "No payments yet.", visits: "Visits", noVisits: "No visits yet.", checkin: "Check in now", checked: "Checked in.", min: "{n} min", inside: "inside now", noOut: "no check-out",
    details: "Details", edit: "Edit", saved: "Saved.", mobile: "Mobile", email: "Email", address: "Address", emergency: "Emergency contact", joined: "Joined", weight: "Body weight", reminders: "WhatsApp reminders", yes: "Yes", no: "No",
    photo: "Photo", photoWhy: "With their OK. It lets the desk match a face to the QR code.", take: "Take photo", gallery: "Choose from gallery", choose: "Choose photo", removePhoto: "Remove photo", removeSure: "Remove this photo?", of: "Photo of {name}",
    login: "App login", loginOff: "No login yet. With one they see their plan, visits, bills, calories and strength on their phone.", staff: "This is a staff login that trains here too. They manage it in My account.", loginEmail: "Login email", first: "First password (8+ characters)", create: "Create login", created: "{name} can sign in now. Tell them the password in person.",
    on: "They can sign in.", offNow: "The login is switched off.", newPass: "New password (8+ characters)", reset: "Change password", resetDone: "Password changed. They are signed out everywhere.", switchOff: "Switch login off", switchOn: "Switch login on",
    qr: "QR code", qrText: "The same code is on their phone. Print it for a card, or make a new one if it was lost or shared.", show: "Show QR", print: "Print", fresh: "New code", freshSure: "Make a new code? The old one stops working.",
    data: "Data and closing", markOff: "Mark inactive", markOn: "Mark active", archive: "Archive", archiveSure: "Archive {name}? They leave the active list; their history stays.", copy: "Download their data", erase: "Delete personal data",
    eraseText: "This can't be undone. Name, contact details, photo, food and workout logs, login and QR code are removed. Bills and payments keep only amounts and dates, because accounts must be kept for tax. Type the member's name to go on.", eraseDo: "Delete for good", cancel: "Cancel", eraseDone: "Personal data deleted.",
  },
  hi: {
    back: "सदस्य", call: "कॉल", whatsapp: "WhatsApp", inactive: "इनएक्टिव", archived: "पुराने सदस्य", erased: "निजी डेटा हटाया गया", asked: "इन्होंने अपना डेटा हटाने को कहा है। नीचे “डेटा और बंद करना” में हटाएँ।",
    added: "{name} जुड़ गए। अब प्लान शुरू करें।", plan: "प्लान", noPlan: "अभी कोई प्लान नहीं।", start: "प्लान शुरू करें", renew: "रिन्यू करें", older: "{n} पुराने देखें",
    money: "पैसे", owes: "{amount} बाकी", clear: "कुछ बाकी नहीं", other: "किसी और चीज़ के पैसे", noPay: "अभी कोई भुगतान नहीं।", visits: "विज़िट", noVisits: "अभी कोई विज़िट नहीं।", checkin: "अभी चेक-इन करें", checked: "चेक-इन हो गया।", min: "{n} मिनट", inside: "अभी अंदर", noOut: "चेक-आउट नहीं हुआ",
    details: "जानकारी", edit: "बदलें", saved: "सेव हो गया।", mobile: "मोबाइल", email: "ईमेल", address: "पता", emergency: "इमरजेंसी नंबर", joined: "जॉइन किया", weight: "वज़न", reminders: "WhatsApp रिमाइंडर", yes: "हाँ", no: "नहीं",
    photo: "फ़ोटो", photoWhy: "उनसे पूछकर। इससे डेस्क QR कोड के साथ चेहरा मिला पाता है।", take: "फ़ोटो लें", gallery: "गैलरी से चुनें", choose: "फ़ोटो चुनें", removePhoto: "फ़ोटो हटाएँ", removeSure: "यह फ़ोटो हटाएँ?", of: "{name} की फ़ोटो",
    login: "ऐप लॉगिन", loginOff: "अभी लॉगिन नहीं है। लॉगिन से वे फ़ोन पर प्लान, विज़िट, बिल, कैलोरी और ताकत देखते हैं।", staff: "यह स्टाफ का लॉगिन है जो यहाँ ट्रेनिंग भी करते हैं। वे इसे मेरा अकाउंट में संभालते हैं।", loginEmail: "लॉगिन ईमेल", first: "पहला पासवर्ड (8+ अक्षर)", create: "लॉगिन बनाएँ", created: "{name} अब लॉगिन कर सकते हैं। पासवर्ड उन्हें सामने बताएँ।",
    on: "वे लॉगिन कर सकते हैं।", offNow: "लॉगिन बंद है।", newPass: "नया पासवर्ड (8+ अक्षर)", reset: "पासवर्ड बदलें", resetDone: "पासवर्ड बदल गया। वे हर फ़ोन से लॉगआउट हो गए।", switchOff: "लॉगिन बंद करें", switchOn: "लॉगिन चालू करें",
    qr: "QR कोड", qrText: "यही कोड उनके फ़ोन पर है। कार्ड के लिए प्रिंट करें, या खो जाए तो नया बनाएँ।", show: "QR दिखाएँ", print: "प्रिंट करें", fresh: "नया कोड", freshSure: "नया कोड बनाएँ? पुराना काम करना बंद कर देगा।",
    data: "डेटा और बंद करना", markOff: "इनएक्टिव करें", markOn: "एक्टिव करें", archive: "पुराने में डालें", archiveSure: "{name} को पुराने सदस्यों में डालें? रिकॉर्ड बना रहेगा।", copy: "उनका डेटा डाउनलोड करें", erase: "निजी डेटा हटाएँ",
    eraseText: "यह वापस नहीं होगा। नाम, संपर्क, फ़ोटो, खाना और वर्कआउट के रिकॉर्ड, लॉगिन और QR कोड हट जाएँगे। बिल और भुगतान में सिर्फ़ रकम और तारीख रहेगी, क्योंकि टैक्स के लिए हिसाब रखना होता है। आगे बढ़ने के लिए सदस्य का नाम लिखें।", eraseDo: "हमेशा के लिए हटाएँ", cancel: "रद्द करें", eraseDone: "निजी डेटा हटा दिया गया।",
  },
};
type Words = ReturnType<typeof useWords<keyof typeof words.en>>;
const FIRST = 3;

export default function MemberPage() {
  const { id } = useParams<{ id: string }>();
  const w = useWords(words);
  const role = useSession().user?.role.name;
  const owner = role === "gym_owner";
  const desk = owner || role === "receptionist";
  const [m, setMember] = useState<Member | null>(null);
  const [plans, setPlans] = useState<Plan[]>([]);
  const [memberships, setMemberships] = useState<Membership[] | null>(null);
  const [bills, setBills] = useState<Invoice[] | null>(null);
  const [payments, setPayments] = useState<Payment[] | null>(null);
  const [visits, setVisits] = useState<Attendance[] | null>(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [receipt, setReceipt] = useState("");
  const [selling, setSelling] = useState(false);
  const [round, setRound] = useState(0);
  const again = useCallback(() => setRound((r) => r + 1), []);

  useEffect(() => {
    if (!role) return;
    let latest = true;
    const get = <T,>(path: string, set: (value: T) => void) => api<T>(path).then((value) => { if (latest) set(value); }).catch((e) => { if (latest) setError(errorText(e)); });
    get<Member>(`/members/${id}`, setMember);
    get<Membership[]>(`/memberships?member_id=${id}&include_cancelled=true&limit=200`, (rows) => setMemberships([...rows].reverse())); // newest first
    get<Attendance[]>(`/attendance?member_id=${id}&limit=10`, setVisits);
    if (desk) {
      get<Plan[]>("/membership-plans", setPlans);
      get<Invoice[]>(`/invoices?unpaid=true&member_id=${id}`, setBills);
      get<Payment[]>(`/payments?member_id=${id}&limit=50`, setPayments);
    }
    return () => { latest = false; };
  }, [id, role, desk, round]);

  // Straight after adding someone, the next thing is their plan.
  const named = m?.name;
  const greeted = useRef(false);
  useEffect(() => {
    if (!named || greeted.current || new URLSearchParams(window.location.search).get("new") !== "1") return;
    greeted.current = true;
    window.history.replaceState(null, "", window.location.pathname);
    setNotice(w("added", { name: named }));
    setSelling(true);
  }, [named, w]);

  const say = (text: string) => { setNotice(text); setError(""); };
  const paid = (p?: Payment) => { if (p) setReceipt(p.id); setSelling(false); say(""); again(); };
  const live = !!m && m.status !== "archived" && !m.erased_at;

  if (!m) return <section><Back w={w} /><ErrorBox message={error} />{error ? null : <Card className="p-4"><Loading rows={4} /></Card>}</section>;
  return (
    <section>
      <Back w={w} />
      <div className="mb-5 flex flex-wrap items-center gap-4">
        <Avatar name={m.name} photoId={m.photo_id} memberId={m.id} size={84} alt={m.photo_id ? w("of", { name: m.name }) : ""} />
        <div className="min-w-0 flex-1 basis-52">
          <h1 className="break-words text-[32px] font-extrabold leading-[1.05] tracking-[-0.8px] sm:text-[38px]">{m.name}</h1>
          <p className="mt-1 text-base leading-6 text-soft">{m.mobile_number}</p>
          {m.erased_at ? <Badge>{w("erased")}</Badge> : m.status !== "active" ? <Badge tone="warn">{w(m.status)}</Badge> : null}
        </div>
        {m.erased_at ? null : (
          <div className="flex gap-2 max-sm:w-full">
            <a href={telUrl(m.mobile_number)} className={buttonClass("ghost", "max-sm:flex-1")}><Phone size={16} aria-hidden />{w("call")}</a>
            <a href={whatsappUrl(m.mobile_number)} target="_blank" rel="noreferrer" className={buttonClass("ghost", "max-sm:flex-1")}><MessageCircle size={16} aria-hidden />{w("whatsapp")}</a>
          </div>
        )}
      </div>
      <ErrorBox message={error} />
      <Notice message={notice} />
      {m.erasure_requested_at && !m.erased_at ? <p className="mb-4 border-l-4 border-record pl-3 text-[15px] font-semibold leading-5">{w("asked")}</p> : null}

      <div className="grid items-start gap-4 xl:grid-cols-[1fr_440px]">
        <div className="space-y-4">
          <Card className="px-4 pb-2 pt-4">
            <SectionTitle side={desk && live && !selling ? <Button onClick={() => { setSelling(true); say(""); }}>{memberships?.length ? w("renew") : w("start")}</Button> : null}>{w("plan")}</SectionTitle>
            {selling ? <div className="pb-2"><SellPlan memberId={m.id} plans={plans} renewing={!!memberships?.length} onSold={again} onChanged={paid} onClose={() => setSelling(false)} /></div> : null}
            {memberships === null ? <Loading rows={1} /> : memberships.length === 0 ? (selling ? null : <p className="pb-2 pt-1 text-[15px] text-soft">{w("noPlan")}</p>)
              : <Short rows={memberships} w={w} render={(x) => <MembershipRow key={x.id} m={x} canSell={desk} onChanged={again} />} />}
          </Card>

          {desk ? <Money member={m} bills={bills} payments={payments} live={live} receipt={receipt} onReceiptClosed={() => setReceipt("")} onPaid={paid} w={w} /> : null}
          <Visits member={m} visits={visits} live={live && m.status === "active"} onDone={() => { say(w("checked")); again(); }} onError={setError} w={w} />
        </div>

        <div className="space-y-4">
          <Details member={m} canEdit={desk && live} onSaved={(next) => { setMember(next); say(w("saved")); }} w={w} />
          {desk && live ? (
            <>
              {m.staff_login ? null : <Photo member={m} onSaved={(next) => { setMember(next); say(w("saved")); }} onError={setError} w={w} />}
              <Login member={m} onSaved={(next, text) => { setMember(next); say(text); }} onError={setError} w={w} />
              <QrCard member={m} onError={setError} w={w} />
            </>
          ) : null}
          {desk && !m.erased_at ? <DataCard member={m} owner={owner} onSaved={(next, text) => { setMember(next); say(text); window.scrollTo({ top: 0 }); again(); }} onError={setError} w={w} /> : null}
        </div>
      </div>
    </section>
  );
}

const Back = ({ w }: { w: Words }) => <Link href="/members" className="mb-3 inline-flex min-h-11 items-center gap-1.5 text-[15px] font-semibold text-soft hover:text-white"><ArrowLeft size={16} aria-hidden />{w("back")}</Link>;

/** The newest few, and a button for the rest. */
function Short<T>({ rows, render, w }: { rows: T[]; render: (row: T) => React.ReactNode; w: Words }) {
  const [all, setAll] = useState(false);
  return (
    <>
      <List>{(all ? rows : rows.slice(0, FIRST)).map(render)}</List>
      {!all && rows.length > FIRST ? <Button variant="ghost" className="mb-2 mt-1 w-full" onClick={() => setAll(true)}>{w("older", { n: rows.length - FIRST })}</Button> : null}
    </>
  );
}

function Money({ member, bills, payments, live, receipt, onReceiptClosed, onPaid, w }: { member: Member; bills: Invoice[] | null; payments: Payment[] | null; live: boolean; receipt: string; onReceiptClosed: () => void; onPaid: (payment?: Payment) => void; w: Words }) {
  const [other, setOther] = useState(false);
  // Older entries can hold a due of their own, outside any bill.
  const due = (bills ?? []).reduce((sum, i) => sum + num(i.due_amount), 0) + (payments ?? []).filter((p) => p.status === "ok" && !p.invoice_id).reduce((sum, p) => sum + num(p.due_amount), 0);
  return (
    <Card className="px-4 pb-2 pt-4">
      <SectionTitle side={bills && payments ? <Badge tone={due > 0 ? "warn" : "good"}>{due > 0 ? w("owes", { amount: inr(due) }) : w("clear")}</Badge> : null}>{w("money")}</SectionTitle>
      {receipt ? <div className="pb-3"><ReceiptBox paymentId={receipt} onClose={onReceiptClosed} /></div> : null}
      {bills?.length ? <List className="border-b border-border">{bills.map((i) => <BillRow key={i.id} invoice={i} onSaved={onPaid} onClosed={() => onPaid()} />)}</List> : null}
      {payments === null ? <Loading /> : payments.length === 0 ? <p className="pt-3 text-[15px] text-soft">{w("noPay")}</p> : <Short rows={payments} w={w} render={(p) => <PaymentRow key={p.id} payment={p} onChanged={onPaid} />} />}
      {live ? <div className="py-3">{other ? <TakePayment target={{ kind: "other", member_id: member.id, member_name: member.name }} onCancel={() => setOther(false)} onSaved={(p) => { setOther(false); onPaid(p); }} /> : <Button variant="ghost" onClick={() => setOther(true)}>{w("other")}</Button>}</div> : null}
    </Card>
  );
}

function Visits({ member, visits, live, onDone, onError, w }: { member: Member; visits: Attendance[] | null; live: boolean; onDone: () => void; onError: (text: string) => void; w: Words }) {
  const { lang } = useI18n();
  const zone = useSession().user?.gym?.timezone;
  const inside = visits?.some((v) => !v.check_out_time);
  return (
    <Card className="px-4 pb-2 pt-4">
      <SectionTitle side={live && visits && !inside ? <Button variant="ghost" onClick={() => post("/attendance/check-in", { member_id: member.id }).then(onDone).catch((e) => onError(errorText(e)))}>{w("checkin")}</Button> : null}>{w("visits")}</SectionTitle>
      {visits === null ? <Loading rows={2} /> : visits.length === 0 ? <p className="pb-2 pt-1 text-[15px] text-soft">{w("noVisits")}</p> : (
        <Short rows={visits} w={w} render={(v) => <ListRow key={v.id} title={dayOf(v.check_in_time, lang, zone)} sub={clock(v.check_in_time, lang, zone)} side={!v.check_out_time ? <Badge tone="good">{w("inside")}</Badge> : <span className="text-soft">{v.auto_closed ? w("noOut") : w("min", { n: v.duration_minutes ?? 0 })}</span>} />} />
      )}
    </Card>
  );
}

function Details({ member: m, canEdit, onSaved, w }: { member: Member; canEdit: boolean; onSaved: (member: Member) => void; w: Words }) {
  const { lang } = useI18n();
  const [editing, setEditing] = useState(false);
  const facts = [
    [w("mobile"), m.mobile_number], [w("email"), m.email], [w("address"), m.address], [w("emergency"), m.emergency_contact], [w("joined"), `${shortDay(m.join_date, lang)} ${m.join_date.slice(0, 4)}`],
    [w("weight"), m.body_weight_kg ? `${num(m.body_weight_kg)} kg` : null], [w("reminders"), m.whatsapp_consent ? w("yes") : w("no")],
  ].filter(([, value]) => value);
  return (
    <Card className="p-4">
      <SectionTitle side={canEdit && !editing ? <Button variant="ghost" onClick={() => setEditing(true)}>{w("edit")}</Button> : null}>{w("details")}</SectionTitle>
      {editing ? <div className="mt-3"><MemberForm member={m} onCancel={() => setEditing(false)} onSaved={(next) => { setEditing(false); onSaved(next); }} /></div> : (
        <dl className="mt-2 space-y-2 text-[15px] leading-5">
          {facts.map(([label, value]) => <div key={label} className="flex justify-between gap-4"><dt className="flex-none text-muted">{label}</dt><dd className="min-w-0 break-words text-right">{value}</dd></div>)}
        </dl>
      )}
    </Card>
  );
}

function Photo({ member, onSaved, onError, w }: { member: Member; onSaved: (member: Member) => void; onError: (text: string) => void; w: Words }) {
  const file = useRef<HTMLInputElement>(null);
  const camera = useRef<HTMLInputElement>(null);
  const canTake = useCanTakePhoto();
  const card = useRef<HTMLDivElement>(null);
  const [busy, setBusy] = useState(false);
  // The desk comes here from an accepted joining form to take the photo.
  useEffect(() => { if (new URLSearchParams(window.location.search).get("photo") === "1") card.current?.scrollIntoView({ block: "center" }); }, []);

  async function run(action: () => Promise<Member>) {
    setBusy(true);
    try {
      onSaved(await action());
    } catch (e) {
      onError(errorText(e));
    } finally {
      setBusy(false);
    }
  }
  async function choose(event: React.ChangeEvent<HTMLInputElement>) {
    const picked = event.target.files?.[0];
    event.target.value = "";
    if (picked) await run(async () => api<Member>(`/members/${member.id}/photo`, photoBody(await shrink(picked))));
  }

  return (
    <Card className="p-4">
      <div ref={card}>
        <SectionTitle>{w("photo")}</SectionTitle>
        <p className="mb-3 text-[15px] leading-5 text-soft">{w("photoWhy")}</p>
        <div className="flex flex-wrap gap-2">
          <input ref={file} type="file" accept="image/*" className="sr-only" onChange={choose} aria-label={w("choose")} tabIndex={-1} />
          <input ref={camera} type="file" accept="image/*" capture="environment" className="sr-only" onChange={choose} aria-label={w("take")} tabIndex={-1} />
          {canTake ? <Button onClick={() => camera.current?.click()} disabled={busy}><Camera size={16} aria-hidden />{w("take")}</Button> : null}
          <Button variant={canTake ? "ghost" : "primary"} onClick={() => file.current?.click()} disabled={busy}><ImageIcon size={16} aria-hidden />{canTake ? w("gallery") : w("choose")}</Button>
          {member.photo_id ? <Button variant="ghost" disabled={busy} onClick={() => window.confirm(w("removeSure")) && run(() => api<Member>(`/members/${member.id}/photo`, { method: "DELETE" }))}>{w("removePhoto")}</Button> : null}
        </div>
      </div>
    </Card>
  );
}

function Login({ member: m, onSaved, onError, w }: { member: Member; onSaved: (member: Member, text: string) => void; onError: (text: string) => void; w: Words }) {
  const [email, setEmail] = useState(m.email ?? "");
  const [password, setPassword] = useState("");
  const run = (action: () => Promise<Member>, text: string) => action().then((next) => { setPassword(""); onSaved(next, text); }).catch((e) => onError(errorText(e)));
  const path = `/members/${m.id}/login`;
  return (
    <Card className="p-4">
      <SectionTitle side={m.has_login && !m.staff_login ? <Badge tone={m.login_active ? "good" : "warn"}>{m.login_active ? w("yes") : w("no")}</Badge> : null}>{w("login")}</SectionTitle>
      <p className="mb-3 text-[15px] leading-5 text-soft">{m.staff_login ? w("staff") : !m.has_login ? w("loginOff") : m.login_active ? w("on") : w("offNow")}</p>
      {m.staff_login ? null : (
        <form className="space-y-3" onSubmit={(e) => { e.preventDefault(); if (m.has_login) run(() => patch<Member>(path, { password }), w("resetDone")); else run(() => post<Member>(path, { email, password }), w("created", { name: m.name })); }}>
          {m.has_login ? null : <Field label={w("loginEmail")}><Input type="email" required autoComplete="off" value={email} onChange={(e) => setEmail(e.target.value)} /></Field>}
          <Field label={m.has_login ? w("newPass") : w("first")}><PasswordInput required minLength={8} maxLength={128} autoComplete="new-password" value={password} onChange={(e) => setPassword(e.target.value)} /></Field>
          <div className="flex flex-wrap gap-2">
            <Button type="submit" variant={m.has_login ? "ghost" : "primary"}>{m.has_login ? w("reset") : w("create")}</Button>
            {m.has_login ? <Button type="button" variant="ghost" onClick={() => run(() => patch<Member>(path, { is_active: !m.login_active }), w("saved"))}>{m.login_active ? w("switchOff") : w("switchOn")}</Button> : null}
          </div>
        </form>
      )}
    </Card>
  );
}

function QrCard({ member: m, onError, w }: { member: Member; onError: (text: string) => void; w: Words }) {
  const gym = useSession().user?.gym?.name;
  const [url, setUrl] = useState("");
  useEffect(() => () => { if (url) URL.revokeObjectURL(url); }, [url]);
  const show = () => apiBlobUrl(`/members/${m.id}/qr.svg`).then(setUrl).catch((e) => onError(errorText(e)));
  async function fresh() {
    if (!window.confirm(w("freshSure"))) return;
    try {
      await post(`/members/${m.id}/qr/rotate`, {});
      await show();
    } catch (e) {
      onError(errorText(e));
    }
  }
  return (
    <Card className="p-4">
      <SectionTitle>{w("qr")}</SectionTitle>
      <p className="mb-3 text-[15px] leading-5 text-soft">{w("qrText")}</p>
      {url ? (
        <div className="print-card mb-3 text-center">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={url} alt={`${w("qr")}: ${m.name}`} className="mx-auto aspect-square w-full max-w-60 rounded-2xl bg-white p-3" />
          <div className="hidden pt-3 text-2xl font-extrabold print:block">{m.name}</div>
          <div className="hidden print:block">{gym}</div>
        </div>
      ) : null}
      <div className="flex flex-wrap gap-2">
        {url ? <Button variant="ghost" onClick={() => window.print()}><Printer size={16} aria-hidden />{w("print")}</Button> : <Button variant="ghost" onClick={show}>{w("show")}</Button>}
        <Button variant="ghost" onClick={fresh}><RefreshCw size={16} aria-hidden />{w("fresh")}</Button>
      </div>
    </Card>
  );
}

function DataCard({ member: m, owner, onSaved, onError, w }: { member: Member; owner: boolean; onSaved: (member: Member, text: string) => void; onError: (text: string) => void; w: Words }) {
  const [erasing, setErasing] = useState(false);
  const [typed, setTyped] = useState("");
  const same = typed.trim().toLowerCase() === m.name.trim().toLowerCase();
  const run = (action: () => Promise<Member>, text: string) => action().then((next) => { setErasing(false); onSaved(next, text); }).catch((e) => onError(errorText(e)));
  const archive = async () => { await del(`/members/${m.id}`); return { ...m, status: "archived" as const }; };
  return (
    <Card className="p-4">
      <SectionTitle className="mb-2">{w("data")}</SectionTitle>
      <div className="flex flex-wrap gap-2">
        <Button variant="ghost" onClick={() => run(() => patch<Member>(`/members/${m.id}`, { status: m.status === "active" ? "inactive" : "active" }), w("saved"))}>{m.status === "active" ? w("markOff") : w("markOn")}</Button>
        {m.status !== "archived" ? <Button variant="ghost" onClick={() => window.confirm(w("archiveSure", { name: m.name })) && run(archive, w("saved"))}>{w("archive")}</Button> : null}
        {owner ? <Button variant="ghost" onClick={() => downloadFile(`/members/${m.id}/export`, `member-${m.id}.json`).catch((e) => onError(errorText(e)))}><Download size={16} aria-hidden />{w("copy")}</Button> : null}
        {owner && !erasing ? <Button variant="danger" onClick={() => setErasing(true)}>{w("erase")}</Button> : null}
      </div>
      {erasing ? (
        <form className="mt-3 rounded-2xl bg-canvas p-4" onSubmit={(e) => { e.preventDefault(); if (same) run(() => post<Member>(`/members/${m.id}/erase`, {}), w("eraseDone")); }}>
          <p className="mb-3 text-[15px] leading-5">{w("eraseText")}</p>
          <Input aria-label={w("erase")} autoComplete="off" placeholder={m.name} value={typed} onChange={(e) => setTyped(e.target.value)} />
          <div className="mt-3 flex flex-wrap gap-2"><Button type="submit" variant="danger" disabled={!same}>{w("eraseDo")}</Button><Button type="button" variant="ghost" onClick={() => setErasing(false)}>{w("cancel")}</Button></div>
        </form>
      ) : null}
    </Card>
  );
}
