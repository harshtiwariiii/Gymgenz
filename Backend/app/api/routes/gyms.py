from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import models
from app.api.deps import STAFF_ROLES, Scope, require_roles, scope_for
from app.api.routes.users import staff_count
from app.core.config import get_settings
from app.core.database import get_db
from app.core.saas import TIERS, effective_tier
from app.core.security import hash_password
from app.core.timeutils import add_months, gym_today, gym_zone
from app.models import new_id
from app.repositories.domain import MemberRepository, UserRepository
from app.schemas import GymOnboard, GymOut, GymStats, GymUpdate, OwnerPasswordReset, SubscriptionPaymentCreate, SubscriptionPaymentOut, SubscriptionStatus, TierOut
from app.services import audit
from app.services.auth_service import AuthService
from app.services.messaging import upi_uri

router = APIRouter()

DEFAULT_PLANS = (("Monthly", 1, 999), ("Quarterly", 3, 2699), ("Half Yearly", 6, 4999), ("Annual", 12, 8999))
TRIAL_DAYS = 14
MAX_MANUAL_DAYS = 366


def credit_days(gym: models.Gym, new_tier: str, today: date) -> int:
    """Paid days left on the old tier, converted at the two prices into days of the new
    tier (upgrade: fewer days, downgrade: more). Nothing paid is lost on a change."""
    old = TIERS.get(gym.subscription_tier)
    new = TIERS[new_tier]
    if not old or old.code == new_tier or not old.price_inr_per_month or not gym.subscription_valid_until or gym.subscription_valid_until < today:
        return 0
    days_left = (gym.subscription_valid_until - today).days + 1
    return days_left * old.price_inr_per_month // new.price_inr_per_month


@router.get("/tiers", response_model=list[TierOut])
def tiers():
    return [TierOut(**{**t.__dict__, "features": list(t.features)}) for t in TIERS.values()]


@router.get("", response_model=list[GymStats])
def list_gyms(limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0), db: Session = Depends(get_db), user=Depends(require_roles("super_admin"))):
    """Platform view for the operator: every tenant with its size."""
    members = select(models.Member.gym_id, func.count().label("n")).where(models.Member.status != "archived").group_by(models.Member.gym_id).subquery()
    active = select(models.Membership.gym_id, func.count().label("n")).where(models.Membership.status == "active").group_by(models.Membership.gym_id).subquery()
    rows = db.execute(
        select(models.Gym, func.coalesce(members.c.n, 0), func.coalesce(active.c.n, 0))
        .outerjoin(members, members.c.gym_id == models.Gym.id)
        .outerjoin(active, active.c.gym_id == models.Gym.id)
        .order_by(models.Gym.created_at.desc()).limit(limit).offset(offset)
    ).all()
    return [{**GymOut.model_validate(g).model_dump(), "member_count": m, "active_memberships": a} for g, m, a in rows]


@router.post("/onboard", response_model=GymOut, status_code=status.HTTP_201_CREATED)
def onboard_gym(payload: GymOnboard, db: Session = Depends(get_db), user=Depends(require_roles("super_admin"))):
    """Create a tenant, its owner login and (optionally) four starter plans in one step."""
    if db.scalar(select(models.Gym.id).where(models.Gym.email == payload.email)):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="A gym with this email exists")
    if UserRepository(db).by_email(payload.owner_email):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Owner email already registered")
    gym_zone(payload.timezone)
    data = payload.model_dump(exclude={"owner_email", "owner_password", "create_default_plans"})
    gym = models.Gym(**data, id=new_id())
    if gym.subscription_tier != "free":
        # A paid tier at sign-up is a trial; record a payment to extend it.
        gym.subscription_valid_until = gym_today(gym.timezone) + timedelta(days=TRIAL_DAYS - 1)
    db.add(gym)
    db.flush()
    audit.record(db, gym.id, user, "gym.onboard", "gym", gym.id, f"{gym.name} on {gym.subscription_tier}")
    owner_role = db.scalar(select(models.Role).where(models.Role.name == "gym_owner"))
    db.add(models.User(gym_id=gym.id, role=owner_role, name=payload.owner_name, email=payload.owner_email.lower(), password_hash=hash_password(payload.owner_password)))
    if payload.create_default_plans:
        db.add_all([models.MembershipPlan(gym_id=gym.id, name=n, duration_months=m, price=p) for n, m, p in DEFAULT_PLANS])
    db.commit()
    db.refresh(gym)
    return gym


@router.patch("/{gym_id}/status", response_model=GymOut)
def set_status(
    gym_id: str,
    status_value: str = Query(..., alias="status", pattern="^(active|suspended)$"),
    db: Session = Depends(get_db),
    user=Depends(require_roles("super_admin")),
):
    gym = db.get(models.Gym, gym_id)
    if not gym:
        raise HTTPException(status_code=404, detail="Gym not found")
    gym.status = status_value
    audit.record(db, gym.id, user, "gym.status", "gym", gym.id, status_value)
    db.commit()
    db.refresh(gym)
    return gym


@router.patch("/{gym_id}/tier", response_model=GymOut)
def set_tier(
    gym_id: str,
    tier: str = Query(..., pattern="^(free|basic|pro)$"),
    valid_until: date | None = Query(None, description="Required for basic/pro: when the free period ends"),
    db: Session = Depends(get_db),
    user=Depends(require_roles("super_admin")),
):
    """Set a tier by hand (trial, discount, support case). A paid tier always has an end
    date, at most a year ahead; record payments with POST /gyms/{id}/subscription."""
    gym = db.get(models.Gym, gym_id)
    if not gym:
        raise HTTPException(status_code=404, detail="Gym not found")
    today = gym_today(gym.timezone)
    if tier == "free":
        valid_until = None
    elif valid_until is None:
        valid_until = today + timedelta(days=TRIAL_DAYS - 1)
    elif not today <= valid_until <= today + timedelta(days=MAX_MANUAL_DAYS):
        raise HTTPException(status_code=422, detail=f"valid_until must be between today and {today + timedelta(days=MAX_MANUAL_DAYS)}")
    gym.subscription_tier = tier
    gym.subscription_valid_until = valid_until
    audit.record(db, gym.id, user, "gym.tier", "gym", gym.id, f"{tier} (manual) until {valid_until or 'no end'}")
    db.commit()
    db.refresh(gym)
    return gym


