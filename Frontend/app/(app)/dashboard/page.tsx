"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowRight, Check, MessageCircle, Phone } from "lucide-react";
import { api } from "@/lib/api";
import { clock, daysBetween, longDay } from "@/lib/home";
import { useI18n, useWords } from "@/lib/i18n";
import { useSession } from "@/lib/session";
import type { DashboardSummary, Gym, TodayBoard, TodayPerson, TodayReason } from "@/lib/types";
import { inr, num } from "@/lib/types";
import { Avatar } from "@/components/avatar";
import { ClockCard } from "@/components/clock-card";
import { List, ListRow, Loading } from "@/components/list";
import { Card, ErrorBox, SectionTitle, buttonClass, cn, errorText } from "@/components/ui";

const words = {
  en: {
    talk1: "Talk to {name}", talkN: "Talk to {n} people", talkBottom: "today.", clear1: "All clear.", clear2: "Nobody to chase today.", hello1: "Good to see you.", hello2: "Here is your gym today.",
    ended: "Plan ended {when}", ending: "Plan ends {when}", due: "{amount} due", missing: "Hasn't come for {n} days",
    today: "today", tomorrow: "tomorrow", inDays: "in {n} days", yesterday: "yesterday", daysAgo: "{n} days ago",
    call: "Call", whatsapp: "WhatsApp", showAll: "Show all {n}", people: "Who to talk to",
    forms1: "1 new joining form", formsN: "{n} new joining forms", claims1: "1 UPI payment to check", claimsN: "{n} UPI payments to check", open: "Open",
    inGym: "Checked in today", active: "Active members", month: "Collected this month", dues: "Still due", soon: "Plans ending in 7 days", quiet: "Not seen in 14 days",
    duty: "On duty now", nobody: "No staff clocked in right now.", since: "since {time}", board: "Staff attendance",
    setup: "Get your gym ready", welcome: "Welcome to GymFlow!", s1: "Check your plans and prices", s1t: "Change the names and prices to match your gym.", s2: "Add your members", s2t: "One by one, or all together from Excel.",
    s3: "Add your UPI id", s3t: "So members can pay you from their phone.", s4: "Put up the joining QR", s4t: "New people fill in the form on their own phone.", done: "Done",
  },
  hi: {
    talk1: "{name} से बात करें", talkN: "{n} लोगों से बात करें", talkBottom: "आज।", clear1: "सब ठीक है।", clear2: "आज किसी के पीछे नहीं पड़ना।", hello1: "नमस्ते।", hello2: "आज आपका जिम ऐसा है।",
    ended: "प्लान {when} खत्म हुआ", ending: "प्लान {when} खत्म होगा", due: "{amount} बाकी", missing: "{n} दिन से नहीं आए",
    today: "आज", tomorrow: "कल", inDays: "{n} दिन में", yesterday: "कल", daysAgo: "{n} दिन पहले",
    call: "कॉल", whatsapp: "WhatsApp", showAll: "सभी {n} देखें", people: "किससे बात करनी है",
    forms1: "1 नया जॉइनिंग फॉर्म", formsN: "{n} नए जॉइनिंग फॉर्म", claims1: "1 UPI पेमेंट जाँचना है", claimsN: "{n} UPI पेमेंट जाँचने हैं", open: "खोलें",
    inGym: "आज के चेक-इन", active: "एक्टिव सदस्य", month: "इस महीने की कमाई", dues: "कुल बाकी", soon: "7 दिन में खत्म होते प्लान", quiet: "14 दिन से नहीं दिखे",
    duty: "अभी ड्यूटी पर", nobody: "अभी किसी स्टाफ़ की हाज़िरी नहीं लगी है।", since: "{time} से", board: "स्टाफ की हाज़िरी",
    setup: "अपना जिम तैयार करें", welcome: "GymFlow में स्वागत है!", s1: "प्लान और दाम देखें", s1t: "नाम और दाम अपने जिम के हिसाब से बदलें।", s2: "सदस्य जोड़ें", s2t: "एक-एक करके, या Excel से सब एक साथ।",
    s3: "अपनी UPI ID डालें", s3t: "ताकि सदस्य फ़ोन से पैसे दे सकें।", s4: "जॉइनिंग QR लगाएँ", s4t: "नए लोग अपने फ़ोन पर खुद फॉर्म भरेंगे।", done: "हो गया",
  },
};

const FIRST = 5;

