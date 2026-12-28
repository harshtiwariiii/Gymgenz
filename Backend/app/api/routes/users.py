from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import models
from app.api.deps import Scope, get_owned, scope_for
from app.core.database import get_db
from app.core.saas import effective_tier
from app.core.security import hash_password
from app.core.timeutils import gym_today
from app.models import new_id
from app.repositories.domain import UserRepository
from app.schemas import UserOut
from app.services import audit
from app.services.auth_service import AuthService
from app.services.locks import lock_gym
from app.services.staff_attendance_service import StaffAttendanceService

router = APIRouter()

STAFF_ONLY = ("receptionist", "trainer")


def staff_count(db: Session, gym_id: str) -> int:
    """Active receptionist and trainer logins (the owner is not counted)."""
    stmt = (
        select(func.count()).select_from(models.User).join(models.Role)
        .where(models.User.gym_id == gym_id, models.User.is_active.is_(True), models.Role.name.in_(STAFF_ONLY))
    )
    return int(db.scalar(stmt) or 0)


def _check_staff_limit(db: Session, gym: models.Gym) -> None:
    tier = effective_tier(gym, gym_today(gym.timezone))
    if tier.staff_limit is not None and staff_count(db, gym.id) >= tier.staff_limit:
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail=f"The {tier.name} plan allows {tier.staff_limit} staff login{'s' if tier.staff_limit > 1 else ''} besides the owner. Upgrade to add more.",
        )


class StaffCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    role: Literal["receptionist", "trainer"]


class StaffUpdate(BaseModel):
    """Owner manages a staff login: rename, change role, switch off/on, set a new password."""

    name: str | None = Field(default=None, min_length=2, max_length=120)
    role: Literal["receptionist", "trainer"] | None = None
    is_active: bool | None = None
    password: str | None = Field(default=None, min_length=8, max_length=128)


@router.get("", response_model=list[UserOut])
def list_users(limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0), db: Session = Depends(get_db), scope: Scope = Depends(scope_for("gym_owner"))):
    """The gym's owner and staff logins. Member app logins are managed on the Members page."""
    stmt = (
        select(models.User).join(models.Role)
        .where(models.User.gym_id == scope.gym_id, models.Role.name.in_(("gym_owner", *STAFF_ONLY)))
        .order_by(models.User.created_at).limit(limit).offset(offset)
    )
    return list(db.scalars(stmt).unique())


@router.post("", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_staff(payload: StaffCreate, db: Session = Depends(get_db), scope: Scope = Depends(scope_for("gym_owner"))):
    lock_gym(db, scope.gym_id)  # two owners adding staff at once can't pass the limit together
    _check_staff_limit(db, scope.gym)
    if UserRepository(db).by_email(payload.email):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")
    role = db.scalar(select(models.Role).where(models.Role.name == payload.role))
    user = models.User(id=new_id(), gym_id=scope.gym_id, role=role, name=payload.name, email=payload.email.lower(), password_hash=hash_password(payload.password))
    db.add(user)
    audit.record(db, scope.gym_id, scope.user, "staff.create", "user", user.id, f"{payload.role} {payload.email.lower()}")
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered") from exc
    db.refresh(user)
    return user


@router.patch("/{user_id}", response_model=UserOut)
def update_staff(user_id: str, payload: StaffUpdate, db: Session = Depends(get_db), scope: Scope = Depends(scope_for("gym_owner"))):
    """Switching a login off or setting a new password signs that person out everywhere."""
    user = get_owned(db, models.User, user_id, scope.gym_id, "Staff login")
    if user.role.name not in STAFF_ONLY:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only receptionist and trainer logins can be changed here")
    data = payload.model_dump(exclude_unset=True)
    changes = []
    if data.get("name"):
        user.name = data["name"]
        changes.append("name")
    if data.get("role") and data["role"] != user.role.name:
        user.role = db.scalar(select(models.Role).where(models.Role.name == data["role"]))
        changes.append(f"role {data['role']}")
    end_sessions = False
    if data.get("is_active") is not None and data["is_active"] != user.is_active:
        if data["is_active"]:
            lock_gym(db, scope.gym_id)
            _check_staff_limit(db, scope.gym)
        user.is_active = data["is_active"]
        end_sessions = not data["is_active"]
        if end_sessions:
            StaffAttendanceService(db).end_for(scope.gym_id, user.id)
        changes.append("enabled" if data["is_active"] else "disabled")
    if data.get("password"):
        user.password_hash = hash_password(data["password"])
        end_sessions = True
        changes.append("password reset")
    audit.record(db, scope.gym_id, scope.user, "staff.update", "user", user.id, f"{user.email}: {', '.join(changes) or 'no change'}")
    db.commit()
    if end_sessions:
        AuthService(db).revoke(user)
    db.refresh(user)
    return user
