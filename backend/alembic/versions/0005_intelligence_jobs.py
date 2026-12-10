"""Add durable intelligence_jobs table.

Revision ID: 0005_intelligence_jobs
Revises: 0004_item_characteristics_status
Create Date: 2026-12-10
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0005_intel_jobs"
down_revision = "0004_item_char_status"
branch_labels = None
depends_on = None


def upgrade() -> None:
    job_status_create = postgresql.ENUM("queued", "processing", "completed", "failed", name="intel_job_status")
    job_status_create.create(op.get_bind(), checkfirst=True)
    job_status_col = postgresql.ENUM(
        "queued", "processing", "completed", "failed", name="intel_job_status", create_type=False
    )

    op.create_table(
        "intelligence_jobs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("idempotency_key", sa.String(128), nullable=False, unique=True),
        sa.Column("job_type", sa.String(64), nullable=False, server_default="report_analysis"),
        sa.Column("report_type", postgresql.ENUM("lost", "found", name="report_type_enum", create_type=False), nullable=False),
        sa.Column("report_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("status", job_status_col, nullable=False, server_default="queued"),
        sa.Column("attempt_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("max_attempts", sa.Integer(), nullable=False, server_default="3"),
        sa.Column("next_retry_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("locked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("worker_id", sa.String(64), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_intelligence_jobs_idempotency_key", "intelligence_jobs", ["idempotency_key"])
    op.create_index("ix_intelligence_jobs_report_id", "intelligence_jobs", ["report_id"])
    op.create_index("ix_intelligence_jobs_status", "intelligence_jobs", ["status"])


def downgrade() -> None:
    op.drop_index("ix_intelligence_jobs_status", table_name="intelligence_jobs")
    op.drop_index("ix_intelligence_jobs_report_id", table_name="intelligence_jobs")
    op.drop_index("ix_intelligence_jobs_idempotency_key", table_name="intelligence_jobs")
    op.drop_table("intelligence_jobs")
    sa.Enum(name="intel_job_status").drop(op.get_bind(), checkfirst=True)
