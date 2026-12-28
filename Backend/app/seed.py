"""Idempotent seed: safe to run on every deploy.

* Reference data (always): roles, the shared food catalogue, the shared exercise catalogue.
* First platform admin (when BOOTSTRAP_ADMIN_EMAIL and BOOTSTRAP_ADMIN_PASSWORD are
  set and no admin exists yet). This is how a real deployment gets its operator.
* Demo data (only when SEED_DEMO=true, and only in dev/test): one demo gym with staff,
  members, payments, a week of food logs and six weeks of strength sets. Its logins
  share a published password, so it is refused anywhere else.

Food values are approximate per-100 g figures for common Indian home-style dishes.
Gyms can add their own foods or correct a value for their area.
"""

from datetime import UTC, datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models
from app.core.config import get_settings
from app.core.database import SessionLocal
from app.core.security import hash_password
from app.core.timeutils import gym_today, membership_expiry
from app.services.billing import issue_invoice
from app.services.nutrition_service import nutrition_for
from app.services.strength_service import estimate_1rm

ROLES = {
    "super_admin": "Platform operator",
    "gym_owner": "Gym owner",
    "receptionist": "Front desk",
    "trainer": "Trainer",
    "member": "Gym member",
}

# name, Hindi name, category, kcal, protein, carbs, fat (per 100 g), serving name, serving grams
FOODS = [
    ("Roti (whole wheat)", "रोटी", "grains", 297, 9.6, 46.4, 7.5, "roti", 40),
    ("Plain paratha", "पराठा", "grains", 326, 6.4, 45.0, 13.2, "piece", 80),
    ("Aloo paratha", "आलू पराठा", "grains", 260, 5.5, 34.0, 11.5, "piece", 120),
    ("White rice (cooked)", "चावल", "grains", 130, 2.7, 28.0, 0.3, "katori", 150),
    ("Brown rice (cooked)", "ब्राउन चावल", "grains", 112, 2.3, 23.5, 0.8, "katori", 150),
    ("Poha", "पोहा", "grains", 158, 3.0, 27.0, 4.0, "plate", 150),
    ("Upma", "उपमा", "grains", 140, 3.5, 20.0, 5.0, "plate", 150),
    ("Oats (dry)", "ओट्स", "grains", 389, 16.9, 66.3, 6.9, "bowl", 40),
    ("Khichdi", "खिचड़ी", "grains", 120, 4.5, 20.0, 2.5, "katori", 200),
    ("Chicken biryani", "चिकन बिरयानी", "grains", 195, 9.0, 24.0, 7.0, "plate", 300),
    ("Idli", "इडली", "south_indian", 146, 4.5, 30.0, 0.6, "piece", 40),
    ("Plain dosa", "डोसा", "south_indian", 168, 3.9, 29.0, 3.7, "piece", 80),
    ("Sambar", "सांभर", "south_indian", 65, 3.0, 9.0, 2.0, "katori", 150),
    ("Toor dal (cooked)", "अरहर दाल", "dal", 105, 6.0, 15.0, 2.5, "katori", 150),
    ("Moong dal (cooked)", "मूंग दाल", "dal", 104, 7.0, 15.0, 1.5, "katori", 150),
    ("Rajma curry", "राजमा", "dal", 140, 6.5, 18.0, 4.5, "katori", 150),
    ("Chole", "छोले", "dal", 160, 7.0, 20.0, 6.0, "katori", 150),
    ("Moong sprouts", "अंकुरित मूंग", "dal", 30, 3.0, 5.9, 0.2, "bowl", 100),
    ("Besan chilla", "बेसन चीला", "dal", 180, 9.0, 20.0, 7.0, "piece", 80),
    ("Paneer", "पनीर", "protein", 265, 18.3, 1.2, 20.8, "portion", 50),
    ("Paneer bhurji", "पनीर भुर्जी", "protein", 230, 13.0, 6.0, 17.0, "katori", 100),
    ("Palak paneer", "पालक पनीर", "sabzi", 150, 7.0, 6.0, 11.0, "katori", 150),
    ("Aloo sabzi", "आलू सब्ज़ी", "sabzi", 110, 2.0, 15.0, 5.0, "katori", 150),
    ("Mixed veg sabzi", "मिक्स सब्ज़ी", "sabzi", 90, 2.5, 9.0, 5.0, "katori", 150),
    ("Boiled egg", "उबला अंडा", "protein", 155, 13.0, 1.1, 11.0, "egg", 50),
    ("Omelette (2 eggs)", "ऑमलेट", "protein", 185, 12.0, 1.5, 14.5, "piece", 120),
    ("Chicken breast (cooked)", "चिकन ब्रेस्ट", "protein", 165, 31.0, 0.0, 3.6, "portion", 100),
    ("Chicken curry", "चिकन करी", "protein", 175, 15.0, 4.0, 11.0, "katori", 150),
    ("Fish curry", "मछली करी", "protein", 130, 14.0, 4.0, 6.5, "katori", 150),
    ("Soya chunks (dry)", "सोया चंक्स", "protein", 345, 52.0, 33.0, 0.5, "handful", 30),
    ("Whey protein", "व्हे प्रोटीन", "protein", 400, 80.0, 8.0, 6.0, "scoop", 30),
    ("Curd (dahi)", "दही", "dairy", 61, 3.5, 4.7, 3.3, "katori", 150),
    ("Milk (toned)", "दूध", "dairy", 58, 3.1, 4.7, 3.0, "glass", 250),
    ("Sweet lassi", "मीठी लस्सी", "dairy", 98, 3.0, 15.0, 3.0, "glass", 250),
    ("Chai (milk, sugar)", "चाय", "drinks", 45, 1.5, 7.0, 1.3, "cup", 150),
    ("Banana", "केला", "fruit", 89, 1.1, 22.8, 0.3, "piece", 120),
    ("Apple", "सेब", "fruit", 52, 0.3, 13.8, 0.2, "piece", 180),
    ("Peanuts (roasted)", "मूंगफली", "nuts", 567, 25.8, 16.1, 49.2, "handful", 30),
    ("Almonds", "बादाम", "nuts", 579, 21.2, 21.6, 49.9, "handful", 20),
    ("Samosa", "समोसा", "snacks", 308, 5.0, 32.0, 18.0, "piece", 60),
    ("Ghee", "घी", "fats", 900, 0.0, 0.0, 99.5, "tsp", 5),
    ("Sugar", "चीनी", "other", 387, 0.0, 100.0, 0.0, "tsp", 5),
]

