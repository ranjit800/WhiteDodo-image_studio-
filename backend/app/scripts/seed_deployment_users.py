"""Create or refresh the standard deployment login accounts.

Run from the backend root so the normal .env configuration is loaded::

    python -m app.scripts.seed_deployment_users --password "..."

The command updates matching accounts in place instead of deleting/recreating
them, preserving ObjectIds referenced by projects, tasks, and audit records.
"""

import argparse
import asyncio
from dataclasses import dataclass
from datetime import UTC, datetime

from motor.motor_asyncio import AsyncIOMotorClient
from pymongo import ReturnDocument

from app.core.config import get_settings
from app.core.security import hash_password
from app.models.collections import USERS


@dataclass(frozen=True)
class SeedAccount:
    email: str
    name: str
    role: str


ACCOUNTS = (
    SeedAccount("admin@gmail.com", "Super Admin", "super_admin"),
    SeedAccount("teamlead@gmail.com", "Team Leader", "team_leader"),
    SeedAccount("user@gmail.com", "Employee", "employee"),
    SeedAccount("qc@gmail.com", "QC", "qc"),
)


async def seed_users(password: str) -> None:
    if len(password) < 8:
        raise ValueError("Password must contain at least 8 characters.")

    settings = get_settings()
    client = AsyncIOMotorClient(settings.mongodb_uri, serverSelectionTimeoutMS=10_000)
    try:
        await client.admin.command("ping")
        users = client[settings.mongodb_db_name][USERS]
        now = datetime.now(UTC)
        admin = await users.find_one_and_update(
            {"email": ACCOUNTS[0].email},
            {
                "$set": {
                    "name": ACCOUNTS[0].name,
                    "role": ACCOUNTS[0].role,
                    "status": "active",
                    "passwordHash": hash_password(password),
                    "mustChangePassword": False,
                    "updatedAt": now,
                },
                "$setOnInsert": {
                    "email": ACCOUNTS[0].email,
                    "createdBy": None,
                    "createdAt": now,
                },
            },
            upsert=True,
            return_document=ReturnDocument.AFTER,
        )

        print(f"READY {admin['email']} role={admin['role']} id={admin['_id']}")

        for account in ACCOUNTS[1:]:
            user = await users.find_one_and_update(
                {"email": account.email},
                {
                    "$set": {
                        "name": account.name,
                        "role": account.role,
                        "status": "active",
                        "passwordHash": hash_password(password),
                        "mustChangePassword": False,
                        "updatedAt": now,
                    },
                    "$setOnInsert": {
                        "email": account.email,
                        "createdBy": admin["_id"],
                        "createdAt": now,
                    },
                },
                upsert=True,
                return_document=ReturnDocument.AFTER,
            )
            print(f"READY {user['email']} role={user['role']} id={user['_id']}")
    finally:
        client.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--password",
        default="12345678",
        help="Initial password assigned to all four deployment accounts.",
    )
    args = parser.parse_args()
    asyncio.run(seed_users(args.password))


if __name__ == "__main__":
    main()
