from uuid import uuid4

from alembic import command
from alembic.config import Config
import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, IntegrityError, OperationalError

from test_analysis_domain import (
    OUTPUT_ROLES, add_artifact, analysis_ids, database, imaging_hierarchy, insert_output,
    make_result, publish_outputs, research_schema, transition, use_schema,
)
from test_database import ALEMBIC_INI


def publish(session, ids):
    transition(session, ids["run"], "running")
    transition(session, ids["run"], "succeeded")
    # Keep this publication fixture usable with both database revisions.
    session.execute(text("""
        INSERT INTO analysis_results (
            id, run_id, total_image_pixels, positive_pixels, positive_area_percentage,
            connected_component_count, maximum_model_score, inference_time_ms,
            components, components_truncated
        ) VALUES (:id, :run, 65536, 0, 0, 0, 0.25, 2.5, '[]', false)
    """), {**ids, "id": uuid4()})
    return publish_outputs(session, ids)


def request_deletion(session, artifact_id):
    session.execute(text("UPDATE private_artifacts SET state = 'delete_requested' WHERE id = :id"),
                    {"id": artifact_id})


def publication(session, ids):
    return session.execute(text("""
        SELECT r.state, count(*), count(*) FILTER (WHERE a.state = 'available')
        FROM analysis_runs r JOIN analysis_output_artifacts o ON o.run_id = r.id
        JOIN private_artifacts a ON a.id = o.artifact_id
        WHERE r.id = :run GROUP BY r.state
    """), ids).one_or_none()


@pytest.mark.parametrize("research_schema", ["0005_artifacts_notes_audit"], indirect=True)
def test_exact_reproduction_at_0005_and_incompatible_upgrade(database, research_schema, analysis_ids):
    with database.sessions.begin() as session:
        use_schema(session, research_schema)
        outputs = publish(session, analysis_ids)
        session.execute(text("SET CONSTRAINTS published_result_requires_outputs IMMEDIATE"))
        request_deletion(session, outputs["binary_mask"])
    with database.engine.begin() as connection:
        use_schema(connection, research_schema)
        assert publication(connection, analysis_ids) == ("succeeded", 4, 3)
        config = Config(str(ALEMBIC_INI))
        config.attributes["connection"] = connection
        with pytest.raises(DBAPIError, match="Existing publications cannot be verified"), connection.begin_nested():
            command.upgrade(config, "head")
        assert connection.scalar(text("SELECT version_num FROM alembic_version")) == "0005_artifacts_notes_audit"
        assert publication(connection, analysis_ids) == ("succeeded", 4, 3)


@pytest.mark.parametrize("modes", [
    ["published_result_requires_outputs IMMEDIATE"],
    ["ALL IMMEDIATE"],
    ["ALL IMMEDIATE", "ALL DEFERRED", "published_result_requires_outputs IMMEDIATE"],
    ["published_result_requires_outputs IMMEDIATE", "ALL DEFERRED"],
    [],
])
def test_publication_cannot_commit_with_unavailable_output(database, research_schema, analysis_ids, modes):
    with pytest.raises(IntegrityError, match="in its publication transaction"), database.sessions.begin() as session:
        use_schema(session, research_schema)
        outputs = publish(session, analysis_ids)
        for mode in modes:
            session.execute(text(f"SET CONSTRAINTS {mode}"))
        request_deletion(session, outputs["binary_mask"])
    with database.sessions.begin() as session:
        use_schema(session, research_schema)
        assert publication(session, analysis_ids) is None
        assert session.scalar(text("SELECT state FROM analysis_runs WHERE id = :run"), analysis_ids) == "queued"
        assert session.scalar(text("SELECT count(*) FROM analysis_results")) == 0
        assert session.scalar(text("SELECT count(*) FROM private_artifacts WHERE run_id = :run"), analysis_ids) == 0
    assert database.engine.pool.checkedout() == 0


def test_savepoint_retry_and_later_retention(database, research_schema, analysis_ids):
    with database.sessions.begin() as session:
        use_schema(session, research_schema)
        with pytest.raises(IntegrityError, match="in its publication transaction"), session.begin_nested():
            abandoned = publish(session, analysis_ids)
            session.execute(text("SET CONSTRAINTS ALL IMMEDIATE"))
            request_deletion(session, abandoned["binary_mask"])
        assert publication(session, analysis_ids) is None
        with session.begin_nested():
            outputs = publish(session, analysis_ids)
            session.execute(text("SET CONSTRAINTS ALL IMMEDIATE"))
        for role in ("binary_mask", "flair_image"):
            with pytest.raises(IntegrityError, match="in its publication transaction"), session.begin_nested():
                request_deletion(session, outputs[role])
        assert publication(session, analysis_ids) == ("succeeded", 4, 4)
    with database.sessions.begin() as session:
        use_schema(session, research_schema)
        request_deletion(session, outputs["binary_mask"])
        session.execute(text("UPDATE private_artifacts SET state = 'deleted' WHERE id = :id"),
                        {"id": outputs["binary_mask"]})
        request_deletion(session, outputs["flair_image"])
        assert publication(session, analysis_ids) == ("succeeded", 4, 2)
        for statement in (
            "UPDATE analysis_runs SET state = 'cancelled' WHERE id = :run",
            "UPDATE analysis_results SET inference_time_ms = 0 WHERE run_id = :run",
            "DELETE FROM analysis_output_artifacts WHERE run_id = :run",
        ):
            with pytest.raises(IntegrityError), session.begin_nested():
                session.execute(text(statement), analysis_ids)
    assert database.engine.pool.checkedout() == 0


