from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import require_roles, tenant_gym_id
from app.core.database import get_db
from app.schemas import DashboardSummary
from app.services.dashboard_service import DashboardService


router = APIRouter()


@router.get("/summary", response_model=DashboardSummary)
def summary(db: Session = Depends(get_db), user=Depends(require_roles("gym_owner", "receptionist", "trainer", "super_admin"))):
    return DashboardService(db).summary(tenant_gym_id(user))
