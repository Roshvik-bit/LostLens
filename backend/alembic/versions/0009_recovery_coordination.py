"""Add recovery_cases, recovery_arrangements, handover_confirmations, and recovery_events.

Revision ID: 0009_recovery_coord
Revises: 0008_claims_workflow
Create Date: 2026-12-10
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0009_recovery_coord"
down_revision = "0008_claims_workflow"
branch_labels = None
depends_on = None


def upgrade() -> None:
    case_status_create = postgresql.ENUM(
        "initiated",
        "coordination_pending",
        "handover_scheduled",
        "handover_in_progress",
        "completed",
        "cancelled",
        "disputed",
        name="recovery_case_status",
    )
    case_status_create.create(op.get_bind(), checkfirst=True)
    case_status_col = postgresql.ENUM(
        "initiated",
        "coordination_pending",
        "handover_scheduled",
        "handover_in_progress",
        "completed",
        "cancelled",
        "disputed",
        name="recovery_case_status",
        create_type=False,
    )

    arr_status_create = postgresql.ENUM(
        "proposed", "accepted", "change_requested", "declined", name="arrangement_status"
    )
    arr_status_create.create(op.get_bind(), checkfirst=True)
    arr_status_col = postgresql.ENUM(
        "proposed", "accepted", "change_requested", "declined", name="arrangement_status", create_type=False
    )

    op.create_table(
        "recovery_cases",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("claim_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("claims.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("lost_report_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("lost_reports.id", ondelete="CASCADE"), nullable=False),
        sa.Column("found_report_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("found_reports.id", ondelete="CASCADE"), nullable=False),
        sa.Column("claimant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("finder_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("coordinator_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("campus_id", sa.String(64), nullable=True),
        sa.Column("status", case_status_col, nullable=False, server_default="initiated"),
        sa.Column("status_reason", sa.Text(), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_recovery_cases_claim_id", "recovery_cases", ["claim_id"])
    op.create_index("ix_recovery_cases_campus_id", "recovery_cases", ["campus_id"])
    op.create_index("ix_recovery_cases_status", "recovery_cases", ["status"])

    op.create_table(
        "recovery_arrangements",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("recovery_case_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("recovery_cases.id", ondelete="CASCADE"), nullable=False),
        sa.Column("proposed_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("handover_point", sa.String(255), nullable=False),
        sa.Column("scheduled_window", sa.String(120), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("status", arr_status_col, nullable=False, server_default="proposed"),
        sa.Column("responded_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("response_note", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_recovery_arrangements_case_id", "recovery_arrangements", ["recovery_case_id"])

    op.create_table(
        "handover_confirmations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("recovery_case_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("recovery_cases.id", ondelete="CASCADE"), nullable=False),
        sa.Column("confirmed_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("participant_role", sa.String(32), nullable=False),
        sa.Column("confirmation_note", sa.Text(), nullable=True),
        sa.Column("confirmed_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("recovery_case_id", "confirmed_by", name="uq_handover_conf_case_user"),
    )
    op.create_index("ix_handover_confirmations_case_id", "handover_confirmations", ["recovery_case_id"])

    op.create_table(
        "recovery_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("recovery_case_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("recovery_cases.id", ondelete="CASCADE"), nullable=False),
        sa.Column("actor_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("event_type", sa.String(64), nullable=False),
        sa.Column("from_status", sa.String(32), nullable=True),
        sa.Column("to_status", sa.String(32), nullable=True),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_recovery_events_case_id", "recovery_events", ["recovery_case_id"])


def downgrade() -> None:
    op.drop_index("ix_recovery_events_case_id", table_name="recovery_events")
    op.drop_table("recovery_events")
    op.drop_index("ix_handover_confirmations_case_id", table_name="handover_confirmations")
    op.drop_table("handover_confirmations")
    op.drop_index("ix_recovery_arrangements_case_id", table_name="recovery_arrangements")
    op.drop_table("recovery_arrangements")
    op.drop_index("ix_recovery_cases_status", table_name="recovery_cases")
    op.drop_index("ix_recovery_cases_campus_id", table_name="recovery_cases")
    op.drop_index("ix_recovery_cases_claim_id", table_name="recovery_cases")
    op.drop_table("recovery_cases")
    sa.Enum(name="arrangement_status").drop(op.get_bind(), checkfirst=True)
    sa.Enum(name="recovery_case_status").drop(op.get_bind(), checkfirst=True)
