import hashlib
import hmac
import os
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import LoginFailure

settings = get_settings()

# Hashes made before iterations were stored in the hash used this many.
LEGACY_ITERATIONS = 120_000


def hash_password(password: str, salt: str | None = None, iterations: int | None = None) -> str:
    """pbkdf2_sha256$<iterations>$<salt>$<hex digest>"""
    salt = salt or os.urandom(16).hex()
    iterations = iterations or settings.password_hash_iterations
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), iterations).hex()
    return f"pbkdf2_sha256${iterations}${salt}${digest}"


def _parse(encoded: str) -> tuple[int, str, str] | None:
    parts = encoded.split("$")
    if len(parts) == 4 and parts[0] == "pbkdf2_sha256" and parts[1].isdigit():
        return int(parts[1]), parts[2], parts[3]
    if len(parts) == 3 and parts[0] == "pbkdf2_sha256":
        return LEGACY_ITERATIONS, parts[1], parts[2]
    return None


def verify_password(password: str, encoded: str) -> bool:
    parsed = _parse(encoded)
    if not parsed:
        return False
    iterations, salt, digest = parsed
    candidate = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), iterations).hex()
    return hmac.compare_digest(candidate, digest)


def needs_rehash(encoded: str) -> bool:
    """True for hashes made with fewer iterations than today's setting (re-hashed at next login)."""
    parsed = _parse(encoded)
    return parsed is None or parsed[0] < settings.password_hash_iterations


_DUMMY_HASH: str | None = None


def burn_password_check(password: str) -> None:
    """Spend the same time as a real check, so a login for an unknown email isn't
    faster than one for a real email (which would reveal who has an account)."""
    global _DUMMY_HASH
    if _DUMMY_HASH is None:
        _DUMMY_HASH = hash_password(secrets.token_hex(16))
    verify_password(password, _DUMMY_HASH)


def _encode(subject: str, token_type: str, lifetime: timedelta, version: int, extra: dict[str, Any] | None = None) -> str:
    payload: dict[str, Any] = {"sub": subject, "type": token_type, "ver": version, "exp": datetime.now(UTC) + lifetime}
    if extra:
        payload.update(extra)
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def create_access_token(subject: str, version: int = 0, extra: dict[str, Any] | None = None) -> str:
    return _encode(subject, "access", timedelta(minutes=settings.access_token_expire_minutes), version, extra)


def create_refresh_token(subject: str, version: int = 0, jti: str | None = None) -> str:
    """jti names the refresh session row; a refresh token works once (see AuthService.refresh)."""
    return _encode(subject, "refresh", timedelta(days=settings.refresh_token_expire_days), version, {"jti": jti} if jti else None)


def decode_token(token: str, expected_type: str = "access") -> dict[str, Any]:
    payload = jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
    if payload.get("type") != expected_type:
        raise jwt.InvalidTokenError("wrong token type")
    return payload


def token_is_current(payload: dict[str, Any], user_version: int) -> bool:
    """A token stops working once the user logs out or their password is reset."""
    return payload.get("ver", 0) == user_version


def hash_reset_token(token: str) -> str:
    """Reset tokens are stored hashed: a database leak can't be used to reset passwords."""
    return hashlib.sha256(token.encode()).hexdigest()


class LoginRateLimiter:
    """Counts failed logins per key inside a sliding window.

    Three keys per attempt, each with its own limit:
      pair:<ip>:<email>  stops one person guessing one password
      email:<email>      stops many IPs guessing one account
      ip:<ip>            stops one IP trying many accounts
    The counts live in the login_failures table, so the limit holds across API
    replicas and restarts. The daily job deletes rows older than a day.
    """

    def __init__(self, max_attempts: int, window_seconds: int, max_per_email: int | None = None, max_per_ip: int | None = None) -> None:
        self.max_attempts = max_attempts
        self.window_seconds = window_seconds
        self.max_per_email = max_per_email or max_attempts * 4
        self.max_per_ip = max_per_ip or max_attempts * 10

    def _since(self) -> datetime:
        return datetime.now(UTC) - timedelta(seconds=self.window_seconds)

    @staticmethod
    def keys(ip: str, email: str) -> dict[str, str]:
        email = email.lower()
        return {"pair": f"pair:{ip}:{email}", "email": f"email:{email}", "ip": f"ip:{ip}"}

    def _count(self, db: Session, key: str) -> int:
        stmt = select(func.count()).select_from(LoginFailure).where(LoginFailure.key == key, LoginFailure.failed_at >= self._since())
        return int(db.scalar(stmt) or 0)

    def is_blocked(self, db: Session, key: str, limit: int | None = None) -> bool:
        return self._count(db, key) >= (limit or self.max_attempts)

    def login_blocked(self, db: Session, ip: str, email: str) -> bool:
        k = self.keys(ip, email)
        return (
            self._count(db, k["pair"]) >= self.max_attempts
            or self._count(db, k["email"]) >= self.max_per_email
            or self._count(db, k["ip"]) >= self.max_per_ip
        )

    def record_failure(self, db: Session, key: str) -> None:
        db.add(LoginFailure(key=key, failed_at=datetime.now(UTC)))
        db.commit()

    def record_login_failure(self, db: Session, ip: str, email: str) -> None:
        now = datetime.now(UTC)
        db.add_all([LoginFailure(key=k, failed_at=now) for k in self.keys(ip, email).values()])
        db.commit()

    def reset(self, db: Session, key: str | None = None) -> None:
        stmt = delete(LoginFailure) if key is None else delete(LoginFailure).where(LoginFailure.key == key)
        db.execute(stmt)
        db.commit()

    def login_succeeded(self, db: Session, ip: str, email: str) -> None:
        """Clears this person's own counter only; the per-email and per-IP counts keep running."""
        self.reset(db, self.keys(ip, email)["pair"])

    def purge_older_than(self, db: Session, days: int = 1) -> int:
        result = db.execute(delete(LoginFailure).where(LoginFailure.failed_at < datetime.now(UTC) - timedelta(days=days)))
        db.commit()
        return result.rowcount or 0


login_limiter = LoginRateLimiter(settings.login_max_attempts, settings.login_window_seconds, settings.login_max_per_email, settings.login_max_per_ip)
