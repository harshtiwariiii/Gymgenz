"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { Plus, Trash2 } from "lucide-react";
import { api, del, post, put } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import type { BodySummary, MeasurementField, WeightGoal } from "@/lib/types";
import { num } from "@/lib/types";
import { Button, Card, Field, Input, Notice, Select, Table, errorText } from "@/components/ui";
import { memberQuery } from "@/components/member-picker";
import { StatTile, TrendChart } from "@/components/charts";
import { Note, SectionTitle, bodyKg, dayLabel, dayNumber, kg, signed, today } from "@/components/strength/common";
import { useTr } from "@/lib/hindi";

const FIELDS: { key: MeasurementField; label: string; hint: string }[] = [
  { key: "waist_cm", label: "Waist cm", hint: "at the belly button" },
  { key: "chest_cm", label: "Chest cm", hint: "under the armpits" },
  { key: "arm_cm", label: "Arm cm", hint: "flexed, widest point" },
  { key: "thigh_cm", label: "Thigh cm", hint: "widest point" },
];
const NAMES: Record<MeasurementField, string> = { waist_cm: "Waist", chest_cm: "Chest", arm_cm: "Arm", thigh_cm: "Thigh" };
const DAYS = [{ days: 30, label: "30 days" }, { days: 90, label: "90 days" }, { days: 180, label: "6 months" }, { days: 365, label: "1 year" }, { days: 3650, label: "All" }];
const GOALS: { value: WeightGoal | ""; label: string }[] = [
  { value: "gain", label: "Gain muscle (lean gain)" },
  { value: "lose", label: "Lose fat" },
  { value: "maintain", label: "Keep my weight" },
  { value: "", label: "No goal set" },
];

type Props = { memberId: string; version: number; onChanged: () => void; onError: (m: string) => void };

