/**
 * Small single-series line chart (inline SVG, no chart library).
 * One series, so no legend; the latest value is labelled directly and every
 * point has a hover tooltip. The parent always shows the same numbers in a table.
 */
type Point = { label: string; value: number; tooltip: string };

export function LineChart({ points, unit, height = 120, ariaLabel }: { points: Point[]; unit: string; height?: number; ariaLabel: string }) {
  const width = 320;
  const pad = { top: 16, right: 48, bottom: 22, left: 8 };
  if (points.length === 0) return null;
  const values = points.map((p) => p.value);
  const min = Math.min(...values);
  const max = Math.max(...values);
  const span = max - min || Math.max(1, max * 0.1);
  const lo = min - span * 0.15;
  const hi = max + span * 0.15;
  const x = (i: number) => pad.left + (points.length === 1 ? (width - pad.left - pad.right) / 2 : (i / (points.length - 1)) * (width - pad.left - pad.right));
  const y = (v: number) => pad.top + (1 - (v - lo) / (hi - lo)) * (height - pad.top - pad.bottom);
  const path = points.map((p, i) => `${i === 0 ? "M" : "L"}${x(i).toFixed(1)} ${y(p.value).toFixed(1)}`).join(" ");
  const last = points[points.length - 1];
  return (
    <svg viewBox={`0 0 ${width} ${height}`} className="h-auto w-full" role="img" aria-label={ariaLabel}>
      <line x1={pad.left} x2={width - pad.right} y1={height - pad.bottom} y2={height - pad.bottom} stroke="#252a31" strokeWidth={1} />
      <path d={path} fill="none" stroke="#c4f04d" strokeWidth={2} strokeLinejoin="round" strokeLinecap="round" />
      {points.map((p, i) => (
        <g key={p.label}>
          <circle cx={x(i)} cy={y(p.value)} r={12} fill="transparent">
            <title>{p.tooltip}</title>
          </circle>
          <circle cx={x(i)} cy={y(p.value)} r={4} fill="#c4f04d" stroke="#0e1013" strokeWidth={2} pointerEvents="none" />
        </g>
      ))}
      <text x={x(points.length - 1) + 8} y={y(last.value) + 4} fontSize={11} fontWeight={600} fill="#f3f4f6">{`${last.value.toFixed(1)} ${unit}`}</text>
      <text x={pad.left} y={height - 6} fontSize={10} fill="#9ca3af">{points[0].label}</text>
      {points.length > 1 ? <text x={width - pad.right} y={height - 6} fontSize={10} fill="#9ca3af" textAnchor="end">{last.label}</text> : null}
    </svg>
  );
}
