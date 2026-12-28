from typing import Any

from bson import ObjectId

from app.models.schemas.audit import AuditLogPublic
from app.models.schemas.auth import SignupRequestPublic, UserPublic
from app.models.schemas.clients_brands_projects import BrandPublic, ClientPublic, ProjectPublic
from app.models.schemas.drive import GoogleDriveMappingPublic
from app.models.schemas.guidelines_sections import (
    ProjectGuidelinePublic,
    ProjectSectionPublic,
    ReferenceImagePublic,
)
from app.models.schemas.jobs import JobPublic
from app.models.schemas.lot_setups import LotSetupPublic
from app.models.schemas.master_prompts import MasterPromptPublic
from app.models.schemas.notifications import NotificationPublic
from app.models.schemas.qc import QcReviewPublic
from app.models.schemas.skus import SkuImagePublic, SkuPublic
from app.models.schemas.tasks_lots import (
    LotItemPublic,
    LotPublic,
    TaskAssignmentPublic,
    TaskOutputPublic,
    TaskPublic,
    ViewPlan,
    ViewReferenceSelection,
)


def object_id_to_str(value: ObjectId | str) -> str:
    return str(value)


def as_object_id(value: str) -> ObjectId:
    return ObjectId(value)


def _optional_id(value: ObjectId | str | None) -> str | None:
    return object_id_to_str(value) if value is not None else None


def user_to_public(document: dict[str, Any]) -> UserPublic:
    return UserPublic(
        id=object_id_to_str(document["_id"]),
        email=document["email"],
        name=document["name"],
        role=document["role"],
        status=document.get("status") or "active",
        mustChangePassword=document.get("mustChangePassword", False),
        createdBy=_optional_id(document.get("createdBy")),
        seenTutorials=list(document.get("seenTutorials") or []),
        createdAt=document["createdAt"],
        updatedAt=document["updatedAt"],
    )


def signup_request_to_public(document: dict[str, Any]) -> SignupRequestPublic:
    return SignupRequestPublic(
        id=object_id_to_str(document["_id"]),
        name=document["name"],
        email=document["email"],
        createdAt=document["createdAt"],
    )


def client_to_public(document: dict[str, Any]) -> ClientPublic:
    return ClientPublic(
        id=object_id_to_str(document["_id"]),
        name=document["name"],
        status=document.get("status") or "active",
        createdBy=object_id_to_str(document["createdBy"]),
        createdAt=document["createdAt"],
        updatedAt=document["updatedAt"],
    )


def brand_to_public(document: dict[str, Any]) -> BrandPublic:
    return BrandPublic(
        id=object_id_to_str(document["_id"]),
        clientId=object_id_to_str(document["clientId"]),
        name=document["name"],
        createdAt=document["createdAt"],
    )


def normalize_project_views(raw_views: list[Any]) -> list[dict[str, Any]]:
    # Pre-existing projects may still have `views` stored as the old plain-string
    # shape (from before output-folder-name/required were added) - normalize rather
    # than letting Pydantic validation crash on them.
    normalized = []
    for view in raw_views:
        if isinstance(view, dict):
            name = view.get("name", "")
            normalized.append(
                {
                    **view,
                    "backgroundKind": view.get("backgroundKind")
                    or ("lifestyle" if name.casefold() == "lifestyle" else "ecom"),
                }
            )
        else:
            normalized.append(
                {
                    "name": view,
                    "outputFolderName": "",
                    "required": view == "Front",
                    "backgroundKind": (
                        "lifestyle" if str(view).casefold() == "lifestyle" else "ecom"
                    ),
                }
            )
    return normalized


def project_to_public(document: dict[str, Any]) -> ProjectPublic:
    return ProjectPublic(
        id=object_id_to_str(document["_id"]),
        clientId=object_id_to_str(document["clientId"]),
        brandId=object_id_to_str(document["brandId"]),
        teamLeaderId=object_id_to_str(document["teamLeaderId"]),
        name=document["name"],
        description=document.get("description"),
        sourceDriveLink=document["sourceDriveLink"],
        destinationDriveLink=document["destinationDriveLink"],
        driveSyncStatus=document.get("driveSyncStatus") or "not_started",
        driveSyncError=document.get("driveSyncError"),
        driveSyncProgress=document.get("driveSyncProgress"),
        status=document.get("status") or "draft",
        startDate=document.get("startDate"),
        targetCompletionDate=document.get("targetCompletionDate"),
        views=normalize_project_views(document.get("views") or []),
        generationPolicy=document.get("generationPolicy") or {},
        createdAt=document["createdAt"],
        updatedAt=document["updatedAt"],
    )


