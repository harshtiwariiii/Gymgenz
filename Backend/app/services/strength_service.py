"""Strength tracker.

Strength is measured as an estimated one-rep max (e1RM) with the Epley formula:
    e1RM = load x (1 + reps / 30)        (load itself when reps == 1)
For bodyweight exercises the load is the member's body weight plus any added weight.

Weekly progress, per exercise:
    best e1RM of each ISO week (Monday start) the exercise was trained,
    change vs the previous trained week (kg and %),
    average weekly gain = (latest best - first best) / weeks between them.
Per muscle: the weekly volume of all its exercises, and the mean of its
exercises' week-over-week and average weekly gains.
"""

from collections import defaultdict
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from fastapi import HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app import models
from app.core.timeutils import gym_today, week_start

MUSCLES = ("chest", "back", "shoulders", "biceps", "triceps", "forearms", "quads", "hamstrings", "glutes", "calves", "core")
TWO_DP = Decimal("0.01")
ONE_DP = Decimal("0.1")


def _q(value, step=TWO_DP) -> Decimal:
    return Decimal(value).quantize(step, rounding=ROUND_HALF_UP)


def epley_e1rm(load_kg: Decimal, reps: int) -> Decimal:
    load = Decimal(load_kg)
    if reps <= 1:
        return _q(load)
    return _q(load * (1 + Decimal(reps) / Decimal(30)))


def set_out(s: models.WorkoutSet) -> dict:
    return {
        "id": s.id,
        "member_id": s.member_id,
        "exercise_id": s.exercise_id,
        "exercise_name": s.exercise.name,
        "primary_muscle": s.exercise.primary_muscle,
        "performed_on": s.performed_on,
        "weight_kg": s.weight_kg,
        "reps": s.reps,
        "e1rm_kg": s.e1rm_kg,
    }


def _mean(values: list[Decimal]) -> Decimal | None:
    return _q(sum(values) / len(values)) if values else None


def build_progress(sets: list[models.WorkoutSet]) -> tuple[list[dict], list[dict]]:
    """Pure function over already-loaded sets, so it is easy to unit test."""
    by_exercise: dict[str, dict[date, list[models.WorkoutSet]]] = defaultdict(lambda: defaultdict(list))
    exercises: dict[str, models.Exercise] = {}
    for s in sets:
        by_exercise[s.exercise_id][week_start(s.performed_on)].append(s)
        exercises[s.exercise_id] = s.exercise

    exercise_progress = []
    for ex_id, weeks in by_exercise.items():
        ex = exercises[ex_id]
        rows = []
        prev_best: Decimal | None = None
        for wk in sorted(weeks):
            week_sets = weeks[wk]
            best = max(Decimal(s.e1rm_kg) for s in week_sets)
            change_kg = change_pct = None
            if prev_best is not None:
                change_kg = _q(best - prev_best)
                change_pct = _q(change_kg / prev_best * 100) if prev_best > 0 else None
            rows.append({
                "week_start": wk,
                "best_e1rm_kg": _q(best),
                "top_weight_kg": _q(max(Decimal(s.weight_kg) for s in week_sets)),
                "volume_kg": _q(sum(Decimal(s.weight_kg) * s.reps for s in week_sets), ONE_DP),
                "sets": len(week_sets),
                "change_kg": change_kg,
                "change_pct": change_pct,
            })
            prev_best = best
        first, latest = rows[0], rows[-1]
        span_weeks = (latest["week_start"] - first["week_start"]).days // 7
        gain_kg = gain_pct = None
        if span_weeks > 0:
            gain_kg = _q((latest["best_e1rm_kg"] - first["best_e1rm_kg"]) / span_weeks)
            gain_pct = _q(gain_kg / first["best_e1rm_kg"] * 100) if first["best_e1rm_kg"] > 0 else None
        exercise_progress.append({
            "exercise_id": ex_id,
            "exercise_name": ex.name,
            "primary_muscle": ex.primary_muscle,
            "weeks": rows,
            "first_e1rm_kg": first["best_e1rm_kg"],
            "latest_e1rm_kg": latest["best_e1rm_kg"],
            "avg_weekly_gain_kg": gain_kg,
            "avg_weekly_gain_pct": gain_pct,
        })
    exercise_progress.sort(key=lambda e: (MUSCLES.index(e["primary_muscle"]) if e["primary_muscle"] in MUSCLES else 99, e["exercise_name"]))

    by_muscle: dict[str, list[dict]] = defaultdict(list)
    for ep in exercise_progress:
        by_muscle[ep["primary_muscle"]].append(ep)
    muscle_progress = []
    for muscle, eps in by_muscle.items():
        weekly: dict[date, dict] = defaultdict(lambda: {"volume_kg": Decimal(0), "sets": 0, "changes": []})
        for ep in eps:
            for w in ep["weeks"]:
                bucket = weekly[w["week_start"]]
                bucket["volume_kg"] += w["volume_kg"]
                bucket["sets"] += w["sets"]
                if w["change_pct"] is not None:
                    bucket["changes"].append(w["change_pct"])
        muscle_progress.append({
            "muscle": muscle,
            "exercises": len(eps),
            "weeks": [
                {"week_start": wk, "volume_kg": _q(b["volume_kg"], ONE_DP), "sets": b["sets"], "avg_change_pct": _mean(b["changes"])}
                for wk, b in sorted(weekly.items())
            ],
            "avg_weekly_gain_pct": _mean([ep["avg_weekly_gain_pct"] for ep in eps if ep["avg_weekly_gain_pct"] is not None]),
        })
    muscle_progress.sort(key=lambda m: MUSCLES.index(m["muscle"]) if m["muscle"] in MUSCLES else 99)
    return exercise_progress, muscle_progress


