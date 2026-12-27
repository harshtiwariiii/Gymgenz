"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { Camera, Download, Dumbbell, Flame, Globe, ImageIcon, KeyRound, Laptop, Loader2, LogOut, MonitorSmartphone, Ruler, ShieldCheck, Smartphone, Trash2, UserRound } from "lucide-react";
import { allMembers, api, del, downloadFile, patch, post, put } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { photoBody, shrink, useCanTakePhoto } from "@/lib/photo";
import { isStaff, useSession } from "@/lib/session";
import type { Account, AccountMember, DeviceSession, Member } from "@/lib/types";
import { Avatar } from "@/components/avatar";
import { Badge, Button, Card, ErrorBox, Field, Input, Notice, PageHeader, Select, cn, errorText } from "@/components/ui";
import { useTr } from "@/lib/hindi";


/** "Active now", "Last active 5 min ago", "Last active 3 days ago". */
function lastActive(iso: string, tr: ReturnType<typeof useTr>) {
  const minutes = Math.max(0, Math.round((Date.now() - new Date(iso).getTime()) / 60000));
  if (minutes < 2) return tr("Active now");
  if (minutes < 60) return tr("Last active {n} min ago", { n: minutes });
  const hours = Math.round(minutes / 60);
  if (hours < 24) return tr("Last active {n} h ago", { n: hours });
  const days = Math.round(hours / 24);
  return days === 1 ? tr("Last active 1 day ago") : tr("Last active {n} days ago", { n: days });
}

function Section({ icon: Icon, title, children, className, action }: { icon: typeof Globe; title: string; children: React.ReactNode; className?: string; action?: React.ReactNode }) {
  return (
    <Card className={cn("p-4 sm:p-5", className)}>
      <div className="mb-3 flex items-center gap-2">
        <Icon size={18} className="text-ember-text" aria-hidden />
        <h2 className="font-bold text-ink">{title}</h2>
        {action ? <div className="ml-auto">{action}</div> : null}
      </div>
      {children}
    </Card>
  );
}