# name, primary muscle, helper muscles, equipment
EXERCISES = [
    ("Barbell Bench Press", "chest", "triceps,shoulders", "barbell"),
    ("Incline Dumbbell Press", "chest", "shoulders,triceps", "dumbbell"),
    ("Chest Press Machine", "chest", "triceps,shoulders", "machine"),
    ("Cable Fly", "chest", "shoulders", "cable"),
    ("Push-up", "chest", "triceps,shoulders,core", "bodyweight"),
    ("Deadlift", "back", "hamstrings,glutes,forearms", "barbell"),
    ("Barbell Row", "back", "biceps,forearms", "barbell"),
    ("Lat Pulldown", "back", "biceps", "cable"),
    ("Seated Cable Row", "back", "biceps", "cable"),
    ("Pull-up", "back", "biceps,forearms", "bodyweight"),
    ("Overhead Press", "shoulders", "triceps,core", "barbell"),
    ("Dumbbell Shoulder Press", "shoulders", "triceps", "dumbbell"),
    ("Lateral Raise", "shoulders", "", "dumbbell"),
    ("Barbell Curl", "biceps", "forearms", "barbell"),
    ("Hammer Curl", "biceps", "forearms", "dumbbell"),
    ("Tricep Pushdown", "triceps", "", "cable"),
    ("Close-Grip Bench Press", "triceps", "chest,shoulders", "barbell"),
    ("Dips", "triceps", "chest,shoulders", "bodyweight"),
    ("Wrist Curl", "forearms", "", "dumbbell"),
    ("Back Squat", "quads", "glutes,hamstrings,core", "barbell"),
    ("Leg Press", "quads", "glutes", "machine"),
    ("Leg Extension", "quads", "", "machine"),
    ("Romanian Deadlift", "hamstrings", "glutes,back", "barbell"),
    ("Leg Curl", "hamstrings", "", "machine"),
    ("Hip Thrust", "glutes", "hamstrings", "barbell"),
    ("Standing Calf Raise", "calves", "", "machine"),
    ("Cable Crunch", "core", "", "cable"),
    ("Hanging Leg Raise", "core", "forearms", "bodyweight"),
]


