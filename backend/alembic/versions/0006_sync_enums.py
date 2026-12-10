"""Sync PostgreSQL enum values with Stage 2 and Stage 3 models.

Revision ID: 0006_sync_enums
Revises: 0005_intel_jobs
Create Date: 2026-12-10
"""

from alembic import op

revision = "0006_sync_enums"
down_revision = "0005_intel_jobs"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TYPE user_role ADD VALUE IF NOT EXISTS 'campus_admin'")
    op.execute("ALTER TYPE user_role ADD VALUE IF NOT EXISTS 'platform_admin'")
    op.execute("ALTER TYPE lost_status ADD VALUE IF NOT EXISTS 'resolved'")
    op.execute("ALTER TYPE found_status ADD VALUE IF NOT EXISTS 'available'")
    op.execute("ALTER TYPE found_status ADD VALUE IF NOT EXISTS 'handed_over'")
    op.execute("ALTER TYPE found_status ADD VALUE IF NOT EXISTS 'closed'")


def downgrade() -> None:
    pass
