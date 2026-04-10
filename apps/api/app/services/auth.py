from __future__ import annotations

from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.models.auth import RefreshToken
from app.models.user import User
from app.schemas.auth import RegisterRequest
from app.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    new_refresh_secret,
    token_hash,
    verify_password,
)
from app.utils import utc_now


class AuthService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def _issue_tokens(self, user: User, *, user_agent: str | None = None, ip_address: str | None = None) -> dict:
        refresh_secret = new_refresh_secret()
        refresh = RefreshToken(
            user_id=user.id,
            token_hash=token_hash(refresh_secret),
            user_agent=user_agent,
            ip_address=ip_address,
            expires_at=utc_now() + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
        )
        self.db.add(refresh)
        self.db.commit()
        return {
            "access_token": create_access_token(user.id),
            "refresh_token": create_refresh_token(user.id, refresh_secret),
            "token_type": "bearer",
            "user": user,
        }

    def register(self, payload: RegisterRequest, *, user_agent: str | None = None, ip_address: str | None = None) -> dict:
        existing = self.db.scalar(select(User).where(User.email == payload.email.lower()))
        if existing:
            raise ValueError("Email already registered")

        user = User(email=payload.email.lower(), full_name=payload.full_name, password_hash=hash_password(payload.password))
        self.db.add(user)
        self.db.commit()
        self.db.refresh(user)
        return self._issue_tokens(user, user_agent=user_agent, ip_address=ip_address)

    def login(self, email: str, password: str, *, user_agent: str | None = None, ip_address: str | None = None) -> dict:
        user = self.db.scalar(select(User).where(User.email == email.lower()))
        if not user or not user.password_hash or not verify_password(password, user.password_hash):
            raise ValueError("Invalid email or password")
        return self._issue_tokens(user, user_agent=user_agent, ip_address=ip_address)

    def rotate_refresh_token(self, refresh_token: str, *, user_agent: str | None = None, ip_address: str | None = None) -> dict:
        payload = decode_token(refresh_token)
        if not payload or payload.get("type") != "refresh":
            raise ValueError("Invalid refresh token")

        secret = payload.get("jti")
        user_id = payload.get("sub")
        if not secret or not user_id:
            raise ValueError("Invalid refresh token")

        stored = self.db.scalar(select(RefreshToken).where(RefreshToken.token_hash == token_hash(secret)))
        if not stored or stored.revoked_at is not None or stored.expires_at <= utc_now():
            raise ValueError("Refresh token expired or revoked")

        user = self.db.get(User, user_id)
        if not user:
            raise ValueError("User not found")

        new_secret = new_refresh_secret()
        stored.revoked_at = utc_now()
        stored.replaced_by_token_hash = token_hash(new_secret)
        replacement = RefreshToken(
            user_id=user.id,
            token_hash=token_hash(new_secret),
            user_agent=user_agent,
            ip_address=ip_address,
            expires_at=utc_now() + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
        )
        self.db.add(replacement)
        self.db.commit()
        return {
            "access_token": create_access_token(user.id),
            "refresh_token": create_refresh_token(user.id, new_secret),
            "token_type": "bearer",
            "user": user,
        }

    def logout(self, refresh_token: str) -> None:
        payload = decode_token(refresh_token)
        if not payload or payload.get("type") != "refresh":
            return
        secret = payload.get("jti")
        if not secret:
            return
        stored = self.db.scalar(select(RefreshToken).where(RefreshToken.token_hash == token_hash(secret)))
        if stored and stored.revoked_at is None:
            stored.revoked_at = utc_now()
            self.db.commit()

