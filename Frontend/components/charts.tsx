"use client";

/**
 * Charts for the training pages, as inline SVG (no chart library).
 *
 * Rules they follow: one y-axis; 2px lines; markers 8px+ with a 2px ring in the
 * card colour; hairline solid gridlines; dashed reference lines (target, limits)
 * in the secondary ink with their name and number; text in text colours, never the
 * series colour; a crosshair tooltip that keyboard arrows drive too; and every chart
 * sits beside a table or list with the same numbers, so hover is never the only way
 * to read a value. Colours were checked with the data-viz validator on the card
 * colour #18181C: the blue/orange pair (categorical) and the ember ramp (ordinal) pass.
 */

import { useEffect, useMemo, useRef, useState } from "react";
import { AlertTriangle, ArrowDownRight, ArrowUpRight, CheckCircle2, CircleArrowUp, Minus } from "lucide-react";
import { cn } from "@/components/ui";
import { useTr } from "@/lib/hindi";

export const VIZ = {
  surface: "#18181C",
  grid: "#2A2A31",
  axis: "#3B3B44",
  ink: "#ffffff",
  muted: "#ABAEB8",
  accent: "#FF4A26",
  context: "#7E7E89",
  series1: "#338ced",
  series2: "#e76624",
  ramp: ["#8a2a18", "#b83a20", "#ea4a29", "#ff8a70"],
  empty: "#26262C",
  good: "#0aac23",
  warning: "#fbb315",
  upGood: "#53c556",
};

function useWidth<T extends HTMLElement>(fallback = 320) {
  const ref = useRef<T>(null);
  const [width, setWidth] = useState(fallback);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const update = () => setWidth(Math.max(200, Math.round(el.getBoundingClientRect().width)));
    update();
    const observer = new ResizeObserver(update);
    observer.observe(el);
    return () => observer.disconnect();
  }, []);
  return [ref, width] as const;
}

const fmt = (v: number, digits = 1) => v.toLocaleString("en-IN", { maximumFractionDigits: digits });

function niceTicks(lo: number, hi: number, count = 3): number[] {
  const span = hi - lo || 1;
  const raw = span / count;
  const mag = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => s >= raw) ?? raw;
  const ticks: number[] = [];
  for (let v = Math.ceil(lo / step) * step; v <= hi + 1e-9; v += step) ticks.push(Number(v.toFixed(6)));
  return ticks;
}

// --- Trend chart: a line, optional context dots, optional target -----------------

export type TrendPoint = {
  x: number; // position on the time axis, e.g. days since 1970
  label: string; // shown under the axis
  title?: string; // tooltip heading (defaults to the label)
  line: number | null;
  dot?: number | null;
  rows?: [string, string][]; // extra tooltip rows: [value, name]
};

