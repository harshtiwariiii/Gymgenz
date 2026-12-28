"""Member billing: invoices, payments, dues, voids.

One source of truth for what a member owes:
* A membership's price is owed on its invoice. Payments for that membership are
  linked to the invoice and reduce invoice.due_amount; such payments carry no due
  of their own (due_amount 0).
* A payment not linked to an invoice (a personal-training session, a locker) can
  leave a due of its own: amount - paid_amount. settle() collects it later.
* Dues outstanding = open invoice dues + dues on unlinked payments.

Nothing is deleted. A wrong or refunded payment is voided: it stays in the
history, and what it paid is owed again. An entry made by mistake never counts as
income. A refund comes off the day the money was given back, so days already counted
don't change. The owner writes off an invoice nobody will pay.

GST (when the gym has a GSTIN): invoices store the taxable value and tax. Gyms in
India usually quote prices including GST, so by default the price is split; a
gym can instead add GST on top. Fitness services are SAC 999723.
"""

from datetime import UTC, date, datetime
from decimal import ROUND_HALF_UP, Decimal

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import models
from app.core.timeutils import gym_today
from app.models import new_id
from app.services import audit
from app.services.locks import lock_row

CENT = Decimal("0.01")
SAC_FITNESS = "999723"
CLOSED = ("void", "cancelled", "written_off")  # an invoice nobody pays any more


def money(value) -> Decimal:
    return Decimal(value).quantize(CENT, rounding=ROUND_HALF_UP)


def financial_year(day: date) -> str:
    """Indian financial year label, April to March: 2026-12-12 -> '26-27'."""
    start = day.year if day.month >= 4 else day.year - 1
    return f"{start % 100:02d}-{(start + 1) % 100:02d}"


def next_invoice_number(db: Session, gym: models.Gym, issued_on: date) -> str:
    """Consecutive per gym and financial year, e.g. INV/26-27/00042 (15 characters)."""
    locked = lock_row(db, models.Gym, gym.id) or gym
    fy = financial_year(issued_on)
    if locked.invoice_fy != fy:
        locked.invoice_fy = fy
        locked.invoice_seq = 0
    locked.invoice_seq += 1
    db.flush()  # the next invoice in this transaction must see the new number
    return f"INV/{fy}/{locked.invoice_seq:05d}"


def gst_split(gym: models.Gym, price: Decimal) -> dict:
    """Invoice amount and GST parts for a price, following the gym's GST settings."""
    price = money(price)
    if not gym.gstin:
        return {"amount": price, "gst_rate": None, "taxable_amount": None, "tax_amount": None, "gstin": None}
    rate = Decimal(gym.gst_rate)
    if gym.prices_include_gst:
        taxable = money(price * 100 / (100 + rate))
        tax = price - taxable
        amount = price
    else:
        taxable = price
        tax = money(price * rate / 100)
        amount = taxable + tax
    return {"amount": amount, "gst_rate": rate, "taxable_amount": taxable, "tax_amount": tax, "gstin": gym.gstin}


def issue_invoice(db: Session, gym: models.Gym, member_id: str, membership_id: str | None, price: Decimal, issued_on: date, description: str | None = None,
                  old_balance: bool = False) -> models.Invoice:
    """old_balance: money owed from before GymFlow. Its GST was on the old bill, so none is added here."""
    parts = gst_split(gym, price) if not old_balance else {"amount": money(price), "gst_rate": None, "taxable_amount": None, "tax_amount": None, "gstin": None}
    invoice = models.Invoice(
        id=new_id(), gym_id=gym.id, member_id=member_id, membership_id=membership_id,
        invoice_number=next_invoice_number(db, gym, issued_on), issued_on=issued_on,
        due_amount=parts["amount"], status="pending" if parts["amount"] > 0 else "paid", description=description, **parts,
    )
    db.add(invoice)
    return invoice


def refresh_invoice_status(invoice: models.Invoice) -> None:
    if invoice.status in CLOSED:
        return
    due, amount = Decimal(invoice.due_amount), Decimal(invoice.amount)
    invoice.status = "paid" if due <= 0 else "pending" if due >= amount else "partial"


