from datetime import timedelta
from hashlib import sha256
from uuid import uuid4

from alembic import command
from alembic.config import Config
import cv2
import numpy as np
import pytest
from sqlalchemy import inspect, select, text
from sqlalchemy.exc import DBAPIError, IntegrityError, OperationalError

from backend.app.baseline import BASELINE_METADATA
from backend.app.database.catalog import baseline_model_version
from backend.app.database.models import AnalysisOutputArtifact, AnalysisResult, AnalysisRun, ModelVersion, PrivateArtifact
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
            architecture="Synthetic Fixture", input_specification="lgg_composite_tiff_v1",
            preprocessing_version="synthetic_preprocessing_v1", output_schema_version="segmentation_metrics_v1",
            checkpoint_sha256=sha256(b"synthetic fixture").hexdigest(), checkpoint_epoch=0, threshold=0.5,
        )
        session.add(model)
        session.flush()
        ids["model"] = model.id
        artifact = add_artifact(session, ids, "original_tiff")
        ids["input"] = artifact.id
        run = AnalysisRun(
            project_id=ids["project"], slice_id=ids["slice"], model_version_id=model.id,
            output_schema_version=model.output_schema_version, requested_by_user_id=ids["user"],
            execution_device="cpu", input_artifact_id=artifact.id,
        )
        session.add(run)
        session.flush()
        assert model.created_at.utcoffset() == timedelta(0)
        assert model.id.version == run.id.version == 4
        assert run.state == "queued"
        ids["run"] = run.id
    yield ids
    assert database.engine.pool.checkedout() == 0


OUTPUT_ROLES = ("binary_mask", "flair_image", "overlay_image", "probability_map_visualization")


def add_artifact(session, ids, kind, *, available=True, pixel=0):
    is_input = kind == "original_tiff"
    image = np.full((256, 256, 3) if is_input or kind == "overlay_image" else (256, 256), pixel, dtype=np.uint8)
    encoded, buffer = cv2.imencode(".tiff" if is_input else ".png", image)
    assert encoded
    payload = buffer.tobytes()
    artifact = PrivateArtifact(
        project_id=ids["project"], slice_id=ids["slice"] if is_input else None,
        run_id=None if is_input else ids["run"], kind=kind,
        content_type="image/tiff" if is_input else "image/png",
        sha256=sha256(payload).hexdigest(), byte_length=len(payload),
    )
    session.add(artifact)
    session.flush()
    if available:
        for state in ("verified", "available"):
            session.execute(
                text("UPDATE private_artifacts SET state = :state WHERE id = :id"),
                {"state": state, "id": artifact.id},
            )
        session.refresh(artifact)
    return artifact


def publish_outputs(session, ids, roles=OUTPUT_ROLES):
    session.flush()
    outputs = {}
    for role in roles:
        artifact = add_artifact(session, ids, role)
        outputs[role] = artifact.id
        session.add(AnalysisOutputArtifact(
            run_id=ids["run"], project_id=ids["project"], role=role, artifact_id=artifact.id,
        ))
    session.flush()
    return outputs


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
        publish_outputs(session, analysis_ids)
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
     "requested_by_user_id, execution_device, input_artifact_id) SELECT :new, :other, slice_id, model_version_id, "
     "output_schema_version, requested_by_user_id, execution_device, input_artifact_id FROM analysis_runs WHERE id = :run", "23503"),
    ("INSERT INTO analysis_runs (id, project_id, slice_id, model_version_id, output_schema_version, "
     "requested_by_user_id, execution_device, input_artifact_id) SELECT :new, project_id, slice_id, model_version_id, "
     "'unknown_schema', requested_by_user_id, execution_device, input_artifact_id FROM analysis_runs WHERE id = :run", "23503"),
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
    ("TRUNCATE analysis_results CASCADE", "23514"),
    ("UPDATE analysis_runs SET state = 'cancelled' WHERE id = :run", "23514"),
])
def test_published_history_is_immutable(database, research_schema, analysis_ids, statement, code):
    run_id = analysis_ids["run"]
    with database.sessions.begin() as session:
        use_schema(session, research_schema)
        transition(session, run_id, "running")
        transition(session, run_id, "succeeded")
        session.add(make_result(run_id))
        publish_outputs(session, analysis_ids)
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
            publish_outputs(publisher, analysis_ids)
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
        command.upgrade(config, "head")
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
        publish_outputs(session, analysis_ids)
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
        publish_outputs(session, analysis_ids)
        raise RuntimeError("synthetic rollback")
    with database.sessions.begin() as session:
        use_schema(session, research_schema)
        assert session.get(AnalysisRun, run_id).state == "queued"
        assert session.scalar(select(AnalysisResult.id)) is None
        assert session.scalar(text("SELECT count(*) FROM private_artifacts WHERE run_id = :run"), analysis_ids) == 0
    assert database.engine.pool.checkedout() == 0


