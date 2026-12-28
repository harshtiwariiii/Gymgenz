from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models
from app.api.deps import FRONT_DESK_ROLES, STAFF_ROLES, Scope, get_owned, scope_for
from app.core.database import get_db
from app.core.timeutils import gym_day_bounds_utc, gym_today
from app.repositories.base import BaseRepository
from app.schemas import AttendanceCheckIn, AttendanceCheckOut, AttendanceOut, CheckInResult
from app.services.attendance_service import AttendanceService

router = APIRouter()


@router.get("", response_model=list[AttendanceOut])
def list_attendance(
    member_id: str | None = None,
    inside: bool = Query(False, description="true: only people who came in today and haven't left"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    scope: Scope = Depends(scope_for(*STAFF_ROLES)),
):
    filters = []
    if member_id:
        get_owned(db, models.Member, member_id, scope.gym_id, "Member")
        filters.append(models.AttendanceRecord.member_id == member_id)
    if inside:
        today = gym_day_bounds_utc(scope.gym.timezone, gym_today(scope.gym.timezone))[0]
        filters += [models.AttendanceRecord.check_out_time.is_(None), models.AttendanceRecord.check_in_time >= today]
    rows = BaseRepository(db, models.AttendanceRecord).list(
        scope.gym_id, limit, offset, order_by=models.AttendanceRecord.check_in_time.desc(), filters=filters
    )
    # Names and photos come with the visits, so the desk never has to load every member to show them.
    ids = {r.member_id for r in rows}
    found = db.scalars(select(models.Member).where(models.Member.gym_id == scope.gym_id, models.Member.id.in_(ids))).all() if ids else []
    members = {m.id: m for m in found}

    def out(r: models.AttendanceRecord) -> AttendanceOut:
        m = members.get(r.member_id)
        return AttendanceOut.model_validate(r).model_copy(update={"member_name": m.name if m else None, "member_photo_id": m.photo_id if m else None})

    return [out(r) for r in rows]


@router.post("/check-in", response_model=CheckInResult, status_code=status.HTTP_201_CREATED)
def check_in(payload: AttendanceCheckIn, db: Session = Depends(get_db), scope: Scope = Depends(scope_for(*FRONT_DESK_ROLES, "trainer"))):
    return AttendanceService(db).check_in(scope.gym, payload.qr_token, "manual" if payload.member_id else payload.source_type, payload.member_id)


@router.post("/check-out", response_model=AttendanceOut)
def check_out(payload: AttendanceCheckOut, db: Session = Depends(get_db), scope: Scope = Depends(scope_for(*FRONT_DESK_ROLES, "trainer"))):
    return AttendanceService(db).check_out(scope.gym_id, payload.attendance_id)
