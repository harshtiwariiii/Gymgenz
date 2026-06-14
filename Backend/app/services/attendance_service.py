from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app import models
from app.repositories.domain import AttendanceRepository, MemberRepository


class AttendanceService:
    def __init__(self, db: Session):
        self.db = db
        self.attendance = AttendanceRepository(db)
        self.members = MemberRepository(db)

    def check_in(self, gym_id: str, qr_token: str, source_type: str = "qr_code") -> models.AttendanceRecord:
        member = self.members.by_qr_token(gym_id, qr_token)
        if not member:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="QR token not found")
        open_record = self.attendance.open_for_member(gym_id, member.id)
        if open_record:
            return open_record
        return self.attendance.create({
            "gym_id": gym_id,
            "member_id": member.id,
            "check_in_time": datetime.now(timezone.utc),
            "source_type": source_type,
        })

    def check_out(self, gym_id: str, attendance_id: str) -> models.AttendanceRecord:
        record = self.attendance.get(attendance_id)
        if not record or record.gym_id != gym_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Attendance record not found")
        now = datetime.now(timezone.utc)
        start = record.check_in_time
        if start.tzinfo is None:
            start = start.replace(tzinfo=timezone.utc)
        record.check_out_time = now
        record.duration_minutes = max(1, int((now - start).total_seconds() // 60))
        self.db.commit()
        self.db.refresh(record)
        return record
