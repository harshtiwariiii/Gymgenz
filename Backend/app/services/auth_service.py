import jwt
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app import models
from app.core.security import create_access_token, create_refresh_token, decode_token, login_limiter, verify_password
from app.repositories.domain import UserRepository


class AuthService:
    def __init__(self, db: Session):
        self.db = db
        self.users = UserRepository(db)

    def _tokens(self, user: models.User) -> dict:
        return {
            "access_token": create_access_token(user.id, {"role": user.role.name, "gym_id": user.gym_id}),
            "refresh_token": create_refresh_token(user.id),
        }

    def login(self, email: str, password: str, client_ip: str) -> dict:
        key = f"{client_ip}:{email.lower()}"
        if login_limiter.is_blocked(key):
            raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Too many failed logins. Try again in 15 minutes.")
        user = self.users.by_email(email)
        if not user or not user.is_active or not verify_password(password, user.password_hash):
            login_limiter.record_failure(key)
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
        login_limiter.reset(key)
        return self._tokens(user)

    def refresh(self, refresh_token: str) -> dict:
        try:
            payload = decode_token(refresh_token, "refresh")
        except jwt.PyJWTError as exc:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token") from exc
        user = self.db.get(models.User, payload.get("sub"))
        if not user or not user.is_active:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Inactive user")
        return self._tokens(user)
