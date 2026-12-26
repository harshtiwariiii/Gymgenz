"use client";

import { useEffect, useRef } from "react";
import { useI18n } from "@/lib/i18n";
import { createSpring, type Spring } from "@/lib/spring";
import { clampWeight, MAX_WEIGHT_KG, plainKg } from "@/lib/strength";

/** Pixels between two marks, and marks drawn (enough for the 480 px column). */
const GAP = 46;
const MARKS = 13;
const BASE = 56;
const EDGE = 0.3;

type Drag = { id: number; x: number; from: number; lastX: number; at: number; speed: number; moved: boolean };

/**
 * Slide the weight: one mark is one step (2.5 kg, or 1 kg for dumbbells and kettlebells).
 * It follows the finger, rolls on after a flick and settles on a mark. `value` can also
 * change from outside (− and + buttons, typing); the ruler rolls to it.
 */
export function WeightRuler({ value, step, disabled, onChange }: { value: number; step: number; disabled?: boolean; onChange: (kg: number) => void }) {
  const { t } = useI18n();
  const box = useRef<HTMLDivElement>(null);
  const svg = useRef<SVGSVGElement>(null);
  const roll = useRef<Spring | null>(null);
  const lift = useRef<Spring | null>(null);
  const drag = useRef<Drag | null>(null);
  /** The finger or its momentum is choosing the weight; otherwise `value` leads. */
  const leading = useRef(false);
  const now = useRef(value);
  const change = useRef(onChange);
  const startAt = useRef(value);
  const last = Math.floor(MAX_WEIGHT_KG / step);

  useEffect(() => {
    change.current = onChange;
  }, [onChange]);

  useEffect(() => {
    const el = box.current;
    const marks = Array.from(svg.current?.children ?? []);
    if (!el) return;
    let width = el.clientWidth;
    const draw = () => {
      if (!roll.current || !lift.current) return;
      const p = roll.current.x;
      const first = Math.round(p) - (MARKS - 1) / 2;
      marks.forEach((mark, k) => {
        const i = first + k;
        const [line, text] = Array.from(mark.children);
        const shown = i >= 0 && i <= last;
        mark.setAttribute("visibility", shown ? "visible" : "hidden");
        if (!shown) return;
        const near = Math.max(0, 1 - Math.abs(i - p) / 2.4);
        const height = 20 + near * near * 26 * (lift.current?.x ?? 1);
        mark.setAttribute("transform", `translate(${width / 2 + (i - p) * GAP} 0)`);
        line.setAttribute("y", String(BASE - height));
        line.setAttribute("height", String(height));
        line.setAttribute("x", String(-1.5 - near));
        line.setAttribute("width", String(3 + near * 2));
        line.setAttribute("fill", near > 0.8 ? "#FF4A26" : "#8B8E97");
        text.textContent = i % 2 ? "" : plainKg(i * step);
        text.setAttribute("font-size", String(14 + near * 4));
      });
    };
    const chosen = () => {
      draw();
      if (!leading.current || !roll.current) return;
      const kg = clampWeight(Math.min(last, Math.max(0, Math.round(roll.current.x))) * step);
      if (kg !== now.current) {
        now.current = kg;
        change.current(kg);
      }
      if (!drag.current && roll.current.x === roll.current.goal) leading.current = false;
    };
    roll.current = createSpring(startAt.current / step, chosen, 190, 25);
    lift.current = createSpring(1, draw);
    draw();
    const watch = new ResizeObserver(() => {
      width = el.clientWidth;
      draw();
    });
    watch.observe(el);
    // A tap or key elsewhere while it still rolls (say, on "Set done"): settle at once, so
    // the weight on screen is the one that is used.
    const settle = (event: Event) => {
      if (!leading.current || drag.current || !roll.current || el.contains(event.target as Node)) return;
      roll.current.jump(roll.current.goal);
    };
    window.addEventListener("pointerdown", settle, true);
    window.addEventListener("keydown", settle, true);
    return () => {
      roll.current?.stop();
      lift.current?.stop();
      watch.disconnect();
      window.removeEventListener("pointerdown", settle, true);
      window.removeEventListener("keydown", settle, true);
    };
  }, [last, step]);

  useEffect(() => {
    startAt.current = value;
    if (value === now.current) return;
    now.current = value;
    leading.current = false;
    drag.current = null;
    roll.current?.go(value / step);
  }, [value, step]);

  function down(e: React.PointerEvent<HTMLDivElement>) {
    if (disabled || drag.current || e.button > 0 || !roll.current) return;
    e.currentTarget.setPointerCapture(e.pointerId);
    const from = roll.current.x;
    drag.current = { id: e.pointerId, x: e.clientX, from, lastX: e.clientX, at: e.timeStamp, speed: 0, moved: false };
    roll.current.stop();
    lift.current?.go(1.35);
  }
  function move(e: React.PointerEvent<HTMLDivElement>) {
    const d = drag.current;
    if (!d || d.id !== e.pointerId) return;
    if (!d.moved && Math.abs(e.clientX - d.x) < 4) return;
    d.moved = true;
    leading.current = true;
    d.speed = d.speed * 0.4 + ((e.clientX - d.lastX) / Math.max(1, e.timeStamp - d.at)) * 0.6;
    d.lastX = e.clientX;
    d.at = e.timeStamp;
    const p = d.from - (e.clientX - d.x) / GAP;
    roll.current?.jump(p < 0 ? p * EDGE : p > last ? last + (p - last) * EDGE : p); // gives a little past the ends
  }
  function up(e: React.PointerEvent<HTMLDivElement>) {
    const d = drag.current;
    const r = roll.current;
    if (!d || d.id !== e.pointerId || !r) return;
    drag.current = null;
    lift.current?.go(1);
    const to = (p: number) => Math.min(last, Math.max(0, Math.round(p)));
    if (d.moved) {
      const speed = e.timeStamp - d.at > 80 || e.type === "pointercancel" ? 0 : d.speed;
      r.go(to(r.x - (speed * 230) / GAP), (-speed * 1000) / GAP);
      return;
    }
    // A tap on a mark goes there; a tap in the middle, or a scroll that began here, changes nothing.
    const box = e.currentTarget.getBoundingClientRect();
    const marks = (e.clientX - box.left - box.width / 2) / GAP;
    if (e.type === "pointercancel" || Math.abs(marks) < 0.5) {
      r.go(leading.current ? to(r.x) : now.current / step);
      return;
    }
    leading.current = true;
    r.go(to(r.x + marks));
  }

  return (
    <div
      ref={box}
      role="slider"
      tabIndex={disabled ? -1 : 0}
      aria-label={t("log.ruler")}
      aria-disabled={disabled || undefined}
      aria-valuemin={0}
      aria-valuemax={MAX_WEIGHT_KG}
      aria-valuenow={value}
      aria-valuetext={`${plainKg(value)} kg`}
      onPointerDown={down}
      onPointerMove={move}
      onPointerUp={up}
      onPointerCancel={up}
      onKeyDown={(e) => {
        const by = { ArrowRight: 1, ArrowUp: 1, ArrowLeft: -1, ArrowDown: -1, PageUp: 4, PageDown: -4 }[e.key];
        if (!by || disabled) return;
        e.preventDefault();
        onChange(clampWeight(value + by * step));
      }}
      className={`-mx-4 h-[78px] cursor-grab touch-pan-y select-none overflow-hidden active:cursor-grabbing min-[380px]:-mx-[22px] [mask-image:linear-gradient(90deg,transparent,#000_18%,#000_82%,transparent)] ${disabled ? "opacity-40" : ""}`}
    >
      <svg ref={svg} width="100%" height="78" aria-hidden className="block">
        {Array.from({ length: MARKS }, (_, i) => (
          <g key={i}>
            <rect rx="2" />
            <text y={74} textAnchor="middle" fill="#C3C6CE" fontWeight={600} />
          </g>
        ))}
      </svg>
    </div>
  );
}
