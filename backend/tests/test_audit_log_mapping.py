"""An audit entry whose recorded values hold database ids must not break the audit log
(found in E2E testing: one section update with selected images made GET /api/audit 500)."""

from datetime import UTC, datetime

from bson import ObjectId

from app.models.mappers import audit_log_to_public
from app.models.schemas.audit import AuditLogsResponse


def test_audit_entries_with_object_ids_in_their_values_serialize():
    image_ids = [ObjectId(), ObjectId()]
    entry = {
        "_id": ObjectId(),
        "userId": ObjectId(),
        "userRole": "team_leader",
        "action": "section.updated",
        "entityType": "section",
        "entityId": ObjectId(),
        "oldValue": None,
        "newValue": {
            "visualPromptImageIds": image_ids,
            "nested": {"projectId": image_ids[0], "tags": ("a", "b")},
            "at": datetime(2026, 10, 16, tzinfo=UTC),
        },
        "occurredAt": datetime.now(UTC),
    }

    payload = AuditLogsResponse(entries=[audit_log_to_public(entry)]).model_dump_json()

    assert str(image_ids[0]) in payload
    public = audit_log_to_public(entry)
    assert public.newValue["visualPromptImageIds"] == [str(value) for value in image_ids]
    assert public.newValue["nested"] == {"projectId": str(image_ids[0]), "tags": ["a", "b"]}
