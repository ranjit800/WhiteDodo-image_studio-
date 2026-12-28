from datetime import UTC, datetime

import pytest
from fastapi import HTTPException

from app.api.permissions import require_permission, require_role
from app.models.schemas.auth import UserPublic


def _user(role: str) -> UserPublic:
    now = datetime.now(UTC)
    return UserPublic(
        id="507f1f77bcf86cd799439011",
        email="user@example.com",
        name="Test User",
        role=role,
        createdAt=now,
        updatedAt=now,
    )


async def test_require_permission_allows_the_correct_role():
    check = require_permission("project.create").dependency
    user = _user("team_leader")

    result = await check(user)

    assert result is user


async def test_require_permission_denies_the_wrong_role():
    check = require_permission("project.create").dependency
    user = _user("employee")

    with pytest.raises(HTTPException) as exc_info:
        await check(user)

    assert exc_info.value.status_code == 403


async def test_require_permission_rejects_unknown_action():
    check = require_permission("not_a_real_action").dependency

    with pytest.raises(RuntimeError):
        await check(_user("super_admin"))


async def test_require_role_allows_any_listed_role():
    check = require_role("qc", "super_admin").dependency

    assert await check(_user("qc")) is not None
    with pytest.raises(HTTPException):
        await check(_user("team_leader"))
