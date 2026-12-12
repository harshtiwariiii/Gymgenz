from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app import models
from app.api.deps import FRONT_DESK_ROLES, STAFF_ROLES, Scope, get_owned, scope_for
from app.core.database import get_db
from app.repositories.base import BaseRepository
from app.schemas import AttendanceCheckIn, AttendanceCheckOut, AttendanceOut, CheckInResult
from app.services.attendance_service import AttendanceService

router = APIRouter()


@router.get("", response_model=list[AttendanceOut])
def list_attendance(
    member_id: str | None = None,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    scope: Scope = Depends(scope_for(*STAFF_ROLES)),
):
    filters = []
    if member_id:
        get_owned(db, models.Member, member_id, scope.gym_id, "Member")
        filters.append(models.AttendanceRecord.member_id == member_id)
    return BaseRepository(db, models.AttendanceRecord).list(
        scope.gym_id, limit, offset, order_by=models.AttendanceRecord.check_in_time.desc(), filters=filters
    )


@router.post("/check-in", response_model=CheckInResult, status_code=status.HTTP_201_CREATED)
def check_in(payload: AttendanceCheckIn, db: Session = Depends(get_db), scope: Scope = Depends(scope_for(*FRONT_DESK_ROLES, "trainer"))):
    return AttendanceService(db).check_in(scope.gym, payload.qr_token, payload.source_type)


@router.post("/check-out", response_model=AttendanceOut)
def check_out(payload: AttendanceCheckOut, db: Session = Depends(get_db), scope: Scope = Depends(scope_for(*FRONT_DESK_ROLES, "trainer"))):
    return AttendanceService(db).check_out(scope.gym_id, payload.attendance_id)
