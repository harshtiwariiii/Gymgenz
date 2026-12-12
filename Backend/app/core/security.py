import hashlib
import hmac
import os
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import LoginFailure

settings = get_settings()


def hash_password(password: str, salt: str | None = None) -> str:
    salt = salt or os.urandom(16).hex()
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 120_000).hex()
    return f"pbkdf2_sha256${salt}${digest}"


def verify_password(password: str, encoded: str) -> bool:
    try:
        _, salt, digest = encoded.split("$", 2)
    except ValueError:
        return False
    candidate = hash_password(password, salt).split("$", 2)[2]
    return hmac.compare_digest(candidate, digest)


def _encode(subject: str, token_type: str, lifetime: timedelta, version: int, extra: dict[str, Any] | None = None) -> str:
    payload: dict[str, Any] = {"sub": subject, "type": token_type, "ver": version, "exp": datetime.now(UTC) + lifetime}
    if extra:
        payload.update(extra)
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def create_access_token(subject: str, version: int = 0, extra: dict[str, Any] | None = None) -> str:
    return _encode(subject, "access", timedelta(minutes=settings.access_token_expire_minutes), version, extra)


def create_refresh_token(subject: str, version: int = 0) -> str:
    return _encode(subject, "refresh", timedelta(days=settings.refresh_token_expire_days), version)


def decode_token(token: str, expected_type: str = "access") -> dict[str, Any]:
    payload = jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
    if payload.get("type") != expected_type:
        raise jwt.InvalidTokenError("wrong token type")
    return payload


def token_is_current(payload: dict[str, Any], user_version: int) -> bool:
    """A token stops working once the user logs out or their password is reset."""
    return payload.get("ver", 0) == user_version


class LoginRateLimiter:
    """Counts failed logins per key inside a sliding window.

    The counts live in the login_failures table, so the limit holds across API
    replicas and restarts. The daily job deletes rows older than a day.
    """

    def __init__(self, max_attempts: int, window_seconds: int) -> None:
        self.max_attempts = max_attempts
        self.window_seconds = window_seconds

    def _since(self) -> datetime:
        return datetime.now(UTC) - timedelta(seconds=self.window_seconds)

    def is_blocked(self, db: Session, key: str) -> bool:
        stmt = select(func.count()).select_from(LoginFailure).where(LoginFailure.key == key, LoginFailure.failed_at >= self._since())
        return int(db.scalar(stmt) or 0) >= self.max_attempts

    def record_failure(self, db: Session, key: str) -> None:
        db.add(LoginFailure(key=key, failed_at=datetime.now(UTC)))
        db.commit()

    def reset(self, db: Session, key: str | None = None) -> None:
        stmt = delete(LoginFailure) if key is None else delete(LoginFailure).where(LoginFailure.key == key)
        db.execute(stmt)
        db.commit()

    def purge_older_than(self, db: Session, days: int = 1) -> int:
        result = db.execute(delete(LoginFailure).where(LoginFailure.failed_at < datetime.now(UTC) - timedelta(days=days)))
        db.commit()
        return result.rowcount or 0


login_limiter = LoginRateLimiter(settings.login_max_attempts, settings.login_window_seconds)
