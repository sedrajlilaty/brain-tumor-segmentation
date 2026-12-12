import os
from datetime import timedelta
from uuid import uuid4

from alembic import command
from alembic.config import Config
import pytest
from sqlalchemy import inspect, select, text
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from backend.app.database.models import (
    ImagingCase,
    MRISeries,
    MRISlice,
    MRIStudy,
    Participant,
    ProjectMembership,
    ResearchProject,
    User,
)
from backend.app.database.session import Database
from backend.app.database.settings import DatabaseSettings
from test_database import ALEMBIC_INI


def require_disposable_target(settings: DatabaseSettings) -> None:
    url = settings.url
    if (
        url.database != "neurovision_test"
        or url.username != "neurovision_test"
        or url.host not in {"127.0.0.1", "::1"}
    ):
        raise ValueError("Live tests require the dedicated loopback neurovision_test database and role")


@pytest.mark.parametrize("target", [
    "neurovision_test@127.0.0.1/neurovision_dev",
    "neurovision_dev@127.0.0.1/neurovision_test",
    "neurovision_test@remote.example/neurovision_test",
])
def test_rejects_unsafe_live_target(target):
    settings = DatabaseSettings.from_environment(f"postgresql+psycopg://{target}")
    with pytest.raises(ValueError, match="dedicated loopback neurovision_test"):
        require_disposable_target(settings)


@pytest.fixture
def database():
    dsn = os.environ.get("NEUROVISION_TEST_DATABASE_URL")
    if not dsn:
        pytest.skip("Set NEUROVISION_TEST_DATABASE_URL for live PostgreSQL verification")
    settings = DatabaseSettings.from_environment(dsn)
    require_disposable_target(settings)
    database = Database(settings)
    try:
        with database.engine.connect() as connection:
            assert connection.execute(text(
                "SELECT current_database(), current_user, session_user"
            )).one() == ("neurovision_test", "neurovision_test", "neurovision_test")
        yield database
    finally:
        database.close()


def test_connect_and_release(database):
    database.check_connection()
    with database.engine.connect() as connection:
        assert database.engine.pool.checkedout() == 1
        assert connection.scalar(text("SELECT 1")) == 1
    assert database.engine.pool.checkedout() == 0


def test_commit_rollback_and_session_cleanup(database):
    table = f"synthetic_{uuid4().hex}"
    try:
        with database.sessions.begin() as session:
            session.execute(text(f"CREATE TABLE {table} (id integer PRIMARY KEY)"))
            session.execute(text(f"INSERT INTO {table} VALUES (1)"))
        with pytest.raises(ValueError, match="synthetic failure"):
            with database.sessions.begin() as session:
                session.execute(text(f"INSERT INTO {table} VALUES (2)"))
                raise ValueError("synthetic failure")
        with database.sessions() as session:
            session.execute(text(f"INSERT INTO {table} VALUES (3)"))
        with database.sessions() as session:
            assert session.scalars(text(f"SELECT id FROM {table} ORDER BY id")).all() == [1]
    finally:
        with database.engine.begin() as connection:
            connection.execute(text(f"DROP TABLE IF EXISTS {table}"))
    assert database.engine.pool.checkedout() == 0


