"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { Camera, LogOut } from "lucide-react";
import { api, post } from "@/lib/api";
import { clock, dayOf, shortDay } from "@/lib/home";
import { useI18n, useWords } from "@/lib/i18n";
import { useSession } from "@/lib/session";
import type { Attendance, CheckInResult } from "@/lib/types";
import { Avatar } from "@/components/avatar";
import { List, ListRow, Loading } from "@/components/list";
import { MemberSearch } from "@/components/member-search";
import { QrScanner } from "@/components/qr-scanner";
import { Badge, Button, Card, Chips, ErrorBox, Input, PageHeader, SectionTitle, errorText } from "@/components/ui";

const words = {
  en: {
    title: "Check-in", sub: "Scan a QR code, or type a name.", camera: "Scan with the camera", scanner: "USB scanner: click here, then scan", byName: "Forgot their phone? Find them by name",
    active: "Plan active", expired: "Plan ended", none: "No plan", frozen: "Plan on hold", not_started: "Plan not started yet",
    until: "till {date}", ended: "ended on {date}", noPhoto: "No photo yet. Add one on their profile, with their OK, to match faces here.",
    ask: "Talk about renewal before the workout.", hold: "Their plan is on hold. Unfreeze it in Memberships if they are back.", early: "Their plan hasn't started yet.",
    profile: "Open profile", inside: "Inside now", all: "All visits", nobody: "Nobody is checked in right now.", noVisits: "No visits yet.", out: "Check out",
    min: "{n} min", noOut: "no check-out", since: "since {time}", photo: "Photo of {name}",
  },
  hi: {
    title: "चेक-इन", sub: "QR कोड स्कैन करें या नाम टाइप करें।", camera: "कैमरे से स्कैन करें", scanner: "USB स्कैनर: यहाँ क्लिक करके स्कैन करें", byName: "फ़ोन भूल गए? नाम से खोजें",
    active: "प्लान चालू है", expired: "प्लान खत्म हो गया", none: "कोई प्लान नहीं", frozen: "प्लान रुका हुआ है", not_started: "प्लान अभी शुरू नहीं हुआ",
    until: "{date} तक", ended: "{date} को खत्म हुआ", noPhoto: "अभी फ़ोटो नहीं है। उनसे पूछकर प्रोफ़ाइल में फ़ोटो जोड़ें, ताकि यहाँ चेहरा मिलाया जा सके।",
    ask: "वर्कआउट से पहले रिन्यूअल की बात करें।", hold: "प्लान रुका हुआ है। वापस आ गए हों तो सदस्यता पेज से चालू करें।", early: "इनका प्लान अभी शुरू नहीं हुआ।",
    profile: "प्रोफ़ाइल खोलें", inside: "अभी अंदर", all: "सभी विज़िट", nobody: "अभी कोई चेक-इन नहीं है।", noVisits: "अभी कोई विज़िट नहीं।", out: "चेक-आउट",
    min: "{n} मिनट", noOut: "चेक-आउट नहीं हुआ", since: "{time} से", photo: "{name} की फ़ोटो",
  },
};

/** The API hands out at most 200 rows at a time. */
async function everyoneInside() {
  const rows: Attendance[] = [];
  for (;;) {
    const page = await api<Attendance[]>(`/attendance?inside=true&limit=200&offset=${rows.length}`);
    rows.push(...page);
    if (page.length < 200) return rows;
  }
}

