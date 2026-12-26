"""Logins, sessions and passwords.

Sessions: an access token (30 min) and a refresh token (7 days). Each refresh token
names a row in refresh_sessions and works once. Refreshing revokes that row and
issues a new pair. If a rotated refresh token comes back, someone copied it, so
every session of that user ends (token_version goes up).

Each signed-in device has one live row. The access token names it (sid), so the
account page can list devices and sign one out at once: its row is revoked without
a successor, its access token stops working on the next request, and its refresh
token gets a plain 401 (a signed-out token coming back is not a theft).

Passwords: PBKDF2-SHA256 at PASSWORD_HASH_ITERATIONS. Older, weaker hashes are
re-hashed the next time the person signs in.
"""

import logging
import secrets
from datetime import UTC, datetime, timedelta

import jwt
from fastapi import HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app import models
from app.core.config import get_settings
from app.core.security import (
    burn_password_check,
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    hash_reset_token,
    login_limiter,
    needs_rehash,
    token_is_current,
    verify_password,
)
from app.models import new_id
from app.repositories.domain import UserRepository
from app.services import audit, mailer

logger = logging.getLogger("gymflow.auth")
settings = get_settings()

# Two tabs refreshing at the same moment both send the same token; the second one
# inside this window is not treated as theft.
REUSE_GRACE_SECONDS = 20
RESET_REQUESTS_PER_WINDOW = 5


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=UTC)


