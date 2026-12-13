"""Training insights for one member, worked out from their logged sets.

* Personal records per exercise: best estimated 1-rep max (e1RM) and heaviest
  load, with dates, total gain since the first session, and strength relative to
  body weight on the day of the record.
* Hard sets per muscle per week: a set counts 1 for the exercise's main muscle
  and 0.5 for each helper muscle. 10 to 20 hard sets a week per muscle is the
  range most studies find best for growth; fewer still works, just slower.
* Balance over the last 28 days (main muscle only): pull sets vs push sets
  (shoulders stay healthier near 1:1) and hamstring vs quad sets (knees like
  hamstrings at half the quads' work or more).
* Calendar of training days (26 weeks), the streak of weeks that met the member's
  own target of training days (any training at all when no target is set), and
  muscles not trained for 14 days or more.
* Strength level for the big four lifts (bench, squat, deadlift, overhead press):
  best e1RM as a multiple of body weight on the day, against common gym standards
  for men and women, with the weight that reaches the next level at today's body
  weight. Shown only when the member has set their sex in the training profile.
* Plateau: an exercise trained in 4 or more different weeks whose last 3 trained
  weeks brought no new best. Usual fix: one lighter week at about 90%, or a new
  rep range for a few weeks.
* Next time (double progression): add a rep each session up to about 12, then
  make the smallest jump in weight (2.5 kg upper body, 5 kg lower body) and go
  back to about 8 reps. Sets of 5 or fewer go up in weight straight away.
"""

from collections import defaultdict
from datetime import date, timedelta
from decimal import ROUND_CEILING, ROUND_FLOOR, ROUND_HALF_UP, Decimal

from app.core.timeutils import week_start
from app.services.quicklog import format_sets
from app.services.strength_service import HELPER_WEIGHT, MUSCLES

LOWER = {"quads", "hamstrings", "glutes", "calves"}
PUSH = {"chest", "shoulders", "triceps"}
PULL = {"back", "biceps"}
TARGET_SETS = (10, 20)
NEGLECT_DAYS = 14
PLATEAU_WEEKS = 3
CALENDAR_WEEKS = 26

# Estimated 1-rep max as a multiple of body weight where each level starts: novice,
# intermediate, advanced, elite. Below the first is beginner. Rough guides for adult
# lifters, close to the common gym standards; age and training years shift them.
LEVELS = ("Beginner", "Novice", "Intermediate", "Advanced", "Elite")
STANDARDS = {
    "male": {
        "Barbell Bench Press": ("0.75", "1.0", "1.5", "2.0"),
        "Back Squat": ("1.25", "1.5", "2.25", "2.75"),
        "Deadlift": ("1.5", "2.0", "2.5", "3.0"),
        "Overhead Press": ("0.55", "0.75", "1.0", "1.25"),
    },
    "female": {
        "Barbell Bench Press": ("0.5", "0.75", "1.0", "1.5"),
        "Back Squat": ("0.75", "1.25", "1.5", "2.0"),
        "Deadlift": ("1.0", "1.25", "1.75", "2.5"),
        "Overhead Press": ("0.35", "0.5", "0.75", "1.0"),
    },
}


def _q(value, step="0.01") -> Decimal:
    return Decimal(value).quantize(Decimal(step), rounding=ROUND_HALF_UP)


def _fmt(value: Decimal) -> str:
    return format(Decimal(value).normalize(), "f")


def increment(ex) -> Decimal:
    """Smallest sensible jump in weight for an exercise."""
    if ex.equipment == "kettlebell":
        return Decimal(4)
    lower = ex.primary_muscle in LOWER or (ex.equipment == "barbell" and bool({"hamstrings", "glutes"} & set(ex.secondary_list)))
    if lower and ex.equipment in ("barbell", "machine", "cable"):
        return Decimal(5)
    return Decimal("2.5")


