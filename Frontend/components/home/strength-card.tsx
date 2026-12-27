"use client";

import Link from "next/link";
import { useCallback, useEffect, useId, useLayoutEffect, useMemo, useRef, useState } from "react";
import { fill, useI18n } from "@/lib/i18n";
import { curveThrough, daysBetween } from "@/lib/home";
import { createSpring, type Spring } from "@/lib/spring";
import { oneDecimal } from "@/lib/strength";
import type { HomeStrength } from "@/lib/types";
import { num } from "@/lib/types";
import { useDialog } from "@/lib/use-dialog";

const clamp = (v: number, a: number, b: number) => Math.min(b, Math.max(a, v));
const HEIGHT = 230;
const PAD = 14;

/** Weekly bests as weeks since the first one. */
export function weeklyPoints(strength: HomeStrength) {
  const first = strength.points[0].week_start;
  return strength.points.map((p) => ({ week: daysBetween(first, p.week_start) / 7, kg: num(p.best_e1rm_kg), start: p.week_start }));
}

/**
 * The strength tile, opened: it grows out of the tile into a card. Sliding along the line
 * moves the dot and shows that week's number; pulling the card down closes it.
 */
export function StrengthCard({ strength, today, from, onMove, onClosed }: {
  strength: HomeStrength;
  today: string;
  /** Where the tile is on the screen. */
  from: DOMRect;
  /** 0 (tile) to 1 (open), for the page behind to move back a little. */
  onMove: (open: number) => void;
  onClosed: () => void;
}) {
  const { t } = useI18n();
  const titleId = useId();
  const card = useRef<HTMLElement>(null);
  const inner = useRef<HTMLDivElement>(null);
  const veil = useRef<HTMLDivElement>(null);
  const chart = useRef<HTMLDivElement>(null);
  const dot = useRef<SVGCircleElement>(null);
  const line = useRef<SVGLineElement>(null);
  const number = useRef<HTMLElement>(null);
  const closeButton = useRef<HTMLButtonElement>(null);
  const open = useRef<Spring | null>(null);
  const place = useRef<Spring | null>(null);
  const swell = useRef<Spring | null>(null);
  const done = useRef(onClosed);
  const drag = useRef<{ id: number; scrub: boolean; y: number; lastY: number; at: number; speed: number } | null>(null);
  const [width, setWidth] = useState(0);
  /** The card is taller than the screen (a phone held sideways): it scrolls instead of following the finger. */
  const [scrolls, setScrolls] = useState(false);

  const points = useMemo(() => weeklyPoints(strength), [strength]);
  const curve = useMemo(() => curveThrough(points), [points]);
  const [picked, setPicked] = useState(points.length - 1);

  useEffect(() => {
    done.current = onClosed;
  }, [onClosed]);

  const close = useCallback((speed?: number) => open.current?.go(0, speed), []);
  useDialog(card, () => close());
  useEffect(() => closeButton.current?.focus({ preventScroll: true }), []); // after useDialog has noted the opener

  const room = Math.max(4, curve.high - curve.low);
  const x = useCallback((weeks: number) => PAD + (curve.span ? weeks / curve.span : 0.5) * (width - 2 * PAD), [curve, width]);
  const y = useCallback((kg: number) => HEIGHT - 28 - ((kg - curve.low) / room) * (HEIGHT - 62), [curve, room]);

  // The card grows from the tile's place to the bottom of the screen. `p` is 0 (tile) to 1 (open).
  useLayoutEffect(() => {
    const el = card.current;
    if (!el || !inner.current) return;
    const wide = Math.min(window.innerWidth, 480);
    const left = (window.innerWidth - wide) / 2;
    inner.current.style.width = `${wide}px`;
    const most = window.innerHeight * 0.94;
    const tooTall = inner.current.offsetHeight > most;
    const tall = Math.min(inner.current.offsetHeight, most);
    const spare = tooTall ? 0 : 60; // px below the screen, for the bounce
    setScrolls(tooTall);
    const top = window.innerHeight - tall;
    const mix = (a: number, b: number, p: number) => a + (b - a) * p;
    setWidth(wide - 40);
    const spring = createSpring(0, (p) => {
      const shown = clamp(p, 0, 1);
      el.style.left = `${mix(from.left, left, p)}px`;
      el.style.top = `${mix(from.top, top, p)}px`;
      el.style.width = `${Math.max(40, mix(from.width, wide, p))}px`;
      el.style.height = `${Math.max(40, mix(from.height, tall + spare, p))}px`;
      if (inner.current) inner.current.style.opacity = String(clamp(p * 1.6 - 0.4, 0, 1));
      if (veil.current) veil.current.style.opacity = String(shown * 0.7);
      onMove(shown);
      if (spring && spring.goal === 0 && p < 0.02) {
        spring.stop();
        done.current();
      }
    }, 260, 27);
    open.current = spring;
    spring.go(1);
    return () => {
      spring.stop();
      onMove(0);
    };
  }, [from, onMove]);

  useEffect(() => {
    if (!width) return;
    const put = (weeks: number) => {
      const at = clamp(weeks, 0, curve.span);
      const px = String(x(at));
      const py = String(y(curve.at(at)));
      dot.current?.setAttribute("cx", px);
      dot.current?.setAttribute("cy", py);
      line.current?.setAttribute("x1", px);
      line.current?.setAttribute("x2", px);
      line.current?.setAttribute("y1", py);
    };
    const move = createSpring(curve.span, put, 420, 36);
    const grow = createSpring(1, (s) => {
      dot.current?.setAttribute("r", String(7 * s));
      if (number.current) number.current.style.transform = `scale(${1 + (s - 1) * 0.1})`;
    });
    place.current = move;
    swell.current = grow;
    put(curve.span);
    return () => {
      move.stop();
      grow.stop();
    };
  }, [curve, width, x, y]);

  const nearest = (weeks: number) => points.reduce((best, p, i) => (Math.abs(p.week - weeks) < Math.abs(points[best].week - weeks) ? i : best), 0);
  const pick = (i: number) => {
    setPicked(i);
    place.current?.go(points[i].week);
  };
  const scrub = (clientX: number) => {
    const box = chart.current?.getBoundingClientRect();
    if (!box || !curve.span) return;
    const weeks = clamp(((clientX - box.left - PAD) / (box.width - 2 * PAD)) * curve.span, 0, curve.span);
    place.current?.go(weeks);
    setPicked(nearest(weeks));
  };

  function down(e: React.PointerEvent<HTMLElement>) {
    if (drag.current || e.button > 0 || (e.target as HTMLElement).closest("button, a")) return;
    const onChart = !!chart.current?.contains(e.target as Node) && points.length > 1;
    if (scrolls && !onChart) return;
    e.currentTarget.setPointerCapture(e.pointerId);
    drag.current = { id: e.pointerId, scrub: onChart, y: e.clientY, lastY: e.clientY, at: e.timeStamp, speed: 0 };
    if (onChart) {
      swell.current?.go(1.9);
      scrub(e.clientX);
    }
  }
  function move(e: React.PointerEvent<HTMLElement>) {
    const d = drag.current;
    if (!d || d.id !== e.pointerId) return;
    if (d.scrub) return scrub(e.clientX);
    d.speed = (e.clientY - d.lastY) / Math.max(1, e.timeStamp - d.at);
    d.lastY = e.clientY;
    d.at = e.timeStamp;
    const pulled = e.clientY - d.y;
    // Under the finger exactly; upwards it only gives a little.
    open.current?.jump(1 - (pulled > 0 ? pulled : pulled * 0.12) / window.innerHeight);
  }
  function up(e: React.PointerEvent<HTMLElement>) {
    const d = drag.current;
    if (!d || d.id !== e.pointerId) return;
    drag.current = null;
    if (d.scrub) {
      swell.current?.go(1);
      place.current?.go(points[picked].week);
    } else if (e.type !== "pointercancel" && (1 - (open.current?.x ?? 1) > 0.15 || d.speed > 0.5)) close(-Math.max(0, d.speed) * 2);
    else open.current?.go(1);
  }

  const ago = Math.floor(daysBetween(points[picked].start, today) / 7);
  const when = ago <= 0 ? t("home.thisWeek") : ago === 1 ? t("home.lastWeek") : fill(t("home.weeksAgo"), { n: ago });
  const kg = oneDecimal(points[picked].kg);
  const path = width ? curve.path(x, y) : "";

  return (
    <div className="fixed inset-0 z-50">
      <div ref={veil} aria-hidden className="absolute inset-0 bg-black opacity-0" onClick={() => close()} />
      <section
        ref={card}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        onPointerDown={down}
        onPointerMove={move}
        onPointerUp={up}
        onPointerCancel={up}
        className={`absolute select-none rounded-[24px] bg-smoke ${scrolls ? "touch-pan-y overflow-y-auto overflow-x-hidden" : "touch-none overflow-hidden"}`}
      >
        <div ref={inner} className="flex flex-col px-5 pb-[max(24px,env(safe-area-inset-bottom))] pt-3 opacity-0">
          <span aria-hidden className="mx-auto mb-3 h-[5px] w-11 rounded-full bg-white/30" />
          <div className="flex items-center justify-between gap-3">
            <h2 id={titleId} className="m-0 min-w-0 truncate text-[26px] font-extrabold leading-[34px] tracking-[-0.6px]" style={{ fontStretch: "112%" }}>{strength.exercise_name}</h2>
            <button ref={closeButton} type="button" onClick={() => close()} className="h-11 flex-none !rounded-[22px] bg-key px-4 text-base font-semibold">{t("log.close")}</button>
          </div>
          <p className="mt-3">
            <strong ref={number} className="block origin-[0_70%] text-[72px] font-extrabold leading-[74px] tracking-[-2px] tabular-nums">
              {kg}<span className="text-2xl font-semibold tracking-normal"> kg</span>
            </strong>
            <span className="text-base leading-6 text-soft">{when}</span>
          </p>
          <div
            ref={chart}
            role={points.length > 1 ? "slider" : undefined}
            tabIndex={points.length > 1 ? 0 : undefined}
            aria-label={points.length > 1 ? t("home.weekSlider") : undefined}
            aria-valuemin={points.length > 1 ? 1 : undefined}
            aria-valuemax={points.length > 1 ? points.length : undefined}
            aria-valuenow={points.length > 1 ? picked + 1 : undefined}
            aria-valuetext={points.length > 1 ? `${when}, ${kg} kg` : undefined}
            onKeyDown={(e) => {
              const step = { ArrowRight: 1, ArrowUp: 1, ArrowLeft: -1, ArrowDown: -1 }[e.key];
              if (!step) return;
              e.preventDefault();
              pick(clamp(picked + step, 0, points.length - 1));
            }}
            className="mt-3 rounded-xl"
            style={{ height: HEIGHT }}
          >
            {width ? (
              <svg width={width} height={HEIGHT} aria-hidden className="block overflow-visible">
                <defs>
                  <linearGradient id={`${titleId}-fade`} x1="0" y1="0" x2="0" y2="1">
                    <stop stopColor="#FF4A26" stopOpacity=".45" />
                    <stop offset="1" stopColor="#FF4A26" stopOpacity="0" />
                  </linearGradient>
                </defs>
                {points.length > 1 ? (
                  <>
                    <path d={`${path} V${HEIGHT} H${x(0)} Z`} fill={`url(#${titleId}-fade)`} />
                    <path d={path} fill="none" stroke="#FF4A26" strokeWidth={3.5} strokeLinecap="round" />
                    <line ref={line} y2={HEIGHT} stroke="#fff" strokeOpacity=".35" strokeWidth={2} />
                  </>
                ) : null}
                <circle ref={dot} r={7} fill="#fff" />
              </svg>
            ) : null}
          </div>
          <p className="mt-3 text-[15px] leading-5 text-soft">{points.length > 1 ? `${t("home.slideLine")} ` : ""}{t("home.estimate")}</p>
          <Link href="/strength#progress" draggable={false} className="touch-grow mt-4 flex min-h-[52px] items-center justify-center !rounded-[26px] bg-key pt-[3px] text-lg font-bold">{t("home.allStrength")}</Link>
        </div>
      </section>
    </div>
  );
}
