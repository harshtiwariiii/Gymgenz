"""The member's home screen: visits this week and month, the weekly streak, when to weigh
in next, one strength line and today's calories. Everything is read, nothing is saved."""

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import models
from app.core.timeutils import gym_day_bounds_utc, gym_today, gym_zone, week_start
from app.repositories.domain import MembershipRepository
from app.services.attendance_service import membership_state
from app.services.strength_service import StrengthService

# Once a week is enough to keep a weight; two or three times shows a gain or loss sooner.
WEIGH_EVERY_DAYS = {"gain": 3, "lose": 3}
WEIGH_EVERY_DEFAULT = 7
STRENGTH_WEEKS = 8
STEADY_PCT = Decimal(5)  # a smaller change is within the estimate's own error


def visit_summary(days: set[date], today: date, target: int | None) -> dict:
    """days: the dates the member checked in. A week counts for the streak when it reached
    the target (one day without a target). This week counts once it has; until then it
    can't break the streak."""
    this_week = week_start(today)
    per_week: dict[date, int] = {}
    for d in days:
        per_week[week_start(d)] = per_week.get(week_start(d), 0) + 1
    met = {wk for wk, n in per_week.items() if n >= (target or 1)}
    streak, wk = 0, this_week if this_week in met else this_week - timedelta(weeks=1)
    while wk in met:
        streak += 1
        wk -= timedelta(weeks=1)
    return {
        "total_days": len(days),
        "week_days": sorted(d for d in days if week_start(d) == this_week),
        "days_target": target,
        "streak_weeks": streak,
        "days_this_month": sum(1 for d in days if (d.year, d.month) == (today.year, today.month)),
    }


def next_weigh_in(last_on: date | None, goal: str | None, today: date) -> date:
    if last_on is None:
        return today
    return max(today, last_on + timedelta(days=WEIGH_EVERY_DAYS.get(goal, WEIGH_EVERY_DEFAULT)))


def pick_strength(exercises: list[dict]) -> dict | None:
    """One line for the home screen, from StrengthService.progress(): the exercise trained
    in the most weeks, then with the most sets, then by name."""
    if not exercises:
        return None
    ep = min(exercises, key=lambda e: (-len(e["weeks"]), -sum(w["sets"] for w in e["weeks"]), e["exercise_name"]))
    first, latest = ep["first_e1rm_kg"], ep["latest_e1rm_kg"]
    change = latest - first if len(ep["weeks"]) > 1 else None
    return {
        "exercise_id": ep["exercise_id"], "exercise_name": ep["exercise_name"], "latest_e1rm_kg": latest, "change_kg": change,
        "steady": change is not None and first > 0 and abs(change) / first * 100 < STEADY_PCT,
        "points": [{"week_start": w["week_start"], "best_e1rm_kg": w["best_e1rm_kg"]} for w in ep["weeks"]],
    }


class HomeService:
    def __init__(self, db: Session):
        self.db = db

    def checked_in_at(self, gym: models.Gym, member: models.Member, today: date) -> datetime | None:
        """The member's first visit today, on the gym's clock. One small query: the phone
        asks every few seconds while the member's code is on the screen."""
        visit = models.AttendanceRecord
        start, end = gym_day_bounds_utc(gym.timezone, today)
        at = self.db.scalar(select(func.min(visit.check_in_time)).where(
            visit.gym_id == gym.id, visit.member_id == member.id, visit.check_in_time >= start, visit.check_in_time < end))
        return at.replace(tzinfo=UTC) if at and not at.tzinfo else at  # SQLite drops the zone

    def home(self, gym: models.Gym, member: models.Member) -> dict:
        today, zone = gym_today(gym.timezone), gym_zone(gym.timezone)
        visit, body, food = models.AttendanceRecord, models.BodyLog, models.FoodLog
        checked_in = self.db.scalars(
            select(visit.check_in_time).where(visit.gym_id == gym.id, visit.member_id == member.id).order_by(visit.check_in_time))
        times = [t if t.tzinfo else t.replace(tzinfo=UTC) for t in checked_in]  # SQLite drops the zone
        dates = [t.astimezone(zone).date() for t in times]
        last = self.db.execute(
            select(body.logged_on, body.weight_kg)
            .where(body.gym_id == gym.id, body.member_id == member.id, body.weight_kg.is_not(None))
            .order_by(body.logged_on.desc()).limit(1)
        ).first()
        eaten = self.db.scalar(select(func.sum(food.kcal)).where(food.gym_id == gym.id, food.member_id == member.id, food.log_date == today))
        membership, _ = MembershipRepository(self.db).on_day(gym.id, member.id, today)
        return {
            "today": today,
            "checked_in_at": next((t for t, d in zip(times, dates, strict=True) if d == today), None),
            "visits": visit_summary(set(dates), today, member.training_days_per_week),
            "membership_state": membership_state(membership, today),
            "weight": {
                "weight_kg": last.weight_kg if last else member.body_weight_kg,
                "logged_on": last.logged_on if last else None,
                "next_on": next_weigh_in(last.logged_on if last else None, member.weight_goal, today),
            },
            "strength": pick_strength(StrengthService(self.db).progress(gym, member, STRENGTH_WEEKS)["exercises"]),
            "food": {"target_kcal": member.daily_kcal_target, "eaten_kcal": eaten or Decimal(0)},
        }
