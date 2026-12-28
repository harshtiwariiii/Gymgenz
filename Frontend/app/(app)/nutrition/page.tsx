"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { Droplet, Minus, Pencil, Plus, Trash2 } from "lucide-react";
import { api, del, patch, post, put } from "@/lib/api";
import { shortDay } from "@/lib/home";
import { useI18n } from "@/lib/i18n";
import type { Food, FoodLog, Meal, NutritionDay, TrendDay } from "@/lib/types";
import { num } from "@/lib/types";
import { Button, Card, ErrorBox, Field, Input, PageHeader, Select, Table, errorText } from "@/components/ui";
import { MemberPicker, memberQuery, useMemberChoice } from "@/components/member-picker";
import { LineChart } from "@/components/line-chart";
import { useTr } from "@/lib/hindi";

const MEALS: Meal[] = ["breakfast", "lunch", "dinner", "snack"];
const today = () => new Date().toLocaleDateString("en-CA");
const fmt = (v: number, digits = 0) => v.toLocaleString("en-IN", { maximumFractionDigits: digits });
// Home cooking varies most in oil: each teaspoon (5 g) adds 45 kcal and 5 g fat.
const OIL_KCAL = 45;
const OIL_STEPS = ["0", "0.5", "1", "1.5", "2", "3", "4", "5"];

export default function NutritionPage() {
  const { t, lang } = useI18n();
  const { staff, members, memberId, setMemberId, selfId, ready } = useMemberChoice();
  const [day, setDay] = useState(today());
  const [data, setData] = useState<NutritionDay | null>(null);
  const [trend, setTrend] = useState<TrendDay[]>([]);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    if (!ready) return;
    try {
      const q = memberQuery(memberId, "&");
      const [d, tr] = await Promise.all([
        api<NutritionDay>(`/nutrition/day?log_date=${day}${q}`),
        api<TrendDay[]>(`/nutrition/trend?days=7${q}`)
      ]);
      setData(d);
      setTrend(tr);
      setError("");
    } catch (e) {
      setError(errorText(e));
    }
  }, [day, memberId, ready]);

  useEffect(() => {
    load();
  }, [load]);

  const foodName = (name: string, hi: string | null) => (lang === "hi" && hi ? hi : name);

  return (
    <section>
      <PageHeader
        title={t("nutrition.title")}
        sub={t("nutrition.sub")}
        action={
          <div className="flex flex-wrap gap-2">
            {staff ? <MemberPicker members={members} value={memberId} onChange={setMemberId} selfId={selfId} /> : null}
            <Input type="date" className="w-40" value={day} max={today()} onChange={(e) => setDay(e.target.value || today())} aria-label={t("date")} />
          </div>
        }
      />
      <ErrorBox message={error} />
      {data ? (
        <div className="grid gap-4 xl:grid-cols-[1fr_340px]">
          <div className="space-y-4">
            <AddFood memberId={memberId} day={day} onAdded={load} onError={setError} foodName={foodName} />
            {staff ? <GymFoods onError={setError} /> : null}
            {MEALS.map((meal) => {
              const entries = data.entries.filter((e) => e.meal === meal);
              const totals = data.by_meal[meal];
              return (
                <Card key={meal} className="overflow-hidden">
                  <div className="flex items-center justify-between border-b border-border px-4 py-3">
                    <h2 className="font-bold text-ink">{t(`meal.${meal}`)}</h2>
                    <span className="text-[15px] font-semibold text-muted">{fmt(num(totals?.kcal))} {t("kcal")}</span>
                  </div>
                  {entries.length === 0 ? (
                    <p className="px-4 py-3 text-[15px] text-muted">{t("noData")}</p>
                  ) : (
                    <ul className="divide-y divide-border">
                      {entries.map((entry) => (
                        <EntryRow key={entry.id} entry={entry} label={foodName(entry.food_name, entry.food_name_hi)} onChanged={load} onError={setError} />
                      ))}
                    </ul>
                  )}
                </Card>
              );
            })}
          </div>
          <div className="space-y-4">
            <DayTotals data={data} memberId={memberId} onSaved={load} onError={setError} />
            <Card className="p-4">
              <h2 className="mb-2 font-bold text-ink">{t("nutrition.week")}</h2>
              {trend.some((d) => num(d.kcal) > 0) ? <LineChart
                ariaLabel="Calories per day, last 7 days"
                unit={t("kcal")}
                points={trend.map((d) => ({ label: shortDay(d.log_date, lang), value: num(d.kcal), tooltip: `${shortDay(d.log_date, lang)}: ${fmt(num(d.kcal))} kcal, ${fmt(num(d.protein_g))} g protein` }))}
              /> : null}
              <Table head={[t("date"), t("kcal"), t("protein")]} minWidth={0}>
                {trend.map((d) => (
                  <tr key={d.log_date} className="border-t border-border">
                    <td className="p-2">{shortDay(d.log_date, lang)}</td>
                    <td className="p-2">{fmt(num(d.kcal))}</td>
                    <td className="p-2">{fmt(num(d.protein_g))} g</td>
                  </tr>
                ))}
              </Table>
            </Card>
          </div>
        </div>
      ) : (
        <p className="text-[15px] text-muted">{ready ? t("loading") : t("pickMember")}</p>
      )}
    </section>
  );
}

