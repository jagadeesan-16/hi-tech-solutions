"""Unit and security tests for bulk product import and product duplication."""

from collections.abc import AsyncIterator
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import httpx

from app.core.config import Settings
from app.main import create_app
from app.modules.auth.deps import get_authorized_user, get_db_session
from app.modules.auth.models import AppRole
from app.modules.auth.service import AuthorizedUser
from app.modules.catalog.service import _generate_sku_from_name


def test_generate_sku_from_name_avoids_collisions() -> None:
    existing = {"65W-USB-C"}
    assert _generate_sku_from_name("65W USB-C Charger", existing) == "65W-USB-C-2"
    assert _generate_sku_from_name("Tempered Glass A55", existing) == "TEMPERED-GLASS-A55"
    assert _generate_sku_from_name("!!!", existing) == "ITEM"


async def test_bulk_import_and_duplicate_require_admin() -> None:
    app = create_app(Settings(app_env="development", supabase_url="https://example.supabase.co"))
    db = AsyncMock()
    res = MagicMock()
    res.scalars.return_value.all.return_value = []
    res.scalar_one_or_none.return_value = None
    db.execute.return_value = res

    async def _override_db() -> AsyncIterator[AsyncMock]:
        yield db

    app.dependency_overrides[get_db_session] = _override_db
    pid = uuid4()

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        # Unauth -> 401
        assert (
            await client.post(
                "/api/v1/admin/products/bulk-import",
                json={"items": [{"name": "Cable", "price_paise": 10000}]},
            )
        ).status_code == 401
        assert (
            await client.post(
                f"/api/v1/admin/products/{pid}/duplicate",
                json={"name": "Cable Copy"},
            )
        ).status_code == 401

        # STAFF -> 403
        staff = AuthorizedUser(
            user_id=uuid4(),
            email="staff@example.com",
            full_name="Staff",
            roles=frozenset({AppRole.STAFF}),
            is_active=True,
            aal="aal1",
        )

        async def _override_staff() -> AuthorizedUser:
            return staff

        app.dependency_overrides[get_authorized_user] = _override_staff
        assert (
            await client.post(
                "/api/v1/admin/products/bulk-import",
                json={"items": [{"name": "Cable", "price_paise": 10000}]},
            )
        ).status_code == 403
        assert (
            await client.post(
                f"/api/v1/admin/products/{pid}/duplicate",
                json={"name": "Cable Copy"},
            )
        ).status_code == 403

        # Reject invalid price / extra fields
        admin = AuthorizedUser(
            user_id=uuid4(),
            email="admin@example.com",
            full_name="Admin",
            roles=frozenset({AppRole.ADMIN}),
            is_active=True,
            aal="aal1",
        )

        async def _override_admin() -> AuthorizedUser:
            return admin

        app.dependency_overrides[get_authorized_user] = _override_admin
        bad = await client.post(
            "/api/v1/admin/products/bulk-import",
            json={"items": [{"name": "Cable", "price_paise": -5}]},
        )
        assert bad.status_code == 422
