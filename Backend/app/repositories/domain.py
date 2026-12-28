import re
from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, aliased

from app import models
from app.core.timeutils import gym_date, gym_day_bounds_utc
from app.repositories.base import BaseRepository

PHONE_MARKS = re.compile(r"[\s()+-]")


def not_renewed():
    """True in SQL for a membership with no later one of the same member after it."""
    later = aliased(models.Membership)
    return ~select(later.id).where(
        later.gym_id == models.Membership.gym_id, later.member_id == models.Membership.member_id,
        later.status == "active", later.expiry_date > models.Membership.expiry_date).exists()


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
            match = (
                func.lower(models.Member.name).like(like)
                | func.lower(models.Member.mobile_number).like(like)
                | func.lower(func.coalesce(models.Member.email, "")).like(like)
            )
            # "+91 98765-43210" and "9876543210" are the same phone.
            digits = PHONE_MARKS.sub("", q)
            if len(digits) >= 3 and digits.isdigit():
                digits = digits[-10:]  # without 91 or 0 in front
                number = func.replace(func.replace(models.Member.mobile_number, " ", ""), "-", "")
                match = match | number.like(f"%{digits}%")
            stmt = stmt.where(match)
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
            .where(models.Membership.gym_id == gym_id, models.Membership.member_id == member_id, models.Membership.status != "cancelled")
            .order_by(models.Membership.expiry_date.desc())
            .limit(1)
        )

    def on_day(self, gym_id: str, member_id: str, day: date) -> tuple[models.Membership | None, date | None]:
        """The membership that covers `day`, and the last day paid for without a gap (a
        renewal made early follows straight on). With none covering it, the next one to
        start; with none to come either, the latest one."""
        rows = list(self.db.scalars(select(models.Membership).where(
            models.Membership.gym_id == gym_id, models.Membership.member_id == member_id, models.Membership.status == "active",
            models.Membership.expiry_date >= day).order_by(models.Membership.start_date)))
        if not rows:
            latest = self.current_for_member(gym_id, member_id)
            return latest, latest.expiry_date if latest else None
        current = rows[0]
        ends = current.expiry_date
        for m in rows:
            if m.start_date <= ends + timedelta(days=1):
                ends = max(ends, m.expiry_date)
        return current, ends

    def expiring_count(self, gym_id: str, today: date, days: int = 7) -> int:
        """Plans that end soon and that nobody has renewed yet."""
        stmt = select(func.count()).select_from(models.Membership).where(
            models.Membership.gym_id == gym_id,
            models.Membership.status == "active",
            models.Membership.expiry_date.between(today, today + timedelta(days=days)),
            not_renewed(),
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

    def expiring_between(self, gym_id: str, first: date, last: date) -> list[models.Membership]:
        return list(self.db.scalars(select(models.Membership).where(
            models.Membership.gym_id == gym_id,
            models.Membership.status == "active",
            models.Membership.expiry_date.between(first, last),
            not_renewed(),
        )))


class AttendanceRepository(BaseRepository[models.AttendanceRecord]):
    def __init__(self, db: Session):
        super().__init__(db, models.AttendanceRecord)

    def open_for_member(self, gym_id: str, member_id: str, since: datetime | None = None) -> models.AttendanceRecord | None:
        """The member's open visit. With since, only one that started after it (today's)."""
        stmt = select(models.AttendanceRecord).where(
            models.AttendanceRecord.gym_id == gym_id,
            models.AttendanceRecord.member_id == member_id,
            models.AttendanceRecord.check_out_time.is_(None),
        )
        if since is not None:
            stmt = stmt.where(models.AttendanceRecord.check_in_time >= since)
        return self.db.scalar(stmt.order_by(models.AttendanceRecord.check_in_time.desc()).limit(1))

    def close_stale(self, gym_id: str, before: datetime, member_id: str | None = None) -> int:
        """Visits left open before `before` (the member never checked out) are closed with
        no duration, so they stop blocking the next visit."""
        stmt = select(models.AttendanceRecord).where(
            models.AttendanceRecord.gym_id == gym_id,
            models.AttendanceRecord.check_out_time.is_(None),
            models.AttendanceRecord.check_in_time < before,
        )
        if member_id:
            stmt = stmt.where(models.AttendanceRecord.member_id == member_id)
        rows = list(self.db.scalars(stmt))
        for row in rows:
            row.check_out_time = row.check_in_time
            row.duration_minutes = None
            row.auto_closed = True
        return len(rows)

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

    @staticmethod
    def came_in():
        """True in SQL for money that really arrived: a refunded payment did, on its own day.
        An entry cancelled as a mistake never did."""
        return or_(models.Payment.status == "ok", models.Payment.refunded.is_(True))

    def refunds(self, gym: models.Gym, first: date, last: date) -> list[tuple[date, models.Payment]]:
        """Money given back in these days, each with the gym's calendar day it went out on."""
        start, end = gym_day_bounds_utc(gym.timezone, first)[0], gym_day_bounds_utc(gym.timezone, last)[1]
        rows = self.db.scalars(select(models.Payment).where(
            models.Payment.gym_id == gym.id, models.Payment.refunded.is_(True), models.Payment.voided_at >= start, models.Payment.voided_at < end,
        ).order_by(models.Payment.voided_at))
        return [(gym_date(gym.timezone, p.voided_at), p) for p in rows]

    def revenue(self, gym: models.Gym, first: date | None = None, last: date | None = None) -> Decimal:
        """Money received less money given back: in these days, or since the start."""
        paid = select(func.coalesce(func.sum(models.Payment.paid_amount), 0)).where(models.Payment.gym_id == gym.id)
        back = Decimal(0)
        if first and last:
            paid = paid.where(self.came_in(), models.Payment.payment_date.between(first, last))
            back = sum((Decimal(p.paid_amount) for _, p in self.refunds(gym, first, last)), Decimal(0))
        else:
            paid = paid.where(models.Payment.status == "ok")
        return (Decimal(str(self.db.scalar(paid) or 0)) - back).quantize(Decimal("0.01"))

    def dues(self, gym_id: str) -> Decimal:
        """What members still owe: open invoice dues plus dues on payments that have no invoice.
        Payments linked to an invoice carry no due of their own, so nothing is counted twice."""
        invoices = select(func.coalesce(func.sum(models.Invoice.due_amount), 0)).where(
            models.Invoice.gym_id == gym_id, models.Invoice.status.in_(("pending", "partial"))
        )
        loose = select(func.coalesce(func.sum(models.Payment.due_amount), 0)).where(
            models.Payment.gym_id == gym_id, models.Payment.status == "ok", models.Payment.invoice_id.is_(None)
        )
        total = Decimal(str(self.db.scalar(invoices) or 0)) + Decimal(str(self.db.scalar(loose) or 0))
        return total.quantize(Decimal("0.01"))