function AddFood({ memberId, day, onAdded, onError, foodName }: { memberId: string; day: string; onAdded: () => void; onError: (m: string) => void; foodName: (n: string, hi: string | null) => string }) {
  const tr = useTr();
  const { t } = useI18n();
  const [q, setQ] = useState("");
  const [foods, setFoods] = useState<Food[]>([]);
  const [food, setFood] = useState<Food | null>(null);
  const [grams, setGrams] = useState("");
  const [oil, setOil] = useState("0");
  const [meal, setMeal] = useState<Meal>(() => {
    const h = new Date().getHours();
    return h < 11 ? "breakfast" : h < 16 ? "lunch" : h < 19 ? "snack" : "dinner";
  });

  useEffect(() => {
    const handle = setTimeout(() => {
      api<Food[]>(`/nutrition/foods?limit=50${q ? `&q=${encodeURIComponent(q)}` : ""}`).then(setFoods).catch(() => setFoods([]));
    }, 200);
    return () => clearTimeout(handle);
  }, [q]);

  function choose(f: Food) {
    setFood(f);
    setGrams(String(num(f.serving_grams)));
  }

  const preview = food && num(grams) > 0 ? (num(food.kcal_per_100g) * num(grams)) / 100 + num(oil) * OIL_KCAL : 0;

  async function add() {
    if (!food || !(num(grams) > 0)) return;
    try {
      await post("/nutrition/logs", { food_id: food.id, grams, extra_oil_tsp: oil, meal, log_date: day, ...(memberId ? { member_id: memberId } : {}) });
      setFood(null);
      setOil("0");
      setQ("");
      onAdded();
    } catch (e) {
      onError(errorText(e));
    }
  }

  return (
    <Card className="p-4">
      <h2 className="mb-3 font-bold text-ink">{t("nutrition.addFood")}</h2>
      <Input placeholder={t("nutrition.findFood")} value={q} onChange={(e) => setQ(e.target.value)} />
      <div className="mt-3 flex max-h-48 flex-wrap gap-2 overflow-y-auto">
        {foods.map((f) => (
          <button
            key={f.id}
            onClick={() => choose(f)}
            className={`min-h-10 rounded-full border px-3.5 pt-[3px] text-[15px] font-medium ${food?.id === f.id ? "border-ember bg-ember/10 text-ember-text" : "border-border text-soft hover:bg-white/5"}`}
          >
            {foodName(f.name, f.name_hi)}
          </button>
        ))}
      </div>
      {food ? (
        <div className="mt-4 grid gap-3 sm:grid-cols-[1fr_1fr_0.8fr_1fr_auto] sm:items-end">
          <Field label={`${t("grams")} (1 ${food.serving_name} = ${num(food.serving_grams)} g)`}>
            <div className="flex gap-1">
              <Input type="number" min={1} max={5000} step={5} value={grams} onChange={(e) => setGrams(e.target.value)} />
            </div>
          </Field>
          <div className="flex gap-1 sm:pb-0">
            {[0.5, 1, 1.5, 2].map((m) => (
              <Button key={m} variant="ghost" className="h-10 px-2 text-sm" onClick={() => setGrams(String(Math.round(num(food.serving_grams) * m)))}>
                {m}×
              </Button>
            ))}
          </div>
          <Field label={tr("Extra oil / ghee")}>
            <Select value={oil} onChange={(e) => setOil(e.target.value)} aria-label={tr("Extra oil in teaspoons")}>
              {OIL_STEPS.map((o) => <option key={o} value={o}>{o === "0" ? tr("None") : `${o} tsp (+${fmt(num(o) * OIL_KCAL)} kcal)`}</option>)}
            </Select>
          </Field>
          <Field label="">
            <Select value={meal} onChange={(e) => setMeal(e.target.value as Meal)} aria-label={tr("Meal")}>
              {MEALS.map((m) => <option key={m} value={m}>{t(`meal.${m}`)}</option>)}
            </Select>
          </Field>
          <Button onClick={add}><Plus size={16} />{fmt(preview)} {t("kcal")}</Button>
        </div>
      ) : null}
    </Card>
  );
}