def test_upgrade_and_downgrade_on_postgres(database):
    schema = f"migration_test_{uuid4().hex}"
    config = Config(str(ALEMBIC_INI))
    with database.engine.connect() as connection:
        with connection.begin() as transaction:
            connection.execute(text(f"CREATE SCHEMA {schema}"))
            connection.execute(text(f"SET LOCAL search_path TO {schema}"))
            config.attributes["connection"] = connection
            command.upgrade(config, "0001_foundation")
            assert connection.scalar(text("SELECT version_num FROM alembic_version")) == "0001_foundation"
            foundation = set(inspect(connection).get_table_names())
            assert foundation == {"alembic_version"}
            command.upgrade(config, "0006_publication_integrity")
            assert connection.scalar(text("SELECT version_num FROM alembic_version")) == "0006_publication_integrity"
            command.upgrade(config, "head")
            assert connection.scalar(text("SELECT version_num FROM alembic_version")) == "0007_authentication_foundation"
            assert set(inspect(connection).get_table_names()) == foundation | {
                "users", "research_projects", "project_memberships", "research_participants",
                "cases", "mri_studies", "mri_series", "mri_slices",
                "model_versions", "analysis_runs", "analysis_results",
                "private_artifacts", "analysis_output_artifacts", "research_notes", "audit_events",
                "external_identities", "auth_sessions", "auth_transactions",
            }
            command.check(config)
            command.downgrade(config, "0001_foundation")
            assert connection.scalar(text("SELECT version_num FROM alembic_version")) == "0001_foundation"
            assert set(inspect(connection).get_table_names()) == foundation
            command.upgrade(config, "head")
            assert connection.scalar(text("SELECT version_num FROM alembic_version")) == "0007_authentication_foundation"
            command.check(config)
            command.downgrade(config, "base")
            assert connection.scalar(text("SELECT count(*) FROM alembic_version")) == 0
            command.upgrade(config, "head")
            assert connection.scalar(text("SELECT version_num FROM alembic_version")) == "0007_authentication_foundation"
            transaction.rollback()
    assert database.engine.pool.checkedout() == 0


@pytest.fixture
def research_schema(database, request):
    schema = f"research_test_{uuid4().hex}"
    config = Config(str(ALEMBIC_INI))
    with database.engine.begin() as connection:
        connection.execute(text(f"CREATE SCHEMA {schema}"))
        connection.execute(text(f"SET LOCAL search_path TO {schema}"))
        config.attributes["connection"] = connection
        command.upgrade(config, getattr(request, "param", "head"))
    try:
        yield schema
    finally:
        assert database.engine.pool.checkedout() == 0
        with database.engine.begin() as connection:
            connection.execute(text(f"DROP SCHEMA {schema} CASCADE"))


def test_research_records_and_lifecycle(database, research_schema):
    with database.sessions.begin() as session:
        session.execute(text(f"SET LOCAL search_path TO {research_schema}"))
        assert session.scalar(text("SHOW TimeZone")) == "UTC"
        project = ResearchProject(code="synthetic-a", label="Synthetic A")
        other = ResearchProject(code="synthetic-b", label="Synthetic B")
        user = User()
        owner = ProjectMembership(project=project, user=user, role="owner")
        reader = ProjectMembership(project=other, user=user, role="viewer")
        participant = Participant(project=project)
        session.add_all([owner, reader, participant])
        session.flush()
        original_id = participant.id
        created = participant.created_at
        assert all(row.id.version == 4 for row in (project, user, owner, participant))
        assert created.utcoffset() == timedelta(0)
        assert participant.updated_at == created
        assert participant.provenance == "synthetic"
        session.add(Participant(project=other, pseudonym=participant.pseudonym))
        session.flush()
        project_id = project.id

    with database.sessions.begin() as session:
        session.execute(text(f"SET LOCAL search_path TO {research_schema}"))
        participant = session.get(Participant, original_id)
        project = session.get(ResearchProject, project_id)
        assert participant.project is project
        owner, = project.memberships
        assert owner.user.memberships[0].user_id == owner.user_id
        owner.revoked_at = created
        project.state, project.archived_at = "archived", created
        participant.state, participant.archived_at = "archived", created
        session.flush()
        assert participant.created_at == created
        assert participant.updated_at > created
        assert participant.updated_at.utcoffset() == timedelta(0)

    with database.sessions.begin() as session:
        session.execute(text(f"SET LOCAL search_path TO {research_schema}"))
        participant = session.get(Participant, original_id)
        assert participant.state == participant.project.state == "archived"
        assert participant.project.memberships[0].revoked_at == created
        assert len(session.scalars(select(Participant)).all()) == 2
        participant.state, participant.deletion_pending_at = "deletion_pending", created
        session.flush()
    assert database.engine.pool.checkedout() == 0