export default function DashboardPage() {
  const { lang } = useI18n();
  const w = useWords(words);
  const { user } = useSession();
  const role = user?.role.name;
  const desk = role === "gym_owner" || role === "receptionist" || role === "super_admin";
  const owner = role === "gym_owner";
  const zone = user?.gym?.timezone;
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [board, setBoard] = useState<TodayBoard | null>(null);
  const [gym, setGym] = useState<Gym | null>(null);
  const [error, setError] = useState("");
  const [all, setAll] = useState(false);
  const [welcome, setWelcome] = useState(false);

  useEffect(() => {
    if (!role) return;
    const fail = (e: unknown) => setError(errorText(e));
    setWelcome(new URLSearchParams(window.location.search).get("welcome") === "1");
    api<DashboardSummary>("/dashboard/summary").then(setSummary).catch(fail);
    if (desk) api<TodayBoard>("/dashboard/today").then(setBoard).catch(fail);
    if (owner) api<Gym>("/gyms/me").then(setGym).catch(() => undefined);
  }, [role, desk, owner]);

  const n = board?.people_total ?? 0;
  const lines = !desk ? [w("hello1"), w("hello2")] : !board ? null : n === 0 ? [w("clear1"), w("clear2")]
    : [n === 1 ? w("talk1", { name: board.people[0].name.split(" ")[0] }) : w("talkN", { n }), w("talkBottom")];

  const when = (on: string) => {
    const days = board ? daysBetween(board.today, on) : 0;
    if (days === 0) return w("today");
    if (days === 1) return w("tomorrow");
    if (days === -1) return w("yesterday");
    return days > 0 ? w("inDays", { n: days }) : w("daysAgo", { n: -days });
  };
  const why = (r: TodayReason) => {
    if (r.kind === "due") return w("due", { amount: inr(r.amount) });
    if (r.kind === "missing") return w("missing", { n: board && r.on ? daysBetween(r.on, board.today) : 0 });
    return w(r.kind, { when: r.on ? when(r.on) : "" });
  };

  const waiting = board ? [
    ...(board.join_requests ? [{ href: "/joining", text: board.join_requests === 1 ? w("forms1") : w("formsN", { n: board.join_requests }) }] : []),
    ...(board.payment_claims ? [{ href: "/payments", text: board.payment_claims === 1 ? w("claims1") : w("claimsN", { n: board.payment_claims }) }] : []),
  ] : [];

  const steps = gym && summary ? [
    { done: false, title: w("s1"), text: w("s1t"), href: "/memberships" },
    { done: summary.total_members > 0, title: w("s2"), text: w("s2t"), href: "/members" },
    { done: !!gym.upi_id, title: w("s3"), text: w("s3t"), href: "/settings" },
    { done: gym.join_enabled, title: w("s4"), text: w("s4t"), href: "/joining" },
  ] : [];

  const facts: { label: string; value: string | null; href: string }[] = [
    { label: w("inGym"), value: summary ? String(summary.todays_attendance) : null, href: "/attendance" },
    { label: w("active"), value: summary ? String(summary.active_members) : null, href: "/members" },
    ...(desk ? [
      { label: w("month"), value: summary ? inr(Math.round(num(summary.revenue_this_month))) : null, href: owner ? "/reports" : "/payments" },
      { label: w("dues"), value: summary ? inr(Math.round(num(summary.dues_outstanding))) : null, href: "/payments" },
    ] : []),
    { label: w("soon"), value: summary ? String(summary.expiring_memberships) : null, href: "/memberships" },
    { label: w("quiet"), value: summary ? String(summary.inactive_members) : null, href: "/notifications" },
  ];

  return (
    <section>
      <p className="text-base leading-6 text-soft">{longDay(board?.today ?? new Date().toLocaleDateString("en-CA", { timeZone: zone }), lang)}</p>
      <h1 className="mb-5 mt-1 min-h-[70px] text-[34px] font-extrabold leading-[1.03] tracking-[-1px] sm:text-[42px] sm:min-h-[88px]">
        {lines ? <>{lines[0]}<br /><span className="text-ember">{lines[1]}</span></> : null}
      </h1>
      <ErrorBox message={error} />

      <div className="grid items-start gap-4 xl:grid-cols-[1fr_400px]">
        <div className="space-y-4">
          {role === "receptionist" || role === "trainer" ? <ClockCard /> : null}

          {steps.length && (welcome || summary?.total_members === 0) ? (
            <Card className="px-4 pb-2 pt-4">
              <SectionTitle>{welcome ? w("welcome") : w("setup")}</SectionTitle>
              <List className="mt-1">
                {steps.map((s, i) => (
                  <li key={s.title}>
                    <Link href={s.href} className="group flex min-h-16 items-center gap-3 py-3">
                      <span className={cn("flex size-9 flex-none items-center justify-center rounded-full pt-0.5 text-base font-bold", s.done ? "bg-good text-good-ink" : "bg-raised")}>{s.done ? <Check size={18} aria-label={w("done")} /> : i + 1}</span>
                      <span className="min-w-0 flex-1">
                        <span className={cn("block text-[17px] font-semibold leading-[22px]", s.done && "text-soft")}>{s.title}</span>
                        <span className="block text-[15px] leading-5 text-soft">{s.text}</span>
                      </span>
                      <ArrowRight size={18} className="flex-none text-muted transition group-hover:translate-x-0.5" aria-hidden />
                    </Link>
                  </li>
                ))}
              </List>
            </Card>
          ) : null}

          {waiting.map((x) => (
            <Link key={x.href} href={x.href} className="flex min-h-[60px] items-center gap-3 rounded-[18px] bg-panel px-4 transition hover:bg-raised">
              <span className="h-8 w-1 flex-none rounded-full bg-record" aria-hidden />
              <span className="flex-1 pt-[3px] text-[17px] font-semibold leading-[22px]">{x.text}</span>
              <ArrowRight size={18} className="flex-none text-muted" aria-hidden />
            </Link>
          ))}

          {desk && (board === null || board.people.length > 0) ? (
            <Card className="px-4 pb-2 pt-3">
              <h2 className="sr-only">{w("people")}</h2>
              {board === null ? <Loading rows={4} /> : (
                <List>
                  {board.people.slice(0, all ? undefined : FIRST).map((p) => <Person key={p.member_id} p={p} />)}
                </List>
              )}
              {board && !all && board.people.length > FIRST ? <button type="button" className={buttonClass("ghost", "mb-2 mt-1 w-full")} onClick={() => setAll(true)}>{w("showAll", { n: board.people.length })}</button> : null}
            </Card>
          ) : null}
        </div>

        <div className="space-y-4">
          <dl className="grid grid-cols-2 gap-2.5">
            {facts.map((f) => (
              <Link key={f.label} href={f.href} className="flex min-h-[104px] flex-col justify-between rounded-[18px] bg-panel p-4 transition hover:bg-raised">
                <dt className="text-[15px] leading-[19px] text-soft">{f.label}</dt>
                <dd className="mt-2 text-[28px] font-extrabold leading-8 tracking-[-0.5px] tabular-nums">{f.value ?? <span className="inline-block h-7 w-16 animate-pulse rounded-lg bg-raised motion-reduce:animate-none" />}</dd>
              </Link>
            ))}
          </dl>
          {owner && board ? (
            <Card className="px-4 pb-2 pt-4">
              <SectionTitle side={<Link href="/staff" className="text-[15px] font-semibold underline underline-offset-4">{w("board")}</Link>}>{w("duty")}</SectionTitle>
              {board.on_duty.length === 0 ? <p className="pb-2 pt-1 text-[15px] leading-5 text-soft">{w("nobody")}</p> : (
                <List className="mt-1">
                  {board.on_duty.map((s) => <ListRow key={s.user_id} lead={<Avatar name={s.name} size={40} />} title={s.name} sub={w("since", { time: clock(s.since, lang, zone) })} />)}
                </List>
              )}
            </Card>
          ) : null}
        </div>
      </div>
    </section>
  );

  function Person({ p }: { p: TodayPerson }) {
    return (
      <ListRow
        lead={<Avatar name={p.name} photoId={p.photo_id} memberId={p.member_id} size={44} />}
        title={<Link href={`/members/${p.member_id}`} className="hover:underline">{p.name}</Link>}
        sub={p.reasons.map(why).join(" · ")}
        actions={
          <>
            <a href={`tel:${p.mobile_number.replace(/[^\d+]/g, "")}`} className={buttonClass("ghost", "max-sm:flex-1")}><Phone size={16} aria-hidden />{w("call")}</a>
            {p.whatsapp_link ? <a href={p.whatsapp_link} target="_blank" rel="noreferrer" className={buttonClass("ghost", "max-sm:flex-1")}><MessageCircle size={16} aria-hidden />{w("whatsapp")}</a> : null}
          </>
        }
      />
    );
  }
}