def apply_to_invoice(invoice: models.Invoice | None, paid: Decimal) -> None:
    if invoice is None or paid <= 0:
        return
    invoice.due_amount = max(Decimal(0), Decimal(invoice.due_amount) - paid).quantize(CENT)
    refresh_invoice_status(invoice)


def check_day(gym: models.Gym, day: date) -> None:
    if day > gym_today(gym.timezone):
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Date can't be in the future")


def reference_used(db: Session, gym_id: str, reference: str) -> bool:
    """An entry cancelled as a mistake frees its reference: money saved on the wrong person can
    be saved again. After a refund that money is gone, so its reference pays for nothing more."""
    pay = models.Payment
    return db.scalar(select(pay.id).where(
        pay.gym_id == gym_id, pay.reference == reference, or_(pay.status == "ok", pay.refunded.is_(True))).limit(1)) is not None


def check_reference(db: Session, gym_id: str, reference: str | None) -> None:
    if reference and reference_used(db, gym_id, reference):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="A payment with this reference is already recorded")


def commit_payment(db: Session, payment: models.Payment) -> models.Payment:
    """Two desks entering the same UPI reference at once: the unique index stops the
    second one; answer 409 like the pre-check does."""
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="A payment with this reference is already recorded") from exc
    db.refresh(payment)
    return payment


def record_payment(db: Session, gym_id: str, member: models.Member, invoice: models.Invoice | None, data: dict, actor: models.User,
                   claim: models.PaymentClaim | None = None) -> models.Payment:
    """Adds the payment and commits everything pending with it. claim: the member's UPI payment it confirms."""
    paid = money(data["paid_amount"])
    check_reference(db, gym_id, data.get("reference"))
    if invoice is not None:
        invoice = lock_row(db, models.Invoice, invoice.id) or invoice
        if invoice.status in CLOSED:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Invoice {invoice.invoice_number} is {invoice.status.replace('_', ' ')}")
        owed = Decimal(invoice.due_amount)
        if owed <= 0:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Invoice {invoice.invoice_number} is already paid")
        if paid <= 0:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Enter the amount paid")
        if paid > owed:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=f"Only Rs {owed} is due on invoice {invoice.invoice_number}")
        amount, due = paid, Decimal("0.00")  # the rest stays due on the invoice
    else:
        amount = money(data["amount"])
        due = (amount - paid).quantize(CENT)
    payment = models.Payment(
        id=new_id(), gym_id=gym_id, member_id=member.id, membership_id=data.get("membership_id") or (invoice.membership_id if invoice else None),
        invoice_id=invoice.id if invoice else None, amount=amount, paid_amount=paid, due_amount=due,
        payment_date=data["payment_date"], payment_method=data["payment_method"], reference=data.get("reference"), note=data.get("note"),
    )
    db.add(payment)
    if claim is not None:
        db.flush()
        claim.payment_id = payment.id
    apply_to_invoice(invoice, paid)
    where = f", invoice {invoice.invoice_number}" if invoice else ""
    audit.record(db, gym_id, actor, "payment.create", "payment", payment.id, f"Rs {paid} of {amount} from {member.name}{where}")
    return commit_payment(db, payment)


def settle(db: Session, gym_id: str, original: models.Payment, data: dict, actor: models.User) -> models.Payment:
    original = lock_row(db, models.Payment, original.id) or original  # a second desk waits here
    if original.status != "ok":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="This payment was voided")
    if original.invoice_id:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="This payment's due is on its invoice. Record a payment against the invoice instead.")
    paid = money(data["paid_amount"])
    owed = Decimal(original.due_amount)
    if owed <= 0:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Nothing is due on this payment")
    if paid > owed:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=f"Only Rs {owed} is due on this payment")
    check_reference(db, gym_id, data.get("reference"))
    payment = models.Payment(
        id=new_id(), gym_id=gym_id, member_id=original.member_id, membership_id=original.membership_id, invoice_id=None,
        amount=paid, paid_amount=paid, due_amount=Decimal("0.00"), payment_date=data["payment_date"], payment_method=data["payment_method"],
        reference=data.get("reference"), note=data.get("note"), settles_payment_id=original.id,
    )
    db.add(payment)
    original.due_amount = (owed - paid).quantize(CENT)
    audit.record(db, gym_id, actor, "payment.settle", "payment", payment.id, f"Rs {paid} against {original.id}")
    return commit_payment(db, payment)


