"""Members pay their gym by UPI from the app, without a payment gateway or its fees.

The member's own UPI app sends the money straight to the gym. Nobody tells GymFlow it
arrived, so the member types the bank's 12-digit reference and the desk confirms it against
the gym's bank or UPI app. Until then nothing is recorded as paid.
"""

from datetime import timedelta
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import models
from app.core.saas import has_feature
from app.core.timeutils import gym_today, utcnow
from app.services import audit
from app.services.billing import check_reference, gst_split, money, record_payment, reference_used
from app.services.locks import lock_row
from app.services.membership_service import live_memberships, sell
from app.services.messaging import upi_uri
from app.services.qr import qr_svg

Claim = models.PaymentClaim
OPEN = ("pending", "partial")
MAX_WAITING = 5  # per member
USED = "This reference was already sent. Each payment has its own number."


def _bad(detail: str, code: int = status.HTTP_422_UNPROCESSABLE_ENTITY) -> HTTPException:
    return HTTPException(status_code=code, detail=detail)


def waiting_by_invoice(db: Session, gym_id: str) -> dict[str, Decimal]:
    """What members say they paid on each bill and the desk has yet to check."""
    rows = db.execute(select(Claim.invoice_id, func.sum(Claim.amount)).where(
        Claim.gym_id == gym_id, Claim.status == "pending", Claim.invoice_id.is_not(None)).group_by(Claim.invoice_id))
    return {invoice_id: money(str(amount)) for invoice_id, amount in rows}


def waiting_for_a_plan(db: Session, gym_id: str) -> set[str]:
    """Members who say they paid for a new plan."""
    return set(db.scalars(select(Claim.member_id).where(Claim.gym_id == gym_id, Claim.status == "pending", Claim.plan_id.is_not(None))))


