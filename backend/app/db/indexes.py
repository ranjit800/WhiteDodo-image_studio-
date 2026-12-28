from motor.motor_asyncio import AsyncIOMotorDatabase
from pymongo.errors import OperationFailure

from app.models.collections import (
    AI_USAGE_LOGS,
    ASSIGNMENT_LOTS,
    AUDIT_LOGS,
    CLIENT_REVISIONS,
    GOOGLE_DRIVE_MAPPINGS,
    GUIDELINE_UPLOADS,
    JOBS,
    LIVE_HISTORY,
    LIVE_HISTORY_DELETED,
    LOT_ITEMS,
    LOT_SETUP_BACKGROUNDS,
    LOT_SETUP_MASTER_PROMPTS,
    LOT_SETUP_REFERENCE_IMAGES,
    LOT_SETUP_SECTIONS,
    LOT_SETUPS,
    LOTS,
    PROJECT_BACKGROUNDS,
    QC_ASSIST_EVALUATIONS,
    QC_ASSIST_RUNS,
    QC_CUSTOM_BATCH_ITEMS,
    QC_CUSTOM_BATCHES,
    QC_METRIC_PRESETS,
    QC_POLICIES,
    QC_REVIEWS,
    SIGNUP_REQUESTS,
    SKU_IMAGES,
    SKUS,
    TASK_ASSIGNMENTS,
    TASK_OUTPUTS,
    TASKS,
    WORK_LOT_GENERATION_ATTEMPTS,
    WORK_LOT_GENERATION_RUNS,
    WORK_LOT_ITEMS,
    WORK_LOT_OPERATIONS,
    WORK_LOT_UPLOADS,
    WORK_LOTS,
)

QC_ASSIST_IDEMPOTENCY_INDEX = "qc_assist_task_run_idempotency"
QC_ASSIST_IDEMPOTENCY_KEYS = [("taskId", 1), ("clientRequestId", 1)]
QC_ASSIST_IDEMPOTENCY_FILTER = {
    "stage": "formal",
    "clientRequestId": {"$type": "string"},
}


async def _ensure_qc_assist_idempotency_index(collection) -> None:
    """Upgrade the legacy sparse index without modifying evaluation history."""
    index_information = getattr(collection, "index_information", None)
    indexes = await index_information() if callable(index_information) else {}
    existing = indexes.get(QC_ASSIST_IDEMPOTENCY_INDEX)

    if existing is not None:
        existing_keys = existing.get("key", [])
        if hasattr(existing_keys, "items"):
            existing_keys = list(existing_keys.items())
        else:
            existing_keys = list(existing_keys)
        matches = (
            existing_keys == QC_ASSIST_IDEMPOTENCY_KEYS
            and existing.get("unique") is True
            and existing.get("partialFilterExpression") == QC_ASSIST_IDEMPOTENCY_FILTER
        )
        if not matches:
            try:
                await collection.drop_index(QC_ASSIST_IDEMPOTENCY_INDEX)
            except OperationFailure as exc:
                # Another application instance may have replaced the index concurrently.
                if exc.code != 27:  # IndexNotFound
                    raise

    await collection.create_index(
        QC_ASSIST_IDEMPOTENCY_KEYS,
        unique=True,
        partialFilterExpression=QC_ASSIST_IDEMPOTENCY_FILTER,
        name=QC_ASSIST_IDEMPOTENCY_INDEX,
    )


LEGACY_ONE_REVIEW_PER_SOURCE_INDEX = "work_lots_one_review_per_source"
REVIEWS_BY_SOURCE_INDEX = "work_lots_reviews_by_source"


async def _drop_legacy_one_review_per_source_index(collection) -> None:
    """A Team Leader Work Lot may now be split across several review Work Lots."""
    index_information = getattr(collection, "index_information", None)
    indexes = await index_information() if callable(index_information) else {}
    if LEGACY_ONE_REVIEW_PER_SOURCE_INDEX not in indexes:
        return
    try:
        await collection.drop_index(LEGACY_ONE_REVIEW_PER_SOURCE_INDEX)
    except OperationFailure as exc:
        # Another application instance may have dropped it concurrently.
        if exc.code != 27:  # IndexNotFound
            raise


