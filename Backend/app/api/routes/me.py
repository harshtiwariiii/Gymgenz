"""Self-service for the member role (B12): own card, membership, attendance, payments."""

import segno
from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app import models
from app.api.deps import Scope, resolve_member, scope_for
from app.core.database import get_db
from app.core.timeutils import gym_today
from app.repositories.base import BaseRepository
from app.repositories.domain import MembershipRepository
from app.schemas import AttendanceOut, MyProfile, PaymentOut

router = APIRouter()
member_scope = scope_for("member")


@router.get("/profile", response_model=MyProfile)
def profile(db: Session = Depends(get_db), scope: Scope = Depends(member_scope)):
    member = resolve_member(db, scope, None)
    ms = MembershipRepository(db).current_for_member(scope.gym_id, member.id)
    today = gym_today(scope.gym.timezone)
    membership = None
    if ms:
        membership = {
            "id": ms.id, "gym_id": ms.gym_id, "member_id": ms.member_id, "plan_id": ms.plan_id,
            "start_date": ms.start_date, "expiry_date": ms.expiry_date, "status": ms.status,
            "member_name": member.name, "plan_name": ms.plan.name, "days_left": (ms.expiry_date - today).days,
        }
    return {"member": member, "gym": scope.gym, "membership": membership}


@router.get("/qr.svg")
def my_qr(db: Session = Depends(get_db), scope: Scope = Depends(member_scope)):
    member = resolve_member(db, scope, None)
    return Response(content=segno.make(member.qr_token, error="m").svg_inline(scale=8, border=2), media_type="image/svg+xml")


@router.get("/attendance", response_model=list[AttendanceOut])
def my_attendance(limit: int = Query(30, ge=1, le=200), offset: int = Query(0, ge=0), db: Session = Depends(get_db), scope: Scope = Depends(member_scope)):
    member = resolve_member(db, scope, None)
    return BaseRepository(db, models.AttendanceRecord).list(
        scope.gym_id, limit, offset, order_by=models.AttendanceRecord.check_in_time.desc(), filters=[models.AttendanceRecord.member_id == member.id]
    )


@router.get("/payments", response_model=list[PaymentOut])
def my_payments(limit: int = Query(30, ge=1, le=200), offset: int = Query(0, ge=0), db: Session = Depends(get_db), scope: Scope = Depends(member_scope)):
    member = resolve_member(db, scope, None)
    return BaseRepository(db, models.Payment).list(
        scope.gym_id, limit, offset, order_by=models.Payment.payment_date.desc(), filters=[models.Payment.member_id == member.id]
    )