@pytest.mark.parametrize(("statement", "sqlstate"), [
    ("UPDATE private_artifacts SET sha256 = repeat('f', 64), state = 'delete_requested' WHERE id = :input", "23514"),
    ("UPDATE private_artifacts SET state = 'pending' WHERE id = :input", "23514"),
    ("UPDATE private_artifacts SET state = 'deleted' WHERE id = :input", "23514"),
    ("DELETE FROM private_artifacts WHERE id = :input", "23514"),
    ("TRUNCATE private_artifacts CASCADE", "23514"),
])
def test_artifact_history(database, research_schema, analysis_ids, statement, sqlstate):
    with pytest.raises(IntegrityError) as error, database.sessions.begin() as session:
        use_schema(session, research_schema)
        session.execute(text(statement), analysis_ids)
    assert error.value.orig.sqlstate == sqlstate


@pytest.mark.parametrize(("field", "invalid"), [
    ("sha256", "f" * 63), ("byte_length", 0), ("byte_length", 67108865),
    ("content_type", "image/png"), ("kind", "probability_tensor"), ("state", "available"),
])
def test_invalid_artifact_metadata(database, research_schema, analysis_ids, field, invalid):
    fields = dict(kind="kind", content_type="content_type", sha256="sha256",
                  byte_length="byte_length", state="'pending'")
    fields[field] = ":invalid"
    with pytest.raises(IntegrityError) as error, database.sessions.begin() as session:
        use_schema(session, research_schema)
        session.execute(text(
            "INSERT INTO private_artifacts (id, project_id, slice_id, kind, content_type, "
            "sha256, byte_length, state) SELECT :new, project_id, slice_id, "
            f"{', '.join(fields.values())} FROM private_artifacts WHERE id = :input"
        ), {**analysis_ids, "new": uuid4(), "invalid": invalid})
    assert error.value.orig.sqlstate == "23514"


def insert_run(session, ids, artifact_id):
    session.execute(text("""
        INSERT INTO analysis_runs (id, project_id, slice_id, model_version_id, output_schema_version,
                                   requested_by_user_id, execution_device, input_artifact_id)
        SELECT :id, project_id, slice_id, model_version_id, output_schema_version,
               requested_by_user_id, execution_device, :artifact
        FROM analysis_runs WHERE id = :run
    """), {**ids, "id": uuid4(), "artifact": artifact_id})


def test_input_cannot_be_replaced_and_is_checked_on_claim(database, research_schema, analysis_ids):
    with database.sessions.begin() as session:
        use_schema(session, research_schema)
        replacement = add_artifact(session, analysis_ids, "original_tiff", pixel=1)
        original = session.get(PrivateArtifact, analysis_ids["input"])
        assert replacement.id != original.id and replacement.sha256 != original.sha256
        assert replacement.storage_key != original.storage_key
        with pytest.raises(IntegrityError, match="input artifact is immutable"), session.begin_nested():
            session.execute(text("""
                UPDATE analysis_runs SET input_artifact_id = :replacement,
                    state = 'running', started_at = created_at WHERE id = :run
            """), {**analysis_ids, "replacement": replacement.id})
        pending = add_artifact(session, analysis_ids, "original_tiff", available=False)
        with pytest.raises(IntegrityError, match="unavailable analysis input"), session.begin_nested():
            insert_run(session, analysis_ids, pending.id)
        insert_run(session, analysis_ids, replacement.id)
        session.execute(text(
            "UPDATE private_artifacts SET state = 'delete_requested' WHERE id = :input"
        ), analysis_ids)
        with pytest.raises(IntegrityError, match="unavailable analysis input"), session.begin_nested():
            transition(session, analysis_ids["run"], "running")
        session.execute(text("UPDATE private_artifacts SET state = 'deleted' WHERE id = :input"), analysis_ids)
        assert session.get(AnalysisRun, analysis_ids["run"]).input_artifact_id == original.id
        session.refresh(original)
        assert original.state == "deleted" and original.verified_at and original.available_at


