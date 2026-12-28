from datetime import UTC, datetime
from typing import Any

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase
from pymongo import ReturnDocument

from app.models.collections import USERS
from app.models.schemas.common import Role


class UserRepository:
    def __init__(self, db: AsyncIOMotorDatabase) -> None:
        self.collection = db[USERS]

    async def find_by_id(self, user_id: ObjectId) -> dict[str, Any] | None:
        return await self.collection.find_one({"_id": user_id})

    async def find_by_ids(self, user_ids: set[ObjectId]) -> list[dict[str, Any]]:
        if not user_ids:
            return []
        return await self.collection.find({"_id": {"$in": list(user_ids)}}).to_list(None)

    async def find_by_email(self, email: str) -> dict[str, Any] | None:
        return await self.collection.find_one({"email": email.strip().lower()})

    async def create(
        self,
        *,
        email: str,
        name: str,
        password_hash: str,
        role: Role,
        created_by: ObjectId | None,
        must_change_password: bool = False,
    ) -> dict[str, Any]:
        now = datetime.now(UTC)
        document = {
            "email": email.strip().lower(),
            "name": name.strip(),
            "passwordHash": password_hash,
            "role": role,
            "status": "active",
            "mustChangePassword": must_change_password,
            "createdBy": created_by,
            "createdAt": now,
            "updatedAt": now,
        }
        result = await self.collection.insert_one(document)
        document["_id"] = result.inserted_id
        return document

    async def list_all(self) -> list[dict[str, Any]]:
        cursor = self.collection.find({}).sort("createdAt", -1)
        return await cursor.to_list(length=None)

    async def list_by_role(self, role: Role) -> list[dict[str, Any]]:
        cursor = self.collection.find({"role": role}).sort("createdAt", -1)
        return await cursor.to_list(length=None)

    async def set_status(self, user_id: ObjectId, status: str) -> dict[str, Any] | None:
        return await self.collection.find_one_and_update(
            {"_id": user_id},
            {"$set": {"status": status, "updatedAt": datetime.now(UTC)}},
            return_document=ReturnDocument.AFTER,
        )

    async def update(
        self,
        user_id: ObjectId,
        *,
        name: str | None = None,
        email: str | None = None,
        role: Role | None = None,
    ) -> dict[str, Any] | None:
        updates: dict[str, Any] = {"updatedAt": datetime.now(UTC)}
        if name is not None:
            updates["name"] = name.strip()
        if email is not None:
            updates["email"] = email.strip().lower()
        if role is not None:
            updates["role"] = role
        return await self.collection.find_one_and_update(
            {"_id": user_id},
            {"$set": updates},
            return_document=ReturnDocument.AFTER,
        )

    async def mark_tutorial_seen(self, user_id: ObjectId, tutorial: str) -> dict[str, Any] | None:
        """Remember a one-time tutorial for the account; marking it again changes nothing."""
        return await self.collection.find_one_and_update(
            {"_id": user_id},
            {"$addToSet": {"seenTutorials": tutorial}},
            return_document=ReturnDocument.AFTER,
        )

    async def set_password_hash(
        self, user_id: ObjectId, password_hash: str, *, must_change_password: bool = False
    ) -> None:
        await self.collection.update_one(
            {"_id": user_id},
            {
                "$set": {
                    "passwordHash": password_hash,
                    "mustChangePassword": must_change_password,
                    "updatedAt": datetime.now(UTC),
                }
            },
        )
