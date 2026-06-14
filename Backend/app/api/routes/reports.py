from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import require_roles, tenant_gym_id
from app.core.database import get_db
from app.services.dashboard_service import DashboardService


router = APIRouter()


@router.get("/business-overview")
def business_overview(db: Session = Depends(get_db), user=Depends(require_roles("gym_owner", "receptionist", "trainer", "super_admin"))):
    summary = DashboardService(db).summary(tenant_gym_id(user))
    return {
        "summary": summary.dict(),
        "recommendations": [
            "Follow up with inactive members older than 14 days.",
            "Send renewal reminders 7 days before expiry.",
            "Review due balances weekly.",
        ],
    }