def _weight_text(ex, weight: Decimal) -> str:
    if ex.equipment == "bodyweight":
        return "bodyweight" if weight == 0 else f"bodyweight +{_fmt(weight)} kg"
    return f"{_fmt(weight)} kg"


def next_hint(ex, last_sets: list[tuple[Decimal, int]]) -> dict | None:
    """What to try next session, from the sets of the last one: [(weight_kg, reps)]."""
    if not last_sets:
        return None
    top = max(Decimal(w) for w, _ in last_sets)
    reps = min(r for w, r in last_sets if Decimal(w) == top)
    step = increment(ex)
    if ex.equipment == "bodyweight" and top == 0:
        if reps < 12:
            return {"weight_kg": Decimal(0), "reps": reps + 1, "text": f"Bodyweight × {reps + 1}", "alt": None}
        return {"weight_kg": step, "reps": 8, "text": f"Bodyweight +{_fmt(step)} kg × 8", "alt": "You hit 12+ reps: time to add weight on a belt or hold a dumbbell"}
    if reps <= 5:
        return {"weight_kg": top + step, "reps": reps, "text": f"{_weight_text(ex, top + step)} × {reps}", "alt": None}
    if reps < 12:
        return {"weight_kg": top, "reps": reps + 1, "text": f"{_weight_text(ex, top)} × {reps + 1}",
                "alt": f"or {_weight_text(ex, top + step)} × {reps} if the last set felt easy"}
    return {"weight_kg": top + step, "reps": 8, "text": f"{_weight_text(ex, top + step)} × 8", "alt": "You hit 12+ reps: go heavier"}


def deload_weight(ex, top: Decimal) -> Decimal:
    """About 90% of the top weight, rounded down to the exercise's jump."""
    step = increment(ex)
    return max(Decimal(0), (Decimal(top) * Decimal("0.9") / step).to_integral_value(rounding=ROUND_FLOOR) * step)


def strength_level(ex, sex: str | None, relative: Decimal | None, body_now: Decimal | None) -> dict:
    """Level from e1RM / body weight, and the e1RM that reaches the next level today."""
    table = STANDARDS.get(sex or "", {}).get(ex.name) if getattr(ex, "gym_id", None) is None else None
    if not table or relative is None:
        return {"level": None, "next_level": None, "next_level_kg": None}
    starts = [Decimal(t) for t in table]
    reached = sum(1 for t in starts if relative >= t)
    out = {"level": LEVELS[reached], "next_level": None, "next_level_kg": None}
    if reached < len(starts) and body_now:
        step = increment(ex)
        out["next_level"] = LEVELS[reached + 1]
        out["next_level_kg"] = (starts[reached] * Decimal(body_now) / step).to_integral_value(rounding=ROUND_CEILING) * step
    return out