export function BodyTab({ memberId, version, onChanged, onError }: Props) {
  const tr = useTr();
  const { t } = useI18n();
  const [days, setDays] = useState(90);
  const [data, setData] = useState<BodySummary | null>(null);
  const [form, setForm] = useState({ logged_on: today(), weight_kg: "", waist_cm: "", chest_cm: "", arm_cm: "", thigh_cm: "" });
  const [goal, setGoal] = useState<WeightGoal | "">("");
  const [target, setTarget] = useState("");
  const [saved, setSaved] = useState("");
  const member = useMemo(() => (memberId ? { member_id: memberId } : {}), [memberId]);

  useEffect(() => {
    let live = true;
    api<BodySummary>(`/strength/body?days=${days}${memberQuery(memberId, "&")}`)
      .then((d) => {
        if (!live) return;
        setData(d);
        setGoal(d.goal ?? "");
        setTarget(d.target_weight_kg ? String(num(d.target_weight_kg)) : "");
      })
      .catch((e) => live && onError(errorText(e)));
    return () => {
      live = false;
    };
  }, [memberId, days, version, onError]);

  async function saveEntry(event: React.FormEvent) {
    event.preventDefault();
    const values = Object.fromEntries(Object.entries(form).filter(([k, v]) => k !== "logged_on" && v !== ""));
    try {
      await post("/strength/body", { ...member, logged_on: form.logged_on, ...values });
      setForm({ logged_on: form.logged_on, weight_kg: "", waist_cm: "", chest_cm: "", arm_cm: "", thigh_cm: "" });
      setSaved(tr("Saved for {day}.", { day: dayLabel(form.logged_on) }));
      onChanged();
    } catch (e) {
      onError(errorText(e));
    }
  }

  async function saveGoal() {
    try {
      const d = await put<BodySummary>("/strength/body/goal", { ...member, weight_goal: goal || null, target_weight_kg: target || null });
      setData(d);
      setSaved(tr("Goal saved."));
    } catch (e) {
      onError(errorText(e));
    }
  }

  const up = data?.goal === "gain" ? "good" : data?.goal === "lose" ? "bad" : "neutral";
  const tone = (v: number) => (v === 0 || up === "neutral" ? "neutral" : (v > 0) === (up === "good") ? "good" : "bad") as "good" | "bad" | "neutral";
  const delta = (v: string | null) => {
    if (v === null) return null;
    const n = num(v);
    const tn = tone(n);
    const text = n === 0 ? "steady" : tn === "good" ? "towards your goal" : tn === "bad" ? "away from your goal" : n > 0 ? "up" : "down";
    return { text: tr(text), tone: tn, dir: (n > 0 ? "up" : n < 0 ? "down" : "flat") as "up" | "down" | "flat" };
  };
  const hasEntry = Object.entries(form).some(([k, v]) => k !== "logged_on" && v !== "");

  return (
    <div>
      <Notice message={saved} />
      <div className="grid gap-4 lg:grid-cols-[1.4fr_1fr]">
        <Card className="p-4">
          <h2 className="font-bold text-ink">{tr("Weigh in")}</h2>
          <p className="mt-0.5 text-sm text-muted">{tr("Best in the morning, after the toilet, before food. Measure with a tape once every 2 to 4 weeks.")}</p>
          <form onSubmit={saveEntry} className="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-3">
            <Field label={t("date")}><Input type="date" max={today()} value={form.logged_on} onChange={(e) => setForm({ ...form, logged_on: e.target.value })} required /></Field>
            <Field label={tr("Weight kg")}><Input type="number" inputMode="decimal" min={20.1} max={399.9} step={0.1} value={form.weight_kg} onChange={(e) => setForm({ ...form, weight_kg: e.target.value })} placeholder={data?.latest_weight_kg ? String(num(data.latest_weight_kg)) : "70.0"} /></Field>
            {FIELDS.map((f) => (
              <Field key={f.key} label={tr(f.label)} hint={tr(f.hint)}>
                <Input type="number" inputMode="decimal" min={10} max={250} step={0.1} value={form[f.key]} onChange={(e) => setForm({ ...form, [f.key]: e.target.value })} />
              </Field>
            ))}
            <div className="col-span-2 flex items-end sm:col-span-1">
              <Button type="submit" disabled={!hasEntry} className="w-full"><Plus size={16} />{t("save")}</Button>
            </div>
          </form>
        </Card>
        <Card className="p-4">
          <h2 className="font-bold text-ink">{tr("Goal")}</h2>
          <div className="mt-3 space-y-3">
            <Field label={tr("I want to")}><Select value={goal} onChange={(e) => setGoal(e.target.value as WeightGoal | "")}>{GOALS.map((g) => <option key={g.value} value={g.value}>{tr(g.label)}</option>)}</Select></Field>
            <Field label={tr("Target weight kg (optional)")}><Input type="number" inputMode="decimal" min={20.1} max={399.9} step={0.1} value={target} onChange={(e) => setTarget(e.target.value)} /></Field>
            <Button variant="ghost" onClick={saveGoal}>{tr("Save goal")}</Button>
          </div>
          <p className="mt-3 text-sm text-muted">{tr("Healthy pace a week: lean gain 0.1 to 0.5% of body weight, fat loss 0.25 to 1%.")}</p>
        </Card>
      </div>

      <div className="mt-4 grid grid-cols-2 gap-3 lg:grid-cols-4">
        <StatTile label={tr("Weight (7-day average)")} value={data?.avg7_kg ? bodyKg(data.avg7_kg) : data?.latest_weight_kg ? bodyKg(data.latest_weight_kg) : "—"} sub={data?.latest_on ? tr("last weigh-in {day}: {kg}", { day: dayLabel(data.latest_on), kg: bodyKg(data.latest_weight_kg) }) : tr("no weigh-ins yet")} />
        <StatTile label={tr("Last 7 days")} value={data?.change_7d_kg ? signed(num(data.change_7d_kg), " kg", 1) : "—"} delta={delta(data?.change_7d_kg ?? null)} />
        <StatTile label={tr("Last 30 days")} value={data?.change_30d_kg ? signed(num(data.change_30d_kg), " kg", 1) : "—"} delta={delta(data?.change_30d_kg ?? null)} />
        <StatTile
          label={tr("Pace")}
          value={data?.weekly_rate_kg ? `${signed(num(data.weekly_rate_kg), "", 2)} ${tr("kg / wk")}` : "—"}
          sub={data?.weekly_rate_pct ? [tr("{pct} of body weight a week", { pct: signed(num(data.weekly_rate_pct), "%", 2) }), data.weeks_to_target ? tr("target in about {n} weeks", { n: data.weeks_to_target }) : ""].filter(Boolean).join(", ") : tr("needs 3 weigh-ins over a week")}
        />
      </div>
      {data ? <div className="mt-3"><Note tone={data.pace}>{tr(data.advice)}</Note></div> : null}

      <SectionTitle action={<Select className="w-32" value={days} onChange={(e) => setDays(Number(e.target.value))} aria-label={tr("Time range")}>{DAYS.map((d) => <option key={d.days} value={d.days}>{tr(d.label)}</option>)}</Select>}>
        {t("body.weight")}
      </SectionTitle>
      <Card className="p-4">
        {data && data.points.length ? (
          <TrendChart
            ariaLabel={`Body weight over ${days} days: from ${kg(data.points[0].weight_kg)} to ${kg(data.points[data.points.length - 1].weight_kg)}`}
            unit="kg"
            lineName={tr("7-day average")}
            dotName={tr("Weigh-in")}
            height={220}
            reference={data.target_weight_kg ? { value: num(data.target_weight_kg), label: `${tr("Target")} ${kg(data.target_weight_kg)}` } : null}
            points={data.points.map((p) => ({ x: dayNumber(p.logged_on), label: dayLabel(p.logged_on), line: num(p.avg7_kg), dot: num(p.weight_kg) }))}
          />
        ) : <p className="text-[15px] text-muted">{tr("Save your weight a few times to see the trend.")}</p>}
        <p className="mt-2 text-sm text-muted">{tr("Daily weight swings 1 to 2 kg with water, salt and food. The 7-day average shows the real trend.")}</p>
      </Card>

      <div className="mt-4 grid gap-4 lg:grid-cols-2">
        <Card className="p-4">
          <h2 className="font-bold text-ink">{t("body.measure")}</h2>
          {data && data.measurements.length ? (
            <Table head={["", tr("Now"), tr("Change"), tr("Since")]} minWidth={0}>
              {data.measurements.map((m) => (
                <tr key={m.field} className="border-t border-border" style={{ fontVariantNumeric: "tabular-nums" }}>
                  <td className="p-2 font-semibold">{tr(NAMES[m.field])}</td>
                  <td className="p-2">{num(m.latest)} cm</td>
                  <td className="p-2 font-semibold text-ink">{signed(num(m.change), " cm", 1)}</td>
                  <td className="p-2 text-muted">{dayLabel(m.first_on)}</td>
                </tr>
              ))}
            </Table>
          ) : <p className="mt-2 text-[15px] text-muted">{tr("No tape measurements yet. Waist going down while weight holds means fat loss with muscle kept.")}</p>}
        </Card>
        <Card className="p-4">
          <h2 className="font-bold text-ink">{tr("Protein")}</h2>
          {data?.protein_g_per_kg ? (
            <>
              <div className="mt-2 text-2xl font-semibold text-ink">{num(data.protein_g_per_kg).toFixed(1)} g <span className="text-base font-normal text-muted">{tr("per kg a day")}</span></div>
              <div className="text-sm text-muted">{tr("{g} g a day on average, from {n} of the last 7 days", { g: num(data.protein_g_per_day), n: data.protein_days })}</div>
              {data.protein_advice ? <div className="mt-3"><Note tone={num(data.protein_g_per_kg) >= 1.6 ? "good" : "warn"}>{tr(data.protein_advice)}</Note></div> : null}
            </>
          ) : <p className="mt-2 text-[15px] text-muted">{tr("Log your food to see protein per kg of body weight. 1.6 to 2.2 g per kg helps muscle grow.")} <Link className="font-semibold text-ember-text" href="/nutrition">{tr("Open food")}</Link></p>}
        </Card>
      </div>

      <SectionTitle>{tr("History")}</SectionTitle>
      <Card className="overflow-hidden">
        {data && data.entries.length ? (
          <>
            <Table head={[t("date"), tr("Weight"), tr("Waist"), tr("Chest"), tr("Arm"), tr("Thigh"), ""]} minWidth={560}>
              {data.entries.slice(0, 30).map((e) => (
                <tr key={e.id} className="border-t border-border" style={{ fontVariantNumeric: "tabular-nums" }}>
                  <td className="p-3">{dayLabel(e.logged_on)}</td>
                  <td className="p-3 font-semibold">{e.weight_kg ? bodyKg(e.weight_kg) : "—"}</td>
                  {(["waist_cm", "chest_cm", "arm_cm", "thigh_cm"] as const).map((f) => <td key={f} className="p-3">{e[f] ? num(e[f]) : "—"}</td>)}
                  <td className="p-3 text-right">
                    <button
                      className="rounded-xl p-1 text-muted hover:bg-red-500/10 hover:text-red-300"
                      aria-label={tr("Delete {name}", { name: dayLabel(e.logged_on) })}
                      onClick={async () => {
                        try {
                          await del(`/strength/body/${e.id}`);
                          onChanged();
                        } catch (err) {
                          onError(errorText(err));
                        }
                      }}
                    >
                      <Trash2 size={15} />
                    </button>
                  </td>
                </tr>
              ))}
            </Table>
            {data.entries.length > 30 ? <p className="border-t border-border p-3 text-sm text-muted">{tr("Showing the latest 30 of {n} entries in this range.", { n: data.entries.length })}</p> : null}
          </>
        ) : <p className="p-4 text-[15px] text-muted">{tr("No entries in this range.")}</p>}
      </Card>
    </div>
  );
}