def lot_setup_to_public(document: dict[str, Any]) -> LotSetupPublic:
    copied_from = document.get("copiedFrom")
    return LotSetupPublic(
        id=object_id_to_str(document["_id"]),
        projectId=object_id_to_str(document["projectId"]),
        name=document["name"],
        productType=document.get("productType"),
        views=normalize_project_views(document.get("views") or []),
        generationPolicy=document.get("generationPolicy") or {},
        status=document.get("status") or "draft",
        copiedFrom=(
            {"kind": copied_from["kind"], "id": object_id_to_str(copied_from["id"])}
            if copied_from
            else None
        ),
        copyError=document.get("copyError"),
        ownerAssignmentLotId=_optional_id(document.get("ownerAssignmentLotId")),
        createdBy=object_id_to_str(document["createdBy"]),
        version=document.get("version", 1),
        createdAt=document["createdAt"],
        updatedAt=document["updatedAt"],
    )


def project_guideline_to_public(document: dict[str, Any]) -> ProjectGuidelinePublic:
    return ProjectGuidelinePublic(
        id=object_id_to_str(document["_id"]),
        projectId=object_id_to_str(document["projectId"]),
        pdfFileKey=document["pdfFileKey"],
        extractedText=document.get("extractedText"),
        aiExtraction=document.get("aiExtraction"),
        processingStatus=document.get("processingStatus") or "queued",
        processingStage=document.get("processingStage") or "queued",
        processingError=document.get("processingError"),
        analysisJobId=(
            object_id_to_str(document["analysisJobId"]) if document.get("analysisJobId") else None
        ),
        pageCount=document.get("pageCount"),
        characterCount=document.get("characterCount"),
        extractedTextTruncated=bool(document.get("extractedTextTruncated")),
        textArtifactKeys=document.get("textArtifactKeys") or [],
        progress=document.get("progress") or {},
        failedChunkIndexes=document.get("failedChunkIndexes") or [],
        pageErrorCount=document.get("pageErrorCount") or 0,
        processingTimings=document.get("processingTimings") or {},
        pageErrors=document.get("pageErrors") or [],
        queuedAt=document.get("queuedAt"),
        startedAt=document.get("startedAt"),
        completedAt=document.get("completedAt"),
        updatedAt=document.get("updatedAt"),
        createdAt=document["createdAt"],
    )


def project_section_to_public(document: dict[str, Any]) -> ProjectSectionPublic:
    return ProjectSectionPublic(
        id=object_id_to_str(document["_id"]),
        projectId=object_id_to_str(document["projectId"]),
        name=document["name"],
        description=document.get("description"),
        keywords=document.get("keywords", []),
        referenceImageIds=[object_id_to_str(i) for i in document.get("referenceImageIds", [])],
        suggestedPrompt=document.get("suggestedPrompt"),
        contentRules=document.get("contentRules"),
        imageGuidelines=document.get("imageGuidelines"),
        visualPrompt=document.get("visualPrompt"),
        visualPromptImageIds=[
            object_id_to_str(i) for i in document.get("visualPromptImageIds", [])
        ],
        visualPromptSourceImageIds=[
            object_id_to_str(i) for i in document.get("visualPromptSourceImageIds", [])
        ],
        visualPromptStatus=document.get("visualPromptStatus") or "not_generated",
        visualPromptError=document.get("visualPromptError"),
        visualPromptGeneratedAt=document.get("visualPromptGeneratedAt"),
        visualPromptModelProvider=document.get("visualPromptModelProvider"),
        visualPromptModelName=document.get("visualPromptModelName"),
        applicableViews=document.get("applicableViews") or [],
        promptBucket=document.get("promptBucket"),
        order=document.get("order", 0),
        source=document.get("source") or "manual",
        createdAt=document["createdAt"],
        updatedAt=document["updatedAt"],
    )


