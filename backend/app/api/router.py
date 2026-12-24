from fastapi import APIRouter

from app.api.routes import (
    ai_usage,
    analytics,
    assignment_lots,
    audit,
    auth,
    backgrounds,
    brands,
    client_revisions,
    clients,
    delivery,
    drive,
    final_approvals,
    guidelines,
    health,
    jobs,
    live,
    lot_setups,
    lot_status,
    lots,
    master_prompts,
    new_qc,
    notifications,
    operations,
    performance,
    projects,
    qc,
    qc_create_own,
    qc_v2,
    reference_images,
    reports,
    sections,
    skus,
    system,
    task_outputs,
    tasks,
    users,
)

api_router = APIRouter()

api_router.include_router(health.router, tags=["health"])
api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(backgrounds.router, tags=["backgrounds"])
api_router.include_router(users.router, prefix="/users", tags=["users"])
api_router.include_router(system.router, prefix="/system", tags=["system"])
api_router.include_router(clients.router, prefix="/clients", tags=["clients"])
api_router.include_router(brands.router, prefix="/brands", tags=["brands"])
api_router.include_router(projects.router, prefix="/projects", tags=["projects"])
api_router.include_router(sections.router, tags=["sections"])
api_router.include_router(guidelines.router, tags=["guidelines"])
api_router.include_router(reference_images.router, tags=["reference-images"])
api_router.include_router(master_prompts.router, tags=["master-prompts"])
api_router.include_router(lot_setups.router, tags=["lot-setups"])
api_router.include_router(drive.router, tags=["drive"])
api_router.include_router(skus.router, tags=["skus"])
api_router.include_router(task_outputs.router, tags=["task-outputs"])
api_router.include_router(tasks.router, tags=["tasks"])
api_router.include_router(final_approvals.router, tags=["final-approvals"])
api_router.include_router(client_revisions.router, tags=["client-revisions"])
api_router.include_router(lot_status.router, tags=["lot-status"])
api_router.include_router(assignment_lots.router, tags=["assignment-lots"])
api_router.include_router(lots.router, tags=["lots"])
api_router.include_router(qc.router, prefix="/qc", tags=["qc"])
api_router.include_router(qc_create_own.router, prefix="/qc/create-own", tags=["qc-create-own"])
api_router.include_router(new_qc.router, prefix="/new-qc", tags=["new-qc"])
api_router.include_router(qc_v2.router, prefix="/qc-v2", tags=["qc-v2"])
api_router.include_router(delivery.router, prefix="/delivery", tags=["delivery"])
api_router.include_router(notifications.router, prefix="/notifications", tags=["notifications"])
api_router.include_router(ai_usage.router, prefix="/ai-usage", tags=["ai-usage"])
api_router.include_router(performance.router, prefix="/performance", tags=["performance"])
api_router.include_router(operations.router, prefix="/operations", tags=["operations"])
api_router.include_router(analytics.router, prefix="/analytics", tags=["analytics"])
api_router.include_router(reports.router, prefix="/reports", tags=["reports"])
api_router.include_router(audit.router, prefix="/audit", tags=["audit"])
api_router.include_router(jobs.router, prefix="/jobs", tags=["jobs"])
api_router.include_router(live.router, prefix="/live", tags=["live"])
