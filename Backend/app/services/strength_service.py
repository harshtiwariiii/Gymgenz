"""Strength tracker.

Strength is measured as an estimated one-rep max (e1RM), the mean of the Epley and
Brzycki formulas:
    r    = reps + reps_left, at most 12
    e1RM = load x ((1 + r / 30) + 36 / (37 - r)) / 2        (load itself when r <= 1)
reps_left is the member's answer to "How many more could you do?" after a set (0 to 3,
3 meaning 3 or more); not asked counts as 0. Epley reads high and Brzycki low at the
ends of the range, and they agree at 10 reps (4/3 of the load), so the mean is steadier.
Rep-max formulas lose accuracy past about 12 reps, so r above 12 counts as 12.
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
from datetime import UTC, date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

from fastapi import HTTPException, status
from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from app import models
from app.core.timeutils import gym_today, week_start
from app.models import new_id
from app.services import audit, quicklog
from app.services.body_service import BodyService, WeightTimeline
from app.services.quicklog import format_sets

MUSCLES = ("chest", "back", "shoulders", "biceps", "triceps", "forearms", "quads", "hamstrings", "glutes", "calves", "core")
TWO_DP = Decimal("0.01")
ONE_DP = Decimal("0.1")
MAX_COUNTED_REPS = 12
MAX_OWN_EXERCISES = 50  # per member
HELPER_WEIGHT = Decimal("0.5")


def _q(value, step=TWO_DP) -> Decimal:
    return Decimal(value).quantize(step, rounding=ROUND_HALF_UP)


def estimate_1rm(load_kg: Decimal, reps: int, reps_left: int | None = None) -> Decimal:
    load = Decimal(load_kg)
    r = min(reps + (reps_left or 0), MAX_COUNTED_REPS)
    if r <= 1:
        return _q(load)
    # ((1 + r/30) + 36/(37 - r)) / 2 over one denominator, so the only rounding is the last
    # one: a value like 75.625 is exactly half and rounds up, not down by a stray digit.
    return _q(load * ((30 + r) * (37 - r) + 1080) / (60 * (37 - r)))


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
        "reps_left": s.reps_left,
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


def _in_order(now: datetime, i: int) -> datetime:
    """Sets saved together share one database timestamp; a microsecond apart they keep
    the order they were typed in (lists, "repeat last workout")."""
    return now + timedelta(microseconds=i)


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

    def exercises(self, gym_id: str, muscle: str | None, member: models.Member | None = None) -> list[models.Exercise]:
        """The shared catalogue and the gym's list, plus the member's own when a member is given."""
        visible = [models.Exercise.gym_id.is_(None), and_(models.Exercise.gym_id == gym_id, models.Exercise.member_id.is_(None))]
        if member is not None:
            visible.append(and_(models.Exercise.gym_id == gym_id, models.Exercise.member_id == member.id))
        stmt = select(models.Exercise).where(or_(*visible))
        if muscle:
            stmt = stmt.where(models.Exercise.primary_muscle == muscle)
        return list(self.db.scalars(stmt.order_by(models.Exercise.primary_muscle, models.Exercise.name)))

    def visible_exercise(self, gym_id: str, exercise_id: str, member: models.Member | None) -> models.Exercise:
        """Shared, the gym's, or this member's own. Anything else is a 404, so another
        member's own exercise can't even be found."""
        ex = self.db.get(models.Exercise, exercise_id)
        if not ex or ex.gym_id not in (None, gym_id) or (ex.member_id is not None and (member is None or ex.member_id != member.id)):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Exercise not found")
        return ex

    def _name_taken(self, gym_id: str, name: str, member_id: str | None, except_id: str | None = None) -> None:
        """Names are compared ignoring case. A gym exercise is checked against the gym's list;
        a member's own against her own and the gym's list. Other members' own names are never
        checked, so a refusal can't give them away."""
        def clash(where) -> bool:
            stmt = select(models.Exercise.id).where(where, func.lower(models.Exercise.name) == name.lower())
            if except_id:
                stmt = stmt.where(models.Exercise.id != except_id)
            return self.db.scalar(stmt.limit(1)) is not None

        if member_id and clash(models.Exercise.member_id == member_id):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="You already have an exercise with this name")
        if clash(and_(models.Exercise.gym_id == gym_id, models.Exercise.member_id.is_(None))):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="An exercise with this name already exists in your gym")

    @staticmethod
    def _store(data: dict) -> dict:
        data = dict(data)
        if "secondary_muscles" in data:
            helpers = [m for m in dict.fromkeys(data["secondary_muscles"] or []) if m != data.get("primary_muscle")]
            data["secondary_muscles"] = ",".join(helpers)
        return data

    def create_exercise(self, gym_id: str, data: dict, actor: models.User, member: models.Member | None) -> models.Exercise:
        """With a member: that member's own exercise. Without: one for the gym's list."""
        if member is not None:
            own = int(self.db.scalar(select(func.count()).select_from(models.Exercise).where(models.Exercise.member_id == member.id)) or 0)
            if own >= MAX_OWN_EXERCISES:
                raise HTTPException(status_code=status.HTTP_409_CONFLICT,
                                    detail=f"You can have up to {MAX_OWN_EXERCISES} of your own exercises. Delete one you no longer use first.")
        self._name_taken(gym_id, data["name"], member.id if member else None)
        ex = models.Exercise(**self._store(data), id=new_id(), gym_id=gym_id, member_id=member.id if member else None)
        self.db.add(ex)
        # A member's own exercise is personal data: its name stays out of the activity log.
        audit.record(self.db, gym_id, actor, "exercise.create", "exercise", ex.id, data["name"] if member is None else None)
        self.db.commit()
        self.db.refresh(ex)
        return ex

    def editable_exercise(self, gym_id: str, exercise_id: str, member: models.Member | None, coach: bool) -> models.Exercise:
        """Own exercises: their member, and owner and trainers who opened that member.
        The gym's list: owner and trainers. The shared catalogue: nobody."""
        ex = self.visible_exercise(gym_id, exercise_id, member)
        if ex.gym_id is None:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Shared catalogue exercises can't be changed. Add your own version instead.")
        if ex.member_id is None and not coach:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                                detail="Only the gym's owner and trainers can change the gym's exercises. Add your own version instead.")
        return ex

    def update_exercise(self, gym_id: str, exercise_id: str, data: dict, actor: models.User, member: models.Member | None, coach: bool) -> models.Exercise:
        """Past sets keep their saved e1RM; muscle grouping follows the new values."""
        ex = self.editable_exercise(gym_id, exercise_id, member, coach)
        if data.get("name"):
            self._name_taken(gym_id, data["name"], ex.member_id, ex.id)
        data = self._store({**data, "primary_muscle": data.get("primary_muscle") or ex.primary_muscle})
        for key, value in data.items():
            if value is not None or key == "name_hi":
                setattr(ex, key, value)
        audit.record(self.db, gym_id, actor, "exercise.update", "exercise", ex.id, ", ".join(sorted(data)))
        self.db.commit()
        self.db.refresh(ex)
        return ex

    def delete_exercise(self, gym_id: str, exercise_id: str, actor: models.User, member: models.Member | None, coach: bool) -> None:
        ex = self.editable_exercise(gym_id, exercise_id, member, coach)
        used = int(self.db.scalar(select(func.count()).select_from(models.WorkoutSet).where(models.WorkoutSet.exercise_id == ex.id)) or 0)
        if used:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"{used} logged set{'s' if used > 1 else ''} use this exercise, so it can't be deleted. Rename it instead.",
            )
        audit.record(self.db, gym_id, actor, "exercise.delete", "exercise", ex.id, ex.name if ex.member_id is None else None)
        self.db.delete(ex)
        self.db.commit()

    def log_sets(self, gym: models.Gym, member: models.Member, exercise_id: str, weight_kg: Decimal, reps: int, performed_on: date | None, count: int,
                 reps_left: int | None = None) -> list[models.WorkoutSet]:
        ex = self.visible_exercise(gym.id, exercise_id, member)
        day = performed_on or gym_today(gym.timezone)
        if day > gym_today(gym.timezone):
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Date can't be in the future")
        load = self._load_moved(ex, member, day, weight_kg)
        e1rm = estimate_1rm(load, reps, reps_left)
        now = datetime.now(UTC)
        rows = [
            models.WorkoutSet(gym_id=gym.id, member_id=member.id, exercise_id=ex.id, performed_on=day, weight_kg=weight_kg, reps=reps, reps_left=reps_left,
                              e1rm_kg=e1rm, load_kg=_q(load), created_at=_in_order(now, i))
            for i in range(count)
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

    def _load_moved(self, ex: models.Exercise, member: models.Member, day: date, weight_kg: Decimal) -> Decimal:
        """Weight moved: the weight on the bar, plus body weight on that day (not today's)
        for bodyweight exercises."""
        load = Decimal(weight_kg)
        if ex.equipment == "bodyweight":
            body = BodyService(self.db).timeline(member).on(day)
            if body is None:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=f"{ex.name} lifts your body weight. Save the member's body weight first, so strength is counted correctly.",
                )
            load += body
        return load

    def update_set(self, s: models.WorkoutSet, member: models.Member, changes: dict) -> models.WorkoutSet:
        """Edit weight, reps or reps_left of a saved set and work its strength out again.
        Fields not in changes stay; reps_left None clears the answer."""
        weight = changes.get("weight_kg", s.weight_kg)
        reps = changes.get("reps", s.reps)
        reps_left = changes.get("reps_left", s.reps_left)
        load = self._load_moved(s.exercise, member, s.performed_on, weight)  # may refuse: then nothing has changed
        s.weight_kg, s.reps, s.reps_left = weight, reps, reps_left
        s.load_kg, s.e1rm_kg = _q(load), estimate_1rm(load, reps, reps_left)
        self.db.commit()
        self.db.refresh(s)
        return s

    def delete_set(self, s: models.WorkoutSet) -> None:
        self.db.delete(s)
        self.db.commit()

    def _mine(self, member: models.Member):
        return (models.WorkoutSet.gym_id == member.gym_id, models.WorkoutSet.member_id == member.id)

    def progress(self, gym: models.Gym, member: models.Member, weeks: int) -> dict:
        to_week = week_start(gym_today(gym.timezone))
        from_week = to_week - timedelta(weeks=weeks - 1)
        first = self.db.scalar(select(func.min(models.WorkoutSet.performed_on)).where(*self._mine(member)))
        if first is not None and week_start(first) > from_week:
            from_week = week_start(first)  # "all time" and long ranges start at the first workout
        sets = list(self.db.scalars(
            select(models.WorkoutSet).where(
                models.WorkoutSet.gym_id == gym.id,
                models.WorkoutSet.member_id == member.id,
                models.WorkoutSet.performed_on.between(from_week, to_week + timedelta(days=6)),
            )
        ).unique())
        exercises, muscles = build_progress(sets)
        return {"member_id": member.id, "body_weight_kg": member.body_weight_kg, "from_week": from_week, "to_week": to_week, "exercises": exercises, "muscles": muscles}

    # --- Insights, quick typed logging --------------------------------------------

    def insights(self, gym: models.Gym, member: models.Member, weeks: int) -> dict:
        from app.services.insights import build_insights
        rows = self.db.execute(
            select(models.WorkoutSet.exercise_id, models.WorkoutSet.performed_on, models.WorkoutSet.weight_kg, models.WorkoutSet.load_kg,
                   models.WorkoutSet.reps, models.WorkoutSet.e1rm_kg)
            .where(*self._mine(member))
            .order_by(models.WorkoutSet.performed_on, models.WorkoutSet.created_at, models.WorkoutSet.id)
        ).all()
        exercises = {e.id: e for e in self.exercises(gym.id, None, member)}
        timeline = BodyService(self.db).timeline(member)
        data = build_insights(rows, exercises, gym_today(gym.timezone), timeline.on, weeks, member.sex, member.training_days_per_week)
        today = gym_today(gym.timezone)
        profile = {"experience": member.experience, "sex": member.sex, "age": today.year - member.birth_year if member.birth_year else None,
                   "height_cm": member.height_cm, "training_days_per_week": member.training_days_per_week, "weight_goal": member.weight_goal}
        return {"member_id": member.id, "body_weight_kg": timeline.on(today), "profile": profile, **data}

    def _last_session(self, member: models.Member, exercise_id: str, before: date) -> tuple[date, list[tuple[Decimal, int]]] | None:
        day = self.db.scalar(select(func.max(models.WorkoutSet.performed_on)).where(
            *self._mine(member), models.WorkoutSet.exercise_id == exercise_id, models.WorkoutSet.performed_on < before))
        if day is None:
            return None
        sets = self.db.execute(
            select(models.WorkoutSet.weight_kg, models.WorkoutSet.reps)
            .where(*self._mine(member), models.WorkoutSet.exercise_id == exercise_id, models.WorkoutSet.performed_on == day)
            .order_by(models.WorkoutSet.created_at, models.WorkoutSet.id)
        ).all()
        return day, [(Decimal(w), r) for w, r in sets]

    def last_time(self, gym: models.Gym, member: models.Member, exercise_id: str) -> dict:
        """For the log screen: the sets of the last day before today, and the best e1RM
        before today (None the first time, so the first log is never a "record")."""
        ex = self.visible_exercise(gym.id, exercise_id, member)
        today = gym_today(gym.timezone)
        last = self._last_session(member, ex.id, today)
        best = self.db.scalar(select(func.max(models.WorkoutSet.e1rm_kg)).where(
            *self._mine(member), models.WorkoutSet.exercise_id == ex.id, models.WorkoutSet.performed_on < today))
        return {
            "performed_on": last[0] if last else None,
            "sets": [{"weight_kg": w, "reps": r} for w, r in last[1]] if last else [],
            "best_e1rm_kg": _q(best) if best is not None else None,
        }

    def last_workout(self, gym: models.Gym, member: models.Member) -> dict:
        """The latest training day as quick-log text, to repeat it."""
        day = self.db.scalar(select(func.max(models.WorkoutSet.performed_on)).where(*self._mine(member)))
        if day is None:
            return {"performed_on": None, "text": ""}
        sets = list(self.db.scalars(
            select(models.WorkoutSet).where(*self._mine(member), models.WorkoutSet.performed_on == day)
            .order_by(models.WorkoutSet.created_at, models.WorkoutSet.id)
        ).unique())
        grouped: dict[str, list[models.WorkoutSet]] = {}
        for s in sets:
            grouped.setdefault(s.exercise_id, []).append(s)
        lines = [f"{g[0].exercise.name} {format_sets([(Decimal(s.weight_kg), s.reps) for s in g], g[0].exercise.equipment == 'bodyweight')}" for g in grouped.values()]
        return {"performed_on": day, "text": "\n".join(lines)}

    def quick_log(self, gym: models.Gym, member: models.Member, text: str, performed_on: date | None, dry_run: bool, actor: models.User) -> dict:
        """Read typed lines ("bench 60x8x3"); preview them, or save them all at once."""
        today = gym_today(gym.timezone)
        start = performed_on or today
        if start > today:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Date can't be in the future")
        parsed = quicklog.parse(text, self.exercises(gym.id, None, member), start, today)
        body_service = BodyService(self.db)
        saved_weights = body_service.timeline(member)
        typed = {line.day: line.body["weight_kg"] for line in parsed if line.kind == "body" and "weight_kg" in line.body}
        timeline = WeightTimeline([*((d, w) for d, w in saved_weights.points if d not in typed), *typed.items()], member.body_weight_kg)

        ex_ids = {line.exercise.id for line in parsed if line.kind == "sets"}
        record: dict[str, Decimal] = dict(self.db.execute(
            select(models.WorkoutSet.exercise_id, func.max(models.WorkoutSet.e1rm_kg))
            .where(*self._mine(member), models.WorkoutSet.exercise_id.in_(ex_ids)).group_by(models.WorkoutSet.exercise_id)
        ).all()) if ex_ids else {}
        record = {k: Decimal(v) for k, v in record.items()}
        last_cache: dict[tuple[str, date], tuple | None] = {}
        out, new_prs = [], []
        for line in parsed:
            row = {"line_no": line.line_no, "text": line.text, "kind": line.kind, "performed_on": line.day, "exercise_id": None, "exercise_name": None,
                   "primary_muscle": None, "sets": [], "body": line.body or None, "note": line.note, "error": line.error, "last": None, "next": None, "new_pr": False}
            ex = line.exercise
            if ex is not None:
                row.update(exercise_id=ex.id, exercise_name=ex.name, primary_muscle=ex.primary_muscle)
            if line.kind == "sets":
                body = timeline.on(line.day) if ex.equipment == "bodyweight" else Decimal(0)
                if body is None:
                    row["error"] = f"{ex.name} lifts your body weight. Add a line like “bw 70” first, or save your weight under Body."
                else:
                    for s in line.sets:
                        load = _q(s.weight_kg + body)
                        row["sets"].append({"weight_kg": s.weight_kg, "reps": s.reps, "load_kg": load, "e1rm_kg": estimate_1rm(load, s.reps)})
                    top = max(s["e1rm_kg"] for s in row["sets"])
                    if ex.id in record and top > record[ex.id]:
                        row["new_pr"] = True
                        new_prs.append(ex.name)
                    record[ex.id] = max(record.get(ex.id, top), top)
                key = (ex.id, line.day)
                if key not in last_cache:
                    last_cache[key] = self._last_session(member, ex.id, line.day)
                last = last_cache[key]
                if last:
                    row["last"] = f"{last[0].day} {last[0]:%b}: {quicklog.format_sets(last[1], ex.equipment == 'bodyweight')}"
                    from app.services.insights import next_hint
                    hint = next_hint(ex, last[1])
                    row["next"] = hint["text"] if hint else None
            out.append(row)

        errors = [r for r in out if r["error"]]
        result = {"lines": out, "saved": False, "sets_saved": 0, "body_saved": 0, "errors": len(errors), "new_prs": list(dict.fromkeys(new_prs))}
        if dry_run:
            return result
        if errors:
            first = errors[0]
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=f"Line {first['line_no']} ({first['text']}): {first['error']}")
        to_save = [r for r in out if r["kind"] in ("sets", "body")]
        if not to_save:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Nothing to save. Type a line like: bench 60x8x3")
        for r in to_save:
            if r["kind"] == "body":
                body_service.upsert(gym, member, r["performed_on"], r["body"], actor, commit=False)
                result["body_saved"] += 1
        now = datetime.now(UTC)
        sets = [(r, s) for r in to_save if r["kind"] == "sets" for s in r["sets"]]
        rows = [
            models.WorkoutSet(gym_id=gym.id, member_id=member.id, exercise_id=r["exercise_id"], performed_on=r["performed_on"],
                              weight_kg=s["weight_kg"], reps=s["reps"], load_kg=s["load_kg"], e1rm_kg=s["e1rm_kg"], created_at=_in_order(now, i))
            for i, (r, s) in enumerate(sets)
        ]
        self.db.add_all(rows)
        if rows:
            audit.record(self.db, gym.id, actor, "strength.quick_log", "member", member.id, f"{len(rows)} sets")
        self.db.commit()
        result.update(saved=True, sets_saved=len(rows))
        return result
