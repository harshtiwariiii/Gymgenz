"""Staff attendance: receptionists and trainers clock in and out, the owner sees who is on
duty and each person's month (days and hours, for salary), and corrects mistakes.

A shift nobody clocked out of is closed after LONGEST_SHIFT with unknown hours. It counts as
a day worked but adds no hours, and the owner sees it as a missed clock-out to fill in.
"""

from datetime import UTC, date, datetime, time, timedelta

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import models
from app.core.timeutils import add_months, gym_day_bounds_utc, gym_today, gym_zone, utcnow
from app.models import new_id
from app.services import audit

STAFF = ("receptionist", "trainer")
LONGEST_SHIFT = timedelta(hours=16)
YEARS = range(2000, 2101)
Shift = models.StaffShift


def _utc(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=UTC)  # SQLite drops the zone


def parse_month(value: str | None, today: date) -> date:
    if not value:
        return today.replace(day=1)
    try:
        first = datetime.strptime(value, "%Y-%m").date()
        if first.year in YEARS:
            return first
    except ValueError:
        pass
    raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="month must look like 2026-12")


class StaffAttendanceService:
    def __init__(self, db: Session):
        self.db = db

    # Reading --------------------------------------------------------------------
    def out(self, gym: models.Gym, shift: Shift) -> dict:
        return {
            "id": shift.id, "user_id": shift.user_id, "day": _utc(shift.started_at).astimezone(gym_zone(gym.timezone)).date(),
            "started_at": shift.started_at, "ended_at": shift.ended_at, "minutes": shift.minutes, "missed_out": shift.missed_out, "source": shift.source,
        }

    def _month_shifts(self, gym: models.Gym, first: date, user_id: str | None = None) -> list[Shift]:
        start, end = gym_day_bounds_utc(gym.timezone, first)[0], gym_day_bounds_utc(gym.timezone, add_months(first, 1))[0]
        stmt = select(Shift).where(Shift.gym_id == gym.id, Shift.started_at >= start, Shift.started_at < end)
        if user_id:
            stmt = stmt.where(Shift.user_id == user_id)
        return list(self.db.scalars(stmt.order_by(Shift.started_at.desc())))

    def _open(self, gym_id: str, user_id: str) -> Shift | None:
        return self.db.scalar(select(Shift).where(Shift.gym_id == gym_id, Shift.user_id == user_id, Shift.ended_at.is_(None)))

    @staticmethod
    def _on_duty(shift: Shift | None) -> bool:
        """An open shift older than LONGEST_SHIFT was forgotten, whether or not the job has closed it yet."""
        return shift is not None and utcnow() - _utc(shift.started_at) <= LONGEST_SHIFT

    @staticmethod
    def _totals(rows: list[dict]) -> dict:
        return {"days": len({r["day"] for r in rows}), "minutes": sum(r["minutes"] or 0 for r in rows), "missed_outs": sum(1 for r in rows if r["missed_out"])}

    def mine(self, gym: models.Gym, user: models.User, month: str | None) -> dict:
        today = gym_today(gym.timezone)
        first = parse_month(month, today)
        rows = [self.out(gym, s) for s in self._month_shifts(gym, first, user.id)]
        shift = self._open(gym.id, user.id)
        day_start, _ = gym_day_bounds_utc(gym.timezone, today)
        done_today = self.db.scalars(select(Shift.minutes).where(Shift.gym_id == gym.id, Shift.user_id == user.id, Shift.started_at >= day_start))
        return {
            "month": first.strftime("%Y-%m"), "today": today, "shifts": rows, **self._totals(rows),
            "open_shift": self.out(gym, shift) if self._on_duty(shift) else None,
            "minutes_today": sum(m or 0 for m in done_today),
        }

    def board(self, gym: models.Gym, month: str | None) -> dict:
        """Every staff login with the month's totals. Someone who left stays listed for the
        months they worked."""
        today = gym_today(gym.timezone)
        first = parse_month(month, today)
        by_user: dict[str, list[dict]] = {}
        for shift in self._month_shifts(gym, first):
            by_user.setdefault(shift.user_id, []).append(self.out(gym, shift))
        open_now = {s.user_id: s for s in self.db.scalars(select(Shift).where(Shift.gym_id == gym.id, Shift.ended_at.is_(None))) if self._on_duty(s)}
        users = self.db.scalars(
            select(models.User).join(models.Role).where(models.User.gym_id == gym.id, models.Role.name.in_(STAFF)).order_by(models.User.name)
        ).unique()
        staff = []
        for user in users:
            rows = by_user.get(user.id, [])
            if not user.is_active and not rows:
                continue
            staff.append({
                "user_id": user.id, "name": user.name, "role": user.role.name, "photo_id": user.photo_id, "is_active": user.is_active,
                **self._totals(rows), "shifts": len(rows),
                "open_shift": self.out(gym, open_now[user.id]) if user.id in open_now else None,
            })
        return {"month": first.strftime("%Y-%m"), "today": today, "staff": staff}

    def of_person(self, gym: models.Gym, user_id: str, month: str | None) -> list[dict]:
        user = self._staff_user(gym, user_id)
        return [self.out(gym, s) for s in self._month_shifts(gym, parse_month(month, gym_today(gym.timezone)), user.id)]

    def _staff_user(self, gym: models.Gym, user_id: str) -> models.User:
        user = self.db.get(models.User, user_id)
        if not user or user.gym_id != gym.id or user.role.name not in STAFF:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Staff login not found")
        return user

    # Clocking in and out ----------------------------------------------------------
    def clock_in(self, gym: models.Gym, user: models.User) -> dict:
        """Tapping twice keeps the first time."""
        shift = self._open(gym.id, user.id)
        if shift and not self._on_duty(shift):
            self._forget(shift)
            self.db.flush()
            shift = None
        if shift is None:
            shift = Shift(id=new_id(), gym_id=gym.id, user_id=user.id, started_at=utcnow(), source="self")
            self.db.add(shift)
            try:
                self.db.commit()
            except IntegrityError:  # a second tap at the same moment got there first
                self.db.rollback()
                shift = self._open(gym.id, user.id)
        return self.out(gym, shift)

    def clock_out(self, gym: models.Gym, user: models.User) -> dict:
        shift = self._open(gym.id, user.id)
        if not self._on_duty(shift):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="You are not clocked in. If you forgot, ask the owner to add the shift.")
        self._end(shift, utcnow())
        self.db.commit()
        return self.out(gym, shift)

    def end_for(self, gym_id: str, user_id: str) -> None:
        """When a login is switched off, that person can't clock out any more. The caller commits."""
        shift = self._open(gym_id, user_id)
        if self._on_duty(shift):
            self._end(shift, utcnow())

    @staticmethod
    def _end(shift: Shift, at: datetime) -> None:
        shift.ended_at = at
        shift.minutes = max(1, int((at - _utc(shift.started_at)).total_seconds() // 60))
        shift.missed_out = False

    @staticmethod
    def _forget(shift: Shift) -> None:
        shift.ended_at, shift.minutes, shift.missed_out = shift.started_at, None, True

    def close_forgotten(self, gym_id: str) -> int:
        """Called by the daily job; it commits."""
        rows = list(self.db.scalars(select(Shift).where(Shift.gym_id == gym_id, Shift.ended_at.is_(None), Shift.started_at < utcnow() - LONGEST_SHIFT)))
        for shift in rows:
            self._forget(shift)
        return len(rows)

    # The owner's corrections --------------------------------------------------------
    def _times(self, gym: models.Gym, day: date, start: time, end: time) -> tuple[datetime, datetime]:
        if day.year not in YEARS:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Check the date of this shift")
        zone = gym_zone(gym.timezone)
        start, end = start.replace(tzinfo=None), end.replace(tzinfo=None)  # always the gym's clock
        begin = datetime.combine(day, start, tzinfo=zone).astimezone(UTC)
        finish = datetime.combine(day + timedelta(days=1 if end <= start else 0), end, tzinfo=zone).astimezone(UTC)
        if finish - begin > LONGEST_SHIFT:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="A shift can be at most 16 hours. Check the two times.")
        if finish > utcnow():
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="This shift ends in the future")
        return begin, finish

    def _no_overlap(self, gym_id: str, user_id: str, begin: datetime, finish: datetime, exclude_id: str | None = None) -> None:
        """Forgotten shifts have no known end, so they can't clash. One still open runs until now."""
        stmt = select(Shift).where(
            Shift.gym_id == gym_id, Shift.user_id == user_id, Shift.missed_out.is_(False), Shift.started_at < finish,
            (Shift.ended_at > begin) | Shift.ended_at.is_(None),
        )
        if exclude_id:
            stmt = stmt.where(Shift.id != exclude_id)
        if self.db.scalar(stmt.limit(1)):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="This overlaps another shift of the same person")

    def _describe(self, gym: models.Gym, user: models.User, begin: datetime, finish: datetime | None) -> str:
        zone = gym_zone(gym.timezone)
        end = _utc(finish).astimezone(zone).strftime("%H:%M") if finish else "no end"
        return f"{user.name}: {_utc(begin).astimezone(zone).strftime('%d %b %Y %H:%M')} to {end}"

    def add(self, gym: models.Gym, data: dict, actor: models.User) -> dict:
        user = self._staff_user(gym, data["user_id"])
        begin, finish = self._times(gym, data["day"], data["start"], data["end"])
        self._no_overlap(gym.id, user.id, begin, finish)
        shift = Shift(id=new_id(), gym_id=gym.id, user_id=user.id, started_at=begin, source="owner")
        self._end(shift, finish)
        self.db.add(shift)
        audit.record(self.db, gym.id, actor, "staff_shift.add", "staff_shift", shift.id, self._describe(gym, user, begin, finish))
        self.db.commit()
        return self.out(gym, shift)

    def _owned(self, gym: models.Gym, shift_id: str) -> Shift:
        shift = self.db.get(Shift, shift_id)
        if not shift or shift.gym_id != gym.id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Shift not found")
        return shift

    def change(self, gym: models.Gym, shift_id: str, data: dict, actor: models.User) -> dict:
        """Parts left out stay. The end is needed when the shift has none yet."""
        shift = self._owned(gym, shift_id)
        zone = gym_zone(gym.timezone)
        old_start = _utc(shift.started_at).astimezone(zone)
        end = data.get("end")
        if end is None:
            if shift.ended_at is None or shift.missed_out:
                raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Enter when the shift ended")
            end = _utc(shift.ended_at).astimezone(zone).time().replace(second=0, microsecond=0)
        start = data.get("start") or old_start.time().replace(second=0, microsecond=0)
        begin, finish = self._times(gym, data.get("day") or old_start.date(), start, end)
        self._no_overlap(gym.id, shift.user_id, begin, finish, exclude_id=shift.id)
        before = self._describe(gym, shift.user, shift.started_at, None if shift.missed_out else shift.ended_at)
        shift.started_at, shift.source = begin, "owner"
        self._end(shift, finish)
        audit.record(self.db, gym.id, actor, "staff_shift.update", "staff_shift", shift.id, f"{before}; now {self._describe(gym, shift.user, begin, finish)}")
        self.db.commit()
        return self.out(gym, shift)

    def remove(self, gym: models.Gym, shift_id: str, actor: models.User) -> None:
        shift = self._owned(gym, shift_id)
        audit.record(self.db, gym.id, actor, "staff_shift.delete", "staff_shift", shift.id, self._describe(gym, shift.user, shift.started_at, shift.ended_at))
        self.db.delete(shift)
        self.db.commit()
