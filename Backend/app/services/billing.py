"""Member billing: invoices and dues.

* Every new membership gets an invoice for the plan price.
* A payment linked to an invoice reduces the invoice's due_amount.
* A payment's own due_amount (amount - paid_amount) is what the member still owes
  for that payment. settle() collects it later: it records a new payment and
  reduces the earlier payment's due, so dashboard dues go down.
"""

import uuid
from datetime import date
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models
from app.models import new_id
from app.services import audit

CENT = Decimal("0.01")


def issue_invoice(db: Session, gym_id: str, member_id: str, membership_id: str | None, amount: Decimal, issued_on: date) -> models.Invoice:
    invoice = models.Invoice(
        id=new_id(), gym_id=gym_id, member_id=member_id, membership_id=membership_id,
        invoice_number=f"INV-{issued_on:%Y%m%d}-{uuid.uuid4().hex[:6].upper()}",
        issued_on=issued_on, amount=Decimal(amount), due_amount=Decimal(amount), status="pending",
    )
    db.add(invoice)
    return invoice


def apply_to_invoice(invoice: models.Invoice | None, paid: Decimal) -> None:
    if invoice is None or paid <= 0:
        return
    invoice.due_amount = max(Decimal(0), Decimal(invoice.due_amount) - paid).quantize(CENT)
    invoice.status = "paid" if invoice.due_amount == 0 else "partial"


def check_reference(db: Session, gym_id: str, reference: str | None) -> None:
    if reference and db.scalar(select(models.Payment.id).where(models.Payment.gym_id == gym_id, models.Payment.reference == reference)):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="A payment with this reference is already recorded")


def settle(db: Session, gym_id: str, original: models.Payment, data: dict, actor: models.User) -> models.Payment:
    paid = Decimal(data["paid_amount"]).quantize(CENT)
    owed = Decimal(original.due_amount)
    if owed <= 0:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Nothing is due on this payment")
    if paid > owed:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=f"Only Rs {owed} is due on this payment")
    check_reference(db, gym_id, data.get("reference"))
    payment = models.Payment(
        id=new_id(), gym_id=gym_id, member_id=original.member_id, membership_id=original.membership_id, invoice_id=original.invoice_id,
        amount=paid, paid_amount=paid, due_amount=Decimal("0.00"), payment_date=data["payment_date"], payment_method=data["payment_method"],
        reference=data.get("reference"), note=data.get("note"), settles_payment_id=original.id,
    )
    db.add(payment)
    original.due_amount = (owed - paid).quantize(CENT)
    apply_to_invoice(original.invoice, paid)
    audit.record(db, gym_id, actor, "payment.settle", "payment", payment.id, f"Rs {paid} against {original.id}")
    db.commit()
    db.refresh(payment)
    return payment