function EntryRow({ entry, label, onChanged, onError }: { entry: FoodLog; label: string; onChanged: () => void; onError: (m: string) => void }) {
  const tr = useTr();
  const { t } = useI18n();
  const [grams, setGrams] = useState(String(num(entry.grams)));
  useEffect(() => setGrams(String(num(entry.grams))), [entry.grams]);
  const oilKcal = num(entry.extra_oil_tsp) * OIL_KCAL;
  const perGram = num(entry.grams) > 0 ? (num(entry.kcal) - oilKcal) / num(entry.grams) : 0;
  const live = num(grams) > 0 ? perGram * num(grams) + oilKcal : 0;
  const step = Math.max(5, Math.round(num(entry.serving_grams) / 4));

  async function save(value: string) {
    if (!(num(value) > 0) || num(value) === num(entry.grams)) return;
    try {
      await patch(`/nutrition/logs/${entry.id}`, { grams: value });
      onChanged();
    } catch (e) {
      onError(errorText(e));
      setGrams(String(num(entry.grams)));
    }
  }

  function nudge(delta: number) {
    const next = String(Math.max(step, num(grams) + delta));
    setGrams(next);
    save(next);
  }

  return (
    <li className="flex flex-wrap items-center gap-x-3 gap-y-2 px-4 py-3">
      <div className="min-w-0 flex-1 max-sm:basis-full">
        <div className="truncate font-semibold text-ink">{label}</div>
        <div className="text-sm text-muted">
          {num(entry.extra_oil_tsp) > 0 ? <span className="font-semibold text-amber-300">+{fmt(num(entry.extra_oil_tsp), 1)} tsp oil, </span> : null}
          {fmt(num(entry.protein_g), 1)} g {t("protein")}, {fmt(num(entry.carbs_g), 1)} g {t("carbs")}, {fmt(num(entry.fat_g), 1)} g {t("fat")}
        </div>
      </div>
      <div className="flex items-center gap-1">
        <Button variant="ghost" className="size-11 px-0" onClick={() => nudge(-step)} aria-label={tr("Less")}><Minus size={14} /></Button>
        <Input
          type="number"
          className="h-11 w-[76px] text-right"
          min={1}
          max={5000}
          value={grams}
          aria-label={`${t("grams")}: ${label}`}
          onChange={(e) => setGrams(e.target.value)}
          onBlur={(e) => save(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter") (e.target as HTMLInputElement).blur();
          }}
        />
        <span className="text-sm text-muted">g</span>
        <Button variant="ghost" className="size-11 px-0" onClick={() => nudge(step)} aria-label={tr("More")}><Plus size={14} /></Button>
      </div>
      <label className="flex items-center gap-1 text-sm text-muted" title={tr("Extra oil or ghee, in teaspoons")}>
        <Droplet size={14} aria-hidden />
        <Select
          className="h-9 w-20 px-2"
          aria-label={`Extra oil: ${label}`}
          value={String(num(entry.extra_oil_tsp))}
          onChange={async (e) => {
            try {
              await patch(`/nutrition/logs/${entry.id}`, { extra_oil_tsp: e.target.value });
              onChanged();
            } catch (err) {
              onError(errorText(err));
            }
          }}
        >
          {Array.from(new Set([...OIL_STEPS, String(num(entry.extra_oil_tsp))])).map((o) => <option key={o} value={o}>{o === "0" ? "0 tsp" : `${o} tsp`}</option>)}
        </Select>
      </label>
      <div className="ml-auto w-20 text-right font-bold text-ink">{fmt(live)} <span className="text-sm font-medium text-muted">{t("kcal")}</span></div>
      <button
        className="rounded-xl p-2 text-muted hover:bg-red-500/10 hover:text-red-300"
        aria-label={tr("Delete")}
        onClick={async () => {
          try {
            await del(`/nutrition/logs/${entry.id}`);
            onChanged();
          } catch (e) {
            onError(errorText(e));
          }
        }}
      >
        <Trash2 size={16} />
      </button>
    </li>
  );
}