def test_research_constraints_and_rollback(database, research_schema):
    with database.sessions.begin() as session:
        session.execute(text(f"SET LOCAL search_path TO {research_schema}"))
        project = ResearchProject(code="synthetic", label="Synthetic")
        user = User()
        membership = ProjectMembership(project=project, user=user, role="researcher")
        participant = Participant(project=project, pseudonym="synthetic-01")
        session.add_all([membership, participant])
        session.flush()
        statements = [
            ("INSERT INTO project_memberships (id, project_id, user_id, role) "
             "VALUES (:id, :project, :user, 'viewer')", "23505"),
            ("UPDATE project_memberships SET role = 'admin' WHERE project_id = :project", "23514"),
            ("UPDATE project_memberships SET user_id = :id WHERE project_id = :project", "23503"),
            ("INSERT INTO research_participants (id, project_id, pseudonym) "
             "VALUES (:id, :project, 'synthetic-01')", "23505"),
            ("UPDATE research_participants SET project_id = :id WHERE project_id = :project", "23503"),
            ("UPDATE research_participants SET project_id = NULL WHERE project_id = :project", "23502"),
            ("UPDATE research_participants SET state = 'archived' WHERE project_id = :project", "23514"),
            ("UPDATE research_participants SET state = 'deletion_pending', archived_at = now() "
             "WHERE project_id = :project", "23514"),
            ("UPDATE research_participants SET provenance = 'external' WHERE project_id = :project", "23514"),
            ("UPDATE research_projects SET state = 'archived' WHERE id = :project", "23514"),
            ("UPDATE users SET state = 'disabled' WHERE id = :user", "23514"),
            ("DELETE FROM research_projects WHERE id = :project", "23503"),
            ("DELETE FROM users WHERE id = :user", "23503"),
        ]
        parameters = {"id": uuid4(), "project": project.id, "user": user.id}
        for statement, sqlstate in statements:
            with pytest.raises(IntegrityError) as error, session.begin_nested():
                session.execute(text(statement), parameters)
            assert error.value.orig.sqlstate == sqlstate
        assert session.scalar(select(ProjectMembership)).role == "researcher"
        assert session.scalar(select(Participant)).state == "active"


@pytest.mark.parametrize("record", ["membership", "participant"])
def test_concurrent_duplicate_waits_for_winning_transaction(database, research_schema, record):
    with database.sessions.begin() as session:
        session.execute(text(f"SET LOCAL search_path TO {research_schema}"))
        project = ResearchProject(code="synthetic", label="Synthetic")
        user = User()
        session.add_all([project, user])
        session.flush()
        project_id, user_id = project.id, user.id

    def insert(session: Session):
        session.execute(text(f"SET LOCAL search_path TO {research_schema}"))
        if record == "membership":
            session.add(ProjectMembership(project_id=project_id, user_id=user_id, role="viewer"))
        else:
            session.add(Participant(project_id=project_id, pseudonym="synthetic-01"))
        session.flush()

    with database.sessions() as winner, database.sessions() as contender:
        with winner.begin():
            insert(winner)
            with pytest.raises(OperationalError) as blocked, contender.begin():
                contender.execute(text("SET LOCAL lock_timeout = '250ms'"))
                insert(contender)
            assert blocked.value.orig.sqlstate == "55P03"
        with pytest.raises(IntegrityError) as duplicate, contender.begin():
            insert(contender)
        assert duplicate.value.orig.sqlstate == "23505"
    assert database.engine.pool.checkedout() == 0


@pytest.fixture
def imaging_hierarchy(database, research_schema):
    with database.sessions.begin() as session:
        session.execute(text(f"SET LOCAL search_path TO {research_schema}"))
        user = User()
        participants = [
            Participant(project=ResearchProject(code=f"synthetic-{i}", label=f"Synthetic {i}"))
            for i in range(2)
        ]
        session.add_all([user, *participants])
        session.flush()
        cases = [
            ImagingCase(participant=participant, created_by_user_id=user.id, code="synthetic-case")
            for participant in participants
        ]
        studies = [MRIStudy(case=case, ordinal=0) for case in cases]
        series = [
            MRISeries(study=study, ordinal=0, input_profile="synthetic-composite")
            for study in studies
        ]
        slices = [MRISlice(series=item, ordinal=4, width=384, height=192, channel_count=1) for item in series]
        session.add_all(slices)
        session.flush()
        for generation in (cases, studies, series, slices):
            for participant, row in zip(participants, generation, strict=True):
                assert row.project_id == participant.project_id
                assert row.id.version == 4
                assert row.created_at.utcoffset() == timedelta(0)
                assert row.updated_at == row.created_at
        ids = {
            key: rows[0].id for key, rows in (
                ("participant", participants), ("case", cases), ("study", studies),
                ("series", series), ("slice", slices),
            )
        }
        ids.update(project=participants[0].project_id, other=participants[1].project_id, user=user.id)
    yield ids
    assert database.engine.pool.checkedout() == 0


