"use client";

import Link from "next/link";
import { useState } from "react";
import { fill, useI18n } from "@/lib/i18n";
import { clock, dayOf, shortDay } from "@/lib/home";
import type { Attendance, MyNotification, MyProfile, Payment } from "@/lib/types";
import { inr, num } from "@/lib/types";
import type { Loaded } from "@/components/home/use-loaded";
import { errorText } from "@/components/ui";

export function LoadError({ message, onRetry }: { message: string; onRetry: () => void }) {
  const { t } = useI18n();
  return (
    <div role="alert" className="flex items-center justify-between gap-3 py-2">
      <p className="min-w-0 text-[15px] leading-5">{message}</p>
      <button type="button" onClick={onRetry} className="touch-grow h-11 flex-none !rounded-[22px] bg-key px-4 text-[15px] font-semibold">{t("home.retry")}</button>
    </div>
  );
}

function CardBox<T>({ title, badge, from, children }: { title: string; badge?: React.ReactNode; from: Loaded<T>; children: (data: T) => React.ReactNode }) {
  return (
    <section className="rounded-[18px] bg-smoke px-4 pb-2 pt-4">
      <div className="flex items-center justify-between gap-3 pb-2.5">
        <h2 className="m-0 text-xl font-extrabold leading-[26px] tracking-[-0.4px]" style={{ fontStretch: "112%" }}>{title}</h2>
        {badge}
      </div>
      {from.data !== null ? children(from.data) : from.error ? <LoadError message={from.error} onRetry={from.reload} /> : <div className="mb-2 h-11 animate-pulse rounded-xl bg-key motion-reduce:animate-none" />}
    </section>
  );
}

function Row({ title, sub, quiet, side }: { title: string; sub?: string; quiet?: boolean; side?: React.ReactNode }) {
  return (
    <li className="flex min-h-[52px] items-start justify-between gap-3 border-t border-[#2F2F36] pb-2 pt-3">
      <span className="min-w-0">
        <span className={`block break-words text-[17px] leading-[22px] ${quiet ? "font-medium text-soft" : "font-semibold"}`}>{title}</span>
        {sub ? <span className="block break-words text-[15px] leading-5 text-soft">{sub}</span> : null}
      </span>
      {side ? <span className="flex-none text-right text-[15px] leading-[22px]">{side}</span> : null}
    </li>
  );
}
const Empty = ({ children }: { children: React.ReactNode }) => <p className="border-t border-[#2F2F36] pb-2 pt-3 text-[15px] leading-5 text-soft">{children}</p>;

export function PlanCard({ from, needsPhoto }: { from: Loaded<MyProfile>; needsPhoto: boolean }) {
  const { t, lang } = useI18n();
  return (
    <CardBox title={t("home.plan")} from={from}>
      {({ membership: ms }) => (
        <>
          {ms ? (
            <ul>
              <Row
                title={ms.plan_name}
                sub={fill(t("home.validTill"), { date: shortDay(ms.expiry_date, lang) })}
                side={<strong className="font-semibold">{ms.days_left < 0 ? t("home.over") : ms.days_left === 1 ? t("home.dayLeft") : fill(t("home.daysLeft"), { n: ms.days_left })}</strong>}
              />
            </ul>
          ) : <Empty>{t("home.noPlan")}</Empty>}
          {needsPhoto ? <Link href="/account" className="flex min-h-11 items-center border-t border-[#2F2F36] pt-1 text-[15px] font-semibold leading-5 underline underline-offset-4">{t("home.addPhoto")}</Link> : null}
        </>
      )}
    </CardBox>
  );
}

export function MessagesCard({ from, timeZone, onRead }: { from: Loaded<MyNotification[]>; timeZone?: string; onRead: (note: MyNotification) => Promise<void> }) {
  const { t, lang } = useI18n();
  const [error, setError] = useState("");
  const unread = from.data?.filter((n) => !n.read_at).length ?? 0;
  return (
    <CardBox title={t("home.messages")} from={from} badge={unread ? <span className="text-[15px] font-bold leading-5">{fill(t("home.newCount"), { n: unread })}</span> : null}>
      {(notes) => (
        <>
          {notes.length ? (
            <ul>
              {notes.map((n) => (
                <Row
                  key={n.id}
                  title={n.title}
                  quiet={!!n.read_at}
                  sub={[n.message, n.created_at ? `${dayOf(n.created_at, lang, timeZone)}, ${clock(n.created_at, lang, timeZone)}` : ""].filter(Boolean).join("\u2002·\u2002")}
                  side={n.read_at ? null : (
                    <button
                      type="button"
                      onClick={() => {
                        setError("");
                        onRead(n).catch((e) => setError(errorText(e)));
                      }}
                      className="touch-grow h-11 !rounded-[22px] bg-key px-4 text-[15px] font-semibold"
                    >
                      {t("home.markRead")}
                    </button>
                  )}
                />
              ))}
            </ul>
          ) : <Empty>{t("home.noMessages")}</Empty>}
          {error ? <p role="alert" className="pb-2 text-[15px] leading-5 text-red-300">{error}</p> : null}
        </>
      )}
    </CardBox>
  );
}

export function VisitsCard({ from, timeZone }: { from: Loaded<Attendance[]>; timeZone?: string }) {
  const { t, lang } = useI18n();
  return (
    <CardBox title={t("home.visits")} from={from}>
      {(visits) =>
        visits.length ? (
          <ul>
            {visits.map((v) => (
              <Row key={v.id} title={dayOf(v.check_in_time, lang, timeZone)} sub={clock(v.check_in_time, lang, timeZone)}
                side={v.duration_minutes ? <span className="text-soft">{fill(t("home.minutes"), { n: v.duration_minutes })}</span> : null} />
            ))}
          </ul>
        ) : <Empty>{t("home.noVisits")}</Empty>
      }
    </CardBox>
  );
}

export function PaymentsCard({ from }: { from: Loaded<Payment[]> }) {
  const { t, lang } = useI18n();
  return (
    <CardBox title={t("home.payments")} from={from}>
      {(payments) =>
        payments.length ? (
          <ul>
            {payments.map((p) => {
              const off = p.status === "void";
              const due = !off && num(p.due_amount) > 0;
              return (
                <Row key={p.id} title={inr(p.paid_amount)} quiet={off} sub={shortDay(p.payment_date, lang)}
                  side={due ? <strong className="font-bold">{fill(t("home.due"), { amount: inr(p.due_amount) })}</strong> : <span className="text-soft">{off ? (p.refunded ? t("home.refunded") : t("home.voided")) : t("home.paidFull")}</span>} />
              );
            })}
          </ul>
        ) : <Empty>{t("home.noPayments")}</Empty>
      }
    </CardBox>
  );
}
