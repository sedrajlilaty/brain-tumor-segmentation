from datetime import timedelta
from hashlib import sha256
from uuid import uuid4

from alembic import command
from alembic.config import Config
import pytest
from sqlalchemy import inspect, select, text
from sqlalchemy.exc import IntegrityError, OperationalError

from backend.app.baseline import BASELINE_METADATA
from backend.app.database.catalog import baseline_model_version
from backend.app.database.models import AnalysisResult, AnalysisRun, ModelVersion
from test_database import ALEMBIC_INI
from test_postgres import database, imaging_hierarchy, research_schema  # noqa: F401


def test_baseline_catalog_uses_registry_and_checkpoint_bytes(tmp_path):
    checkpoint = tmp_path / "synthetic-checkpoint"
    payload = b"synthetic digest fixture"
    checkpoint.write_bytes(payload)
    version = baseline_model_version(checkpoint)
    assert (version.model_key, version.version, version.task_type, version.architecture) == (
        BASELINE_METADATA.model_id, BASELINE_METADATA.version,
        BASELINE_METADATA.task, BASELINE_METADATA.architecture,
    )
    assert (version.checkpoint_epoch, version.threshold) == (
        BASELINE_METADATA.checkpoint_epoch, BASELINE_METADATA.threshold,
    )
    assert version.checkpoint_sha256 == sha256(payload).hexdigest()
    assert version.input_specification == "lgg_composite_tiff_v1"
    assert version.preprocessing_version == "opencv_uint8_div255_chw_v1"
    assert version.output_schema_version == "segmentation_metrics_v1"
    with pytest.raises(FileNotFoundError):
        baseline_model_version(tmp_path / "missing")


@pytest.fixture
def analysis_ids(database, research_schema, imaging_hierarchy):
    ids = imaging_hierarchy.copy()
    with database.sessions.begin() as session:
        use_schema(session, research_schema)
        model = ModelVersion(
            model_key="synthetic", version="v1", task_type="binary_segmentation",
            architecture="Synthetic Fixture", input_specification="synthetic_input_v1",
            preprocessing_version="synthetic_preprocessing_v1", output_schema_version="segmentation_metrics_v1",
            checkpoint_sha256=sha256(b"synthetic fixture").hexdigest(), checkpoint_epoch=0, threshold=0.5,
        )
        session.add(model)
        session.flush()
        ids["model"] = model.id
        run = AnalysisRun(
            project_id=ids["project"], slice_id=ids["slice"], model_version_id=model.id,
            output_schema_version=model.output_schema_version, requested_by_user_id=ids["user"],
            execution_device="cpu",
        )
        session.add(run)
        session.flush()
        assert model.created_at.utcoffset() == timedelta(0)
        assert model.id.version == run.id.version == 4
        assert run.state == "queued"
        ids["run"] = run.id
    yield ids
    assert database.engine.pool.checkedout() == 0


def use_schema(session, schema):
    session.execute(text(f"SET LOCAL search_path TO {schema}"))


def transition(session, run_id, state):
    run = session.get(AnalysisRun, run_id)
    run.state = state
    if state == "running":
        run.started_at = run.created_at + timedelta(seconds=1)
    else:
        run.finished_at = (run.started_at or run.created_at) + timedelta(seconds=1)
    if state == "failed":
        run.failure_code = "execution_failed"
    session.flush()


def make_result(run_id, positive=True, **overrides):
    data = dict(
        run_id=run_id, total_image_pixels=65536,
        positive_pixels=int(positive), positive_area_percentage=100 * int(positive) / 65536,
        connected_component_count=int(positive), largest_component_pixels=1 if positive else None,
        maximum_model_score=0.75 if positive else 0.25,
        mean_positive_model_score=0.75 if positive else None, inference_time_ms=2.5,
        components=[dict(x=0, y=0, width=1, height=1, centroid_x=0, centroid_y=0, area_pixels=1)]
        if positive else [], components_truncated=False,
    )
    return AnalysisResult(**(data | overrides))


