from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app import models
from app.api.deps import FRONT_DESK_ROLES, STAFF_ROLES, Scope, get_owned, scope_for
from app.core.database import get_db
from app.core.timeutils import gym_today
from app.models import new_id
from app.repositories.base import BaseRepository
from app.repositories.domain import not_renewed
from app.schemas import MembershipCancel, MembershipCreate, MembershipDetail, MembershipFreeze, MembershipOut, PlanCreate, PlanOut, PlanUpdate
from app.services import audit
from app.services.billing import close_invoice
from app.services.locks import lock_gym, lock_row
from app.services.membership_service import check_plan_name, live_memberships, sell

router = APIRouter()
membership_router = APIRouter()

MAX_FREEZE_DAYS = 90


@router.get("", response_model=list[PlanOut])
def list_plans(db: Session = Depends(get_db), scope: Scope = Depends(scope_for(*STAFF_ROLES))):
    return BaseRepository(db, models.MembershipPlan).list(scope.gym_id, order_by=models.MembershipPlan.duration_months)


@router.post("", response_model=PlanOut, status_code=status.HTTP_201_CREATED)
def create_plan(payload: PlanCreate, db: Session = Depends(get_db), scope: Scope = Depends(scope_for("gym_owner"))):
    lock_gym(db, scope.gym_id)  # two tabs adding the same name at once
    check_plan_name(db, scope.gym_id, payload.name)
    plan_id = new_id()
    audit.record(db, scope.gym_id, scope.user, "plan.create", "membership_plan", plan_id, f"{payload.name} Rs {payload.price}")
    return BaseRepository(db, models.MembershipPlan).create({**payload.model_dump(), "id": plan_id, "gym_id": scope.gym_id})


@router.patch("/{plan_id}", response_model=PlanOut)
def update_plan(plan_id: str, payload: PlanUpdate, db: Session = Depends(get_db), scope: Scope = Depends(scope_for("gym_owner"))):
    """New price, name, or switched off. Memberships already sold and their invoices stay as
    they were. The length can't change: add a new plan for that."""
    plan = get_owned(db, models.MembershipPlan, plan_id, scope.gym_id, "Plan")
    data = payload.model_dump(exclude_unset=True)
    if "name" in data:
        lock_gym(db, scope.gym_id)
        check_plan_name(db, scope.gym_id, data["name"], exclude_id=plan.id)
    changes = ", ".join(f"{k} {getattr(plan, k)} to {v}" for k, v in data.items() if getattr(plan, k) != v)
    audit.record(db, scope.gym_id, scope.user, "plan.update", "membership_plan", plan.id, f"{plan.name}: {changes or 'no change'}")
    return BaseRepository(db, models.MembershipPlan).update(plan, data)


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
    include_cancelled: bool = False,
    cancelled: bool = Query(False, description="true: only cancelled plans, newest first"),
    ended: bool | None = Query(None, description="true: only plans that ran out, newest first; false: only plans still running"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    scope: Scope = Depends(scope_for(*STAFF_ROLES)),
):
    today = gym_today(scope.gym.timezone)
    stmt = select(models.Membership).where(models.Membership.gym_id == scope.gym_id)
    if member_id:
        stmt = stmt.where(models.Membership.member_id == member_id)
    if cancelled:
        stmt = stmt.where(models.Membership.status == "cancelled")
    elif not include_cancelled:
        stmt = stmt.where(models.Membership.status != "cancelled")
    if expiring_within_days is not None:
        stmt = stmt.where(models.Membership.status == "active", models.Membership.expiry_date.between(today, today + timedelta(days=expiring_within_days)), not_renewed())
    order = [models.Membership.expiry_date, models.Membership.id]
    if cancelled:
        order = [models.Membership.cancelled_on.desc(), models.Membership.id]
    elif ended is True:
        stmt = stmt.where(models.Membership.expiry_date < today)
        order = [models.Membership.expiry_date.desc(), models.Membership.id]
    elif ended is False:
        stmt = stmt.where(models.Membership.expiry_date >= today)
    # The names come in the same query, not one more query for each row.
    stmt = stmt.options(joinedload(models.Membership.member), joinedload(models.Membership.plan))
    rows = db.scalars(stmt.order_by(*order).limit(limit).offset(offset))
    return [detail(ms, today) for ms in rows]