def test_claim_blocks_overlapping_artifact_deletion(database, research_schema, analysis_ids):
    with database.sessions() as claim, database.sessions() as deletion:
        with claim.begin():
            use_schema(claim, research_schema)
            transition(claim, analysis_ids["run"], "running")
            with pytest.raises(OperationalError) as blocked, deletion.begin():
                use_schema(deletion, research_schema)
                deletion.execute(text("SET LOCAL lock_timeout = '250ms'"))
                deletion.execute(text(
                    "UPDATE private_artifacts SET state = 'delete_requested' WHERE id = :input"
                ), analysis_ids)
            assert blocked.value.orig.sqlstate == "55P03"
    assert database.engine.pool.checkedout() == 0


def test_missing_roles_roll_back_success_and_outputs(database, research_schema, analysis_ids):
    with pytest.raises(IntegrityError, match="requires four output artifacts"), database.sessions.begin() as session:
        use_schema(session, research_schema)
        transition(session, analysis_ids["run"], "running")
        transition(session, analysis_ids["run"], "succeeded")
        session.add(make_result(analysis_ids["run"]))
        publish_outputs(session, analysis_ids, OUTPUT_ROLES[:-1])
    with database.sessions.begin() as session:
        use_schema(session, research_schema)
        assert session.get(AnalysisRun, analysis_ids["run"]).state == "queued"
        assert session.scalar(text("SELECT count(*) FROM analysis_output_artifacts")) == 0
        assert session.scalar(text("SELECT count(*) FROM private_artifacts")) == 1


def test_output_roles_and_scope(database, research_schema, analysis_ids):
    with database.sessions.begin() as session:
        use_schema(session, research_schema)
        run_id = analysis_ids["run"]
        transition(session, run_id, "running")
        transition(session, run_id, "succeeded")
        session.add(make_result(run_id))
        session.flush()
        mask = add_artifact(session, analysis_ids, "binary_mask", available=False)
        available_mask = add_artifact(session, analysis_ids, "binary_mask")
        another_run_id = session.scalar(text("""
            INSERT INTO analysis_runs (id, project_id, slice_id, model_version_id, output_schema_version,
                                       requested_by_user_id, execution_device, input_artifact_id)
            SELECT :new, project_id, slice_id, model_version_id, output_schema_version,
                   requested_by_user_id, execution_device, input_artifact_id
            FROM analysis_runs WHERE id = :run RETURNING id
        """), {**analysis_ids, "new": uuid4()})
        unrelated = add_artifact(session, {**analysis_ids, "run": another_run_id}, "binary_mask")
        for artifact, role, project, sqlstate in (
            (mask.id, "binary_mask", analysis_ids["project"], "23514"),
            (available_mask.id, "overlay_image", analysis_ids["project"], "23503"),
            (available_mask.id, "binary_mask", analysis_ids["other"], "23503"),
            (unrelated.id, "binary_mask", analysis_ids["project"], "23503"),
        ):
            with pytest.raises(IntegrityError) as error, session.begin_nested():
                insert_output(session, run_id, artifact, role, project)
            assert error.value.orig.sqlstate == sqlstate
        outputs = publish_outputs(session, analysis_ids)
        for statement, sqlstate in (
            ("UPDATE analysis_output_artifacts SET artifact_id = :mask WHERE run_id = :run", "23514"),
            ("DELETE FROM analysis_output_artifacts WHERE run_id = :run", "23514"),
            ("TRUNCATE analysis_output_artifacts", "23514"),
        ):
            with pytest.raises(IntegrityError) as error, session.begin_nested():
                session.execute(text(statement), {**analysis_ids, "mask": mask.id})
            assert error.value.orig.sqlstate == sqlstate
        good_mask = outputs["binary_mask"]
        with pytest.raises(IntegrityError) as error, session.begin_nested():
            insert_output(session, run_id, good_mask, "binary_mask", analysis_ids["project"])
        assert error.value.orig.sqlstate == "23505"


