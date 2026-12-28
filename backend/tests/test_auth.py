import pytest
from fastapi import HTTPException, Response

from app.api.routes.auth import login, me
from app.core.config import Settings
from app.core.security import SESSION_COOKIE_NAME, hash_password
from app.models.collections import USERS
from app.models.mappers import user_to_public
from app.models.schemas.auth import LoginRequest
from tests.fakes import FakeCollection


def _settings() -> Settings:
    return Settings(
        mongodb_uri="mongodb://localhost:27017",
        jwt_secret_key="x" * 32,
        cloudflare_r2_endpoint_url="https://example.r2.cloudflarestorage.com",
        cloudflare_r2_access_key_id="key",
        cloudflare_r2_secret_access_key="secret",
        cloudflare_r2_persistent_bucket="persistent",
        cloudflare_r2_ephemeral_bucket="ephemeral",
    )


def _user_document(*, password: str, role: str = "team_leader", status: str = "active") -> dict:
    from datetime import UTC, datetime

    from bson import ObjectId

    now = datetime.now(UTC)
    return {
        "_id": ObjectId(),
        "email": "leader@example.com",
        "name": "Leader",
        "passwordHash": hash_password(password),
        "role": role,
        "status": status,
        "mustChangePassword": False,
        "createdBy": None,
        "createdAt": now,
        "updatedAt": now,
    }


async def test_login_success_sets_session_cookie():
    document = _user_document(password="correct-horse-battery")
    db = {USERS: FakeCollection([document])}
    settings = _settings()
    response = Response()

    result = await login(
        LoginRequest(email="leader@example.com", password="correct-horse-battery"),
        response,
        db,
        settings,
    )

    assert result.user.email == "leader@example.com"
    assert result.user.role == "team_leader"
    assert any(SESSION_COOKIE_NAME in header for header in response.headers.getlist("set-cookie"))


async def test_login_rejects_wrong_password():
    document = _user_document(password="correct-horse-battery")
    db = {USERS: FakeCollection([document])}

    with pytest.raises(HTTPException) as exc_info:
        await login(
            LoginRequest(email="leader@example.com", password="wrong-password"),
            Response(),
            db,
            _settings(),
        )

    assert exc_info.value.status_code == 401


async def test_login_rejects_inactive_account():
    document = _user_document(password="correct-horse-battery", status="inactive")
    db = {USERS: FakeCollection([document])}

    with pytest.raises(HTTPException) as exc_info:
        await login(
            LoginRequest(email="leader@example.com", password="correct-horse-battery"),
            Response(),
            db,
            _settings(),
        )

    assert exc_info.value.status_code == 403


async def test_me_is_a_passthrough_of_the_current_user():
    document = _user_document(password="correct-horse-battery")
    public = user_to_public(document)

    result = await me(public)

    assert result.user is public


async def test_a_tutorial_is_remembered_once_for_the_account():
    from app.api.routes.auth import mark_tutorial_seen

    document = _user_document(password="correct-horse-battery")
    user = user_to_public(document)
    assert user.seenTutorials == []
    db = {USERS: FakeCollection([document])}

    first = await mark_tutorial_seen("lot_setups_team_leader", db, user)
    again = await mark_tutorial_seen("lot_setups_team_leader", db, user)

    assert first.user.seenTutorials == ["lot_setups_team_leader"]
    assert again.user.seenTutorials == ["lot_setups_team_leader"]
    assert db[USERS].documents[0]["seenTutorials"] == ["lot_setups_team_leader"]


def test_only_known_tutorials_can_be_marked_seen():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from app.api.deps import get_current_user, get_db
    from app.api.routes.auth import router

    document = _user_document(password="correct-horse-battery", role="employee")
    db = {USERS: FakeCollection([document])}
    app = FastAPI()
    app.include_router(router, prefix="/api/auth")
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_current_user] = lambda: user_to_public(document)
    client = TestClient(app)

    assert client.post("/api/auth/me/tutorials/whatever/seen").status_code == 422
    response = client.post("/api/auth/me/tutorials/lot_setups_employee/seen")
    assert response.status_code == 200
    assert response.json()["user"]["seenTutorials"] == ["lot_setups_employee"]