def void_payment(db: Session, gym_id: str, payment: models.Payment, reason: str, refunded: bool, actor: models.User) -> models.Payment:
    payment = lock_row(db, models.Payment, payment.id) or payment
    if payment.status == "void":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="This payment is already voided")
    live_settlements = db.scalar(
        select(func.count()).select_from(models.Payment).where(models.Payment.settles_payment_id == payment.id, models.Payment.status == "ok")
    )
    if live_settlements:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Dues were collected against this payment. Void those collections first.")
    paid = Decimal(payment.paid_amount)
    if payment.invoice_id:
        invoice = lock_row(db, models.Invoice, payment.invoice_id)
        if invoice and invoice.status not in CLOSED:
            invoice.due_amount = min(Decimal(invoice.amount), Decimal(invoice.due_amount) + paid).quantize(CENT)
            refresh_invoice_status(invoice)
    if payment.settles_payment_id:
        original = lock_row(db, models.Payment, payment.settles_payment_id)
        if original and original.status == "ok":
            original.due_amount = (Decimal(original.due_amount) + paid).quantize(CENT)
    payment.status = "void"
    payment.due_amount = Decimal("0.00")
    payment.voided_at = datetime.now(UTC)
    payment.voided_by = actor.id
    payment.void_reason = reason
    payment.refunded = refunded
    if not refunded:
        # Cancelled as a mistake: the member may send the same bank reference again. After a
        # refund they may not, that money went back.
        claim = db.scalar(select(models.PaymentClaim).where(models.PaymentClaim.payment_id == payment.id, models.PaymentClaim.status == "confirmed"))
        if claim:
            claim.status, claim.reject_reason = "rejected", "The desk cancelled this entry. If you did pay, send it again."
    audit.record(db, gym_id, actor, "payment.refund" if refunded else "payment.void", "payment", payment.id, f"Rs {paid}: {reason}")
    db.commit()
    db.refresh(payment)
    return payment


def close_invoice(db: Session, membership_id: str) -> None:
    """A cancelled membership owes nothing more. What was already paid stays recorded."""
    invoice_id = db.scalar(select(models.Invoice.id).where(models.Invoice.membership_id == membership_id))
    invoice = lock_row(db, models.Invoice, invoice_id) if invoice_id else None  # a payment or write-off may be under way
    if invoice is None or invoice.status in CLOSED:
        return
    invoice.status = "void" if Decimal(invoice.due_amount) >= Decimal(invoice.amount) else "cancelled"
    invoice.due_amount = Decimal("0.00")


def write_off(db: Session, gym_id: str, invoice: models.Invoice, reason: str, actor: models.User) -> models.Invoice:
    """The owner gives up on what is still due. What was paid stays paid."""
    invoice = lock_row(db, models.Invoice, invoice.id) or invoice
    due = Decimal(invoice.due_amount)
    if invoice.status in CLOSED or due <= 0:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Nothing is due on this bill")
    claim = models.PaymentClaim
    if db.scalar(select(claim.id).where(claim.invoice_id == invoice.id, claim.status == "pending").limit(1)):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="A UPI payment for this bill waits to be checked. Answer it first.")
    invoice.status, invoice.due_amount = "written_off", Decimal("0.00")
    audit.record(db, gym_id, actor, "invoice.write_off", "invoice", invoice.id, f"Rs {due} of {invoice.invoice_number}, {invoice.member.name}: {reason}")
    db.commit()
    db.refresh(invoice)
    return invoice
