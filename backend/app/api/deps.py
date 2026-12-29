from typing import Annotated

from fastapi import Cookie, Depends, Header, HTTPException, Request, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.config import Settings, get_settings
from app.core.lockdown import load_lock_state, token_is_revoked
from app.core.security import SESSION_COOKIE_NAME, decode_access_token
from app.models.mappers import as_object_id, user_to_public
from app.models.schemas.auth import UserPublic
from app.repositories.users import UserRepository


def get_db(request: Request) -> AsyncIOMotorDatabase:
    return request.app.state.mongodb


def get_auth_token(
    authorization: Annotated[str | None, Header()] = None,
    session_cookie: Annotated[str | None, Cookie(alias=SESSION_COOKIE_NAME)] = None,
) -> str | None:
    if authorization and authorization.lower().startswith("bearer "):
        return authorization.split(" ", 1)[1]
    return session_cookie


async def get_current_user(
    token: Annotated[str | None, Depends(get_auth_token)],
    db: Annotated[AsyncIOMotorDatabase, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> UserPublic:
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication is required."
        )

    payload = decode_access_token(settings, token)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired session."
        )

    try:
        user_id = as_object_id(payload["sub"])
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid session user."
        ) from exc

    user = await UserRepository(db).find_by_id(user_id)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Session user no longer exists."
        )
    if user.get("status") != "active":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is inactive.")

    # An emergency lockdown globally revokes every session issued before it (the
    # kill switch sets sessionsInvalidBefore). A revoked token means "sign in again".
    if token_is_revoked(await load_lock_state(db), payload):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session has been revoked. Please sign in again.",
        )

    return user_to_public(user)


CurrentUser = Annotated[UserPublic, Depends(get_current_user)]


async def verify_admin_api_key(
    settings: Annotated[Settings, Depends(get_settings)],
    x_admin_key: Annotated[str | None, Header()] = None,
) -> None:
    """Bootstrap-only gate for creating the very first Super Admin account -
    reused near-verbatim from the reference app's admin-bootstrap pattern."""
    if not settings.admin_api_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Admin provisioning is not configured.",
        )
    if not x_admin_key or x_admin_key != settings.admin_api_key:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid admin key.")