function DayTotals({ data, memberId, onSaved, onError }: { data: NutritionDay; memberId: string; onSaved: () => void; onError: (m: string) => void }) {
  const { t } = useI18n();
  const eaten = num(data.totals.kcal);
  const target = data.target_kcal;
  const [editTarget, setEditTarget] = useState(target ? String(target) : "");
  useEffect(() => setEditTarget(target ? String(target) : ""), [target]);
  const pct = target ? Math.min(100, (eaten / target) * 100) : 0;
  const over = target ? eaten > target : false;
  const macros = useMemo(
    () => [
      { key: "protein" as const, g: num(data.totals.protein_g), kcal: num(data.totals.protein_g) * 4 },
      { key: "carbs" as const, g: num(data.totals.carbs_g), kcal: num(data.totals.carbs_g) * 4 },
      { key: "fat" as const, g: num(data.totals.fat_g), kcal: num(data.totals.fat_g) * 9 }
    ],
    [data.totals]
  );

  async function saveTarget() {
    try {
      await put("/nutrition/target", { daily_kcal_target: editTarget ? Number(editTarget) : null, ...(memberId ? { member_id: memberId } : {}) });
      onSaved();
    } catch (e) {
      onError(errorText(e));
    }
  }

  return (
    <Card className="p-4">
      <div className="text-[15px] font-semibold text-muted">{t("eaten")}</div>
      <div className="mt-1 text-3xl font-bold text-ink">
        {fmt(eaten)} <span className="text-base font-semibold text-muted">{target ? `/ ${fmt(target)} ${t("kcal")}` : t("kcal")}</span>
      </div>
      {target ? (
        <>
          <div className="mt-3 h-2 rounded-full bg-white/5" role="meter" aria-valuemin={0} aria-valuemax={target} aria-valuenow={eaten} aria-label={t("target")}>
            <div className={`h-2 rounded-full ${over ? "bg-record" : "bg-ember"}`} style={{ width: `${pct}%` }} />
          </div>
          <div className={`mt-2 text-[15px] font-semibold ${over ? "text-red-300" : "text-ember-text"}`}>
            {over ? `${fmt(eaten - target)} ${t("kcal")} ${t("over")}` : `${fmt(target - eaten)} ${t("kcal")} ${t("left")}`}
          </div>
        </>
      ) : null}
      <dl className="mt-4 grid grid-cols-3 gap-2 text-center">
        {macros.map((m) => (
          <div key={m.key} className="rounded-xl border border-border p-2">
            <dt className="text-sm font-semibold text-muted">{t(m.key)}</dt>
            <dd className="text-lg font-bold text-ink">{fmt(m.g)} g</dd>
            <dd className="text-sm text-muted">{eaten ? fmt((m.kcal / eaten) * 100) : 0}%</dd>
          </div>
        ))}
      </dl>
      <div className="mt-4 flex items-end gap-2">
        <Field label={t("target")} className="flex-1">
          <Input type="number" min={800} max={6000} step={50} value={editTarget} onChange={(e) => setEditTarget(e.target.value)} />
        </Field>
        <Button variant="ghost" onClick={saveTarget}>{t("save")}</Button>
      </div>
    </Card>
  );
}

const blankFood = { name: "", name_hi: "", kcal_per_100g: "", protein_per_100g: "", carbs_per_100g: "", fat_per_100g: "", serving_name: "katori", serving_grams: "150" };

