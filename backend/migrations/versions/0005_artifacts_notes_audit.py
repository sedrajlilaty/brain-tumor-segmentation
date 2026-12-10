"""Private artifacts, research notes and audit events.

Revision ID: 0005_artifacts_notes_audit
Revises: 0004_analysis_domain
"""

from alembic import op
import sqlalchemy as sa


revision = '0005_artifacts_notes_audit'
down_revision = '0004_analysis_domain'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("LOCK TABLE analysis_runs IN ACCESS EXCLUSIVE MODE")
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM analysis_runs) THEN
                RAISE EXCEPTION 'Legacy analysis runs lack verified input provenance';
            END IF;
        END $$
    """)
    op.create_table('audit_events',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('project_id', sa.Uuid(), nullable=False),
        sa.Column('actor_kind', sa.Text(), nullable=False),
        sa.Column('actor_user_id', sa.Uuid(), nullable=True),
        sa.Column('event_type', sa.Text(), nullable=False),
        sa.Column('subject_kind', sa.Text(), nullable=False),
        sa.Column('subject_id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint("(actor_kind = 'human' AND actor_user_id IS NOT NULL) OR (actor_kind = 'system' AND actor_user_id IS NULL)", name=op.f('ck_audit_events_actor')),
        sa.CheckConstraint(
            "(event_type IN ('research_entity_created', 'research_entity_archived') "
            "AND subject_kind IN ('project', 'participant', 'case', 'study', 'series', 'slice')) OR "
            "(event_type IN ('analysis_requested', 'analysis_published') AND subject_kind = 'analysis_run') OR "
            "(event_type IN ('artifact_accessed', 'artifact_state_changed') AND subject_kind = 'artifact') OR "
            "(event_type IN ('membership_changed', 'authorization_changed') AND subject_kind = 'membership') OR "
            "(event_type IN ('note_created', 'note_edited', 'note_archived') AND subject_kind = 'note')",
            name=op.f('ck_audit_events_event_subject'),
        ),
        sa.CheckConstraint("isfinite(created_at)", name=op.f('ck_audit_events_created_at')),
        sa.ForeignKeyConstraint(['project_id', 'actor_user_id'], ['project_memberships.project_id', 'project_memberships.user_id'], name='fk_audit_events_actor', ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['project_id'], ['research_projects.id'], name=op.f('fk_audit_events_project_id_research_projects'), ondelete='RESTRICT'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_audit_events'))
    )
    op.create_index(op.f('ix_audit_events_project_id_actor_user_id'), 'audit_events', ['project_id', 'actor_user_id'], unique=False)
    op.create_index(op.f('ix_audit_events_project_id_created_at_id'), 'audit_events', ['project_id', 'created_at', 'id'], unique=False)
    op.create_table('research_notes',
        sa.Column('project_id', sa.Uuid(), nullable=False),
        sa.Column('case_id', sa.Uuid(), nullable=False),
        sa.Column('author_user_id', sa.Uuid(), nullable=False),
        sa.Column('body', sa.Text(), nullable=False),
        sa.Column('archived_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint("octet_length(body) <= 8192 AND body ~ '[^[:space:]]'", name=op.f('ck_research_notes_body')),
        sa.ForeignKeyConstraint(['project_id', 'author_user_id'], ['project_memberships.project_id', 'project_memberships.user_id'], name='fk_research_notes_author', ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['project_id', 'case_id'], ['cases.project_id', 'cases.id'], name=op.f('fk_research_notes_project_id_case_id_cases'), ondelete='RESTRICT'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_research_notes'))
    )
    op.create_index(op.f('ix_research_notes_project_id_author_user_id'), 'research_notes', ['project_id', 'author_user_id'], unique=False)
    op.create_index(op.f('ix_research_notes_project_id_case_id_created_at'), 'research_notes', ['project_id', 'case_id', 'created_at'], unique=False)
    op.create_table('private_artifacts',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('project_id', sa.Uuid(), nullable=False),
        sa.Column('slice_id', sa.Uuid(), nullable=True),
        sa.Column('run_id', sa.Uuid(), nullable=True),
        sa.Column('kind', sa.Text(), nullable=False),
        sa.Column('storage_key', sa.Uuid(), server_default=sa.text('gen_random_uuid()'), nullable=False),
        sa.Column('content_type', sa.Text(), nullable=False),
        sa.Column('byte_length', sa.BigInteger(), nullable=False),
        sa.Column('sha256', sa.Text(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('state', sa.Text(), server_default='pending', nullable=False),
        sa.Column('state_changed_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('verified_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('available_at', sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("(kind = 'original_tiff' AND content_type = 'image/tiff' AND slice_id IS NOT NULL AND run_id IS NULL) OR (kind IN ('binary_mask', 'flair_image', 'overlay_image', 'probability_map_visualization') AND content_type = 'image/png' AND slice_id IS NULL AND run_id IS NOT NULL)", name=op.f('ck_private_artifacts_purpose')),
        sa.CheckConstraint("sha256 ~ '^[0-9a-f]{64}$'", name=op.f('ck_private_artifacts_digest')),
        sa.CheckConstraint("state IN ('pending', 'failed', 'verified', 'available', 'delete_requested', 'deleted')", name=op.f('ck_private_artifacts_state')),
        sa.CheckConstraint('byte_length BETWEEN 1 AND 67108864', name=op.f('ck_private_artifacts_byte_length')),
        sa.ForeignKeyConstraint(['project_id', 'slice_id'], ['mri_slices.project_id', 'mri_slices.id'], name=op.f('fk_private_artifacts_project_id_slice_id_mri_slices'), ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['project_id'], ['research_projects.id'], name=op.f('fk_private_artifacts_project_id_research_projects'), ondelete='RESTRICT'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_private_artifacts')),
        sa.UniqueConstraint('project_id', 'run_id', 'kind', 'id', name=op.f('uq_private_artifacts_project_id_run_id_kind_id')),
        sa.UniqueConstraint('project_id', 'slice_id', 'id', name=op.f('uq_private_artifacts_project_id_slice_id_id')),
        sa.UniqueConstraint('storage_key', name=op.f('uq_private_artifacts_storage_key'))
    )
    op.create_index(op.f('ix_private_artifacts_state_state_changed_at'), 'private_artifacts', ['state', 'state_changed_at'], unique=False)
    op.create_table('analysis_output_artifacts',
        sa.Column('run_id', sa.Uuid(), nullable=False),
        sa.Column('role', sa.Text(), nullable=False),
        sa.Column('project_id', sa.Uuid(), nullable=False),
        sa.Column('artifact_id', sa.Uuid(), nullable=False),
        sa.CheckConstraint("role IN ('binary_mask', 'flair_image', 'overlay_image', 'probability_map_visualization')", name=op.f('ck_analysis_output_artifacts_role')),
        sa.ForeignKeyConstraint(['project_id', 'run_id', 'role', 'artifact_id'], ['private_artifacts.project_id', 'private_artifacts.run_id', 'private_artifacts.kind', 'private_artifacts.id'], name='fk_analysis_output_artifacts_artifact', ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['run_id'], ['analysis_results.run_id'], name=op.f('fk_analysis_output_artifacts_run_id_analysis_results'), ondelete='RESTRICT'),
        sa.PrimaryKeyConstraint('run_id', 'role', name=op.f('pk_analysis_output_artifacts'))
    )
    op.add_column('analysis_runs', sa.Column('input_artifact_id', sa.Uuid(), nullable=False))
    op.create_index('ix_analysis_runs_input_artifact', 'analysis_runs', ['project_id', 'slice_id', 'input_artifact_id'], unique=False)
    op.create_unique_constraint(op.f('uq_analysis_runs_project_id_id'), 'analysis_runs', ['project_id', 'id'])
    op.create_foreign_key('fk_analysis_runs_input_artifact', 'analysis_runs', 'private_artifacts', ['project_id', 'slice_id', 'input_artifact_id'], ['project_id', 'slice_id', 'id'], ondelete='RESTRICT')
    op.create_foreign_key(
        'fk_private_artifacts_run', 'private_artifacts', 'analysis_runs',
        ['project_id', 'run_id'], ['project_id', 'id'], ondelete='RESTRICT',
    )
    _create_triggers()


def _create_triggers() -> None:
    op.execute("""
        CREATE FUNCTION enforce_private_artifact_lifecycle() RETURNS trigger
        LANGUAGE plpgsql SET search_path = pg_catalog AS $$
        BEGIN
            IF TG_OP = 'INSERT' THEN
                IF NEW.state = 'pending' AND NEW.verified_at IS NULL AND NEW.available_at IS NULL THEN
                    NEW.storage_key := gen_random_uuid();
                    NEW.created_at := clock_timestamp();
                    NEW.state_changed_at := NEW.created_at;
                    RETURN NEW;
                END IF;
            ELSIF TG_OP = 'UPDATE' THEN
                IF (NEW.id, NEW.project_id, NEW.slice_id, NEW.run_id, NEW.kind, NEW.storage_key,
                    NEW.content_type, NEW.byte_length, NEW.sha256, NEW.created_at)
                   IS NOT DISTINCT FROM
                   (OLD.id, OLD.project_id, OLD.slice_id, OLD.run_id, OLD.kind, OLD.storage_key,
                    OLD.content_type, OLD.byte_length, OLD.sha256, OLD.created_at)
                   AND (
                       (OLD.state = 'pending' AND NEW.state IN ('verified', 'failed', 'delete_requested'))
                       OR (OLD.state = 'failed' AND NEW.state IN ('pending', 'delete_requested'))
                       OR (OLD.state = 'verified' AND NEW.state IN ('available', 'delete_requested'))
                       OR (OLD.state = 'available' AND NEW.state = 'delete_requested')
                       OR (OLD.state = 'delete_requested' AND NEW.state = 'deleted')
                   ) THEN
                    NEW.state_changed_at := greatest(clock_timestamp(), OLD.state_changed_at);
                    NEW.verified_at := CASE WHEN NEW.state = 'verified' THEN NEW.state_changed_at
                                            ELSE OLD.verified_at END;
                    NEW.available_at := CASE WHEN NEW.state = 'available' THEN NEW.state_changed_at
                                             ELSE OLD.available_at END;
                    RETURN NEW;
                END IF;
            END IF;
            RAISE EXCEPTION 'Invalid private artifact mutation' USING ERRCODE = '23514';
        END;
        $$
    """)
    op.execute("""
        CREATE FUNCTION enforce_analysis_input_artifact() RETURNS trigger
        LANGUAGE plpgsql SET search_path = pg_catalog AS $$
        DECLARE
            eligible boolean;
        BEGIN
            IF TG_OP = 'UPDATE' AND NEW.input_artifact_id IS DISTINCT FROM OLD.input_artifact_id THEN
                RAISE EXCEPTION 'Analysis input artifact is immutable' USING ERRCODE = '23514';
            END IF;
            IF TG_OP = 'INSERT' OR NEW.state = 'running' THEN
                EXECUTE format(
                    'SELECT a.state = ''available'' AND a.verified_at IS NOT NULL
                        AND a.kind = ''original_tiff'' AND m.input_specification = ''lgg_composite_tiff_v1''
                     FROM %1$I.private_artifacts a CROSS JOIN %1$I.model_versions m
                     WHERE a.id = $1 AND a.project_id = $2 AND a.slice_id = $3
                       AND m.id = $4 AND m.output_schema_version = $5 FOR SHARE OF a',
                    TG_TABLE_SCHEMA
                ) INTO eligible USING NEW.input_artifact_id, NEW.project_id, NEW.slice_id,
                    NEW.model_version_id, NEW.output_schema_version;
                IF eligible IS NULL THEN
                    RAISE EXCEPTION 'Analysis input or model does not match its parent keys' USING ERRCODE = '23503';
                ELSIF NOT eligible THEN
                    RAISE EXCEPTION 'Incompatible or unavailable analysis input artifact' USING ERRCODE = '23514';
                END IF;
            END IF;
            RETURN NEW;
        END;
        $$
    """)
    op.execute("""
        CREATE FUNCTION require_available_output_artifact() RETURNS trigger
        LANGUAGE plpgsql SET search_path = pg_catalog AS $$
        DECLARE
            eligible boolean;
        BEGIN
            EXECUTE format(
                'SELECT state = ''available'' AND verified_at IS NOT NULL
                 FROM %I.private_artifacts
                 WHERE id = $1 AND project_id = $2 AND run_id = $3 AND kind = $4 FOR SHARE',
                TG_TABLE_SCHEMA
            ) INTO eligible USING NEW.artifact_id, NEW.project_id, NEW.run_id, NEW.role;
            IF eligible IS NULL THEN
                RAISE EXCEPTION 'Analysis output does not match its artifact owner and purpose' USING ERRCODE = '23503';
            ELSIF NOT eligible THEN
                RAISE EXCEPTION 'Analysis output artifact must be available' USING ERRCODE = '23514';
            END IF;
            RETURN NEW;
        END;
        $$
    """)
    op.execute("""
        CREATE FUNCTION require_analysis_output_artifacts() RETURNS trigger
        LANGUAGE plpgsql SET search_path = pg_catalog AS $$
        DECLARE
            output_count integer;
        BEGIN
            EXECUTE format(
                'SELECT count(*) FROM %1$I.analysis_output_artifacts o
                 JOIN %1$I.private_artifacts a ON a.id = o.artifact_id
                 WHERE o.run_id = $1 AND a.state = ''available''',
                TG_TABLE_SCHEMA
            ) INTO output_count USING NEW.run_id;
            IF output_count <> 4 THEN
                RAISE EXCEPTION 'Published segmentation requires four output artifacts' USING ERRCODE = '23514';
            END IF;
            RETURN NULL;
        END;
        $$
    """)
    op.execute("""
        CREATE FUNCTION enforce_research_note_history() RETURNS trigger
        LANGUAGE plpgsql SET search_path = pg_catalog AS $$
        BEGIN
            IF TG_OP = 'INSERT' AND NEW.archived_at IS NULL THEN
                NEW.created_at := clock_timestamp();
                NEW.updated_at := NEW.created_at;
                RETURN NEW;
            ELSIF TG_OP = 'UPDATE' AND OLD.archived_at IS NULL
                AND (NEW.id, NEW.project_id, NEW.case_id, NEW.author_user_id, NEW.created_at)
                    IS NOT DISTINCT FROM
                    (OLD.id, OLD.project_id, OLD.case_id, OLD.author_user_id, OLD.created_at)
                AND (NEW.archived_at IS NULL OR NEW.body IS NOT DISTINCT FROM OLD.body) THEN
                NEW.updated_at := greatest(clock_timestamp(), OLD.updated_at);
                IF NEW.archived_at IS NOT NULL THEN
                    NEW.archived_at := NEW.updated_at;
                END IF;
                RETURN NEW;
            END IF;
            RAISE EXCEPTION 'Invalid research note mutation' USING ERRCODE = '23514';
        END;
        $$
    """)
    op.execute("""
        CREATE FUNCTION reject_research_history_mutation() RETURNS trigger
        LANGUAGE plpgsql SET search_path = pg_catalog AS $$
        BEGIN
            RAISE EXCEPTION 'Research history cannot be removed or rewritten' USING ERRCODE = '23514';
        END;
        $$
    """)
    for table, name, actions, function in (
        ("private_artifacts", "private_artifact_lifecycle", "INSERT OR UPDATE OR DELETE", "enforce_private_artifact_lifecycle"),
        ("analysis_runs", "analysis_input_artifact", "INSERT OR UPDATE", "enforce_analysis_input_artifact"),
        ("analysis_output_artifacts", "available_output_artifact", "INSERT", "require_available_output_artifact"),
        ("analysis_output_artifacts", "immutable_output_artifact", "UPDATE OR DELETE", "reject_research_history_mutation"),
        ("research_notes", "research_note_history", "INSERT OR UPDATE OR DELETE", "enforce_research_note_history"),
        ("audit_events", "append_only_audit_event", "UPDATE OR DELETE", "reject_research_history_mutation"),
    ):
        op.execute(f"""
            CREATE TRIGGER {name} BEFORE {actions} ON {table}
            FOR EACH ROW EXECUTE FUNCTION {function}()
        """)
    for table in ("private_artifacts", "analysis_output_artifacts", "research_notes", "audit_events"):
        op.execute(f"""
            CREATE TRIGGER no_research_truncate BEFORE TRUNCATE ON {table}
            FOR EACH STATEMENT EXECUTE FUNCTION reject_research_history_mutation()
        """)
    op.execute("""
        CREATE CONSTRAINT TRIGGER published_result_requires_outputs
        AFTER INSERT ON analysis_results DEFERRABLE INITIALLY DEFERRED
        FOR EACH ROW EXECUTE FUNCTION require_analysis_output_artifacts()
    """)


def downgrade() -> None:
    op.execute("LOCK TABLE analysis_runs, private_artifacts, research_notes, audit_events IN ACCESS EXCLUSIVE MODE")
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM analysis_runs)
                OR EXISTS (SELECT 1 FROM private_artifacts)
                OR EXISTS (SELECT 1 FROM research_notes)
                OR EXISTS (SELECT 1 FROM audit_events) THEN
                RAISE EXCEPTION 'Downgrade would discard research history or private artifact metadata';
            END IF;
        END $$
    """)
    op.execute("DROP TRIGGER published_result_requires_outputs ON analysis_results")
    op.execute("DROP TRIGGER analysis_input_artifact ON analysis_runs")
    op.drop_constraint('fk_analysis_runs_input_artifact', 'analysis_runs', type_='foreignkey')
    op.drop_index('ix_analysis_runs_input_artifact', table_name='analysis_runs')
    op.drop_column('analysis_runs', 'input_artifact_id')
    op.drop_table('analysis_output_artifacts')
    op.drop_index(op.f('ix_private_artifacts_state_state_changed_at'), table_name='private_artifacts')
    op.drop_table('private_artifacts')
    op.drop_constraint(op.f('uq_analysis_runs_project_id_id'), 'analysis_runs', type_='unique')
    op.drop_index(op.f('ix_research_notes_project_id_case_id_created_at'), table_name='research_notes')
    op.drop_index(op.f('ix_research_notes_project_id_author_user_id'), table_name='research_notes')
    op.drop_table('research_notes')
    op.drop_index(op.f('ix_audit_events_project_id_created_at_id'), table_name='audit_events')
    op.drop_index(op.f('ix_audit_events_project_id_actor_user_id'), table_name='audit_events')
    op.drop_table('audit_events')
    for function in (
        "enforce_private_artifact_lifecycle", "enforce_analysis_input_artifact",
        "require_available_output_artifact", "require_analysis_output_artifacts",
        "enforce_research_note_history", "reject_research_history_mutation",
    ):
        op.execute(f"DROP FUNCTION {function}()")
