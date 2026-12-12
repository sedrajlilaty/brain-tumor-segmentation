"""Add external identity bindings, authorization transactions, and sessions.

Revision ID: 0007_authentication_foundation
Revises: 0006_publication_integrity
"""

from alembic import op
import sqlalchemy as sa


revision = '0007_authentication_foundation'
down_revision = '0006_publication_integrity'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'auth_transactions',
        sa.Column('state_digest', sa.LargeBinary(), nullable=False),
        sa.Column('browser_digest', sa.LargeBinary(), nullable=False),
        sa.Column('nonce', sa.String(length=43), nullable=False),
        sa.Column('verifier', sa.String(length=43), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint('created_at < expires_at', name=op.f('ck_auth_transactions_lifetime')),
        sa.CheckConstraint('octet_length(state_digest) = 32 AND octet_length(browser_digest) = 32', name=op.f('ck_auth_transactions_digest_lengths')),
        sa.PrimaryKeyConstraint('state_digest', name=op.f('pk_auth_transactions'))
    )
    op.create_index(op.f('ix_auth_transactions_expires_at'), 'auth_transactions', ['expires_at'], unique=False)
    op.create_table(
        'external_identities',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('user_id', sa.Uuid(), nullable=False),
        sa.Column('issuer', sa.String(length=512), nullable=False),
        sa.Column('subject', sa.String(length=255), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('revoked_at', sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("issuer ~ '^https://[!-~]+$' AND subject ~ '^[ -~]+$'", name=op.f('ck_external_identities_ascii_identity')),
        sa.CheckConstraint('revoked_at >= created_at', name=op.f('ck_external_identities_revocation')),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_external_identities_user_id_users'), ondelete='RESTRICT'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_external_identities')),
        sa.UniqueConstraint('issuer', 'subject', name=op.f('uq_external_identities_issuer_subject')),
        sa.UniqueConstraint('id', 'user_id', name=op.f('uq_external_identities_id_user_id'))
    )
    op.create_index(op.f('ix_external_identities_user_id'), 'external_identities', ['user_id'], unique=False)
    op.create_table(
        'auth_sessions',
        sa.Column('digest', sa.LargeBinary(), nullable=False),
        sa.Column('user_id', sa.Uuid(), nullable=False),
        sa.Column('identity_id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('last_activity_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('revoked_at', sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint('created_at <= last_activity_at AND last_activity_at < expires_at', name=op.f('ck_auth_sessions_lifetime')),
        sa.CheckConstraint('octet_length(digest) = 32', name=op.f('ck_auth_sessions_digest_length')),
        sa.CheckConstraint('revoked_at >= created_at', name=op.f('ck_auth_sessions_revocation')),
        sa.ForeignKeyConstraint(
            ['identity_id', 'user_id'], ['external_identities.id', 'external_identities.user_id'],
            name=op.f('fk_auth_sessions_identity_id_user_id_external_identities'), ondelete='RESTRICT',
        ),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_auth_sessions_user_id_users'), ondelete='RESTRICT'),
        sa.PrimaryKeyConstraint('digest', name=op.f('pk_auth_sessions'))
    )
    op.create_index(op.f('ix_auth_sessions_expires_at'), 'auth_sessions', ['expires_at'], unique=False)
    op.create_index(op.f('ix_auth_sessions_identity_id'), 'auth_sessions', ['identity_id'], unique=False)
    op.create_index(op.f('ix_auth_sessions_user_id'), 'auth_sessions', ['user_id'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_auth_sessions_user_id'), table_name='auth_sessions')
    op.drop_index(op.f('ix_auth_sessions_identity_id'), table_name='auth_sessions')
    op.drop_index(op.f('ix_auth_sessions_expires_at'), table_name='auth_sessions')
    op.drop_table('auth_sessions')
    op.drop_index(op.f('ix_external_identities_user_id'), table_name='external_identities')
    op.drop_table('external_identities')
    op.drop_index(op.f('ix_auth_transactions_expires_at'), table_name='auth_transactions')
    op.drop_table('auth_transactions')
