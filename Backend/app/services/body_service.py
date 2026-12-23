"""Body weight and tape measurements over time.

One body log per member per day; any field can be empty. Members.body_weight_kg
always mirrors the latest weigh-in, so forms and lists keep working.

Trend maths:
* Daily weight swings 1 to 2 kg with water, salt and food, so the chart shows a
  7-day average: the mean of the weigh-ins in the 7 days ending that day.
* Weekly rate = slope of a least-squares line through the weigh-ins of the last
  28 days (kg per week), and that slope as a % of the latest average weight.
  It needs 3 weigh-ins at least 7 days apart, so 2 noisy days can't fake a trend.
* Pace guidance per goal, as a % of body weight per week:
    gain      0.1 to 0.5 %  (lean gain: mostly muscle, little fat)
    lose      0.25 to 1 %   (fat loss that keeps muscle)
    maintain  within 0.25 %
* Protein: grams eaten per kg of body weight, averaged over the days of the last
  7 that have food logged. 1.6 to 2.2 g/kg is the range shown to help muscle gain.
"""

from bisect import bisect_right
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import models
from app.core.timeutils import gym_today
from app.services import audit

FIELDS = ("weight_kg", "waist_cm", "chest_cm", "arm_cm", "thigh_cm")
MEASUREMENTS = ("waist_cm", "chest_cm", "arm_cm", "thigh_cm")
PACE = {"gain": (Decimal("0.1"), Decimal("0.5")), "lose": (Decimal("-1.0"), Decimal("-0.25")), "maintain": (Decimal("-0.25"), Decimal("0.25"))}
PROTEIN_RANGE = (Decimal("1.6"), Decimal("2.2"))
TREND_DAYS = 28


def _q(value, step="0.01") -> Decimal:
    return Decimal(value).quantize(Decimal(step), rounding=ROUND_HALF_UP)


class WeightTimeline:
    """Body weight on any day: the latest weigh-in on or before it. Days before the
    first weigh-in use the first one (closer to the truth than nothing); with no
    weigh-ins at all, the weight saved on the member record."""

    def __init__(self, points: list[tuple[date, Decimal]], fallback: Decimal | None = None):
        self.points = sorted(points)
        self.days = [d for d, _ in self.points]
        self.fallback = fallback

    def on(self, day: date) -> Decimal | None:
        if not self.points:
            return Decimal(self.fallback) if self.fallback is not None else None
        i = bisect_right(self.days, day)
        return Decimal(self.points[i - 1][1] if i else self.points[0][1])


def rolling_average(points: list[tuple[date, Decimal]], days: int = 7) -> list[Decimal]:
    """For each weigh-in, the mean of the weigh-ins in the `days` days ending that day."""
    out = []
    for i, (day, _) in enumerate(points):
        window = [w for d, w in points[: i + 1] if (day - d).days < days]
        out.append(_q(sum(window) / len(window)))
    return out


def weekly_rate(points: list[tuple[date, Decimal]], end: date, days: int = TREND_DAYS) -> Decimal | None:
    """Least-squares slope in kg per week over the weigh-ins of the last `days` days."""
    recent = [(d, w) for d, w in points if 0 <= (end - d).days < days]
    if len(recent) < 3 or (recent[-1][0] - recent[0][0]).days < 7:
        return None
    xs = [Decimal((d - recent[0][0]).days) for d, _ in recent]
    ys = [Decimal(w) for _, w in recent]
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    sxx = sum((x - mx) ** 2 for x in xs)
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys, strict=False))
    return _q(sxy / sxx * 7) if sxx else None


def pace_verdict(goal: str | None, rate_pct: Decimal | None) -> tuple[str, str]:
    """(tone, advice) for a weekly rate in % of body weight. tone: good | warn | info."""
    if rate_pct is None:
        return "info", "Weigh in at least 3 times over a week or more to see your trend. Same time of day is best: morning, after the toilet, before food."
    if goal is None:
        return "info", "Set a goal (gain, lose or keep) to get advice on your pace."
    low, high = PACE[goal]
    if goal == "gain":
        if rate_pct < low:
            return "warn", "Gaining slower than 0.1% a week. To build muscle, eat about 200 kcal more a day (a glass of milk and a banana)."
        if rate_pct > high:
            return "warn", "Gaining over 0.5% a week: much of the extra is likely fat. Eat about 200 kcal less a day."
        return "good", "Lean-gain pace (0.1 to 0.5% a week): most of the gain can be muscle. Keep adding weight or reps in the gym."
    if goal == "lose":
        if rate_pct > high:
            return "warn", "Losing less than 0.25% a week. Eat about 200 to 300 kcal less a day or walk more (8,000+ steps)."
        if rate_pct < low:
            return "warn", "Losing over 1% a week risks losing muscle too. Eat a little more and keep protein high."
        return "good", "Good fat-loss pace (0.25 to 1% a week) that keeps muscle. Keep protein high and keep lifting heavy."
    if rate_pct < low or rate_pct > high:
        return "warn", f"Weight is drifting {'up' if rate_pct > 0 else 'down'} ({rate_pct:+}% a week). Adjust food by about 150 kcal a day."
    return "good", "Weight is steady. Strength gains now are mostly better technique and muscle."


