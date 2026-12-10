from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class VisionAnalysisResult(BaseModel):
    model_config = ConfigDict(extra="ignore")

    category: str
    item_type: str
    main_colors: list[str] = Field(default_factory=list)
    visible_materials: list[str] = Field(default_factory=list)
    distinctive_features: list[str] = Field(default_factory=list)
    shape_appearance: str = ""
    visible_text_or_logos: list[str] = Field(default_factory=list)
    uncertainty_notes: list[str] = Field(default_factory=list)
    model_name: str = "gemini-3.5-flash-lite"


class DescriptionAnalysisResult(BaseModel):
    model_config = ConfigDict(extra="ignore")

    category: str
    item_type: str
    main_colors: list[str] = Field(default_factory=list)
    materials: list[str] = Field(default_factory=list)
    distinctive_characteristics: list[str] = Field(default_factory=list)
    synonyms: list[str] = Field(default_factory=list)
    key_phrases: list[str] = Field(default_factory=list)
    uncertain_attributes: list[str] = Field(default_factory=list)
    model_name: str = "gemini-3.5-flash-lite"


class EmbeddingResult(BaseModel):
    vector: list[float]
    model_name: str = "gemini-embedding-001"
    modality: str = "text"
    dimensions: int = 768


class IntelligencePublicResponse(BaseModel):
    """Public/authorized AI analysis view. Never exposes raw embedding vectors or prompts."""

    model_config = ConfigDict(from_attributes=True)

    report_type: str
    report_id: UUID
    analysis_status: str
    vision_attributes: VisionAnalysisResult | None = None
    description_attributes: DescriptionAnalysisResult | None = None
    model_metadata: dict | None = None
    last_analyzed_at: datetime | None = None
    error_message: str | None = None
