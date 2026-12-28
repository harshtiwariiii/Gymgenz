from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app import models
from app.core.timeutils import gym_day_bounds_utc, gym_today, utcnow
from app.repositories.domain import AttendanceRepository, MemberRepository, MembershipRepository
from app.services.locks import lock_row

BLOCK_REASONS = {"none": "has no membership", "frozen": "has a frozen membership", "not_started": "has a membership that hasn't started"}


def membership_state(membership: models.Membership | None, today) -> str:
    if membership is None:
        return "none"
    if membership.frozen_from and membership.frozen_until and membership.frozen_from <= today <= membership.frozen_until:
        return "frozen"
    if membership.status == "active" and membership.start_date <= today <= membership.expiry_date:
        return "active"
    if membership.status == "active" and membership.start_date > today:
        return "not_started"
    return "expired"


class AttendanceService:
    def __init__(self, db: Session):
        self.db = db
        self.attendance = AttendanceRepository(db)
        self.members = MemberRepository(db)
        self.memberships = MembershipRepository(db)

    def check_in(self, gym: models.Gym, qr_token: str | None, source_type: str = "qr_code", member_id: str | None = None) -> dict:
        member = self.members.get(member_id) if member_id else self.members.by_qr_token(gym.id, qr_token)
        if not member or member.gym_id != gym.id or member.status == "archived":
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Member not found" if member_id else "QR token not found")
        today = gym_today(gym.timezone)
        membership, paid_until = self.memberships.on_day(gym.id, member.id, today)
        membership_status = membership_state(membership, today)
        if gym.block_expired_checkin and membership_status != "active":
            reason = BLOCK_REASONS.get(membership_status, "has an expired membership")
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=f"{member.name} {reason}. Renew at the desk to check in.")

        # A visit from an earlier day that was never checked out is closed, so it can't
        # swallow today's visit. Scanning twice on the same day keeps one visit: the
        # member's row is locked first, so two scans at the same moment (a scanner that
        # reads the card twice, two desks) can't both find no visit and both add one.
        lock_row(self.db, models.Member, member.id)
        day_start, _ = gym_day_bounds_utc(gym.timezone, today)
        self.attendance.close_stale(gym.id, day_start, member.id)
        record = self.attendance.open_for_member(gym.id, member.id, since=day_start)
        if not record:
            record = models.AttendanceRecord(gym_id=gym.id, member_id=member.id, check_in_time=utcnow(), source_type=source_type)
            self.db.add(record)
        self.db.commit()
        self.db.refresh(record)
        # Unless the gym blocks it, the desk still lets people in and shows the status.
        return {
            **{c: getattr(record, c) for c in ("id", "gym_id", "member_id", "check_in_time", "check_out_time", "duration_minutes", "source_type", "auto_closed")},
            "member_name": member.name,
            "member_photo_id": member.photo_id,
            "membership_status": membership_status,
            "expiry_date": paid_until,
        }

    def check_out(self, gym_id: str, attendance_id: str) -> models.AttendanceRecord:
        record = self.attendance.get(attendance_id)
        if not record or record.gym_id != gym_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Attendance record not found")
        if record.check_out_time:
            return record
        now = utcnow()
        start = record.check_in_time
        if start.tzinfo is None:
            start = start.replace(tzinfo=now.tzinfo)
        record.check_out_time = now
        record.duration_minutes = max(1, int((now - start).total_seconds() // 60))
        self.db.commit()
        self.db.refresh(record)
        return record
