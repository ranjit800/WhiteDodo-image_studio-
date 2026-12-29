from datetime import UTC, datetime
from typing import Any

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase
from pymongo import ReturnDocument

from app.models.collections import SIGNUP_REQUESTS


class SignupRequestRepository:
    """People asking for an account from the login page. They aren't users until the
    Super Admin accepts them, so no sign-in, list or report ever sees them."""

    def __init__(self, db: AsyncIOMotorDatabase) -> None:
        self.collection = db[SIGNUP_REQUESTS]

    async def create(self, *, email: str, name: str, password_hash: str) -> dict[str, Any]:
        now = datetime.now(UTC)
        document = {
            "email": email.strip().lower(),
            "name": name.strip(),
            "passwordHash": password_hash,
            "status": "pending",
            "createdAt": now,
            "updatedAt": now,
        }
        result = await self.collection.insert_one(document)
        document["_id"] = result.inserted_id
        return document

    async def find_by_id(self, request_id: ObjectId) -> dict[str, Any] | None:
        return await self.collection.find_one({"_id": request_id})

    async def find_by_email(self, email: str) -> dict[str, Any] | None:
        return await self.collection.find_one({"email": email.strip().lower()})

    async def list_pending(self) -> list[dict[str, Any]]:
        cursor = self.collection.find({"status": "pending"}).sort("createdAt", 1)
        return await cursor.to_list(length=None)

    async def count_pending(self) -> int:
        return await self.collection.count_documents({"status": "pending"})

    async def count_since(self, since: datetime) -> int:
        return await self.collection.count_documents({"createdAt": {"$gte": since}})

    async def reapply(
        self, request_id: ObjectId, *, name: str, password_hash: str
    ) -> dict[str, Any] | None:
        """A rejected request back in the queue, with the details just sent."""
        now = datetime.now(UTC)
        return await self.collection.find_one_and_update(
            {"_id": request_id, "status": "rejected"},
            {
                "$set": {
                    "name": name.strip(),
                    "passwordHash": password_hash,
                    "status": "pending",
                    "createdAt": now,
                    "updatedAt": now,
                },
                "$unset": {"rejectedAt": "", "rejectedBy": ""},
            },
            return_document=ReturnDocument.AFTER,
        )

    async def reject(
        self, request_id: ObjectId, *, rejected_by: ObjectId
    ) -> dict[str, Any] | None:
        now = datetime.now(UTC)
        return await self.collection.find_one_and_update(
            {"_id": request_id, "status": "pending"},
            {
                "$set": {
                    "status": "rejected",
                    "rejectedAt": now,
                    "rejectedBy": rejected_by,
                    "updatedAt": now,
                }
            },
            return_document=ReturnDocument.AFTER,
        )

    async def claim_pending(self, request_id: ObjectId) -> dict[str, Any] | None:
        """Take a waiting request out of the queue, for exactly one caller. Deleting it
        also leaves no second copy of the password hash once the account exists."""
        return await self.collection.find_one_and_delete(
            {"_id": request_id, "status": "pending"}
        )
