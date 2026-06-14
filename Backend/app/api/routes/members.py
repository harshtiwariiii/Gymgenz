from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.api.deps import require_roles, tenant_gym_id
from app.core.database import get_db
from app.schemas import MemberCreate, MemberOut, MemberUpdate
from app.services.member_service import MemberService


router = APIRouter()
staff = require_roles("gym_owner", "receptionist", "trainer", "super_admin")
writers = require_roles("gym_owner", "receptionist", "super_admin")


@router.get("", response_model=list[MemberOut])
def list_members(q: str | None = None, db: Session = Depends(get_db), user=Depends(staff)):
    return MemberService(db).list(tenant_gym_id(user), q)


@router.post("", response_model=MemberOut, status_code=status.HTTP_201_CREATED)
def create_member(payload: MemberCreate, db: Session = Depends(get_db), user=Depends(writers)):
    return MemberService(db).create(tenant_gym_id(user), payload.dict())


@router.put("/{member_id}", response_model=MemberOut)
def update_member(member_id: str, payload: MemberUpdate, db: Session = Depends(get_db), user=Depends(writers)):
    return MemberService(db).update(tenant_gym_id(user), member_id, payload.dict(exclude_unset=True))


@router.delete("/{member_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_member(member_id: str, db: Session = Depends(get_db), user=Depends(writers)):
    MemberService(db).delete(tenant_gym_id(user), member_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
