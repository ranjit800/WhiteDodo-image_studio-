from typing import Annotated

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Response, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.api.deps import CurrentUser, get_db
from app.core.config import Settings, get_settings
from app.core.lockdown import load_lock_state
from app.core.security import clear_session_cookie, set_session_cookie, verify_password
from app.models.mappers import user_to_public
from app.models.schemas.auth import (
    AuthResponse,
    LoginRequest,
    SignupRequest,
    SignupResponse,
    TutorialKey,
)
from app.repositories.users import UserRepository
from app.services.signup import refuse_applicant, submit_request

router = APIRouter()

# Every account is still the Super Admin's to grant (app/api/routes/users.py): /signup only
# asks for one, and nobody can sign in until that request is accepted.


@router.post("/signup", response_model=SignupResponse, status_code=status.HTTP_202_ACCEPTED)
async def signup(
    payload: SignupRequest,
    db: Annotated[AsyncIOMotorDatabase, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> SignupResponse:
    await submit_request(
        db, settings, name=payload.name, email=payload.email, password=payload.password
    )
    return SignupResponse()


@router.post("/login", response_model=AuthResponse)
async def login(
    payload: LoginRequest,
    response: Response,
    db: Annotated[AsyncIOMotorDatabase, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> AuthResponse:
    user = await UserRepository(db).find_by_email(payload.email)
    if not user:
        await refuse_applicant(db, payload.email, payload.password)
    if not user or not verify_password(payload.password, user.get("passwordHash")):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password."
        )
    if user.get("status") != "active":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is inactive.")

    public = user_to_public(user)

    # During an emergency lockdown, only a Super Admin may sign in - that is the
    # recovery path back in (to unlock). Everyone else is turned away with 503.
    lock_state = await load_lock_state(db)
    if (lock_state["locked"] or lock_state["loginsDisabled"]) and public.role != "super_admin":
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Service is temporarily locked.",
        )

    set_session_cookie(response, settings, user_id=public.id, email=public.email, role=public.role)
    return AuthResponse(user=public)


@router.post("/logout")
async def logout(response: Response, settings: Annotated[Settings, Depends(get_settings)]) -> dict:
    clear_session_cookie(response, settings)
    return {"ok": True}


@router.get("/me", response_model=AuthResponse)
async def me(user: CurrentUser) -> AuthResponse:
    return AuthResponse(user=user)


@router.post("/me/tutorials/{tutorial}/seen", response_model=AuthResponse)
async def mark_tutorial_seen(
    tutorial: TutorialKey,
    db: Annotated[AsyncIOMotorDatabase, Depends(get_db)],
    user: CurrentUser,
) -> AuthResponse:
    """A one-time tutorial the user finished or skipped: it never opens by itself again,
    on any browser."""
    document = await UserRepository(db).mark_tutorial_seen(ObjectId(user.id), tutorial)
    if not document:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    return AuthResponse(user=user_to_public(document))
