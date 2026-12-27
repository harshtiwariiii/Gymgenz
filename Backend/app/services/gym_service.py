"""Creating a gym (tenant) with its owner login. Used by the platform admin's
onboarding screen and by self sign-up on the website."""

from datetime import timedelta

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import models
from app.core.security import hash_password
from app.core.timeutils import gym_today, gym_zone
from app.models import new_id
from app.repositories.domain import UserRepository

DEFAULT_PLANS = (("Monthly", 1, 999), ("Quarterly", 3, 2699), ("Half Yearly", 6, 4999), ("Annual", 12, 8999))
TRIAL_DAYS = 14
EMAIL_TAKEN = "This email already has a GymFlow login. Sign in, or use Forgot password."


def create_gym(
    db: Session,
    *,
    gym_fields: dict,
    owner_name: str,
    owner_email: str,
    owner_password: str,
    create_default_plans: bool = True,
) -> tuple[models.Gym, models.User]:
    """Adds the gym, its owner and (optionally) four starter plans, and flushes; the
    caller adds its audit entry and commits. 409 when either email is already used."""
    owner_email = owner_email.strip().lower()
    gym_fields = {**gym_fields, "email": gym_fields["email"].strip().lower()}
    if UserRepository(db).by_email(owner_email):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=EMAIL_TAKEN)
    if db.scalar(select(models.Gym.id).where(func.lower(models.Gym.email) == gym_fields["email"])):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="A gym with this email exists. Sign in, or use another email.")
    gym_zone(gym_fields.get("timezone") or "Asia/Kolkata")
    gym = models.Gym(**gym_fields, id=new_id())
    if gym.subscription_tier != "free":
        # A paid tier at sign-up is a trial; record a payment to extend it.
        gym.subscription_valid_until = gym_today(gym.timezone) + timedelta(days=TRIAL_DAYS - 1)
    db.add(gym)
    db.flush()
    owner_role = db.scalar(select(models.Role).where(models.Role.name == "gym_owner"))
    owner = models.User(gym_id=gym.id, role=owner_role, name=owner_name, email=owner_email, password_hash=hash_password(owner_password))
    db.add(owner)
    if create_default_plans:
        db.add_all([models.MembershipPlan(gym_id=gym.id, name=n, duration_months=m, price=p) for n, m, p in DEFAULT_PLANS])
    try:
        db.flush()
    except IntegrityError:  # two sign-ups with the same email at the same moment
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=EMAIL_TAKEN) from None
    return gym, owner