export default function AccountPage() {
  const { user, reload } = useSession();
  const { t } = useI18n();
  const [account, setAccount] = useState<Account | null>(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const load = useCallback(() => api<Account>("/account").then(setAccount).catch((e) => setError(errorText(e))), []);
  useEffect(() => {
    load();
  }, [load]);

  /** Runs a change, shows what happened, and refreshes the page and the signed-in user. */
  async function run<T>(action: () => Promise<T>, done: string, after?: (result: T) => void) {
    setError("");
    setNotice("");
    try {
      const result = await action();
      if (result && typeof result === "object" && "user" in (result as object)) setAccount(result as unknown as Account);
      after?.(result);
      reload();
      setNotice(done);
      return result;
    } catch (e) {
      setError(errorText(e));
      return undefined;
    }
  }

  if (!user) return null;
  const member = account?.member ?? null;
  const isMember = user.role.name === "member";

  return (
    <section>
      <PageHeader title={t("nav.account")} sub={t("account.sub")} />
      <ErrorBox message={error} />
      <Notice message={notice} />

      <ProfileCard account={account} run={run} />

      <div className="mt-4 grid gap-4 lg:grid-cols-2 lg:items-start">
        <div className="space-y-4">
          {isStaff(user.role.name) && account ? <TrainHereCard account={account} run={run} /> : null}
          {member ? <DetailsCard member={member} run={run} /> : null}
          {member ? <TrainingCard member={member} run={run} /> : null}
          {member && account?.suggested ? <TargetsCard account={account} run={run} /> : null}
        </div>
        <div className="space-y-4">
          <LanguageCard run={run} />
          <DevicesCard setError={setError} setNotice={setNotice} />
          {member ? <DownloadsCard setError={setError} /> : null}
          <PasswordCard run={run} />
          {isMember ? <MyDataCard run={run} setError={setError} /> : null}
        </div>
      </div>
    </section>
  );
}

type Run = <T>(action: () => Promise<T>, done: string, after?: (result: T) => void) => Promise<T | undefined>;

// Photo ------------------------------------------------------------------------------

function ProfileCard({ account, run }: { account: Account | null; run: Run }) {
  const tr = useTr();
  const { user } = useSession();
  const { t } = useI18n();
  const file = useRef<HTMLInputElement>(null);
  const camera = useRef<HTMLInputElement>(null);
  const canTakePhoto = useCanTakePhoto();
  const [busy, setBusy] = useState(false);
  if (!user) return null;
  const isMember = user.role.name === "member";

  async function choose(event: React.ChangeEvent<HTMLInputElement>) {
    const picked = event.target.files?.[0];
    event.target.value = "";
    if (!picked) return;
    setBusy(true);
    const blob = await shrink(picked);
    await run(() => api<Account>("/account/photo", photoBody(blob)), tr("Photo saved."));
    setBusy(false);
  }

  return (
    <Card className="flex flex-col gap-4 p-4 sm:flex-row sm:items-center sm:p-5">
      <div className="relative self-start sm:self-auto">
        <Avatar name={user.name} photoId={user.photo_id} size={96} alt={user.photo_id ? `Photo of ${user.name}` : ""} />
        {busy ? <span className="absolute inset-0 grid place-items-center rounded-full bg-black/60"><Loader2 className="animate-spin text-ember-text" size={26} aria-label={tr("Uploading")} /></span> : null}
      </div>
      <div className="min-w-0 flex-1">
        <div className="text-lg font-bold text-ink">{user.name}</div>
        <div className="truncate text-[15px] text-muted">{user.email}</div>
        <div className="mt-1 flex flex-wrap gap-1.5">
          <Badge tone="good">{t(`role.${user.role.name}`)}</Badge>
          {user.gym ? <Badge>{user.gym.name}</Badge> : null}
          {account?.member && user.role.name !== "member" ? <Badge>{tr("Trains here too")}</Badge> : null}
        </div>
        <p className="mt-2 max-w-prose text-sm text-muted">
          {isMember
            ? tr("Your photo is optional. It shows on your account, your member card and to your gym's staff. The front desk may add it for you; you can change or remove it here any time.")
            : tr("Your photo is optional. It shows on your account and to your gym's staff.")}
          {" "}{tr("GymFlow keeps a square copy and drops everything else in the file, including where it was taken.")}
        </p>
      </div>
      <div className="flex flex-wrap gap-2 sm:flex-col">
        <input ref={file} type="file" accept="image/*" className="sr-only" onChange={choose} aria-label={tr("Choose a photo")} tabIndex={-1} />
        <input ref={camera} type="file" accept="image/*" capture="user" className="sr-only" onChange={choose} aria-label={tr("Take a selfie")} tabIndex={-1} />
        {canTakePhoto ? (
          <>
            <Button variant="ghost" onClick={() => camera.current?.click()} disabled={busy}><Camera size={16} />{tr("Take a selfie")}</Button>
            <Button variant="ghost" onClick={() => file.current?.click()} disabled={busy}><ImageIcon size={16} />{user.photo_id ? tr("Change from gallery") : tr("Choose from gallery")}</Button>
          </>
        ) : (
          <Button variant="ghost" onClick={() => file.current?.click()} disabled={busy}><Camera size={16} />{user.photo_id ? tr("Change photo") : tr("Add photo")}</Button>
        )}
        {user.photo_id ? (
          <Button variant="ghost" disabled={busy} onClick={() => window.confirm(tr("Remove your photo?")) && run(() => api<Account>("/account/photo", { method: "DELETE" }), tr("Photo removed."))}>
            <Trash2 size={16} />{tr("Remove")}
          </Button>
        ) : null}
      </div>
    </Card>
  );
}

// I train here too ------------------------------------------------------------------------

function TrainHereCard({ account, run }: { account: Account; run: Run }) {
  const tr = useTr();
  const { t } = useI18n();
  const coach = account.user.role.name === "gym_owner" || account.user.role.name === "trainer";
  const [mode, setMode] = useState<"new" | "existing">("new");
  const [mobile, setMobile] = useState("");
  const [records, setRecords] = useState<Member[]>([]);
  const [pick, setPick] = useState("");
  useEffect(() => {
    if (!account.can_train_here) return;
    allMembers<Member>("status=active").then((rows) => setRecords(rows.filter((m) => !m.has_login))).catch(() => setRecords([]));
  }, [account.can_train_here]);

  if (account.member) {
    return (
      <Section icon={Dumbbell} title={t("account.trainHere")}>
        <p className="text-[15px] text-soft">
          You track your own strength, body weight and food as <span className="font-semibold text-ink">{account.member.name}</span>.
          Strength and Calories open on your own record{coach ? "; you can still pick any member to coach them" : ""}.
        </p>
        <div className="mt-3 flex flex-wrap gap-2">
          <Link href="/strength" className="inline-flex h-10 items-center gap-2 rounded-xl bg-brand px-4 text-[15px] font-semibold text-brand-ink hover:bg-brand-hover"><Dumbbell size={16} />{tr("Open Strength")}</Link>
          <Button variant="ghost" onClick={() => window.confirm(tr("Stop tracking your own training? Your history stays on the member record, without your login.")) && run(() => del("/account/member").then(() => api<Account>("/account")), tr("Your login is no longer linked. The member record and its history stay."))}>
            {tr("Unlink")}
          </Button>
        </div>
      </Section>
    );
  }
  return (
    <Section icon={Dumbbell} title={t("account.trainHere")}>
      <p className="mb-3 text-[15px] text-soft">{tr("Train at your own gym? Track your strength, body weight and food with this login, no second account needed.")}</p>
      <div className="mb-3 inline-flex rounded-xl border border-border bg-raised p-1 text-[15px]" role="group" aria-label={tr("How to start")}>
        {(["new", "existing"] as const).map((m) => (
          <button key={m} type="button" aria-pressed={mode === m} onClick={() => setMode(m)}
            className={cn("rounded-xl px-3 py-1.5 font-medium transition", mode === m ? "bg-brand text-brand-ink" : "text-soft hover:text-ink")}>
            {m === "new" ? tr("Start fresh") : tr("I'm already a member")}
          </button>
        ))}
      </div>
      {mode === "new" ? (
        <form className="flex flex-wrap items-end gap-2" onSubmit={(e) => { e.preventDefault(); run(() => post<Account>("/account/member", { mobile_number: mobile }), tr("Done. Strength and Calories now open on your own record.")); }}>
          <Field label={tr("Your mobile number")} className="min-w-48 flex-1"><Input type="tel" inputMode="tel" autoComplete="tel" required minLength={6} value={mobile} onChange={(e) => setMobile(e.target.value)} /></Field>
          <Button type="submit">{tr("Start tracking")}</Button>
        </form>
      ) : (
        <form className="flex flex-wrap items-end gap-2" onSubmit={(e) => { e.preventDefault(); if (pick) run(() => post<Account>("/account/member", { member_id: pick }), tr("Linked. Your history on that record is now yours to track.")); }}>
          <Field label={tr("Your member record (without a login)")} className="min-w-56 flex-1">
            <Select value={pick} onChange={(e) => setPick(e.target.value)} required>
              <option value="">{records.length ? tr("Choose…") : tr("No records without a login")}</option>
              {records.map((m) => <option key={m.id} value={m.id}>{m.name}, {m.mobile_number}</option>)}
            </Select>
          </Field>
          <Button type="submit" disabled={!pick}>{tr("Link it")}</Button>
        </form>
      )}
    </Section>
  );
}

// My details --------------------------------------------------------------------------------

function DetailsCard({ member, run }: { member: AccountMember; run: Run }) {
  const tr = useTr();
  const { t } = useI18n();
  const [form, setForm] = useState({ mobile_number: member.mobile_number, address: member.address ?? "", emergency_contact: member.emergency_contact ?? "", whatsapp_consent: member.whatsapp_consent });
  useEffect(() => setForm({ mobile_number: member.mobile_number, address: member.address ?? "", emergency_contact: member.emergency_contact ?? "", whatsapp_consent: member.whatsapp_consent }), [member]);
  return (
    <Section icon={UserRound} title={t("account.details")}>
      <form className="space-y-3" onSubmit={(e) => {
        e.preventDefault();
        run(() => patch<Account>("/account", { ...form, address: form.address || null, emergency_contact: form.emergency_contact || null }), tr("Details saved."));
      }}>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label={tr("Mobile number")}><Input type="tel" inputMode="tel" autoComplete="tel" required minLength={6} maxLength={30} value={form.mobile_number} onChange={(e) => setForm({ ...form, mobile_number: e.target.value })} /></Field>
          <Field label={tr("Emergency contact")} hint={tr("Name and number")}><Input maxLength={80} value={form.emergency_contact} onChange={(e) => setForm({ ...form, emergency_contact: e.target.value })} /></Field>
        </div>
        <Field label={tr("Address")}><Input autoComplete="street-address" maxLength={300} value={form.address} onChange={(e) => setForm({ ...form, address: e.target.value })} /></Field>
        <label className="flex cursor-pointer items-start gap-3 rounded-xl border border-border bg-raised p-3 text-[15px]">
          <input type="checkbox" className="mt-0.5 h-4 w-4 accent-[#FF4A26]" checked={form.whatsapp_consent} onChange={(e) => setForm({ ...form, whatsapp_consent: e.target.checked })} />
          <span><span className="font-semibold text-ink">{tr("WhatsApp reminders")}</span><span className="block text-muted">{tr("Renewal and payment reminders from your gym. You can turn this off any time.")}</span></span>
        </label>
        <p className="text-sm text-muted">{tr("Your name and join date are kept by the gym; ask the front desk to change them.")}</p>
        <Button type="submit">{t("save")}</Button>
      </form>
    </Section>
  );
}

// Training profile ---------------------------------------------------------------------------

function TrainingCard({ member, run }: { member: AccountMember; run: Run }) {
  const tr = useTr();
  const { t } = useI18n();
  const year = new Date().getFullYear();
  const initial = () => ({
    height_cm: member.height_cm?.toString() ?? "", birth_year: member.birth_year?.toString() ?? "", sex: member.sex ?? "",
    experience: member.experience ?? "", training_days_per_week: member.training_days_per_week?.toString() ?? "",
  });
  const [form, setForm] = useState(initial);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(() => setForm(initial()), [member]);
  const n = (v: string) => (v ? Number(v) : null);
  return (
    <Section icon={Ruler} title={t("account.training")}>
      <p className="mb-3 text-[15px] text-muted">{tr("All optional. Height and birth year give a calorie estimate; sex picks the strength standards on Records; training days set the weekly goal behind your streak. Your trainer sees this on the Strength page.")}</p>
      <form className="space-y-3" onSubmit={(e) => {
        e.preventDefault();
        run(() => patch<Account>("/account", {
          height_cm: n(form.height_cm), birth_year: n(form.birth_year), sex: form.sex || null,
          experience: form.experience || null, training_days_per_week: n(form.training_days_per_week),
        }), tr("Training profile saved."));
      }}>
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
          <Field label={tr("Height (cm)")}><Input type="number" inputMode="numeric" min={100} max={250} value={form.height_cm} onChange={(e) => setForm({ ...form, height_cm: e.target.value })} /></Field>
          <Field label={tr("Birth year")}><Input type="number" inputMode="numeric" min={year - 100} max={year - 10} placeholder={`${year - 25}`} value={form.birth_year} onChange={(e) => setForm({ ...form, birth_year: e.target.value })} /></Field>
          <Field label={tr("Sex")}>
            <Select value={form.sex} onChange={(e) => setForm({ ...form, sex: e.target.value })}>
              <option value="">{tr("Not set")}</option>
              <option value="female">{tr("Female")}</option>
              <option value="male">{tr("Male")}</option>
            </Select>
          </Field>
          <Field label={tr("Experience")} hint={tr("Under 1 year, 1 to 3, or 3+ years of lifting")}>
            <Select value={form.experience} onChange={(e) => setForm({ ...form, experience: e.target.value })}>
              <option value="">{tr("Not set")}</option>
              <option value="beginner">{tr("Beginner")}</option>
              <option value="intermediate">{tr("Intermediate")}</option>
              <option value="advanced">{tr("Advanced")}</option>
            </Select>
          </Field>
          <Field label={tr("Training days a week")} className="col-span-2 sm:col-span-1">
            <Select value={form.training_days_per_week} onChange={(e) => setForm({ ...form, training_days_per_week: e.target.value })}>
              <option value="">{tr("Not set")}</option>
              {[1, 2, 3, 4, 5, 6, 7].map((d) => <option key={d} value={d}>{d} day{d === 1 ? "" : "s"}</option>)}
            </Select>
          </Field>
        </div>
        <Button type="submit">{t("save")}</Button>
      </form>
    </Section>
  );
}

// Suggested targets --------------------------------------------------------------------------

const MISSING: Record<string, string> = { weight: "a weigh-in (Strength → Body)", height: "your height", birth_year: "your birth year" };

function TargetsCard({ account, run }: { account: Account; run: Run }) {
  const tr = useTr();
  const { t } = useI18n();
  const s = account.suggested!;
  const member = account.member!;
  const kcal = s.kcal;
  const goal = member.weight_goal ? { gain: "gain weight", lose: "lose weight", maintain: "keep your weight" }[member.weight_goal] : null;
  return (
    <Section icon={Flame} title={t("account.targets")}>
      <div className="grid grid-cols-2 gap-3">
        <div className="rounded-xl border border-border bg-raised p-3">
          <div className="text-sm font-medium text-muted">{tr("Calories a day")}</div>
          <div className="mt-1 text-2xl font-bold tabular-nums text-ink">{s.kcal ? s.kcal.toLocaleString("en-IN") : "—"}</div>
          {s.maintenance_kcal ? <div className="text-sm text-muted">{tr("Maintenance about {n}", { n: s.maintenance_kcal.toLocaleString("en-IN") })}</div> : null}
        </div>
        <div className="rounded-xl border border-border bg-raised p-3">
          <div className="text-sm font-medium text-muted">{tr("Protein a day")}</div>
          <div className="mt-1 text-2xl font-bold tabular-nums text-ink">{s.protein_g ? `${s.protein_g} g` : "—"}</div>
          {s.protein_low_g ? <div className="text-sm text-muted">{tr("Useful range {from} to {to} g", { from: s.protein_low_g, to: s.protein_high_g ?? "" })}</div> : null}
        </div>
      </div>
      {s.missing.length ? (
        <p className="mt-3 text-[15px] text-soft">{tr("To see your calories and protein, add: {list}.", { list: s.missing.map((m) => tr(MISSING[m])).join(", ") })}</p>
      ) : null}
      {s.basis ? <p className="mt-3 text-sm text-muted">{tr(s.basis)} {goal ? tr("Your goal: {goal} (change it on Strength → Body).", { goal: tr(goal) }) : tr("Set a weight goal on Strength → Body to adjust it.")} {tr("Check the weekly weight trend and adjust by 100 to 200 kcal if it moves too fast or too slow.")}</p> : null}
      {kcal ? (
        <div className="mt-3 flex flex-wrap items-center gap-2">
          <Button variant={member.daily_kcal_target === kcal ? "ghost" : "primary"} disabled={member.daily_kcal_target === kcal}
            onClick={() => run(() => put("/nutrition/target", { daily_kcal_target: kcal }).then(() => api<Account>("/account")), tr("Your daily calorie target is now {n} kcal.", { n: kcal.toLocaleString("en-IN") }))}>
            {member.daily_kcal_target === kcal ? tr("This is your calorie target") : tr("Use {n} kcal as my target", { n: kcal.toLocaleString("en-IN") })}
          </Button>
          {member.daily_kcal_target && member.daily_kcal_target !== kcal ? <span className="text-sm text-muted">{tr("Now {n} kcal", { n: member.daily_kcal_target.toLocaleString("en-IN") })}</span> : null}
        </div>
      ) : null}
    </Section>
  );
}

// Language ----------------------------------------------------------------------------------

function LanguageCard({ run }: { run: Run }) {
  const tr = useTr();
  const { user } = useSession();
  const { t, lang, setLang } = useI18n();
  const choose = (l: "en" | "hi") => {
    setLang(l);
    run(() => patch<Account>("/account", { language: l }), l === "hi" ? "भाषा सेव हो गई।" : tr("Language saved."));
  };
  return (
    <Section icon={Globe} title={t("account.language")}>
      <div className="inline-flex rounded-xl border border-border bg-raised p-1" role="group" aria-label={t("account.language")}>
        {(["en", "hi"] as const).map((l) => (
          <button key={l} type="button" aria-pressed={lang === l} onClick={() => choose(l)}
            className={cn("min-w-24 rounded-xl px-4 py-2 text-[15px] font-semibold transition", lang === l ? "bg-brand text-brand-ink" : "text-soft hover:text-ink")}>
            {l === "en" ? "English" : "हिंदी"}
          </button>
        ))}
      </div>
      <p className="mt-2 text-sm text-muted">{user?.language ? tr("Saved to your login, so it follows you to any phone or computer.") : tr("Following your gym's language until you pick one.")}</p>
    </Section>
  );
}

// Signed-in devices -------------------------------------------------------------------------

function DevicesCard({ setError, setNotice }: { setError: (m: string) => void; setNotice: (m: string) => void }) {
  const tr = useTr();
  const { t } = useI18n();
  const [devices, setDevices] = useState<DeviceSession[] | null>(null);
  const load = useCallback(() => api<DeviceSession[]>("/auth/sessions").then(setDevices).catch((e) => setError(errorText(e))), [setError]);
  useEffect(() => {
    load();
  }, [load]);
  const others = devices?.filter((d) => !d.current) ?? [];

  async function act(action: () => Promise<unknown>, done: string) {
    setError("");
    try {
      await action();
      setNotice(done);
      load();
    } catch (e) {
      setError(errorText(e));
    }
  }

  return (
    <Section icon={MonitorSmartphone} title={t("account.devices")}>
      {devices === null ? <p className="text-[15px] text-muted">{tr("Loading…")}</p> : (
        <ul className="divide-y divide-white/[0.06]">
          {devices.map((d) => {
            const Icon = /Android|iPhone|iPad/.test(d.device) ? Smartphone : Laptop;
            return (
              <li key={d.id} className="flex items-center gap-3 py-2.5">
                <Icon size={18} className="shrink-0 text-muted" aria-hidden />
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2 text-[15px] font-medium text-ink">{d.device}{d.current ? <Badge tone="good">{tr("This device")}</Badge> : null}</div>
                  <div className="text-sm text-muted">{d.current ? tr("You're using it now") : lastActive(d.last_active, tr)}</div>
                </div>
                {d.current ? null : (
                  <Button variant="ghost" className="h-8 px-3 text-sm" onClick={() => act(() => del(`/auth/sessions/${d.id}`), `${d.device} is signed out.`)}>
                    <LogOut size={14} />{tr("Sign out")}
                  </Button>
                )}
              </li>
            );
          })}
        </ul>
      )}
      <div className="mt-3 flex flex-wrap items-center gap-2 border-t border-white/[0.06] pt-3">
        <Button variant="ghost" disabled={!others.length}
          onClick={() => window.confirm(tr("Sign out every other phone and computer? This one stays signed in.")) && act(() => post("/auth/sessions/end-others", {}), tr("Every other device is signed out."))}>
          <ShieldCheck size={16} />{tr("Sign out everywhere else")}
        </Button>
        <span className="text-sm text-muted">{tr("Lost a phone? Sign it out here, then change your password.")}</span>
      </div>
    </Section>
  );
}

// Downloads, password, my data ------------------------------------------------------------------

function DownloadsCard({ setError }: { setError: (m: string) => void }) {
  const tr = useTr();
  const { t } = useI18n();
  const day = new Date().toLocaleDateString("en-CA");
  return (
    <Section icon={Download} title={t("account.downloads")}>
      <p className="mb-3 text-[15px] text-muted">{tr("Spreadsheet files (CSV) that open in Excel or Google Sheets.")}</p>
      <div className="flex flex-wrap gap-2">
        <Button variant="ghost" onClick={() => downloadFile("/strength/export/workouts.csv", `gymflow-workouts-${day}.csv`).catch((e) => setError(errorText(e)))}><Download size={16} />{tr("Every set")}</Button>
        <Button variant="ghost" onClick={() => downloadFile("/strength/export/body.csv", `gymflow-body-${day}.csv`).catch((e) => setError(errorText(e)))}><Download size={16} />{tr("Weigh-ins and tape")}</Button>
      </div>
    </Section>
  );
}

function PasswordCard({ run }: { run: Run }) {
  const tr = useTr();
  const { t } = useI18n();
  const [form, setForm] = useState({ current_password: "", new_password: "", again: "" });
  const [mismatch, setMismatch] = useState(false);
  return (
    <Section icon={KeyRound} title={t("account.password")}>
      <form className="space-y-3" onSubmit={async (e) => {
        e.preventDefault();
        setMismatch(form.new_password !== form.again);
        if (form.new_password !== form.again) return;
        const ok = await run(() => post("/auth/change-password", { current_password: form.current_password, new_password: form.new_password }), "Password changed. Every other phone and computer was signed out.");
        if (ok !== undefined) setForm({ current_password: "", new_password: "", again: "" });
      }}>
        <Field label={tr("Current password")}><Input type="password" autoComplete="current-password" required value={form.current_password} onChange={(e) => setForm({ ...form, current_password: e.target.value })} /></Field>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label={tr("New password (8+ characters)")}><Input type="password" autoComplete="new-password" minLength={8} required value={form.new_password} onChange={(e) => setForm({ ...form, new_password: e.target.value })} /></Field>
          <Field label={tr("New password again")}><Input type="password" autoComplete="new-password" minLength={8} required value={form.again} onChange={(e) => setForm({ ...form, again: e.target.value })} /></Field>
        </div>
        {mismatch ? <p className="text-[15px] text-red-300" role="alert">{tr("The two new passwords are different.")}</p> : null}
        <Button type="submit">{t("account.password")}</Button>
      </form>
    </Section>
  );
}

function MyDataCard({ run, setError }: { run: Run; setError: (m: string) => void }) {
  const tr = useTr();
  const { t } = useI18n();
  return (
    <Section icon={ShieldCheck} title={t("account.data")}>
      <p className="mb-3 text-[15px] text-muted">
        {tr("Under India's data protection law (DPDP Act 2023) you can get a copy of your data and ask for it to be deleted. The gym keeps payment amounts and dates without your name, because tax law requires it.")}
      </p>
      <div className="flex flex-wrap gap-2">
        <Button variant="ghost" onClick={() => downloadFile("/me/export", "my-gymflow-data.json").catch((e) => setError(errorText(e)))}><Download size={16} />{tr("Download all my data")}</Button>
        <Button variant="danger" onClick={() => window.confirm(tr("Ask the gym to delete your data? Your login will stop working once they do it."))
          && run(() => post<{ detail: string }>("/me/erasure-request", {}), tr("Your request was sent to the gym. They will erase your data and your login will stop working."))}>
          <Trash2 size={16} />{tr("Ask the gym to delete my data")}
        </Button>
      </div>
    </Section>
  );
}
