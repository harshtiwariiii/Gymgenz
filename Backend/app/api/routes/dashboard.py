from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import FRONT_DESK_ROLES, STAFF_ROLES, Scope, scope_for
from app.core.database import get_db
from app.schemas import DashboardSummary, TodayBoard
from app.services.dashboard_service import DashboardService
from app.services.today_service import TodayService

router = APIRouter()


@router.get("/summary", response_model=DashboardSummary)
def summary(db: Session = Depends(get_db), scope: Scope = Depends(scope_for(*STAFF_ROLES))):
    result = DashboardService(db).summary(scope.gym)
    if scope.role == "trainer":
        result.revenue = result.revenue_this_month = result.dues_outstanding = None
    return result


@router.get("/today", response_model=TodayBoard)
def today(db: Session = Depends(get_db), scope: Scope = Depends(scope_for(*FRONT_DESK_ROLES))):
    """Who to talk to today and why, what is waiting for the desk, and who is on duty."""
    return TodayService(db, scope.gym).board()
