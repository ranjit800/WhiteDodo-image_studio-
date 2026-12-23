from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase

from app.core.config import Settings


@asynccontextmanager
async def mongodb_lifespan(app: FastAPI, settings: Settings) -> AsyncIterator[None]:
    client: AsyncIOMotorClient = AsyncIOMotorClient(settings.mongodb_uri)
    app.state.mongodb_client = client
    app.state.mongodb = client[settings.mongodb_db_name]
    try:
        yield
    finally:
        client.close()


def get_database(app: FastAPI) -> AsyncIOMotorDatabase:
    return app.state.mongodb
