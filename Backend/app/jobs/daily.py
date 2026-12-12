"""Daily job: expire lapsed memberships and queue renewal reminders.

Run once a day (cron, Windows Task Scheduler, or a Kubernetes CronJob):
    python -m app.jobs.daily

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
from app.core.timeutils import gym_today
from app.repositories.domain import MembershipRepository
from app.services.messaging import RENEWAL_TEMPLATES

REMINDER_DAYS = (7, 3, 1)


def run_for_gym(db: Session, gym: models.Gym) -> dict:
    today = gym_today(gym.timezone)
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
                channel="whatsapp" if member.whatsapp_consent else "in_app",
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
    return {"gym_id": gym.id, "expired": expired, "reminders": created}


def run() -> list[dict]:
    db = SessionLocal()
    try:
        gyms = list(db.scalars(select(models.Gym).where(models.Gym.status == "active")))
        return [run_for_gym(db, g) for g in gyms]
    finally:
        db.close()


if __name__ == "__main__":
    for result in run():
        print(result)
