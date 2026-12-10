"""Create the core research domain tables."""

from alembic import op
import sqlalchemy as sa

revision = "0002_research_domain"
down_revision = "0001_foundation"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'research_projects',
        sa.Column('code', sa.Text(), nullable=False),
        sa.Column('label', sa.Text(), nullable=False),
        sa.Column('state', sa.Text(), server_default='active', nullable=False),
        sa.Column('archived_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint("(state = 'archived') = (archived_at IS NOT NULL)", name=op.f('ck_research_projects_archive')),
        sa.CheckConstraint("btrim(label) <> ''", name=op.f('ck_research_projects_label')),
        sa.CheckConstraint("code <> '' AND code = btrim(code)", name=op.f('ck_research_projects_code')),
        sa.CheckConstraint("state IN ('active', 'archived')", name=op.f('ck_research_projects_state')),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_research_projects')),
        sa.UniqueConstraint('code', name=op.f('uq_research_projects_code')),
    )
    op.create_table(
        'users',
        sa.Column('state', sa.Text(), server_default='active', nullable=False),
        sa.Column('deactivated_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint("(state = 'disabled') = (deactivated_at IS NOT NULL)", name=op.f('ck_users_deactivation')),
        sa.CheckConstraint("state IN ('active', 'disabled')", name=op.f('ck_users_state')),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_users')),
    )
    op.create_table(
        'project_memberships',
        sa.Column('project_id', sa.Uuid(), nullable=False),
        sa.Column('user_id', sa.Uuid(), nullable=False),
        sa.Column('role', sa.Text(), nullable=False),
        sa.Column('revoked_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint("role IN ('owner', 'researcher', 'viewer')", name=op.f('ck_project_memberships_role')),
        sa.ForeignKeyConstraint(['project_id'], ['research_projects.id'], name=op.f('fk_project_memberships_project_id_research_projects'), ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_project_memberships_user_id_users'), ondelete='RESTRICT'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_project_memberships')),
        sa.UniqueConstraint('project_id', 'user_id', name=op.f('uq_project_memberships_project_id_user_id')),
    )
    op.create_index(op.f('ix_project_memberships_user_id_project_id'), 'project_memberships', ['user_id', 'project_id'], unique=False)
    op.create_table(
        'research_participants',
        sa.Column('project_id', sa.Uuid(), nullable=False),
        sa.Column('pseudonym', sa.Text(), nullable=False),
        sa.Column('provenance', sa.Text(), server_default='synthetic', nullable=False),
        sa.Column('state', sa.Text(), server_default='active', nullable=False),
        sa.Column('archived_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('deletion_pending_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint("(state = 'active') = (archived_at IS NULL)", name=op.f('ck_research_participants_archive')),
        sa.CheckConstraint("(state = 'deletion_pending') = (deletion_pending_at IS NOT NULL) AND (deletion_pending_at IS NULL OR deletion_pending_at >= archived_at)", name=op.f('ck_research_participants_deletion_pending')),
        sa.CheckConstraint("provenance = 'synthetic'", name=op.f('ck_research_participants_provenance')),
        sa.CheckConstraint("pseudonym <> '' AND pseudonym = btrim(pseudonym)", name=op.f('ck_research_participants_pseudonym')),
        sa.CheckConstraint("state IN ('active', 'archived', 'deletion_pending')", name=op.f('ck_research_participants_state')),
        sa.ForeignKeyConstraint(['project_id'], ['research_projects.id'], name=op.f('fk_research_participants_project_id_research_projects'), ondelete='RESTRICT'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_research_participants')),
        sa.UniqueConstraint('project_id', 'pseudonym', name=op.f('uq_research_participants_project_id_pseudonym')),
    )


def downgrade() -> None:
    op.drop_table('research_participants')
    op.drop_index(op.f('ix_project_memberships_user_id_project_id'), table_name='project_memberships')
    op.drop_table('project_memberships')
    op.drop_table('users')
    op.drop_table('research_projects')