def build_insights(rows: list, exercises: dict, today: date, weight_on, weeks: int, sex: str | None = None, days_target: int | None = None) -> dict:
    """rows: sets with exercise_id, performed_on, weight_kg, load_kg, reps, e1rm_kg, in the
    order they were done. weight_on(day) gives body weight on a day (or None).
    sex picks the strength standards; days_target is training days a week for the streak."""
    rows = [r for r in rows if r.exercise_id in exercises]
    this_week = week_start(today)

    # Personal records, in time order, so we know when each record was set.
    best: dict[str, tuple[Decimal, date, object]] = {}
    heaviest: dict[str, tuple[Decimal, date, int]] = {}
    first_best: dict[str, tuple[date, Decimal]] = {}
    pr_events: list[tuple[date, str, Decimal]] = []
    sessions: dict[str, set[date]] = defaultdict(set)
    by_day: dict[str, dict[date, list]] = defaultdict(lambda: defaultdict(list))
    week_best: dict[str, dict[date, Decimal]] = defaultdict(dict)
    for r in rows:
        e1rm, load = Decimal(r.e1rm_kg), Decimal(r.load_kg if r.load_kg is not None else r.weight_kg)
        ex_id = r.exercise_id
        first = first_best.get(ex_id)
        if first is None or (r.performed_on == first[0] and e1rm > first[1]):
            first_best[ex_id] = (r.performed_on, e1rm)  # best of the first session
        prev = best.get(ex_id)
        if prev is None or e1rm > prev[0]:
            if prev is not None and r.performed_on > first_best[ex_id][0]:
                pr_events.append((r.performed_on, ex_id, e1rm))  # a record beaten after the first session
            best[ex_id] = (e1rm, r.performed_on, r)
        if ex_id not in heaviest or load > heaviest[ex_id][0]:
            heaviest[ex_id] = (load, r.performed_on, r.reps)
        sessions[ex_id].add(r.performed_on)
        by_day[ex_id][r.performed_on].append(r)
        wk = week_start(r.performed_on)
        week_best[ex_id][wk] = max(week_best[ex_id].get(wk, Decimal(0)), e1rm)

    recent_pr = {ex_id for day, ex_id, _ in pr_events if (today - day).days < 7}
    records, plateaus = [], []
    for ex_id, (e1rm, on, best_row) in best.items():
        ex = exercises[ex_id]
        last_on = max(sessions[ex_id])
        last_sets = [(Decimal(s.weight_kg), s.reps) for s in by_day[ex_id][last_on]]
        bests = [week_best[ex_id][w] for w in sorted(week_best[ex_id])]
        stuck = (len(bests) >= PLATEAU_WEEKS + 1 and (today - last_on).days <= 21
                 and max(bests[-PLATEAU_WEEKS:]) <= max(bests[:-PLATEAU_WEEKS]))
        top_last = max(w for w, _ in last_sets)
        body = weight_on(on)
        start = first_best[ex_id][1]
        records.append({
            "exercise_id": ex_id,
            "exercise_name": ex.name,
            "primary_muscle": ex.primary_muscle,
            "equipment": ex.equipment,
            "best_e1rm_kg": _q(e1rm),
            "best_on": on,
            "best_set": f"{_weight_text(ex, Decimal(best_row.weight_kg))} × {best_row.reps}",
            "heaviest_kg": _q(heaviest[ex_id][0]),
            "heaviest_reps": heaviest[ex_id][2],
            "heaviest_on": heaviest[ex_id][1],
            "first_e1rm_kg": _q(start),
            "first_on": min(sessions[ex_id]),
            "gain_pct": _q((e1rm - start) / start * 100) if start > 0 and len(sessions[ex_id]) > 1 else None,
            "sessions": len(sessions[ex_id]),
            "last_on": last_on,
            "last_sets": format_sets(last_sets, ex.equipment == "bodyweight"),
            "next": next_hint(ex, last_sets),
            "new_pr": ex_id in recent_pr,
            "plateau": stuck,
            "relative_to_bw": _q(e1rm / body) if body else None,
            **strength_level(ex, sex, _q(e1rm / body) if body else None, weight_on(today)),
        })
        if stuck:
            plateaus.append((ex, deload_weight(ex, top_last)))
    order = {m: i for i, m in enumerate(MUSCLES)}
    records.sort(key=lambda p: (order.get(p["primary_muscle"], 99), -p["sessions"], p["exercise_name"]))

    # Hard sets per muscle per week, over the chosen number of weeks.
    first_week = this_week - timedelta(weeks=weeks - 1)
    week_list = [first_week + timedelta(weeks=i) for i in range(weeks)]
    weekly: dict[str, dict[date, Decimal]] = defaultdict(lambda: defaultdict(Decimal))
    for r in rows:
        wk = week_start(r.performed_on)
        if wk < first_week:
            continue
        ex = exercises[r.exercise_id]
        weekly[ex.primary_muscle][wk] += 1
        for helper in ex.secondary_list:
            if helper != ex.primary_muscle:
                weekly[helper][wk] += HELPER_WEIGHT
    full_weeks = [w for w in week_list if w < this_week][-4:]
    muscle_sets = []
    for muscle in MUSCLES:
        if muscle not in weekly:
            continue
        series = weekly[muscle]
        avg = _q(sum(series[w] for w in full_weeks) / len(full_weeks), "0.1") if full_weeks else None
        muscle_sets.append({
            "muscle": muscle,
            "weeks": [{"week_start": w, "sets": _q(series[w], "0.1")} for w in week_list],
            "this_week": _q(series[this_week], "0.1"),
            "avg_4w": avg,
            "status": None if avg is None else "low" if avg < TARGET_SETS[0] else "high" if avg > TARGET_SETS[1] else "good",
        })

    # Balance over the last 28 days, main muscle only.
    since = today - timedelta(days=27)
    count: dict[str, int] = defaultdict(int)
    for r in rows:
        if r.performed_on >= since:
            count[exercises[r.exercise_id].primary_muscle] += 1
    push, pull = sum(count[m] for m in PUSH), sum(count[m] for m in PULL)
    quads, hams = count["quads"], count["hamstrings"]
    balance = []
    if push + pull >= 6:
        ratio = _q(Decimal(pull) / push) if push else None
        if push and pull < Decimal("0.8") * push:
            balance.append({"name": "push_pull", "a": push, "b": pull, "ratio": ratio, "tone": "warn",
                            "text": f"You did {push} pushing sets and only {pull} pulling sets in 4 weeks. Add rows or pull-ups: shoulders stay healthier near 1:1."})
        elif pull and push < Decimal("0.6") * pull:
            balance.append({"name": "push_pull", "a": push, "b": pull, "ratio": ratio, "tone": "info",
                            "text": f"Lots of pulling ({pull} sets) and little pushing ({push}). Add bench or overhead press for balance."})
        else:
            balance.append({"name": "push_pull", "a": push, "b": pull, "ratio": ratio, "tone": "good", "text": f"Push and pull are balanced: {push} and {pull} sets in 4 weeks."})
    if quads + hams >= 6:
        ratio = _q(Decimal(hams) / quads) if quads else None
        if quads and hams < Decimal("0.5") * quads:
            balance.append({"name": "quad_ham", "a": quads, "b": hams, "ratio": ratio, "tone": "warn",
                            "text": f"Hamstrings got {hams} sets to the quads' {quads}. Add Romanian deadlifts or leg curls: it protects the knees."})
        else:
            balance.append({"name": "quad_ham", "a": quads, "b": hams, "ratio": ratio, "tone": "good",
                            "text": f"Quads and hamstrings are balanced: {quads} and {hams} sets in 4 weeks."})

    # Calendar, streak and muscles left out.
    cal_start = this_week - timedelta(weeks=CALENDAR_WEEKS - 1)
    per_day: dict[date, int] = defaultdict(int)
    for r in rows:
        per_day[r.performed_on] += 1
    calendar = [{"day": d, "sets": n} for d, n in sorted(per_day.items()) if d >= cal_start]
    # A week counts when it reached the target; this week only once it has (so far it
    # can't break the streak).
    days_in_week: dict[date, int] = defaultdict(int)
    for d in per_day:
        days_in_week[week_start(d)] += 1
    met = {wk for wk, n in days_in_week.items() if n >= (days_target or 1)}
    streak, wk = 0, this_week if this_week in met else this_week - timedelta(weeks=1)
    while wk in met:
        streak += 1
        wk -= timedelta(weeks=1)
    days_this_week = sum(1 for d in per_day if d >= this_week)
    last4 = [this_week - timedelta(weeks=i) for i in range(1, 5)]
    avg_days = _q(Decimal(sum(1 for d in per_day if week_start(d) in last4)) / 4, "0.1")
    last_trained = max(per_day) if per_day else None

    neglected = []
    if last_trained and (today - last_trained).days <= 28:
        last_by_muscle: dict[str, date] = {}
        for r in rows:
            m = exercises[r.exercise_id].primary_muscle
            last_by_muscle[m] = max(last_by_muscle.get(m, r.performed_on), r.performed_on)
        for muscle in MUSCLES:
            seen = last_by_muscle.get(muscle)
            if seen is None or (today - seen).days >= NEGLECT_DAYS:
                neglected.append({"muscle": muscle, "last_on": seen, "days_ago": (today - seen).days if seen else None})

    # Months, newest last.
    months: dict[str, dict] = defaultdict(lambda: {"days": set(), "sets": 0, "volume": Decimal(0), "prs": 0})
    for r in rows:
        m = months[r.performed_on.strftime("%Y-%m")]
        m["days"].add(r.performed_on)
        m["sets"] += 1
        m["volume"] += Decimal(r.load_kg if r.load_kg is not None else r.weight_kg) * r.reps
    for day, _ in {(d, ex_id) for d, ex_id, _ in pr_events}:  # one per exercise per day
        months[day.strftime("%Y-%m")]["prs"] += 1
    monthly = [{"month": k, "training_days": len(v["days"]), "sets": v["sets"], "volume_kg": _q(v["volume"], "1"), "prs": v["prs"]}
               for k, v in sorted(months.items())][-12:]

    # Coach's notes, most useful first.
    names = {ex_id: exercises[ex_id].name for ex_id in recent_pr}
    tips = []
    if recent_pr:
        listed = ", ".join(f"{names[i]} ({_fmt(_q(best[i][0], '0.1'))} kg)" for i in sorted(recent_pr, key=lambda i: names[i]))
        tips.append({"kind": "pr", "tone": "good", "text": f"New record{'s' if len(recent_pr) > 1 else ''} this week: {listed}, estimated 1-rep max."})
    for ex, lighter in plateaus:
        tips.append({"kind": "plateau", "tone": "warn",
                     "text": f"{ex.name}: no new best for {PLATEAU_WEEKS} trained weeks. Do one lighter week at about {_weight_text(ex, lighter)}, "
                             "then build back up. Or switch rep range (8s to 5s) for a few weeks. Sleep and protein matter here too."})
    if last_trained and (today - last_trained).days > 7:
        tips.append({"kind": "gap", "tone": "warn", "text": f"No training for {(today - last_trained).days} days. One short session keeps the progress you have."})
    main = [n["muscle"] for n in neglected if n["muscle"] not in ("forearms", "core")]
    if main:
        tips.append({"kind": "neglected", "tone": "warn",
                     "text": f"No exercise aimed at {', '.join(main)} for {NEGLECT_DAYS}+ days (helper work doesn't count). Add one for each this week."})
    tips.extend({"kind": b["name"], "tone": b["tone"], "text": b["text"]} for b in balance if b["tone"] != "good")
    low = [f"{m['muscle']} ({_fmt(m['avg_4w'])})" for m in sorted((m for m in muscle_sets if m["status"] == "low"), key=lambda m: m["avg_4w"])[:5]]
    if low:
        tips.append({"kind": "volume", "tone": "info",
                     "text": f"Under {TARGET_SETS[0]} hard sets a week (4-week average): {', '.join(low)}. More sets grow muscle faster, up to about {TARGET_SETS[1]}."})
    if streak >= 3:
        what = f"{days_target}+ training days" if days_target and days_target > 1 else "training"
        tips.append({"kind": "streak", "tone": "good", "text": f"{streak} weeks in a row with {what}. Turning up is what builds strength."})

    return {
        "records": records,
        "muscle_sets": muscle_sets,
        "target_sets": list(TARGET_SETS),
        "balance": balance,
        "calendar": calendar,
        "calendar_from": cal_start,
        "streak_weeks": streak,
        "days_target": days_target,
        "days_this_week": days_this_week,
        "avg_days_per_week": avg_days,
        "last_trained": last_trained,
        "neglected": neglected,
        "monthly": monthly,
        "tips": tips,
    }
