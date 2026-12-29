from typing import Annotated

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.api.deps import CurrentUser, get_db
from app.api.permissions import require_permission
from app.api.scope import load_accessible_project
from app.models.collections import (
    ASSIGNMENT_LOTS,
    PROJECT_SECTIONS,
    REFERENCE_IMAGES,
    SKUS,
    TASKS,
    WORK_LOTS,
)
from app.models.mappers import audit_log_to_public
from app.models.schemas.audit import AuditLogsResponse
from app.repositories.audit_logs import AuditLogRepository
from app.repositories.users import UserRepository

router = APIRouter()


async def _entries_with_names(db, documents: list[dict]) -> AuditLogsResponse:
    """Audit entries labelled with who acted, looked up in one query."""
    user_ids = {document["userId"] for document in documents if document.get("userId")}
    users = await UserRepository(db).find_by_ids(user_ids) if user_ids else []
    names = {user["_id"]: user.get("name") for user in users}
    return AuditLogsResponse(
        entries=[
            audit_log_to_public(document).model_copy(
                update={"userName": names.get(document.get("userId"))}
            )
            for document in documents
        ]
    )

# Entity types whose documents carry the projectId a Team Leader's scope is checked on.
_PROJECT_OWNED_COLLECTIONS = {
    "section": PROJECT_SECTIONS,
    "task": TASKS,
    "work_lot": WORK_LOTS,
    "sku": SKUS,
    "reference_image": REFERENCE_IMAGES,
    "assignment_lot": ASSIGNMENT_LOTS,
}


async def _require_entity_scope(db, entity_type: str, entity_id: ObjectId, user) -> None:
    """Team Leaders may read the history of their own projects' entities only."""
    if user.role == "super_admin":
        return
    if entity_type == "project":
        await load_accessible_project(db, entity_id, user)
        return
    collection = _PROJECT_OWNED_COLLECTIONS.get(entity_type)
    document = await db[collection].find_one({"_id": entity_id}) if collection else None
    if not document or not document.get("projectId"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")
    await load_accessible_project(db, document["projectId"], user)


@router.get("", response_model=AuditLogsResponse)
async def list_global_audit_log(
    db: Annotated[AsyncIOMotorDatabase, Depends(get_db)],
    _user=require_permission("audit.global"),
) -> AuditLogsResponse:
    documents = await AuditLogRepository(db).list_global()
    return await _entries_with_names(db, documents)


@router.get("/entities/{entity_type}/{entity_id}", response_model=AuditLogsResponse)
async def list_entity_audit_log(
    entity_type: str,
    entity_id: str,
    db: Annotated[AsyncIOMotorDatabase, Depends(get_db)],
    _user=require_permission("audit.project"),
) -> AuditLogsResponse:
    await _require_entity_scope(db, entity_type, ObjectId(entity_id), _user)
    documents = await AuditLogRepository(db).list_for_entity(entity_type, ObjectId(entity_id))
    return await _entries_with_names(db, documents)


@router.get("/me", response_model=AuditLogsResponse)
async def list_my_audit_log(
    user: CurrentUser,
    db: Annotated[AsyncIOMotorDatabase, Depends(get_db)],
) -> AuditLogsResponse:
    """Every role can see their own activity trail (BRD 40's 'Own activity' row)."""
    documents = await AuditLogRepository(db).list_for_user(ObjectId(user.id))
    return await _entries_with_names(db, documents)
