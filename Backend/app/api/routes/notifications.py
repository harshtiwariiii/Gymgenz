from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session, joinedload

from app import models
from app.api.deps import FRONT_DESK_ROLES, STAFF_ROLES, Scope, get_owned, has_feature, scope_for
from app.core.database import get_db
from app.repositories.base import BaseRepository
from app.schemas import NotificationCreate, NotificationOut, NotificationStatusUpdate
from app.services.messaging import whatsapp_link

router = APIRouter()


def out(n: models.Notification, whatsapp: bool) -> dict:
    """WhatsApp links are a Basic/Pro feature and need the member's consent."""
    data = NotificationOut.model_validate(n).model_dump()
    if whatsapp and n.member and n.member.whatsapp_consent:
        data["whatsapp_link"] = whatsapp_link(n.member.mobile_number, n.message)
    return data


@router.get("", response_model=list[NotificationOut])
def list_notifications(
    status_filter: str | None = Query(None, alias="status"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    scope: Scope = Depends(scope_for(*STAFF_ROLES)),
):
    filters = [models.Notification.status == status_filter] if status_filter else []
    whatsapp = has_feature(scope.gym, "whatsapp_reminders")
    return [out(n, whatsapp) for n in BaseRepository(db, models.Notification).list(
        scope.gym_id, limit, offset, filters=filters, options=(joinedload(models.Notification.member),))]


@router.post("", response_model=NotificationOut, status_code=status.HTTP_201_CREATED)
def create_notification(payload: NotificationCreate, db: Session = Depends(get_db), scope: Scope = Depends(scope_for(*FRONT_DESK_ROLES))):
    # B1: the member must belong to the caller's gym.
    if payload.member_id:
        get_owned(db, models.Member, payload.member_id, scope.gym_id, "Member")
    n = BaseRepository(db, models.Notification).create({**payload.model_dump(), "gym_id": scope.gym_id, "status": "pending"})
    return out(n, has_feature(scope.gym, "whatsapp_reminders"))


@router.patch("/{notification_id}", response_model=NotificationOut)
def update_status(notification_id: str, payload: NotificationStatusUpdate, db: Session = Depends(get_db), scope: Scope = Depends(scope_for(*FRONT_DESK_ROLES))):
    n = get_owned(db, models.Notification, notification_id, scope.gym_id, "Notification")
    n.status = payload.status
    db.commit()
    db.refresh(n)
    return out(n, has_feature(scope.gym, "whatsapp_reminders"))
