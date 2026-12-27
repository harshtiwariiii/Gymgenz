"use client";

import Link from "next/link";
import { fill, useI18n } from "@/lib/i18n";
import { shortDay } from "@/lib/home";
import type { Membership, MembershipState, MyHome, MyProfile } from "@/lib/types";

const SOON_DAYS = 7;

/** What to say about the plan, or null when there is nothing to say. */
export function usePlanWarning(state: MembershipState | undefined, plan: Membership | null | undefined): { title: string; text: string } | null {
  const { t, lang } = useI18n();
  if (!state || plan === undefined) return null;
  if (state === "none" || !plan) return { title: t("home.noPlan"), text: t("home.askDesk") };
  if (state === "expired") return { title: fill(t("home.ended"), { date: shortDay(plan.expiry_date, lang) }), text: t("home.renew") };
  if (state === "frozen") return plan.frozen_until ? { title: fill(t("home.frozen"), { date: shortDay(plan.frozen_until, lang) }), text: "" } : null;
  if (state === "not_started") return { title: fill(t("home.starts"), { date: shortDay(plan.start_date, lang) }), text: "" };
  if (plan.days_left > SOON_DAYS) return null;
  const title = plan.days_left <= 0 ? t("home.endsToday") : plan.days_left === 1 ? t("home.endsTomorrow") : fill(t("home.endsIn"), { n: plan.days_left });
  return { title, text: t("home.renew") };
}

/** At most one notice: the plan first, then a missing weekly goal. */
export function HomeNotice({ home, profile }: { home: MyHome; profile: MyProfile | null }) {
  const { t } = useI18n();
  const plan = usePlanWarning(home.membership_state, profile?.membership);
  if (!plan && home.visits.days_target) return null;
  const box = "flex gap-3.5 rounded-[18px] bg-smoke px-4 pb-2.5 pt-3.5";
  const words = (title: string, text: string, bar: string) => (
    <>
      <span aria-hidden className={`mb-1 w-1 flex-none rounded-sm ${bar}`} />
      <span className="min-w-0">
        <strong className="block text-lg font-bold leading-6">{title}</strong>
        {text ? <span className="block text-[15px] leading-5 text-soft">{text}</span> : null}
      </span>
    </>
  );
  if (plan) return <div className={box}>{words(plan.title, plan.text, "bg-record")}</div>;
  return <Link href="/account" className={`touch-grow ${box}`}>{words(t("home.setGoal"), t("home.setGoalText"), "bg-ember")}</Link>;
}
