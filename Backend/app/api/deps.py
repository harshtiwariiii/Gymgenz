"""Request guards: who is calling, what role they have, and which gym they act in.

Every tenant route takes `scope: Scope = Depends(staff_scope(...))` (or member_or_staff),
so the gym id is decided in exactly one place.
"""

from dataclasses import dataclass

import jwt
from fastapi import Depends, Header, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models
from app.core.database import get_db
from app.core.saas import FEATURE_NAMES, cheapest_tier_with, has_feature
from app.core.security import decode_token, token_is_current

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login", auto_error=False)

ACCESS_COOKIE = "gf_access"
REFRESH_COOKIE = "gf_refresh"
CSRF_HEADER = "x-requested-with"
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}

STAFF_ROLES = ("gym_owner", "receptionist", "trainer")
COACH_ROLES = ("gym_owner", "trainer")
FRONT_DESK_ROLES = ("gym_owner", "receptionist")


def get_current_user(request: Request, bearer: str | None = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> models.User:
    """Browsers authenticate with the httpOnly cookie; API clients send a Bearer token.

    A cookie can ride along on a forged cross-site request, so a cookie-authenticated
    write must also carry X-Requested-With. Browsers only let a page send that custom
    header after a CORS preflight, which only GymFlow's own origins pass.
    """
    token = bearer
    if not token:
        token = request.cookies.get(ACCESS_COOKIE)
        if token and request.method not in SAFE_METHODS and not request.headers.get(CSRF_HEADER):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Missing X-Requested-With header")
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated", headers={"WWW-Authenticate": "Bearer"})
    try:
        payload = decode_token(token, "access")
    except jwt.PyJWTError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token") from exc
    user = db.get(models.User, payload.get("sub"))
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Inactive user")
    if not token_is_current(payload, user.token_version):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session ended. Sign in again.")
    sid = payload.get("sid")
    if sid:
        # Signed out from the device list: the row was revoked without a successor.
        session = db.get(models.RefreshSession, sid)
        if session is not None and session.revoked_at is not None and session.replaced_by is None:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Signed out on this device. Sign in again.")
    request.state.session_id = sid
    return user


def require_roles(*roles: str):
    def checker(user: models.User = Depends(get_current_user)) -> models.User:
        if user.role.name not in roles:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions")
        return user
    return checker


@dataclass
class Scope:
    user: models.User
    gym: models.Gym

    @property
    def gym_id(self) -> str:
        return self.gym.id

    @property
    def role(self) -> str:
        return self.user.role.name


def _resolve_gym(db: Session, user: models.User, x_gym_id: str | None) -> models.Gym:
    if user.role.name == "super_admin":
        # The platform operator acts inside one gym by naming it in a header.
        if not x_gym_id:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Super admin must send X-Gym-Id for gym-scoped endpoints")
        gym = db.get(models.Gym, x_gym_id)
    else:
        gym = db.get(models.Gym, user.gym_id) if user.gym_id else None
    if not gym:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User is not assigned to a gym")
    if gym.status != "active":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Gym is suspended")
    return gym


def scope_for(*roles: str):
    """Dependency: caller must hold one of `roles` (super_admin always allowed) and gets a gym scope."""

    allowed = set(roles) | {"super_admin"}

    def dependency(
        user: models.User = Depends(get_current_user),
        db: Session = Depends(get_db),
        x_gym_id: str | None = Header(default=None),
    ) -> Scope:
        if user.role.name not in allowed:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions")
        return Scope(user=user, gym=_resolve_gym(db, user, x_gym_id))

    return dependency


def get_owned(db: Session, model, obj_id: str | None, gym_id: str, label: str):
    """Load a tenant row by id and make sure it belongs to the caller's gym.

    A row from another gym gets the same 404 as a missing row, so ids from other
    tenants can't even be confirmed to exist.
    """
    obj = db.get(model, obj_id) if obj_id else None
    if not obj or getattr(obj, "gym_id", None) != gym_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"{label} not found")
    return obj


def own_member(db: Session, user: models.User, gym_id: str | None) -> models.Member | None:
    """The member record a login trains as, in this gym (None if it has none)."""
    if not gym_id:
        return None
    return db.scalar(select(models.Member).where(models.Member.user_id == user.id, models.Member.gym_id == gym_id))


def resolve_member(db: Session, scope: Scope, member_id: str | None) -> models.Member:
    """Which member a nutrition/strength/self-service call is about.

    A member always acts on their own record (a member_id for anyone else is a 404).
    A receptionist may use the trackers only for the record they train as: the front
    desk doesn't see members' food and training logs.
    Coaches (owner, trainer) name a member of their own gym; without one they get the
    record they train as, if they linked one on the account page.
    """
    if scope.role == "member":
        own = own_member(db, scope.user, scope.gym_id)
        if not own or (member_id and member_id != own.id):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Member not found")
        return own
    if scope.role == "receptionist":
        own = own_member(db, scope.user, scope.gym_id)
        if not own or (member_id and member_id != own.id):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                                detail="The front desk can't open members' food and training logs. To track your own, use Train here too on My account.")
        return own
    if not member_id:
        own = own_member(db, scope.user, scope.gym_id)
        if own:
            return own
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="member_id is required")
    return get_owned(db, models.Member, member_id, scope.gym_id, "Member")


def check_feature(gym: models.Gym, feature: str) -> None:
    if not has_feature(gym, feature):
        tier = cheapest_tier_with(feature)
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail=f"{FEATURE_NAMES.get(feature, feature)} needs the {tier.name} plan (Rs {tier.price_inr_per_month}/month). Upgrade in Gym settings.",
        )
