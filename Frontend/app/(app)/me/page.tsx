"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { api, apiBlob, dropCard, keepCard, post } from "@/lib/api";
import { anek } from "@/lib/fonts";
import { clock, headline, longDay } from "@/lib/home";
import { fill, useI18n } from "@/lib/i18n";
import { useSession } from "@/lib/session";
import type { Attendance, MyHome, MyNotification, MyProfile, Payment } from "@/lib/types";
import { errorText } from "@/components/ui";
import { LoadError, MessagesCard, PaymentsCard, PlanCard, VisitsCard } from "@/components/home/cards";
import { CheckInSheet } from "@/components/home/check-in-sheet";
import { HomeNotice, usePlanWarning } from "@/components/home/notice";
import { StrengthCard } from "@/components/home/strength-card";
import { Tiles, TilesLoading } from "@/components/home/tiles";
import { useLoaded } from "@/components/home/use-loaded";
import { loadPlate, WeekBar } from "@/components/home/week-bar";

const ASK_EVERY_MS = 3000;
const ASK_FOR_MS = 5 * 60_000;

/** The member's home screen. Each part loads, fails and retries on its own. */
export default function MePage() {
  const { user } = useSession();
  const { t, lang } = useI18n();
  const home = useLoaded<MyHome>("/me/home");
  const profile = useLoaded<MyProfile>("/me/profile");
  const visits = useLoaded<Attendance[]>("/me/attendance?limit=10");
  const payments = useLoaded<Payment[]>("/me/payments?limit=10");
  const notes = useLoaded<MyNotification[]>("/me/notifications?limit=20");
  const [qr, setQr] = useState("");
  const [qrError, setQrError] = useState("");
  const [sheetOpen, setSheetOpen] = useState(false);
  /** Where the strength tile was when it was opened; null while it is closed. */
  const [tile, setTile] = useState<DOMRect | null>(null);
  const page = useRef<HTMLDivElement>(null);
  const closeStrength = useCallback(() => setTile(null), []);
  const moveBack = useCallback((open: number) => {
    const el = page.current;
    if (!el) return;
    if (!el.style.transform) el.style.transformOrigin = `50% ${window.innerHeight / 2 - el.getBoundingClientRect().top}px`;
    el.style.transform = open > 0.001 ? `scale(${1 - 0.04 * open})` : "";
  }, []);

  // The front desk checked the member in while this screen was open: close the code and
  // slide the new plate on. Never on a normal page load.
  const [shown, setShown] = useState(home.data);
  const [slide, setSlide] = useState(0);
  if (home.data !== shown) {
    setShown(home.data);
    if (shown && !shown.checked_in_at && home.data?.checked_in_at) {
      setSlide(slide + 1);
      setSheetOpen(false);
    }
  }

  // A check-in or a new day changes the visit list and the days left too.
  const { reload: reloadVisits } = visits;
  const { reload: reloadProfile } = profile;
  const moment = home.data ? `${home.data.today} ${home.data.checked_in_at}` : "";
  const lastMoment = useRef("");
  useEffect(() => {
    if (lastMoment.current && lastMoment.current !== moment) {
      reloadVisits();
      reloadProfile();
    }
    lastMoment.current = moment;
  }, [moment, reloadVisits, reloadProfile]);

  const { reload: reloadHome } = home;
  useEffect(() => {
    const back = () => {
      if (document.visibilityState === "visible") reloadHome();
    };
    document.addEventListener("visibilitychange", back);
    return () => document.removeEventListener("visibilitychange", back);
  }, [reloadHome]);

  const waiting = sheetOpen && !!home.data && !home.data.checked_in_at;
  const nextPlate = (home.data?.visits.week_days.length ?? 0) + 1;
  useEffect(() => {
    if (!waiting) return;
    loadPlate(nextPlate).catch(() => undefined); // without the frames, the plate just appears
    const until = Date.now() + ASK_FOR_MS;
    let asking = false;
    // Only "has the desk checked me in?"; the whole screen is loaded again once it has.
    const ask = async () => {
      asking = true;
      try {
        if ((await api<{ checked_in_at: string | null }>("/me/checked-in")).checked_in_at) await reloadHome();
      } catch {
        // no network for a moment: asked again in 3 seconds
      } finally {
        asking = false;
      }
    };
    const timer = setInterval(() => {
      if (Date.now() > until) clearInterval(timer);
      else if (!asking && document.visibilityState === "visible") ask();
    }, ASK_EVERY_MS);
    return () => clearInterval(timer);
  }, [waiting, nextPlate, reloadHome]);

  // The picture's address is released when a new code replaces it and when leaving.
  // Only the newest request counts: a slow answer to an older one is a code that no longer works.
  const latestQr = useRef(0);
  const ownName = user?.name ?? "";
  const gymName = user?.gym?.name ?? "";
  const loadQr = useCallback(async () => {
    const mine = ++latestQr.current;
    setQrError("");
    try {
      const picture = await apiBlob("/me/qr.svg");
      const svg = await picture.text();
      if (mine === latestQr.current) {
        setQr(URL.createObjectURL(picture));
        keepCard({ name: ownName, gym: gymName, svg });
      }
      return true;
    } catch (e) {
      if (mine === latestQr.current) setQrError(errorText(e));
      return false;
    }
  }, [ownName, gymName]);
  useEffect(() => {
    loadQr();
  }, [loadQr]);
  useEffect(() => () => {
    if (qr) URL.revokeObjectURL(qr);
  }, [qr]);

  async function newCode() {
    await post("/me/qr/rotate", {});
    dropCard();
    setQr(""); // the old code no longer works
    return loadQr();
  }

  async function markRead(note: MyNotification) {
    const updated = await post<MyNotification>(`/me/notifications/${note.id}/read`, {});
    notes.set((all) => all.map((n) => (n.id === note.id ? updated : n)));
  }

  const data = home.data;
  const zone = user?.gym?.timezone;
  const plan = profile.data?.membership;
  const warning = usePlanWarning(data?.membership_state, plan);
  const daysLeft = plan && plan.days_left >= 0 ? (plan.days_left === 1 ? t("home.dayLeft") : fill(t("home.daysLeft"), { n: plan.days_left })) : "";
  const done = data?.visits.week_days.length ?? 0;
  const title = data ? headline(data) : null;
  const lines = title ? [fill(t(title.top), { n: title.n }), t(title.bottom)] : [];
  // A long line ("Fresh bar Monday.") gets smaller type, so the headline stays two lines.
  const headlineSize = lines.some((line) => line.length > 15) ? "text-[32px] min-[380px]:text-[38px]" : "text-[38px] min-[380px]:text-[46px]";
  const streak = data?.visits.streak_weeks ?? 0;

  return (
    <div className={`${anek.className} relative -mx-4 -mb-28 -mt-6 min-h-[calc(100dvh-56px)] overflow-x-clip bg-night text-white md:-mx-8 md:-mb-10 md:min-h-[calc(100dvh-64px)] [&_:focus-visible]:[outline-offset:2px] [&_:focus-visible]:[outline:3px_solid_#fff] [&_button]:pt-[5px]`}>
      <div ref={page} className="px-4 pb-28 pt-4 min-[380px]:px-[22px] md:px-8 md:pb-10 lg:flex lg:items-start lg:gap-8">
        <div className="mx-auto w-full max-w-[480px] lg:mx-0 lg:flex-[0_1_480px]">
          <div className="relative z-[2] flex min-h-[46px] items-center justify-between gap-3">
            <p className="text-base leading-6 text-soft">{data ? longDay(data.today, lang) : ""}</p>
            <button type="button" aria-label={t("home.qr")} aria-haspopup="dialog" onClick={() => setSheetOpen(true)} className="touch-grow flex size-[46px] flex-none items-center justify-center !rounded-full bg-key !p-0">
              <svg width="20" height="20" viewBox="0 0 18 18" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden><path d="M1 6V1h5M12 1h5v5M17 12v5h-5M6 17H1v-5M6 6h6v6H6z" /></svg>
            </button>
          </div>

          {data ? (
            <>
              <h1 className={`relative z-[2] m-0 mt-2 font-extrabold leading-[1.03] tracking-[-1px] ${headlineSize}`} style={{ fontStretch: "112%" }}>
                {lines[0]}
                <br />
                <span className="text-ember">{lines[1]}</span>
              </h1>
              <p className="relative z-[2] mt-1 text-base leading-[22px] text-soft">
                {data.visits.days_target ? fill(t("home.ofDays"), { n: done, target: data.visits.days_target }) : t("home.noGoalLine")}
              </p>
              <div className="-mx-4 -mt-[42px] min-[380px]:-mx-[22px] sm:mx-0">
                <WeekBar plates={Math.min(7, done)} slide={slide} />
              </div>
              <div className="relative z-[2] -mt-[66px] flex flex-wrap items-center justify-between gap-x-2.5 gap-y-3">
                <dl className="flex min-w-0 gap-5">
                  {streak > 0 ? <Count n={streak} text={streak === 1 ? t("home.weekRow") : t("home.weeksRow")} /> : <Count n={done} text={done === 1 ? t("home.dayWeek") : t("home.daysWeek")} />}
                  <Count n={data.visits.days_this_month} text={data.visits.days_this_month === 1 ? t("home.dayMonth") : t("home.daysMonth")} />
                </dl>
                {data.checked_in_at ? (
                  <p className="ml-auto text-right text-[15px] leading-[19px] text-soft">
                    <strong className="block text-lg font-bold leading-[22px] text-white">{t("home.checkedIn")}</strong>
                    {clock(data.checked_in_at, lang, zone)}
                  </p>
                ) : (
                  <button type="button" aria-haspopup="dialog" onClick={() => setSheetOpen(true)} className="touch-grow h-[52px] flex-none !rounded-[26px] bg-main px-6 text-lg font-bold text-main-ink max-[359px]:w-full">
                    {t("home.checkIn")}
                  </button>
                )}
              </div>
            </>
          ) : home.error ? (
            <div className="mt-6 rounded-[18px] bg-smoke px-4 py-3"><LoadError message={home.error} onRetry={home.reload} /></div>
          ) : (
            <div className="animate-pulse motion-reduce:animate-none" aria-hidden>
              <div className="mt-2 h-[84px] w-3/4 rounded-2xl bg-smoke" />
              <div className="mt-3 aspect-[783/600] w-full rounded-[18px] bg-smoke" />
            </div>
          )}

          <div className="mt-[18px] flex flex-col gap-2.5">
            {data ? <HomeNotice home={data} profile={profile.data} /> : null}
            {data ? <Tiles home={data} strengthOpen={!!tile} onOpenStrength={setTile} /> : home.error ? null : <TilesLoading />}
            <Link href="/strength#log" className="touch-grow mt-1 flex min-h-[60px] items-center justify-center rounded-[30px] bg-main px-4 pt-1 text-center text-xl font-extrabold leading-6 text-main-ink">{t("home.log")}</Link>
          </div>
        </div>

        <div className="mx-auto mt-2.5 flex w-full max-w-[480px] flex-col gap-2.5 lg:mx-0 lg:mt-[62px] lg:max-w-[560px] lg:flex-1">
          <PlanCard from={profile} needsPhoto={!!user && !user.photo_id} />
          <MessagesCard from={notes} timeZone={zone} onRead={markRead} />
          <VisitsCard from={visits} timeZone={zone} />
          <PaymentsCard from={payments} />
        </div>
      </div>

      <p className="sr-only" aria-live="polite">{slide ? (done === 1 ? t("home.checkedInSayOne") : fill(t("home.checkedInSay"), { n: done })) : ""}</p>
      {sheetOpen ? (
        <CheckInSheet
          qr={qr}
          qrError={qrError}
          name={profile.data?.member.name ?? user?.name ?? ""}
          plan={plan ? [plan.plan_name, daysLeft].filter(Boolean).join(", ") : ""}
          warning={warning && data?.membership_state !== "active" ? [warning.title, warning.text].filter(Boolean).join(". ").replace("।.", "।") : ""}
          onNewCode={newCode}
          onRetry={loadQr}
          onClose={() => setSheetOpen(false)}
        />
      ) : null}
      {tile && data?.strength ? <StrengthCard strength={data.strength} today={data.today} from={tile} onMove={moveBack} onClosed={closeStrength} /> : null}
    </div>
  );
}

function Count({ n, text }: { n: number; text: string }) {
  return (
    <div className="flex min-w-0 flex-col-reverse justify-end">
      <dt className="text-[15px] leading-[19px] text-soft">{text}</dt>
      <dd className="text-[38px] font-extrabold leading-10 tabular-nums">{n}</dd>
    </div>
  );
}
