"""Business logic for server-side RBAC resolution, role management, and auditing."""

from dataclasses import dataclass
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.errors import ConflictError, ForbiddenError, NotFoundError
from app.core.logging import redact_mapping
from app.core.security import VerifiedIdentity
from app.modules.auth.models import AppRole, AuditLog, Profile, UserRole


@dataclass(frozen=True, slots=True)
class AuthorizedUser:
    """Server-verified identity paired with database-resolved roles."""

    user_id: UUID
    email: str
    full_name: str | None
    roles: frozenset[AppRole]
    is_active: bool
    aal: str | None

    @property
    def is_admin(self) -> bool:
        return AppRole.ADMIN in self.roles

    @property
    def is_staff(self) -> bool:
        return AppRole.STAFF in self.roles

    def has_any_role(self, allowed: tuple[AppRole, ...]) -> bool:
        return any(role in self.roles for role in allowed)


def _extract_roles(profile: Profile) -> frozenset[AppRole]:
    resolved: set[AppRole] = set()
    for assignment in profile.roles:
        try:
            resolved.add(AppRole(assignment.role))
        except ValueError:
            continue
    return frozenset(resolved)


def record_audit_log(
    session: AsyncSession,
    *,
    actor_id: UUID | None,
    action: str,
    entity_type: str,
    entity_id: str | None,
    summary: str,
    metadata: dict[str, Any] | None = None,
    request_id: str | None = None,
) -> AuditLog:
    """Stage an append-only audit log entry inside the current transaction."""
    safe_metadata = redact_mapping(metadata) if metadata else None
    entry = AuditLog(
        actor_id=actor_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        summary=summary,
        metadata_json=safe_metadata,
        request_id=request_id,
    )
    session.add(entry)
    return entry


async def resolve_authorized_user(
    session: AsyncSession,
    identity: VerifiedIdentity,
) -> AuthorizedUser:
    """Resolve an active ADMIN/STAFF account from PostgreSQL. Deny by default.

    Never auto-provisions accounts and never trusts JWT user_metadata for roles.
    """
    stmt = select(Profile).options(selectinload(Profile.roles)).where(Profile.id == identity.user_id)
    profile = (await session.execute(stmt)).scalar_one_or_none()
    if profile is None or not profile.is_active:
        raise ForbiddenError("This account is not authorized to access the admin API.")

    roles = _extract_roles(profile)
    if not roles:
        raise ForbiddenError("No active staff or admin role is assigned to this account.")

    return AuthorizedUser(
        user_id=profile.id,
        email=profile.email,
        full_name=profile.full_name,
        roles=roles,
        is_active=profile.is_active,
        aal=identity.aal,
    )


async def list_admin_users(
    session: AsyncSession,
    *,
    limit: int = 25,
    offset: int = 0,
) -> tuple[list[Profile], int]:
    total = int((await session.execute(select(func.count()).select_from(Profile))).scalar_one())
    stmt = (
        select(Profile)
        .options(selectinload(Profile.roles))
        .order_by(Profile.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    items = list((await session.execute(stmt)).scalars().all())
    return items, total


async def assign_role(
    session: AsyncSession,
    *,
    actor_id: UUID,
    target_user_id: UUID,
    role: AppRole,
    reason: str,
    request_id: str | None = None,
) -> Profile:
    stmt = select(Profile).options(selectinload(Profile.roles)).where(Profile.id == target_user_id)
    profile = (await session.execute(stmt)).scalar_one_or_none()
    if profile is None:
        raise NotFoundError("Target user profile not found.")

    existing = {r.role for r in profile.roles}
    if role.value in existing:
        raise ConflictError(f"User already has the {role.value} role.")

    assignment = UserRole(user_id=profile.id, role=role.value, assigned_by=actor_id)
    session.add(assignment)
    record_audit_log(
        session,
        actor_id=actor_id,
        action="role.assigned",
        entity_type="user_role",
        entity_id=str(profile.id),
        summary=f"Assigned role {role.value} to {profile.email}",
        metadata={"role": role.value, "reason": reason},
        request_id=request_id,
    )
    await session.commit()
    await session.refresh(profile, attribute_names=["roles"])
    return profile


async def revoke_role(
    session: AsyncSession,
    *,
    actor_id: UUID,
    target_user_id: UUID,
    role: AppRole,
    reason: str,
    request_id: str | None = None,
) -> Profile:
    stmt = select(Profile).options(selectinload(Profile.roles)).where(Profile.id == target_user_id)
    profile = (await session.execute(stmt)).scalar_one_or_none()
    if profile is None:
        raise NotFoundError("Target user profile not found.")

    target_assignment = next((r for r in profile.roles if r.role == role.value), None)
    if target_assignment is None:
        raise NotFoundError(f"User does not have the {role.value} role.")

    if role == AppRole.ADMIN:
        # Lock active ADMIN role rows so concurrent revocations cannot lock out all admins.
        locked_admins_stmt = (
            select(UserRole.user_id)
            .join(Profile, Profile.id == UserRole.user_id)
            .where(UserRole.role == AppRole.ADMIN.value, Profile.is_active.is_(True))
            .with_for_update(of=UserRole)
        )
        active_admin_ids = set((await session.execute(locked_admins_stmt)).scalars().all())
        if len(active_admin_ids) <= 1:
            raise ConflictError("Cannot revoke the last active ADMIN role.")

    await session.delete(target_assignment)
    record_audit_log(
        session,
        actor_id=actor_id,
        action="role.revoked",
        entity_type="user_role",
        entity_id=str(profile.id),
        summary=f"Revoked role {role.value} from {profile.email}",
        metadata={"role": role.value, "reason": reason},
        request_id=request_id,
    )
    await session.commit()
    await session.refresh(profile, attribute_names=["roles"])
    return profile


async def list_audit_logs(
    session: AsyncSession,
    *,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[AuditLog], int]:
    total = int((await session.execute(select(func.count()).select_from(AuditLog))).scalar_one())
    stmt = select(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit).offset(offset)
    items = list((await session.execute(stmt)).scalars().all())
    return items, total
