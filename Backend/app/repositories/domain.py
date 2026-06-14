from datetime import date, datetime, timedelta, timezone

from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session

from app import models
from app.repositories.base import BaseRepository


class UserRepository(BaseRepository[models.User]):
    def __init__(self, db: Session):
        super().__init__(db, models.User)

    def by_email(self, email: str) -> models.User | None:
        return self.db.scalar(select(models.User).where(models.User.email == email))


class MemberRepository(BaseRepository[models.Member]):
    def __init__(self, db: Session):
        super().__init__(db, models.Member)

    def search(self, gym_id: str, q: str | None = None) -> list[models.Member]:
        stmt = select(models.Member).where(models.Member.gym_id == gym_id)
        if q:
            like = f"%{q.lower()}%"
            stmt = stmt.where(
                func.lower(models.Member.name).like(like)
                | func.lower(models.Member.mobile_number).like(like)
                | func.lower(models.Member.email).like(like)
            )
        return list(self.db.scalars(stmt.order_by(models.Member.name)).all())

    def by_qr_token(self, gym_id: str, token: str) -> models.Member | None:
        return self.db.scalar(select(models.Member).where(models.Member.gym_id == gym_id, models.Member.qr_token == token))


class MembershipRepository(BaseRepository[models.Membership]):
    def __init__(self, db: Session):
        super().__init__(db, models.Membership)

    def expiring_count(self, gym_id: str, days: int = 7) -> int:
        today = date.today()
        end = today + timedelta(days=days)
        stmt = select(func.count()).select_from(models.Membership).where(
            models.Membership.gym_id == gym_id,
            models.Membership.status == "active",
            models.Membership.expiry_date.between(today, end),
        )
        return int(self.db.scalar(stmt) or 0)

    def expire_old(self, gym_id: str) -> int:
        stmt = select(models.Membership).where(
            models.Membership.gym_id == gym_id,
            models.Membership.status == "active",
            models.Membership.expiry_date < date.today(),
        )
        rows = list(self.db.scalars(stmt))
        for row in rows:
            row.status = "expired"
        self.db.commit()
        return len(rows)


class AttendanceRepository(BaseRepository[models.AttendanceRecord]):
    def __init__(self, db: Session):
        super().__init__(db, models.AttendanceRecord)

    def open_for_member(self, gym_id: str, member_id: str) -> models.AttendanceRecord | None:
        return self.db.scalar(
            select(models.AttendanceRecord).where(
                models.AttendanceRecord.gym_id == gym_id,
                models.AttendanceRecord.member_id == member_id,
                models.AttendanceRecord.check_out_time.is_(None),
            )
        )

    def todays_count(self, gym_id: str) -> int:
        now = datetime.now(timezone.utc)
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        stmt = select(func.count()).select_from(models.AttendanceRecord).where(
            models.AttendanceRecord.gym_id == gym_id,
            models.AttendanceRecord.check_in_time >= start,
        )
        return int(self.db.scalar(stmt) or 0)


class PaymentRepository(BaseRepository[models.Payment]):
    def __init__(self, db: Session):
        super().__init__(db, models.Payment)

    def revenue(self, gym_id: str) -> float:
        stmt = select(func.coalesce(func.sum(models.Payment.paid_amount), 0)).where(models.Payment.gym_id == gym_id)
        return float(self.db.scalar(stmt) or 0)


class DashboardRepository:
    def __init__(self, db: Session):
        self.db = db

    def inactive_members(self, gym_id: str, days: int = 14) -> int:
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)
        recent = select(models.AttendanceRecord.member_id).where(
            models.AttendanceRecord.gym_id == gym_id,
            models.AttendanceRecord.check_in_time >= cutoff,
        )
        stmt = select(func.count()).select_from(models.Member).where(
            models.Member.gym_id == gym_id,
            models.Member.status == "active",
            models.Member.id.not_in(recent),
        )
        return int(self.db.scalar(stmt) or 0)
