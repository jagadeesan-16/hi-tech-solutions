"""Schemas for the built-in ADMIN-only internal assistant."""

from pydantic import BaseModel, ConfigDict, Field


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