@pytest.mark.parametrize("positive", [True, False])
def test_publication(database, research_schema, analysis_ids, positive):
    run_id = analysis_ids["run"]
    with database.sessions.begin() as session:
        use_schema(session, research_schema)
        transition(session, run_id, "running")
        transition(session, run_id, "succeeded")
        session.add(make_result(run_id, positive))
    with database.sessions.begin() as session:
        use_schema(session, research_schema)
        result = session.scalar(select(AnalysisResult).where(AnalysisResult.run_id == run_id))
        assert result.positive_pixels == int(positive)
        assert len(result.components) == int(positive)
        assert session.get(AnalysisRun, run_id).state == "succeeded"


@pytest.mark.parametrize(("statement", "sqlstate"), [
    ("UPDATE model_versions SET threshold = 0.75 WHERE id = :model", "23514"),
    ("DELETE FROM model_versions WHERE id = :model", "23514"),
    ("TRUNCATE model_versions CASCADE", "23514"),
    ("INSERT INTO model_versions SELECT :new, model_key, version, task_type, architecture, input_specification, "
     "preprocessing_version, output_schema_version, checkpoint_sha256, checkpoint_epoch, threshold, created_at "
     "FROM model_versions WHERE id = :model", "23505"),
    ("INSERT INTO model_versions SELECT :new, model_key, 'v2', task_type, architecture, input_specification, "
     "preprocessing_version, output_schema_version, 'fake', checkpoint_epoch, threshold, created_at "
     "FROM model_versions WHERE id = :model", "23514"),
    ("INSERT INTO analysis_runs (id, project_id, slice_id, model_version_id, output_schema_version, "
     "requested_by_user_id, execution_device) SELECT :new, :other, slice_id, model_version_id, "
     "output_schema_version, requested_by_user_id, execution_device FROM analysis_runs WHERE id = :run", "23503"),
    ("INSERT INTO analysis_runs (id, project_id, slice_id, model_version_id, output_schema_version, "
     "requested_by_user_id, execution_device) SELECT :new, project_id, slice_id, model_version_id, "
     "'unknown_schema', requested_by_user_id, execution_device FROM analysis_runs WHERE id = :run", "23503"),
    ("UPDATE analysis_runs SET state = 'running' WHERE id = :run", "23514"),
    ("UPDATE analysis_runs SET state = 'running', started_at = created_at + interval '1 second', "
     "finished_at = created_at + interval '2 seconds' WHERE id = :run", "23514"),
    ("UPDATE analysis_runs SET state = 'running', started_at = created_at - interval '1 second' WHERE id = :run", "23514"),
    ("UPDATE analysis_runs SET state = 'cancelled', finished_at = 'infinity' WHERE id = :run", "23514"),
    ("UPDATE analysis_runs SET state = 'cancelled', finished_at = created_at, started_at = created_at "
     "WHERE id = :run", "23514"),
    ("UPDATE analysis_runs SET state = 'unknown' WHERE id = :run", "23514"),
    ("UPDATE analysis_runs SET state = 'failed', started_at = created_at, finished_at = created_at, "
     "failure_code = 'execution_failed' WHERE id = :run", "23514"),
    ("UPDATE analysis_runs SET state = 'running', started_at = created_at, execution_device = 'cuda' "
     "WHERE id = :run", "23514"),
    ("DELETE FROM analysis_runs WHERE id = :run", "23514"),
    ("DELETE FROM mri_slices WHERE id = :slice", "23503"),
    ("DELETE FROM research_projects WHERE id = :project", "23503"),
    ("DELETE FROM users WHERE id = :user", "23503"),
])
def test_history_and_run_constraints(database, research_schema, analysis_ids, statement, sqlstate):
    with pytest.raises(IntegrityError) as error, database.sessions.begin() as session:
        use_schema(session, research_schema)
        session.execute(text(statement), {**analysis_ids, "new": uuid4()})
    assert error.value.orig.sqlstate == sqlstate


