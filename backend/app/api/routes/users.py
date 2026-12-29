import secrets
from typing import Annotated

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.api.deps import get_db, verify_admin_api_key
from app.api.permissions import require_permission
from app.core.security import hash_password
from app.models.mappers import signup_request_to_public, user_to_public
from app.models.schemas.auth import (
    AcceptSignupRequest,
    BootstrapSuperAdminRequest,
    CreateUserRequest,
    CreateUserResponse,
    ResetPasswordRequest,
    SetUserStatusRequest,
    SignupRequestsResponse,
    UpdateUserRequest,
    UserListResponse,
    UserResponse,
)
from app.repositories.audit_logs import AuditLogRepository
from app.repositories.signup_requests import SignupRequestRepository
from app.repositories.users import UserRepository
from app.services.signup import accept_request, reject_request

router = APIRouter()


@router.post(
    "/bootstrap-super-admin",
    response_model=CreateUserResponse,
    status_code=201,
    dependencies=[Depends(verify_admin_api_key)],
)
async def bootstrap_super_admin(
    payload: BootstrapSuperAdminRequest,
    db: Annotated[AsyncIOMotorDatabase, Depends(get_db)],
) -> CreateUserResponse:
    """One-time bootstrap for the very first Super Admin - gated by X-Admin-Key
    (verify_admin_api_key), not a logged-in session, mirroring the reference app's
    admin-bootstrap pattern."""
    users = UserRepository(db)
    if await users.find_by_email(payload.email):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already in use.")
    document = await users.create(
        email=payload.email,
        name=payload.name,
        password_hash=hash_password(payload.password),
        role="super_admin",
        created_by=None,
    )
    return CreateUserResponse(user=user_to_public(document), initialPassword=payload.password)


@router.get("", response_model=UserListResponse)
async def list_users(
    db: Annotated[AsyncIOMotorDatabase, Depends(get_db)],
    _user=require_permission("user.manage"),
) -> UserListResponse:
    documents = await UserRepository(db).list_all()
    return UserListResponse(users=[user_to_public(d) for d in documents])


@router.get("/signup-requests", response_model=SignupRequestsResponse)
async def list_signup_requests(
    db: Annotated[AsyncIOMotorDatabase, Depends(get_db)],
    _user=require_permission("user.manage"),
) -> SignupRequestsResponse:
    """Who is waiting for an account, oldest first."""
    documents = await SignupRequestRepository(db).list_pending()
    return SignupRequestsResponse(requests=[signup_request_to_public(d) for d in documents])


@router.post("/signup-requests/{request_id}/accept", response_model=UserResponse)
async def accept_signup_request(
    request_id: str,
    payload: AcceptSignupRequest,
    db: Annotated[AsyncIOMotorDatabase, Depends(get_db)],
    current_user=require_permission("user.manage"),
) -> UserResponse:
    """Grant the account, with the role chosen here and the password they applied with."""
    document = await accept_request(
        db, request_id, role=payload.role, accepted_by=ObjectId(current_user.id)
    )
    await AuditLogRepository(db).record(
        user_id=ObjectId(current_user.id),
        user_role=current_user.role,
        action="user.signup_accepted",
        entity_type="user",
        entity_id=document["_id"],
        new_value={"email": document["email"], "role": payload.role, "requestId": request_id},
    )
    return UserResponse(user=user_to_public(document))


@router.post("/signup-requests/{request_id}/reject")
async def reject_signup_request(
    request_id: str,
    db: Annotated[AsyncIOMotorDatabase, Depends(get_db)],
    current_user=require_permission("user.manage"),
) -> dict:
    document = await reject_request(db, request_id, rejected_by=ObjectId(current_user.id))
    await AuditLogRepository(db).record(
        user_id=ObjectId(current_user.id),
        user_role=current_user.role,
        action="user.signup_rejected",
        entity_type="signup_request",
        entity_id=document["_id"],
        new_value={"email": document["email"], "requestId": request_id},
    )
    return {"ok": True}