@router.get("/me/subscription", response_model=SubscriptionStatus)
def my_subscription(db: Session = Depends(get_db), scope: Scope = Depends(scope_for(*STAFF_ROLES))):
    """The gym's plan, usage against its limits, and UPI links to pay GymFlow."""
    gym = scope.gym
    today = gym_today(gym.timezone)
    tier = TIERS.get(gym.subscription_tier, TIERS["free"])
    active = effective_tier(gym, today)
    settings = get_settings()
    links = {}
    if settings.platform_upi_id:
        for t in TIERS.values():
            if t.price_inr_per_month:
                links[t.code] = upi_uri(settings.platform_upi_id, settings.platform_name, t.price_inr_per_month, f"GymFlow {t.name} {gym.name}")
    return SubscriptionStatus(
        tier=tier.code, tier_name=tier.name, effective_tier=active.code,
        valid_until=gym.subscription_valid_until,
        days_left=(gym.subscription_valid_until - today).days if gym.subscription_valid_until else None,
        member_count=MemberRepository(db).count(gym.id), member_limit=active.member_limit,
        staff_count=staff_count(db, gym.id), staff_limit=active.staff_limit,
        features=list(active.features), pay_links=links,
    )


@router.post("/{gym_id}/subscription", response_model=SubscriptionPaymentOut, status_code=status.HTTP_201_CREATED)
def record_subscription(gym_id: str, payload: SubscriptionPaymentCreate, db: Session = Depends(get_db), user=Depends(require_roles("super_admin"))):
    """Record a gym's payment to GymFlow and extend its paid period.

    Same tier: the new months start after the current end date. A different tier
    starts today, and the paid days left on the old tier are added at the two prices.
    """
    gym = db.get(models.Gym, gym_id)
    if not gym:
        raise HTTPException(status_code=404, detail="Gym not found")
    if payload.reference and db.scalar(select(models.SubscriptionPayment.id).where(models.SubscriptionPayment.reference == payload.reference)):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="This payment reference is already recorded")
    today = gym_today(gym.timezone)
    start = today
    credit = credit_days(gym, payload.tier, today)
    if gym.subscription_tier == payload.tier and gym.subscription_valid_until and gym.subscription_valid_until >= today:
        start = gym.subscription_valid_until + timedelta(days=1)
    valid_until = add_months(start, payload.months) - timedelta(days=1) + timedelta(days=credit)
    row = models.SubscriptionPayment(id=new_id(), gym_id=gym.id, valid_until=valid_until, credit_days=credit, recorded_by=user.id, **payload.model_dump())
    db.add(row)
    gym.subscription_tier = payload.tier
    gym.subscription_valid_until = valid_until
    detail = f"{payload.tier} x{payload.months} until {valid_until}, Rs {payload.amount}" + (f", {credit} days carried over" if credit else "")
    audit.record(db, gym.id, user, "gym.subscription", "gym", gym.id, detail)
    db.commit()
    db.refresh(row)
    return row


@router.post("/{gym_id}/owner-password", status_code=status.HTTP_204_NO_CONTENT)
def reset_owner_password(gym_id: str, payload: OwnerPasswordReset, db: Session = Depends(get_db), user=Depends(require_roles("super_admin"))):
    """Support case: the owner forgot their password and has no email reset. Signs them out everywhere."""
    owner = db.scalar(select(models.User).join(models.Role).where(models.User.gym_id == gym_id, models.Role.name == "gym_owner").order_by(models.User.created_at))
    if not owner:
        raise HTTPException(status_code=404, detail="Gym owner not found")
    owner.password_hash = hash_password(payload.new_password)
    audit.record(db, gym_id, user, "gym.owner_password_reset", "user", owner.id, owner.email)
    AuthService(db).revoke(owner)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{gym_id}/subscription-payments", response_model=list[SubscriptionPaymentOut])
def subscription_payments(gym_id: str, db: Session = Depends(get_db), user=Depends(require_roles("super_admin"))):
    stmt = select(models.SubscriptionPayment).where(models.SubscriptionPayment.gym_id == gym_id).order_by(models.SubscriptionPayment.paid_on.desc())
    return list(db.scalars(stmt))


@router.get("/me", response_model=GymOut)
def my_gym(scope: Scope = Depends(scope_for(*STAFF_ROLES, "member"))):
    return scope.gym


@router.patch("/me", response_model=GymOut)
def update_my_gym(payload: GymUpdate, db: Session = Depends(get_db), scope: Scope = Depends(scope_for("gym_owner"))):
    data = payload.model_dump(exclude_unset=True)
    if "timezone" in data and data["timezone"]:
        if gym_zone(data["timezone"]).key != data["timezone"]:
            raise HTTPException(status_code=422, detail="Unknown timezone")
    for key, value in data.items():
        if key in ("name", "mobile", "timezone", "language", "gst_rate", "prices_include_gst", "block_expired_checkin") and value is None:
            continue
        setattr(scope.gym, key, value)
    audit.record(db, scope.gym_id, scope.user, "gym.update", "gym", scope.gym_id, ", ".join(sorted(data)))
    db.commit()
    db.refresh(scope.gym)
    return scope.gym
