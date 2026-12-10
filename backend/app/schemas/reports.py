from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.core.categories import ItemCategory


class ItemImagePublic(BaseModel):
    """Public image metadata. Never exposes internal filesystem paths."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    mime_type: str
    is_primary: bool
    created_at: datetime


class LostReportCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=2, max_length=200)
    description: str = Field(min_length=5, max_length=2000)
    category: ItemCategory
    color: str = Field(min_length=2, max_length=80)
    brand: str | None = Field(default=None, max_length=100)
    last_seen_location: str = Field(min_length=2, max_length=200)
    last_seen_at: datetime
    campus_id: str | None = Field(default=None, max_length=64)
    private_identifying_details: str = Field(default="", max_length=2000)


class LostReportUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, min_length=2, max_length=200)
    description: str | None = Field(default=None, min_length=5, max_length=2000)
    category: ItemCategory | None = None
    color: str | None = Field(default=None, min_length=2, max_length=80)
    brand: str | None = Field(default=None, max_length=100)
    last_seen_location: str | None = Field(default=None, min_length=2, max_length=200)
    status: Literal["open", "resolved", "closed"] | None = None


class LostReportPublic(BaseModel):
    """Public schema for lost reports. Never exposes private_identifying_details."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    category: str
    color: str
    brand: str | None
    description: str
    last_seen_location: str
    last_seen_at: datetime
    campus_id: str | None = None
    status: str
    created_at: datetime
    is_owner: bool = False
    images: list[ItemImagePublic] = []


class LostReportInternal(LostReportPublic):
    """Internal/owner-only schema including private identifying clues."""

    user_id: UUID
    private_identifying_details: str


class FoundReportCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=2, max_length=200)
    description: str = Field(min_length=5, max_length=2000)
    category: ItemCategory
    color: str = Field(min_length=2, max_length=80)
    brand: str | None = Field(default=None, max_length=100)
    found_location: str = Field(min_length=2, max_length=200)
    found_at: datetime
    campus_id: str | None = Field(default=None, max_length=64)
    private_holding_details: str = Field(default="", max_length=2000)


class FoundReportUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, min_length=2, max_length=200)
    description: str | None = Field(default=None, min_length=5, max_length=2000)
    category: ItemCategory | None = None
    color: str | None = Field(default=None, min_length=2, max_length=80)
    brand: str | None = Field(default=None, max_length=100)
    found_location: str | None = Field(default=None, min_length=2, max_length=200)
    status: Literal["available", "handed_over", "closed"] | None = None


class FoundReportPublic(BaseModel):
    """Public schema for found reports. Never exposes private_holding_details."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    category: str
    color: str
    brand: str | None
    description: str
    found_location: str
    found_at: datetime
    campus_id: str | None = None
    status: str
    created_at: datetime
    is_owner: bool = False
    images: list[ItemImagePublic] = []


class FoundReportInternal(FoundReportPublic):
    """Internal/owner-only schema including private holding details."""

    finder_id: UUID
    private_holding_details: str


class PaginatedLostReports(BaseModel):
    items: list[LostReportPublic]
    total: int
    page: int
    page_size: int


class PaginatedFoundReports(BaseModel):
    items: list[FoundReportPublic]
    total: int
    page: int
    page_size: int