def reference_image_to_public(document: dict[str, Any]) -> ReferenceImagePublic:
    original_file_key = document["originalFileKey"]
    inferred_source_type = (
        "guideline_pdf" if original_file_key.endswith("-guideline.jpg") else "manual_upload"
    )
    source_type = document.get("sourceType") or inferred_source_type
    mapping_status = document.get("mappingStatus")
    if not mapping_status:
        if document.get("sectionId"):
            mapping_status = "auto_mapped" if source_type == "guideline_pdf" else "manual_mapped"
        else:
            mapping_status = "unmapped"
    return ReferenceImagePublic(
        id=object_id_to_str(document["_id"]),
        projectId=object_id_to_str(document["projectId"]),
        sectionId=_optional_id(document.get("sectionId")),
        originalFileKey=original_file_key,
        editedFileKey=document.get("editedFileKey"),
        editType=document.get("editType"),
        sourceType=source_type,
        pdfImageIndex=document.get("pdfImageIndex"),
        pdfPageNumber=document.get("pdfPageNumber"),
        mappingStatus=mapping_status,
        createdAt=document["createdAt"],
        faceReference=bool(document.get("faceReference")),
        faceReferenceOrder=(
            document.get("faceReferenceOrder") if document.get("faceReference") else None
        ),
    )


def master_prompt_to_public(document: dict[str, Any]) -> MasterPromptPublic:
    return MasterPromptPublic(
        id=object_id_to_str(document["_id"]),
        projectId=object_id_to_str(document["projectId"]),
        version=document["version"],
        content=document["content"],
        changeSummary=document.get("changeSummary"),
        isActive=document.get("isActive", False),
        createdBy=object_id_to_str(document["createdBy"]),
        createdAt=document["createdAt"],
        viewName=document.get("viewName"),
    )


def sku_to_public(document: dict[str, Any]) -> SkuPublic:
    return SkuPublic(
        id=object_id_to_str(document["_id"]),
        projectId=object_id_to_str(document["projectId"]),
        skuCode=document["skuCode"],
        skuName=document.get("skuName"),
        category=document.get("category"),
        subcategory=document.get("subcategory"),
        sourceDriveFolderId=document["sourceDriveFolderId"],
        destinationDriveFolderId=document.get("destinationDriveFolderId"),
        parentFolderId=document.get("parentFolderId"),
        assignedEmployeeId=_optional_id(document.get("assignedEmployeeId")),
        taskId=_optional_id(document.get("taskId")),
        status=document.get("status") or "new",
        qcReworkSummary=document.get("qcReworkSummary"),
        previewImage=document.get("previewImage"),
        createdAt=document["createdAt"],
        updatedAt=document["updatedAt"],
    )


def sku_image_to_public(document: dict[str, Any]) -> SkuImagePublic:
    return SkuImagePublic(
        id=object_id_to_str(document["_id"]),
        skuId=object_id_to_str(document["skuId"]),
        sourceDriveFileId=document["sourceDriveFileId"],
        fileName=document["fileName"],
        mimeType=document["mimeType"],
        contentUrl=document.get("contentUrl") or f"/api/sku-images/{document['_id']}/content",
        createdAt=document["createdAt"],
    )


def _view_plan_to_public(plan: dict[str, Any]) -> ViewPlan:
    finalized = plan.get("finalizedPrompt")
    approved = plan.get("approvedPrompt")
    if not finalized:
        status = "not_finalized"
    elif plan.get("approvalRequired") is False:
        status = "finalized_ready"
    elif finalized == approved:
        status = "approved"
    else:
        status = "pending_approval"
    return ViewPlan(
        viewName=plan["viewName"],
        skuImageSelections=plan.get("skuImageSelections", []),
        referenceSelections=[
            ViewReferenceSelection(referenceImageId=s["referenceImageId"], role=s["role"])
            for s in plan.get("referenceSelections", [])
        ],
        aiDraftedPrompt=plan.get("aiDraftedPrompt"),
        employeeEditedPrompt=plan.get("employeeEditedPrompt"),
        finalizedPrompt=finalized,
        approvedPrompt=approved,
        approvalRequired=plan.get("approvalRequired", True),
        promptApprovedBy=_optional_id(plan.get("promptApprovedBy")),
        promptApprovedAt=plan.get("promptApprovedAt"),
        changesRequestedReason=plan.get("changesRequestedReason"),
        generationStatus=plan.get("generationStatus", "pending"),
        generationError=plan.get("generationError"),
        generationVersion=plan.get("generationVersion", 0),
        activeAttemptId=plan.get("activeAttemptId"),
        activeGenerationToken=plan.get("activeGenerationToken"),
        dependencyState=plan.get("dependencyState"),
        stalenessReason=plan.get("stalenessReason"),
        promptApprovalStatus=status,
    )


