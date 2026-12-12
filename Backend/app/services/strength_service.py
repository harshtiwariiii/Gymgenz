"""Strength tracker.

Strength is measured as an estimated one-rep max (e1RM) with the Epley formula:
    e1RM = load x (1 + reps / 30)        (load itself when reps == 1)
Rep-max formulas lose accuracy past about 12 reps, so reps above 12 count as 12.
That gives a safe lower bound: anyone who can do 20 reps can certainly do 12.
For bodyweight exercises the load is the member's body weight plus any added
weight, so the member's body weight must be saved first.

Weekly progress, per exercise:
    best e1RM of each ISO week (Monday start) the exercise was trained,
    change vs the previous trained week (kg and %),
    average weekly gain = slope of a least-squares line through the weekly bests
    (kg per week; % of the line's starting value). Unlike (last - first) / weeks,
    one bad first week or a recent stall doesn't decide the number; with two weeks
    it is the same as last - first.
Volume and top weight use the load actually moved (body weight included for
bodyweight exercises), so push-ups and pull-ups don't show 0 kg.
Per muscle: an exercise counts fully for its main muscle and half for each
helper muscle (bench press: chest 1, triceps and shoulders 0.5). The muscle's
weekly volume and gains are weighted means over those exercises.
"""

from collections import defaultdict
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app import models
from app.core.timeutils import gym_today, week_start
from app.models import new_id
from app.services import audit

MUSCLES = ("chest", "back", "shoulders", "biceps", "triceps", "forearms", "quads", "hamstrings", "glutes", "calves", "core")
TWO_DP = Decimal("0.01")
ONE_DP = Decimal("0.1")
EPLEY_MAX_REPS = 12
HELPER_WEIGHT = Decimal("0.5")


def _q(value, step=TWO_DP) -> Decimal:
    return Decimal(value).quantize(step, rounding=ROUND_HALF_UP)


def epley_e1rm(load_kg: Decimal, reps: int) -> Decimal:
    load = Decimal(load_kg)
    if reps <= 1:
        return _q(load)
    counted = min(reps, EPLEY_MAX_REPS)
    return _q(load * (1 + Decimal(counted) / Decimal(30)))


def set_out(s: models.WorkoutSet) -> dict:
    return {
        "id": s.id,
        "member_id": s.member_id,
        "exercise_id": s.exercise_id,
        "exercise_name": s.exercise.name,
        "primary_muscle": s.exercise.primary_muscle,
        "performed_on": s.performed_on,
        "weight_kg": s.weight_kg,
        "load_kg": s.load_kg,
        "reps": s.reps,
        "e1rm_kg": s.e1rm_kg,
    }


def _mean(values: list[Decimal]) -> Decimal | None:
    return _q(sum(values) / len(values)) if values else None


def _weighted_mean(pairs: list[tuple[Decimal, Decimal]]) -> Decimal | None:
    """pairs of (value, weight)."""
    total = sum((w for _, w in pairs), Decimal(0))
    return _q(sum((v * w for v, w in pairs), Decimal(0)) / total) if total else None


def trend_per_week(points: list[tuple[int, Decimal]]) -> tuple[Decimal, Decimal] | None:
    """(slope per week, fitted value at the first week) of a least-squares line, or None
    when fewer than two different weeks were trained."""
    if len({x for x, _ in points}) < 2:
        return None
    n = Decimal(len(points))
    mean_x = sum((Decimal(x) for x, _ in points), Decimal(0)) / n
    mean_y = sum((y for _, y in points), Decimal(0)) / n
    sxx = sum(((Decimal(x) - mean_x) ** 2 for x, _ in points), Decimal(0))
    sxy = sum(((Decimal(x) - mean_x) * (y - mean_y) for x, y in points), Decimal(0))
    slope = sxy / sxx
    start = mean_y - slope * (mean_x - Decimal(points[0][0]))
    return slope, start