class AuthService:
    def __init__(self, db: Session):
        self.db = db
        self.users = UserRepository(db)

    # Tokens ------------------------------------------------------------------
    def _tokens(self, user: models.User, user_agent: str | None = None) -> dict:
        now = datetime.now(UTC)
        session = models.RefreshSession(
            id=new_id(), user_id=user.id, created_at=now,
            expires_at=now + timedelta(days=settings.refresh_token_expire_days),
            user_agent=(user_agent or "")[:255] or None,
        )
        self.db.add(session)
        self.db.commit()
        return {
            "access_token": create_access_token(user.id, user.token_version, {"role": user.role.name, "gym_id": user.gym_id, "sid": session.id}),
            "refresh_token": create_refresh_token(user.id, user.token_version, session.id),
        }

    @staticmethod
    def _check_gym_active(user: models.User) -> None:
        """A suspended gym's owner, staff and members can't start or extend a session.
        Checked only after the password, so it says nothing to someone guessing."""
        if user.gym_id and user.gym is not None and user.gym.status != "active":
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="This gym's GymFlow account is paused. Contact your gym owner or GymFlow support.")

    def start_session(self, user: models.User, user_agent: str | None = None) -> dict:
        """Tokens for a user who just proved who they are some other way (sign-up)."""
        return self._tokens(user, user_agent)

    def login(self, email: str, password: str, client_ip: str, user_agent: str | None = None) -> dict:
        if login_limiter.login_blocked(self.db, client_ip, email):
            raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Too many failed logins. Try again in 15 minutes.")
        user = self.users.by_email(email)
        if user is None:
            burn_password_check(password)  # same time as a real check: no hint that the email is unknown
        if not user or not user.is_active or not verify_password(password, user.password_hash):
            login_limiter.record_login_failure(self.db, client_ip, email)
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
        login_limiter.login_succeeded(self.db, client_ip, email)
        self._check_gym_active(user)
        if needs_rehash(user.password_hash):
            user.password_hash = hash_password(password)
        return self._tokens(user, user_agent)

    def _decode_refresh(self, refresh_token: str | None) -> dict:
        if not refresh_token:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")
        try:
            return decode_token(refresh_token, "refresh")
        except jwt.PyJWTError as exc:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token") from exc

    def user_from_refresh(self, refresh_token: str | None) -> models.User:
        payload = self._decode_refresh(refresh_token)
        user = self.db.get(models.User, payload.get("sub"))
        if not user or not user.is_active or not token_is_current(payload, user.token_version):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session ended. Sign in again.")
        return user

    def refresh(self, refresh_token: str | None, user_agent: str | None = None) -> dict:
        payload = self._decode_refresh(refresh_token)
        user = self.user_from_refresh(refresh_token)
        self._check_gym_active(user)
        session = self.db.get(models.RefreshSession, payload.get("jti")) if payload.get("jti") else None
        if session is None or session.user_id != user.id:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session ended. Sign in again.")
        now = datetime.now(UTC)
        if session.revoked_at is not None and session.replaced_by is None:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Signed out on this device. Sign in again.")
        if session.revoked_at is not None:
            if (now - _aware(session.revoked_at)).total_seconds() > REUSE_GRACE_SECONDS:
                logger.warning('{"event":"refresh_token_reuse","user_id":"%s"}', user.id)
                audit.record(self.db, user.gym_id, user, "auth.refresh_reuse", "user", user.id, "Old refresh token used again; all sessions ended")
                self.revoke(user)
                raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session ended. Sign in again.")
        tokens = self._tokens(user, user_agent)
        new_jti = decode_token(tokens["refresh_token"], "refresh")["jti"]
        if session.revoked_at is None:
            session.revoked_at = now
            session.replaced_by = new_jti
        self.db.commit()
        return tokens

    def revoke(self, user: models.User) -> None:
        """End every session of this user: all tokens issued so far stop working."""
        user.token_version += 1
        self.db.execute(
            update(models.RefreshSession)
            .where(models.RefreshSession.user_id == user.id, models.RefreshSession.revoked_at.is_(None))
            .values(revoked_at=datetime.now(UTC))
        )
        self.db.commit()

    # Devices -----------------------------------------------------------------
    def sessions(self, user: models.User, current_sid: str | None) -> list[dict]:
        """Signed-in devices, most recently active first."""
        now = datetime.now(UTC)
        rows = self.db.scalars(
            select(models.RefreshSession)
            .where(models.RefreshSession.user_id == user.id, models.RefreshSession.revoked_at.is_(None))
            .order_by(models.RefreshSession.created_at.desc())
        ).all()
        return [
            {"id": r.id, "device": describe_agent(r.user_agent), "last_active": _aware(r.created_at), "expires_at": _aware(r.expires_at), "current": r.id == current_sid}
            for r in rows if _aware(r.expires_at) > now
        ]

    def end_session(self, user: models.User, session_id: str) -> None:
        """Sign one device out. Its access token stops working on its next request."""
        row = self.db.get(models.RefreshSession, session_id)
        if row is None or row.user_id != user.id or row.revoked_at is not None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="That device is already signed out")
        row.revoked_at = datetime.now(UTC)
        audit.record(self.db, user.gym_id, user, "auth.session_end", "user", user.id, describe_agent(row.user_agent))
        self.db.commit()

    def end_other_sessions(self, user: models.User, user_agent: str | None = None) -> dict:
        """Every other device is signed out; this one gets new tokens."""
        audit.record(self.db, user.gym_id, user, "auth.sessions_end_others", "user", user.id, None)
        self.revoke(user)
        self.db.refresh(user)
        return self._tokens(user, user_agent)

    # Passwords ---------------------------------------------------------------
    def change_password(self, user: models.User, current: str, new: str, user_agent: str | None = None) -> dict:
        if not verify_password(current, user.password_hash):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Current password is wrong")
        if current == new:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Choose a password different from the current one")
        user.password_hash = hash_password(new)
        audit.record(self.db, user.gym_id, user, "auth.password_change", "user", user.id, None)
        self.revoke(user)  # other devices are signed out; this one gets new tokens
        self.db.refresh(user)
        return self._tokens(user, user_agent)

    def request_reset(self, email: str, client_ip: str) -> None:
        """Always succeeds from the caller's view, so it can't be used to find accounts."""
        key = f"reset:{client_ip}"
        if login_limiter.is_blocked(self.db, key, RESET_REQUESTS_PER_WINDOW):
            raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Too many reset requests. Try again in 15 minutes.")
        login_limiter.record_failure(self.db, key)  # counts requests, not failures
        user = self.users.by_email(email)
        if not user or not user.is_active:
            return
        token = secrets.token_urlsafe(32)
        now = datetime.now(UTC)
        self.db.add(models.PasswordResetToken(
            id=new_id(), user_id=user.id, token_hash=hash_reset_token(token), created_at=now,
            expires_at=now + timedelta(minutes=settings.password_reset_minutes),
        ))
        audit.record(self.db, user.gym_id, None, "auth.password_reset_requested", "user", user.id, None)
        self.db.commit()
        link = f"{settings.app_base_url}/reset-password?token={token}"
        mailer.send(
            user.email,
            "Reset your GymFlow password",
            f"Hi {user.name},\n\nSomeone asked to reset your GymFlow password. If it was you, open this link "
            f"within {settings.password_reset_minutes} minutes:\n\n{link}\n\nIf it wasn't you, ignore this email; "
            "your password stays the same.\n\nGymFlow",
        )

    def reset_password(self, token: str, new_password: str) -> None:
        row = self.db.scalar(select(models.PasswordResetToken).where(models.PasswordResetToken.token_hash == hash_reset_token(token)))
        now = datetime.now(UTC)
        if not row or row.used_at is not None or _aware(row.expires_at) < now or not row.user.is_active:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="This reset link is invalid or has expired. Ask for a new one.")
        row.used_at = now
        user = row.user
        user.password_hash = hash_password(new_password)
        # Other outstanding links for this user stop working too.
        self.db.execute(
            update(models.PasswordResetToken)
            .where(models.PasswordResetToken.user_id == user.id, models.PasswordResetToken.used_at.is_(None))
            .values(used_at=now)
        )
        audit.record(self.db, user.gym_id, user, "auth.password_reset", "user", user.id, None)
        self.revoke(user)


def describe_agent(agent: str | None) -> str:
    """"Chrome on Android" from a browser's user agent, for the device list."""
    ua = agent or ""
    if "GymFlow" in ua:
        browser = "GymFlow app"
    else:
        browser = next((name for key, name in (
            ("Edg/", "Edge"), ("OPR/", "Opera"), ("SamsungBrowser/", "Samsung Internet"), ("Firefox/", "Firefox"),
            ("FxiOS/", "Firefox"), ("CriOS/", "Chrome"), ("Chrome/", "Chrome"), ("Safari/", "Safari"),
        ) if key in ua), None)
    system = next((name for key, name in (
        ("Android", "Android"), ("iPhone", "iPhone"), ("iPad", "iPad"), ("Windows", "Windows"),
        ("CrOS", "ChromeOS"), ("Macintosh", "Mac"), ("Linux", "Linux"),
    ) if key in ua), None)
    if browser and system:
        return f"{browser} on {system}"
    return browser or system or "Other device"
