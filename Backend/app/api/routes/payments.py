from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models
from app.api.deps import FRONT_DESK_ROLES, Scope, get_owned, scope_for
from app.core.database import get_db
from app.repositories.base import BaseRepository
from app.schemas import PaymentCreate, PaymentOut, UpiLink
from app.services.messaging import upi_uri

router = APIRouter()
invoice_router = APIRouter()


@router.get("", response_model=list[PaymentOut])
@router.get("/history", response_model=list[PaymentOut])
def list_payments(
    member_id: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    has_due: bool | None = None,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    scope: Scope = Depends(scope_for(*FRONT_DESK_ROLES)),
):
    """Filters run in SQL and the result is paginated (B6)."""
    filters = []
    if member_id:
        filters.append(models.Payment.member_id == member_id)
    if date_from:
        filters.append(models.Payment.payment_date >= date_from)
    if date_to:
        filters.append(models.Payment.payment_date <= date_to)
    if has_due is True:
        filters.append(models.Payment.due_amount > 0)
    return BaseRepository(db, models.Payment).list(
        scope.gym_id, limit, offset, order_by=[models.Payment.payment_date.desc(), models.Payment.created_at.desc()], filters=filters
    )


@router.post("", response_model=PaymentOut, status_code=status.HTTP_201_CREATED)
def create_payment(payload: PaymentCreate, db: Session = Depends(get_db), scope: Scope = Depends(scope_for(*FRONT_DESK_ROLES))):
    get_owned(db, models.Member, payload.member_id, scope.gym_id, "Member")
    if payload.membership_id:
        ms = get_owned(db, models.Membership, payload.membership_id, scope.gym_id, "Membership")
        if ms.member_id != payload.member_id:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Membership belongs to another member")
    if payload.reference and db.scalar(select(models.Payment.id).where(models.Payment.reference == payload.reference)):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="A payment with this reference is already recorded")
    data = payload.model_dump()
    data["due_amount"] = (payload.amount - payload.paid_amount).quantize(Decimal("0.01"))
    return BaseRepository(db, models.Payment).create({**data, "gym_id": scope.gym_id})


@router.get("/upi-link", response_model=UpiLink)
def upi_link(member_id: str, amount: Decimal = Query(..., gt=0, le=Decimal("1000000")), db: Session = Depends(get_db), scope: Scope = Depends(scope_for(*FRONT_DESK_ROLES))):
    member = get_owned(db, models.Member, member_id, scope.gym_id, "Member")
    if not scope.gym.upi_id:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Set the gym's UPI id in Settings first")
    return UpiLink(upi_uri=upi_uri(scope.gym.upi_id, scope.gym.name, amount, f"GymFlow {member.name}"), amount=amount, payee=scope.gym.name)


@invoice_router.get("")
def list_invoices(limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0), db: Session = Depends(get_db), scope: Scope = Depends(scope_for(*FRONT_DESK_ROLES))):
    return BaseRepository(db, models.Invoice).list(scope.gym_id, limit, offset)