async def ensure_task_grouping_indexes(db: AsyncIOMotorDatabase) -> None:
    try:
        drive_mappings = db[GOOGLE_DRIVE_MAPPINGS]
    except KeyError:
        drive_mappings = None
    if drive_mappings is not None:
        await drive_mappings.create_index(
            [("projectId", 1), ("sourceFolderId", 1)],
            unique=True,
            name="drive_mappings_project_source_unique",
        )
    try:
        guideline_uploads = db[GUIDELINE_UPLOADS]
    except KeyError:
        guideline_uploads = None
    if guideline_uploads is not None:
        await guideline_uploads.create_index(
            [("projectId", 1), ("requestedBy", 1), ("fingerprint", 1), ("status", 1)],
            name="guideline_upload_resume",
        )
    try:
        backgrounds = db[PROJECT_BACKGROUNDS]
    except KeyError:
        backgrounds = None
    if backgrounds is not None:
        await backgrounds.create_index(
            [("projectId", 1), ("kind", 1)],
            unique=True,
            name="project_background_kind_unique",
        )
    try:
        qc_evaluations = db[QC_ASSIST_EVALUATIONS]
    except KeyError:
        qc_evaluations = None
    if qc_evaluations is not None:
        await qc_evaluations.create_index(
            [("taskId", 1), ("createdAt", -1)], name="qc_assist_task_history"
        )
        await qc_evaluations.create_index("jobId", sparse=True, name="qc_assist_job")
        await qc_evaluations.create_index("updatedAt", name="qc_assist_updated")
        await qc_evaluations.create_index(
            [("workLotId", 1), ("taskId", 1), ("stage", 1), ("createdAt", -1)],
            name="qc_assist_work_lot_task_stage_history",
        )
        # Live polls the queued/checking evaluations, and each batch's evaluations.
        await qc_evaluations.create_index("status", name="qc_assist_status")
        await qc_evaluations.create_index("runId", sparse=True, name="qc_assist_run")
        await _ensure_qc_assist_idempotency_index(qc_evaluations)
    try:
        qc_policies = db[QC_POLICIES]
    except KeyError:
        qc_policies = None
    if qc_policies is not None:
        # build_input_snapshot()'s effective_qc_policy()/create_version() path relies on
        # at most one active policy per project.
        await qc_policies.create_index(
            [("projectId", 1), ("active", 1)],
            unique=True,
            partialFilterExpression={"active": True},
            name="qc_policy_one_active_project",
        )
        await qc_policies.create_index(
            [("projectId", 1), ("version", -1)],
            unique=True,
            name="qc_policy_project_version",
        )
    try:
        qc_runs = db[QC_ASSIST_RUNS]
    except KeyError:
        qc_runs = None
    if qc_runs is not None:
        await qc_runs.create_index(
            [("workLotId", 1), ("createdAt", -1)], name="qc_assist_runs_history"
        )
        await qc_runs.create_index(
            [("workLotId", 1), ("requestedBy", 1), ("clientRequestId", 1)],
            unique=True,
            name="qc_assist_runs_idempotency",
        )
        # Live polls the batches still preparing.
        await qc_runs.create_index([("status", 1), ("phase", 1)], name="qc_assist_runs_active")
    try:
        qc_custom_batches = db[QC_CUSTOM_BATCHES]
        qc_custom_items = db[QC_CUSTOM_BATCH_ITEMS]
    except KeyError:
        qc_custom_batches = None
        qc_custom_items = None
    if qc_custom_batches is not None:
        await qc_custom_batches.create_index(
            [("ownerId", 1), ("createdAt", -1)], name="qc_custom_batches_owner_created"
        )
    if qc_custom_items is not None:
        await qc_custom_items.create_index(
            [("batchId", 1), ("position", 1)], name="qc_custom_batch_items_batch_position"
        )
        await qc_custom_items.create_index(
            "taskId", sparse=True, name="qc_custom_batch_items_task"
        )
    try:
        qc_presets = db[QC_METRIC_PRESETS]
    except KeyError:
        qc_presets = None
    if qc_presets is not None:
        await qc_presets.create_index(
            [("ownerId", 1), ("normalizedName", 1)],
            unique=True,
            name="qc_metric_presets_owner_name",
        )
        await qc_presets.create_index(
            [("ownerId", 1), ("updatedAt", -1)],
            name="qc_metric_presets_owner_updated",
        )
    await db[TASKS].create_index("assignmentLotId", name="tasks_assignment_lot")
    await db[TASKS].create_index("originAssignmentLotId", name="tasks_origin_assignment_lot")
    await db[TASKS].create_index("skuImageVariants", name="tasks_sku_image_variants", sparse=True)
    await db[TASKS].create_index(
        [("assignedEmployeeId", 1), ("status", 1)], name="tasks_assigned_employee_status"
    )
    # Background balancing and project-wide passes read a project's tasks.
    await db[TASKS].create_index("projectId", name="tasks_project")
    # Work Lot change polls ask "what changed in the last few seconds".
    await db[TASKS].create_index("updatedAt", name="tasks_updated")
    # The QC Review Queue reads QC-status tasks newest first.
    await db[TASKS].create_index(
        [("status", 1), ("updatedAt", -1)], name="tasks_status_updated"
    )
    # The recovery sweep finds cells left "queued" / "generating" (few at any time).
    await db[TASKS].create_index("viewPlans.generationStatus", name="tasks_active_cells")
    try:
        usage_logs = db[AI_USAGE_LOGS]
    except KeyError:
        usage_logs = None
    if usage_logs is not None:
        await usage_logs.create_index("occurredAt", name="ai_usage_logs_occurred_at")
        await usage_logs.create_index(
            [("projectId", 1), ("occurredAt", 1)], name="ai_usage_logs_project_occurred_at"
        )
        await usage_logs.create_index("outputId", sparse=True, name="ai_usage_logs_output")
    try:
        task_assignments = db[TASK_ASSIGNMENTS]
    except KeyError:
        task_assignments = None
    if task_assignments is not None:
        await task_assignments.create_index(
            [("taskId", 1), ("purpose", 1)], name="task_assignments_task_purpose"
        )
        # Backs the Operations dashboard's date-wise "assigned" count/breakdown
        # (operations_dashboard.py's _assigned_count_for_date/_by_employee_for_date).
        await task_assignments.create_index(
            [("purpose", 1), ("assignedAt", 1)], name="task_assignments_purpose_assigned_at"
        )
    try:
        qc_reviews = db[QC_REVIEWS]
    except KeyError:
        qc_reviews = None
    if qc_reviews is not None:
        await qc_reviews.create_index("taskId", name="qc_reviews_task")
        await qc_reviews.create_index("decision", name="qc_reviews_decision")
        # Backs the Operations dashboard's date-wise QC approved/rejected counts.
        await qc_reviews.create_index("reviewedAt", name="qc_reviews_reviewed_at")
    try:
        sku_images = db[SKU_IMAGES]
    except KeyError:
        sku_images = None
    if sku_images is not None:
        await sku_images.create_index(
            [("skuId", 1), ("sourceDriveFileId", 1)],
            unique=True,
            name="sku_images_source_file_unique",
        )
        await sku_images.create_index(
            "variantProcessingJobId", name="sku_images_variant_processing", sparse=True
        )
        await sku_images.create_index("updatedAt", name="sku_images_updated")
        await sku_images.create_index("createdAt", name="sku_images_created")
    await db[ASSIGNMENT_LOTS].create_index(
        [("employeeId", 1), ("status", 1), ("createdAt", -1)],
        name="assignment_lots_employee_status",
    )
    await db[ASSIGNMENT_LOTS].create_index(
        [("ownerId", 1), ("ownerRole", 1), ("purpose", 1), ("createdAt", -1)],
        name="assignment_lots_owner_purpose",
    )
    await db[ASSIGNMENT_LOTS].create_index(
        [("projectId", 1), ("status", 1), ("createdAt", -1)],
        name="assignment_lots_project_status",
    )
    await db[ASSIGNMENT_LOTS].create_index(
        "migrationKey",
        unique=True,
        sparse=True,
        name="assignment_lots_migration_key_unique",
    )
    await db[WORK_LOTS].create_index(
        [("assignmentLotId", 1), ("createdAt", -1)],
        name="work_lots_assignment_created",
    )
    await db[WORK_LOTS].create_index(
        [("ownerId", 1), ("ownerRole", 1), ("purpose", 1), ("createdAt", -1)],
        name="work_lots_owner_purpose",
    )
    await db[WORK_LOTS].create_index(
        "sourceWorkLotId", sparse=True, name="work_lots_source_work_lot"
    )
    await _drop_legacy_one_review_per_source_index(db[WORK_LOTS])
    await db[WORK_LOTS].create_index(
        [("sourceWorkLotId", 1), ("purpose", 1)],
        name=REVIEWS_BY_SOURCE_INDEX,
    )
    await db[WORK_LOT_ITEMS].create_index(
        [("workLotId", 1), ("position", 1)],
        unique=True,
        name="work_lot_items_position_unique",
    )
    await db[WORK_LOT_ITEMS].create_index(
        [("taskId", 1), ("active", 1)],
        unique=True,
        partialFilterExpression={"active": True},
        name="work_lot_items_one_active_per_task",
    )
    # (workLotId, taskId) lookups otherwise scan every item of a large Work Lot.
    await db[WORK_LOT_ITEMS].create_index(
        [("workLotId", 1), ("taskId", 1)], name="work_lot_items_work_lot_task"
    )
    # Plain dict-backed test/migration fixtures may intentionally omit collections
    # that have no documents yet; a real Motor database materializes them lazily.
    try:
        lots = db[LOTS]
        jobs = db[JOBS]
    except KeyError:
        return
    await lots.create_index(
        [("workLotId", 1), ("taskId", 1)],
        unique=True,
        partialFilterExpression={"workLotId": {"$type": "objectId"}},
        name="generation_sets_one_canonical_per_work_lot_task",
    )
    # The existing index above excludes flat-pipeline lots (workLotId is null there)
    # - the Operations dashboard's date-wise "employee submitted" computation
    # (_employee_submitted_for_date) needs every lot for a task, from either
    # pipeline, so it needs a plain taskId index too.
    await lots.create_index("taskId", name="lots_task")
    try:
        lot_items = db[LOT_ITEMS]
    except KeyError:
        lot_items = None
    if lot_items is not None:
        # Every Generation Set's items are read by lotId (grid, delivery, engine).
        await lot_items.create_index(
            [("lotId", 1), ("viewName", 1)], name="lot_items_lot_view"
        )
    await jobs.create_index(
        "activeKey",
        unique=True,
        sparse=True,
        name="jobs_one_active_work_lot_generation",
    )
    # A task's jobs (its Drive deliveries), read for every approved SKU in the QC queue
    # and on All Status; without it each read scanned every job ever queued.
    await jobs.create_index(
        [("relatedEntity.type", 1), ("relatedEntity.id", 1), ("createdAt", -1)],
        name="jobs_related_entity",
    )
    # Every job pool claims the oldest queued job of its type several times a second
    # (JobRepository.claim_next_queued): equality on type and status, sorted by createdAt.
    await jobs.create_index(
        [("jobType", 1), ("status", 1), ("createdAt", 1)],
        name="jobs_claim_queue",
    )
    runs = db[WORK_LOT_GENERATION_RUNS]
    attempts = db[WORK_LOT_GENERATION_ATTEMPTS]
    await runs.create_index(
        [("workLotId", 1), ("createdAt", -1)],
        name="work_lot_generation_runs_history",
    )
    await runs.create_index(
        [("workLotId", 1), ("requestedBy", 1), ("clientRequestId", 1)],
        unique=True,
        name="work_lot_generation_runs_idempotency",
    )
    # Older deployments allowed only one active run for an entire Work Lot. Cell
    # generation is now independent after the identity anchor is ready, so retain
    # uniqueness at the target-cell level instead.
    if hasattr(runs, "drop_index"):
        try:
            await runs.drop_index("work_lot_generation_runs_one_active")
        except (OperationFailure, KeyError):
            pass
    await runs.create_index(
        [("workLotId", 1), ("taskId", 1), ("viewName", 1)],
        unique=True,
        partialFilterExpression={
            "status": {"$in": ["queued", "preparing", "phase_anchor", "phase_remaining", "paused"]}
        },
        name="work_lot_generation_runs_one_active_target",
    )
    await attempts.create_index(
        [("runId", 1), ("phase", 1), ("createdAt", 1)],
        name="work_lot_generation_attempts_run_phase",
    )
    await attempts.create_index(
        [("taskId", 1), ("viewName", 1)],
        unique=True,
        partialFilterExpression={
            "status": {"$in": ["queued", "claimed", "generating", "submitted"]}
        },
        name="work_lot_generation_attempts_one_active_task_cell",
    )
    await attempts.create_index(
        [("taskId", 1), ("viewName", 1), ("version", 1)],
        unique=True,
        name="work_lot_generation_attempts_cell_version",
    )
    await attempts.create_index("leaseUntil", name="work_lot_generation_attempts_lease")
    await attempts.create_index(
        [("runId", 1), ("status", 1)], name="work_lot_generation_attempts_run_status"
    )
    await attempts.create_index(
        [("workLotId", 1), ("updatedAt", 1)], name="work_lot_generation_attempts_changes"
    )
    await attempts.create_index("updatedAt", name="work_lot_generation_attempts_updated")
    await _ensure_work_lot_operation_indexes(db)
    await _ensure_analytics_indexes(db)
    await _ensure_lot_setup_indexes(db)
    await _ensure_live_indexes(db)
    await _ensure_signup_request_indexes(db)
    await _ensure_client_revision_indexes(db)
    await _ensure_batch_version_indexes(db)
    try:
        outputs = db[TASK_OUTPUTS]
    except KeyError:
        return
    await outputs.create_index(
        [("lotItemId", 1), ("version", -1)],
        name="task_outputs_lot_item_version",
    )
    await outputs.create_index(
        [("taskId", 1), ("viewName", 1), ("createdAt", -1)],
        name="task_outputs_task_view_history",
    )
    await outputs.create_index("createdAt", name="task_outputs_created")


