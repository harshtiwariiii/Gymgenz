"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { API_BASE, publicPost } from "@/lib/api";
import { hasSavedLanguage, useI18n, useWords } from "@/lib/i18n";
import type { JoinForm } from "@/lib/types";
import { inr } from "@/lib/types";
import { LogoMark } from "@/components/logo";
import { PasswordInput } from "@/components/password-input";
import { Button, ErrorBox, Field, Input, cn, errorText } from "@/components/ui";

const words = {
  en: {
    join: "Join", sub: "Fill this in, then show yourself at the desk. It takes two minutes.", you: "About you", name: "Full name", mobile: "Mobile number", address: "Address (optional)",
    emergency: "Emergency contact number (optional)", goal: "What do you want?", gain: "Gain weight", lose: "Lose weight", maintain: "Stay fit",
    plan: "Pick a plan", later: "I'll decide at the desk", month: "1 month", months: "{n} months", login: "Your own app login (optional)",
    loginHint: "See your plan, attendance, strength and calories on your phone. It works once the desk accepts your form.", email: "Email", password: "Make a password (8 or more characters)",
    whatsapp: "Send me plan and payment reminders on WhatsApp", agree: "I allow the gym to keep these details for my membership. If I am under 18, my parent agrees too.", policy: "Privacy policy",
    send: "Send to the desk", sending: "Sending…", done1: "Form sent.", done2: "Now go to the desk.", doneText: "Tell them your name. They will check your form, take your photo and start your plan.", another: "Fill in another form",
    closed: "This form is closed", closedText: "Ask at the gym's desk for the new QR code.", needMobile: "Enter a 10-digit mobile number.", needBoth: "For the app login, fill in both the email and the password. Or leave both empty.", offline: "Can't reach the gym's form. Check your internet and try again.", retry: "Try again",
  },
  hi: {
    join: "जॉइन करें", sub: "यह फॉर्म भरें, फिर डेस्क पर मिलें। दो मिनट लगेंगे।", you: "आपके बारे में", name: "पूरा नाम", mobile: "मोबाइल नंबर", address: "पता (ज़रूरी नहीं)",
    emergency: "इमरजेंसी में किसे कॉल करें, नंबर (ज़रूरी नहीं)", goal: "आप क्या चाहते हैं?", gain: "वज़न बढ़ाना", lose: "वज़न घटाना", maintain: "फिट रहना",
    plan: "प्लान चुनें", later: "डेस्क पर तय करूँगा", month: "1 महीना", months: "{n} महीने", login: "ऐप में अपना लॉगिन (ज़रूरी नहीं)",
    loginHint: "फ़ोन पर अपना प्लान, हाज़िरी, ताकत और कैलोरी देखें। डेस्क के फॉर्म मंज़ूर करने के बाद चलेगा।", email: "ईमेल", password: "पासवर्ड बनाएँ (8 या ज़्यादा अक्षर)",
    whatsapp: "मुझे प्लान और पेमेंट के रिमाइंडर WhatsApp पर भेजें", agree: "मैं जिम को सदस्यता के लिए यह जानकारी रखने की इजाज़त देता/देती हूँ। अगर मेरी उम्र 18 से कम है, तो मेरे माता-पिता भी सहमत हैं।", policy: "प्राइवेसी पॉलिसी",
    send: "डेस्क को भेजें", sending: "भेज रहे हैं…", done1: "फॉर्म पहुँच गया।", done2: "अब डेस्क पर जाएँ।", doneText: "उन्हें अपना नाम बताएँ। वे फॉर्म देखकर आपकी फ़ोटो लेंगे और प्लान शुरू करेंगे।", another: "एक और फॉर्म भरें",
    closed: "यह फॉर्म बंद है", closedText: "जिम के डेस्क से नया QR कोड माँगें।", needMobile: "10 अंकों का मोबाइल नंबर डालें।", needBoth: "ऐप लॉगिन के लिए ईमेल और पासवर्ड दोनों भरें। या दोनों खाली छोड़ दें।", offline: "जिम का फॉर्म नहीं खुल रहा। इंटरनेट देखें और फिर कोशिश करें।", retry: "फिर कोशिश करें",
  },
};

const blank = { name: "", mobile_number: "", address: "", emergency_contact: "", email: "", password: "", website: "" };
const GOALS = ["gain", "lose", "maintain"] as const;

