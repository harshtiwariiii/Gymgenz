"use client";

import { useCallback, useEffect, useState } from "react";
import { ChevronLeft, ChevronRight, Pencil, Plus, Trash2 } from "lucide-react";
import { api, del, patch, post } from "@/lib/api";
import { calendarDay, clock, shortDay } from "@/lib/home";
import { useI18n, useWords } from "@/lib/i18n";
import { useSession } from "@/lib/session";
import type { MyShifts, StaffBoard, StaffMonth, StaffShift } from "@/lib/types";
import { Avatar } from "@/components/avatar";
import { ClockCard, useHours } from "@/components/clock-card";
import { List, ListRow, Loading } from "@/components/list";
import { Badge, Button, Card, ErrorBox, Field, Input, Notice, PageHeader, SectionTitle, errorText } from "@/components/ui";

const words = {
  en: {
    title: "Staff attendance", ownerSub: "Who came, and how many hours each person worked.", mySub: "Your days and hours this month.",
    prev: "Earlier month", next: "Later month", now: "On duty since {time}", days: "{n} days", day: "1 day", missed: "{n} without clock-out", left: "No longer here",
    noStaff: "No staff logins yet. Add receptionists and trainers in Gym settings.", noShifts: "No attendance this month.", open: "See each day", close: "Close",
    toNow: "{from} to now", range: "{from} to {to}", noOut: "came {from}, no clock-out", byOwner: "entered by the owner", add: "Add a shift", edit: "Change", remove: "Delete",
    date: "Day", from: "Came", to: "Left", save: "Save", cancel: "Cancel", saved: "Saved. The change is in the activity log.", removed: "Deleted. The change is in the activity log.", sure: "Delete this shift?",
    midnight: "Left after midnight? Enter that time; the shift stays on this day.", how: "Each receptionist and trainer clocks in from their own login. If someone forgets to clock out, the day counts but the hours stay empty until you fill them in.",
  },
  hi: {
    title: "स्टाफ की हाज़िरी", ownerSub: "कौन आया, और किसने कितने घंटे काम किया।", mySub: "इस महीने के आपके दिन और घंटे।",
    prev: "पिछला महीना", next: "अगला महीना", now: "{time} से ड्यूटी पर", days: "{n} दिन", day: "1 दिन", missed: "{n} बार छुट्टी नहीं लगाई", left: "अब यहाँ नहीं हैं",
    noStaff: "अभी कोई स्टाफ लॉगिन नहीं है। जिम सेटिंग्स में रिसेप्शनिस्ट और ट्रेनर जोड़ें।", noShifts: "इस महीने कोई हाज़िरी नहीं।", open: "हर दिन देखें", close: "बंद करें",
    toNow: "{from} से अब तक", range: "{from} से {to}", noOut: "{from} पर आए, छुट्टी नहीं लगाई", byOwner: "मालिक ने भरी", add: "हाज़िरी जोड़ें", edit: "बदलें", remove: "हटाएँ",
    date: "दिन", from: "आने का समय", to: "जाने का समय", save: "सेव करें", cancel: "रद्द करें", saved: "सेव हो गया। बदलाव एक्टिविटी लॉग में दर्ज है।", removed: "हटा दिया। बदलाव एक्टिविटी लॉग में दर्ज है।", sure: "यह हाज़िरी हटाएँ?",
    midnight: "आधी रात के बाद गए? वही समय भरें, हाज़िरी इसी दिन की रहेगी।", how: "हर रिसेप्शनिस्ट और ट्रेनर अपने लॉगिन से हाज़िरी लगाते हैं। कोई छुट्टी लगाना भूल जाए तो दिन गिना जाता है, पर घंटे खाली रहते हैं जब तक आप न भरें।",
  },
};
type Words = ReturnType<typeof useWords<keyof typeof words.en>>;

