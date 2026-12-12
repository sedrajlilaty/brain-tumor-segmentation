from uuid import uuid4
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from sqlalchemy.exc import OperationalError

from backend.app.authorization.contracts import Permission, Principal, ProjectAccess, Role
from backend.app.authorization.errors import (
    AuthorizationDenied, AuthorizationUnavailable, HiddenResource, InvalidTransition,
)
from backend.app.authorization.http import as_http_exception
from backend.app.authorization.matrix import ROLE_PERMISSIONS, permits
from backend.app.authorization.policies import (
    require_analysis_transition, require_note_author, require_permission,
    require_resource_project, require_run_cancellation,
)
from backend.app.authorization.service import AuthorizationService


EXPECTED = {
    Role.OWNER: set(Permission),
    Role.RESEARCHER: {
        Permission.PROJECT_READ, Permission.MEMBERSHIP_READ_OWN,
        Permission.RESEARCH_READ, Permission.RESEARCH_WRITE,
        Permission.ARTIFACT_READ, Permission.ARTIFACT_REGISTER,
        Permission.ANALYSIS_READ, Permission.ANALYSIS_SUBMIT,
        Permission.ANALYSIS_CANCEL, Permission.NOTE_READ, Permission.NOTE_WRITE,
    },
    Role.VIEWER: {
        Permission.PROJECT_READ, Permission.MEMBERSHIP_READ_OWN,
        Permission.RESEARCH_READ, Permission.ARTIFACT_READ,
        Permission.ANALYSIS_READ, Permission.NOTE_READ,
    },
}


@pytest.mark.parametrize("role", list(Role))
@pytest.mark.parametrize("permission", list(Permission))
def test_complete_permission_matrix(role, permission):
    assert permits(role, permission) is (permission in EXPECTED[role])
    assert ROLE_PERMISSIONS[role] == EXPECTED[role]


@pytest.mark.parametrize("role,permission", [
    ("administrator", Permission.PROJECT_READ),
    (Role.OWNER, "history:rewrite"),
    (None, None),
    (object(), Permission.PROJECT_READ),
])
def test_unknown_values_deny_by_default(role, permission):
    assert not permits(role, permission)


def access(role=Role.RESEARCHER, archived=False):
    principal = Principal(uuid4())
    return ProjectAccess(principal, uuid4(), role, archived)


def test_project_isolation_and_archived_history():
    current = access()
    with pytest.raises(HiddenResource):
        require_resource_project(current, uuid4())
    archived_researcher = access(archived=True)
    with pytest.raises(HiddenResource):
        require_permission(archived_researcher, Permission.PROJECT_READ)
    archived_owner = access(Role.OWNER, True)
    require_permission(archived_owner, Permission.PROJECT_READ)
    with pytest.raises(AuthorizationDenied):
        require_permission(archived_owner, Permission.RESEARCH_WRITE)


def test_researcher_ownership_rules():
    current = access()
    require_note_author(current, current.principal.user_id)
    require_run_cancellation(current, current.principal.user_id, "queued")
    for check in (
        lambda: require_note_author(current, uuid4()),
        lambda: require_run_cancellation(current, uuid4(), "running"),
    ):
        with pytest.raises(AuthorizationDenied):
            check()
    owner = access(Role.OWNER)
    require_run_cancellation(owner, uuid4(), "running")


@pytest.mark.parametrize("current,target", [
    ("queued", "running"), ("queued", "cancelled"),
    ("running", "succeeded"), ("running", "failed"), ("running", "cancelled"),
])
def test_valid_analysis_transitions(current, target):
    require_analysis_transition(current, target)


@pytest.mark.parametrize("current,target", [
    ("queued", "succeeded"), ("succeeded", "running"),
    ("failed", "queued"), ("unknown", "running"),
])
def test_invalid_analysis_transitions(current, target):
    with pytest.raises(InvalidTransition):
        require_analysis_transition(current, target)


def test_http_errors_do_not_disclose_identifiers():
    for error, status in ((HiddenResource(), 404), (AuthorizationDenied(), 403)):
        response = as_http_exception(error)
        assert response.status_code == status
        assert "project" not in response.detail.lower()


def test_authorization_persistence_failure_is_normalized():
    sessions = Mock()
    sessions.begin.side_effect = OperationalError("synthetic unavailable", None, Exception())
    service = AuthorizationService(SimpleNamespace(sessions=sessions))
    with pytest.raises(AuthorizationUnavailable):
        with service.transaction():
            pytest.fail("the transaction must not open")
