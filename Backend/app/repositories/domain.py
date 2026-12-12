from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import models
from app.core.timeutils import gym_day_bounds_utc, utcnow
from app.repositories.base import BaseRepository


class UserRepository(BaseRepository[models.User]):
    def __init__(self, db: Session):
        super().__init__(db, models.User)

    def by_email(self, email: str) -> models.User | None:
        return self.db.scalar(select(models.User).where(func.lower(models.User.email) == email.lower()))


class MemberRepository(BaseRepository[models.Member]):
    def __init__(self, db: Session):
        super().__init__(db, models.Member)

    def search(self, gym_id: str, q: str | None = None, status: str | None = None, limit: int = 50, offset: int = 0) -> list[models.Member]:
        stmt = select(models.Member).where(models.Member.gym_id == gym_id)
        stmt = stmt.where(models.Member.status == status) if status else stmt.where(models.Member.status != "archived")
        if q:
            like = f"%{q.lower()}%"
            stmt = stmt.where(
                func.lower(models.Member.name).like(like)
                | func.lower(models.Member.mobile_number).like(like)
                | func.lower(func.coalesce(models.Member.email, "")).like(like)
            )
        stmt = stmt.order_by(models.Member.name).limit(min(limit, 200)).offset(offset)
        return list(self.db.scalars(stmt).all())

    def by_qr_token(self, gym_id: str, token: str) -> models.Member | None:
        return self.db.scalar(select(models.Member).where(models.Member.gym_id == gym_id, models.Member.qr_token == token))

    def count(self, gym_id: str) -> int:
        return int(self.db.scalar(select(func.count()).select_from(models.Member).where(models.Member.gym_id == gym_id, models.Member.status != "archived")) or 0)


class MembershipRepository(BaseRepository[models.Membership]):
    def __init__(self, db: Session):
        super().__init__(db, models.Membership)

    def current_for_member(self, gym_id: str, member_id: str) -> models.Membership | None:
        return self.db.scalar(
            select(models.Membership)
            .where(models.Membership.gym_id == gym_id, models.Membership.member_id == member_id)
            .order_by(models.Membership.expiry_date.desc())
            .limit(1)
        )

    def expiring_count(self, gym_id: str, today: date, days: int = 7) -> int:
        stmt = select(func.count()).select_from(models.Membership).where(
            models.Membership.gym_id == gym_id,
            models.Membership.status == "active",
            models.Membership.expiry_date.between(today, today + timedelta(days=days)),
        )
        return int(self.db.scalar(stmt) or 0)

    def active_count(self, gym_id: str, today: date) -> int:
        stmt = select(func.count()).select_from(models.Membership).where(
            models.Membership.gym_id == gym_id,
            models.Membership.status == "active",
            models.Membership.expiry_date >= today,
        )
        return int(self.db.scalar(stmt) or 0)

    def expire_old(self, gym_id: str, today: date) -> int:
        """Mark lapsed memberships expired. Called only by the daily job, never by a GET (B4)."""
        rows = list(self.db.scalars(select(models.Membership).where(
            models.Membership.gym_id == gym_id,
            models.Membership.status == "active",
            models.Membership.expiry_date < today,
        )))
        for row in rows:
            row.status = "expired"
        self.db.commit()
        return len(rows)

    def expiring_on(self, gym_id: str, day: date) -> list[models.Membership]:
        return list(self.db.scalars(select(models.Membership).where(
            models.Membership.gym_id == gym_id,
            models.Membership.status == "active",
            models.Membership.expiry_date == day,
        )))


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

    def count_on_day(self, gym_id: str, tz_name: str, day: date) -> int:
        start, end = gym_day_bounds_utc(tz_name, day)
        stmt = select(func.count()).select_from(models.AttendanceRecord).where(
            models.AttendanceRecord.gym_id == gym_id,
            models.AttendanceRecord.check_in_time >= start,
            models.AttendanceRecord.check_in_time < end,
        )
        return int(self.db.scalar(stmt) or 0)


class PaymentRepository(BaseRepository[models.Payment]):
    def __init__(self, db: Session):
        super().__init__(db, models.Payment)

    def revenue(self, gym_id: str, since: date | None = None) -> Decimal:
        stmt = select(func.coalesce(func.sum(models.Payment.paid_amount), 0)).where(models.Payment.gym_id == gym_id)
        if since:
            stmt = stmt.where(models.Payment.payment_date >= since)
        return Decimal(str(self.db.scalar(stmt) or 0)).quantize(Decimal("0.01"))

    def dues(self, gym_id: str) -> Decimal:
        stmt = select(func.coalesce(func.sum(models.Payment.due_amount), 0)).where(models.Payment.gym_id == gym_id)
        return Decimal(str(self.db.scalar(stmt) or 0)).quantize(Decimal("0.01"))


class DashboardRepository:
    def __init__(self, db: Session):
        self.db = db

    def inactive_members(self, gym_id: str, days: int = 14) -> int:
        cutoff = utcnow() - timedelta(days=days)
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
