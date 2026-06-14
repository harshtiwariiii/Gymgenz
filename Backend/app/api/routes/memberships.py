from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app import models
from app.api.deps import require_roles, tenant_gym_id
from app.core.database import get_db
from app.repositories.base import BaseRepository
from app.schemas import MembershipCreate, MembershipOut, PlanCreate, PlanOut


router = APIRouter()
membership_router = APIRouter()
staff = require_roles("gym_owner", "receptionist", "trainer", "super_admin")
writers = require_roles("gym_owner", "receptionist", "super_admin")


@router.get("", response_model=list[PlanOut])
def list_plans(db: Session = Depends(get_db), user=Depends(staff)):
    return BaseRepository(db, models.MembershipPlan).list(tenant_gym_id(user))


@router.post("", response_model=PlanOut, status_code=status.HTTP_201_CREATED)
def create_plan(payload: PlanCreate, db: Session = Depends(get_db), user=Depends(writers)):
    return BaseRepository(db, models.MembershipPlan).create({**payload.dict(), "gym_id": tenant_gym_id(user)})


@membership_router.get("", response_model=list[MembershipOut])
def list_memberships(db: Session = Depends(get_db), user=Depends(staff)):
    return BaseRepository(db, models.Membership).list(tenant_gym_id(user))


@membership_router.post("", response_model=MembershipOut, status_code=status.HTTP_201_CREATED)
def create_membership(payload: MembershipCreate, db: Session = Depends(get_db), user=Depends(writers)):
    gym_id = tenant_gym_id(user)
    member = db.get(models.Member, payload.member_id)
    plan = db.get(models.MembershipPlan, payload.plan_id)
    if not member or member.gym_id != gym_id or not plan or plan.gym_id != gym_id:
        raise HTTPException(status_code=404, detail="Member or plan not found")
    data = payload.dict()
    if data["expiry_date"] <= data["start_date"]:
        data["expiry_date"] = data["start_date"] + timedelta(days=30 * plan.duration_months)
    return BaseRepository(db, models.Membership).create({**data, "gym_id": gym_id})
