"""Daily job: expire lapsed memberships, queue renewal reminders, move gyms whose
paid plan ran out back to Starter, close visits nobody checked out of and shifts
nobody clocked out of, delete joining forms nobody answered, and clear
old failed-login rows, refresh sessions and reset links.

Each gym runs in its own try block: an error in one gym is logged and rolled
back, and the other gyms still get their run.

The `scheduler` service in docker-compose runs it every hour (app.jobs.scheduler).
To run it by hand:  python -m app.jobs.daily

It is idempotent: a reminder's dedupe_key is "renewal:<membership id>:<days>",
so running twice on the same day creates no duplicates. "Today" is computed in
each gym's own timezone.
"""

import logging
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import models
from app.core.database import SessionLocal
from app.core.saas import has_feature
from app.core.security import login_limiter
from app.core.timeutils import gym_day_bounds_utc, gym_today
from app.repositories.domain import AttendanceRepository, MembershipRepository
from app.services import audit
from app.services.join_service import JoinService
from app.services.messaging import RENEWAL_TEMPLATES
from app.services.staff_attendance_service import StaffAttendanceService

REMINDER_DAYS = (7, 3, 1)
logger = logging.getLogger("gymflow.jobs")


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
    closed = AttendanceRepository(db).close_stale(gym.id, gym_day_bounds_utc(gym.timezone, today)[0])
    StaffAttendanceService(db).close_forgotten(gym.id)
    JoinService(db).purge_unanswered(gym.id)
    db.commit()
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
    return {"gym_id": gym.id, "expired": expired, "reminders": created, "subscription_lapsed": lapsed, "visits_closed": closed}


def purge_auth_rows(db: Session) -> None:
    now = datetime.now(UTC)
    login_limiter.purge_older_than(db, days=1)
    db.execute(delete(models.RefreshSession).where(models.RefreshSession.expires_at < now))
    db.execute(delete(models.PasswordResetToken).where(models.PasswordResetToken.expires_at < now - timedelta(days=1)))
    db.commit()


def run() -> list[dict]:
    db = SessionLocal()
    try:
        gym_ids = list(db.scalars(select(models.Gym.id).where(models.Gym.status == "active")))
        results = []
        for gym_id in gym_ids:
            try:
                results.append(run_for_gym(db, db.get(models.Gym, gym_id)))
            except Exception as exc:  # noqa: BLE001  one gym's failure must not stop the rest
                db.rollback()
                logger.exception('{"event":"daily_job_gym_failed","gym_id":"%s"}', gym_id)
                results.append({"gym_id": gym_id, "error": type(exc).__name__})
        purge_auth_rows(db)
        return results
    finally:
        db.close()


if __name__ == "__main__":
    for result in run():
        print(result)
