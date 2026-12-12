"""Calorie tracker.

Each food stores nutrition per 100 g plus a typical serving (katori, bowl, piece).
A log entry stores the grams actually eaten and a snapshot of kcal and macros:
    kcal = kcal_per_100g * grams / 100
Editing the grams of an entry recomputes the snapshot.
"""

from collections import OrderedDict
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app import models
from app.core.timeutils import gym_today

MEAL_ORDER = ("breakfast", "lunch", "dinner", "snack")
ONE_DP = Decimal("0.1")


def _q(value: Decimal) -> Decimal:
    return Decimal(value).quantize(ONE_DP, rounding=ROUND_HALF_UP)


def nutrition_for(food: models.Food, grams: Decimal) -> dict[str, Decimal]:
    factor = Decimal(grams) / Decimal(100)
    return {
        "kcal": _q(Decimal(food.kcal_per_100g) * factor),
        "protein_g": _q(Decimal(food.protein_per_100g) * factor),
        "carbs_g": _q(Decimal(food.carbs_per_100g) * factor),
        "fat_g": _q(Decimal(food.fat_per_100g) * factor),
    }


def _zero() -> dict[str, Decimal]:
    return {"kcal": Decimal("0.0"), "protein_g": Decimal("0.0"), "carbs_g": Decimal("0.0"), "fat_g": Decimal("0.0")}


def log_out(entry: models.FoodLog) -> dict:
    return {
        "id": entry.id,
        "member_id": entry.member_id,
        "food_id": entry.food_id,
        "food_name": entry.food.name,
        "food_name_hi": entry.food.name_hi,
        "serving_name": entry.food.serving_name,
        "serving_grams": entry.food.serving_grams,
        "log_date": entry.log_date,
        "meal": entry.meal,
        "grams": entry.grams,
        "kcal": entry.kcal,
        "protein_g": entry.protein_g,
        "carbs_g": entry.carbs_g,
        "fat_g": entry.fat_g,
    }


class NutritionService:
    def __init__(self, db: Session):
        self.db = db

    # Foods ----------------------------------------------------------------
    def foods(self, gym_id: str, q: str | None, limit: int, offset: int) -> list[models.Food]:
        stmt = select(models.Food).where(or_(models.Food.gym_id.is_(None), models.Food.gym_id == gym_id))
        if q:
            like = f"%{q.lower()}%"
            stmt = stmt.where(or_(func.lower(models.Food.name).like(like), func.lower(func.coalesce(models.Food.name_hi, "")).like(like)))
        return list(self.db.scalars(stmt.order_by(models.Food.name).limit(min(limit, 200)).offset(offset)))

    def visible_food(self, gym_id: str, food_id: str) -> models.Food:
        food = self.db.get(models.Food, food_id)
        if not food or food.gym_id not in (None, gym_id):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Food not found")
        return food

    def create_food(self, gym_id: str, data: dict) -> models.Food:
        exists = self.db.scalar(select(models.Food).where(models.Food.gym_id == gym_id, func.lower(models.Food.name) == data["name"].lower()))
        if exists:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="A food with this name already exists in your gym")
        food = models.Food(**data, gym_id=gym_id)
        self.db.add(food)
        self.db.commit()
        self.db.refresh(food)
        return food

    # Logs -----------------------------------------------------------------
    def add_log(self, gym: models.Gym, member: models.Member, food_id: str, grams: Decimal | None, servings: Decimal | None, meal: str, log_date: date | None) -> models.FoodLog:
        food = self.visible_food(gym.id, food_id)
        if grams is None:
            grams = Decimal(food.serving_grams) * (servings or Decimal(1))
        entry = models.FoodLog(
            gym_id=gym.id,
            member_id=member.id,
            food_id=food.id,
            log_date=log_date or gym_today(gym.timezone),
            meal=meal,
            grams=_q(grams),
            **nutrition_for(food, grams),
        )
        self.db.add(entry)
        self.db.commit()
        self.db.refresh(entry)
        return entry

    def get_log(self, gym_id: str, log_id: str) -> models.FoodLog:
        entry = self.db.get(models.FoodLog, log_id)
        if not entry or entry.gym_id != gym_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Food log not found")
        return entry

    def update_log(self, entry: models.FoodLog, grams: Decimal | None, meal: str | None) -> models.FoodLog:
        if grams is not None:
            entry.grams = _q(grams)
            for key, value in nutrition_for(entry.food, grams).items():
                setattr(entry, key, value)
        if meal is not None:
            entry.meal = meal
        self.db.commit()
        self.db.refresh(entry)
        return entry

    def delete_log(self, entry: models.FoodLog) -> None:
        self.db.delete(entry)
        self.db.commit()

    def day(self, member: models.Member, day: date) -> dict:
        entries = list(self.db.scalars(
            select(models.FoodLog)
            .where(models.FoodLog.gym_id == member.gym_id, models.FoodLog.member_id == member.id, models.FoodLog.log_date == day)
            .order_by(models.FoodLog.created_at)
        ).unique())
        entries.sort(key=lambda e: MEAL_ORDER.index(e.meal) if e.meal in MEAL_ORDER else len(MEAL_ORDER))
        totals = _zero()
        by_meal: OrderedDict[str, dict] = OrderedDict((m, _zero()) for m in MEAL_ORDER)
        for e in entries:
            for key in totals:
                totals[key] += getattr(e, key)
                by_meal.setdefault(e.meal, _zero())[key] += getattr(e, key)
        return {
            "member_id": member.id,
            "log_date": day,
            "target_kcal": member.daily_kcal_target,
            "totals": totals,
            "by_meal": by_meal,
            "entries": [log_out(e) for e in entries],
        }

    def trend(self, member: models.Member, end: date, days: int) -> list[dict]:
        start = end - timedelta(days=days - 1)
        rows = self.db.execute(
            select(models.FoodLog.log_date, func.sum(models.FoodLog.kcal), func.sum(models.FoodLog.protein_g))
            .where(models.FoodLog.gym_id == member.gym_id, models.FoodLog.member_id == member.id, models.FoodLog.log_date.between(start, end))
            .group_by(models.FoodLog.log_date)
        ).all()
        found = {r[0]: (r[1], r[2]) for r in rows}
        out = []
        for i in range(days):
            d = start + timedelta(days=i)
            kcal, protein = found.get(d, (0, 0))
            out.append({"log_date": d, "kcal": _q(Decimal(str(kcal or 0))), "protein_g": _q(Decimal(str(protein or 0)))})
        return out
