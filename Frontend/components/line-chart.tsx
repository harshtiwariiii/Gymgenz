"use client";

import { TrendChart } from "@/components/charts";

/**
 * Small single-series line chart. One series, so no legend; the latest value is
 * labelled directly and a crosshair tooltip (pointer or arrow keys) reads any point.
 * The parent always shows the same numbers in a table.
 */
type Point = { label: string; value: number; tooltip?: string; rows?: [string, string][]; x?: number };

export function LineChart({ points, unit, height = 140, ariaLabel, name = "" }: { points: Point[]; unit: string; height?: number; ariaLabel: string; name?: string }) {
  if (points.length === 0) return null;
  return (
    <TrendChart
      ariaLabel={ariaLabel}
      unit={unit}
      height={height}
      lineName={name}
      points={points.map((p, i) => ({ x: p.x ?? i, label: p.label, title: p.tooltip, line: p.value, rows: p.rows }))}
    />
  );
}
