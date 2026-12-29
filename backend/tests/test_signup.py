"""Applying for an account from the login page; the Super Admin accepts or rejects."""

import json
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
from bson import ObjectId
from fastapi import FastAPI, HTTPException, Response
from fastapi.testclient import TestClient
from pydantic import ValidationError
from pymongo.errors import DuplicateKeyError

from app.api.deps import get_current_user, get_db
from app.api.routes import auth as auth_routes
from app.api.routes import tasks as task_routes
from app.api.routes import users as user_routes
from app.core.config import get_settings
from app.core.security import SESSION_COOKIE_NAME, hash_password, verify_password
from app.db.indexes import ensure_task_grouping_indexes
from app.models.collections import AUDIT_LOGS, NOTIFICATIONS, SIGNUP_REQUESTS, TASKS, USERS
from app.models.schemas.auth import AcceptSignupRequest, LoginRequest, SignupRequest
from app.repositories.signup_requests import SignupRequestRepository
from app.services import signup as signup_service
from tests.fakes import FakeCollection
from tests.test_auth import _settings

ADMIN = SimpleNamespace(id=str(ObjectId()), role="super_admin")
EMAIL = "asha@example.com"
PASSWORD = "correct-horse-battery"
RECEIVED = "Your request was sent."
WAITING = "Your request is waiting for approval."
NOT_APPROVED = "Your request was not approved. You can apply again."
INVALID_LOGIN = "Invalid email or password."


def _user(email="someone@example.com", role="employee", status="active"):
    now = datetime.now(UTC)
    return {"_id": ObjectId(), "email": email, "name": "Someone", "role": role, "status": status,
            "passwordHash": hash_password("their-own-password"), "mustChangePassword": False,
            "createdBy": None, "createdAt": now, "updatedAt": now}


def _db(*users):
    return {
        USERS: FakeCollection(list(users)),
        SIGNUP_REQUESTS: FakeCollection([]),
        NOTIFICATIONS: FakeCollection([]),
        AUDIT_LOGS: FakeCollection([]),
        TASKS: FakeCollection([]),
    }


async def _apply(db, *, email=EMAIL, password=PASSWORD, name="Asha Rao", settings=None):
    return await auth_routes.signup(
        SignupRequest(name=name, email=email, password=password), db, settings or _settings()
    )


async def _login(db, *, email=EMAIL, password=PASSWORD):
    response = Response()
    await auth_routes.login(LoginRequest(email=email, password=password), response, db, _settings())
    return response


async def _refused_login(db, **kwargs):
    response = Response()
    credentials = LoginRequest(
        email=kwargs.get("email", EMAIL), password=kwargs.get("password", PASSWORD)
    )
    with pytest.raises(HTTPException) as caught:
        await auth_routes.login(credentials, response, db, _settings())
    assert "set-cookie" not in response.headers
    return caught.value


def _request_id(db):
    return str(db[SIGNUP_REQUESTS].documents[0]["_id"])


async def _accept(db, role="employee"):
    return await user_routes.accept_signup_request(
        _request_id(db), AcceptSignupRequest(role=role), db, ADMIN
    )


async def _reject(db):
    return await user_routes.reject_signup_request(_request_id(db), db, ADMIN)


# Applying


async def test_applying_stores_a_request_and_no_account():
    db = _db()

    response = await _apply(db, email="Asha@Example.COM")

    assert response.message == RECEIVED
    assert db[USERS].documents == []
    [stored] = db[SIGNUP_REQUESTS].documents
    assert stored["email"] == EMAIL and stored["name"] == "Asha Rao"
    assert stored["status"] == "pending"
    assert stored["passwordHash"] != PASSWORD and verify_password(PASSWORD, stored["passwordHash"])
    assert "role" not in stored


async def test_every_active_super_admin_is_told():
    first, second = _user("a@example.com", "super_admin"), _user("b@example.com", "super_admin")
    away = _user("c@example.com", "super_admin", status="inactive")
    db = _db(first, second, away, _user("d@example.com", "team_leader"))

    await _apply(db)

    notified = {notification["userId"] for notification in db[NOTIFICATIONS].documents}
    assert notified == {first["_id"], second["_id"]}
    notification = db[NOTIFICATIONS].documents[0]
    assert notification["title"] == "New access request"
    assert "Asha Rao" in notification["body"] and EMAIL in notification["body"]


