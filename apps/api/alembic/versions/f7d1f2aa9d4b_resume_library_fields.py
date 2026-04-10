"""add resume library fields

Revision ID: f7d1f2aa9d4b
Revises: a2cb5e9b1f7f
Create Date: 2026-03-28 18:05:00.000000
"""

from alembic import op
import sqlalchemy as sa


revision = "f7d1f2aa9d4b"
down_revision = "a2cb5e9b1f7f"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("candidate_documents", sa.Column("label", sa.String(length=255), nullable=True))
    op.add_column("candidate_documents", sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("upload_sessions", sa.Column("label", sa.String(length=255), nullable=True))
    op.execute("UPDATE candidate_documents SET label = filename WHERE label IS NULL")
    op.execute(
        """
        UPDATE candidate_documents
        SET is_active = true
        WHERE id IN (
            SELECT id FROM (
                SELECT id,
                       ROW_NUMBER() OVER (PARTITION BY profile_id ORDER BY created_at DESC) AS rn
                FROM candidate_documents
            ) ranked
            WHERE ranked.rn = 1
        )
        """
    )
    op.alter_column("candidate_documents", "is_active", server_default=None)


def downgrade() -> None:
    op.drop_column("upload_sessions", "label")
    op.drop_column("candidate_documents", "is_active")
    op.drop_column("candidate_documents", "label")
