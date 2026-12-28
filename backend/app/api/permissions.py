"""Declarative role-permission table, mirroring the BRD's role-permission matrix
(BRD 40) directly, instead of one-off boolean dependencies per role (which is what
the reference app does with its two-role user/admin model - that doesn't scale to
four roles with fine-grained per-feature combinations).

Row-level scoping (which *rows* a role sees, not just which *endpoints* it may call)
is a separate concern - see api/scope.py.
"""

from typing import Annotated

from fastapi import Depends, HTTPException, status

from app.api.deps import CurrentUser
from app.models.schemas.auth import UserPublic

PERMISSIONS: dict[str, set[str]] = {
    "user.manage": {"super_admin"},
    "client.manage": {"super_admin"},
    "client.view": {"super_admin", "team_leader"},
    "brand.manage": {"super_admin", "team_leader"},
    "brand.view": {"super_admin", "team_leader", "qc", "employee"},
    "project.create": {"team_leader"},
    "project.edit": {"team_leader"},
    "project.view": {"super_admin", "team_leader", "qc", "employee"},
    "drive.setup": {"super_admin", "team_leader"},
    "guideline.upload": {"team_leader"},
    "section.manage": {"team_leader"},
    "reference_image.manage": {"team_leader"},
    "background.manage": {"team_leader"},
    "background.view": {"super_admin", "team_leader", "qc", "employee"},
    "master_prompt.edit": {"team_leader"},
    "master_prompt.view": {"super_admin", "team_leader", "qc", "employee"},
    # A lot's own setup, for projects whose source holds several product types.
    "lot_setup.manage": {"team_leader"},
    "lot_setup.view": {"super_admin", "team_leader", "qc", "employee"},
    "task.distribute": {"team_leader"},
    "task.view": {"super_admin", "team_leader", "qc", "employee"},
    "lot.manage": {"employee", "team_leader"},
    "task.execute": {"employee", "team_leader"},
    "task.approve_prompt": {"team_leader", "super_admin"},
    "task.final_approve": {"team_leader", "super_admin"},
    # Sending delivered SKUs back for the client's changes (services/client_revision.py).
    "project.client_revision": {"team_leader", "super_admin"},
    "lot_status.view": {"team_leader", "super_admin"},
    "qc.review": {"qc"},
    "qc.policy.manage": {"qc"},
    "delivery.trigger": {"qc"},
    "notification.view": {"super_admin", "team_leader", "qc", "employee"},
    "cost_dashboard.global": {"super_admin"},
    "cost_dashboard.project": {"super_admin", "team_leader"},
    "performance_dashboard.global": {"super_admin"},
    "operations_dashboard.global": {"super_admin"},
    "analytics.view": {"super_admin"},
    # The Live page: what is generating now, its controls, and Live's own history.
    "live.view": {"super_admin"},
    "live.control": {"super_admin"},
    "audit.global": {"super_admin"},
    "audit.project": {"super_admin", "team_leader"},
    "audit.own": {"super_admin", "team_leader", "qc", "employee"},
    "job.view": {"super_admin", "team_leader"},
    "system.lockdown": {"super_admin"},
}


def require_permission(action: str):
    async def _check(user: CurrentUser) -> UserPublic:
        allowed = PERMISSIONS.get(action)
        if allowed is None:
            raise RuntimeError(f"Unknown permission action '{action}' - add it to PERMISSIONS.")
        if user.role not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{user.role}' cannot perform '{action}'.",
            )
        return user

    return Depends(_check)


def require_role(*roles: str):
    async def _check(user: CurrentUser) -> UserPublic:
        if user.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{user.role}' is not permitted here.",
            )
        return user

    return Depends(_check)


SuperAdminUser = Annotated[UserPublic, require_role("super_admin")]
