from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app import models
from app.core.timeutils import gym_today, utcnow
from app.repositories.domain import AttendanceRepository, MemberRepository, MembershipRepository


class AttendanceService:
    def __init__(self, db: Session):
        self.db = db
        self.attendance = AttendanceRepository(db)
        self.members = MemberRepository(db)
        self.memberships = MembershipRepository(db)

    def check_in(self, gym: models.Gym, qr_token: str, source_type: str = "qr_code") -> dict:
        member = self.members.by_qr_token(gym.id, qr_token)
        if not member or member.status == "archived":
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="QR token not found")
        membership = self.memberships.current_for_member(gym.id, member.id)
        today = gym_today(gym.timezone)
        membership_status = "none"
        if membership:
            membership_status = "active" if membership.expiry_date >= today and membership.status == "active" else "expired"
        record = self.attendance.open_for_member(gym.id, member.id)
        if not record:
            record = self.attendance.create({
                "gym_id": gym.id,
                "member_id": member.id,
                "check_in_time": utcnow(),
                "source_type": source_type,
            })
        # The desk still lets people in; it shows the status so staff can ask for renewal.
        return {
            **{c: getattr(record, c) for c in ("id", "gym_id", "member_id", "check_in_time", "check_out_time", "duration_minutes", "source_type")},
            "member_name": member.name,
            "membership_status": membership_status,
            "expiry_date": membership.expiry_date if membership else None,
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
