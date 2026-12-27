import csv
import io
import re

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models
from app.api.deps import FRONT_DESK_ROLES, Scope, check_feature, scope_for
from app.core.database import get_db
from app.core.timeutils import gym_today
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


@router.get("/members.csv")
def members_csv(db: Session = Depends(get_db), scope: Scope = Depends(scope_for("gym_owner"))):
    """CSV export for the owner (opens in Excel). Pro plan."""
    check_feature(scope.gym, "reports_export")
    rows = db.scalars(select(models.Member).where(models.Member.gym_id == scope.gym_id).order_by(models.Member.name))
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["name", "mobile_number", "email", "join_date", "status"])
    for m in rows:
        writer.writerow([csv_safe(v) for v in (m.name, m.mobile_number, m.email or "", m.join_date.isoformat(), m.status)])
    filename = f"members-{gym_today(scope.gym.timezone).isoformat()}.csv"
    return StreamingResponse(iter([buffer.getvalue()]), media_type="text/csv", headers={"Content-Disposition": f"attachment; filename={filename}"})
