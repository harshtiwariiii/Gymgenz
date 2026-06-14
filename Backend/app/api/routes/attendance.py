from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app import models
from app.api.deps import require_roles, tenant_gym_id
from app.core.database import get_db
from app.repositories.base import BaseRepository
from app.schemas import AttendanceCheckIn, AttendanceCheckOut, AttendanceOut
from app.services.attendance_service import AttendanceService


router = APIRouter()
staff = require_roles("gym_owner", "receptionist", "trainer", "super_admin")


@router.get("", response_model=list[AttendanceOut])
def list_attendance(db: Session = Depends(get_db), user=Depends(staff)):
    return BaseRepository(db, models.AttendanceRecord).list(tenant_gym_id(user), limit=200)


@router.post("/check-in", response_model=AttendanceOut, status_code=status.HTTP_201_CREATED)
def check_in(payload: AttendanceCheckIn, db: Session = Depends(get_db), user=Depends(staff)):
    return AttendanceService(db).check_in(tenant_gym_id(user), payload.qr_token, payload.source_type)


@router.post("/check-out", response_model=AttendanceOut)
def check_out(payload: AttendanceCheckOut, db: Session = Depends(get_db), user=Depends(staff)):
    return AttendanceService(db).check_out(tenant_gym_id(user), payload.attendance_id)
