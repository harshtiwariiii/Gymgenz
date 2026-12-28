from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app import models
from app.api.deps import FRONT_DESK_ROLES, Scope, check_feature, get_owned, scope_for
from app.core.database import get_db
from app.core.saas import has_feature
from app.repositories.base import BaseRepository
from app.schemas import DayMoney, InvoiceDetail, InvoiceOut, InvoiceWriteOff, PaymentCreate, PaymentOut, PaymentSettle, PaymentVoid, Receipt, UpiLink
from app.services.billing import SAC_FITNESS, check_day, record_payment, settle, void_payment, write_off
from app.services.messaging import receipt_text, upi_uri, whatsapp_link
from app.services.money_service import MoneyService
from app.services.qr import qr_svg

router = APIRouter()
invoice_router = APIRouter()


@router.get("", response_model=list[PaymentOut])
@router.get("/history", response_model=list[PaymentOut])
def list_payments(
    member_id: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    has_due: bool | None = None,
    include_void: bool = True,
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
        filters += [models.Payment.due_amount > 0, models.Payment.status == "ok"]
    if not include_void:
        filters.append(models.Payment.status == "ok")
    return list(
        db.scalars(
            select(models.Payment)
            .where(models.Payment.gym_id == scope.gym_id, *filters)
            .options(joinedload(models.Payment.member))  # the names, in the same query
            .order_by(models.Payment.payment_date.desc(), models.Payment.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
    )


@router.post("", response_model=PaymentOut, status_code=status.HTTP_201_CREATED)
def create_payment(payload: PaymentCreate, db: Session = Depends(get_db), scope: Scope = Depends(scope_for(*FRONT_DESK_ROLES))):
    """With invoice_id (or a membership_id that has an invoice) the payment reduces that
    invoice and can't exceed what is due on it. Without one, amount - paid_amount stays
    due on the payment itself."""
    check_day(scope.gym, payload.payment_date)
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
        invoice = invoice or db.scalar(select(models.Invoice).where(models.Invoice.membership_id == ms.id, models.Invoice.gym_id == scope.gym_id))
    return record_payment(db, scope.gym_id, member, invoice, payload.model_dump(), scope.user)


@router.post("/{payment_id}/settle", response_model=PaymentOut, status_code=status.HTTP_201_CREATED)
def settle_due(payment_id: str, payload: PaymentSettle, db: Session = Depends(get_db), scope: Scope = Depends(scope_for(*FRONT_DESK_ROLES))):
    """Collect the due left on an earlier payment that has no invoice."""
    check_day(scope.gym, payload.payment_date)
    original = get_owned(db, models.Payment, payment_id, scope.gym_id, "Payment")
    return settle(db, scope.gym_id, original, payload.model_dump(), scope.user)


@router.post("/{payment_id}/void", response_model=PaymentOut)
def void(payment_id: str, payload: PaymentVoid, db: Session = Depends(get_db), scope: Scope = Depends(scope_for("gym_owner"))):
    """Owner only. A payment entered by mistake, or money given back (refunded=true).
    It stays in the history and what it paid is due again. A mistake stops counting; a
    refund comes off today's money, not off the day it was paid."""
    payment = get_owned(db, models.Payment, payment_id, scope.gym_id, "Payment")
    return void_payment(db, scope.gym_id, payment, payload.reason, payload.refunded, scope.user)


@router.get("/day", response_model=DayMoney)
def day_money(day: date | None = None, db: Session = Depends(get_db), scope: Scope = Depends(scope_for(*FRONT_DESK_ROLES))):
    """What came in on one day and how, to count the cash box against. Today if no day is given."""
    return MoneyService(db).day(scope.gym, day)


@router.get("/{payment_id}/receipt", response_model=Receipt)
def receipt(payment_id: str, db: Session = Depends(get_db), scope: Scope = Depends(scope_for(*FRONT_DESK_ROLES))):
    """A short receipt in the gym's language, with a WhatsApp link that has it typed in."""
    payment = get_owned(db, models.Payment, payment_id, scope.gym_id, "Payment")
    if payment.status != "ok":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="This payment was voided, so it has no receipt")
    message = receipt_text(payment, scope.gym)
    allowed = payment.member.whatsapp_consent and has_feature(scope.gym, "whatsapp_reminders")
    return Receipt(message=message, whatsapp_link=whatsapp_link(payment.member.mobile_number, message) if allowed else None)


@router.get("/upi-link", response_model=UpiLink)
def upi_link(member_id: str, amount: Decimal = Query(..., gt=0, le=Decimal("1000000")), db: Session = Depends(get_db), scope: Scope = Depends(scope_for(*FRONT_DESK_ROLES))):
    check_feature(scope.gym, "upi_links")
    member = get_owned(db, models.Member, member_id, scope.gym_id, "Member")
    if not scope.gym.upi_id:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Set the gym's UPI id in Settings first")
    uri = upi_uri(scope.gym.upi_id, scope.gym.name, amount, f"GymFlow {member.name}")
    return UpiLink(upi_uri=uri, qr_svg=qr_svg(uri, scale=6).decode(), amount=amount, payee=scope.gym.name)


def invoice_out(inv: models.Invoice) -> InvoiceOut:
    return InvoiceOut(
        id=inv.id, member_id=inv.member_id, membership_id=inv.membership_id, invoice_number=inv.invoice_number, issued_on=inv.issued_on,
        amount=inv.amount, due_amount=inv.due_amount, status=inv.status, member_name=inv.member.name,
        gst_rate=inv.gst_rate, taxable_amount=inv.taxable_amount, tax_amount=inv.tax_amount, description=inv.description,
    )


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
        filters += [models.Invoice.due_amount > 0, models.Invoice.status.in_(("pending", "partial"))]
    rows = BaseRepository(db, models.Invoice).list(
        scope.gym_id, limit, offset, order_by=models.Invoice.created_at.desc(), filters=filters, options=(joinedload(models.Invoice.member),)
    )
    return [invoice_out(inv) for inv in rows]


def invoice_detail(db: Session, gym: models.Gym, inv: models.Invoice) -> dict:
    payments = db.scalars(
        select(models.Payment).where(models.Payment.invoice_id == inv.id).order_by(models.Payment.payment_date, models.Payment.created_at)
    )
    ms = inv.membership
    half = (Decimal(inv.tax_amount) / 2).quantize(Decimal("0.01")) if inv.tax_amount is not None else None
    return {
        **invoice_out(inv).model_dump(),
        "gym": {"name": gym.name, "address": gym.address, "city": gym.city, "mobile": gym.mobile, "email": gym.email, "gstin": inv.gstin},
        "member": {"name": inv.member.name, "mobile_number": inv.member.mobile_number, "address": inv.member.address},
        "line": inv.description or (f"{ms.plan.name} membership, {ms.start_date} to {ms.expiry_date}" if ms else "Gym services"),
        "sac": SAC_FITNESS,
        # Gym and member are in the same state, so GST splits into central and state halves.
        "cgst": half,
        "sgst": (Decimal(inv.tax_amount) - half) if half is not None else None,
        "payments": [PaymentOut.model_validate(p).model_dump() for p in payments],
    }


@invoice_router.get("/{invoice_id}", response_model=InvoiceDetail)
def get_invoice(invoice_id: str, db: Session = Depends(get_db), scope: Scope = Depends(scope_for(*FRONT_DESK_ROLES))):
    """Everything a printable (GST) invoice needs."""
    inv = get_owned(db, models.Invoice, invoice_id, scope.gym_id, "Invoice")
    return invoice_detail(db, scope.gym, inv)


@invoice_router.post("/{invoice_id}/write-off", response_model=InvoiceOut)
def write_off_invoice(invoice_id: str, payload: InvoiceWriteOff, db: Session = Depends(get_db), scope: Scope = Depends(scope_for("gym_owner"))):
    """Owner only: nobody will pay the rest of this bill, so it leaves the dues."""
    inv = get_owned(db, models.Invoice, invoice_id, scope.gym_id, "Invoice")
    return invoice_out(write_off(db, scope.gym_id, inv, payload.reason, scope.user))