export default function AttendancePage() {
  const { lang } = useI18n();
  const w = useWords(words);
  const { user } = useSession();
  const zone = user?.gym?.timezone;
  const [token, setToken] = useState("");
  const [camera, setCamera] = useState(false);
  const [result, setResult] = useState<CheckInResult | null>(null);
  const [rows, setRows] = useState<Attendance[] | null>(null);
  const [inside, setInside] = useState<Attendance[]>([]);
  const [show, setShow] = useState<"inside" | "all">("inside");
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      // Asked for on its own: on a busy day someone still inside is not among the last 100 visits.
      const [now, all] = await Promise.all([everyoneInside(), api<Attendance[]>("/attendance?limit=100")]);
      setInside(now);
      setRows(all);
    } catch (e) {
      setError(errorText(e));
    }
  }, []);
  useEffect(() => { load(); }, [load]);

  const checkIn = useCallback(async (who: { qr_token: string } | { member_id: string }) => {
    try {
      setResult(await post<CheckInResult>("/attendance/check-in", who));
      setError("");
      load();
    } catch (e) {
      setResult(null);
      setError(errorText(e));
    }
  }, [load]);
  const onCode = useCallback((code: string) => { checkIn({ qr_token: code }); }, [checkIn]);

  async function checkOut(id: string) {
    try {
      await post("/attendance/check-out", { attendance_id: id });
      load();
    } catch (e) {
      setError(errorText(e));
    }
  }

  const shown = show === "inside" ? inside : rows ?? [];

  return (
    <section>
      <PageHeader title={w("title")} sub={w("sub")} />
      <div className="grid items-start gap-4 lg:grid-cols-[400px_1fr]">
        <div className="space-y-4">
          <ErrorBox message={error} />
          {result ? <Result result={result} /> : null}
          <Card className="space-y-4 p-4">
            {camera ? <QrScanner onCode={onCode} onClose={() => setCamera(false)} /> : (
              <Button className="h-14 w-full text-lg" onClick={() => setCamera(true)}><Camera size={20} aria-hidden />{w("camera")}</Button>
            )}
            {/* A USB or Bluetooth scanner types the code and presses Enter, so this box works as a kiosk. */}
            <form onSubmit={(e) => { e.preventDefault(); if (token.trim()) checkIn({ qr_token: token.trim() }); setToken(""); }}>
              <Input autoFocus autoComplete="off" value={token} onChange={(e) => setToken(e.target.value)} aria-label={w("scanner")} placeholder={w("scanner")} />
            </form>
            <div>
              <p className="mb-2 text-[15px] font-medium leading-5 text-soft">{w("byName")}</p>
              <MemberSearch onPick={(m) => checkIn({ member_id: m.id })} />
            </div>
          </Card>
        </div>

        <Card className="px-4 pb-2 pt-4">
          <Chips label={w("title")} value={show} onChange={setShow} options={[{ value: "inside", label: `${w("inside")} (${inside.length})` }, { value: "all", label: w("all") }]} />
          {rows === null ? <Loading /> : shown.length === 0 ? <p className="py-4 text-[15px] text-soft">{show === "inside" ? w("nobody") : w("noVisits")}</p> : (
            <List className="mt-1">
              {shown.map((r) => (
                <ListRow
                  key={r.id}
                  lead={<Avatar name={r.member_name ?? "?"} photoId={r.member_photo_id} memberId={r.member_id} size={44} />}
                  title={<Link href={`/members/${r.member_id}`} className="hover:underline">{r.member_name ?? r.member_id.slice(0, 8)}</Link>}
                  sub={r.check_out_time
                    ? [dayOf(r.check_in_time, lang, zone), clock(r.check_in_time, lang, zone), r.auto_closed ? w("noOut") : w("min", { n: r.duration_minutes ?? 0 })].join(", ")
                    : w("since", { time: clock(r.check_in_time, lang, zone) })}
                  side={r.check_out_time ? null : <Button variant="ghost" onClick={() => checkOut(r.id)}><LogOut size={16} aria-hidden />{w("out")}</Button>}
                />
              ))}
            </List>
          )}
        </Card>
      </div>
    </section>
  );

  function Result({ result: r }: { result: CheckInResult }) {
    const ok = r.membership_status === "active";
    const problem = r.membership_status === "frozen" ? w("hold") : r.membership_status === "not_started" ? w("early") : ok ? "" : w("ask");
    return (
      <Card className={ok ? "p-4 ring-2 ring-good" : "p-4 ring-2 ring-record"} role="status">
        <SectionTitle>{clock(r.check_in_time, lang, zone)}</SectionTitle>
        <div className="mt-2 flex items-center gap-4">
          {/* A face to match against the person at the desk: a QR screenshot can be shared, a face can't. */}
          <Avatar name={r.member_name} photoId={r.member_photo_id} memberId={r.member_id} size={96} alt={r.member_photo_id ? w("photo", { name: r.member_name }) : ""} />
          <div className="min-w-0">
            <div className="break-words text-2xl font-extrabold leading-7">{r.member_name}</div>
            <div className="mt-2 flex flex-wrap items-center gap-2 text-[15px]">
              <Badge tone={ok ? "good" : "warn"}>{w(r.membership_status)}</Badge>
              {r.expiry_date ? <span className="text-soft">{w(r.membership_status === "expired" ? "ended" : "until", { date: shortDay(r.expiry_date, lang) })}</span> : null}
            </div>
          </div>
        </div>
        {problem ? <p className="mt-3 text-[15px] font-semibold leading-5">{problem}</p> : null}
        {r.member_photo_id ? null : <p className="mt-2 text-sm leading-[18px] text-muted">{w("noPhoto")}</p>}
        <Link href={`/members/${r.member_id}`} className="mt-3 inline-block text-[15px] font-semibold underline underline-offset-4">{w("profile")}</Link>
      </Card>
    );
  }
}
