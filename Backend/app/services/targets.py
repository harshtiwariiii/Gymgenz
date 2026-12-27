"""Suggested daily calories and protein from the training profile.

Calories: Mifflin-St Jeor resting energy (the estimate most dietitians use), times an
activity factor for training days a week, then adjusted for the weight goal:
lean gain +10%, fat loss -20% (about 0.5 to 1% of body weight a week), maintain as is.
Without sex the midpoint of the two formulas is used. Never below 1,200 kcal.

Protein: 1.6 g per kg of body weight a day, the level where muscle gain stops
improving in most studies; 2.0 g per kg while losing weight, which protects muscle in
a calorie deficit. The useful range shown is 1.6 to 2.2 g per kg.

These are starting points: the weekly weight trend on the Body tab says whether to
eat more or less.
"""

from datetime import date
from decimal import Decimal

ACTIVITY = ((2, Decimal("1.375"), "1 or 2"), (5, Decimal("1.55"), "3 to 5"), (7, Decimal("1.725"), "6 or 7"))
GOAL_FACTOR = {"gain": Decimal("1.10"), "lose": Decimal("0.80"), "maintain": Decimal("1"), None: Decimal("1")}
SEX_CONSTANT = {"male": Decimal(5), "female": Decimal(-161), None: Decimal(-78)}
MIN_KCAL = 1200


def _round(value: Decimal, step: int) -> int:
    return int((value / step).quantize(Decimal(1)) * step)


def age_on(birth_year: int | None, today: date) -> int | None:
    return today.year - birth_year if birth_year else None


def suggest(weight_kg: Decimal | None, height_cm: int | None, birth_year: int | None, sex: str | None,
            days_per_week: int | None, goal: str | None, today: date) -> dict:
    missing = [name for name, value in (("weight", weight_kg), ("height", height_cm), ("birth_year", birth_year)) if value is None]
    protein = protein_low = protein_high = None
    if weight_kg is not None:
        w = Decimal(weight_kg)
        protein = _round(w * (Decimal("2.0") if goal == "lose" else Decimal("1.6")), 5)
        protein_low, protein_high = _round(w * Decimal("1.6"), 5), _round(w * Decimal("2.2"), 5)
    out = {"kcal": None, "resting_kcal": None, "maintenance_kcal": None, "protein_g": protein,
           "protein_low_g": protein_low, "protein_high_g": protein_high, "missing": missing, "basis": None}
    if missing:
        return out
    age = age_on(birth_year, today)
    resting = Decimal(10) * Decimal(weight_kg) + Decimal("6.25") * height_cm - 5 * age + SEX_CONSTANT.get(sex, SEX_CONSTANT[None])
    days = days_per_week or 2
    factor, label = next((f, text) for top, f, text in ACTIVITY if days <= top)
    maintenance = resting * factor
    kcal = max(MIN_KCAL, _round(maintenance * GOAL_FACTOR.get(goal, Decimal(1)), 50))
    goal_text = {"gain": "plus 10% for a lean gain", "lose": "minus 20% to lose fat", "maintain": "to keep your weight"}.get(goal, "to keep your weight")
    out.update({
        "kcal": kcal,
        "resting_kcal": _round(resting, 10),
        "maintenance_kcal": _round(maintenance, 50),
        "basis": f"Resting {_round(resting, 10)} kcal (Mifflin-St Jeor), × {factor} for {label} training days a week"
                 f"{'' if days_per_week else ' (not set yet, so 1 or 2 is assumed)'}, {goal_text}.",
    })
    return out
