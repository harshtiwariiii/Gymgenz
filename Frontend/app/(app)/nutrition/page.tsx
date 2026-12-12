"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { Minus, Plus, Trash2 } from "lucide-react";
import { api, del, patch, post, put } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import type { Food, FoodLog, Meal, NutritionDay, TrendDay } from "@/lib/types";
import { num } from "@/lib/types";
import { Button, Card, ErrorBox, Field, Input, PageHeader, Select, Table, errorText } from "@/components/ui";
import { MemberPicker, memberQuery, useMemberChoice } from "@/components/member-picker";
import { LineChart } from "@/components/line-chart";

const MEALS: Meal[] = ["breakfast", "lunch", "dinner", "snack"];
const today = () => new Date().toLocaleDateString("en-CA");
const fmt = (v: number, digits = 0) => v.toLocaleString("en-IN", { maximumFractionDigits: digits });

export default function NutritionPage() {
  const { t, lang } = useI18n();
  const { staff, members, memberId, setMemberId, ready } = useMemberChoice();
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
            {staff ? <MemberPicker members={members} value={memberId} onChange={setMemberId} /> : null}
            <Input type="date" className="w-40" value={day} max={today()} onChange={(e) => setDay(e.target.value || today())} aria-label={t("date")} />
          </div>
        }
      />
      <ErrorBox message={error} />
      {data ? (
        <div className="grid gap-4 xl:grid-cols-[1fr_340px]">
          <div className="space-y-4">
            <AddFood memberId={memberId} day={day} onAdded={load} onError={setError} foodName={foodName} />
            {MEALS.map((meal) => {
              const entries = data.entries.filter((e) => e.meal === meal);
              const totals = data.by_meal[meal];
              return (
                <Card key={meal} className="overflow-hidden">
                  <div className="flex items-center justify-between border-b border-border px-4 py-3">
                    <h2 className="font-bold text-ink">{t(`meal.${meal}`)}</h2>
                    <span className="text-sm font-semibold text-muted">{fmt(num(totals?.kcal))} {t("kcal")}</span>
                  </div>
                  {entries.length === 0 ? (
                    <p className="px-4 py-3 text-sm text-muted">{t("noData")}</p>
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
              <LineChart
                ariaLabel="Calories per day, last 7 days"
                unit={t("kcal")}
                points={trend.map((d) => ({ label: d.log_date.slice(5), value: num(d.kcal), tooltip: `${d.log_date}: ${fmt(num(d.kcal))} kcal, ${fmt(num(d.protein_g))} g protein` }))}
              />
              <Table head={[t("date"), t("kcal"), t("protein")]} minWidth={0}>
                {trend.map((d) => (
                  <tr key={d.log_date} className="border-t border-border">
                    <td className="p-2">{d.log_date.slice(5)}</td>
                    <td className="p-2">{fmt(num(d.kcal))}</td>
                    <td className="p-2">{fmt(num(d.protein_g))} g</td>
                  </tr>
                ))}
              </Table>
            </Card>
          </div>
        </div>
      ) : (
        <p className="text-sm text-muted">{ready ? t("loading") : t("pickMember")}</p>
      )}
    </section>
  );
}

function AddFood({ memberId, day, onAdded, onError, foodName }: { memberId: string; day: string; onAdded: () => void; onError: (m: string) => void; foodName: (n: string, hi: string | null) => string }) {
  const { t } = useI18n();
  const [q, setQ] = useState("");
  const [foods, setFoods] = useState<Food[]>([]);
  const [food, setFood] = useState<Food | null>(null);
  const [grams, setGrams] = useState("");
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

  const preview = food && num(grams) > 0 ? (num(food.kcal_per_100g) * num(grams)) / 100 : 0;

  async function add() {
    if (!food || !(num(grams) > 0)) return;
    try {
      await post("/nutrition/logs", { food_id: food.id, grams, meal, log_date: day, ...(memberId ? { member_id: memberId } : {}) });
      setFood(null);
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
      <div className="mt-2 flex max-h-40 flex-wrap gap-2 overflow-y-auto">
        {foods.map((f) => (
          <button
            key={f.id}
            onClick={() => choose(f)}
            className={`rounded-full border px-3 py-1 text-xs font-semibold ${food?.id === f.id ? "border-brand bg-teal-50 text-brand" : "border-border text-slate-600 hover:bg-slate-50"}`}
          >
            {foodName(f.name, f.name_hi)}
          </button>
        ))}
      </div>
      {food ? (
        <div className="mt-4 grid gap-3 sm:grid-cols-[1fr_1fr_1fr_auto] sm:items-end">
          <Field label={`${t("grams")} (1 ${food.serving_name} = ${num(food.serving_grams)} g)`}>
            <div className="flex gap-1">
              <Input type="number" min={1} max={5000} step={5} value={grams} onChange={(e) => setGrams(e.target.value)} />
            </div>
          </Field>
          <div className="flex gap-1 sm:pb-0">
            {[0.5, 1, 1.5, 2].map((m) => (
              <Button key={m} variant="ghost" className="h-10 px-2 text-xs" onClick={() => setGrams(String(Math.round(num(food.serving_grams) * m)))}>
                {m}×
              </Button>
            ))}
          </div>
          <Field label="">
            <Select value={meal} onChange={(e) => setMeal(e.target.value as Meal)} aria-label="Meal">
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
  const { t } = useI18n();
  const [grams, setGrams] = useState(String(num(entry.grams)));
  useEffect(() => setGrams(String(num(entry.grams))), [entry.grams]);
  const perGram = num(entry.grams) > 0 ? num(entry.kcal) / num(entry.grams) : 0;
  const live = num(grams) > 0 ? perGram * num(grams) : 0;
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
    <li className="flex flex-wrap items-center gap-3 px-4 py-3">
      <div className="min-w-0 flex-1">
        <div className="truncate font-semibold text-ink">{label}</div>
        <div className="text-xs text-muted">
          {fmt(num(entry.protein_g), 1)} g {t("protein")} · {fmt(num(entry.carbs_g), 1)} g {t("carbs")} · {fmt(num(entry.fat_g), 1)} g {t("fat")}
        </div>
      </div>
      <div className="flex items-center gap-1">
        <Button variant="ghost" className="h-9 w-9 px-0" onClick={() => nudge(-step)} aria-label="Less"><Minus size={14} /></Button>
        <Input
          type="number"
          className="h-9 w-20 text-right"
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
        <span className="text-xs text-muted">g</span>
        <Button variant="ghost" className="h-9 w-9 px-0" onClick={() => nudge(step)} aria-label="More"><Plus size={14} /></Button>
      </div>
      <div className="w-20 text-right font-bold text-ink">{fmt(live)} <span className="text-xs font-medium text-muted">{t("kcal")}</span></div>
      <button
        className="rounded-md p-2 text-muted hover:bg-red-50 hover:text-red-700"
        aria-label="Delete"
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
      <div className="text-sm font-semibold text-muted">{t("eaten")}</div>
      <div className="mt-1 text-3xl font-bold text-ink">
        {fmt(eaten)} <span className="text-base font-semibold text-muted">{target ? `/ ${fmt(target)} ${t("kcal")}` : t("kcal")}</span>
      </div>
      {target ? (
        <>
          <div className="mt-3 h-2 rounded-full bg-slate-100" role="meter" aria-valuemin={0} aria-valuemax={target} aria-valuenow={eaten} aria-label={t("target")}>
            <div className={`h-2 rounded-full ${over ? "bg-red-600" : "bg-brand"}`} style={{ width: `${pct}%` }} />
          </div>
          <div className={`mt-2 text-sm font-semibold ${over ? "text-red-700" : "text-brand"}`}>
            {over ? `${fmt(eaten - target)} ${t("kcal")} ${t("over")}` : `${fmt(target - eaten)} ${t("kcal")} ${t("left")}`}
          </div>
        </>
      ) : null}
      <dl className="mt-4 grid grid-cols-3 gap-2 text-center">
        {macros.map((m) => (
          <div key={m.key} className="rounded-md border border-border p-2">
            <dt className="text-xs font-semibold text-muted">{t(m.key)}</dt>
            <dd className="text-lg font-bold text-ink">{fmt(m.g)} g</dd>
            <dd className="text-xs text-muted">{eaten ? fmt((m.kcal / eaten) * 100) : 0}%</dd>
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