async def test_an_email_with_an_account_gets_the_same_answer_and_nothing_changes():
    existing = _user(EMAIL)
    db = _db(existing, _user("boss@example.com", "super_admin"))

    response = await _apply(db)

    assert response.message == RECEIVED
    assert db[SIGNUP_REQUESTS].documents == []
    assert db[NOTIFICATIONS].documents == []
    assert db[USERS].documents[0]["passwordHash"] == existing["passwordHash"]


async def test_a_waiting_request_can_not_be_overwritten():
    db = _db(_user("boss@example.com", "super_admin"))
    await _apply(db)

    response = await _apply(db, password="an-attackers-password", name="Someone Else")

    assert response.message == RECEIVED
    [stored] = db[SIGNUP_REQUESTS].documents
    assert stored["name"] == "Asha Rao" and verify_password(PASSWORD, stored["passwordHash"])
    assert len(db[NOTIFICATIONS].documents) == 1


async def test_two_people_applying_at_once_get_the_same_answer(monkeypatch):
    db = _db()

    async def lost_the_race(self, **_kwargs):
        raise DuplicateKeyError("signup_requests_pending_email")

    monkeypatch.setattr(SignupRequestRepository, "create", lost_the_race)

    assert (await _apply(db)).message == RECEIVED


async def test_a_rejected_person_can_apply_again():
    db = _db()
    await _apply(db)
    await _reject(db)

    await _apply(db, password="a-new-password-1", name="Asha R")

    [stored] = db[SIGNUP_REQUESTS].documents
    assert stored["status"] == "pending" and stored["name"] == "Asha R"
    assert verify_password("a-new-password-1", stored["passwordHash"])
    assert "rejectedAt" not in stored and "rejectedBy" not in stored


async def test_the_hourly_limit_stops_a_flood_before_any_password_is_hashed(monkeypatch):
    db = _db()
    now = datetime.now(UTC)
    for index in range(3):
        db[SIGNUP_REQUESTS].documents.append(
            {"_id": ObjectId(), "email": f"{index}@example.com", "status": "rejected",
             "createdAt": now - timedelta(minutes=10)}
        )
    settings = _settings().model_copy(update={"signup_requests_per_hour": 3})

    def must_not_hash(_password):
        raise AssertionError("Hashed a password past the limit.")

    monkeypatch.setattr(signup_service, "hash_password", must_not_hash)

    with pytest.raises(HTTPException) as caught:
        await _apply(db, settings=settings)

    assert caught.value.status_code == 429
    assert len(db[SIGNUP_REQUESTS].documents) == 3


async def test_requests_older_than_an_hour_do_not_count_towards_the_limit():
    db = _db()
    db[SIGNUP_REQUESTS].documents.append(
        {"_id": ObjectId(), "email": "old@example.com", "status": "rejected",
         "createdAt": datetime.now(UTC) - timedelta(hours=2)}
    )
    settings = _settings().model_copy(update={"signup_requests_per_hour": 1})

    await _apply(db, settings=settings)

    assert len(db[SIGNUP_REQUESTS].documents) == 2


async def test_a_full_waiting_list_stops_new_requests():
    db = _db()
    db[SIGNUP_REQUESTS].documents.append(
        {"_id": ObjectId(), "email": "first@example.com", "status": "pending",
         "createdAt": datetime.now(UTC) - timedelta(days=2)}
    )
    settings = _settings().model_copy(update={"signup_max_pending": 1})

    with pytest.raises(HTTPException) as caught:
        await _apply(db, settings=settings)

    assert caught.value.status_code == 429


async def test_sign_ups_can_be_closed():
    db = _db()
    settings = _settings().model_copy(update={"signup_enabled": False})

    with pytest.raises(HTTPException) as caught:
        await _apply(db, settings=settings)

    assert caught.value.status_code == 404
    assert db[SIGNUP_REQUESTS].documents == []


@pytest.mark.parametrize(
    "fields",
    [
        {"name": "   ", "email": EMAIL, "password": PASSWORD},
        {"name": "Asha", "email": "not-an-email", "password": PASSWORD},
        {"name": "Asha", "email": EMAIL, "password": "short"},
        {"name": "A" * 121, "email": EMAIL, "password": PASSWORD},
        {"name": "Asha", "email": EMAIL, "password": "x" * 257},
    ],
)
def test_bad_details_are_refused(fields):
    with pytest.raises(ValidationError):
        SignupRequest(**fields)


# Signing in while waiting


async def test_signing_in_while_waiting_says_so_and_gives_no_session():
    db = _db()
    await _apply(db)

    refused = await _refused_login(db)

    assert refused.status_code == 403 and refused.detail == WAITING


