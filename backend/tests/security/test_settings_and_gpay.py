"""Security tests for dynamic business settings, GPay-only invariant, and XSS/injection guards."""

from collections.abc import AsyncIterator
from unittest.mock import AsyncMock
from uuid import uuid4

import httpx

from app.core.config import Settings
from app.main import create_app
from app.modules.auth.deps import get_authorized_user, get_db_session
from app.modules.auth.models import AppRole
from app.modules.auth.service import AuthorizedUser


async def test_settings_and_payment_verify_require_auth(async_client: httpx.AsyncClient) -> None:
    assert (await async_client.get("/api/v1/admin/settings")).status_code == 401
    assert (await async_client.patch("/api/v1/admin/settings", json={"phone": "9876543210"})).status_code == 401
    assert (
        await async_client.patch(
            f"/api/v1/staff/orders/{uuid4()}/payment",
            json={"payment_status": "VERIFIED"},
        )
    ).status_code == 401


async def test_staff_blocked_from_editing_business_settings() -> None:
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

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://testserver") as client:
        assert (await client.patch("/api/v1/admin/settings", json={"phone": "9876543210"})).status_code == 403


async def test_settings_rejects_javascript_map_url_and_bad_phone_and_upi() -> None:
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

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://testserver") as client:
        bad_map = await client.patch("/api/v1/admin/settings", json={"map_url": "javascript:alert(1)"})
        assert bad_map.status_code == 422

        bad_phone = await client.patch("/api/v1/admin/settings", json={"phone": "98765;DROP TABLE"})
        assert bad_phone.status_code == 422

        bad_upi = await client.patch("/api/v1/admin/settings", json={"gpay_upi_id": "not-a-upi-id"})
        assert bad_upi.status_code == 422

        extra_field = await client.patch("/api/v1/admin/settings", json={"is_admin": True})
        assert extra_field.status_code == 422


async def test_guest_order_cannot_spoof_payment_verified() -> None:
    app = create_app(Settings(app_env="development", supabase_url="https://example.supabase.co"))

    async def _override_db() -> AsyncIterator[AsyncMock]:
        yield AsyncMock()

    app.dependency_overrides[get_db_session] = _override_db
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://testserver") as client:
        resp = await client.post(
            "/api/v1/orders/guest",
            json={
                "product_id": str(uuid4()),
                "quantity": 1,
                "customer_name": "Buyer",
                "customer_phone": "9876543210",
                "delivery_address": "123 Main Street, Chennai",
                "payment_status": "VERIFIED",
                "confirmed": True,
            },
        )
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "VALIDATION_ERROR"