async def _ensure_analytics_indexes(db: AsyncIOMotorDatabase) -> None:
    """The dated reads behind Super Admin Analytics (services/analytics/events.py); the
    other sources it reads (task_outputs.createdAt, qc_reviews.reviewedAt,
    ai_usage_logs.occurredAt) are indexed above."""
    specs = [
        # Submissions to QC and Team Leader decisions, by action within a date range.
        (AUDIT_LOGS, [("action", 1), ("occurredAt", 1)], "audit_logs_action_occurred_at", {}),
        # SKUs received per client/brand.
        (SKUS, [("createdAt", 1)], "skus_created", {}),
        # Every assignment in a range, whatever its purpose.
        (TASK_ASSIGNMENTS, [("assignedAt", 1)], "task_assignments_assigned_at", {}),
        # Employee reviews of Team Leader work; most items are never reviewed.
        (WORK_LOT_ITEMS, [("reviewedAt", 1)], "work_lot_items_reviewed_at", {"sparse": True}),
    ]
    for collection_name, keys, name, options in specs:
        try:
            collection = db[collection_name]
        except KeyError:
            continue
        await collection.create_index(keys, name=name, **options)


async def _ensure_live_indexes(db: AsyncIOMotorDatabase) -> None:
    """The Super Admin Live page: active and recently finished generation across every Work
    Lot and project, and Live's own history (snapshots, deleted sources)."""
    specs = [
        (
            WORK_LOT_GENERATION_RUNS,
            [("status", 1), ("updatedAt", -1)],
            "work_lot_generation_runs_status_updated",
            {},
        ),
        (JOBS, [("jobType", 1), ("status", 1), ("updatedAt", -1)], "jobs_type_status_updated", {}),
        (LIVE_HISTORY, [("sourceKey", 1)], "live_history_source_unique", {"unique": True}),
        (LIVE_HISTORY, [("finishedAt", -1)], "live_history_finished", {}),
        # A deleted snapshot's source stays skipped for longer than history can be kept.
        (
            LIVE_HISTORY_DELETED,
            [("deletedAt", 1)],
            "live_history_deleted_expiry",
            {"expireAfterSeconds": 400 * 24 * 3600},
        ),
    ]
    for collection_name, keys, name, options in specs:
        try:
            collection = db[collection_name]
        except KeyError:
            continue
        await collection.create_index(keys, name=name, **options)