@pytest.mark.parametrize("overrides", [
    {"total_image_pixels": 0}, {"positive_pixels": -1}, {"positive_area_percentage": 0.1},
    {"connected_component_count": 0}, {"largest_component_pixels": None}, {"maximum_model_score": 1.1},
    {"maximum_model_score": float("nan")}, {"mean_positive_model_score": 0.8},
    {"inference_time_ms": -1}, {"inference_time_ms": float("inf")},
    {"components_truncated": True}, {"components": []}, {"components": [{}]},
    {"components": [dict(x=255, y=0, width=2, height=1, centroid_x=255, centroid_y=0, area_pixels=1)]},
    {"components": [dict(x=0, y=0, width=1, height=1, centroid_x=0, centroid_y=0, area_pixels=0.5)]},
    {"schema_version": "classification_v1"},
])
def test_invalid_result_rolls_back_success(database, research_schema, analysis_ids, overrides):
    run_id = analysis_ids["run"]
    with pytest.raises(IntegrityError) as error, database.sessions.begin() as session:
        use_schema(session, research_schema)
        transition(session, run_id, "running")
        transition(session, run_id, "succeeded")
        session.add(make_result(run_id, **overrides))
    assert error.value.orig.sqlstate == "23514"
    with database.sessions.begin() as session:
        use_schema(session, research_schema)
        assert session.get(AnalysisRun, run_id).state == "queued"
        assert session.scalar(select(AnalysisResult.id)) is None


def test_success_without_result_fails_at_commit(database, research_schema, analysis_ids):
    run_id = analysis_ids["run"]
    with pytest.raises(IntegrityError, match="requires a published result"), database.sessions.begin() as session:
        use_schema(session, research_schema)
        transition(session, run_id, "running")
        transition(session, run_id, "succeeded")
    with database.sessions.begin() as session:
        use_schema(session, research_schema)
        assert session.get(AnalysisRun, run_id).state == "queued"


@pytest.mark.parametrize("state", ["queued", "running", "failed", "cancelled"])
def test_non_success_cannot_publish(database, research_schema, analysis_ids, state):
    run_id = analysis_ids["run"]
    with database.sessions.begin() as session:
        use_schema(session, research_schema)
        if state in {"running", "failed"}:
            transition(session, run_id, "running")
        if state in {"failed", "cancelled"}:
            transition(session, run_id, state)
        with pytest.raises(IntegrityError) as error, session.begin_nested():
            session.add(make_result(run_id))
            session.flush()
        assert error.value.orig.sqlstate == "23503"


@pytest.mark.parametrize(("statement", "code"), [
    ("UPDATE analysis_results SET inference_time_ms = 4 WHERE run_id = :run", "23514"),
    ("DELETE FROM analysis_results WHERE run_id = :run", "23514"),
    ("TRUNCATE analysis_results", "23514"),
    ("UPDATE analysis_runs SET state = 'cancelled' WHERE id = :run", "23514"),
])
def test_published_history_is_immutable(database, research_schema, analysis_ids, statement, code):
    run_id = analysis_ids["run"]
    with database.sessions.begin() as session:
        use_schema(session, research_schema)
        transition(session, run_id, "running")
        transition(session, run_id, "succeeded")
        session.add(make_result(run_id))
    with pytest.raises(IntegrityError) as error, database.sessions.begin() as session:
        use_schema(session, research_schema)
        session.execute(text(statement), analysis_ids)
    assert error.value.orig.sqlstate == code


def test_concurrent_publication(database, research_schema, analysis_ids):
    run_id = analysis_ids["run"]
    with database.sessions.begin() as session:
        use_schema(session, research_schema)
        transition(session, run_id, "running")

    def insert(session):
        use_schema(session, research_schema)
        session.add(make_result(run_id))
        session.flush()

    with database.sessions() as publisher, database.sessions() as contender:
        with publisher.begin():
            use_schema(publisher, research_schema)
            transition(publisher, run_id, "succeeded")
            insert(publisher)
            with pytest.raises(OperationalError) as blocked, contender.begin():
                contender.execute(text("SET LOCAL lock_timeout = '250ms'"))
                insert(contender)
            assert blocked.value.orig.sqlstate == "55P03"
        with pytest.raises(IntegrityError) as duplicate, contender.begin():
            insert(contender)
        assert duplicate.value.orig.sqlstate == "23505"
    assert database.engine.pool.checkedout() == 0


