from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models
from app.api.deps import Scope, scope_for
from app.core.database import get_db
from app.core.security import hash_password
from app.repositories.base import BaseRepository
from app.repositories.domain import UserRepository
from app.schemas import UserOut

router = APIRouter()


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
    if UserRepository(db).by_email(payload.email):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")
    role = db.scalar(select(models.Role).where(models.Role.name == payload.role))
    user = models.User(gym_id=scope.gym_id, role=role, name=payload.name, email=payload.email.lower(), password_hash=hash_password(payload.password))
    db.add(user)
    db.commit()
    db.refresh(user)
    return user
