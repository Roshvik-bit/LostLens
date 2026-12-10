from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict


ConfidenceTier = Literal["low_confidence", "potential_match", "strong_candidate"]


class MatchSignalBreakdown(BaseModel):
    text_similarity: float | None = None
    category_score: float | None = None
    item_type_score: float | None = None
    color_score: float | None = None
    feature_score: float | None = None
    temporal_score: float | None = None
    location_score: float | None = None
    contributing_signals: list[str] = []


class CandidateSummaryPublic(BaseModel):
    """Publicly visible summary of the opposite-type candidate report. Never exposes private clues."""

    id: UUID
    report_type: Literal["lost", "found"]
    title: str
    category: str
    color: str
    location: str
    event_at: datetime
    status: str


class MatchCandidatePublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    lost_report_id: UUID
    found_report_id: UUID
    overall_rank_score: float
    confidence_tier: str
    status: str
    explanation: str
    signals: MatchSignalBreakdown
    candidate_report: CandidateSummaryPublic | None = None
    created_at: datetime


class PaginatedMatchesResponse(BaseModel):
    items: list[MatchCandidatePublic]
    total: int
    page: int
    page_size: int