def test_analysis_round_trip_preserves_imaging_and_core(database, research_schema, imaging_hierarchy):
    tables = (
        "users", "research_projects", "project_memberships", "research_participants",
        "cases", "mri_studies", "mri_series", "mri_slices",
    )
    config = Config(str(ALEMBIC_INI))
    with database.engine.connect() as connection, connection.begin() as transaction:
        use_schema(connection, research_schema)
        config.attributes["connection"] = connection
        assert connection.scalar(text("SHOW server_version_num")) == "170012"
        assert connection.scalar(text("SHOW TimeZone")) == "UTC"

        def snapshot():
            return {table: connection.execute(text(f"SELECT * FROM {table} ORDER BY id")).all() for table in tables}

        connection.execute(text(
            "INSERT INTO project_memberships (id, project_id, user_id, role) "
            "VALUES (:id, :project, :user, 'owner')"
        ), {**imaging_hierarchy, "id": uuid4()})
        original = snapshot()
        assert all(original.values())
        command.check(config)
        command.downgrade(config, "0003_imaging_domain")
        assert set(inspect(connection).get_table_names()) == {"alembic_version", *tables}
        assert snapshot() == original
        command.upgrade(config, "0004_analysis_domain")
        command.check(config)
        assert snapshot() == original
        transaction.rollback()
    assert database.engine.pool.checkedout() == 0


def test_truncated_result_preserves_global_totals(database, research_schema, analysis_ids):
    run_id = analysis_ids["run"]
    components = [
        dict(x=x, y=0, width=1, height=1, centroid_x=x, centroid_y=0, area_pixels=1)
        for x in range(0, 128, 2)
    ]
    with database.sessions.begin() as session:
        use_schema(session, research_schema)
        transition(session, run_id, "running")
        transition(session, run_id, "succeeded")
        session.add(make_result(
            run_id, positive_pixels=65, positive_area_percentage=6500 / 65536,
            connected_component_count=65, components=components, components_truncated=True,
        ))
    with database.sessions.begin() as session:
        use_schema(session, research_schema)
        result = session.scalar(select(AnalysisResult).where(AnalysisResult.run_id == run_id))
        assert result.connected_component_count == 65
        assert result.components_truncated and len(result.components) == 64


def test_concurrent_terminal_transition(database, research_schema, analysis_ids):
    run_id = analysis_ids["run"]
    with database.sessions.begin() as session:
        use_schema(session, research_schema)
        transition(session, run_id, "running")

    def fail(session):
        use_schema(session, research_schema)
        session.execute(text(
            "UPDATE analysis_runs SET state = 'failed', finished_at = started_at, "
            "failure_code = 'execution_failed' WHERE id = :run"
        ), analysis_ids)

    with database.sessions() as winner, database.sessions() as contender:
        with winner.begin():
            use_schema(winner, research_schema)
            transition(winner, run_id, "cancelled")
            with pytest.raises(OperationalError) as blocked, contender.begin():
                contender.execute(text("SET LOCAL lock_timeout = '250ms'"))
                fail(contender)
            assert blocked.value.orig.sqlstate == "55P03"
        with pytest.raises(IntegrityError) as rejected, contender.begin():
            fail(contender)
        assert rejected.value.orig.sqlstate == "23514"
    assert database.engine.pool.checkedout() == 0


def test_publication_rollback_removes_result(database, research_schema, analysis_ids):
    run_id = analysis_ids["run"]
    with pytest.raises(RuntimeError, match="synthetic rollback"), database.sessions.begin() as session:
        use_schema(session, research_schema)
        transition(session, run_id, "running")
        transition(session, run_id, "succeeded")
        session.add(make_result(run_id))
        session.flush()
        raise RuntimeError("synthetic rollback")
    with database.sessions.begin() as session:
        use_schema(session, research_schema)
        assert session.get(AnalysisRun, run_id).state == "queued"
        assert session.scalar(select(AnalysisResult.id)) is None
    assert database.engine.pool.checkedout() == 0
