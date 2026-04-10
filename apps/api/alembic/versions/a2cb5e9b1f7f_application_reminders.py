"""add application reminders

Revision ID: a2cb5e9b1f7f
Revises: 4a90ff8140a2
Create Date: 2026-03-28 12:15:00.000000
"""

from alembic import op
import sqlalchemy as sa


revision = "a2cb5e9b1f7f"
down_revision = "4a90ff8140a2"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("applications", sa.Column("reminder_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("applications", "reminder_at")