def _load(s) -> Decimal:
    """Weight moved in a set. Sets saved before load_kg existed fall back to weight_kg."""
    load = getattr(s, "load_kg", None)
    return Decimal(load if load is not None else s.weight_kg)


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
                "top_weight_kg": _q(max(_load(s) for s in week_sets)),
                "volume_kg": _q(sum(_load(s) * s.reps for s in week_sets), ONE_DP),
                "sets": len(week_sets),
                "change_kg": change_kg,
                "change_pct": change_pct,
            })
            prev_best = best
        first, latest = rows[0], rows[-1]
        gain_kg = gain_pct = None
        fit = trend_per_week([((r["week_start"] - first["week_start"]).days // 7, r["best_e1rm_kg"]) for r in rows])
        if fit is not None:
            slope, start = fit
            gain_kg = _q(slope)
            gain_pct = _q(slope / start * 100) if start > 0 else None
        exercise_progress.append({
            "exercise_id": ex_id,
            "exercise_name": ex.name,
            "primary_muscle": ex.primary_muscle,
            "_helpers": ex.secondary_list,
            "weeks": rows,
            "first_e1rm_kg": first["best_e1rm_kg"],
            "latest_e1rm_kg": latest["best_e1rm_kg"],
            "avg_weekly_gain_kg": gain_kg,
            "avg_weekly_gain_pct": gain_pct,
        })
    exercise_progress.sort(key=lambda e: (MUSCLES.index(e["primary_muscle"]) if e["primary_muscle"] in MUSCLES else 99, e["exercise_name"]))

    # Each muscle collects (exercise, weight): 1 for the main muscle, 0.5 for helpers.
    by_muscle: dict[str, list[tuple[dict, Decimal]]] = defaultdict(list)
    for ep in exercise_progress:
        by_muscle[ep["primary_muscle"]].append((ep, Decimal(1)))
        for helper in ep.pop("_helpers"):
            if helper != ep["primary_muscle"]:
                by_muscle[helper].append((ep, HELPER_WEIGHT))
    muscle_progress = []
    for muscle, eps in by_muscle.items():
        weekly: dict[date, dict] = defaultdict(lambda: {"volume_kg": Decimal(0), "sets": 0, "changes": []})
        for ep, weight in eps:
            for w in ep["weeks"]:
                bucket = weekly[w["week_start"]]
                bucket["volume_kg"] += w["volume_kg"] * weight
                if weight == 1:
                    bucket["sets"] += w["sets"]
                if w["change_pct"] is not None:
                    bucket["changes"].append((w["change_pct"], weight))
        muscle_progress.append({
            "muscle": muscle,
            "exercises": sum(1 for _, w in eps if w == 1),
            "assisting_exercises": sum(1 for _, w in eps if w != 1),
            "weeks": [
                {"week_start": wk, "volume_kg": _q(b["volume_kg"], ONE_DP), "sets": b["sets"], "avg_change_pct": _weighted_mean(b["changes"])}
                for wk, b in sorted(weekly.items())
            ],
            "avg_weekly_gain_pct": _weighted_mean([(ep["avg_weekly_gain_pct"], w) for ep, w in eps if ep["avg_weekly_gain_pct"] is not None]),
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

    def _name_taken(self, gym_id: str, name: str, except_id: str | None = None) -> None:
        stmt = select(models.Exercise.id).where(models.Exercise.gym_id == gym_id, func.lower(models.Exercise.name) == name.lower())
        if except_id:
            stmt = stmt.where(models.Exercise.id != except_id)
        if self.db.scalar(stmt):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="An exercise with this name already exists in your gym")

    @staticmethod
    def _store(data: dict) -> dict:
        data = dict(data)
        if "secondary_muscles" in data:
            helpers = [m for m in dict.fromkeys(data["secondary_muscles"] or []) if m != data.get("primary_muscle")]
            data["secondary_muscles"] = ",".join(helpers)
        return data

    def create_exercise(self, gym_id: str, data: dict, actor: models.User) -> models.Exercise:
        self._name_taken(gym_id, data["name"])
        ex = models.Exercise(**self._store(data), id=new_id(), gym_id=gym_id)
        self.db.add(ex)
        audit.record(self.db, gym_id, actor, "exercise.create", "exercise", ex.id, data["name"])
        self.db.commit()
        self.db.refresh(ex)
        return ex

    def own_exercise(self, gym_id: str, exercise_id: str) -> models.Exercise:
        ex = self.visible_exercise(gym_id, exercise_id)
        if ex.gym_id is None:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Shared catalogue exercises can't be changed. Add your own version instead.")
        return ex

    def update_exercise(self, gym_id: str, exercise_id: str, data: dict, actor: models.User) -> models.Exercise:
        """Past sets keep their saved e1RM; muscle grouping follows the new values."""
        ex = self.own_exercise(gym_id, exercise_id)
        if data.get("name"):
            self._name_taken(gym_id, data["name"], ex.id)
        data = self._store({**data, "primary_muscle": data.get("primary_muscle") or ex.primary_muscle})
        for key, value in data.items():
            if value is not None or key == "name_hi":
                setattr(ex, key, value)
        audit.record(self.db, gym_id, actor, "exercise.update", "exercise", ex.id, ", ".join(sorted(data)))
        self.db.commit()
        self.db.refresh(ex)
        return ex

    def delete_exercise(self, gym_id: str, exercise_id: str, actor: models.User) -> None:
        ex = self.own_exercise(gym_id, exercise_id)
        used = int(self.db.scalar(select(func.count()).select_from(models.WorkoutSet).where(models.WorkoutSet.exercise_id == ex.id)) or 0)
        if used:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"{used} logged set{'s' if used > 1 else ''} use this exercise, so it can't be deleted. Rename it instead.",
            )
        audit.record(self.db, gym_id, actor, "exercise.delete", "exercise", ex.id, ex.name)
        self.db.delete(ex)
        self.db.commit()

    def log_sets(self, gym: models.Gym, member: models.Member, exercise_id: str, weight_kg: Decimal, reps: int, performed_on: date | None, count: int) -> list[models.WorkoutSet]:
        ex = self.visible_exercise(gym.id, exercise_id)
        day = performed_on or gym_today(gym.timezone)
        if day > gym_today(gym.timezone):
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Date can't be in the future")
        load = Decimal(weight_kg)
        if ex.equipment == "bodyweight":
            if not member.body_weight_kg:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=f"{ex.name} lifts your body weight. Save the member's body weight first, so strength is counted correctly.",
                )
            load += Decimal(member.body_weight_kg)
        e1rm = epley_e1rm(load, reps)
        rows = [
            models.WorkoutSet(gym_id=gym.id, member_id=member.id, exercise_id=ex.id, performed_on=day, weight_kg=weight_kg, reps=reps, e1rm_kg=e1rm, load_kg=_q(load))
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
        return {"member_id": member.id, "body_weight_kg": member.body_weight_kg, "from_week": from_week, "to_week": to_week, "exercises": exercises, "muscles": muscles}