def test_artifact_preparation_and_constraint_ordering(database, research_schema, analysis_ids):
    with database.sessions.begin() as session:
        use_schema(session, research_schema)
        artifacts = {role: add_artifact(session, analysis_ids, role).id for role in OUTPUT_ROLES}
        request_deletion(session, artifacts["overlay_image"])
        alternative = add_artifact(session, analysis_ids, "overlay_image").id
        run = analysis_ids["run"]
        transition(session, run, "running")
        with pytest.raises(IntegrityError, match="requires a published result"), session.begin_nested():
            session.execute(text("SET CONSTRAINTS ALL IMMEDIATE"))
            transition(session, run, "succeeded")
        transition(session, run, "succeeded")
        session.add(make_result(run))
        session.flush()
        for role in reversed(OUTPUT_ROLES):
            artifact = artifacts[role]
            if role == "overlay_image":
                with pytest.raises(IntegrityError, match="must be available"), session.begin_nested():
                    insert_output(session, run, artifact, role, analysis_ids["project"])
                artifact = alternative
            insert_output(session, run, artifact, role, analysis_ids["project"])
        session.execute(text("SET CONSTRAINTS ALL IMMEDIATE"))


def test_database_overrides_supplied_publication_transaction(database, research_schema, analysis_ids):
    with database.sessions.begin() as session:
        use_schema(session, research_schema)
        run = analysis_ids["run"]
        transition(session, run, "running")
        transition(session, run, "succeeded")
        session.add(make_result(run, publication_xid="0"))
        outputs = publish_outputs(session, analysis_ids)
        assert session.scalar(text("SELECT publication_xid = pg_current_xact_id()::text FROM analysis_results"))
        with pytest.raises(IntegrityError, match="in its publication transaction"), session.begin_nested():
            request_deletion(session, outputs["binary_mask"])


@pytest.mark.parametrize("deletion_first", [False, True])
def test_concurrent_publication_and_deletion(database, research_schema, analysis_ids, deletion_first):
    with database.sessions.begin() as session:
        use_schema(session, research_schema)
        outputs = {role: add_artifact(session, analysis_ids, role).id for role in OUTPUT_ROLES}
    with database.sessions() as publisher, database.sessions() as deleter:
        def bind_outputs():
            use_schema(publisher, research_schema)
            transition(publisher, analysis_ids["run"], "running")
            transition(publisher, analysis_ids["run"], "succeeded")
            publisher.add(make_result(analysis_ids["run"]))
            publisher.flush()
            for role, artifact in outputs.items():
                insert_output(publisher, analysis_ids["run"], artifact, role, analysis_ids["project"])

        def delete_mask():
            use_schema(deleter, research_schema)
            request_deletion(deleter, outputs["binary_mask"])

        winner, winner_action = (deleter, delete_mask) if deletion_first else (publisher, bind_outputs)
        contender, contender_action = (publisher, bind_outputs) if deletion_first else (deleter, delete_mask)
        with winner.begin():
            winner_action()
            with pytest.raises(OperationalError) as blocked, contender.begin():
                contender.execute(text("SET LOCAL lock_timeout = '250ms'"))
                contender_action()
            assert blocked.value.orig.sqlstate == "55P03"
        if deletion_first:
            with pytest.raises(IntegrityError, match="must be available"), contender.begin():
                contender_action()
        else:
            with contender.begin():
                contender_action()
    with database.sessions.begin() as session:
        use_schema(session, research_schema)
        assert publication(session, analysis_ids) == (None if deletion_first else ("succeeded", 4, 3))
    assert database.engine.pool.checkedout() == 0


@pytest.mark.parametrize("research_schema", ["0005_artifacts_notes_audit"], indirect=True)
def test_forward_correction_preserves_compatible_history(database, research_schema, analysis_ids):
    with database.sessions.begin() as session:
        use_schema(session, research_schema)
        outputs = publish(session, analysis_ids)
    with database.engine.begin() as connection:
        use_schema(connection, research_schema)
        config = Config(str(ALEMBIC_INI))
        config.attributes["connection"] = connection
        original = connection.execute(text("SELECT * FROM analysis_output_artifacts ORDER BY role")).all()
        command.upgrade(config, "0006_publication_integrity")
        assert connection.scalar(text("SELECT version_num FROM alembic_version")) == "0006_publication_integrity"
        command.upgrade(config, "head")
        command.check(config)
        assert connection.scalar(text("SELECT version_num FROM alembic_version")) == "0007_authentication_foundation"
        assert connection.execute(text("SELECT * FROM analysis_output_artifacts ORDER BY role")).all() == original
        assert publication(connection, analysis_ids) == ("succeeded", 4, 4)
        catalog = connection.execute(text("""
            SELECT tgname, tgdeferrable, tginitdeferred, tgenabled
            FROM pg_trigger t JOIN pg_class c ON c.oid = t.tgrelid
            JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE n.nspname = current_schema() AND tgname IN (
                'record_analysis_publication_transaction', 'guard_initial_output_availability',
                'successful_analysis_requires_result', 'published_result_requires_outputs')
        """)).all()
        assert {row.tgname: tuple(row[1:]) for row in catalog} == {
            "record_analysis_publication_transaction": (False, False, "O"),
            "guard_initial_output_availability": (False, False, "O"),
            "successful_analysis_requires_result": (True, True, "O"),
            "published_result_requires_outputs": (True, True, "O"),
        }
    with database.sessions.begin() as session:
        use_schema(session, research_schema)
        request_deletion(session, outputs["binary_mask"])
        assert publication(session, analysis_ids) == ("succeeded", 4, 3)
