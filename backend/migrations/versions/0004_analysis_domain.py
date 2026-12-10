"""Analysis domain.

Revision ID: 0004_analysis_domain
Revises: 0003_imaging_domain
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "0004_analysis_domain"
down_revision = "0003_imaging_domain"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_unique_constraint('uq_mri_slices_project_id_id', 'mri_slices', ['project_id', 'id'])
    op.create_table(
        'model_versions',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('model_key', sa.Text(), nullable=False),
        sa.Column('version', sa.Text(), nullable=False),
        sa.Column('task_type', sa.Text(), nullable=False),
        sa.Column('architecture', sa.Text(), nullable=False),
        sa.Column('input_specification', sa.Text(), nullable=False),
        sa.Column('preprocessing_version', sa.Text(), nullable=False),
        sa.Column('output_schema_version', sa.Text(), nullable=False),
        sa.Column('checkpoint_sha256', sa.Text(), nullable=False),
        sa.Column('checkpoint_epoch', sa.Integer(), nullable=True),
        sa.Column('threshold', sa.Double(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint("(task_type = 'binary_segmentation' AND threshold IS NOT NULL AND threshold > 0 AND threshold < 1) OR (task_type <> 'binary_segmentation' AND threshold IS NULL)", name=op.f('ck_model_versions_threshold')),
        sa.CheckConstraint("char_length(architecture) BETWEEN 1 AND 255 AND architecture ~ '^[A-Za-z0-9][A-Za-z0-9 ._()+-]*$' AND architecture = btrim(architecture)", name=op.f('ck_model_versions_architecture')),
        sa.CheckConstraint("checkpoint_sha256 ~ '^[0-9a-f]{64}$'", name=op.f('ck_model_versions_checkpoint_digest')),
        sa.CheckConstraint("input_specification ~ '^[a-z0-9][a-z0-9_.-]{0,127}$'", name=op.f('ck_model_versions_input_specification')),
        sa.CheckConstraint("model_key ~ '^[a-z0-9][a-z0-9_.-]{0,127}$'", name=op.f('ck_model_versions_model_key')),
        sa.CheckConstraint("output_schema_version <> 'segmentation_metrics_v1' OR task_type = 'binary_segmentation'", name=op.f('ck_model_versions_output_task')),
        sa.CheckConstraint("output_schema_version ~ '^[a-z0-9][a-z0-9_.-]{0,127}$'", name=op.f('ck_model_versions_output_schema_version')),
        sa.CheckConstraint("preprocessing_version ~ '^[a-z0-9][a-z0-9_.-]{0,127}$'", name=op.f('ck_model_versions_preprocessing_version')),
        sa.CheckConstraint("task_type ~ '^[a-z0-9][a-z0-9_.-]{0,127}$'", name=op.f('ck_model_versions_task_type')),
        sa.CheckConstraint("version ~ '^[a-z0-9][a-z0-9_.-]{0,127}$'", name=op.f('ck_model_versions_version')),
        sa.CheckConstraint('checkpoint_epoch >= 0', name=op.f('ck_model_versions_checkpoint_epoch')),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_model_versions')),
        sa.UniqueConstraint('id', 'output_schema_version', name=op.f('uq_model_versions_id_output_schema_version')),
        sa.UniqueConstraint('model_key', 'version', name=op.f('uq_model_versions_model_key_version'))
    )
    op.create_table(
        'analysis_runs',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('project_id', sa.Uuid(), nullable=False),
        sa.Column('slice_id', sa.Uuid(), nullable=False),
        sa.Column('model_version_id', sa.Uuid(), nullable=False),
        sa.Column('output_schema_version', sa.Text(), nullable=False),
        sa.Column('requested_by_user_id', sa.Uuid(), nullable=False),
        sa.Column('execution_device', sa.Text(), nullable=False),
        sa.Column('state', sa.Text(), server_default='queued', nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('started_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('finished_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('failure_code', sa.Text(), nullable=True),
        sa.CheckConstraint("(state = 'failed') = (failure_code IS NOT NULL) AND (failure_code IS NULL OR failure_code IN ('invalid_input', 'model_unavailable', 'execution_failed'))", name=op.f('ck_analysis_runs_failure_code')),
        sa.CheckConstraint("(state = 'queued' AND started_at IS NULL AND finished_at IS NULL) OR (state = 'running' AND started_at IS NOT NULL AND finished_at IS NULL) OR (state IN ('succeeded', 'failed') AND started_at IS NOT NULL AND finished_at IS NOT NULL) OR (state = 'cancelled' AND finished_at IS NOT NULL)", name=op.f('ck_analysis_runs_state_timestamps')),
        sa.CheckConstraint("execution_device IN ('cpu', 'cuda')", name=op.f('ck_analysis_runs_device')),
        sa.CheckConstraint('isfinite(created_at) AND (started_at IS NULL OR (isfinite(started_at) AND started_at >= created_at)) AND (finished_at IS NULL OR (isfinite(finished_at) AND finished_at >= coalesce(started_at, created_at)))', name=op.f('ck_analysis_runs_timestamp_order')),
        sa.ForeignKeyConstraint(['model_version_id', 'output_schema_version'], ['model_versions.id', 'model_versions.output_schema_version'], name=op.f('fk_analysis_runs_model_version_id_output_schema_version_model_versions'), ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['project_id', 'slice_id'], ['mri_slices.project_id', 'mri_slices.id'], name=op.f('fk_analysis_runs_project_id_slice_id_mri_slices'), ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['project_id'], ['research_projects.id'], name=op.f('fk_analysis_runs_project_id_research_projects'), ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['requested_by_user_id'], ['users.id'], name=op.f('fk_analysis_runs_requested_by_user_id_users'), ondelete='RESTRICT'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_analysis_runs')),
        sa.UniqueConstraint('id', 'state', 'output_schema_version', name=op.f('uq_analysis_runs_id_state_output_schema_version'))
    )
    op.create_index(op.f('ix_analysis_runs_model_version_id_output_schema_version'), 'analysis_runs', ['model_version_id', 'output_schema_version'], unique=False)
    op.create_index(op.f('ix_analysis_runs_project_id_slice_id_created_at_id'), 'analysis_runs', ['project_id', 'slice_id', 'created_at', 'id'], unique=False)
    op.create_index(op.f('ix_analysis_runs_requested_by_user_id'), 'analysis_runs', ['requested_by_user_id'], unique=False)
    _create_component_validator()
    op.create_table(
        'analysis_results',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('run_id', sa.Uuid(), nullable=False),
        sa.Column('run_state', sa.Text(), server_default='succeeded', nullable=False),
        sa.Column('schema_version', sa.Text(), server_default='segmentation_metrics_v1', nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('total_image_pixels', sa.Integer(), nullable=False),
        sa.Column('positive_pixels', sa.Integer(), nullable=False),
        sa.Column('positive_area_percentage', sa.Double(), nullable=False),
        sa.Column('connected_component_count', sa.Integer(), nullable=False),
        sa.Column('largest_component_pixels', sa.Integer(), nullable=True),
        sa.Column('maximum_model_score', sa.Double(), nullable=False),
        sa.Column('mean_positive_model_score', sa.Double(), nullable=True),
        sa.Column('inference_time_ms', sa.Double(), nullable=False),
        sa.Column('components', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('components_truncated', sa.Boolean(), nullable=False),
        sa.CheckConstraint("inference_time_ms >= 0 AND inference_time_ms < 'Infinity'::double precision", name=op.f('ck_analysis_results_inference_time')),
        sa.CheckConstraint("run_state = 'succeeded' AND schema_version = 'segmentation_metrics_v1'", name=op.f('ck_analysis_results_schema')),
        sa.CheckConstraint('(positive_pixels = 0 AND connected_component_count = 0 AND largest_component_pixels IS NULL AND mean_positive_model_score IS NULL) OR (positive_pixels > 0 AND connected_component_count > 0 AND largest_component_pixels IS NOT NULL AND largest_component_pixels BETWEEN 1 AND positive_pixels - connected_component_count + 1 AND mean_positive_model_score IS NOT NULL AND mean_positive_model_score BETWEEN 0 AND maximum_model_score)', name=op.f('ck_analysis_results_mask_summary')),
        sa.CheckConstraint('components_truncated = (connected_component_count > 64) AND valid_segmentation_components_v1(components, connected_component_count, positive_pixels, largest_component_pixels)', name=op.f('ck_analysis_results_components')),
        sa.CheckConstraint('maximum_model_score BETWEEN 0 AND 1', name=op.f('ck_analysis_results_maximum_score')),
        sa.CheckConstraint('total_image_pixels = 65536 AND positive_pixels BETWEEN 0 AND total_image_pixels AND positive_area_percentage = 100.0::double precision * positive_pixels / NULLIF(total_image_pixels, 0) AND connected_component_count BETWEEN 0 AND positive_pixels', name=op.f('ck_analysis_results_pixel_totals')),
        sa.ForeignKeyConstraint(['run_id', 'run_state', 'schema_version'], ['analysis_runs.id', 'analysis_runs.state', 'analysis_runs.output_schema_version'], name=op.f('fk_analysis_results_run_id_run_state_schema_version_analysis_runs'), ondelete='RESTRICT'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_analysis_results')),
        sa.UniqueConstraint('run_id', name=op.f('uq_analysis_results_run_id'))
    )
    _create_history_triggers()


def _create_component_validator() -> None:
    op.execute("""
        CREATE FUNCTION valid_segmentation_components_v1(
            components jsonb, component_count integer, positive_pixels integer, largest_component integer
        ) RETURNS boolean
        LANGUAGE plpgsql IMMUTABLE SET search_path = pg_catalog AS $$
        DECLARE
            component jsonb;
            field text;
            x numeric;
            y numeric;
            width numeric;
            height numeric;
            area numeric;
            previous_area numeric;
            area_sum numeric := 0;
        BEGIN
            IF jsonb_typeof(components) <> 'array' OR octet_length(components::text) > 32768 THEN
                RETURN false;
            END IF;
            IF jsonb_array_length(components) <> least(component_count, 64) THEN
                RETURN false;
            END IF;
            FOR component IN SELECT value FROM jsonb_array_elements(components) LOOP
                IF jsonb_typeof(component) <> 'object' THEN
                    RETURN false;
                END IF;
                IF (SELECT count(*) FROM jsonb_object_keys(component)) <> 7 THEN
                    RETURN false;
                END IF;
                FOREACH field IN ARRAY ARRAY['x', 'y', 'width', 'height', 'centroid_x', 'centroid_y', 'area_pixels'] LOOP
                    IF jsonb_typeof(component -> field) IS DISTINCT FROM 'number' THEN
                        RETURN false;
                    END IF;
                END LOOP;
                x := (component ->> 'x')::numeric;
                y := (component ->> 'y')::numeric;
                width := (component ->> 'width')::numeric;
                height := (component ->> 'height')::numeric;
                area := (component ->> 'area_pixels')::numeric;
                IF x <> trunc(x) OR y <> trunc(y) OR width <> trunc(width)
                    OR height <> trunc(height) OR area <> trunc(area)
                    OR x < 0 OR y < 0 OR width NOT BETWEEN 1 AND 256 OR height NOT BETWEEN 1 AND 256
                    OR x + width > 256 OR y + height > 256
                    OR area NOT BETWEEN 1 AND width * height
                    OR (component ->> 'centroid_x')::numeric NOT BETWEEN x AND x + width - 1
                    OR (component ->> 'centroid_y')::numeric NOT BETWEEN y AND y + height - 1
                    OR (previous_area IS NULL AND area IS DISTINCT FROM largest_component)
                    OR area > previous_area THEN
                    RETURN false;
                END IF;
                previous_area := area;
                area_sum := area_sum + area;
            END LOOP;
            IF component_count <= 64 THEN
                RETURN area_sum = positive_pixels;
            END IF;
            RETURN positive_pixels - area_sum BETWEEN component_count - 64
                AND (component_count - 64) * previous_area;
        END;
        $$
    """)


def _create_history_triggers() -> None:
    op.execute("""
        CREATE FUNCTION reject_analysis_history_mutation() RETURNS trigger
        LANGUAGE plpgsql SET search_path = pg_catalog AS $$
        BEGIN
            RAISE EXCEPTION 'Historical analysis records are immutable' USING ERRCODE = '23514';
        END;
        $$
    """)
    for table in ("model_versions", "analysis_results"):
        op.execute(f"""
            CREATE TRIGGER immutable_history BEFORE UPDATE OR DELETE ON {table}
            FOR EACH ROW EXECUTE FUNCTION reject_analysis_history_mutation()
        """)
    for table in ("model_versions", "analysis_results", "analysis_runs"):
        op.execute(f"""
            CREATE TRIGGER no_history_truncate BEFORE TRUNCATE ON {table}
            FOR EACH STATEMENT EXECUTE FUNCTION reject_analysis_history_mutation()
        """)
    op.execute("""
        CREATE FUNCTION enforce_analysis_run_lifecycle() RETURNS trigger
        LANGUAGE plpgsql SET search_path = pg_catalog AS $$
        BEGIN
            IF TG_OP = 'INSERT' THEN
                IF NEW.state = 'queued' THEN
                    RETURN NEW;
                END IF;
            ELSIF TG_OP = 'UPDATE' THEN
                IF (NEW.id, NEW.project_id, NEW.slice_id, NEW.model_version_id, NEW.output_schema_version,
                    NEW.requested_by_user_id, NEW.execution_device, NEW.created_at)
                   IS NOT DISTINCT FROM
                   (OLD.id, OLD.project_id, OLD.slice_id, OLD.model_version_id, OLD.output_schema_version,
                    OLD.requested_by_user_id, OLD.execution_device, OLD.created_at)
                   AND (
                       (OLD.state = 'queued' AND NEW.state = 'running')
                       OR (OLD.state = 'queued' AND NEW.state = 'cancelled' AND NEW.started_at IS NULL)
                       OR (OLD.state = 'running' AND NEW.state IN ('succeeded', 'failed', 'cancelled')
                           AND NEW.started_at IS NOT DISTINCT FROM OLD.started_at)
                   ) THEN
                    RETURN NEW;
                END IF;
            END IF;
            RAISE EXCEPTION 'Invalid analysis run mutation' USING ERRCODE = '23514';
        END;
        $$
    """)
    op.execute("""
        CREATE TRIGGER analysis_run_lifecycle BEFORE INSERT OR UPDATE OR DELETE ON analysis_runs
        FOR EACH ROW EXECUTE FUNCTION enforce_analysis_run_lifecycle()
    """)
    op.execute("""
        CREATE FUNCTION require_successful_analysis_result() RETURNS trigger
        LANGUAGE plpgsql SET search_path = pg_catalog AS $$
        DECLARE
            result_exists boolean;
        BEGIN
            EXECUTE format('SELECT EXISTS (SELECT 1 FROM %I.analysis_results WHERE run_id = $1)', TG_TABLE_SCHEMA)
                INTO result_exists USING NEW.id;
            IF NOT result_exists THEN
                RAISE EXCEPTION 'Successful analysis requires a published result' USING ERRCODE = '23514';
            END IF;
            RETURN NULL;
        END;
        $$
    """)
    op.execute("""
        CREATE CONSTRAINT TRIGGER successful_analysis_requires_result
        AFTER UPDATE ON analysis_runs DEFERRABLE INITIALLY DEFERRED
        FOR EACH ROW WHEN (NEW.state = 'succeeded')
        EXECUTE FUNCTION require_successful_analysis_result()
    """)


def downgrade() -> None:
    op.drop_table("analysis_results")
    op.drop_table("analysis_runs")
    op.drop_table("model_versions")
    op.execute("DROP FUNCTION require_successful_analysis_result()")
    op.execute("DROP FUNCTION enforce_analysis_run_lifecycle()")
    op.execute("DROP FUNCTION reject_analysis_history_mutation()")
    op.execute("DROP FUNCTION valid_segmentation_components_v1(jsonb, integer, integer, integer)")
    op.drop_constraint("uq_mri_slices_project_id_id", "mri_slices", type_="unique")
