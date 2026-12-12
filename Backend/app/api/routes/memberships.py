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
from app.schemas import MembershipCancel, MembershipCreate, MembershipDetail, MembershipFreeze, MembershipOut, PlanCreate, PlanOut
from app.services import audit
from app.services.billing import close_invoice, issue_invoice

router = APIRouter()
membership_router = APIRouter()

MAX_FREEZE_DAYS = 90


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


def _live(db: Session, gym_id: str, member_id: str, exclude_id: str | None = None) -> list[models.Membership]:
    stmt = select(models.Membership).where(
        models.Membership.gym_id == gym_id, models.Membership.member_id == member_id, models.Membership.status == "active"
    )
    if exclude_id:
        stmt = stmt.where(models.Membership.id != exclude_id)
    return list(db.scalars(stmt.order_by(models.Membership.expiry_date)))


@membership_router.get("", response_model=list[MembershipDetail])
def list_memberships(
    member_id: str | None = None,
    expiring_within_days: int | None = Query(None, ge=0, le=90),
    include_cancelled: bool = False,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    scope: Scope = Depends(scope_for(*STAFF_ROLES)),
):
    today = gym_today(scope.gym.timezone)
    stmt = select(models.Membership).where(models.Membership.gym_id == scope.gym_id)
    if member_id:
        stmt = stmt.where(models.Membership.member_id == member_id)
    if not include_cancelled:
        stmt = stmt.where(models.Membership.status != "cancelled")
    if expiring_within_days is not None:
        stmt = stmt.where(models.Membership.status == "active", models.Membership.expiry_date.between(today, today + timedelta(days=expiring_within_days)))
    rows = db.scalars(stmt.order_by(models.Membership.expiry_date).limit(limit).offset(offset))
    return [detail(ms, today) for ms in rows]


@membership_router.post("", response_model=MembershipDetail, status_code=status.HTTP_201_CREATED)
def create_membership(payload: MembershipCreate, db: Session = Depends(get_db), scope: Scope = Depends(scope_for(*FRONT_DESK_ROLES))):
    """New membership or renewal. Leave start_date empty to start the day after the
    current membership ends (or today if there is none). Two memberships of the same
    member can't overlap; issues the invoice for the plan price."""
    member = get_owned(db, models.Member, payload.member_id, scope.gym_id, "Member")
    if member.status == "archived":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Archived members can't get a membership")
    plan = get_owned(db, models.MembershipPlan, payload.plan_id, scope.gym_id, "Plan")
    today = gym_today(scope.gym.timezone)
    live = _live(db, scope.gym_id, member.id)
    running = [m for m in live if m.expiry_date >= today]
    start = payload.start_date or (running[-1].expiry_date + timedelta(days=1) if running else today)
    expiry = payload.expiry_date or membership_expiry(start, plan.duration_months)
    if expiry < start:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="expiry_date is before start_date")
    clash = next((m for m in live if m.start_date <= expiry and start <= m.expiry_date), None)
    if clash:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"{member.name} already has {clash.plan.name} from {clash.start_date} to {clash.expiry_date}. "
                f"Leave the start date empty to renew from {clash.expiry_date + timedelta(days=1)}."
            ),
        )
    ms = models.Membership(id=new_id(), gym_id=scope.gym_id, member_id=member.id, plan_id=plan.id, start_date=start, expiry_date=expiry, status="active")
    db.add(ms)
    invoice = issue_invoice(db, scope.gym, member.id, ms.id, plan.price, today, f"{plan.name} membership, {start} to {expiry}")
    audit.record(db, scope.gym_id, scope.user, "membership.create", "membership", ms.id, f"{plan.name} for {member.name}, invoice {invoice.invoice_number}")
    db.commit()
    db.refresh(ms)
    return detail(ms, today)


def _owned_active(db: Session, scope: Scope, membership_id: str) -> models.Membership:
    ms = get_owned(db, models.Membership, membership_id, scope.gym_id, "Membership")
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
    if start < today or start > ms.expiry_date:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=f"The freeze must start between today and {ms.expiry_date}")
    if any(m.start_date > ms.expiry_date for m in _live(db, scope.gym_id, ms.member_id, exclude_id=ms.id)):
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
