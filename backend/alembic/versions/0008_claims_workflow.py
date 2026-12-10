"""Extend claims table for Stage 6 ownership verification and admin review workflow.

Revision ID: 0008_claims_workflow
Revises: 0007_match_meta
Create Date: 2026-12-10
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0008_claims_workflow"
down_revision = "0007_match_meta"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.get_context().autocommit_block():
        op.execute("ALTER TYPE claim_status ADD VALUE IF NOT EXISTS 'submitted'")
        op.execute("ALTER TYPE claim_status ADD VALUE IF NOT EXISTS 'under_review'")
        op.execute("ALTER TYPE claim_status ADD VALUE IF NOT EXISTS 'additional_information_required'")
        op.execute("ALTER TYPE claim_status ADD VALUE IF NOT EXISTS 'withdrawn'")

    op.add_column("claims", sa.Column("lost_report_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("lost_reports.id", ondelete="CASCADE"), nullable=True))
    op.add_column("claims", sa.Column("found_report_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("found_reports.id", ondelete="CASCADE"), nullable=True))
    op.add_column("claims", sa.Column("campus_id", sa.String(64), nullable=True))
    op.add_column("claims", sa.Column("evidence_summary", postgresql.JSONB(), nullable=True))
    op.add_column("claims", sa.Column("verification_result", postgresql.JSONB(), nullable=True))
    op.add_column("claims", sa.Column("additional_info_request", sa.Text(), nullable=True))
    op.add_column("claims", sa.Column("additional_info_response", sa.Text(), nullable=True))

    op.create_index("ix_claims_match_id", "claims", ["match_id"])
    op.create_index("ix_claims_lost_report_id", "claims", ["lost_report_id"])
    op.create_index("ix_claims_found_report_id", "claims", ["found_report_id"])
    op.create_index("ix_claims_claimant_id", "claims", ["claimant_id"])
    op.create_index("ix_claims_campus_id", "claims", ["campus_id"])
    op.create_index(
        "uq_active_claim_per_match_claimant",
        "claims",
        ["match_id", "claimant_id"],
        unique=True,
        postgresql_where=sa.text("status NOT IN ('rejected', 'withdrawn')"),
    )


def downgrade() -> None:
    op.drop_index("uq_active_claim_per_match_claimant", table_name="claims")
    op.drop_index("ix_claims_campus_id", table_name="claims")
    op.drop_index("ix_claims_claimant_id", table_name="claims")
    op.drop_index("ix_claims_found_report_id", table_name="claims")
    op.drop_index("ix_claims_lost_report_id", table_name="claims")
    op.drop_index("ix_claims_match_id", table_name="claims")
    op.drop_column("claims", "additional_info_response")
    op.drop_column("claims", "additional_info_request")
    op.drop_column("claims", "verification_result")
    op.drop_column("claims", "evidence_summary")
    op.drop_column("claims", "campus_id")
    op.drop_column("claims", "found_report_id")
    op.drop_column("claims", "lost_report_id")
