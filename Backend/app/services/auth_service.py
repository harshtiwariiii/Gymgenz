import jwt
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app import models
from app.core.security import create_access_token, create_refresh_token, decode_token, login_limiter, token_is_current, verify_password
from app.repositories.domain import UserRepository


class AuthService:
    def __init__(self, db: Session):
        self.db = db
        self.users = UserRepository(db)

    def _tokens(self, user: models.User) -> dict:
        return {
            "access_token": create_access_token(user.id, user.token_version, {"role": user.role.name, "gym_id": user.gym_id}),
            "refresh_token": create_refresh_token(user.id, user.token_version),
        }

    def login(self, email: str, password: str, client_ip: str) -> dict:
        key = f"{client_ip}:{email.lower()}"
        if login_limiter.is_blocked(self.db, key):
            raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Too many failed logins. Try again in 15 minutes.")
        user = self.users.by_email(email)
        if not user or not user.is_active or not verify_password(password, user.password_hash):
            login_limiter.record_failure(self.db, key)
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
        login_limiter.reset(self.db, key)
        return self._tokens(user)

    def user_from_refresh(self, refresh_token: str | None) -> models.User:
        if not refresh_token:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")
        try:
            payload = decode_token(refresh_token, "refresh")
        except jwt.PyJWTError as exc:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token") from exc
        user = self.db.get(models.User, payload.get("sub"))
        if not user or not user.is_active or not token_is_current(payload, user.token_version):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session ended. Sign in again.")
        return user

    def refresh(self, refresh_token: str | None) -> dict:
        return self._tokens(self.user_from_refresh(refresh_token))

    def revoke(self, user: models.User) -> None:
        """End every session of this user: all tokens issued so far stop working."""
        user.token_version += 1
        self.db.commit()
