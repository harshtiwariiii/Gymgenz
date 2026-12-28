"""Daily job: expire lapsed memberships, queue reminders, move gyms whose
paid plan ran out back to Starter, close visits nobody checked out of and shifts
nobody clocked out of, delete joining forms nobody answered, and clear
old failed-login rows, refresh sessions and reset links.

Each gym runs in its own try block: an error in one gym is logged and rolled
back, and the other gyms still get their run.

The `scheduler` service in docker-compose runs it every hour (app.jobs.scheduler).
To run it by hand:  python -m app.jobs.daily

It is idempotent: every reminder has a dedupe_key (see services/reminder_service.py),
so running twice on the same day creates no duplicates. "Today" is computed in
each gym's own timezone.
"""

import logging
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app import models
from app.core.database import SessionLocal
from app.core.security import login_limiter
from app.core.timeutils import gym_day_bounds_utc, gym_today
from app.repositories.domain import AttendanceRepository, MembershipRepository
from app.services import audit
from app.services.join_service import JoinService
from app.services.reminder_service import ReminderService
from app.services.staff_attendance_service import StaffAttendanceService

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
    repo = MembershipRepository(db)
    expired = repo.expire_old(gym.id, today)
    closed = AttendanceRepository(db).close_stale(gym.id, gym_day_bounds_utc(gym.timezone, today)[0])
    StaffAttendanceService(db).close_forgotten(gym.id)
    JoinService(db).purge_unanswered(gym.id)
    db.commit()
    reminders = ReminderService(db, gym).run()
    return {"gym_id": gym.id, "expired": expired, "reminders": reminders, "subscription_lapsed": lapsed, "visits_closed": closed}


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