def task_to_public(document: dict[str, Any]) -> TaskPublic:
    return TaskPublic(
        id=object_id_to_str(document["_id"]),
        projectId=object_id_to_str(document["projectId"]),
        skuId=object_id_to_str(document["skuId"]),
        assignedEmployeeId=_optional_id(document.get("assignedEmployeeId")),
        assignmentLotId=_optional_id(document.get("assignmentLotId")),
        assignmentPurpose=document.get("assignmentPurpose") or "generation",
        setupId=_optional_id(document.get("setupId")),
        executionOwnerId=_optional_id(
            document.get("executionOwnerId") or document.get("assignedEmployeeId")
        ),
        executionOwnerRole=document.get("executionOwnerRole") or "employee",
        sourceWorkLotId=_optional_id(document.get("sourceWorkLotId")),
        priority=document.get("priority") or "normal",
        dueDate=document.get("dueDate"),
        status=document.get("status") or "created",
        requiredViews=document.get("requiredViews", []),
        viewPlans=[_view_plan_to_public(p) for p in document.get("viewPlans", [])],
        skuImageVariants=document.get("skuImageVariants") or {},
        backgroundAssignments=document.get("backgroundAssignments") or {},
        qcReworkSummary=document.get("qcReworkSummary"),
        clientRevisionRound=_open_client_revision_round(document),
        completedAt=document.get("completedAt"),
        createdAt=document["createdAt"],
        updatedAt=document["updatedAt"],
    )


def _open_client_revision_round(document: dict[str, Any]) -> int | None:
    revision = document.get("clientRevision") or {}
    return revision.get("round") if revision.get("status") == "open" else None


def task_assignment_to_public(document: dict[str, Any]) -> TaskAssignmentPublic:
    return TaskAssignmentPublic(
        id=object_id_to_str(document["_id"]),
        taskId=object_id_to_str(document["taskId"]),
        employeeId=_optional_id(document.get("employeeId")),
        assigneeId=_optional_id(document.get("assigneeId") or document.get("employeeId")),
        assigneeRole=document.get("assigneeRole") or "employee",
        purpose=document.get("purpose") or "generation",
        assignedBy=object_id_to_str(document["assignedBy"]),
        assignedAt=document["assignedAt"],
        reassignedFrom=_optional_id(document.get("reassignedFrom")),
        assignmentLotId=_optional_id(document.get("assignmentLotId")),
        sourceWorkLotId=_optional_id(document.get("sourceWorkLotId")),
    )


def lot_to_public(document: dict[str, Any]) -> LotPublic:
    return LotPublic(
        id=object_id_to_str(document["_id"]),
        taskId=object_id_to_str(document["taskId"]),
        workLotId=_optional_id(document.get("workLotId")),
        name=document["name"],
        views=document.get("views", []),
        status=document.get("status") or "created",
        startedAt=document.get("startedAt"),
        completedAt=document.get("completedAt"),
        submittedAt=document.get("submittedAt"),
        createdAt=document["createdAt"],
    )


def lot_item_to_public(document: dict[str, Any]) -> LotItemPublic:
    return LotItemPublic(
        id=object_id_to_str(document["_id"]),
        lotId=object_id_to_str(document["lotId"]),
        viewName=document["viewName"],
        outputId=_optional_id(document.get("outputId")),
        status=document.get("status") or "pending",
        createdAt=document["createdAt"],
        updatedAt=document["updatedAt"],
    )


