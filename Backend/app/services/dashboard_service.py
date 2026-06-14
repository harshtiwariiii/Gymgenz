from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import models
from app.repositories.domain import AttendanceRepository, DashboardRepository, MembershipRepository, PaymentRepository
from app.schemas import DashboardSummary


class DashboardService:
    def __init__(self, db: Session):
        self.db = db
        self.memberships = MembershipRepository(db)
        self.attendance = AttendanceRepository(db)
        self.payments = PaymentRepository(db)
        self.dashboard = DashboardRepository(db)

    def summary(self, gym_id: str) -> DashboardSummary:
        self.memberships.expire_old(gym_id)
        total_members = int(self.db.scalar(select(func.count()).select_from(models.Member).where(models.Member.gym_id == gym_id)) or 0)
        active_members = int(self.db.scalar(select(func.count()).select_from(models.Member).where(models.Member.gym_id == gym_id, models.Member.status == "active")) or 0)
        return DashboardSummary(
            total_members=total_members,
            active_members=active_members,
            expiring_memberships=self.memberships.expiring_count(gym_id),
            revenue=self.payments.revenue(gym_id),
            todays_attendance=self.attendance.todays_count(gym_id),
            inactive_members=self.dashboard.inactive_members(gym_id),
        )