def protein_verdict(per_kg: Decimal | None) -> str | None:
    if per_kg is None:
        return None
    low, high = PROTEIN_RANGE
    if per_kg < low:
        return f"Below {low} g per kg. Add a protein food to two meals (paneer, eggs, dal, curd, chicken or whey)."
    if per_kg > high:
        return f"Above {high} g per kg: more than muscle needs. That is fine if you like it."
    return f"In the {low} to {high} g per kg range that helps muscle grow."


class BodyService:
    def __init__(self, db: Session):
        self.db = db

    def _logs(self, member: models.Member, start: date | None = None, end: date | None = None) -> list[models.BodyLog]:
        stmt = select(models.BodyLog).where(models.BodyLog.gym_id == member.gym_id, models.BodyLog.member_id == member.id)
        if start:
            stmt = stmt.where(models.BodyLog.logged_on >= start)
        if end:
            stmt = stmt.where(models.BodyLog.logged_on <= end)
        return list(self.db.scalars(stmt.order_by(models.BodyLog.logged_on)))

    def timeline(self, member: models.Member) -> WeightTimeline:
        rows = self.db.execute(
            select(models.BodyLog.logged_on, models.BodyLog.weight_kg)
            .where(models.BodyLog.gym_id == member.gym_id, models.BodyLog.member_id == member.id, models.BodyLog.weight_kg.isnot(None))
        ).all()
        return WeightTimeline([(d, Decimal(w)) for d, w in rows], member.body_weight_kg)

    def _sync_member(self, member: models.Member) -> None:
        latest = self.db.scalar(
            select(models.BodyLog.weight_kg)
            .where(models.BodyLog.gym_id == member.gym_id, models.BodyLog.member_id == member.id, models.BodyLog.weight_kg.isnot(None))
            .order_by(models.BodyLog.logged_on.desc())
            .limit(1)
        )
        if latest is not None:
            member.body_weight_kg = latest

    def rescore_bodyweight_sets(self, member: models.Member, from_day: date) -> int:
        """Pull-ups, dips and push-ups lift the body, so their load and e1RM follow the
        weight logged for their day. Called after a weigh-in changes."""
        timeline = self.timeline(member)
        sets = list(self.db.scalars(
            select(models.WorkoutSet)
            .join(models.Exercise, models.Exercise.id == models.WorkoutSet.exercise_id)
            .where(models.WorkoutSet.gym_id == member.gym_id, models.WorkoutSet.member_id == member.id,
                   models.WorkoutSet.performed_on >= from_day, models.Exercise.equipment == "bodyweight")
        ).unique())
        from app.services.strength_service import estimate_1rm
        for s in sets:
            body = timeline.on(s.performed_on)
            if body is None:
                continue
            s.load_kg = _q(Decimal(s.weight_kg) + body)
            s.e1rm_kg = estimate_1rm(s.load_kg, s.reps, s.reps_left)
        return len(sets)

    def upsert(self, gym: models.Gym, member: models.Member, day: date | None, values: dict, actor: models.User | None, commit: bool = True) -> models.BodyLog:
        """Save one day's entry. Fields sent replace that day's values; fields left out stay."""
        day = day or gym_today(gym.timezone)
        if day > gym_today(gym.timezone):
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Date can't be in the future")
        values = {k: v for k, v in values.items() if k in FIELDS and v is not None}
        if not values:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Enter a weight or at least one measurement")
        log = self.db.scalar(select(models.BodyLog).where(models.BodyLog.member_id == member.id, models.BodyLog.logged_on == day))
        if log is None:
            log = models.BodyLog(gym_id=gym.id, member_id=member.id, logged_on=day)
            self.db.add(log)
        weight_changed = "weight_kg" in values and log.weight_kg != values["weight_kg"]
        for key, value in values.items():
            setattr(log, key, value)
        self.db.flush()
        if weight_changed:
            self._sync_member(member)
            self.rescore_bodyweight_sets(member, day)
        if actor is not None:
            detail = ", ".join(f"{k.split('_')[0]} {v}" for k, v in values.items())
            audit.record(self.db, gym.id, actor, "member.body_log", "member", member.id, f"{day}: {detail}")
        if commit:
            self.db.commit()
            self.db.refresh(log)
        return log

    def get(self, gym_id: str, log_id: str) -> models.BodyLog:
        log = self.db.get(models.BodyLog, log_id)
        if not log or log.gym_id != gym_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Entry not found")
        return log

    def delete(self, member: models.Member, log: models.BodyLog, actor: models.User) -> None:
        day, had_weight = log.logged_on, log.weight_kg is not None
        self.db.delete(log)
        self.db.flush()
        if had_weight:
            self._sync_member(member)
            self.rescore_bodyweight_sets(member, day)
        audit.record(self.db, member.gym_id, actor, "member.body_log_delete", "member", member.id, str(day))
        self.db.commit()

    def set_goal(self, member: models.Member, goal: str | None, target: Decimal | None, actor: models.User) -> None:
        member.weight_goal = goal
        member.target_weight_kg = target
        audit.record(self.db, member.gym_id, actor, "member.weight_goal", "member", member.id, f"{goal or 'none'} {target or ''}".strip())
        self.db.commit()

    def _protein(self, member: models.Member, today: date) -> tuple[Decimal | None, int]:
        """Average grams of protein a day over the logged days of the last 7."""
        rows = self.db.execute(
            select(models.FoodLog.log_date, func.sum(models.FoodLog.protein_g))
            .where(models.FoodLog.gym_id == member.gym_id, models.FoodLog.member_id == member.id,
                   models.FoodLog.log_date.between(today - timedelta(days=6), today))
            .group_by(models.FoodLog.log_date)
        ).all()
        days = [Decimal(str(p or 0)) for _, p in rows if p]
        return (_q(sum(days) / len(days), "0.1"), len(days)) if days else (None, 0)

    def summary(self, gym: models.Gym, member: models.Member, days: int) -> dict:
        today = gym_today(gym.timezone)
        start = today - timedelta(days=days - 1)
        logs = self._logs(member)  # all of them: averages and trends look back past the range
        weights = [(log.logged_on, Decimal(log.weight_kg)) for log in logs if log.weight_kg is not None]
        averages = rolling_average(weights)
        points = [
            {"logged_on": d, "weight_kg": w, "avg7_kg": a}
            for (d, w), a in zip(weights, averages, strict=False) if d >= start
        ]
        latest_avg = averages[-1] if averages else None

        def avg_before(day: date) -> Decimal | None:
            found = [a for (d, _), a in zip(weights, averages, strict=False) if d <= day]
            return found[-1] if found else None

        rate_kg = weekly_rate(weights, today)
        rate_pct = _q(rate_kg / latest_avg * 100) if rate_kg is not None and latest_avg else None
        tone, advice = pace_verdict(member.weight_goal, rate_pct)
        weeks_to_target = None
        if member.target_weight_kg and latest_avg and rate_kg:
            gap = Decimal(member.target_weight_kg) - latest_avg
            if gap and (gap > 0) == (rate_kg > 0):
                weeks_to_target = int((gap / rate_kg).to_integral_value(rounding=ROUND_HALF_UP))

        def change(back: int) -> Decimal | None:
            before = avg_before(today - timedelta(days=back))
            return _q(latest_avg - before) if latest_avg is not None and before is not None and weights[0][0] <= today - timedelta(days=back) else None

        measurements = []
        for field in MEASUREMENTS:
            series = [(log.logged_on, Decimal(getattr(log, field))) for log in logs if getattr(log, field) is not None]
            if not series:
                continue
            in_range = [p for p in series if p[0] >= start] or series[-1:]
            measurements.append({
                "field": field,
                "latest": series[-1][1],
                "latest_on": series[-1][0],
                "first": in_range[0][1],
                "first_on": in_range[0][0],
                "change": _q(series[-1][1] - in_range[0][1], "0.1"),
            })

        protein_g, protein_days = self._protein(member, today)
        current = latest_avg or (Decimal(member.body_weight_kg) if member.body_weight_kg else None)
        per_kg = _q(protein_g / current) if protein_g is not None and current else None
        return {
            "member_id": member.id,
            "goal": member.weight_goal,
            "target_weight_kg": member.target_weight_kg,
            "latest_weight_kg": weights[-1][1] if weights else member.body_weight_kg,
            "latest_on": weights[-1][0] if weights else None,
            "avg7_kg": latest_avg,
            "change_7d_kg": change(7),
            "change_30d_kg": change(30),
            "weekly_rate_kg": rate_kg,
            "weekly_rate_pct": rate_pct,
            "pace": tone,
            "advice": advice,
            "weeks_to_target": weeks_to_target,
            "protein_g_per_day": protein_g,
            "protein_days": protein_days,
            "protein_g_per_kg": per_kg,
            "protein_advice": protein_verdict(per_kg),
            "points": points,
            "measurements": measurements,
            "entries": [log for log in reversed(logs) if log.logged_on >= start],
        }
