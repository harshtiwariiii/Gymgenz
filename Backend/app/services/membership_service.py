"""Selling a membership: the one place that adds a membership and its invoice, whether the
desk sells it, a joining form is approved or a member's UPI payment is confirmed."""

from datetime import date, timedelta
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import models
from app.core.timeutils import gym_today, membership_expiry
from app.models import new_id
from app.services import audit
from app.services.billing import issue_invoice, money
from app.services.locks import lock_row


def live_memberships(db: Session, gym_id: str, member_id: str, exclude_id: str | None = None) -> list[models.Membership]:
    stmt = select(models.Membership).where(
        models.Membership.gym_id == gym_id, models.Membership.member_id == member_id, models.Membership.status == "active"
    )
    if exclude_id:
        stmt = stmt.where(models.Membership.id != exclude_id)
    return list(db.scalars(stmt.order_by(models.Membership.expiry_date)))


def sell(
    db: Session,
    gym: models.Gym,
    member: models.Member,
    plan: models.MembershipPlan,
    actor: models.User,
    *,
    start_date: date | None = None,
    expiry_date: date | None = None,
    discount: Decimal | None = None,
    agreed_price: Decimal | None = None,
) -> tuple[models.Membership, models.Invoice]:
    """Adds the membership and its invoice; the caller commits.

    Without start_date it starts the day after the current one ends (today if there is
    none). The member's row is locked first, so two sales at the same moment line up one
    after the other instead of overlapping. agreed_price is what a member already paid for
    this plan: it is honoured even if the plan's price changed or the plan was switched off.
    """
    member = lock_row(db, models.Member, member.id)
    if member.status == "archived":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Archived members can't get a membership")
    if not plan.is_active and agreed_price is None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"{plan.name} is switched off. Pick another plan, or switch it on in Memberships.")
    today = gym_today(gym.timezone)
    live = live_memberships(db, gym.id, member.id)
    running = [m for m in live if m.expiry_date >= today]
    start = start_date or (running[-1].expiry_date + timedelta(days=1) if running else today)
    expiry = expiry_date or membership_expiry(start, plan.duration_months)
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
    price = money(plan.price if agreed_price is None else agreed_price)
    off = money(discount or 0)
    if off > price:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=f"The discount is more than the plan's price (Rs {price})")
    ms = models.Membership(id=new_id(), gym_id=gym.id, member_id=member.id, plan_id=plan.id, start_date=start, expiry_date=expiry, status="active")
    db.add(ms)
    db.flush()
    note = f" (Rs {off} off)" if off else ""
    invoice = issue_invoice(db, gym, member.id, ms.id, price - off, today, f"{plan.name} membership, {start.day} {start:%b %Y} to {expiry.day} {expiry:%b %Y}{note}")
    audit.record(db, gym.id, actor, "membership.create", "membership", ms.id, f"{plan.name} for {member.name}, invoice {invoice.invoice_number}{note}")
    return ms, invoice


def check_plan_name(db: Session, gym_id: str, name: str, exclude_id: str | None = None) -> None:
    stmt = select(models.MembershipPlan.id).where(models.MembershipPlan.gym_id == gym_id, func.lower(models.MembershipPlan.name) == name.lower())
    if exclude_id:
        stmt = stmt.where(models.MembershipPlan.id != exclude_id)
    if db.scalar(stmt.limit(1)):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"You already have a plan called {name}")
