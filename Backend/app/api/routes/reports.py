import csv
import io
import re
from decimal import Decimal

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import models
from app.api.deps import FRONT_DESK_ROLES, Scope, check_feature, scope_for
from app.core.database import get_db
from app.core.timeutils import add_months, gym_today
from app.repositories.domain import PaymentRepository
from app.schemas import MoneyReport
from app.services.dashboard_service import DashboardService
from app.services.money_service import MoneyService

router = APIRouter()

FORMULA_START = ("=", "+", "-", "@", "\t", "\r")
PLAIN_NUMBER = re.compile(r"[+-]?[\d\s-]+")


def csv_safe(value: str) -> str:
    """Stop CSV injection: Excel runs a cell starting with = + - @ as a formula, so such
    cells get a leading apostrophe. Phone numbers like +91 98765 43210 can't run
    anything and are left as they are."""
    if value.startswith(FORMULA_START) and not PLAIN_NUMBER.fullmatch(value):
        return f"'{value}"
    return value


@router.get("/business-overview")
def business_overview(db: Session = Depends(get_db), scope: Scope = Depends(scope_for(*FRONT_DESK_ROLES))):
    summary = DashboardService(db).summary(scope.gym)
    recommendations = []
    if summary.expiring_memberships:
        recommendations.append(f"{summary.expiring_memberships} memberships end in the next 7 days. Send WhatsApp reminders from Notifications.")
    if summary.inactive_members:
        recommendations.append(f"{summary.inactive_members} active members haven't checked in for 14 days. Call them before they quit.")
    if summary.dues_outstanding > 0:
        recommendations.append(f"Rs {summary.dues_outstanding:,.2f} is still due. Share UPI links from Payments.")
    if not recommendations:
        recommendations.append("No renewals, dues or inactive members need action today.")
    return {"summary": summary.model_dump(mode="json"), "recommendations": recommendations}


@router.get("/money", response_model=MoneyReport)
def money_report(months: int = Query(6, ge=1, le=24), db: Session = Depends(get_db), scope: Scope = Depends(scope_for("gym_owner"))):
    """Money received per month and by method, people who joined, and which plans sell."""
    return MoneyService(db).report(scope.gym, months)


def csv_response(header: list[str], rows, filename: str) -> Response:
    buffer = io.StringIO()
    buffer.write("\ufeff")  # byte order mark: Excel then reads the file as UTF-8, so Hindi names survive
    writer = csv.writer(buffer)
    writer.writerow(header)
    for row in rows:
        writer.writerow(["" if v is None else csv_safe(v) if isinstance(v, str) else v for v in row])
    return Response(content=buffer.getvalue(), media_type="text/csv; charset=utf-8", headers={"Content-Disposition": f"attachment; filename={filename}"})


@router.get("/members.csv")
def members_csv(db: Session = Depends(get_db), scope: Scope = Depends(scope_for("gym_owner"))):
    """Everyone with their last plan and what they owe, for Excel. The column names are the
    ones Bring from Excel reads, so a gym can leave with its list, or come back with it. Pro plan."""
    check_feature(scope.gym, "reports_export")
    member, ms, inv = models.Member, models.Membership, models.Invoice
    last: dict[str, tuple] = {}
    for member_id, plan, expiry in db.execute(
        select(ms.member_id, models.MembershipPlan.name, ms.expiry_date).join(models.MembershipPlan, models.MembershipPlan.id == ms.plan_id)
        .where(ms.gym_id == scope.gym_id, ms.status != "cancelled").order_by(ms.expiry_date)
    ):
        last[member_id] = (plan, expiry)
    due = dict(db.execute(
        select(inv.member_id, func.sum(inv.due_amount)).where(inv.gym_id == scope.gym_id, inv.status.in_(("pending", "partial"))).group_by(inv.member_id)).all())
    people = db.scalars(select(member).where(member.gym_id == scope.gym_id, member.erased_at.is_(None)).order_by(member.name))

    def rows():
        for m in people:
            plan, expiry = last.get(m.id, (None, None))
            owed = Decimal(str(due.get(m.id) or 0)).quantize(Decimal("0.01"))
            yield m.name, m.mobile_number, m.email, m.address, m.join_date.isoformat(), m.status, plan, expiry and expiry.isoformat(), owed or None

    return csv_response(["name", "mobile_number", "email", "address", "join_date", "status", "plan", "expiry_date", "due"], rows(),
                        f"members-{gym_today(scope.gym.timezone).isoformat()}.csv")


@router.get("/payments.csv")
def payments_csv(months: int = Query(6, ge=1, le=24), db: Session = Depends(get_db), scope: Scope = Depends(scope_for("gym_owner"))):
    """Every payment of the last months, this one included, for the accountant. Cancelled
    entries are listed too, marked void, and money given back has a line of its own on the day
    it went out, so the file explains every number. Pro plan."""
    check_feature(scope.gym, "reports_export")
    pay, member, inv = models.Payment, models.Member, models.Invoice
    today = gym_today(scope.gym.timezone)
    first = add_months(today.replace(day=1), 1 - months)
    found = [(r[0], *r[1:7], "ok" if r.refunded else r.status, r.note) for r in db.execute(
        select(pay.payment_date, member.name, member.mobile_number, pay.paid_amount, pay.payment_method, pay.reference, inv.invoice_number,
               pay.status, pay.note, pay.refunded)
        .join(member, member.id == pay.member_id).outerjoin(inv, inv.id == pay.invoice_id)
        .where(pay.gym_id == scope.gym_id, pay.payment_date >= first).order_by(pay.payment_date, pay.created_at)
    )]
    found += [(day, p.member.name, p.member.mobile_number, -p.paid_amount, p.payment_method, p.reference, p.invoice and p.invoice.invoice_number, "refund", p.void_reason)
              for day, p in PaymentRepository(db).refunds(scope.gym, first, today)]
    found.sort(key=lambda r: r[0])  # keeps the order inside a day
    return csv_response(["date", "name", "mobile_number", "amount", "method", "reference", "invoice", "status", "note"],
                        ([r[0].isoformat(), *r[1:]] for r in found), f"payments-{today.isoformat()}.csv")
