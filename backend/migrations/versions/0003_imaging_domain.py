"""imaging domain

Revision ID: 0003_imaging_domain
Revises: 0002_research_domain
Create Date: 2026-12-10 00:19:44.161695
"""

from alembic import op
import sqlalchemy as sa


revision = '0003_imaging_domain'
down_revision = '0002_research_domain'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_unique_constraint(op.f('uq_research_participants_project_id_id'), 'research_participants', ['project_id', 'id'])
    op.create_table(
        'cases',
        sa.Column('project_id', sa.Uuid(), nullable=False),
        sa.Column('participant_id', sa.Uuid(), nullable=False),
        sa.Column('created_by_user_id', sa.Uuid(), nullable=False),
        sa.Column('code', sa.Text(), nullable=False),
        sa.Column('state', sa.Text(), server_default='open', nullable=False),
        sa.Column('archived_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint("(state = 'archived') = (archived_at IS NOT NULL)", name=op.f('ck_cases_archive')),
        sa.CheckConstraint("code <> '' AND code = btrim(code)", name=op.f('ck_cases_code')),
        sa.CheckConstraint("state IN ('open', 'archived')", name=op.f('ck_cases_state')),
        sa.ForeignKeyConstraint(['created_by_user_id'], ['users.id'], name=op.f('fk_cases_created_by_user_id_users'), ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['project_id', 'participant_id'], ['research_participants.project_id', 'research_participants.id'], name=op.f('fk_cases_project_id_participant_id_research_participants'), ondelete='RESTRICT'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_cases')),
        sa.UniqueConstraint('project_id', 'code', name=op.f('uq_cases_project_id_code')),
        sa.UniqueConstraint('project_id', 'id', name=op.f('uq_cases_project_id_id')),
    )
    op.create_index(op.f('ix_cases_created_by_user_id'), 'cases', ['created_by_user_id'], unique=False)
    op.create_index(op.f('ix_cases_project_id_participant_id'), 'cases', ['project_id', 'participant_id'], unique=False)
    op.create_table(
        'mri_studies',
        sa.Column('project_id', sa.Uuid(), nullable=False),
        sa.Column('case_id', sa.Uuid(), nullable=False),
        sa.Column('ordinal', sa.Integer(), nullable=False),
        sa.Column('modality', sa.Text(), server_default='MRI', nullable=False),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint("modality = 'MRI'", name=op.f('ck_mri_studies_modality')),
        sa.CheckConstraint('ordinal >= 0', name=op.f('ck_mri_studies_ordinal')),
        sa.ForeignKeyConstraint(['project_id', 'case_id'], ['cases.project_id', 'cases.id'], name=op.f('fk_mri_studies_project_id_case_id_cases'), ondelete='RESTRICT'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_mri_studies')),
        sa.UniqueConstraint('project_id', 'case_id', 'ordinal', name=op.f('uq_mri_studies_project_id_case_id_ordinal')),
        sa.UniqueConstraint('project_id', 'id', name=op.f('uq_mri_studies_project_id_id')),
    )
    op.create_table(
        'mri_series',
        sa.Column('project_id', sa.Uuid(), nullable=False),
        sa.Column('study_id', sa.Uuid(), nullable=False),
        sa.Column('ordinal', sa.Integer(), nullable=False),
        sa.Column('input_profile', sa.Text(), nullable=False),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint("input_profile <> '' AND input_profile = btrim(input_profile)", name=op.f('ck_mri_series_input_profile')),
        sa.CheckConstraint('ordinal >= 0', name=op.f('ck_mri_series_ordinal')),
        sa.ForeignKeyConstraint(['project_id', 'study_id'], ['mri_studies.project_id', 'mri_studies.id'], name=op.f('fk_mri_series_project_id_study_id_mri_studies'), ondelete='RESTRICT'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_mri_series')),
        sa.UniqueConstraint('project_id', 'id', name=op.f('uq_mri_series_project_id_id')),
        sa.UniqueConstraint('project_id', 'study_id', 'ordinal', name=op.f('uq_mri_series_project_id_study_id_ordinal')),
    )
    op.create_table(
        'mri_slices',
        sa.Column('project_id', sa.Uuid(), nullable=False),
        sa.Column('series_id', sa.Uuid(), nullable=False),
        sa.Column('ordinal', sa.Integer(), nullable=False),
        sa.Column('width', sa.Integer(), nullable=True),
        sa.Column('height', sa.Integer(), nullable=True),
        sa.Column('channel_count', sa.Integer(), nullable=True),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint('channel_count > 0', name=op.f('ck_mri_slices_channel_count')),
        sa.CheckConstraint('height > 0', name=op.f('ck_mri_slices_height')),
        sa.CheckConstraint('ordinal >= 0', name=op.f('ck_mri_slices_ordinal')),
        sa.CheckConstraint('width > 0', name=op.f('ck_mri_slices_width')),
        sa.ForeignKeyConstraint(['project_id', 'series_id'], ['mri_series.project_id', 'mri_series.id'], name=op.f('fk_mri_slices_project_id_series_id_mri_series'), ondelete='RESTRICT'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_mri_slices')),
        sa.UniqueConstraint('project_id', 'series_id', 'ordinal', name=op.f('uq_mri_slices_project_id_series_id_ordinal')),
    )


def downgrade() -> None:
    op.drop_table('mri_slices')
    op.drop_table('mri_series')
    op.drop_table('mri_studies')
    op.drop_table('cases')
    op.drop_constraint(op.f('uq_research_participants_project_id_id'), 'research_participants', type_='unique')
