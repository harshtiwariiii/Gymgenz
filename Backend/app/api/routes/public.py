"""No-login endpoints for the public website and the mobile apps, plus the
platform admin's view of website leads."""

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models
from app.api.deps import require_roles
from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import login_limiter
from app.schemas import AppMeta, LeadCreate, LeadOut, LeadUpdate
from app.services import audit

router = APIRouter()
leads_router = APIRouter()

LEADS_PER_IP_PER_WINDOW = 5


@router.get("/meta", response_model=AppMeta)
def meta():
    """Apps and the web app call this on start. Below min_app_version apps must update
    from the store; pricing_enabled says whether plans and prices are shown."""
    s = get_settings()
    return AppMeta(
        api_version=s.api_version, min_app_version=s.min_app_version, latest_app_version=s.latest_app_version,
        platform_name=s.platform_name, pricing_enabled=s.pricing_enabled, signup_enabled=s.self_signup_enabled,
    )


@router.post("/leads", status_code=status.HTTP_201_CREATED)
def create_lead(payload: LeadCreate, request: Request, db: Session = Depends(get_db)):
    """Demo request from the website. Rate limited per IP; a filled hidden field
    (`website`, invisible to people) marks a bot and is dropped quietly."""
    ip = request.client.host if request.client else "unknown"
    key = f"lead:{ip}"
    if login_limiter.is_blocked(db, key, LEADS_PER_IP_PER_WINDOW):
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Too many requests. Please call or WhatsApp us instead.")
    login_limiter.record_failure(db, key)  # counts requests
    if payload.website:
        return {"detail": "Thanks! We'll call you within one working day."}
    lead = models.Lead(**payload.model_dump(exclude={"website"}))
    db.add(lead)
    db.commit()
    return {"detail": "Thanks! We'll call you within one working day."}


@leads_router.get("", response_model=list[LeadOut])
def list_leads(
    status_filter: str | None = Query(None, alias="status"),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    user=Depends(require_roles("super_admin")),
):
    stmt = select(models.Lead).order_by(models.Lead.created_at.desc()).limit(limit)
    if status_filter:
        stmt = stmt.where(models.Lead.status == status_filter)
    return list(db.scalars(stmt))


@leads_router.patch("/{lead_id}", response_model=LeadOut)
def update_lead(lead_id: str, payload: LeadUpdate, db: Session = Depends(get_db), user=Depends(require_roles("super_admin"))):
    lead = db.get(models.Lead, lead_id)
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    lead.status = payload.status
    audit.record(db, None, user, "lead.update", "lead", lead.id, f"{lead.gym_name}: {payload.status}")
    db.commit()
    db.refresh(lead)
    return lead
