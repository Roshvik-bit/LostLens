from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


RECOVERY_ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    "initiated": {"coordination_pending", "handover_scheduled", "cancelled", "disputed"},
    "coordination_pending": {"handover_scheduled", "cancelled", "disputed"},
    "handover_scheduled": {"handover_in_progress", "coordination_pending", "cancelled", "disputed"},
    "handover_in_progress": {"completed", "disputed", "cancelled"},
    "disputed": {"coordination_pending", "handover_scheduled", "completed", "cancelled"},
    "completed": set(),
    "cancelled": set(),
}


class RecoveryCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    claim_id: UUID


class RecoveryStatusUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal[
        "coordination_pending",
        "handover_scheduled",
        "handover_in_progress",
        "completed",
        "cancelled",
        "disputed",
    ]
    reason: str | None = Field(default=None, max_length=1000)


class ArrangementCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    handover_point: str = Field(min_length=3, max_length=200)
    scheduled_window: str = Field(min_length=3, max_length=120)
    notes: str | None = Field(default=None, max_length=1000)


class ArrangementRespondRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: Literal["accepted", "change_requested", "declined"]
    response_note: str | None = Field(default=None, max_length=1000)


class HandoverConfirmRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    confirmation_note: str | None = Field(default=None, max_length=1000)


class DisputeCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(min_length=5, max_length=1500)


class RecoveryArrangementPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    recovery_case_id: UUID
    proposed_by: UUID
    handover_point: str
    scheduled_window: str
    notes: str | None = None
    status: str
    responded_by: UUID | None = None
    response_note: str | None = None
    created_at: datetime


class HandoverConfirmationPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    recovery_case_id: UUID
    confirmed_by: UUID
    participant_role: str
    confirmation_note: str | None = None
    confirmed_at: datetime


class RecoveryEventPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    recovery_case_id: UUID
    actor_id: UUID | None = None
    event_type: str
    from_status: str | None = None
    to_status: str | None = None
    note: str | None = None
    created_at: datetime


class RecoveryCasePublic(BaseModel):
    """Public/participant recovery case view. Exposes no private ownership clues."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    claim_id: UUID
    lost_report_id: UUID
    found_report_id: UUID
    campus_id: str | None = None
    status: str
    status_reason: str | None = None
    completed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
    arrangements: list[RecoveryArrangementPublic] = []
    confirmations: list[HandoverConfirmationPublic] = []
    events: list[RecoveryEventPublic] = []
