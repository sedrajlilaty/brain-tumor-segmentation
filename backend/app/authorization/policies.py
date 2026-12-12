"""Resource and lifecycle checks layered on top of project RBAC."""

from uuid import UUID

from .contracts import Permission, ProjectAccess, Role
from .errors import AuthorizationDenied, HiddenResource, InvalidTransition
from .matrix import permits

MUTATING_PERMISSIONS = frozenset({
    Permission.PROJECT_EDIT, Permission.MEMBERSHIP_ADMIN, Permission.RESEARCH_WRITE,
    Permission.ARTIFACT_REGISTER, Permission.ANALYSIS_SUBMIT,
    Permission.ANALYSIS_CANCEL, Permission.NOTE_WRITE, Permission.ARCHIVE,
})


def require_permission(access: ProjectAccess, permission: Permission) -> None:
    if not permits(access.role, permission):
        raise AuthorizationDenied()
    if access.project_archived:
        if permission in MUTATING_PERMISSIONS:
            raise AuthorizationDenied()
        if access.role is not Role.OWNER:
            # Archived history is an explicit Owner-only path.
            raise HiddenResource()


def require_resource_project(access: ProjectAccess, resource_project_id: UUID) -> None:
    if resource_project_id != access.project_id:
        raise HiddenResource()


def require_mutable(access: ProjectAccess, *, archived: bool) -> None:
    if access.project_archived or archived:
        raise AuthorizationDenied()


def require_note_author(access: ProjectAccess, author_user_id: UUID) -> None:
    if access.principal.user_id != author_user_id:
        raise AuthorizationDenied()


def require_run_cancellation(access: ProjectAccess, requester_user_id: UUID, state: str) -> None:
    if state not in {"queued", "running"}:
        raise InvalidTransition()
    if access.role is Role.RESEARCHER and access.principal.user_id != requester_user_id:
        raise AuthorizationDenied()


ANALYSIS_TRANSITIONS = {
    "queued": frozenset({"running", "cancelled"}),
    "running": frozenset({"succeeded", "failed", "cancelled"}),
    "succeeded": frozenset(), "failed": frozenset(), "cancelled": frozenset(),
}


def require_analysis_transition(current: str, target: str) -> None:
    if target not in ANALYSIS_TRANSITIONS.get(current, frozenset()):
        raise InvalidTransition()