async def test_a_wrong_password_looks_like_any_unknown_email():
    db = _db()
    await _apply(db)

    wrong = await _refused_login(db, password="not-the-password")
    unknown = await _refused_login(db, email="nobody@example.com")

    assert (wrong.status_code, wrong.detail) == (401, INVALID_LOGIN)
    assert (unknown.status_code, unknown.detail) == (401, INVALID_LOGIN)


async def test_signing_in_after_a_rejection_says_so():
    db = _db()
    await _apply(db)
    await _reject(db)

    refused = await _refused_login(db)

    assert refused.status_code == 403 and refused.detail == NOT_APPROVED


async def test_an_existing_account_signs_in_as_before():
    person = _user(EMAIL)
    person["passwordHash"] = hash_password(PASSWORD)
    db = _db(person)

    response = await _login(db)

    assert SESSION_COOKIE_NAME in response.headers["set-cookie"]


# Accepting and rejecting


async def test_accepting_creates_the_account_with_the_chosen_role_and_their_password():
    db = _db()
    await _apply(db)

    accepted = await _accept(db, role="qc")

    assert accepted.user.email == EMAIL and accepted.user.role == "qc"
    assert accepted.user.status == "active" and accepted.user.mustChangePassword is False
    assert db[USERS].documents[0]["createdBy"] == ObjectId(ADMIN.id)
    assert SESSION_COOKIE_NAME in (await _login(db)).headers["set-cookie"]


async def test_accepting_leaves_no_copy_of_the_password_hash_behind():
    db = _db()
    await _apply(db)

    await _accept(db)

    assert db[SIGNUP_REQUESTS].documents == []


async def test_accepting_is_recorded():
    db = _db()
    await _apply(db)
    request_id = _request_id(db)

    await _accept(db, role="team_leader")

    [audit] = db[AUDIT_LOGS].documents
    assert audit["action"] == "user.signup_accepted"
    assert audit["userId"] == ObjectId(ADMIN.id)
    assert audit["newValue"] == {"email": EMAIL, "role": "team_leader", "requestId": request_id}


async def test_a_double_accept_makes_one_account():
    db = _db()
    await _apply(db)
    request_id = _request_id(db)
    await _accept(db)

    with pytest.raises(HTTPException) as caught:
        await user_routes.accept_signup_request(
            request_id, AcceptSignupRequest(role="employee"), db, ADMIN
        )

    assert caught.value.status_code == 409
    assert len(db[USERS].documents) == 1


async def test_a_lost_race_to_accept_makes_no_second_account(monkeypatch):
    db = _db()
    await _apply(db)

    async def somebody_else_claimed_it(self, _request_id):
        return None

    monkeypatch.setattr(SignupRequestRepository, "claim_pending", somebody_else_claimed_it)

    with pytest.raises(HTTPException) as caught:
        await _accept(db)

    assert caught.value.status_code == 409
    assert db[USERS].documents == []


async def test_accepting_an_email_that_now_has_an_account_keeps_the_request():
    db = _db()
    await _apply(db)
    db[USERS].documents.append(_user(EMAIL))

    with pytest.raises(HTTPException) as caught:
        await _accept(db)

    assert caught.value.status_code == 409
    assert "already" in caught.value.detail
    assert len(db[SIGNUP_REQUESTS].documents) == 1
    assert len(db[USERS].documents) == 1


@pytest.mark.parametrize("role", ["super_admin", "owner", ""])
def test_a_super_admin_can_never_be_made_this_way(role):
    with pytest.raises(ValidationError):
        AcceptSignupRequest(role=role)


async def test_rejecting_is_recorded_and_makes_no_account():
    db = _db()
    await _apply(db)
    request_id = _request_id(db)

    await _reject(db)

    assert db[USERS].documents == []
    [stored] = db[SIGNUP_REQUESTS].documents
    assert stored["status"] == "rejected" and stored["rejectedBy"] == ObjectId(ADMIN.id)
    [audit] = db[AUDIT_LOGS].documents
    assert audit["action"] == "user.signup_rejected"
    assert audit["newValue"] == {"email": EMAIL, "requestId": request_id}


@pytest.mark.parametrize("second", [_accept, _reject])
async def test_a_decided_request_can_not_be_decided_again(second):
    db = _db()
    await _apply(db)
    await _reject(db)

    with pytest.raises(HTTPException) as caught:
        await second(db)

    assert caught.value.status_code == 409
    assert db[USERS].documents == []


