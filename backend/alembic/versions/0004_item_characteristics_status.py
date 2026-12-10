"""Add analysis status and structured intelligence fields to item_characteristics.

Revision ID: 0004_item_characteristics_status
Revises: 0003_reports_campus_and_timestamps
Create Date: 2026-12-10
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0004_item_char_status"
down_revision = "0003_reports_campus"
branch_labels = None
depends_on = None


def upgrade() -> None:
    analysis_status = sa.Enum("pending", "processing", "completed", "failed", name="analysis_status_enum")
    analysis_status.create(op.get_bind(), checkfirst=True)

    op.add_column("item_characteristics", sa.Column("vision_attributes", postgresql.JSONB(), nullable=True))
    op.add_column("item_characteristics", sa.Column("description_attributes", postgresql.JSONB(), nullable=True))
    op.add_column("item_characteristics", sa.Column("model_metadata", postgresql.JSONB(), nullable=True))
    op.add_column(
        "item_characteristics",
        sa.Column("analysis_status", analysis_status, nullable=False, server_default="pending"),
    )
    op.add_column("item_characteristics", sa.Column("error_message", sa.Text(), nullable=True))
    op.add_column("item_characteristics", sa.Column("last_analyzed_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        "item_characteristics",
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )


def downgrade() -> None:
    op.drop_column("item_characteristics", "updated_at")
    op.drop_column("item_characteristics", "last_analyzed_at")
    op.drop_column("item_characteristics", "error_message")
    op.drop_column("item_characteristics", "analysis_status")
    op.drop_column("item_characteristics", "model_metadata")
    op.drop_column("item_characteristics", "description_attributes")
    op.drop_column("item_characteristics", "vision_attributes")
    sa.Enum(name="analysis_status_enum").drop(op.get_bind(), checkfirst=True)
