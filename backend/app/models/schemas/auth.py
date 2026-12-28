from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, EmailStr, Field, StringConstraints

from app.models.schemas.common import Role

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Password = Annotated[str, StringConstraints(min_length=8, max_length=256)]
# The one-time tutorials an account can mark as seen.
TutorialKey = Literal["lot_setups_team_leader", "lot_setups_employee"]


class UserPublic(BaseModel):
    id: str
    email: EmailStr
    name: str
    role: Role
    status: Literal["active", "inactive"] = "active"
    mustChangePassword: bool = False
    createdBy: str | None = None
    # One-time tutorials this account has finished or skipped (never shown again).
    seenTutorials: list[str] = Field(default_factory=list)
    createdAt: datetime
    updatedAt: datetime


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class AuthResponse(BaseModel):
    ok: bool = True
    user: UserPublic


class SignupRequest(BaseModel):
    """Someone asking for an account from the login page. There's deliberately no role:
    the Super Admin chooses it on accepting."""

    name: Name
    email: EmailStr
    password: Password


class SignupResponse(BaseModel):
    ok: bool = True
    # The same whatever became of the request, so the form reveals nothing about an email.
    message: str = "Your request was sent."


class SignupRequestPublic(BaseModel):
    id: str
    name: str
    email: EmailStr
    createdAt: datetime


class SignupRequestsResponse(BaseModel):
    ok: bool = True
    requests: list[SignupRequestPublic]


class AcceptSignupRequest(BaseModel):
    role: Literal["team_leader", "qc", "employee"]


class BootstrapSuperAdminRequest(BaseModel):
    email: EmailStr
    name: Name
    password: Password


class CreateUserRequest(BaseModel):
    """Used by an existing Super Admin to create a Team Leader, QC, or Employee account."""

    email: EmailStr
    name: Name
    password: Password
    role: Role = "employee"


class CreateUserResponse(BaseModel):
    ok: bool = True
    user: UserPublic
    # Returned once so the Super Admin can relay it - there is no invite-email flow yet.
    initialPassword: str


class UpdateUserRequest(BaseModel):
    """Used by a Super Admin to edit an existing Team Leader/QC/Employee's name, email, or role."""

    name: Name | None = None
    email: EmailStr | None = None
    role: Role | None = None


class ResetPasswordRequest(BaseModel):
    password: Password


class SetUserStatusRequest(BaseModel):
    status: Literal["active", "inactive"]


class UserListResponse(BaseModel):
    ok: bool = True
    users: list[UserPublic]


class UserResponse(BaseModel):
    ok: bool = True
    user: UserPublic
