from datetime import datetime
from typing import Any

from pydantic import BaseModel

from app.models.schemas.common import Role


class AuditLogPublic(BaseModel):
    id: str
    userId: str
    userRole: Role
    # Display name of the actor (None when the account no longer exists).
    userName: str | None = None
    action: str
    entityType: str
    entityId: str
    oldValue: dict[str, Any] | None = None
    newValue: dict[str, Any] | None = None
    occurredAt: datetime


class AuditLogsResponse(BaseModel):
    ok: bool = True
    entries: list[AuditLogPublic]