def test_imaging_order_and_archive(database, research_schema, imaging_hierarchy):
    ids = imaging_hierarchy
    with database.sessions.begin() as session:
        session.execute(text(f"SET LOCAL search_path TO {research_schema}"))
        case = session.get(ImagingCase, ids["case"])
        series = session.get(MRISeries, ids["series"])
        original = case.created_at
        case.participant.project.state = "archived"
        case.participant.project.archived_at = original
        case.participant.state = "archived"
        case.participant.archived_at = original
        session.flush()
        session.refresh(case)
        assert case.state == "open"
        session.add_all([
            MRIStudy(case=case, ordinal=9),
            MRISeries(study=series.study, ordinal=2, input_profile="unknown"),
            MRISlice(series=series, ordinal=1),
        ])
        case.state, case.archived_at = "archived", original
        session.flush()
        assert series.study.modality == "MRI"
        assert case.updated_at > original
        assert case.updated_at.utcoffset() == timedelta(0)

    with database.sessions.begin() as session:
        session.execute(text(f"SET LOCAL search_path TO {research_schema}"))
        case = session.get(ImagingCase, ids["case"])
        assert (case.state, case.archived_at, case.created_at) == ("archived", original, original)
        slices = session.scalars(
            select(MRISlice).where(MRISlice.project_id == ids["project"], MRISlice.series_id == ids["series"])
            .order_by(MRISlice.ordinal)
        ).all()
        assert [item.ordinal for item in slices] == [1, 4]
        assert (slices[0].width, slices[0].height, slices[0].channel_count) == (None, None, None)
        session.execute(text(
            "INSERT INTO research_participants (id, project_id, pseudonym) VALUES (:id, :project, 'second')"
        ), {"id": (second_participant := uuid4()), **ids})
        with pytest.raises(IntegrityError) as duplicate, session.begin_nested():
            session.add(ImagingCase(
                project_id=ids["project"], participant_id=second_participant,
                created_by_user_id=ids["user"], code=case.code,
            ))
            session.flush()
        assert duplicate.value.orig.sqlstate == "23505"
        case.state, case.archived_at = "open", None


@pytest.mark.parametrize(("statement", "sqlstate"), [
    ("UPDATE cases SET participant_id = (SELECT id FROM research_participants WHERE project_id = :other) WHERE id = :case", "23503"),
    ("UPDATE mri_studies SET case_id = (SELECT id FROM cases WHERE project_id = :other) WHERE id = :study", "23503"),
    ("UPDATE mri_series SET study_id = (SELECT id FROM mri_studies WHERE project_id = :other) WHERE id = :series", "23503"),
    ("UPDATE mri_slices SET series_id = (SELECT id FROM mri_series WHERE project_id = :other) WHERE id = :slice", "23503"),
    ("UPDATE mri_slices SET series_id = :missing WHERE id = :slice", "23503"),
    ("UPDATE cases SET created_by_user_id = :missing WHERE id = :case", "23503"),
    ("UPDATE cases SET state = 'archived' WHERE id = :case", "23514"),
    ("UPDATE cases SET state = 'diagnosed' WHERE id = :case", "23514"),
    ("UPDATE mri_studies SET modality = 'CT' WHERE id = :study", "23514"),
    ("UPDATE mri_studies SET ordinal = -1 WHERE id = :study", "23514"),
    ("UPDATE mri_series SET ordinal = -1 WHERE id = :series", "23514"),
    ("UPDATE mri_slices SET ordinal = -1 WHERE id = :slice", "23514"),
    ("UPDATE mri_slices SET width = 0 WHERE id = :slice", "23514"),
    ("UPDATE mri_slices SET height = -1 WHERE id = :slice", "23514"),
    ("UPDATE mri_slices SET channel_count = 0 WHERE id = :slice", "23514"),
    ("INSERT INTO mri_slices (id, project_id, series_id, ordinal) VALUES (:missing, :project, :series, 4)", "23505"),
    ("DELETE FROM users WHERE id = :user", "23503"),
    ("DELETE FROM research_projects WHERE id = :project", "23503"),
    ("DELETE FROM research_participants WHERE id = :participant", "23503"),
    ("DELETE FROM cases WHERE id = :case", "23503"),
    ("DELETE FROM mri_studies WHERE id = :study", "23503"),
    ("DELETE FROM mri_series WHERE id = :series", "23503"),
])
def test_imaging_database_constraints(database, research_schema, imaging_hierarchy, statement, sqlstate):
    with pytest.raises(IntegrityError) as error, database.sessions.begin() as session:
        session.execute(text(f"SET LOCAL search_path TO {research_schema}"))
        session.execute(text("UPDATE cases SET code = 'rolled-back' WHERE id = :case"), imaging_hierarchy)
        session.execute(text(statement), {**imaging_hierarchy, "missing": uuid4()})
    assert error.value.orig.sqlstate == sqlstate
    with database.sessions.begin() as session:
        session.execute(text(f"SET LOCAL search_path TO {research_schema}"))
        assert session.get(ImagingCase, imaging_hierarchy["case"]).code == "synthetic-case"