/** Coaches add foods local to their area, correct them, and delete unused ones. The shared catalogue stays read-only. */
function GymFoods({ onError }: { onError: (m: string) => void }) {
  const tr = useTr();
  const [open, setOpen] = useState(false);
  const [foods, setFoods] = useState<Food[]>([]);
  const [form, setForm] = useState(blankFood);
  const [editing, setEditing] = useState<string | null>(null);

  const load = useCallback(() => api<Food[]>("/nutrition/foods?limit=200").then((all) => setFoods(all.filter((f) => f.gym_id))).catch(() => undefined), []);
  useEffect(() => {
    if (open) load();
  }, [open, load]);

  async function save(event: React.FormEvent) {
    event.preventDefault();
    const body = { ...form, name_hi: form.name_hi || null, protein_per_100g: form.protein_per_100g || "0", carbs_per_100g: form.carbs_per_100g || "0", fat_per_100g: form.fat_per_100g || "0" };
    try {
      if (editing) await patch(`/nutrition/foods/${editing}`, body);
      else await post("/nutrition/foods", body);
      setForm(blankFood);
      setEditing(null);
      load();
    } catch (e) {
      onError(errorText(e));
    }
  }

  function edit(f: Food) {
    setEditing(f.id);
    setForm({ name: f.name, name_hi: f.name_hi ?? "", kcal_per_100g: f.kcal_per_100g, protein_per_100g: f.protein_per_100g, carbs_per_100g: f.carbs_per_100g, fat_per_100g: f.fat_per_100g, serving_name: f.serving_name, serving_grams: f.serving_grams });
  }

  const set = (k: keyof typeof blankFood) => (e: React.ChangeEvent<HTMLInputElement>) => setForm({ ...form, [k]: e.target.value });

  return (
    <Card className="p-4">
      <button className="flex w-full items-center justify-between text-left font-bold text-ink" onClick={() => setOpen(!open)} aria-expanded={open}>
        {tr("Your gym's foods")} <span className="text-sm font-semibold text-ember-text">{open ? tr("Hide") : tr("Add or correct local foods")}</span>
      </button>
      {open ? (
        <>
          <form onSubmit={save} className="mt-3 grid gap-2 sm:grid-cols-3 lg:grid-cols-5 lg:items-end">
            <Field label={tr("Name")}><Input required minLength={2} value={form.name} onChange={set("name")} /></Field>
            <Field label={tr("Hindi name")}><Input value={form.name_hi} onChange={set("name_hi")} /></Field>
            <Field label="kcal per 100 g"><Input required type="number" min={0} max={950} step="0.1" value={form.kcal_per_100g} onChange={set("kcal_per_100g")} /></Field>
            <Field label={tr("Protein g / 100 g")}><Input type="number" min={0} max={100} step="0.1" value={form.protein_per_100g} onChange={set("protein_per_100g")} /></Field>
            <Field label={tr("Carbs g / 100 g")}><Input type="number" min={0} max={100} step="0.1" value={form.carbs_per_100g} onChange={set("carbs_per_100g")} /></Field>
            <Field label={tr("Fat g / 100 g")}><Input type="number" min={0} max={100} step="0.1" value={form.fat_per_100g} onChange={set("fat_per_100g")} /></Field>
            <Field label={tr("Serving")}><Input required value={form.serving_name} onChange={set("serving_name")} placeholder="katori, piece, plate" /></Field>
            <Field label={tr("Grams per serving")}><Input required type="number" min={1} max={5000} value={form.serving_grams} onChange={set("serving_grams")} /></Field>
            <div className="flex gap-2">
              <Button type="submit">{editing ? tr("Save changes") : <><Plus size={16} />{tr("Add food")}</>}</Button>
              {editing ? <Button type="button" variant="ghost" onClick={() => { setEditing(null); setForm(blankFood); }}>{tr("Cancel")}</Button> : null}
            </div>
          </form>
          <p className="mt-2 text-sm text-muted">{tr("Changing a food doesn't change meals already logged. A food that has been logged can't be deleted; rename it instead.")}</p>
          <ul className="mt-2 divide-y divide-border">
            {foods.map((f) => (
              <li key={f.id} className="flex items-center gap-2 py-2 text-[15px]">
                <span className="flex-1 font-semibold">{f.name}{f.name_hi ? <span className="ml-1 font-normal text-muted">{f.name_hi}</span> : null}</span>
                <span className="text-sm text-muted">{fmt(num(f.kcal_per_100g))} kcal/100 g, 1 {f.serving_name} = {fmt(num(f.serving_grams))} g</span>
                <button className="rounded-xl p-1 text-muted hover:bg-white/5" aria-label={tr("Edit {name}", { name: f.name })} onClick={() => edit(f)}><Pencil size={14} /></button>
                <button
                  className="rounded-xl p-1 text-muted hover:bg-red-500/10 hover:text-red-300"
                  aria-label={tr("Delete {name}", { name: f.name })}
                  onClick={async () => {
                    try {
                      await del(`/nutrition/foods/${f.id}`);
                      load();
                    } catch (e) {
                      onError(errorText(e));
                    }
                  }}
                >
                  <Trash2 size={14} />
                </button>
              </li>
            ))}
            {foods.length === 0 ? <li className="py-2 text-[15px] text-muted">{tr("No local foods yet.")}</li> : null}
          </ul>
        </>
      ) : null}
    </Card>
  );
}
