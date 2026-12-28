import hashlib
from datetime import UTC, datetime, timedelta
from typing import Any

import bcrypt
import jwt
from fastapi import Response

from app.core.config import Settings

SESSION_COOKIE_NAME = "sku_platform_session"


def hash_password(password: str) -> str:
    return bcrypt.hashpw(_password_digest(password), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str | None) -> bool:
    if not password_hash:
        return False
    return bcrypt.checkpw(_password_digest(password), password_hash.encode("utf-8"))


def _password_digest(password: str) -> bytes:
    # SHA-256 the password first so bcrypt (which silently truncates input past 72
    # bytes) always hashes a fixed-length digest instead of the raw password.
    return hashlib.sha256(password.encode("utf-8")).digest()


def create_access_token(settings: Settings, *, subject: str, email: str, role: str) -> str:
    issued_at = datetime.now(UTC)
    expires_at = issued_at + timedelta(minutes=settings.access_token_expire_minutes)
    payload: dict[str, Any] = {
        "sub": subject,
        "email": email,
        "role": role,
        "iat": int(issued_at.timestamp()),
        "exp": int(expires_at.timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(settings: Settings, token: str) -> dict[str, Any] | None:
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
            options={"require": ["sub", "exp"]},
        )
    except jwt.PyJWTError:
        return None

    if not isinstance(payload.get("sub"), str):
        return None
    return payload


def set_session_cookie(
    response: Response,
    settings: Settings,
    *,
    user_id: str,
    email: str,
    role: str,
) -> None:
    token = create_access_token(settings, subject=user_id, email=email, role=role)
    response.set_cookie(
        SESSION_COOKIE_NAME,
        token,
        httponly=True,
        secure=settings.secure_cookies,
        # If the frontend and backend end up on different sites in a deployed
        # environment, the session cookie must be SameSite=None (requires
        # Secure=True, already true whenever secure_cookies is) to be sent on
        # cross-site fetch() calls. Local dev keeps Lax since it's same-site.
        samesite="none" if settings.secure_cookies else "lax",
        max_age=settings.access_token_expire_minutes * 60,
        path="/",
    )


def clear_session_cookie(response: Response, settings: Settings) -> None:
    response.delete_cookie(
        SESSION_COOKIE_NAME,
        path="/",
        secure=settings.secure_cookies,
        httponly=True,
        samesite="none" if settings.secure_cookies else "lax",
    )