export function TrendChart({
  points,
  unit,
  ariaLabel,
  lineName,
  dotName,
  reference,
  height = 180,
}: {
  points: TrendPoint[];
  unit: string;
  ariaLabel: string;
  lineName: string;
  dotName?: string;
  reference?: { value: number; label: string } | null;
  height?: number;
}) {
  const [wrap, width] = useWidth<HTMLDivElement>();
  const [active, setActive] = useState<number | null>(null);
  const pad = { top: 14, right: 58, bottom: 24, left: 40 };

  const geo = useMemo(() => {
    const values = points.flatMap((p) => [p.line, p.dot ?? null]).filter((v): v is number => v !== null);
    if (reference) values.push(reference.value);
    if (values.length === 0) return null;
    const min = Math.min(...values);
    const max = Math.max(...values);
    const span = max - min || Math.max(1, Math.abs(max) * 0.05);
    const lo = min - span * 0.12;
    const hi = max + span * 0.12;
    const xs = points.map((p) => p.x);
    const x0 = Math.min(...xs);
    const x1 = Math.max(...xs);
    const plotW = width - pad.left - pad.right;
    const plotH = height - pad.top - pad.bottom;
    const x = (v: number) => pad.left + (x1 === x0 ? plotW / 2 : ((v - x0) / (x1 - x0)) * plotW);
    const y = (v: number) => pad.top + (1 - (v - lo) / (hi - lo)) * plotH;
    return { x, y, ticks: niceTicks(lo, hi, Math.max(3, Math.round(plotH / 36))), lo, hi };
  }, [points, reference, width, height, pad.left, pad.right, pad.top, pad.bottom]);

  if (!geo || points.length === 0) return null;
  const { x, y, ticks } = geo;
  const linePts = points.map((p, i) => ({ p, i })).filter(({ p }) => p.line !== null);
  const path = linePts.map(({ p }, k) => `${k === 0 ? "M" : "L"}${x(p.x).toFixed(1)} ${y(p.line as number).toFixed(1)}`).join(" ");
  const last = linePts[linePts.length - 1];
  const a = active !== null ? points[active] : null;

  function nearest(clientX: number, rect: DOMRect) {
    const px = clientX - rect.left;
    let best = 0;
    points.forEach((p, i) => {
      if (Math.abs(x(p.x) - px) < Math.abs(x(points[best].x) - px)) best = i;
    });
    return best;
  }

  const tipLeft = a ? Math.min(Math.max(x(a.x) - 90, 0), width - 180) : 0;
  return (
    <div ref={wrap} className="relative">
      {dotName || reference ? (
        <div className="mb-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted">
          {dotName ? (
            <span className="inline-flex items-center gap-1.5">
              <svg width="10" height="10" aria-hidden><circle cx="5" cy="5" r="4" fill={VIZ.context} /></svg>
              {dotName}
            </span>
          ) : null}
          <span className="inline-flex items-center gap-1.5">
            <svg width="16" height="10" aria-hidden><line x1="1" x2="15" y1="5" y2="5" stroke={VIZ.accent} strokeWidth="2" strokeLinecap="round" /></svg>
            {lineName}
          </span>
          {reference ? (
            <span className="inline-flex items-center gap-1.5">
              <svg width="16" height="10" aria-hidden><line x1="1" x2="15" y1="5" y2="5" stroke={VIZ.muted} strokeWidth="1.5" strokeDasharray="4 3" /></svg>
              {reference.label}
            </span>
          ) : null}
        </div>
      ) : null}
      <svg
        width={width}
        height={height}
        className="block touch-pan-y select-none outline-none focus-visible:ring-2 focus-visible:ring-ember/60"
        role="img"
        aria-label={ariaLabel}
        tabIndex={0}
        onPointerMove={(e) => setActive(nearest(e.clientX, e.currentTarget.getBoundingClientRect()))}
        onPointerLeave={() => setActive(null)}
        onFocus={() => setActive(points.length - 1)}
        onBlur={() => setActive(null)}
        onKeyDown={(e) => {
          if (e.key === "ArrowLeft") setActive((i) => Math.max(0, (i ?? points.length) - 1));
          else if (e.key === "ArrowRight") setActive((i) => Math.min(points.length - 1, (i ?? -1) + 1));
          else if (e.key === "Escape") setActive(null);
          else return;
          e.preventDefault();
        }}
      >
        {ticks.map((t) => (
          <g key={t}>
            <line x1={pad.left} x2={width - pad.right} y1={y(t)} y2={y(t)} stroke={VIZ.grid} strokeWidth={1} />
            <text x={pad.left - 6} y={y(t) + 3.5} fontSize={10} fill={VIZ.muted} textAnchor="end" style={{ fontVariantNumeric: "tabular-nums" }}>{fmt(t)}</text>
          </g>
        ))}
        {reference ? (
          <g>
            <line x1={pad.left} x2={width - pad.right} y1={y(reference.value)} y2={y(reference.value)} stroke={VIZ.muted} strokeWidth={1.5} strokeDasharray="6 4" />
            <text x={width - pad.right + 6} y={y(reference.value) + 3.5} fontSize={10} fill={VIZ.muted}>{`${fmt(reference.value)} ${unit}`}</text>
          </g>
        ) : null}
        {dotName
          ? points.map((p) => (p.dot != null ? <circle key={`d${p.x}`} cx={x(p.x)} cy={y(p.dot)} r={4} fill={VIZ.context} stroke={VIZ.surface} strokeWidth={2} /> : null))
          : null}
        <path d={path} fill="none" stroke={VIZ.accent} strokeWidth={2} strokeLinejoin="round" strokeLinecap="round" />
        {!dotName
          ? linePts.map(({ p }) => <circle key={`l${p.x}`} cx={x(p.x)} cy={y(p.line as number)} r={4} fill={VIZ.accent} stroke={VIZ.surface} strokeWidth={2} />)
          : last
            ? <circle cx={x(last.p.x)} cy={y(last.p.line as number)} r={4} fill={VIZ.accent} stroke={VIZ.surface} strokeWidth={2} />
            : null}
        {last ? (
          <text x={x(last.p.x) + 8} y={y(last.p.line as number) + 4} fontSize={11} fontWeight={600} fill={VIZ.ink}>{`${fmt(last.p.line as number)} ${unit}`}</text>
        ) : null}
        <text x={pad.left} y={height - 6} fontSize={10} fill={VIZ.muted}>{points[0].label}</text>
        {points.length > 1 ? <text x={width - pad.right} y={height - 6} fontSize={10} fill={VIZ.muted} textAnchor="end">{points[points.length - 1].label}</text> : null}
        {a ? (
          <g pointerEvents="none">
            <line x1={x(a.x)} x2={x(a.x)} y1={pad.top} y2={height - pad.bottom} stroke={VIZ.muted} strokeWidth={1} />
            {a.dot != null ? <circle cx={x(a.x)} cy={y(a.dot)} r={5} fill={VIZ.context} stroke={VIZ.ink} strokeWidth={1.5} /> : null}
            {a.line != null ? <circle cx={x(a.x)} cy={y(a.line)} r={5} fill={VIZ.accent} stroke={VIZ.ink} strokeWidth={1.5} /> : null}
          </g>
        ) : null}
      </svg>
      {a ? (
        <div className="pointer-events-none absolute z-10 w-[180px] rounded-lg border border-border bg-raised px-3 py-2 text-xs" style={{ left: tipLeft, top: dotName || reference ? 28 : 0 }} aria-live="polite">
          <div className="text-muted">{a.title ?? a.label}</div>
          {a.line != null ? <TipRow value={`${fmt(a.line)} ${unit}`} name={lineName} kind="line" /> : null}
          {dotName && a.dot != null ? <TipRow value={`${fmt(a.dot)} ${unit}`} name={dotName} kind="dot" /> : null}
          {a.rows?.map(([value, name]) => <TipRow key={name} value={value} name={name} />)}
        </div>
      ) : null}
    </div>
  );
}

