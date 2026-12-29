from datetime import UTC, datetime

import pytest
from bson import ObjectId
from fastapi import HTTPException

from app.api.routes.users import reset_password, update_user
from app.core.security import hash_password
from app.models.collections import AUDIT_LOGS, USERS
from app.models.mappers import user_to_public
from app.models.schemas.auth import ResetPasswordRequest, UpdateUserRequest
from tests.fakes import FakeCollection


def _user_document(*, role: str = "employee", email: str = "worker@example.com") -> dict:
    now = datetime.now(UTC)
    return {
        "_id": ObjectId(),
        "email": email,
        "name": "Worker",
        "passwordHash": hash_password("correct-horse-battery"),
        "role": role,
        "status": "active",
        "mustChangePassword": False,
        "createdBy": None,
        "createdAt": now,
        "updatedAt": now,
    }


def _admin_current_user() -> object:
    return user_to_public(_user_document(role="super_admin", email="admin@example.com"))


async def test_update_user_changes_name_email_role():
    target = _user_document()
    db = {USERS: FakeCollection([target]), AUDIT_LOGS: FakeCollection([])}

    result = await update_user(
        str(target["_id"]),
        UpdateUserRequest(name="New Name", email="new@example.com", role="qc"),
        db,
        _admin_current_user(),
    )

    assert result.user.name == "New Name"
    assert result.user.email == "new@example.com"
    assert result.user.role == "qc"


async def test_update_user_rejects_editing_a_super_admin():
    target = _user_document(role="super_admin", email="other-admin@example.com")
    db = {USERS: FakeCollection([target])}

    with pytest.raises(HTTPException) as exc_info:
        await update_user(
            str(target["_id"]), UpdateUserRequest(name="New Name"), db, _admin_current_user()
        )

    assert exc_info.value.status_code == 400


async def test_update_user_rejects_promoting_to_super_admin():
    target = _user_document()
    db = {USERS: FakeCollection([target])}

    with pytest.raises(HTTPException) as exc_info:
        await update_user(
            str(target["_id"]), UpdateUserRequest(role="super_admin"), db, _admin_current_user()
        )

    assert exc_info.value.status_code == 400


async def test_update_user_rejects_duplicate_email():
    target = _user_document(email="worker@example.com")
    other = _user_document(email="taken@example.com")
    db = {USERS: FakeCollection([target, other])}

    with pytest.raises(HTTPException) as exc_info:
        await update_user(
            str(target["_id"]),
            UpdateUserRequest(email="taken@example.com"),
            db,
            _admin_current_user(),
        )

    assert exc_info.value.status_code == 409


async def test_reset_password_rejects_a_super_admin_target():
    target = _user_document(role="super_admin", email="other-admin@example.com")
    db = {USERS: FakeCollection([target])}

    with pytest.raises(HTTPException) as exc_info:
        await reset_password(str(target["_id"]), db, _admin_current_user(), None)

    assert exc_info.value.status_code == 400


async def test_reset_password_uses_provided_password():
    target = _user_document()
    db = {USERS: FakeCollection([target]), AUDIT_LOGS: FakeCollection([])}

    result = await reset_password(
        str(target["_id"]), db, _admin_current_user(), ResetPasswordRequest(password="specific123")
    )

    assert result.initialPassword == "specific123"
    assert result.user.mustChangePassword is True