@router.post("", response_model=CreateUserResponse, status_code=201)
async def create_user(
    payload: CreateUserRequest,
    db: Annotated[AsyncIOMotorDatabase, Depends(get_db)],
    current_user=require_permission("user.manage"),
) -> CreateUserResponse:
    users = UserRepository(db)
    if await users.find_by_email(payload.email):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already in use.")
    if payload.role == "super_admin":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Use the bootstrap endpoint to create a Super Admin.",
        )
    document = await users.create(
        email=payload.email,
        name=payload.name,
        password_hash=hash_password(payload.password),
        role=payload.role,
        created_by=ObjectId(current_user.id),
        must_change_password=True,
    )
    await AuditLogRepository(db).record(
        user_id=ObjectId(current_user.id),
        user_role=current_user.role,
        action="user.created",
        entity_type="user",
        entity_id=document["_id"],
        new_value={"email": payload.email, "role": payload.role},
    )
    return CreateUserResponse(user=user_to_public(document), initialPassword=payload.password)


@router.post("/{user_id}/status", response_model=UserResponse)
async def set_user_status(
    user_id: str,
    payload: SetUserStatusRequest,
    db: Annotated[AsyncIOMotorDatabase, Depends(get_db)],
    current_user=require_permission("user.manage"),
) -> UserResponse:
    updated = await UserRepository(db).set_status(ObjectId(user_id), payload.status)
    if not updated:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    await AuditLogRepository(db).record(
        user_id=ObjectId(current_user.id),
        user_role=current_user.role,
        action="user.status_changed",
        entity_type="user",
        entity_id=ObjectId(user_id),
        new_value={"status": payload.status},
    )
    return UserResponse(user=user_to_public(updated))


@router.patch("/{user_id}", response_model=UserResponse)
async def update_user(
    user_id: str,
    payload: UpdateUserRequest,
    db: Annotated[AsyncIOMotorDatabase, Depends(get_db)],
    current_user=require_permission("user.manage"),
) -> UserResponse:
    users = UserRepository(db)
    target = await users.find_by_id(ObjectId(user_id))
    if not target:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    if target["role"] == "super_admin":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Super Admin accounts cannot be edited here.",
        )
    if payload.role == "super_admin":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Use the bootstrap endpoint to create a Super Admin.",
        )
    if payload.email is not None:
        existing = await users.find_by_email(payload.email)
        if existing and str(existing["_id"]) != user_id:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT, detail="Email already in use."
            )
    updated = await users.update(
        ObjectId(user_id), name=payload.name, email=payload.email, role=payload.role
    )
    await AuditLogRepository(db).record(
        user_id=ObjectId(current_user.id),
        user_role=current_user.role,
        action="user.updated",
        entity_type="user",
        entity_id=ObjectId(user_id),
        new_value=payload.model_dump(exclude_none=True),
    )
    return UserResponse(user=user_to_public(updated))


@router.post("/{user_id}/reset-password", response_model=CreateUserResponse)
async def reset_password(
    user_id: str,
    db: Annotated[AsyncIOMotorDatabase, Depends(get_db)],
    current_user=require_permission("user.manage"),
    payload: ResetPasswordRequest | None = None,
) -> CreateUserResponse:
    users = UserRepository(db)
    target = await users.find_by_id(ObjectId(user_id))
    if not target:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    if target["role"] == "super_admin":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Super Admin accounts cannot be edited here.",
        )
    new_password = payload.password if payload else secrets.token_urlsafe(9)
    await users.set_password_hash(
        ObjectId(user_id), hash_password(new_password), must_change_password=True
    )
    await AuditLogRepository(db).record(
        user_id=ObjectId(current_user.id),
        user_role=current_user.role,
        action="user.password_reset",
        entity_type="user",
        entity_id=ObjectId(user_id),
        new_value={},
    )
    refreshed = await users.find_by_id(ObjectId(user_id))
    return CreateUserResponse(user=user_to_public(refreshed), initialPassword=new_password)
