from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app import models
from app.api.deps import Scope, scope_for
from app.core.database import get_db
from app.schemas import AuditOut

router = APIRouter()


@router.get("", response_model=list[AuditOut])
def list_audit(
    entity_type: str | None = None,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    scope: Scope = Depends(scope_for("gym_owner")),
):
    """Who changed what in this gym, newest first. Owner only."""
    stmt = select(models.AuditLog).options(joinedload(models.AuditLog.actor)).where(models.AuditLog.gym_id == scope.gym_id)
    if entity_type:
        stmt = stmt.where(models.AuditLog.entity_type == entity_type)
    rows = db.scalars(stmt.order_by(models.AuditLog.created_at.desc()).limit(limit).offset(offset)).unique()
    return [
        AuditOut(id=r.id, action=r.action, entity_type=r.entity_type, entity_id=r.entity_id, detail=r.detail, actor_name=r.actor.name if r.actor else None, created_at=r.created_at)
        for r in rows
    ]
