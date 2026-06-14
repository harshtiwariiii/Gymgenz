from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app import models
from app.api.deps import require_roles, tenant_gym_id
from app.core.database import get_db
from app.repositories.base import BaseRepository
from app.schemas import NotificationCreate, NotificationOut


router = APIRouter()
staff = require_roles("gym_owner", "receptionist", "trainer", "super_admin")


@router.get("", response_model=list[NotificationOut])
def list_notifications(db: Session = Depends(get_db), user=Depends(staff)):
    return BaseRepository(db, models.Notification).list(tenant_gym_id(user), limit=200)


@router.post("", response_model=NotificationOut, status_code=status.HTTP_201_CREATED)
def create_notification(payload: NotificationCreate, db: Session = Depends(get_db), user=Depends(staff)):
    return BaseRepository(db, models.Notification).create({**payload.dict(), "gym_id": tenant_gym_id(user)})