async def test_a_request_id_that_is_not_one_is_not_found():
    with pytest.raises(HTTPException) as caught:
        await user_routes.reject_signup_request("nonsense", _db(), ADMIN)

    assert caught.value.status_code == 404


async def test_the_admin_list_shows_waiting_requests_oldest_first_and_never_a_hash():
    db = _db()
    await _apply(db, email="second@example.com")
    await _apply(db, email="rejected@example.com")
    db[SIGNUP_REQUESTS].documents[1]["status"] = "rejected"
    await _apply(db, email="first@example.com")
    db[SIGNUP_REQUESTS].documents[2]["createdAt"] = datetime.now(UTC) - timedelta(days=1)

    listed = await user_routes.list_signup_requests(db, ADMIN)

    assert [request.email for request in listed.requests] == [
        "first@example.com", "second@example.com",
    ]
    assert "passwordHash" not in listed.model_dump_json()


# Start-up


async def test_start_up_creates_the_indexes_this_relies_on():
    created = {}

    class Recording(FakeCollection):
        async def create_index(self, keys, **options):
            created[options.pop("name")] = (keys, options)

    class EveryCollection(dict):
        def __missing__(self, _name):
            return FakeCollection([])

    await ensure_task_grouping_indexes(EveryCollection({SIGNUP_REQUESTS: Recording([])}))

    assert created["signup_requests_pending_email"] == (
        "email", {"unique": True, "partialFilterExpression": {"status": "pending"}},
    )
    assert created["signup_requests_rejected_expiry"] == (
        "rejectedAt", {"expireAfterSeconds": 30 * 24 * 3600},
    )
    key_patterns = [str(keys) for keys, _options in created.values()]
    assert len(key_patterns) == len(set(key_patterns))


# Nothing else sees an applicant


async def test_a_waiting_applicant_is_in_no_list_of_people():
    db = _db(_user("employee@example.com"))
    await _apply(db)

    users = await user_routes.list_users(db, ADMIN)
    employees = await task_routes.list_employees(db, ADMIN)

    assert [user.email for user in users.users] == ["employee@example.com"]
    assert [employee.email for employee in employees.employees] == ["employee@example.com"]


# Through the real routes


def _client(db, role):
    app = FastAPI()
    app.include_router(user_routes.router, prefix="/users")
    app.include_router(auth_routes.router, prefix="/auth")
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_settings] = _settings
    if role:
        app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
            id=str(ObjectId()), role=role
        )
    return TestClient(app)


@pytest.mark.parametrize("role", ["team_leader", "qc", "employee"])
@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("get", "/users/signup-requests", None),
        ("post", "/users/signup-requests/{id}/accept", {"role": "employee"}),
        ("post", "/users/signup-requests/{id}/reject", None),
    ],
)
async def test_only_a_super_admin_can_see_or_decide_requests(role, method, path, body):
    db = _db()
    await _apply(db)

    response = getattr(_client(db, role), method)(
        path.format(id=_request_id(db)), **({"json": body} if body else {})
    )

    assert response.status_code == 403
    assert db[USERS].documents == []
    assert db[SIGNUP_REQUESTS].documents[0]["status"] == "pending"


async def test_signing_in_is_not_needed_to_apply_but_is_to_decide():
    db = _db()
    client = _client(db, None)

    applied = client.post(
        "/auth/signup", json={"name": "Asha", "email": EMAIL, "password": PASSWORD}
    )

    assert applied.status_code == 202 and applied.json()["message"] == RECEIVED
    assert client.get("/users/signup-requests").status_code == 401


async def test_a_role_slipped_into_the_form_is_ignored():
    db = _db()

    response = _client(db, None).post(
        "/auth/signup",
        json={"name": "Asha", "email": EMAIL, "password": PASSWORD, "role": "super_admin",
              "status": "active"},
    )

    assert response.status_code == 202
    [stored] = db[SIGNUP_REQUESTS].documents
    assert "role" not in stored and stored["status"] == "pending"


async def test_the_form_answer_gives_nothing_away():
    db = _db(_user(EMAIL))
    client = _client(db, None)

    known = client.post("/auth/signup", json={"name": "A", "email": EMAIL, "password": PASSWORD})
    new = client.post(
        "/auth/signup", json={"name": "A", "email": "new@example.com", "password": PASSWORD}
    )

    assert known.status_code == new.status_code == 202
    assert json.loads(known.text) == json.loads(new.text)
