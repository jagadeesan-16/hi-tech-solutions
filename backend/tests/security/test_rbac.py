"""Security tests for Phase 3 RBAC, deny-by-default auth, mass-assignment, and anti-lockout."""

from collections.abc import AsyncIterator
from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock
from uuid import UUID, uuid4

import httpx
import pytest

from app.core.config import Settings
from app.core.errors import ConflictError, ForbiddenError
from app.core.security import VerifiedIdentity, get_verified_identity
from app.main import create_app
from app.modules.auth.deps import get_authorized_user, get_db_session
from app.modules.auth.models import AppRole, Profile, UserRole
from app.modules.auth.service import AuthorizedUser, resolve_authorized_user, revoke_role


def _fake_identity(user_id: UUID | None = None) -> VerifiedIdentity:
    return VerifiedIdentity(
        user_id=user_id or uuid4(),
        email="user@example.com",
        email_verified=True,
        aal="aal1",
        session_id="sess-1",
    )


def _fake_profile(*, user_id: UUID, email: str, roles: list[str], is_active: bool = True) -> Profile:
    profile = Profile(
        id=user_id,
        email=email,
        full_name="Test User",
        is_active=is_active,
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
    )
    profile.roles = [UserRole(id=uuid4(), user_id=user_id, role=r) for r in roles]
    return profile


def _mock_session_returning(scalar_value: object) -> AsyncMock:
    result = MagicMock()
    result.scalar_one_or_none.return_value = scalar_value
    result.scalar_one.return_value = scalar_value
    session = AsyncMock()
    session.execute.return_value = result
    return session


async def test_auth_me_requires_bearer_token(async_client: httpx.AsyncClient) -> None:
    response = await async_client.get("/api/v1/auth/me")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHORIZED"


async def test_unmapped_valid_jwt_user_denied_by_default() -> None:
    identity = _fake_identity()
    session = _mock_session_returning(None)
    with pytest.raises(ForbiddenError):
        await resolve_authorized_user(session, identity)


async def test_inactive_admin_denied_by_default() -> None:
    user_id = uuid4()
    identity = _fake_identity(user_id)
    inactive = _fake_profile(user_id=user_id, email="old-admin@example.com", roles=["ADMIN"], is_active=False)
    session = _mock_session_returning(inactive)
    with pytest.raises(ForbiddenError):
        await resolve_authorized_user(session, identity)


async def test_profile_without_roles_denied() -> None:
    user_id = uuid4()
    identity = _fake_identity(user_id)
    roleless = _fake_profile(user_id=user_id, email="none@example.com", roles=[])
    session = _mock_session_returning(roleless)
    with pytest.raises(ForbiddenError):
        await resolve_authorized_user(session, identity)


async def test_staff_cannot_access_admin_endpoints() -> None:
    app = create_app(Settings(app_env="development", supabase_url="https://example.supabase.co"))
    staff_user = AuthorizedUser(
        user_id=uuid4(),
        email="staff@example.com",
        full_name="Staff",
        roles=frozenset({AppRole.STAFF}),
        is_active=True,
        aal="aal1",
    )

    async def _override_user() -> AuthorizedUser:
        return staff_user

    async def _override_db() -> AsyncIterator[AsyncMock]:
        yield AsyncMock()

    app.dependency_overrides[get_authorized_user] = _override_user
    app.dependency_overrides[get_db_session] = _override_db

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        me = await client.get("/api/v1/auth/me")
        assert me.status_code == 200
        assert me.json()["roles"] == ["STAFF"]

        assert (await client.get("/api/v1/admin/users")).status_code == 403
        assert (await client.get("/api/v1/admin/audit-logs")).status_code == 403
        assert (
            await client.post(
                f"/api/v1/admin/users/{uuid4()}/roles",
                json={"role": "ADMIN", "reason": "trying to elevate myself"},
            )
        ).status_code == 403
        assert (await client.delete(f"/api/v1/admin/users/{uuid4()}/roles/ADMIN")).status_code == 403


async def test_role_update_rejects_extra_fields_mass_assignment() -> None:
    app = create_app(Settings(app_env="development", supabase_url="https://example.supabase.co"))
    admin_user = AuthorizedUser(
        user_id=uuid4(),
        email="admin@example.com",
        full_name="Admin",
        roles=frozenset({AppRole.ADMIN}),
        is_active=True,
        aal="aal1",
    )

    async def _override_user() -> AuthorizedUser:
        return admin_user

    async def _override_db() -> AsyncIterator[AsyncMock]:
        yield AsyncMock()

    app.dependency_overrides[get_authorized_user] = _override_user
    app.dependency_overrides[get_db_session] = _override_db

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.post(
            f"/api/v1/admin/users/{uuid4()}/roles",
            json={"role": "STAFF", "reason": "valid reason", "is_admin": True},
        )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


async def test_unmapped_identity_returns_403_via_http() -> None:
    app = create_app(Settings(app_env="development", supabase_url="https://example.supabase.co"))

    async def _override_identity() -> VerifiedIdentity:
        return _fake_identity()

    async def _override_db() -> AsyncIterator[AsyncMock]:
        yield _mock_session_returning(None)

    app.dependency_overrides[get_verified_identity] = _override_identity
    app.dependency_overrides[get_db_session] = _override_db

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.get("/api/v1/auth/me")
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "FORBIDDEN"


async def test_cannot_revoke_last_active_admin() -> None:
    admin_id = uuid4()
    admin_profile = _fake_profile(user_id=admin_id, email="owner@example.com", roles=["ADMIN"])

    first_result = MagicMock()
    first_result.scalar_one_or_none.return_value = admin_profile
    count_result = MagicMock()
    count_result.scalar_one.return_value = 1

    session = AsyncMock()
    session.execute.side_effect = [first_result, count_result]

    with pytest.raises(ConflictError, match="last active ADMIN"):
        await revoke_role(
            session,
            actor_id=admin_id,
            target_user_id=admin_id,
            role=AppRole.ADMIN,
            reason="accidental removal",
        )