function TipRow({ value, name, kind }: { value: string; name: string; kind?: "line" | "dot" }) {
  return (
    <div className="mt-1 flex items-center gap-2">
      {kind === "line" ? <svg width="12" height="8" aria-hidden><line x1="1" x2="11" y1="4" y2="4" stroke={VIZ.accent} strokeWidth="2" strokeLinecap="round" /></svg> : null}
      {kind === "dot" ? <svg width="12" height="8" aria-hidden><circle cx="6" cy="4" r="3.5" fill={VIZ.context} /></svg> : null}
      <span className="font-semibold text-ink">{value}</span>
      <span className="truncate text-muted">{name}</span>
    </div>
  );
}

// --- Calendar heatmap: training days, more sets = brighter -----------------------

const BUCKETS = [
  { min: 1, label: "1–6 sets" },
  { min: 7, label: "7–12 sets" },
  { min: 13, label: "13–20 sets" },
  { min: 21, label: "21+ sets" },
];
const bucketColor = (sets: number) => {
  if (sets <= 0) return VIZ.empty;
  let i = 0;
  BUCKETS.forEach((b, k) => { if (sets >= b.min) i = k; });
  return VIZ.ramp[i];
};
const iso = (d: Date) => d.toISOString().slice(0, 10);
const parseDay = (s: string) => new Date(`${s}T00:00:00Z`);
/** Short month or weekday name in the language the page is showing. */
const calendarName = (day: Date, part: "month" | "weekday") =>
  day.toLocaleDateString(document.documentElement.lang === "hi" ? "hi-IN" : "en-US", { [part]: "short", timeZone: "UTC" });
const MONDAY = Date.UTC(2024, 0, 1);
const DAYS = [0, 1, 2, 3, 4, 5, 6].map((i) => new Date(MONDAY + i * 86400000));

