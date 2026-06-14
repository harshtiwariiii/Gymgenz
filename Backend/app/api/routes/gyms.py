from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app import models
from app.api.deps import require_roles
from app.core.database import get_db
from app.repositories.base import BaseRepository
from app.schemas import GymCreate, GymOut


router = APIRouter()


@router.get("", response_model=list[GymOut])
def list_gyms(db: Session = Depends(get_db), user=Depends(require_roles("super_admin"))):
    return BaseRepository(db, models.Gym).list()


@router.post("", response_model=GymOut, status_code=status.HTTP_201_CREATED)
def create_gym(payload: GymCreate, db: Session = Depends(get_db), user=Depends(require_roles("super_admin"))):
    return BaseRepository(db, models.Gym).create(payload.dict())
