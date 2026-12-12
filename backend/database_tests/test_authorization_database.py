from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest
from sqlalchemy import event, select, text, update

from backend.app.authorization.contracts import Permission, Principal, Role
from backend.app.authorization.errors import HiddenResource, LastOwnerViolation
from backend.app.authorization.service import AuthorizationService, MembershipService
from backend.app.database.models import AuditEvent, ProjectMembership, ResearchProject, User
from test_postgres import database, research_schema


@pytest.fixture
def authorization(database, research_schema):
    def set_schema(session, transaction, connection):
        connection.execute(
            text("SELECT set_config('search_path', :schema, true)"),
            {"schema": research_schema},
        )

    event.listen(database.sessions, "after_begin", set_schema)
    try:
        yield AuthorizationService(database)
    finally:
        event.remove(database.sessions, "after_begin", set_schema)


def provision(authorization, roles=(Role.OWNER,)):
    with authorization.database.sessions.begin() as db:
        users = [User() for _ in roles]
        project = ResearchProject(code=uuid4().hex, label="Synthetic authorization project")
        db.add_all([project, *users])
        db.flush()
        db.add_all(ProjectMembership(
            project_id=project.id, user_id=user.id, role=role.value,
        ) for user, role in zip(users, roles, strict=True))
        return project.id, [user.id for user in users]


def test_authoritative_membership_and_user_state(authorization):
    project, (owner, researcher, viewer) = provision(
        authorization, (Role.OWNER, Role.RESEARCHER, Role.VIEWER),
    )
    other, (other_owner,) = provision(authorization)
    with authorization.transaction() as db:
        assert authorization.authorize(db, Principal(owner), project, Permission.MEMBERSHIP_ADMIN).role is Role.OWNER
        assert authorization.authorize(db, Principal(researcher), project, Permission.RESEARCH_WRITE).role is Role.RESEARCHER
        assert authorization.authorize(db, Principal(viewer), project, Permission.RESEARCH_READ).role is Role.VIEWER
        with pytest.raises(HiddenResource):
            authorization.resolve(db, Principal(other_owner), project)
        assert authorization.resolve(db, Principal(other_owner), other).project_id == other

    with authorization.database.sessions.begin() as db:
        db.execute(update(ProjectMembership).where(
            ProjectMembership.project_id == project,
            ProjectMembership.user_id == researcher,
        ).values(revoked_at=db.scalar(select(text("clock_timestamp()")))))
        db.execute(update(User).where(User.id == viewer).values(
            state="disabled", deactivated_at=db.scalar(select(text("clock_timestamp()"))),
        ))
    with authorization.transaction() as db:
        with pytest.raises(HiddenResource):
            authorization.resolve(db, Principal(researcher), project)
        with pytest.raises(HiddenResource):
            authorization.resolve(db, Principal(viewer), project)


def test_last_owner_role_change_rolls_back(authorization):
    project, (owner,) = provision(authorization)
    memberships = MembershipService(authorization)
    with pytest.raises(LastOwnerViolation):
        memberships.change_role(Principal(owner), project, owner, Role.RESEARCHER)
    with authorization.transaction() as db:
        assert authorization.resolve(db, Principal(owner), project).role is Role.OWNER


def test_membership_mutation_and_audit_commit_or_roll_back_atomically(authorization):
    project, (owner, researcher) = provision(
        authorization, (Role.OWNER, Role.RESEARCHER),
    )
    memberships = MembershipService(authorization)

    memberships.change_role(Principal(owner), project, researcher, Role.VIEWER)
    with authorization.transaction() as db:
        membership = db.scalar(select(ProjectMembership).where(
            ProjectMembership.project_id == project,
            ProjectMembership.user_id == researcher,
        ))
        audit = db.scalar(select(AuditEvent).where(
            AuditEvent.project_id == project,
            AuditEvent.subject_id == membership.id,
        ))
        assert membership.role == Role.VIEWER.value
        assert audit.actor_user_id == owner
        assert audit.event_type == "membership_changed"
        assert audit.subject_kind == "membership"

    with pytest.raises(LastOwnerViolation):
        memberships.change_role(Principal(owner), project, owner, Role.RESEARCHER)
    with authorization.transaction() as db:
        assert authorization.resolve(db, Principal(owner), project).role is Role.OWNER
        assert db.scalar(select(AuditEvent).where(
            AuditEvent.project_id == project,
            AuditEvent.actor_user_id == owner,
            AuditEvent.subject_id == select(ProjectMembership.id).where(
                ProjectMembership.project_id == project,
                ProjectMembership.user_id == owner,
            ).scalar_subquery(),
        )) is None

    # A new transaction can acquire the same project lock after the rollback.
    memberships.change_role(Principal(owner), project, researcher, Role.RESEARCHER)


def test_concurrent_owner_revocation_preserves_one_owner(authorization):
    project, owners = provision(authorization, (Role.OWNER, Role.OWNER))
    memberships = MembershipService(authorization)

    def revoke(pair):
        actor, target = pair
        try:
            memberships.revoke(Principal(actor), project, target)
            return "revoked"
        except (HiddenResource, LastOwnerViolation):
            return "denied"

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(revoke, ((owners[0], owners[1]), (owners[1], owners[0]))))
    assert sorted(results) == ["denied", "revoked"]
    with authorization.database.sessions() as db:
        active = db.scalars(select(ProjectMembership).where(
            ProjectMembership.project_id == project,
            ProjectMembership.role == Role.OWNER.value,
            ProjectMembership.revoked_at.is_(None),
        )).all()
        assert len(active) == 1
