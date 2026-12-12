from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import models
from app.api.deps import Scope, scope_for
from app.core.database import get_db
from app.core.saas import effective_tier
from app.core.security import hash_password
from app.core.timeutils import gym_today
from app.models import new_id
from app.repositories.base import BaseRepository
from app.repositories.domain import UserRepository
from app.schemas import UserOut
from app.services import audit

router = APIRouter()


def staff_count(db: Session, gym_id: str) -> int:
    """Active receptionist and trainer logins (the owner is not counted)."""
    stmt = (
        select(func.count()).select_from(models.User).join(models.Role)
        .where(models.User.gym_id == gym_id, models.User.is_active.is_(True), models.Role.name.in_(("receptionist", "trainer")))
    )
    return int(db.scalar(stmt) or 0)


class StaffCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8)
    role: Literal["receptionist", "trainer"]


@router.get("", response_model=list[UserOut])
def list_users(limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0), db: Session = Depends(get_db), scope: Scope = Depends(scope_for("gym_owner"))):
    return BaseRepository(db, models.User).list(scope.gym_id, limit, offset)


@router.post("", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_staff(payload: StaffCreate, db: Session = Depends(get_db), scope: Scope = Depends(scope_for("gym_owner"))):
    tier = effective_tier(scope.gym, gym_today(scope.gym.timezone))
    if tier.staff_limit is not None and staff_count(db, scope.gym_id) >= tier.staff_limit:
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail=f"The {tier.name} plan allows {tier.staff_limit} staff login{'s' if tier.staff_limit > 1 else ''} besides the owner. Upgrade to add more.",
        )
    if UserRepository(db).by_email(payload.email):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")
    role = db.scalar(select(models.Role).where(models.Role.name == payload.role))
    user = models.User(id=new_id(), gym_id=scope.gym_id, role=role, name=payload.name, email=payload.email.lower(), password_hash=hash_password(payload.password))
    db.add(user)
    audit.record(db, scope.gym_id, scope.user, "staff.create", "user", user.id, f"{payload.role} {payload.email.lower()}")
    db.commit()
    db.refresh(user)
    return user