def task_output_to_public(document: dict[str, Any]) -> TaskOutputPublic:
    return TaskOutputPublic(
        id=object_id_to_str(document["_id"]),
        taskId=object_id_to_str(document["taskId"]),
        lotId=object_id_to_str(document["lotId"]),
        lotItemId=object_id_to_str(document["lotItemId"]),
        viewName=document["viewName"],
        version=document["version"],
        fileKey=document["fileKey"],
        driveFileId=document.get("driveFileId"),
        aiModel=document.get("aiModel"),
        aiProvider=document.get("aiProvider"),
        generationMode=document.get("generationMode"),
        aiCostUsd=document.get("aiCostUsd"),
        generationConfiguration=document.get("generationConfiguration") or {},
        contentType=document.get("contentType"),
        width=document.get("width"),
        height=document.get("height"),
        isRegeneration=document.get("isRegeneration", False),
        regenerationReason=document.get("regenerationReason"),
        previousOutputId=_optional_id(document.get("previousOutputId")),
        generatedBy=object_id_to_str(document["generatedBy"]),
        sourceType=document.get("sourceType") or "ai_generation",
        createdAt=document["createdAt"],
    )


def qc_review_to_public(document: dict[str, Any]) -> QcReviewPublic:
    return QcReviewPublic(
        id=object_id_to_str(document["_id"]),
        taskId=object_id_to_str(document["taskId"]),
        reviewedBy=object_id_to_str(document["reviewedBy"]),
        decision=document["decision"],
        rejectionReason=document.get("rejectionReason"),
        comments=document.get("comments"),
        specificIssue=document.get("specificIssue"),
        requiredCorrection=document.get("requiredCorrection"),
        aiEvaluationId=_optional_id(document.get("aiEvaluationId")),
        evidenceStage=document.get("evidenceStage", "manual"),
        aiStatus=document.get("aiStatus"),
        aiOverallScore=document.get("aiOverallScore"),
        aiOverallStatus=document.get("aiOverallStatus"),
        decidedWithoutCompleteAi=document.get("decidedWithoutCompleteAi", False),
        viewDecisions=document.get("viewDecisions") or [],
        reviewRound=document.get("reviewRound", 1),
        reviewedAt=document["reviewedAt"],
    )


def drive_mapping_to_public(document: dict[str, Any]) -> GoogleDriveMappingPublic:
    return GoogleDriveMappingPublic(
        id=object_id_to_str(document["_id"]),
        projectId=object_id_to_str(document["projectId"]),
        skuId=_optional_id(document.get("skuId")),
        sourceFolderId=document["sourceFolderId"],
        destinationFolderId=document["destinationFolderId"],
        folderType=document["folderType"],
        createdAt=document["createdAt"],
    )


def notification_to_public(
    document: dict[str, Any], *, target_path: str | None = None
) -> NotificationPublic:
    return NotificationPublic(
        id=object_id_to_str(document["_id"]),
        userId=object_id_to_str(document["userId"]),
        type=document["type"],
        title=document["title"],
        body=document.get("body"),
        relatedEntityType=document.get("relatedEntity", {}).get("type"),
        relatedEntityId=document.get("relatedEntity", {}).get("id"),
        targetPath=target_path,
        isRead=document.get("isRead", False),
        createdAt=document["createdAt"],
    )


def _audit_value(value: Any) -> Any:
    """Recorded old/new values may hold database ids (e.g. selected image ids); they
    must reach the API as strings or the whole audit log fails to serialize."""
    if isinstance(value, dict):
        return {str(key): _audit_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_audit_value(item) for item in value]
    if isinstance(value, ObjectId):
        return str(value)
    return value


def audit_log_to_public(document: dict[str, Any]) -> AuditLogPublic:
    return AuditLogPublic(
        id=object_id_to_str(document["_id"]),
        userId=object_id_to_str(document["userId"]),
        userRole=document["userRole"],
        action=document["action"],
        entityType=document["entityType"],
        entityId=object_id_to_str(document["entityId"]),
        oldValue=_audit_value(document.get("oldValue")),
        newValue=_audit_value(document.get("newValue")),
        occurredAt=document["occurredAt"],
    )


def job_to_public(document: dict[str, Any]) -> JobPublic:
    related_entity = document.get("relatedEntity") or {}
    return JobPublic(
        id=object_id_to_str(document["_id"]),
        jobType=document["jobType"],
        status=document.get("status") or "queued",
        relatedEntityType=related_entity.get("type"),
        relatedEntityId=related_entity.get("id"),
        error=document.get("error"),
        attempts=document.get("attempts", 0),
        progress=document.get("progress") or {},
        createdAt=document["createdAt"],
        updatedAt=document["updatedAt"],
    )
