"""Preserve initial output availability throughout the publishing transaction.

Revision ID: 0006_publication_integrity
Revises: 0005_artifacts_notes_audit
"""

from alembic import op
import sqlalchemy as sa


revision = "0006_publication_integrity"
down_revision = "0005_artifacts_notes_audit"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        LOCK TABLE analysis_runs, analysis_results, private_artifacts, analysis_output_artifacts
        IN ACCESS EXCLUSIVE MODE
    """)
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (
                SELECT 1
                FROM analysis_runs r
                LEFT JOIN analysis_results result ON result.run_id = r.id
                LEFT JOIN analysis_output_artifacts o ON o.run_id = result.run_id
                LEFT JOIN private_artifacts a ON a.id = o.artifact_id
                WHERE r.state = 'succeeded'
                GROUP BY r.id
                HAVING count(*) FILTER (WHERE a.state = 'available' AND a.verified_at IS NOT NULL) <> 4
            ) THEN
                RAISE EXCEPTION 'Existing publications cannot be verified: expected four available outputs';
            END IF;
        END $$
    """)
    # Legacy results have no recorded transaction identity. Leave those rows unchanged.
    op.add_column("analysis_results", sa.Column("publication_xid", sa.String(20), nullable=True))
    op.create_index(op.f("ix_analysis_output_artifacts_artifact_id"), "analysis_output_artifacts", ["artifact_id"])
    op.execute("""
        CREATE FUNCTION record_analysis_publication_transaction() RETURNS trigger
        LANGUAGE plpgsql SET search_path = pg_catalog AS $$
        BEGIN
            -- pg_current_xact_id returns an epoch-qualified top-level ID, including inside a savepoint.
            NEW.publication_xid := pg_current_xact_id()::text;
            RETURN NEW;
        END;
        $$
    """)
    op.execute("""
        CREATE FUNCTION guard_initial_output_availability() RETURNS trigger
        LANGUAGE plpgsql SET search_path = pg_catalog AS $$
        DECLARE
            publishing_here boolean;
        BEGIN
            EXECUTE format(
                'SELECT EXISTS (
                     SELECT 1 FROM %1$I.analysis_output_artifacts o
                     JOIN %1$I.analysis_results r ON r.run_id = o.run_id
                     WHERE o.artifact_id = $1 AND r.publication_xid = $2
                 )',
                TG_TABLE_SCHEMA
            ) INTO publishing_here USING OLD.id, pg_current_xact_id()::text;
            IF publishing_here THEN
                RAISE EXCEPTION 'A linked output must remain available in its publication transaction'
                    USING ERRCODE = '23514';
            END IF;
            RETURN NEW;
        END;
        $$
    """)
    op.execute("""
        CREATE TRIGGER record_analysis_publication_transaction
        BEFORE INSERT ON analysis_results
        FOR EACH ROW EXECUTE FUNCTION record_analysis_publication_transaction()
    """)
    op.execute("""
        CREATE TRIGGER guard_initial_output_availability
        BEFORE UPDATE ON private_artifacts
        FOR EACH ROW WHEN (OLD.state = 'available' AND NEW.state IS DISTINCT FROM OLD.state)
        EXECUTE FUNCTION guard_initial_output_availability()
    """)


def downgrade() -> None:
    op.execute("DROP TRIGGER guard_initial_output_availability ON private_artifacts")
    op.execute("DROP TRIGGER record_analysis_publication_transaction ON analysis_results")
    op.execute("DROP FUNCTION guard_initial_output_availability()")
    op.execute("DROP FUNCTION record_analysis_publication_transaction()")
    op.drop_index(op.f("ix_analysis_output_artifacts_artifact_id"), table_name="analysis_output_artifacts")
    op.drop_column("analysis_results", "publication_xid")
