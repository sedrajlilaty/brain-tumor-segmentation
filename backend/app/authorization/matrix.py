"""The approved AUTH_DESIGN role-to-permission matrix."""

from .contracts import Permission, Role

_READ = frozenset({
    Permission.PROJECT_READ, Permission.MEMBERSHIP_READ_OWN,
    Permission.RESEARCH_READ, Permission.ARTIFACT_READ,
    Permission.ANALYSIS_READ, Permission.NOTE_READ,
})

ROLE_PERMISSIONS: dict[Role, frozenset[Permission]] = {
    Role.VIEWER: _READ,
    Role.RESEARCHER: _READ | frozenset({
        Permission.RESEARCH_WRITE, Permission.ARTIFACT_REGISTER,
        Permission.ANALYSIS_SUBMIT, Permission.ANALYSIS_CANCEL,
        Permission.NOTE_WRITE,
    }),
    Role.OWNER: _READ | frozenset({
        Permission.PROJECT_EDIT, Permission.MEMBERSHIP_ADMIN,
        Permission.RESEARCH_WRITE, Permission.ARTIFACT_REGISTER,
        Permission.ANALYSIS_SUBMIT, Permission.ANALYSIS_CANCEL,
        Permission.NOTE_WRITE, Permission.AUDIT_READ, Permission.ARCHIVE,
    }),
}


def permits(role: object, permission: object) -> bool:
    """Return False for unknown, malformed, or future values."""
    try:
        typed_role = role if isinstance(role, Role) else Role(role)
        typed_permission = permission if isinstance(permission, Permission) else Permission(permission)
    except (TypeError, ValueError):
        return False
    return typed_permission in ROLE_PERMISSIONS.get(typed_role, frozenset())
