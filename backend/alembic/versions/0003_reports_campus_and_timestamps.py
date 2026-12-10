"""Add campus_id and updated_at to lost_reports and found_reports.

Revision ID: 0003_reports_campus_and_timestamps
Revises: 0002_auth_and_sessions
Create Date: 2026-12-10
"""

from alembic import op
import sqlalchemy as sa

revision = "0003_reports_campus"
down_revision = "0002_auth_and_sessions"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("lost_reports", sa.Column("campus_id", sa.String(64), nullable=True))
    op.add_column(
        "lost_reports",
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_lost_reports_campus_id", "lost_reports", ["campus_id"])

    op.add_column("found_reports", sa.Column("campus_id", sa.String(64), nullable=True))
    op.add_column(
        "found_reports",
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_found_reports_campus_id", "found_reports", ["campus_id"])


def downgrade() -> None:
    op.drop_index("ix_found_reports_campus_id", table_name="found_reports")
    op.drop_column("found_reports", "updated_at")
    op.drop_column("found_reports", "campus_id")

    op.drop_index("ix_lost_reports_campus_id", table_name="lost_reports")
    op.drop_column("lost_reports", "updated_at")
    op.drop_column("lost_reports", "campus_id")