@membership_router.post("", response_model=MembershipDetail, status_code=status.HTTP_201_CREATED)
def create_membership(payload: MembershipCreate, db: Session = Depends(get_db), scope: Scope = Depends(scope_for(*FRONT_DESK_ROLES))):
    """New membership or renewal. Leave start_date empty to start the day after the
    current membership ends (or today if there is none). Two memberships of the same
    member can't overlap; issues the invoice for the plan price, less the owner's discount."""
    member = get_owned(db, models.Member, payload.member_id, scope.gym_id, "Member")
    plan = get_owned(db, models.MembershipPlan, payload.plan_id, scope.gym_id, "Plan")
    if payload.discount and scope.role == "receptionist":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the owner can give a discount")
    if payload.expiry_date and scope.role == "receptionist":  # more days for the same price is a discount too
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the owner can choose the end date")
    ms, _ = sell(db, scope.gym, member, plan, scope.user, start_date=payload.start_date, expiry_date=payload.expiry_date, discount=payload.discount)
    db.commit()
    db.refresh(ms)
    return detail(ms, gym_today(scope.gym.timezone))


def _owned_active(db: Session, scope: Scope, membership_id: str) -> models.Membership:
    ms = get_owned(db, models.Membership, membership_id, scope.gym_id, "Membership")
    # The member first, as a sale does: two desks changing one plan at once line up here.
    lock_row(db, models.Member, ms.member_id)
    ms = lock_row(db, models.Membership, ms.id)
    if ms.status != "active":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"This membership is {ms.status}")
    return ms


@membership_router.post("/{membership_id}/cancel", response_model=MembershipDetail)
def cancel_membership(membership_id: str, payload: MembershipCancel, db: Session = Depends(get_db), scope: Scope = Depends(scope_for("gym_owner"))):
    """Owner only. Nothing more is owed on its invoice. Money already paid stays recorded;
    void a payment separately if it was refunded."""
    ms = _owned_active(db, scope, membership_id)
    today = gym_today(scope.gym.timezone)
    ms.status = "cancelled"
    ms.cancelled_on = today
    ms.cancel_reason = payload.reason
    close_invoice(db.scalar(select(models.Invoice).where(models.Invoice.membership_id == ms.id)))
    audit.record(db, scope.gym_id, scope.user, "membership.cancel", "membership", ms.id, f"{ms.member.name}: {payload.reason}")
    db.commit()
    db.refresh(ms)
    return detail(ms, today)


@membership_router.post("/{membership_id}/freeze", response_model=MembershipDetail)
def freeze_membership(membership_id: str, payload: MembershipFreeze, db: Session = Depends(get_db), scope: Scope = Depends(scope_for(*FRONT_DESK_ROLES))):
    """Pause for travel, illness or exams: the end date moves out by the frozen days."""
    ms = _owned_active(db, scope, membership_id)
    today = gym_today(scope.gym.timezone)
    if ms.frozen_until and ms.frozen_until >= today:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Already frozen until {ms.frozen_until}")
    start = payload.start_date or today
    if start < ms.start_date:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=f"This plan starts on {ms.start_date}. It can't be frozen before that.")
    if start < today or start > ms.expiry_date:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=f"The freeze must start between today and {ms.expiry_date}")
    if any(m.start_date > ms.expiry_date for m in live_memberships(db, scope.gym_id, ms.member_id, exclude_id=ms.id)):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="A renewal already starts after this membership. Freeze that one instead, or cancel it first.")
    ms.frozen_from = start
    ms.frozen_until = start + timedelta(days=payload.days - 1)
    ms.expiry_date = ms.expiry_date + timedelta(days=payload.days)
    audit.record(db, scope.gym_id, scope.user, "membership.freeze", "membership", ms.id, f"{ms.member.name}: {payload.days} days from {start}, ends {ms.expiry_date}")
    db.commit()
    db.refresh(ms)
    return detail(ms, today)


@membership_router.post("/{membership_id}/unfreeze", response_model=MembershipDetail)
def unfreeze_membership(membership_id: str, db: Session = Depends(get_db), scope: Scope = Depends(scope_for(*FRONT_DESK_ROLES))):
    """End a freeze early: the days not used come off the end date again."""
    ms = _owned_active(db, scope, membership_id)
    today = gym_today(scope.gym.timezone)
    if not ms.frozen_until or ms.frozen_until < today:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="This membership is not frozen")
    resume = max(today, ms.frozen_from)
    unused = (ms.frozen_until - resume).days + 1
    ms.expiry_date = ms.expiry_date - timedelta(days=unused)
    if resume == ms.frozen_from:  # freeze hadn't started: drop it
        ms.frozen_from = ms.frozen_until = None
    else:
        ms.frozen_until = today - timedelta(days=1)
    audit.record(db, scope.gym_id, scope.user, "membership.unfreeze", "membership", ms.id, f"{ms.member.name}: {unused} unused days returned, ends {ms.expiry_date}")
    db.commit()
    db.refresh(ms)
    return detail(ms, today)
