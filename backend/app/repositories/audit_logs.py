from datetime import UTC, datetime
from typing import Any

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.collections import AUDIT_LOGS
from app.models.schemas.common import Role


class AuditLogRepository:
    """Append-only log of user/role actions - NOT the same thing as ai_usage_logs
    (AI-generation telemetry). See new-backend plan 3 for the distinction."""

    def __init__(self, db: AsyncIOMotorDatabase) -> None:
        self.collection = db[AUDIT_LOGS]

    async def record(
        self,
        *,
        user_id: ObjectId,
        user_role: Role,
        action: str,
        entity_type: str,
        entity_id: ObjectId,
        old_value: dict[str, Any] | None = None,
        new_value: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        document = {
            "userId": user_id,
            "userRole": user_role,
            "action": action,
            "entityType": entity_type,
            "entityId": entity_id,
            "oldValue": old_value,
            "newValue": new_value,
            "occurredAt": datetime.now(UTC),
        }
        result = await self.collection.insert_one(document)
        document["_id"] = result.inserted_id
        return document

    async def list_global(self, *, limit: int = 200) -> list[dict[str, Any]]:
        cursor = self.collection.find({}).sort("occurredAt", -1).limit(limit)
        return await cursor.to_list(length=limit)

    async def list_for_entity(self, entity_type: str, entity_id: ObjectId) -> list[dict[str, Any]]:
        cursor = self.collection.find({"entityType": entity_type, "entityId": entity_id}).sort(
            "occurredAt", -1
        )
        return await cursor.to_list(length=500)

    async def list_for_user(self, user_id: ObjectId, *, limit: int = 200) -> list[dict[str, Any]]:
        cursor = self.collection.find({"userId": user_id}).sort("occurredAt", -1).limit(limit)
        return await cursor.to_list(length=limit)
