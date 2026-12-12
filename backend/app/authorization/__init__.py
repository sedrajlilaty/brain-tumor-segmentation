"""Project-scoped, deny-by-default application authorization."""

from .contracts import Permission, Principal, ProjectAccess, Role
from .errors import AuthorizationDenied, AuthorizationUnavailable, HiddenResource
from .service import AuthorizationService, MembershipService

__all__ = [
    "AuthorizationDenied", "AuthorizationService", "AuthorizationUnavailable",
    "HiddenResource", "MembershipService", "Permission", "Principal",
    "ProjectAccess", "Role",
]
