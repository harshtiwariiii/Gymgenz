"""Self-service for the member role (B12): own card, membership, attendance, payments,
reminders, data export and deletion request. Devices (push) work for every role."""

import json
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models
from app.api.deps import Scope, get_current_user, resolve_member, scope_for
from app.core.database import get_db
from app.core.timeutils import gym_today
from app.repositories.base import BaseRepository
from app.repositories.domain import MembershipRepository
from app.schemas import AttendanceOut, DeviceOut, DeviceRegister, MyCheckIn, MyHome, MyNotification, MyProfile, PaymentOut
from app.services.home_service import HomeService
from app.services.member_service import MemberService
from app.services.qr import qr_svg

router = APIRouter()
member_scope = scope_for("member")


@router.get("/profile", response_model=MyProfile)
def profile(db: Session = Depends(get_db), scope: Scope = Depends(member_scope)):
    member = resolve_member(db, scope, None)
    today = gym_today(scope.gym.timezone)
    ms, paid_until = MembershipRepository(db).on_day(scope.gym_id, member.id, today)
    membership = None
    if ms:
        membership = {
            "id": ms.id, "gym_id": ms.gym_id, "member_id": ms.member_id, "plan_id": ms.plan_id,
            "start_date": ms.start_date, "expiry_date": paid_until, "status": ms.status,
            "member_name": member.name, "plan_name": ms.plan.name, "days_left": (paid_until - today).days,
            "frozen_from": ms.frozen_from, "frozen_until": ms.frozen_until,
        }
    return {"member": member, "gym": scope.gym, "membership": membership}


@router.get("/home", response_model=MyHome)
def home(db: Session = Depends(get_db), scope: Scope = Depends(member_scope)):
    """Everything the home screen shows about training: visits, streak, weight, strength, food."""
    return HomeService(db).home(scope.gym, resolve_member(db, scope, None))


@router.get("/checked-in", response_model=MyCheckIn)
def checked_in(db: Session = Depends(get_db), scope: Scope = Depends(member_scope)):
    """Has the front desk checked me in today? Asked while my code is on the screen."""
    member = resolve_member(db, scope, None)
    return {"checked_in_at": HomeService(db).checked_in_at(scope.gym, member, gym_today(scope.gym.timezone))}


@router.get("/qr.svg")
def my_qr(db: Session = Depends(get_db), scope: Scope = Depends(member_scope)):
    member = resolve_member(db, scope, None)
    return Response(content=qr_svg(member.qr_token, scale=8), media_type="image/svg+xml")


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


@router.get("/notifications", response_model=list[MyNotification])
def my_notifications(limit: int = Query(30, ge=1, le=100), db: Session = Depends(get_db), scope: Scope = Depends(member_scope)):
    """Renewal reminders and other messages from the gym, newest first."""
    member = resolve_member(db, scope, None)
    return BaseRepository(db, models.Notification).list(
        scope.gym_id, limit, 0, order_by=models.Notification.created_at.desc(),
        filters=[models.Notification.member_id == member.id, models.Notification.status.not_in(("dismissed", "withdrawn"))],
    )


@router.post("/notifications/{notification_id}/read", response_model=MyNotification)
def mark_read(notification_id: str, db: Session = Depends(get_db), scope: Scope = Depends(member_scope)):
    member = resolve_member(db, scope, None)
    n = db.get(models.Notification, notification_id)
    if not n or n.gym_id != scope.gym_id or n.member_id != member.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found")
    if n.read_at is None:
        n.read_at = datetime.now(UTC)
        db.commit()
        db.refresh(n)
    return n


@router.post("/qr/rotate", response_model=MyProfile)
def rotate_my_qr(db: Session = Depends(get_db), scope: Scope = Depends(member_scope)):
    """New check-in code if a screenshot of the old one got around."""
    member = resolve_member(db, scope, None)
    MemberService(db).rotate_qr(scope.gym_id, member.id, scope.user)
    return profile(db, scope)


@router.get("/export")
def export_my_data(db: Session = Depends(get_db), scope: Scope = Depends(member_scope)):
    """Everything the gym holds about me, as a JSON download (DPDP Act)."""
    member = resolve_member(db, scope, None)
    data = MemberService(db).export(scope.gym_id, member.id)
    return Response(content=json.dumps(data, ensure_ascii=False, indent=2), media_type="application/json",
                    headers={"Content-Disposition": "attachment; filename=my-gymflow-data.json"})


@router.post("/erasure-request", status_code=status.HTTP_202_ACCEPTED)
def request_erasure(db: Session = Depends(get_db), scope: Scope = Depends(member_scope)):
    """Ask the gym to delete my data. The owner sees the request and carries it out."""
    member = resolve_member(db, scope, None)
    MemberService(db).request_erasure(scope.gym_id, member)
    return {"detail": "Your request was sent to the gym. They will erase your data and your login will stop working."}


# Push notification devices (Android, iOS, web) ---------------------------------

@router.post("/devices", response_model=DeviceOut, status_code=status.HTTP_201_CREATED)
def register_device(payload: DeviceRegister, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    """The app sends its push token after sign-in. The same token moves to the newest user."""
    device = db.scalar(select(models.Device).where(models.Device.push_token == payload.push_token))
    now = datetime.now(UTC)
    if device:
        device.user_id, device.platform, device.app_version, device.last_seen_at = user.id, payload.platform, payload.app_version, now
    else:
        device = models.Device(user_id=user.id, platform=payload.platform, push_token=payload.push_token, app_version=payload.app_version, created_at=now, last_seen_at=now)
        db.add(device)
    db.commit()
    db.refresh(device)
    return device


@router.delete("/devices/{device_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_device(device_id: str, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    device = db.get(models.Device, device_id)
    if not device or device.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Device not found")
    db.delete(device)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