def insert_output(session, run, artifact, role, project):
    session.execute(text("""
        INSERT INTO analysis_output_artifacts (run_id, artifact_id, role, project_id)
        VALUES (:run, :artifact, :role, :project)
    """), {"run": run, "artifact": artifact, "role": role, "project": project})


def test_legacy_runs_block_upgrade(database, research_schema, imaging_hierarchy):
    config = Config(str(ALEMBIC_INI))
    ids = {**imaging_hierarchy, "model": uuid4(), "run": uuid4(), "digest": sha256(b"fixture").hexdigest()}
    with database.engine.begin() as connection:
        use_schema(connection, research_schema)
        config.attributes["connection"] = connection
        command.downgrade(config, "0004_analysis_domain")
        connection.execute(text("""
            INSERT INTO model_versions (id, model_key, version, task_type, architecture, input_specification,
                                        preprocessing_version, output_schema_version, checkpoint_sha256, threshold)
            VALUES (:model, 'synthetic', 'v1', 'binary_segmentation', 'Synthetic',
                    'lgg_composite_tiff_v1', 'synthetic', 'segmentation_metrics_v1', :digest, 0.5)
        """), ids)
        connection.execute(text("""
            INSERT INTO analysis_runs (id, project_id, slice_id, model_version_id, output_schema_version,
                                       requested_by_user_id, execution_device)
            VALUES (:run, :project, :slice, :model, 'segmentation_metrics_v1', :user, 'cpu')
        """), ids)
        with pytest.raises(DBAPIError, match="lack verified input provenance"), connection.begin_nested():
            command.upgrade(config, "head")
        assert connection.scalar(text("SELECT version_num FROM alembic_version")) == "0004_analysis_domain"
        assert connection.scalar(text("SELECT id FROM analysis_runs")) == ids["run"]
        assert "private_artifacts" not in inspect(connection).get_table_names()


def test_populated_downgrade_is_rejected(database, research_schema, analysis_ids):
    config = Config(str(ALEMBIC_INI))
    with database.engine.begin() as connection:
        use_schema(connection, research_schema)
        config.attributes["connection"] = connection
        with pytest.raises(DBAPIError, match="Downgrade would discard"), connection.begin_nested():
            command.downgrade(config, "0004_analysis_domain")
        assert connection.scalar(text("SELECT input_artifact_id FROM analysis_runs")) == analysis_ids["input"]


def test_input_scope_and_retry(database, research_schema, analysis_ids):
    with database.sessions.begin() as session:
        use_schema(session, research_schema)
        sibling_slice = session.scalar(text("""
            INSERT INTO mri_slices (id, project_id, series_id, ordinal)
            VALUES (:new, :project, :series, 99) RETURNING id
        """), {**analysis_ids, "new": uuid4()})
        sibling = add_artifact(session, {**analysis_ids, "slice": sibling_slice}, "original_tiff")
        with pytest.raises(IntegrityError, match="does not match"), session.begin_nested():
            insert_run(session, analysis_ids, sibling.id)
        with pytest.raises(IntegrityError) as scope, session.begin_nested():
            add_artifact(session, {**analysis_ids, "project": analysis_ids["other"]}, "original_tiff")
        assert scope.value.orig.sqlstate == "23503"
        output = add_artifact(session, analysis_ids, "flair_image")
        with pytest.raises(IntegrityError, match="does not match"), session.begin_nested():
            insert_run(session, analysis_ids, output.id)
        retry = add_artifact(session, analysis_ids, "original_tiff", available=False)
        key = retry.storage_key
        for state in ("failed", "pending", "verified", "available"):
            session.execute(text("UPDATE private_artifacts SET state = :state WHERE id = :id"),
                            {"state": state, "id": retry.id})
        session.refresh(retry)
        assert retry.storage_key == key
        assert retry.created_at <= retry.verified_at <= retry.available_at == retry.state_changed_at


