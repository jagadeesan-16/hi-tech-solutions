"""FastAPI dependencies for database sessions, verified auth, and RBAC checks."""

from collections.abc import AsyncIterator, Callable, Coroutine
from typing import Annotated, Any

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import DatabaseManager
from app.core.errors import ForbiddenError
from app.core.security import VerifiedIdentity, get_verified_identity
from app.modules.auth.models import AppRole
from app.modules.auth.service import AuthorizedUser, resolve_authorized_user


async def get_db_session(request: Request) -> AsyncIterator[AsyncSession]:
    db_manager: DatabaseManager = request.app.state.db_manager
    async for session in db_manager.session():
        yield session


async def get_authorized_user(
    identity: Annotated[VerifiedIdentity, Depends(get_verified_identity)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> AuthorizedUser:
    """Require a valid Supabase JWT AND an active ADMIN/STAFF record in PostgreSQL."""
    return await resolve_authorized_user(session, identity)


def require_roles(
    *allowed_roles: AppRole,
) -> Callable[[AuthorizedUser], Coroutine[Any, Any, AuthorizedUser]]:
    """Build a FastAPI dependency enforcing explicit role allowlist."""

    async def _guard(
        user: Annotated[AuthorizedUser, Depends(get_authorized_user)],
    ) -> AuthorizedUser:
        if not user.has_any_role(allowed_roles):
            raise ForbiddenError("Insufficient permissions for this action.")
        return user

    return _guard


require_admin = require_roles(AppRole.ADMIN)
require_staff_or_admin = require_roles(AppRole.STAFF, AppRole.ADMIN)
