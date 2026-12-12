"""Daily job: expire lapsed memberships, queue renewal reminders, move gyms whose
paid plan ran out back to Starter, and clear old failed-login rows.

The `scheduler` service in docker-compose runs it every hour (app.jobs.scheduler).
To run it by hand:  python -m app.jobs.daily

It is idempotent: a reminder's dedupe_key is "renewal:<membership id>:<days>",
so running twice on the same day creates no duplicates. "Today" is computed in
each gym's own timezone.
"""

from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import models
from app.core.database import SessionLocal
from app.core.saas import has_feature
from app.core.security import login_limiter
from app.core.timeutils import gym_today
from app.repositories.domain import MembershipRepository
from app.services import audit
from app.services.messaging import RENEWAL_TEMPLATES

REMINDER_DAYS = (7, 3, 1)


def lapse_subscription(db: Session, gym: models.Gym, today) -> bool:
    """A paid plan past its end date becomes Starter (limits apply from today)."""
    if gym.subscription_tier != "free" and gym.subscription_valid_until and gym.subscription_valid_until < today:
        audit.record(db, gym.id, None, "gym.subscription.lapsed", "gym", gym.id, f"{gym.subscription_tier} ended {gym.subscription_valid_until}")
        gym.subscription_tier = "free"
        gym.subscription_valid_until = None
        db.commit()
        return True
    return False


def run_for_gym(db: Session, gym: models.Gym) -> dict:
    today = gym_today(gym.timezone)
    lapsed = lapse_subscription(db, gym, today)
    whatsapp = has_feature(gym, "whatsapp_reminders")
    repo = MembershipRepository(db)
    expired = repo.expire_old(gym.id, today)
    created = 0
    template = RENEWAL_TEMPLATES.get(gym.language, RENEWAL_TEMPLATES["en"])
    for days in REMINDER_DAYS:
        for ms in repo.expiring_on(gym.id, today + timedelta(days=days)):
            key = f"renewal:{ms.id}:{days}"
            if db.scalar(select(models.Notification.id).where(models.Notification.dedupe_key == key)):
                continue
            member = ms.member
            if member.status != "active":
                continue
            db.add(models.Notification(
                gym_id=gym.id,
                member_id=member.id,
                channel="whatsapp" if whatsapp and member.whatsapp_consent else "in_app",
                notification_type="membership_expiry",
                title=f"Renewal due in {days} day{'s' if days > 1 else ''}",
                message=template.format(name=member.name, plan=ms.plan.name, gym=gym.name, date=ms.expiry_date.strftime("%d %b %Y"), days=days, s="s" if days > 1 else ""),
                status="pending",
                dedupe_key=key,
            ))
            try:
                db.commit()
                created += 1
            except IntegrityError:  # another run created it first
                db.rollback()
    return {"gym_id": gym.id, "expired": expired, "reminders": created, "subscription_lapsed": lapsed}


def run() -> list[dict]:
    db = SessionLocal()
    try:
        gyms = list(db.scalars(select(models.Gym).where(models.Gym.status == "active")))
        results = [run_for_gym(db, g) for g in gyms]
        login_limiter.purge_older_than(db, days=1)
        return results
    finally:
        db.close()


if __name__ == "__main__":
    for result in run():
        print(result)