const shiftMonth = (month: string, by: number) => {
  const [y, m] = month.split("-").map(Number);
  const d = new Date(y, m - 1 + by, 1);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`;
};

function MonthPicker({ month, last, onChange, w }: { month: string; last: string; onChange: (month: string) => void; w: Words }) {
  const { lang } = useI18n();
  const name = calendarDay(`${month}-01`).toLocaleDateString(lang === "hi" ? "hi-IN" : "en-IN", { month: "long", year: "numeric" });
  return (
    <div className="mb-3 flex items-center gap-2">
      <Button variant="ghost" className="size-11 p-0" aria-label={w("prev")} onClick={() => onChange(shiftMonth(month, -1))}><ChevronLeft size={20} className="!mt-0" /></Button>
      <div className="min-w-40 pt-[3px] text-center text-lg font-bold" aria-live="polite">{name}</div>
      <Button variant="ghost" className="size-11 p-0" aria-label={w("next")} disabled={month >= last} onClick={() => onChange(shiftMonth(month, 1))}><ChevronRight size={20} className="!mt-0" /></Button>
    </div>
  );
}

export default function StaffPage() {
  const { user } = useSession();
  return user?.role.name === "gym_owner" ? <OwnerView /> : <MyView />;
}

function MyView() {
  const w = useWords(words);
  const [mine, setMine] = useState<MyShifts | null>(null);
  const [month, setMonth] = useState("");
  const [error, setError] = useState("");
  const load = useCallback(() => { api<MyShifts>(`/staff-attendance/me${month ? `?month=${month}` : ""}`).then(setMine).catch((e) => setError(errorText(e))); }, [month]);
  useEffect(() => { load(); }, [load]);
  return (
    <section>
      <PageHeader title={w("title")} sub={w("mySub")} />
      <ErrorBox message={error} />
      <div className="max-w-2xl space-y-4">
        <ClockCard onChange={load} />
        <Card className="p-4">
          {mine ? (
            <>
              <MonthPicker month={mine.month} last={mine.today.slice(0, 7)} onChange={setMonth} w={w} />
              <Totals of={mine} w={w} />
              <Shifts rows={mine.shifts} w={w} />
            </>
          ) : <Loading />}
        </Card>
      </div>
    </section>
  );
}

function Totals({ of, w }: { of: { days: number; minutes: number; missed_outs: number }; w: Words }) {
  const hours = useHours();
  return (
    <p className="flex flex-wrap items-center gap-x-3 gap-y-1 text-[17px] leading-6">
      <strong className="font-bold">{of.days === 1 ? w("day") : w("days", { n: of.days })}</strong>
      <span className="tabular-nums">{hours(of.minutes)}</span>
      {of.missed_outs ? <Badge tone="warn">{w("missed", { n: of.missed_outs })}</Badge> : null}
    </p>
  );
}

function Shifts({ rows, w, onEdit }: { rows: StaffShift[]; w: Words; onEdit?: (shift: StaffShift) => void }) {
  const { lang } = useI18n();
  const hours = useHours();
  const zone = useSession().user?.gym?.timezone;
  if (rows.length === 0) return <p className="pt-3 text-[15px] text-soft">{w("noShifts")}</p>;
  return (
    <List className="mt-2">
      {rows.map((s) => {
        const from = clock(s.started_at, lang, zone);
        return (
          <ListRow
            key={s.id}
            title={shortDay(s.day, lang)}
            sub={[s.missed_out ? w("noOut", { from }) : s.ended_at ? w("range", { from, to: clock(s.ended_at, lang, zone) }) : w("toNow", { from }), s.source === "owner" ? w("byOwner") : ""].filter(Boolean).join(" · ")}
            side={
              <span className="flex items-center gap-2">
                {s.minutes != null ? <span className="tabular-nums">{hours(s.minutes)}</span> : null}
                {onEdit ? <Button variant="ghost" className="size-11 p-0" aria-label={`${w("edit")}: ${shortDay(s.day, lang)}, ${from}`} onClick={() => onEdit(s)}><Pencil size={16} className="!mt-0" /></Button> : null}
              </span>
            }
          />
        );
      })}
    </List>
  );
}

function OwnerView() {
  const w = useWords(words);
  const [board, setBoard] = useState<StaffBoard | null>(null);
  const [month, setMonth] = useState("");
  const [opened, setOpened] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const load = useCallback(() => { api<StaffBoard>(`/staff-attendance${month ? `?month=${month}` : ""}`).then(setBoard).catch((e) => setError(errorText(e))); }, [month]);
  useEffect(() => { load(); }, [load]);
  return (
    <section>
      <PageHeader title={w("title")} sub={w("ownerSub")} />
      <ErrorBox message={error} />
      <Notice message={notice} />
      {board ? (
        <>
          <MonthPicker month={board.month} last={board.today.slice(0, 7)} onChange={(m) => { setMonth(m); setNotice(""); }} w={w} />
          <div className="grid items-start gap-4 lg:grid-cols-2">
            {board.staff.length === 0 ? <Card className="p-4 text-[15px] text-soft">{w("noStaff")}</Card> : null}
            {board.staff.map((s) => (
              <Person key={s.user_id} person={s} month={board.month} today={board.today} open={opened === s.user_id} onToggle={() => setOpened(opened === s.user_id ? "" : s.user_id)} w={w}
                onSaved={(message) => { setNotice(message); load(); }} />
            ))}
          </div>
          <p className="mt-4 max-w-2xl text-[15px] leading-5 text-muted">{w("how")}</p>
        </>
      ) : <Card className="p-4"><Loading /></Card>}
    </section>
  );
}

function Person({ person: s, month, today, open, onToggle, onSaved, w }: { person: StaffMonth; month: string; today: string; open: boolean; onToggle: () => void; onSaved: (message: string) => void; w: Words }) {
  const { lang, t } = useI18n();
  const zone = useSession().user?.gym?.timezone;
  const [rows, setRows] = useState<StaffShift[] | null>(null);
  const [editing, setEditing] = useState<StaffShift | "new" | null>(null);
  const [error, setError] = useState("");
  const load = useCallback(() => { api<StaffShift[]>(`/staff-attendance/staff/${s.user_id}?month=${month}`).then(setRows).catch((e) => setError(errorText(e))); }, [s.user_id, month]);
  useEffect(() => { if (open) load(); }, [open, load]);
  const saved = (message: string) => { setEditing(null); load(); onSaved(message); };

  return (
    <Card className="p-4">
      <div className="flex items-center gap-3">
        <Avatar name={s.name} size={44} />
        <div className="min-w-0 flex-1">
          <SectionTitle>{s.name}</SectionTitle>
          <p className="text-[15px] leading-5 text-soft">{s.open_shift ? w("now", { time: clock(s.open_shift.started_at, lang, zone) }) : s.is_active ? t(`role.${s.role}`) : w("left")}</p>
        </div>
        {s.open_shift ? <span className="size-3 flex-none rounded-full bg-good" aria-hidden /> : null}
      </div>
      <div className="mt-3"><Totals of={s} w={w} /></div>
      <ErrorBox message={error} />
      {open ? (
        <>
          {editing ? <ShiftForm key={editing === "new" ? "new" : editing.id} shift={editing === "new" ? null : editing} userId={s.user_id} day={today} onCancel={() => setEditing(null)} onSaved={saved} w={w} /> : null}
          {rows ? <Shifts rows={rows} w={w} onEdit={setEditing} /> : <Loading />}
        </>
      ) : null}
      <div className="mt-3 flex flex-wrap gap-2">
        <Button variant="ghost" aria-expanded={open} onClick={onToggle}>{open ? w("close") : w("open")}</Button>
        {open && s.is_active ? <Button variant="ghost" onClick={() => setEditing("new")}><Plus size={16} aria-hidden />{w("add")}</Button> : null}
      </div>
    </Card>
  );
}

function ShiftForm({ shift, userId, day, onCancel, onSaved, w }: { shift: StaffShift | null; userId: string; day: string; onCancel: () => void; onSaved: (message: string) => void; w: Words }) {
  const zone = useSession().user?.gym?.timezone;
  const hhmm = (at: string) => new Date(at).toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit", timeZone: zone });
  const [form, setForm] = useState({ day: shift?.day ?? day, start: shift ? hhmm(shift.started_at) : "", end: shift?.ended_at && !shift.missed_out ? hhmm(shift.ended_at) : "" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function run(action: () => Promise<unknown>, message: string) {
    setBusy(true);
    setError("");
    try {
      await action();
      onSaved(message);
    } catch (e) {
      setError(errorText(e));
      setBusy(false);
    }
  }

  return (
    <form
      className="mt-4 rounded-2xl bg-canvas p-4"
      onSubmit={(e) => { e.preventDefault(); run(() => (shift ? patch(`/staff-attendance/shifts/${shift.id}`, form) : post("/staff-attendance/shifts", { ...form, user_id: userId })), w("saved")); }}
    >
      <ErrorBox message={error} />
      <div className="grid gap-3 sm:grid-cols-3">
        <Field label={w("date")}><Input type="date" required max={day} value={form.day} onChange={(e) => setForm({ ...form, day: e.target.value })} /></Field>
        <Field label={w("from")}><Input type="time" required value={form.start} onChange={(e) => setForm({ ...form, start: e.target.value })} /></Field>
        <Field label={w("to")}><Input type="time" required value={form.end} onChange={(e) => setForm({ ...form, end: e.target.value })} /></Field>
      </div>
      <p className="mt-2 text-sm leading-[18px] text-muted">{w("midnight")}</p>
      <div className="mt-3 flex flex-wrap gap-2">
        <Button type="submit" disabled={busy}>{w("save")}</Button>
        <Button type="button" variant="ghost" onClick={onCancel}>{w("cancel")}</Button>
        {shift ? <Button type="button" variant="danger" className="ml-auto" disabled={busy} onClick={() => window.confirm(w("sure")) && run(() => del(`/staff-attendance/shifts/${shift.id}`), w("removed"))}><Trash2 size={16} aria-hidden />{w("remove")}</Button> : null}
      </div>
    </form>
  );
}