async def _ensure_signup_request_indexes(db: AsyncIOMotorDatabase) -> None:
    """One waiting request per email, the Super Admin's list, the hourly limit, and rejected
    requests (which still hold a password hash) removing themselves after 30 days."""
    try:
        requests = db[SIGNUP_REQUESTS]
    except KeyError:
        return
    await requests.create_index(
        "email",
        name="signup_requests_pending_email",
        unique=True,
        partialFilterExpression={"status": "pending"},
    )
    # Not on `email` alone: older MongoDB refuses a second index with the same keys.
    await requests.create_index([("email", 1), ("status", 1)], name="signup_requests_email_status")
    await requests.create_index(
        [("status", 1), ("createdAt", 1)], name="signup_requests_status_created"
    )
    await requests.create_index("createdAt", name="signup_requests_created")
    await requests.create_index(
        "rejectedAt", name="signup_requests_rejected_expiry", expireAfterSeconds=30 * 24 * 3600
    )


async def _ensure_batch_version_indexes(db: AsyncIOMotorDatabase) -> None:
    """The Batch tab's change check (tasks.get_batch_version) reads, per collection, a
    project's count and newest `updatedAt`; each is one index range. `skus` gets its
    first `projectId` index here, which `list_for_project` uses too."""
    for collection_name, name in (
        (TASKS, "tasks_project_updated"),
        (SKUS, "skus_project_updated"),
        (WORK_LOTS, "work_lots_project_updated"),
        (ASSIGNMENT_LOTS, "assignment_lots_project_updated"),
    ):
        try:
            collection = db[collection_name]
        except KeyError:
            continue
        await collection.create_index([("projectId", 1), ("updatedAt", -1)], name=name)