export function CalendarHeatmap({ from, today, days, ariaLabel }: { from: string; today: string; days: { day: string; sets: number }[]; ariaLabel: string }) {
  const tr = useTr();
  const [wrap, width] = useWidth<HTMLDivElement>();
  const [active, setActive] = useState<string | null>(null);
  const byDay = useMemo(() => new Map(days.map((d) => [d.day, d.sets])), [days]);
  const start = parseDay(from);
  const end = parseDay(today);
  const weeks = Math.floor((end.getTime() - start.getTime()) / (7 * 86400000)) + 1;
  const labelW = 26;
  const gap = 2;
  const cell = Math.max(6, Math.min(16, Math.floor((width - labelW) / weeks) - gap));
  const step = cell + gap;
  const top = 16;
  const svgW = labelW + weeks * step;
  const svgH = top + 7 * step;
  const cellAt = (dayIso: string) => {
    const offset = Math.round((parseDay(dayIso).getTime() - start.getTime()) / 86400000);
    return { col: Math.floor(offset / 7), row: offset % 7 };
  };
  const cells: { day: string; col: number; row: number; sets: number }[] = [];
  const months: { col: number; text: string }[] = [];
  for (let c = 0; c < weeks; c++) {
    for (let r = 0; r < 7; r++) {
      const d = new Date(start.getTime() + (c * 7 + r) * 86400000);
      if (d > end) continue;
      const key = iso(d);
      cells.push({ day: key, col: c, row: r, sets: byDay.get(key) ?? 0 });
      if (r === 0 && (c === 0 || d.getUTCDate() <= 7)) months.push({ col: c, text: calendarName(d, "month") });
    }
  }
  if (months.length > 1 && months[1].col - months[0].col < 3) months.shift(); // two names would overlap
  const move = (deltaDays: number) => {
    const base = parseDay(active ?? today);
    const next = new Date(base.getTime() + deltaDays * 86400000);
    if (next >= start && next <= end) setActive(iso(next));
  };
  const a = active ? cellAt(active) : null;
  const activeSets = active ? byDay.get(active) ?? 0 : 0;
  const activeDate = active ? parseDay(active) : null;

  return (
    <div ref={wrap} className="relative">
      <svg
        width={Math.min(svgW, width)}
        height={svgH}
        viewBox={`0 0 ${svgW} ${svgH}`}
        className="block outline-none focus-visible:ring-2 focus-visible:ring-ember/60"
        role="img"
        aria-label={ariaLabel}
        tabIndex={0}
        onPointerLeave={() => setActive(null)}
        onFocus={() => setActive(today)}
        onBlur={() => setActive(null)}
        onKeyDown={(e) => {
          const delta = { ArrowLeft: -7, ArrowRight: 7, ArrowUp: -1, ArrowDown: 1 }[e.key];
          if (delta) {
            e.preventDefault();
            move(delta);
          }
        }}
      >
        {months.map((m) => {
          const nearEnd = labelW + m.col * step + 24 > svgW; // keep the last month's name inside the chart
          return <text key={`${m.col}${m.text}`} x={nearEnd ? svgW : labelW + m.col * step} y={10} fontSize={10} fill={VIZ.muted} textAnchor={nearEnd ? "end" : "start"}>{m.text}</text>;
        })}
        {[0, 2, 4].map((r) => <text key={r} x={0} y={top + r * step + cell - 1} fontSize={9} fill={VIZ.muted}>{calendarName(DAYS[r], "weekday")}</text>)}
        {cells.map((c) => (
          <rect
            key={c.day}
            x={labelW + c.col * step}
            y={top + c.row * step}
            width={cell}
            height={cell}
            rx={2}
            fill={bucketColor(c.sets)}
            onPointerEnter={() => setActive(c.day)}
          />
        ))}
        {a ? <rect x={labelW + a.col * step - 1} y={top + a.row * step - 1} width={cell + 2} height={cell + 2} rx={3} fill="none" stroke={VIZ.ink} strokeWidth={1.5} pointerEvents="none" /> : null}
      </svg>
      {a && activeDate ? (
        <div
          className="pointer-events-none absolute z-10 rounded-lg border border-border bg-raised px-3 py-2 text-xs"
          style={{ left: Math.min(Math.max(labelW + a.col * step - 60, 0), Math.max(0, Math.min(svgW, width) - 130)), top: top + a.row * step + cell + 6 }}
          aria-live="polite"
        >
          <span className="font-semibold text-ink">{activeSets ? tr("{n} sets", { n: activeSets }) : tr("Rest day")}</span>{" "}
          <span className="text-muted">{calendarName(activeDate, "weekday")} {activeDate.getUTCDate()} {calendarName(activeDate, "month")}</span>
        </div>
      ) : null}
      <div className="mt-2 flex items-center gap-1.5 text-xs text-muted">
        <span>{tr("Rest")}</span>
        <span className="h-3 w-3 rounded-[2px]" style={{ background: VIZ.empty }} aria-hidden />
        {BUCKETS.map((b, i) => <span key={b.label} className="h-3 w-3 rounded-[2px]" style={{ background: VIZ.ramp[i] }} title={b.label} aria-hidden />)}
        <span>{tr("More sets")}</span>
        <span className="sr-only">Colour steps: {BUCKETS.map((b) => b.label).join(", ")}</span>
      </div>
    </div>
  );
}

// --- Meter list: weekly hard sets per muscle against the target band -------------

export type MeterRow = { key: string; name: string; value: number; secondary: string; status: "low" | "good" | "high" | null };

const STATUS = {
  low: { icon: AlertTriangle, color: VIZ.warning, word: "Low" },
  good: { icon: CheckCircle2, color: VIZ.good, word: "In range" },
  high: { icon: CircleArrowUp, color: VIZ.muted, word: "High" },
};