def test_concurrent_slice_ordinal(database, research_schema, imaging_hierarchy):
    def insert(session: Session):
        session.execute(text(f"SET LOCAL search_path TO {research_schema}"))
        session.add(MRISlice(
            project_id=imaging_hierarchy["project"], series_id=imaging_hierarchy["series"], ordinal=8,
        ))
        session.flush()

    with database.sessions() as winner, database.sessions() as contender:
        with winner.begin():
            insert(winner)
            with pytest.raises(OperationalError) as blocked, contender.begin():
                contender.execute(text("SET LOCAL lock_timeout = '250ms'"))
                insert(contender)
            assert blocked.value.orig.sqlstate == "55P03"
        with pytest.raises(IntegrityError) as duplicate, contender.begin():
            insert(contender)
        assert duplicate.value.orig.sqlstate == "23505"


def test_imaging_migration_keeps_core_records(database):
    schema = f"imaging_migration_{uuid4().hex}"
    config = Config(str(ALEMBIC_INI))
    with database.engine.connect() as connection, connection.begin() as transaction:
        connection.execute(text(f"CREATE SCHEMA {schema}"))
        connection.execute(text(f"SET LOCAL search_path TO {schema}"))
        config.attributes["connection"] = connection
        assert connection.scalar(text("SHOW server_version_num")) == "170012"
        command.upgrade(config, "0002_research_domain")
        with Session(bind=connection, join_transaction_mode="create_savepoint") as session, session.begin():
            project = ResearchProject(code="synthetic", label="Synthetic")
            user = User()
            participant = Participant(project=project)
            session.add_all([ProjectMembership(project=project, user=user, role="owner"), participant])
            session.flush()
            parameters = {"id": uuid4(), "project": project.id, "participant": participant.id, "user": user.id}

        core_tables = ("users", "research_projects", "project_memberships", "research_participants")

        def core_rows():
            return {table: connection.execute(text(f"SELECT * FROM {table}")).all() for table in core_tables}

        original = core_rows()
        assert all(len(rows) == 1 for rows in original.values())
        command.upgrade(config, "0003_imaging_domain")
        connection.execute(text(
            "INSERT INTO cases (id, project_id, participant_id, created_by_user_id, code) "
            "VALUES (:id, :project, :participant, :user, 'synthetic-case')"
        ), parameters)
        command.downgrade(config, "0002_research_domain")
        assert set(inspect(connection).get_table_names()) == {"alembic_version", *core_tables}
        assert original == core_rows()
        command.upgrade(config, "0003_imaging_domain")
        assert original == core_rows()
        assert connection.scalar(text("SELECT count(*) FROM cases")) == 0
        transaction.rollback()
    assert database.engine.pool.checkedout() == 0
