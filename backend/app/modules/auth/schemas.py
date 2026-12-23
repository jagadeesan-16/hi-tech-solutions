"""Request and response schemas for auth, admin user management, and audit logs."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.modules.auth.models import AppRole


class AuthMeResponse(BaseModel):
    id: UUID
    email: str
    full_name: str | None
    roles: list[AppRole]
    is_active: bool
    aal: str | None


class AdminUserSummary(BaseModel):
    id: UUID
    email: str
    full_name: str | None
    roles: list[AppRole]
    is_active: bool
    created_at: datetime


class PaginatedAdminUsersResponse(BaseModel):
    items: list[AdminUserSummary]
    total: int
    limit: int
    offset: int


class RoleUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: AppRole
    reason: str = Field(min_length=3, max_length=300)


class AuditLogItem(BaseModel):
    id: UUID
    actor_id: UUID | None
    action: str
    entity_type: str
    entity_id: str | None
    summary: str
    metadata_json: dict[str, Any] | None
    request_id: str | None
    created_at: datetime


class PaginatedAuditLogsResponse(BaseModel):
    items: list[AuditLogItem]
    total: int
    limit: int
    offset: int
