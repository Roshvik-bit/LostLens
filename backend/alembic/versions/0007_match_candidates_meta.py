"""Add item_type_score, confidence_tier, contributing_signals, updated_at, and enum values to match_candidates.

Revision ID: 0007_match_meta
Revises: 0006_sync_enums
Create Date: 2026-12-10
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0007_match_meta"
down_revision = "0006_sync_enums"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TYPE match_status ADD VALUE IF NOT EXISTS 'potential_match'")
    op.execute("ALTER TYPE match_status ADD VALUE IF NOT EXISTS 'strong_candidate'")
    op.execute("ALTER TYPE match_status ADD VALUE IF NOT EXISTS 'under_review'")
    op.execute("ALTER TYPE match_status ADD VALUE IF NOT EXISTS 'resolved'")

    op.add_column(
        "match_candidates",
        sa.Column("item_type_score", sa.Float(), nullable=False, server_default="0.0"),
    )
    op.add_column(
        "match_candidates",
        sa.Column("confidence_tier", sa.String(32), nullable=False, server_default="potential_match"),
    )
    op.add_column(
        "match_candidates",
        sa.Column("contributing_signals", postgresql.JSONB(), nullable=True),
    )
    op.add_column(
        "match_candidates",
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )


def downgrade() -> None:
    op.drop_column("match_candidates", "updated_at")
    op.drop_column("match_candidates", "contributing_signals")
    op.drop_column("match_candidates", "confidence_tier")
    op.drop_column("match_candidates", "item_type_score")