async def _ensure_client_revision_indexes(db: AsyncIOMotorDatabase) -> None:
    """A project's revision rounds, newest first, and at most one open round per project
    (so a double click or two tabs cannot open two)."""
    try:
        revisions = db[CLIENT_REVISIONS]
    except KeyError:
        return
    await revisions.create_index(
        [("projectId", 1), ("createdAt", -1)], name="client_revisions_project_created"
    )
    await revisions.create_index(
        "projectId",
        name="client_revisions_one_open_per_project",
        unique=True,
        partialFilterExpression={"status": "open"},
    )


async def _ensure_lot_setup_indexes(db: AsyncIOMotorDatabase) -> None:
    """Lot Setups and their own master prompts, sections, reference images and background
    pools, plus the
    `setupId` links (absent - the project's own setup - on almost every lot)."""
    specs = [
        (LOT_SETUPS, [("projectId", 1), ("createdAt", -1)], "lot_setups_project_created", {}),
        (
            LOT_SETUP_MASTER_PROMPTS,
            [("setupId", 1), ("viewName", 1), ("version", -1)],
            "lot_setup_master_prompts_view_version",
            {},
        ),
        (LOT_SETUP_SECTIONS, [("setupId", 1), ("order", 1)], "lot_setup_sections_order", {}),
        (
            LOT_SETUP_REFERENCE_IMAGES,
            [("setupId", 1), ("createdAt", -1)],
            "lot_setup_reference_images_created",
            {},
        ),
        # One pool per kind per setup, as `project_background_kind_unique` is per project.
        (
            LOT_SETUP_BACKGROUNDS,
            [("setupId", 1), ("kind", 1)],
            "lot_setup_backgrounds_kind_unique",
            {"unique": True},
        ),
        (TASKS, [("projectId", 1), ("setupId", 1)], "tasks_project_setup", {}),
        (WORK_LOTS, [("setupId", 1)], "work_lots_setup", {"sparse": True}),
        (ASSIGNMENT_LOTS, [("setupId", 1)], "assignment_lots_setup", {"sparse": True}),
    ]
    for collection_name, keys, name, options in specs:
        try:
            collection = db[collection_name]
        except KeyError:
            continue
        await collection.create_index(keys, name=name, **options)


async def _ensure_work_lot_operation_indexes(db: AsyncIOMotorDatabase) -> None:
    try:
        operations = db[WORK_LOT_OPERATIONS]
    except KeyError:
        operations = None
    if operations is not None:
        # One active lot-wide change per Work Lot (and one of each download): `lockKey`
        # exists only while an operation is queued or running.
        await operations.create_index(
            "lockKey", unique=True, sparse=True, name="work_lot_operations_lock"
        )
        await operations.create_index(
            [("workLotId", 1), ("status", 1), ("createdAt", 1)],
            name="work_lot_operations_work_lot_status",
        )
        await operations.create_index(
            "artifactExpiresAt", sparse=True, name="work_lot_operations_artifact_expiry"
        )
    try:
        uploads = db[WORK_LOT_UPLOADS]
    except KeyError:
        return
    await uploads.create_index(
        [("workLotId", 1), ("requestedBy", 1), ("fingerprint", 1), ("status", 1)],
        name="work_lot_uploads_resume",
    )