export function MeterList({ rows, target, unit }: { rows: MeterRow[]; target: [number, number]; unit: string }) {
  const tr = useTr();
  const max = Math.max(target[1] + 5, ...rows.map((r) => r.value));
  const pct = (v: number) => `${(v / max) * 100}%`;
  return (
    <div>
      <div className="mb-2 flex items-center gap-1.5 text-xs text-muted">
        <svg width="16" height="10" aria-hidden><line x1="1" x2="15" y1="5" y2="5" stroke={VIZ.muted} strokeWidth="1.5" strokeDasharray="4 3" /></svg>
        {tr("Target")} {target[0]}–{target[1]} {unit}
      </div>
      <ul className="space-y-2.5">
        {rows.map((r) => {
          const s = r.status ? STATUS[r.status] : null;
          return (
            <li key={r.key} className="grid grid-cols-[1fr_auto_auto] items-center gap-x-3 gap-y-1 sm:grid-cols-[8rem_1fr_3rem_5.5rem]">
              <div className="min-w-0">
                <div className="truncate text-sm font-semibold text-ink">{r.name}</div>
                <div className="text-xs text-muted">{r.secondary}</div>
              </div>
              <div className="relative col-span-3 row-start-2 h-2 rounded-full bg-white/[0.06] sm:col-span-1 sm:row-start-auto" aria-hidden>
                <div className="absolute inset-y-[-4px] border-x-[1.5px] border-dashed border-zinc-400/70 bg-ember/[0.07]" style={{ left: pct(target[0]), width: pct(target[1] - target[0]) }} />
                {r.value > 0 ? <div className="absolute inset-y-0 left-0 rounded-r-[4px]" style={{ width: pct(r.value), background: VIZ.accent }} /> : null}
              </div>
              <div className="text-right text-sm font-semibold text-ink" style={{ fontVariantNumeric: "tabular-nums" }}>{fmt(r.value)}</div>
              <div className="flex items-center gap-1 text-xs text-zinc-300">
                {s ? <><s.icon size={14} color={s.color} aria-hidden />{tr(s.word)}</> : <span className="text-muted">—</span>}
              </div>
            </li>
          );
        })}
      </ul>
    </div>
  );
}

// --- Split bar: one whole in two parts, figures beside it -------------------------

export function SplitBar({ parts }: { parts: { name: string; value: number; color: string }[] }) {
  const total = parts.reduce((s, p) => s + p.value, 0);
  return (
    <div>
      <div className="flex h-2 gap-[2px]" role="img" aria-label={parts.map((p) => `${p.name} ${p.value}`).join(", ")}>
        {parts.filter((p) => p.value > 0).map((p) => (
          <div key={p.name} className="h-full rounded-full" style={{ width: `${(p.value / (total || 1)) * 100}%`, background: p.color }} />
        ))}
      </div>
      <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted">
        {parts.map((p) => (
          <span key={p.name} className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-sm" style={{ background: p.color }} aria-hidden />
            {p.name} <span className="font-semibold text-ink">{p.value}</span>
          </span>
        ))}
      </div>
    </div>
  );
}

// --- Stat tile ---------------------------------------------------------------------

export function StatTile({ label, value, delta, sub }: { label: string; value: string; delta?: { text: string; tone: "good" | "bad" | "neutral"; dir: "up" | "down" | "flat" } | null; sub?: string }) {
  const Icon = delta?.dir === "up" ? ArrowUpRight : delta?.dir === "down" ? ArrowDownRight : Minus;
  return (
    <div className="rounded-xl border border-border bg-panel p-4">
      <div className="text-xs font-medium text-muted">{label}</div>
      <div className="mt-1 text-2xl font-semibold tracking-tight text-ink">{value}</div>
      {delta ? (
        <div className={cn("mt-1 inline-flex items-center gap-1 text-xs font-semibold", delta.tone === "good" ? "text-[#53c556]" : delta.tone === "bad" ? "text-red-300" : "text-muted")}>
          <Icon size={13} aria-hidden />
          {delta.text}
        </div>
      ) : null}
      {sub ? <div className="mt-1 text-xs text-muted">{sub}</div> : null}
    </div>
  );
}

/** The table twin of a chart: closed by default, the same numbers without hover. */
export function TableToggle({ children, label = "Show the numbers" }: { children: React.ReactNode; label?: string }) {
  return (
    <details className="group mt-3">
      <summary className="cursor-pointer select-none text-xs font-semibold text-ember-text hover:text-ember">{label}</summary>
      <div className="mt-2">{children}</div>
    </details>
  );
}
