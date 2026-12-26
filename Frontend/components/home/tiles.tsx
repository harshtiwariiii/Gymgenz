"use client";

import Link from "next/link";
import { useId } from "react";
import { fill, useI18n } from "@/lib/i18n";
import { curveThrough, daysBetween, shortDay, weekday } from "@/lib/home";
import { oneDecimal } from "@/lib/strength";
import type { HomeStrength, MyHome } from "@/lib/types";
import { num } from "@/lib/types";
import { TouchTiles } from "@/components/home/touch-tiles";
import { weeklyPoints } from "@/components/home/strength-card";

const TILE = "min-w-0 select-none overflow-hidden rounded-[18px] bg-smoke [-webkit-touch-callout:none]";
const GRID = "grid grid-cols-[minmax(0,1.35fr)_minmax(0,1fr)] gap-2.5";

export function Tiles({ home, strengthOpen, onOpenStrength }: { home: MyHome; strengthOpen: boolean; onOpenStrength: (from: DOMRect) => void }) {
  const { t, lang } = useI18n();
  const { weight, food, strength } = home;

  const days = daysBetween(home.today, weight.next_on);
  const weighIn =
    weight.weight_kg === null
      ? t("home.addWeight")
      : days <= 0
        ? t("home.weighToday")
        : days === 1
          ? t("home.weighTomorrow")
          : fill(t("home.weighOn"), { day: days <= 6 ? weekday(weight.next_on, lang) : fill(t("home.onDay"), { date: shortDay(weight.next_on, lang) }) });

  const eaten = Math.round(num(food.eaten_kcal));
  const left = food.target_kcal === null ? null : food.target_kcal - eaten;
  const calories = left === null ? (eaten > 0 ? eaten : null) : Math.abs(left);
  const calorieText = left !== null ? (left >= 0 ? t("home.calLeft") : t("home.calOver")) : eaten > 0 ? t("home.calEaten") : t("home.calGoal");

  return (
    <TouchTiles className={GRID}>
      {strength ? (
        <StrengthTile strength={strength} open={strengthOpen} onOpen={onOpenStrength} />
      ) : (
        <Link data-tile href="/strength#log" className={`${TILE} row-span-2 flex min-h-[170px] flex-col justify-end px-4 pb-3 pt-3.5`}>
          <strong className="text-[26px] font-extrabold leading-[30px]">{t("home.yourStrength")}</strong>
          <span className="mt-1 text-[15px] leading-[19px] text-soft">{t("home.logToStart")}</span>
        </Link>
      )}
      <SmallTile href="/strength#body" big={weight.weight_kg === null ? t("home.weight") : oneDecimal(num(weight.weight_kg))} unit={weight.weight_kg === null ? "" : "kg"} text={weighIn} />
      <SmallTile href="/nutrition" big={calories === null ? t("home.calories") : calories.toLocaleString("en-IN")} unit={calories === null ? "" : t("home.cal")} text={calorieText} />
    </TouchTiles>
  );
}

function SmallTile({ href, big, unit, text }: { href: string; big: string; unit: string; text: string }) {
  return (
    <Link data-tile href={href} className={`${TILE} flex min-h-20 flex-col justify-center px-3.5 pb-2.5 pt-3.5 min-[380px]:px-4`}>
      <strong className="text-[24px] font-extrabold leading-[30px] min-[380px]:text-[26px]">
        {big}
        {unit ? <span className="text-[15px] font-semibold"> {unit}</span> : null}
      </strong>
      <span className="text-[15px] leading-[19px] text-soft">{text}</span>
    </Link>
  );
}

function StrengthTile({ strength, open, onOpen }: { strength: HomeStrength; open: boolean; onOpen: (from: DOMRect) => void }) {
  const { t } = useI18n();
  const fade = useId();
  const points = weeklyPoints(strength);
  const weeks = Math.round(points[points.length - 1].week);
  const change = num(strength.change_kg);
  const signed = `${change < 0 ? "−" : "+"}${oneDecimal(Math.abs(change))}`;
  const text =
    strength.change_kg === null ? t("home.firstWeek") : strength.steady ? t("home.steady") : weeks === 1 ? fill(t("home.changeOne"), { change: signed }) : fill(t("home.change"), { change: signed, n: weeks });

  let line = "";
  if (points.length > 1) {
    const curve = curveThrough(points);
    // At least 5% of the lift from top to bottom, so a steady lift looks steady.
    const room = Math.max(curve.high - curve.low, curve.high * 0.05, 1);
    const base = (curve.high + curve.low - room) / 2;
    line = curve.path((w) => (w / curve.span) * 180, (kg) => 72 - ((kg - base) / room) * 64);
  }
  return (
    <button
      data-tile
      type="button"
      aria-haspopup="dialog"
      onClick={(e) => onOpen(e.currentTarget.getBoundingClientRect())}
      className={`${TILE} relative row-span-2 flex min-h-[170px] flex-col items-start !rounded-[18px] px-4 !pt-3.5 pb-3 text-left ${open ? "opacity-0" : ""}`}
    >
      <span className="block w-full truncate text-[15px] leading-[19px] text-soft">{strength.exercise_name}</span>
      <strong className="block text-[40px] font-extrabold leading-[46px] min-[380px]:text-[44px]">
        {oneDecimal(num(strength.latest_e1rm_kg))}
        <span className="text-lg font-semibold"> kg</span>
      </strong>
      <span className="block text-[15px] leading-[19px] text-soft">{text}</span>
      {line ? (
        <svg viewBox="0 0 180 80" preserveAspectRatio="none" fill="none" aria-hidden className="absolute inset-x-0 bottom-0 h-[72px] w-full animate-draw motion-reduce:animate-none">
          <defs>
            <linearGradient id={fade} x1="0" y1="0" x2="0" y2="1">
              <stop stopColor="#FF4A26" stopOpacity=".5" />
              <stop offset="1" stopColor="#FF4A26" stopOpacity="0" />
            </linearGradient>
          </defs>
          <path d={`${line} V80 H0 Z`} fill={`url(#${fade})`} />
          <path d={line} stroke="#FF4A26" strokeWidth={3} strokeLinecap="round" vectorEffect="non-scaling-stroke" />
        </svg>
      ) : null}
    </button>
  );
}

export function TilesLoading() {
  return (
    <div className={`${GRID} animate-pulse motion-reduce:animate-none`}>
      <div className="row-span-2 min-h-[170px] rounded-[18px] bg-smoke" />
      <div className="min-h-20 rounded-[18px] bg-smoke" />
      <div className="min-h-20 rounded-[18px] bg-smoke" />
    </div>
  );
}