def seed_reference(db: Session) -> dict[str, models.Role]:
    roles = {r.name: r for r in db.scalars(select(models.Role))}
    for name, description in ROLES.items():
        if name not in roles:
            roles[name] = models.Role(name=name, description=description)
            db.add(roles[name])
    existing_foods = set(db.scalars(select(models.Food.name).where(models.Food.gym_id.is_(None))))
    for name, hi, cat, kcal, p, c, f, serving, grams in FOODS:
        if name not in existing_foods:
            db.add(models.Food(gym_id=None, name=name, name_hi=hi, category=cat, kcal_per_100g=kcal, protein_per_100g=p, carbs_per_100g=c, fat_per_100g=f, serving_name=serving, serving_grams=grams))
    existing_ex = {e.name: e for e in db.scalars(select(models.Exercise).where(models.Exercise.gym_id.is_(None)))}
    for name, muscle, helpers, equipment in EXERCISES:
        if name not in existing_ex:
            db.add(models.Exercise(gym_id=None, name=name, primary_muscle=muscle, secondary_muscles=helpers, equipment=equipment))
        elif not existing_ex[name].secondary_muscles and helpers:
            existing_ex[name].secondary_muscles = helpers  # fill in helpers on databases seeded before they existed
    db.commit()
    return roles