class StrengthService:
    def __init__(self, db: Session):
        self.db = db

    def exercises(self, gym_id: str, muscle: str | None) -> list[models.Exercise]:
        stmt = select(models.Exercise).where(or_(models.Exercise.gym_id.is_(None), models.Exercise.gym_id == gym_id))
        if muscle:
            stmt = stmt.where(models.Exercise.primary_muscle == muscle)
        return list(self.db.scalars(stmt.order_by(models.Exercise.primary_muscle, models.Exercise.name)))

    def visible_exercise(self, gym_id: str, exercise_id: str) -> models.Exercise:
        ex = self.db.get(models.Exercise, exercise_id)
        if not ex or ex.gym_id not in (None, gym_id):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Exercise not found")
        return ex

    def create_exercise(self, gym_id: str, data: dict) -> models.Exercise:
        ex = models.Exercise(**data, gym_id=gym_id)
        self.db.add(ex)
        self.db.commit()
        self.db.refresh(ex)
        return ex

    def log_sets(self, gym: models.Gym, member: models.Member, exercise_id: str, weight_kg: Decimal, reps: int, performed_on: date | None, count: int) -> list[models.WorkoutSet]:
        ex = self.visible_exercise(gym.id, exercise_id)
        load = Decimal(weight_kg)
        if ex.equipment == "bodyweight" and member.body_weight_kg:
            load += Decimal(member.body_weight_kg)
        e1rm = epley_e1rm(load, reps)
        day = performed_on or gym_today(gym.timezone)
        rows = [
            models.WorkoutSet(gym_id=gym.id, member_id=member.id, exercise_id=ex.id, performed_on=day, weight_kg=weight_kg, reps=reps, e1rm_kg=e1rm)
            for _ in range(count)
        ]
        self.db.add_all(rows)
        self.db.commit()
        for r in rows:
            self.db.refresh(r)
        return rows

    def sets(self, member: models.Member, start: date, end: date, limit: int = 200) -> list[models.WorkoutSet]:
        return list(self.db.scalars(
            select(models.WorkoutSet)
            .where(models.WorkoutSet.gym_id == member.gym_id, models.WorkoutSet.member_id == member.id, models.WorkoutSet.performed_on.between(start, end))
            .order_by(models.WorkoutSet.performed_on.desc(), models.WorkoutSet.created_at.desc())
            .limit(min(limit, 500))
        ).unique())

    def get_set(self, gym_id: str, set_id: str) -> models.WorkoutSet:
        s = self.db.get(models.WorkoutSet, set_id)
        if not s or s.gym_id != gym_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Set not found")
        return s

    def delete_set(self, s: models.WorkoutSet) -> None:
        self.db.delete(s)
        self.db.commit()

    def progress(self, gym: models.Gym, member: models.Member, weeks: int) -> dict:
        to_week = week_start(gym_today(gym.timezone))
        from_week = to_week - timedelta(weeks=weeks - 1)
        sets = list(self.db.scalars(
            select(models.WorkoutSet).where(
                models.WorkoutSet.gym_id == gym.id,
                models.WorkoutSet.member_id == member.id,
                models.WorkoutSet.performed_on.between(from_week, to_week + timedelta(days=6)),
            )
        ).unique())
        exercises, muscles = build_progress(sets)
        return {"member_id": member.id, "from_week": from_week, "to_week": to_week, "exercises": exercises, "muscles": muscles}
