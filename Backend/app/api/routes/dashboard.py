from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import STAFF_ROLES, Scope, scope_for
from app.core.database import get_db
from app.schemas import DashboardSummary
from app.services.dashboard_service import DashboardService

router = APIRouter()


@router.get("/summary", response_model=DashboardSummary)
def summary(db: Session = Depends(get_db), scope: Scope = Depends(scope_for(*STAFF_ROLES))):
    return DashboardService(db).summary(scope.gym)