class ClaimService:
    def __init__(self, db: Session):
        self.db = db

    @staticmethod
    def can_pay(gym: models.Gym) -> bool:
        return bool(gym.upi_id) and has_feature(gym, "upi_links")

    @staticmethod
    def _what(claim: Claim) -> str:
        if claim.plan_id:
            return f"{claim.plan.name} plan"
        return claim.invoice.description or claim.invoice.invoice_number

    def _out(self, claim: Claim) -> dict:
        fields = ("id", "invoice_id", "plan_id", "amount", "reference", "paid_on", "status", "reject_reason", "created_at")
        return {**{f: getattr(claim, f) for f in fields}, "what": self._what(claim)}

    def _desk_out(self, claim: Claim) -> dict:
        return {**self._out(claim), "member_id": claim.member_id, "member_name": claim.member.name, "mobile_number": claim.member.mobile_number}

    # The member's side ------------------------------------------------------------
    def billing(self, gym: models.Gym, member: models.Member) -> dict:
        I, P = models.Invoice, models.MembershipPlan  # noqa: E741
        today = gym_today(gym.timezone)
        invoices = list(self.db.scalars(
            select(I).where(I.gym_id == gym.id, I.member_id == member.id, I.status.in_(OPEN), I.due_amount > 0).order_by(I.issued_on)))
        running = [m for m in live_memberships(self.db, gym.id, member.id) if m.expiry_date >= today]
        starts = running[-1].expiry_date + timedelta(days=1) if running else today
        plans = self.db.scalars(select(P).where(P.gym_id == gym.id, P.is_active.is_(True)).order_by(P.duration_months, P.price))
        claims = self.db.scalars(select(Claim).where(Claim.gym_id == gym.id, Claim.member_id == member.id).order_by(Claim.created_at.desc()).limit(10))
        return {
            "can_pay": self.can_pay(gym),
            "due": sum((Decimal(i.due_amount) for i in invoices), Decimal("0.00")),
            "invoices": invoices,
            "plans": [{"id": p.id, "name": p.name, "duration_months": p.duration_months, "amount": gst_split(gym, p.price)["amount"], "starts_on": starts} for p in plans],
            "claims": [self._out(c) for c in claims],
        }

    def _target(self, gym: models.Gym, member: models.Member, data: dict) -> tuple[models.Invoice | None, models.MembershipPlan | None, Decimal]:
        """The invoice or plan, checked to be this member's and this gym's, and the amount."""
        if not self.can_pay(gym):
            raise _bad("This gym doesn't take UPI in the app yet. Please pay at the desk.", status.HTTP_409_CONFLICT)
        if data.get("invoice_id"):
            invoice = self.db.get(models.Invoice, data["invoice_id"])
            if not invoice or invoice.gym_id != gym.id or invoice.member_id != member.id:
                raise _bad("Bill not found", status.HTTP_404_NOT_FOUND)
            due = Decimal(invoice.due_amount)
            if invoice.status not in OPEN or due <= 0:
                raise _bad("This bill is already paid", status.HTTP_409_CONFLICT)
            amount = money(data["amount"]) if data.get("amount") else due
            if amount > due:
                raise _bad(f"Only Rs {due} is due on this bill")
            return invoice, None, amount
        plan = self.db.get(models.MembershipPlan, data["plan_id"])
        if not plan or plan.gym_id != gym.id or not plan.is_active:
            raise _bad("Plan not found", status.HTTP_404_NOT_FOUND)
        amount = gst_split(gym, plan.price)["amount"]
        if amount <= 0:
            raise _bad("This plan is free. Ask at the desk.")
        return None, plan, amount

    def pay_link(self, gym: models.Gym, member: models.Member, data: dict) -> dict:
        invoice, plan, amount = self._target(gym, member, data)
        uri = upi_uri(gym.upi_id, gym.name, amount, f"{plan.name if plan else invoice.invoice_number} {member.name}")
        return {"upi_uri": uri, "qr_svg": qr_svg(uri, scale=6).decode(), "amount": amount, "payee": gym.name, "upi_id": gym.upi_id}

    def send(self, gym: models.Gym, member: models.Member, data: dict) -> dict:
        invoice, plan, amount = self._target(gym, member, data)
        lock_row(self.db, models.Member, member.id)  # so the count below holds for two taps at once
        if invoice:
            lock_row(self.db, models.Invoice, invoice.id)  # the owner may be writing it off right now
            invoice, plan, amount = self._target(gym, member, data)
        waiting = self.db.scalar(select(func.count()).select_from(Claim).where(Claim.member_id == member.id, Claim.status == "pending"))
        if waiting >= MAX_WAITING:
            raise _bad("The desk still has to check your earlier payments. Please ask there.", status.HTTP_429_TOO_MANY_REQUESTS)
        reference = data["reference"]
        if reference_used(self.db, gym.id, reference):
            raise _bad(USED, status.HTTP_409_CONFLICT)
        claim = Claim(
            gym_id=gym.id, member_id=member.id, invoice_id=invoice.id if invoice else None, plan_id=plan.id if plan else None,
            plan_price=plan.price if plan else None, amount=amount, reference=reference, paid_on=gym_today(gym.timezone), status="pending",
        )
        self.db.add(claim)
        try:
            self.db.commit()
        except IntegrityError:
            self.db.rollback()
            raise _bad(USED, status.HTTP_409_CONFLICT) from None
        self.db.refresh(claim)
        return self._out(claim)

    # The desk's side ----------------------------------------------------------------
    def waiting(self, gym_id: str) -> list[dict]:
        rows = self.db.scalars(select(Claim).where(Claim.gym_id == gym_id, Claim.status == "pending").order_by(Claim.created_at))
        return [self._desk_out(c) for c in rows]

    def _take(self, gym_id: str, claim_id: str) -> Claim:
        claim = lock_row(self.db, Claim, claim_id)  # a second desk waits here, then sees it was answered
        if not claim or claim.gym_id != gym_id:
            raise _bad("Payment not found", status.HTTP_404_NOT_FOUND)
        if claim.status != "pending":
            raise _bad(f"This payment was already {claim.status}", status.HTTP_409_CONFLICT)
        return claim

    def confirm(self, gym: models.Gym, claim_id: str, actor: models.User) -> dict:
        """Records the payment; a plan also gets its membership and invoice. All or nothing."""
        claim = self._take(gym.id, claim_id)
        check_reference(self.db, gym.id, claim.reference)
        membership, invoice = None, claim.invoice
        if claim.plan_id:
            membership, invoice = sell(self.db, gym, claim.member, claim.plan, actor, agreed_price=claim.plan_price)
            if Decimal(invoice.due_amount) < Decimal(claim.amount):
                self.db.rollback()  # the gym's GST setting changed in between
                raise _bad("The gym's GST settings changed after this payment. Sell the plan in Memberships and record the payment by hand.", status.HTTP_409_CONFLICT)
        claim.status, claim.decided_at, claim.decided_by = "confirmed", utcnow(), actor.id
        payment = record_payment(self.db, gym.id, claim.member, invoice, {
            "paid_amount": claim.amount, "payment_date": claim.paid_on, "payment_method": "upi", "reference": claim.reference, "note": "Paid from the member app",
        }, actor, claim=claim)
        self.db.refresh(claim)
        return {"claim": self._desk_out(claim), "payment": payment, "membership_ends": membership.expiry_date if membership else None}

    def reject(self, gym_id: str, claim_id: str, reason: str, actor: models.User) -> dict:
        claim = self._take(gym_id, claim_id)
        claim.status, claim.reject_reason, claim.decided_at, claim.decided_by = "rejected", reason.strip(), utcnow(), actor.id
        audit.record(self.db, gym_id, actor, "payment_claim.reject", "payment_claim", claim.id, f"Rs {claim.amount}")
        self.db.commit()
        self.db.refresh(claim)
        return self._desk_out(claim)
