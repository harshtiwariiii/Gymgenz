from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import models
from app.core.timeutils import gym_today
from app.repositories.domain import AttendanceRepository, DashboardRepository, MembershipRepository, PaymentRepository
from app.schemas import DashboardSummary


class DashboardService:
    """Read-only. Expiry is the daily job's work (B4), so counts here use dates
    instead of relying on the status column being up to date."""

    def __init__(self, db: Session):
        self.db = db
        self.memberships = MembershipRepository(db)
        self.attendance = AttendanceRepository(db)
        self.payments = PaymentRepository(db)
        self.dashboard = DashboardRepository(db)

    def summary(self, gym: models.Gym) -> DashboardSummary:
        today = gym_today(gym.timezone)
        count = lambda *conds: int(self.db.scalar(select(func.count()).select_from(models.Member).where(models.Member.gym_id == gym.id, *conds)) or 0)  # noqa: E731
        return DashboardSummary(
            total_members=count(models.Member.status != "archived"),
            active_members=count(models.Member.status == "active"),
            expiring_memberships=self.memberships.expiring_count(gym.id, today),
            revenue=self.payments.revenue(gym.id),
            revenue_this_month=self.payments.revenue(gym.id, since=today.replace(day=1)),
            dues_outstanding=self.payments.dues(gym.id),
            todays_attendance=self.attendance.count_on_day(gym.id, gym.timezone, today),
            inactive_members=self.dashboard.inactive_members(gym.id),
        )
