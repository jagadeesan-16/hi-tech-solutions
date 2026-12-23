"""Auth identity and ADMIN-only user/role/audit endpoints."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import request_id_ctx
from app.modules.auth.deps import get_authorized_user, get_db_session, require_admin
from app.modules.auth.models import AppRole, Profile
from app.modules.auth.schemas import (
    AdminUserSummary,
    AuditLogItem,
    AuthMeResponse,
    PaginatedAdminUsersResponse,
    PaginatedAuditLogsResponse,
    RoleUpdateRequest,
)
from app.modules.auth.service import (
    AuthorizedUser,
    assign_role,
    list_admin_users,
    list_audit_logs,
    revoke_role,
)

auth_router = APIRouter(prefix="/auth", tags=["auth"])
admin_router = APIRouter(prefix="/admin", tags=["admin"])


def _to_user_summary(profile: Profile) -> AdminUserSummary:
    roles: list[AppRole] = []
    for item in profile.roles:
        try:
            roles.append(AppRole(item.role))
        except ValueError:
            continue
    return AdminUserSummary(
        id=profile.id,
        email=profile.email,
        full_name=profile.full_name,
        roles=sorted(roles, key=lambda r: r.value),
        is_active=profile.is_active,
        created_at=profile.created_at,
    )


@auth_router.get("/me", response_model=AuthMeResponse, summary="Current authorized admin/staff identity")
async def auth_me(
    user: Annotated[AuthorizedUser, Depends(get_authorized_user)],
) -> AuthMeResponse:
    return AuthMeResponse(
        id=user.user_id,
        email=user.email,
        full_name=user.full_name,
        roles=sorted(user.roles, key=lambda r: r.value),
        is_active=user.is_active,
        aal=user.aal,
    )


@admin_router.get("/users", response_model=PaginatedAdminUsersResponse, summary="List admin/staff users")
async def get_admin_users(
    _admin: Annotated[AuthorizedUser, Depends(require_admin)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> PaginatedAdminUsersResponse:
    profiles, total = await list_admin_users(session, limit=limit, offset=offset)
    return PaginatedAdminUsersResponse(
        items=[_to_user_summary(p) for p in profiles],
        total=total,
        limit=limit,
        offset=offset,
    )


@admin_router.post(
    "/users/{user_id}/roles",
    response_model=AdminUserSummary,
    summary="Assign ADMIN or STAFF role to a pre-created user",
)
async def add_user_role(
    user_id: UUID,
    payload: RoleUpdateRequest,
    admin: Annotated[AuthorizedUser, Depends(require_admin)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> AdminUserSummary:
    profile = await assign_role(
        session,
        actor_id=admin.user_id,
        target_user_id=user_id,
        role=payload.role,
        reason=payload.reason,
        request_id=request_id_ctx.get(),
    )
    return _to_user_summary(profile)


@admin_router.delete(
    "/users/{user_id}/roles/{role}",
    response_model=AdminUserSummary,
    summary="Revoke ADMIN or STAFF role from a user",
)
async def remove_user_role(
    user_id: UUID,
    role: AppRole,
    admin: Annotated[AuthorizedUser, Depends(require_admin)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    reason: Annotated[str, Query(min_length=3, max_length=300)] = "Role revoked by admin",
) -> AdminUserSummary:
    profile = await revoke_role(
        session,
        actor_id=admin.user_id,
        target_user_id=user_id,
        role=role,
        reason=reason,
        request_id=request_id_ctx.get(),
    )
    return _to_user_summary(profile)


@admin_router.get("/audit-logs", response_model=PaginatedAuditLogsResponse, summary="List security audit logs")
async def get_audit_logs(
    _admin: Annotated[AuthorizedUser, Depends(require_admin)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> PaginatedAuditLogsResponse:
    items, total = await list_audit_logs(session, limit=limit, offset=offset)
    return PaginatedAuditLogsResponse(
        items=[
            AuditLogItem(
                id=entry.id,
                actor_id=entry.actor_id,
                action=entry.action,
                entity_type=entry.entity_type,
                entity_id=entry.entity_id,
                summary=entry.summary,
                metadata_json=entry.metadata_json,
                request_id=entry.request_id,
                created_at=entry.created_at,
            )
            for entry in items
        ],
        total=total,
        limit=limit,
        offset=offset,
    )
