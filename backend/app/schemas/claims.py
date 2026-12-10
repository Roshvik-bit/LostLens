from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


CLAIM_ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    "submitted": {"under_review", "additional_information_required", "approved", "rejected", "withdrawn"},
    "under_review": {"additional_information_required", "approved", "rejected", "withdrawn"},
    "additional_information_required": {"under_review", "withdrawn", "rejected"},
    "approved": set(),
    "rejected": set(),
    "withdrawn": set(),
}


class ClaimEvidenceInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    identifying_characteristics: str = Field(min_length=5, max_length=2000)
    distinguishing_marks: str | None = Field(default=None, max_length=1000)
    purchase_or_origin_info: str | None = Field(default=None, max_length=1000)
    additional_notes: str | None = Field(default=None, max_length=1000)


class ClaimCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    match_id: UUID
    evidence: ClaimEvidenceInput


class AdditionalInfoSubmitRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    response_text: str = Field(min_length=5, max_length=2000)


class AdminClaimReviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: Literal["under_review", "additional_information_required", "approved", "rejected"]
    review_notes: str = Field(min_length=3, max_length=1500)
    additional_info_request: str | None = Field(default=None, max_length=1000)


class ClaimPublic(BaseModel):
    """Claimant-facing claim view. Never exposes private clues or internal verification comparison."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    match_id: UUID
    lost_report_id: UUID | None
    found_report_id: UUID | None
    campus_id: str | None
    status: str
    evidence_summary: dict | None = None
    additional_info_request: str | None = None
    additional_info_response: str | None = None
    review_notes: str | None = None
    created_at: datetime
    updated_at: datetime


class ClaimAdminView(ClaimPublic):
    """Authorized administrator review view including structured verification evaluation."""

    claimant_id: UUID
    verification_result: dict | None = None
    reviewed_by: UUID | None = None


class NotificationPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    type: str
    title: str
    body: str
    related_entity_type: str | None = None
    related_entity_id: UUID | None = None
    is_read: bool
    created_at: datetime
