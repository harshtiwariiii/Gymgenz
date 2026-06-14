from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app import models
from app.api.deps import require_roles, tenant_gym_id
from app.core.database import get_db
from app.repositories.base import BaseRepository
from app.schemas import UserOut


router = APIRouter()


@router.get("", response_model=list[UserOut])
def list_users(db: Session = Depends(get_db), user=Depends(require_roles("gym_owner", "super_admin"))):
    if user.role.name == "super_admin":
        return BaseRepository(db, models.User).list()
    return BaseRepository(db, models.User).list(tenant_gym_id(user))
