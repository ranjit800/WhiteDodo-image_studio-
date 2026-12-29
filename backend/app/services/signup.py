"""Applying for an account from the login page.

An applicant isn't a user until the Super Admin accepts them: a request lives in its own
collection, so sessions, employee pickers, analytics and QC pools never see it. Accepting
turns it into a normal account with the password the applicant chose. Email addresses
aren't verified (the app sends no email), so the Super Admin's check is what protects it.

This is the one public form that writes, so it gives nothing away: every submission gets
the same answer, whether or not the email has an account or a waiting request, and only
the right password reveals where a request stands. There's no per-visitor limit, because
the server can't rely on seeing real addresses behind the proxy; the limits are app-wide
and checked before the costly password hash.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from typing import Any

from bson import ObjectId
from fastapi import HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase
from pymongo.errors import DuplicateKeyError

from app.core.config import Settings
from app.core.security import hash_password, verify_password
from app.models.schemas.common import Role
from app.repositories.notifications import NotificationRepository
from app.repositories.signup_requests import SignupRequestRepository
from app.repositories.users import UserRepository

ALREADY_HANDLED = "This request was already handled."


async def _notify_super_admins(db: AsyncIOMotorDatabase, request: dict[str, Any]) -> None:
    notifications = NotificationRepository(db)
    for admin in await UserRepository(db).list_by_role("super_admin"):
        if admin.get("status") == "active":
            await notifications.create(
                user_id=admin["_id"],
                type="signup_request",
                title="New access request",
                body=f"{request['name']} ({request['email']}) asked for access.",
                related_entity={"type": "signup_request", "id": str(request["_id"])},
            )


async def submit_request(
    db: AsyncIOMotorDatabase, settings: Settings, *, name: str, email: str, password: str
) -> None:
    """Queue a request. Returns the same way for an email that already has an account or
    a waiting request, and changes nothing for either."""
    if not settings.signup_enabled:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sign-ups are closed.")
    requests = SignupRequestRepository(db)
    hour_ago = datetime.now(UTC) - timedelta(hours=1)
    if (
        await requests.count_since(hour_ago) >= settings.signup_requests_per_hour
        or await requests.count_pending() >= settings.signup_max_pending
    ):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many requests right now. Please try again later.",
        )
    # Before the lookups, so the answer takes as long whatever the email turns out to be.
    password_hash = await asyncio.to_thread(hash_password, password)
    if await UserRepository(db).find_by_email(email):
        return
    existing = await requests.find_by_email(email)
    if existing and existing.get("status") == "pending":
        return
    try:
        request = (
            await requests.reapply(existing["_id"], name=name, password_hash=password_hash)
            if existing
            else await requests.create(email=email, name=name, password_hash=password_hash)
        )
    except DuplicateKeyError:
        return
    if request:
        await _notify_super_admins(db, request)


async def refuse_applicant(db: AsyncIOMotorDatabase, email: str, password: str) -> None:
    """For a sign-in with no account: someone who applied, and only with the password they
    applied with, hears where the request stands. Anyone else falls through to the usual
    answer, so nobody learns that an email applied."""
    request = await SignupRequestRepository(db).find_by_email(email)
    if not request or not verify_password(password, request.get("passwordHash")):
        return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail=(
            "Your request was not approved. You can apply again."
            if request.get("status") == "rejected"
            else "Your request is waiting for approval."
        ),
    )


def _request_id(request_id: str) -> ObjectId:
    if not ObjectId.is_valid(request_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Request not found.")
    return ObjectId(request_id)


async def accept_request(
    db: AsyncIOMotorDatabase, request_id: str, *, role: Role, accepted_by: ObjectId
) -> dict[str, Any]:
    """Turn a waiting request into an account. `users` has no unique email index, so the
    account is made only after this caller alone has claimed the request."""
    requests = SignupRequestRepository(db)
    request = await requests.find_by_id(_request_id(request_id))
    if not request or request.get("status") != "pending":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=ALREADY_HANDLED)
    users = UserRepository(db)
    if await users.find_by_email(request["email"]):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )
    claimed = await requests.claim_pending(request["_id"])
    if not claimed:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=ALREADY_HANDLED)
    return await users.create(
        email=claimed["email"],
        name=claimed["name"],
        password_hash=claimed["passwordHash"],
        role=role,
        created_by=accepted_by,
    )


async def reject_request(
    db: AsyncIOMotorDatabase, request_id: str, *, rejected_by: ObjectId
) -> dict[str, Any]:
    rejected = await SignupRequestRepository(db).reject(
        _request_id(request_id), rejected_by=rejected_by
    )
    if not rejected:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=ALREADY_HANDLED)
    return rejected
