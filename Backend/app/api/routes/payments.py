from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models
from app.api.deps import FRONT_DESK_ROLES, Scope, check_feature, get_owned, scope_for
from app.core.database import get_db
from app.models import new_id
from app.repositories.base import BaseRepository
from app.schemas import InvoiceOut, PaymentCreate, PaymentOut, PaymentSettle, UpiLink
from app.services import audit
from app.services.billing import apply_to_invoice, check_reference, settle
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
    member = get_owned(db, models.Member, payload.member_id, scope.gym_id, "Member")
    invoice = None
    if payload.invoice_id:
        invoice = get_owned(db, models.Invoice, payload.invoice_id, scope.gym_id, "Invoice")
        if invoice.member_id != member.id:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Invoice belongs to another member")
    if payload.membership_id:
        ms = get_owned(db, models.Membership, payload.membership_id, scope.gym_id, "Membership")
        if ms.member_id != member.id:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Membership belongs to another member")
        # A payment for a membership counts against that membership's invoice.
        invoice = invoice or db.scalar(select(models.Invoice).where(models.Invoice.membership_id == ms.id, models.Invoice.gym_id == scope.gym_id))
    check_reference(db, scope.gym_id, payload.reference)
    data = payload.model_dump()
    data["invoice_id"] = invoice.id if invoice else None
    data["due_amount"] = (payload.amount - payload.paid_amount).quantize(Decimal("0.01"))
    payment = models.Payment(**data, id=new_id(), gym_id=scope.gym_id)
    db.add(payment)
    apply_to_invoice(invoice, payload.paid_amount)
    audit.record(db, scope.gym_id, scope.user, "payment.create", "payment", payment.id, f"Rs {payload.paid_amount} of {payload.amount} from {member.name}")
    db.commit()
    db.refresh(payment)
    return payment


@router.post("/{payment_id}/settle", response_model=PaymentOut, status_code=status.HTTP_201_CREATED)
def settle_due(payment_id: str, payload: PaymentSettle, db: Session = Depends(get_db), scope: Scope = Depends(scope_for(*FRONT_DESK_ROLES))):
    """Collect the due left on an earlier payment. The earlier payment's due goes down by this amount."""
    original = get_owned(db, models.Payment, payment_id, scope.gym_id, "Payment")
    return settle(db, scope.gym_id, original, payload.model_dump(), scope.user)


@router.get("/upi-link", response_model=UpiLink)
def upi_link(member_id: str, amount: Decimal = Query(..., gt=0, le=Decimal("1000000")), db: Session = Depends(get_db), scope: Scope = Depends(scope_for(*FRONT_DESK_ROLES))):
    check_feature(scope.gym, "upi_links")
    member = get_owned(db, models.Member, member_id, scope.gym_id, "Member")
    if not scope.gym.upi_id:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Set the gym's UPI id in Settings first")
    return UpiLink(upi_uri=upi_uri(scope.gym.upi_id, scope.gym.name, amount, f"GymFlow {member.name}"), amount=amount, payee=scope.gym.name)


@invoice_router.get("", response_model=list[InvoiceOut])
def list_invoices(
    member_id: str | None = None,
    unpaid: bool = False,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    scope: Scope = Depends(scope_for(*FRONT_DESK_ROLES)),
):
    filters = []
    if member_id:
        filters.append(models.Invoice.member_id == member_id)
    if unpaid:
        filters.append(models.Invoice.due_amount > 0)
    rows = BaseRepository(db, models.Invoice).list(scope.gym_id, limit, offset, order_by=models.Invoice.created_at.desc(), filters=filters)
    return [
        InvoiceOut(
            id=inv.id, member_id=inv.member_id, membership_id=inv.membership_id, invoice_number=inv.invoice_number, issued_on=inv.issued_on,
            amount=inv.amount, due_amount=inv.due_amount, status=inv.status, member_name=inv.member.name,
        )
        for inv in rows
    ]
