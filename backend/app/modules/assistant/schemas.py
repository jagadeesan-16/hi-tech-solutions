"""Schemas for the built-in ADMIN-only internal assistant and knowledge base."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

KnowledgeCategory = Literal["SOP", "PRODUCT_GUIDE", "WARRANTY", "POLICY", "SUPPLIER", "FAQ", "OTHER"]


class AssistantQueryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message: str = Field(min_length=1, max_length=500)


class AssistantMetric(BaseModel):
    label: str
    value: str


class AssistantRow(BaseModel):
    title: str
    subtitle: str
    badge: str | None = None


class AssistantResponse(BaseModel):
    intent: str
    title: str
    answer: str
    metrics: list[AssistantMetric] = Field(default_factory=list)
    rows: list[AssistantRow] = Field(default_factory=list)
    suggestions: list[str] = Field(default_factory=list)


class KnowledgeCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=3, max_length=180)
    category: KnowledgeCategory = "SOP"
    content: str = Field(min_length=10, max_length=10_000)
    tags: str | None = Field(default=None, max_length=240)
    is_published: bool = True


class KnowledgeUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, min_length=3, max_length=180)
    category: KnowledgeCategory | None = None
    content: str | None = Field(default=None, min_length=10, max_length=10_000)
    tags: str | None = Field(default=None, max_length=240)
    is_published: bool | None = None


class KnowledgeDocumentResponse(BaseModel):
    id: UUID
    title: str
    category: str
    content: str
    tags: str | None
    is_published: bool
    created_at: datetime
    updated_at: datetime