def test_notes_and_audit_integrity(database, research_schema, imaging_hierarchy):
    ids = {**imaging_hierarchy, "note": uuid4(), "audit": uuid4()}
    with database.sessions.begin() as session:
        use_schema(session, research_schema)
        for project in ("project", "other"):
            session.execute(text("""
                INSERT INTO project_memberships (id, project_id, user_id, role)
                VALUES (:id, :project, :user, 'researcher')
            """), {"id": uuid4(), "project": ids[project], "user": ids["user"]})
        note_insert = text("""
            INSERT INTO research_notes (id, project_id, case_id, author_user_id, body)
            VALUES (:note, :project, :case, :user, :body)
        """)
        for overrides, code in (
            ({"project": ids["other"]}, "23503"),
            ({"user": uuid4()}, "23503"),
            ({"body": "é" * 4097}, "23514"),
            ({"body": " \t\n"}, "23514"),
        ):
            with pytest.raises(IntegrityError) as error, session.begin_nested():
                session.execute(note_insert, {**ids, "body": "Synthetic observation", **overrides})
            assert error.value.orig.sqlstate == code
        session.execute(note_insert, {**ids, "body": "Synthetic observation"})
        session.execute(text("UPDATE research_notes SET body = 'Revised observation' WHERE id = :note"), ids)
        updated_at = session.scalar(text("SELECT updated_at FROM research_notes WHERE id = :note"), ids)
        session.execute(text("UPDATE research_notes SET archived_at = now() WHERE id = :note"), ids)
        note = session.execute(text("""
            SELECT body, created_at, updated_at, archived_at FROM research_notes WHERE id = :note
        """), ids).one()
        assert note.body == "Revised observation"
        assert note.created_at <= updated_at <= note.updated_at == note.archived_at
        assert note.archived_at.utcoffset() == timedelta(0)

        audit_insert = text("""
            INSERT INTO audit_events (id, project_id, actor_kind, actor_user_id, event_type, subject_kind, subject_id)
            VALUES (:audit, :project, :actor, :user, :event, :subject, :note)
        """)
        event = {**ids, "actor": "human", "event": "note_archived", "subject": "note"}
        for overrides, code in (
            ({"actor": "system"}, "23514"),
            ({"user": None}, "23514"),
            ({"user": uuid4()}, "23503"),
            ({"subject": "x" * 8193}, "23514"),
            ({"event": "note_archived", "subject": "artifact"}, "23514"),
        ):
            with pytest.raises(IntegrityError) as error, session.begin_nested():
                session.execute(audit_insert, {**event, **overrides})
            assert error.value.orig.sqlstate == code
        session.execute(audit_insert, event)
        session.execute(audit_insert, {**event, "audit": uuid4(), "actor": "system", "user": None})
        for statement in (
            "UPDATE research_notes SET archived_at = NULL WHERE id = :note",
            "DELETE FROM research_notes WHERE id = :note",
            "TRUNCATE research_notes",
            "UPDATE audit_events SET subject_id = id WHERE id = :audit",
            "DELETE FROM audit_events WHERE id = :audit",
            "TRUNCATE audit_events",
        ):
            with pytest.raises(IntegrityError) as error, session.begin_nested():
                session.execute(text(statement), ids)
            assert error.value.orig.sqlstate == "23514"
    assert database.engine.pool.checkedout() == 0


def test_catalog_protections(database, research_schema):
    with database.sessions.begin() as session:
        use_schema(session, research_schema)
        triggers = {
            (row.relname, row.tgname): (row.tgdeferrable, row.tginitdeferred, row.tgenabled)
            for row in session.execute(text("""
                SELECT c.relname, t.tgname, t.tgdeferrable, t.tginitdeferred, t.tgenabled
                FROM pg_trigger t JOIN pg_class c ON c.oid = t.tgrelid
                JOIN pg_namespace n ON n.oid = c.relnamespace
                WHERE n.nspname = current_schema() AND NOT t.tgisinternal
            """))
        }
        assert triggers["analysis_runs", "successful_analysis_requires_result"] == (True, True, "O")
        assert triggers["analysis_results", "published_result_requires_outputs"] == (True, True, "O")
        for table, trigger in (
            ("analysis_runs", "analysis_input_artifact"),
            ("private_artifacts", "private_artifact_lifecycle"),
            ("analysis_output_artifacts", "available_output_artifact"),
            ("analysis_output_artifacts", "immutable_output_artifact"),
            ("research_notes", "research_note_history"),
            ("audit_events", "append_only_audit_event"),
            ("audit_events", "no_research_truncate"),
        ):
            assert triggers[table, trigger] == (False, False, "O")