def seed_demo(db: Session, roles: dict[str, models.Role], password: str) -> None:
    if db.scalar(select(models.User).where(models.User.email == "owner@gymflow.example.com")):
        return
    today = gym_today("Asia/Kolkata")
    gym = models.Gym(
        name="GymFlow Demo Fitness", owner_name="Aarav Sharma", email="demo@gymflow.example.com",
        mobile="+91 90000 00000", address="Civil Lines", city="Bareilly",
        timezone="Asia/Kolkata", language="en", upi_id="gymflowdemo@upi", subscription_tier="basic",
        subscription_valid_until=today + timedelta(days=30),
    )
    db.add(gym)
    db.flush()
    pw = hash_password(password)
    users = {
        "admin": models.User(gym_id=None, role=roles["super_admin"], name="Super Admin", email="admin@gymflow.example.com", password_hash=pw),
        "owner": models.User(gym_id=gym.id, role=roles["gym_owner"], name="Aarav Owner", email="owner@gymflow.example.com", password_hash=pw),
        "reception": models.User(gym_id=gym.id, role=roles["receptionist"], name="Riya Reception", email="reception@gymflow.example.com", password_hash=pw),
        "trainer": models.User(gym_id=gym.id, role=roles["trainer"], name="Kabir Trainer", email="trainer@gymflow.example.com", password_hash=pw),
        "member": models.User(gym_id=gym.id, role=roles["member"], name="Neha Member", email="member@gymflow.example.com", password_hash=pw),
    }
    db.add_all(users.values())
    db.flush()

    plans = [
        models.MembershipPlan(gym_id=gym.id, name="Monthly", duration_months=1, price=999),
        models.MembershipPlan(gym_id=gym.id, name="Quarterly", duration_months=3, price=2699),
        models.MembershipPlan(gym_id=gym.id, name="Half Yearly", duration_months=6, price=4999),
        models.MembershipPlan(gym_id=gym.id, name="Annual", duration_months=12, price=8999),
    ]
    db.add_all(plans)
    db.flush()

    members = [
        models.Member(gym_id=gym.id, user_id=users["member"].id, name="Neha Kapoor", mobile_number="+91 98765 11111", email="neha@example.com", address="Rajendra Nagar", emergency_contact="+91 90000 11111", join_date=today - timedelta(days=45), status="active", whatsapp_consent=True, daily_kcal_target=1900, body_weight_kg=Decimal("58.0")),
        models.Member(gym_id=gym.id, name="Rohan Mehta", mobile_number="+91 98765 22222", email="rohan@example.com", address="Prem Nagar", emergency_contact="+91 90000 22222", join_date=today - timedelta(days=82), status="active", whatsapp_consent=True, daily_kcal_target=2600, body_weight_kg=Decimal("74.0")),
        models.Member(gym_id=gym.id, name="Sara Khan", mobile_number="+91 98765 33333", email="sara@example.com", address="Model Town", emergency_contact="+91 90000 33333", join_date=today - timedelta(days=130), status="inactive"),
    ]
    db.add_all(members)
    db.flush()

    neha_start = today - timedelta(days=22)
    rohan_start = today - timedelta(days=85)
    memberships = [
        models.Membership(gym_id=gym.id, member_id=members[0].id, plan_id=plans[0].id, start_date=neha_start, expiry_date=membership_expiry(neha_start, 1), status="active"),
        models.Membership(gym_id=gym.id, member_id=members[1].id, plan_id=plans[1].id, start_date=rohan_start, expiry_date=membership_expiry(rohan_start, 3), status="active"),
        models.Membership(gym_id=gym.id, member_id=members[2].id, plan_id=plans[0].id, start_date=today - timedelta(days=60), expiry_date=today - timedelta(days=30), status="expired"),
    ]
    db.add_all(memberships)
    db.flush()
    neha_invoice = issue_invoice(db, gym, members[0].id, memberships[0].id, Decimal("999"), neha_start, "Monthly membership")
    rohan_invoice = issue_invoice(db, gym, members[1].id, memberships[1].id, Decimal("2699"), rohan_start, "Quarterly membership")
    neha_invoice.due_amount, neha_invoice.status = Decimal("0"), "paid"
    rohan_invoice.due_amount, rohan_invoice.status = Decimal("1199"), "partial"  # Rs 1199 still due on the invoice
    db.flush()
    now = datetime.now(UTC)
    db.add_all([
        models.AttendanceRecord(gym_id=gym.id, member_id=members[0].id, check_in_time=now - timedelta(hours=2), check_out_time=now - timedelta(hours=1), duration_minutes=61),
        models.Payment(gym_id=gym.id, member_id=members[0].id, membership_id=memberships[0].id, invoice_id=neha_invoice.id, amount=999, paid_amount=999, due_amount=0, payment_date=neha_start, payment_method="upi"),
        models.Payment(gym_id=gym.id, member_id=members[1].id, membership_id=memberships[1].id, invoice_id=rohan_invoice.id, amount=1500, paid_amount=1500, due_amount=0, payment_date=rohan_start, payment_method="cash"),
    ])

    # A few days of food for Neha so the calorie tracker has something to show.
    foods = {f.name: f for f in db.scalars(select(models.Food).where(models.Food.gym_id.is_(None)))}
    day_plan = [
        ("breakfast", "Poha", 150), ("breakfast", "Chai (milk, sugar)", 150),
        ("lunch", "Roti (whole wheat)", 80), ("lunch", "Toor dal (cooked)", 150), ("lunch", "Mixed veg sabzi", 150), ("lunch", "Curd (dahi)", 100),
        ("snack", "Banana", 120), ("snack", "Peanuts (roasted)", 25),
        ("dinner", "White rice (cooked)", 150), ("dinner", "Paneer bhurji", 120),
    ]
    for back in range(0, 4):
        for meal, food_name, grams in day_plan:
            food = foods[food_name]
            g = Decimal(grams) + Decimal(back * 10 if meal == "dinner" else 0)
            db.add(models.FoodLog(gym_id=gym.id, member_id=members[0].id, food_id=food.id, log_date=today - timedelta(days=back), meal=meal, grams=g, **nutrition_for(food, g)))

    # Six weeks of training for Neha with steady progressive overload.
    exercises = {e.name: e for e in db.scalars(select(models.Exercise).where(models.Exercise.gym_id.is_(None)))}
    program = [("Barbell Bench Press", 25.0, 2.5, 8), ("Back Squat", 40.0, 2.5, 6), ("Deadlift", 50.0, 5.0, 5), ("Lat Pulldown", 30.0, 2.5, 10), ("Overhead Press", 15.0, 1.25, 8)]
    for week in range(6):
        day = today - timedelta(days=7 * (5 - week))
        for name, base, step, reps in program:
            weight = Decimal(str(base + step * week))
            for _ in range(3):
                db.add(models.WorkoutSet(gym_id=gym.id, member_id=members[0].id, exercise_id=exercises[name].id, performed_on=day, weight_kg=weight, reps=reps, e1rm_kg=estimate_1rm(weight, reps), load_kg=weight))

    # Eight weeks of weigh-ins for Neha on a lean gain (about 0.3% a week), ending at her
    # current 58.0 kg, with the day-to-day wobble real scales show; tape every 4 weeks.
    members[0].weight_goal, members[0].target_weight_kg = "gain", Decimal("60.0")
    members[0].height_cm, members[0].birth_year, members[0].sex = 162, today.year - 26, "female"
    members[0].experience = "beginner"  # training days left unset: her demo week has one session
    wobble = [0.2, -0.1, 0.3, -0.2, 0.1, 0.0, -0.3, 0.2, 0.1, -0.1, 0.2, -0.2, 0.0, 0.1, -0.1, 0.0]
    tape = {56: ("69.0", "84.0", "26.0", "51.0"), 28: ("69.0", "84.5", "26.5", "51.5"), 0: ("69.5", "85.0", "27.0", "52.0")}
    for i, back in enumerate([56, 52, 49, 45, 42, 38, 35, 31, 28, 24, 21, 17, 14, 10, 7, 3, 0]):
        trend = 58.0 - 1.4 * back / 56
        weight = Decimal(str(round(trend + (wobble[i % len(wobble)] if back else 0), 1)))
        waist, chest, arm, thigh = (Decimal(v) for v in tape[back]) if back in tape else (None,) * 4
        db.add(models.BodyLog(gym_id=gym.id, member_id=members[0].id, logged_on=today - timedelta(days=back), weight_kg=weight,
                              waist_cm=waist, chest_cm=chest, arm_cm=arm, thigh_cm=thigh))

    # The desk's newer lists: someone who filled in the joining form, a UPI payment to check,
    # and a week of staff attendance (the receptionist forgot to clock out once).
    gym.join_code, gym.join_enabled = "demogym234", True
    db.add(models.JoinRequest(gym_id=gym.id, name="Imran Ali", mobile_number="9876544444", address="Izzatnagar", weight_goal="gain", plan_id=plans[1].id, whatsapp_consent=True, created_at=now - timedelta(minutes=20)))
    db.add(models.PaymentClaim(gym_id=gym.id, member_id=members[1].id, invoice_id=rohan_invoice.id, amount=Decimal("1199"), reference="612345678901", paid_on=today))
    zone = ZoneInfo(gym.timezone)
    for back in range(1, 7):
        for user, start, hours in ((users["reception"], 6, 8), (users["trainer"], 16, 5)):
            began = datetime.combine(today - timedelta(days=back), time(start, 5), zone).astimezone(UTC)
            forgot = back == 3 and user is users["reception"]
            db.add(models.StaffShift(gym_id=gym.id, user_id=user.id, started_at=began, ended_at=began if forgot else began + timedelta(hours=hours), minutes=None if forgot else hours * 60, missed_out=forgot))

    db.add(models.Notification(gym_id=gym.id, member_id=members[1].id, channel="whatsapp", notification_type="membership_expiry", title="Membership expiring soon", message="Hi Rohan Mehta, your Quarterly membership at GymFlow Demo Fitness ends soon. Renew at the desk or pay by UPI to keep training.", status="pending"))
    db.commit()


def seed_admin(db: Session, roles: dict[str, models.Role], email: str, password: str) -> bool:
    """Create the first platform admin if there is none. Never changes an existing one."""
    if not email or not password:
        return False
    if db.scalar(select(models.User).where(models.User.role_id == roles["super_admin"].id)):
        return False
    if db.scalar(select(models.User).where(models.User.email == email)):
        raise RuntimeError(f"BOOTSTRAP_ADMIN_EMAIL {email} already belongs to another login")
    db.add(models.User(gym_id=None, role=roles["super_admin"], name="Platform admin", email=email, password_hash=hash_password(password)))
    db.commit()
    return True


def run() -> None:
    settings = get_settings()
    if settings.seed_demo and not settings.is_local:
        raise RuntimeError("SEED_DEMO=true is only allowed with APP_ENV=dev or test")
    db = SessionLocal()
    try:
        roles = seed_reference(db)
        if seed_admin(db, roles, settings.bootstrap_admin_email, settings.bootstrap_admin_password):
            print(f"Created platform admin {settings.bootstrap_admin_email}.")
        if settings.seed_demo:
            seed_demo(db, roles, settings.demo_password)
    finally:
        db.close()


if __name__ == "__main__":
    run()
    print("Seed complete.")