export function JoinPage({ code }: { code: string }) {
  const { lang, setLang, t } = useI18n();
  const w = useWords(words);
  const [form, setForm] = useState<JoinForm | null>(null);
  const [state, setState] = useState<"loading" | "open" | "closed" | "offline" | "sent">("loading");
  const [data, setData] = useState(blank);
  const [goal, setGoal] = useState<(typeof GOALS)[number] | "">("");
  const [plan, setPlan] = useState("");
  const [whatsapp, setWhatsapp] = useState(false);
  const [agree, setAgree] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [round, setRound] = useState(0);
  const set = (k: keyof typeof blank) => (e: React.ChangeEvent<HTMLInputElement>) => setData({ ...data, [k]: e.target.value });

  useEffect(() => {
    fetch(`${API_BASE}/public/join/${encodeURIComponent(code)}`)
      .then(async (r) => {
        if (!r.ok) return setState(r.status === 404 ? "closed" : "offline");
        const found = (await r.json()) as JoinForm;
        setForm(found);
        if (!hasSavedLanguage()) setLang(found.language);
        setState("open");
      })
      .catch(() => setState("offline"));
  }, [code, setLang, round]);

  async function send(event: React.FormEvent) {
    event.preventDefault();
    const digits = data.mobile_number.replace(/\D/g, "").replace(/^(91|0)(?=\d{10}$)/, "");
    if (digits.length !== 10) return setError(w("needMobile"));
    if (!!data.email.trim() !== !!data.password) return setError(w("needBoth"));
    setBusy(true);
    setError("");
    try {
      await publicPost(`/public/join/${encodeURIComponent(code)}`, {
        name: data.name, mobile_number: digits, address: data.address || null, emergency_contact: data.emergency_contact || null,
        email: data.email.trim() || null, password: data.password || null, website: data.website || null,
        weight_goal: goal || null, plan_id: plan || null, whatsapp_consent: whatsapp, accept_privacy: true,
      });
      setState("sent");
      window.scrollTo({ top: 0 });
    } catch (e) {
      setError(errorText(e) === "Failed to fetch" ? w("offline") : errorText(e));
    } finally {
      setBusy(false);
    }
  }

  function again() {
    setData(blank); setGoal(""); setPlan(""); setWhatsapp(false); setAgree(false); setState("open");
  }

  const pick = (on: boolean) => cn("flex min-h-14 w-full items-center justify-between gap-3 rounded-2xl px-4 pb-2.5 pt-3 text-left text-[17px] font-semibold leading-[22px] transition", on ? "bg-white text-canvas" : "bg-raised hover:bg-[#33333B]");

  return (
    <main className="mx-auto min-h-screen w-full max-w-lg px-4 pb-16 pt-4 min-[380px]:px-[22px]">
      <div className="flex items-center justify-between">
        <LogoMark size={36} />
        <Button variant="ghost" onClick={() => setLang(lang === "en" ? "hi" : "en")} aria-label={lang === "en" ? "हिंदी में देखें" : "Show in English"}>{t("language")}</Button>
      </div>

      {state === "loading" ? <div className="mt-8 h-40 animate-pulse rounded-[18px] bg-panel motion-reduce:animate-none" aria-label={t("loading")} /> : null}
      {state === "closed" ? <Message title={w("closed")} text={w("closedText")} /> : null}
      {state === "offline" ? <Message title={w("offline")}><Button className="mt-5" onClick={() => { setState("loading"); setRound(round + 1); }}>{w("retry")}</Button></Message> : null}
      {state === "sent" ? (
        <Message title={<>{w("done1")}<br /><span className="text-ember">{w("done2")}</span></>} text={w("doneText")}>
          <Button variant="ghost" className="mt-6" onClick={again}>{w("another")}</Button>
        </Message>
      ) : null}

      {state === "open" && form ? (
        <>
          <h1 className="mt-6 break-words text-[38px] font-extrabold leading-[1.03] tracking-[-1px]">
            {lang === "hi" ? <><span className="text-ember">{form.gym_name}</span><br />{w("join")}</> : <>{w("join")}<br /><span className="text-ember">{form.gym_name}</span></>}
          </h1>
          <p className="mt-2 text-base leading-[22px] text-soft">{w("sub")}</p>
          <form onSubmit={send} className="relative mt-6 space-y-6">
            <fieldset className="space-y-4">
              <legend className="sr-only">{w("you")}</legend>
              <Field label={w("name")}><Input required minLength={2} maxLength={140} autoComplete="name" value={data.name} onChange={set("name")} /></Field>
              <Field label={w("mobile")}><Input required type="tel" inputMode="tel" maxLength={20} autoComplete="tel-national" placeholder="98765 43210" value={data.mobile_number} onChange={set("mobile_number")} /></Field>
              <Field label={w("address")}><Input maxLength={300} autoComplete="street-address" value={data.address} onChange={set("address")} /></Field>
              <Field label={w("emergency")}><Input type="tel" inputMode="tel" maxLength={80} autoComplete="off" value={data.emergency_contact} onChange={set("emergency_contact")} /></Field>
            </fieldset>

            <fieldset>
              <legend className="mb-2 text-xl font-extrabold leading-[26px]">{w("goal")}</legend>
              <div className="grid grid-cols-3 gap-2">
                {GOALS.map((g) => <button key={g} type="button" aria-pressed={goal === g} onClick={() => setGoal(goal === g ? "" : g)} className={cn(pick(goal === g), "justify-center px-2 text-center text-[15px] leading-5")}>{w(g)}</button>)}
              </div>
            </fieldset>

            {form.plans.length ? (
              <fieldset>
                <legend className="mb-2 text-xl font-extrabold leading-[26px]">{w("plan")}</legend>
                <div className="space-y-2">
                  {form.plans.map((p) => (
                    <button key={p.id} type="button" aria-pressed={plan === p.id} onClick={() => setPlan(p.id)} className={pick(plan === p.id)}>
                      <span className="min-w-0 break-words">{p.name}<span className={cn("block text-[15px] font-medium leading-5", plan === p.id ? "text-[#44444C]" : "text-soft")}>{p.duration_months === 1 ? w("month") : w("months", { n: p.duration_months })}</span></span>
                      <span className="flex-none text-xl font-extrabold tabular-nums">{inr(p.price)}</span>
                    </button>
                  ))}
                  <button type="button" aria-pressed={plan === ""} onClick={() => setPlan("")} className={pick(plan === "")}>{w("later")}</button>
                </div>
              </fieldset>
            ) : null}

            <fieldset className="space-y-4">
              <legend className="mb-1 text-xl font-extrabold leading-[26px]">{w("login")}</legend>
              <p className="text-[15px] leading-5 text-soft">{w("loginHint")}</p>
              <Field label={w("email")}><Input type="email" inputMode="email" maxLength={180} autoComplete="email" value={data.email} onChange={set("email")} /></Field>
              <Field label={w("password")}><PasswordInput minLength={8} maxLength={128} autoComplete="new-password" value={data.password} onChange={set("password")} /></Field>
            </fieldset>

            {/* Honeypot: hidden from people, filled by bots. */}
            <div aria-hidden className="absolute -left-[10000px] h-px w-px overflow-hidden"><label>Website<input tabIndex={-1} autoComplete="off" value={data.website} onChange={set("website")} /></label></div>

            <div className="space-y-3">
              <Check checked={whatsapp} onChange={setWhatsapp}>{w("whatsapp")}</Check>
              <Check checked={agree} onChange={setAgree} required>{w("agree")} <Link href="/privacy" target="_blank" className="font-semibold text-white underline underline-offset-4">{w("policy")}</Link></Check>
            </div>
            <ErrorBox message={error} />
            <Button className="h-[60px] w-full text-xl font-extrabold" disabled={busy}>{busy ? w("sending") : w("send")}</Button>
          </form>
        </>
      ) : null}
    </main>
  );
}

function Check({ checked, onChange, required, children }: { checked: boolean; onChange: (on: boolean) => void; required?: boolean; children: React.ReactNode }) {
  return (
    <label className="flex items-start gap-3 text-[15px] leading-5 text-soft">
      <input type="checkbox" className="mt-px size-6 flex-none" required={required} checked={checked} onChange={(e) => onChange(e.target.checked)} />
      <span className="pt-0.5">{children}</span>
    </label>
  );
}

function Message({ title, text, children }: { title: React.ReactNode; text?: string; children?: React.ReactNode }) {
  return (
    <div className="mt-16" role="status">
      <h1 className="text-[38px] font-extrabold leading-[1.05] tracking-[-1px]">{title}</h1>
      {text ? <p className="mt-3 text-[17px] leading-6 text-soft">{text}</p> : null}
      {children}
    </div>
  );
}
