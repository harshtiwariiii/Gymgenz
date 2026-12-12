from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models
from app.api.deps import FRONT_DESK_ROLES, STAFF_ROLES, Scope, get_owned, scope_for
from app.core.database import get_db
from app.core.timeutils import gym_today, membership_expiry
from app.models import new_id
from app.repositories.base import BaseRepository
from app.schemas import MembershipCreate, MembershipDetail, MembershipOut, PlanCreate, PlanOut
from app.services import audit
from app.services.billing import issue_invoice

router = APIRouter()
membership_router = APIRouter()


@router.get("", response_model=list[PlanOut])
def list_plans(db: Session = Depends(get_db), scope: Scope = Depends(scope_for(*STAFF_ROLES))):
    return BaseRepository(db, models.MembershipPlan).list(scope.gym_id, order_by=models.MembershipPlan.duration_months)


@router.post("", response_model=PlanOut, status_code=status.HTTP_201_CREATED)
def create_plan(payload: PlanCreate, db: Session = Depends(get_db), scope: Scope = Depends(scope_for("gym_owner"))):
    plan_id = new_id()
    audit.record(db, scope.gym_id, scope.user, "plan.create", "membership_plan", plan_id, f"{payload.name} Rs {payload.price}")
    return BaseRepository(db, models.MembershipPlan).create({**payload.model_dump(), "id": plan_id, "gym_id": scope.gym_id})


def detail(ms: models.Membership, today) -> dict:
    return {
        **MembershipOut.model_validate(ms).model_dump(),
        "member_name": ms.member.name,
        "plan_name": ms.plan.name,
        "days_left": (ms.expiry_date - today).days,
    }


@membership_router.get("", response_model=list[MembershipDetail])
def list_memberships(
    member_id: str | None = None,
    expiring_within_days: int | None = Query(None, ge=0, le=90),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    scope: Scope = Depends(scope_for(*STAFF_ROLES)),
):
    today = gym_today(scope.gym.timezone)
    stmt = select(models.Membership).where(models.Membership.gym_id == scope.gym_id)
    if member_id:
        stmt = stmt.where(models.Membership.member_id == member_id)
    if expiring_within_days is not None:
        stmt = stmt.where(models.Membership.status == "active", models.Membership.expiry_date.between(today, today + timedelta(days=expiring_within_days)))
    rows = db.scalars(stmt.order_by(models.Membership.expiry_date).limit(limit).offset(offset))
    return [detail(ms, today) for ms in rows]


@membership_router.post("", response_model=MembershipDetail, status_code=status.HTTP_201_CREATED)
def create_membership(payload: MembershipCreate, db: Session = Depends(get_db), scope: Scope = Depends(scope_for(*FRONT_DESK_ROLES))):
    member = get_owned(db, models.Member, payload.member_id, scope.gym_id, "Member")
    plan = get_owned(db, models.MembershipPlan, payload.plan_id, scope.gym_id, "Plan")
    expiry = payload.expiry_date or membership_expiry(payload.start_date, plan.duration_months)
    if expiry < payload.start_date:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="expiry_date is before start_date")
    today = gym_today(scope.gym.timezone)
    ms = models.Membership(
        id=new_id(), gym_id=scope.gym_id, member_id=member.id, plan_id=plan.id,
        start_date=payload.start_date, expiry_date=expiry, status="active",
    )
    db.add(ms)
    invoice = issue_invoice(db, scope.gym_id, member.id, ms.id, plan.price, today)
    audit.record(db, scope.gym_id, scope.user, "membership.create", "membership", ms.id, f"{plan.name} for {member.name}, invoice {invoice.invoice_number}")
    db.commit()
    db.refresh(ms)
    return detail(ms, today)
