from typing import Literal

from pydantic import BaseModel

Role = Literal["super_admin", "team_leader", "qc", "employee"]


class ApiError(BaseModel):
    code: str
    message: str


class ApiResponse(BaseModel):
    ok: bool = True


class ActorSummary(BaseModel):
    """Minimal user identity safe to embed in assignment responses."""

    id: str
    name: str
    role: Role
