"""End-to-end API security, RBAC matrix, production hardening, and workflow tests."""

from collections.abc import AsyncIterator
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import httpx
import pytest

from app.core.config import Settings
from app.main import create_app
from app.modules.auth.deps import get_authorized_user, get_db_session
from app.modules.auth.models import AppRole
from app.modules.auth.service import AuthorizedUser


def _make_empty_db_mock() -> AsyncMock:
    db = AsyncMock()
    empty_result = MagicMock()
    empty_result.scalar_one_or_none.return_value = None
    empty_result.scalar_one.return_value = 0
    empty_result.scalars.return_value.all.return_value = []
    db.execute.return_value = empty_result
    return db


async def test_production_mode_hardening_invariants() -> None:
    """Verify APP_ENV=production hides docs, sets HSTS + security headers, and enforces HTTPS CORS."""
    with pytest.raises(ValueError, match="https://"):
        Settings(app_env="production", allowed_origins="http://insecure.example.com")
    with pytest.raises(ValueError, match="wildcard"):
        Settings(app_env="production", allowed_origins="*")

    app = create_app(
        Settings(
            app_env="production",
            app_url="https://hitech.example.com",
            api_url="https://api.hitech.example.com",
            allowed_origins="https://hitech.example.com",
            supabase_url="https://example.supabase.co",
        )
    )

    async def _override_db() -> AsyncIterator[AsyncMock]:
        yield _make_empty_db_mock()

    app.dependency_overrides[get_db_session] = _override_db

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="https://api.hitech.example.com") as client:
        # API docs disabled in production.
        for path in ("/docs", "/redoc", "/openapi.json"):
            assert (await client.get(path)).status_code == 404

        resp = await client.get("/api/v1/health")
        assert resp.status_code == 200
        assert resp.headers["x-content-type-options"] == "nosniff"
        assert resp.headers["x-frame-options"] == "DENY"
        assert resp.headers["referrer-policy"] == "strict-origin-when-cross-origin"
        assert "camera=()" in resp.headers["permissions-policy"]
        assert resp.headers["cache-control"] == "no-store"
        assert resp.headers["strict-transport-security"].startswith("max-age=31536000")
        assert "x-request-id" in resp.headers

        # Public settings default to 16-hr schedule & GPAY-only with honest null contacts.
        settings_resp = await client.get("/api/v1/public/settings")
        assert settings_resp.status_code == 200
        body = settings_resp.json()
        assert body["payment_method_only"] == "GPAY"
        assert "16 hours" in body["working_hours"]
        assert body["phone"] is None
        assert body["effective_gpay_number"] is None


async def test_unauthenticated_requests_denied_on_all_privileged_routes() -> None:
    """Every /admin/* and /staff/* route must fail closed (401) without a verified JWT."""
    app = create_app(Settings(app_env="development", supabase_url="https://example.supabase.co"))

    async def _override_db() -> AsyncIterator[AsyncMock]:
        yield _make_empty_db_mock()

    app.dependency_overrides[get_db_session] = _override_db
    uid = str(uuid4())

    protected_calls: list[tuple[str, str]] = [
        ("GET", "/api/v1/auth/me"),
        ("GET", "/api/v1/admin/users"),
        ("POST", f"/api/v1/admin/users/{uid}/roles"),
        ("DELETE", f"/api/v1/admin/users/{uid}/roles/STAFF"),
        ("GET", "/api/v1/admin/audit-logs"),
        ("GET", "/api/v1/admin/settings"),
        ("PATCH", "/api/v1/admin/settings"),
        ("GET", "/api/v1/admin/categories"),
        ("POST", "/api/v1/admin/categories"),
        ("GET", "/api/v1/admin/products"),
        ("POST", "/api/v1/admin/products"),
        ("POST", "/api/v1/admin/inventory/adjustments"),
        ("GET", "/api/v1/admin/assistant/overview"),
        ("POST", "/api/v1/admin/assistant/query"),
        ("GET", "/api/v1/admin/assistant/knowledge"),
        ("POST", "/api/v1/admin/assistant/knowledge"),
        ("GET", "/api/v1/staff/repairs"),
        ("PATCH", f"/api/v1/staff/repairs/{uid}/status"),
        ("GET", "/api/v1/staff/cctv-requests"),
        ("GET", "/api/v1/staff/orders"),
        ("PATCH", f"/api/v1/staff/orders/{uid}/status"),
        ("PATCH", f"/api/v1/staff/orders/{uid}/payment"),
    ]

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        for method, path in protected_calls:
            resp = await client.request(method, path, json={})
            assert resp.status_code == 401, f"Expected 401 for {method} {path}, got {resp.status_code}"
            assert "error" in resp.json()
            assert "code" in resp.json()["error"]


async def test_staff_blocked_from_all_admin_only_routes() -> None:
    """STAFF role can access /staff/* ops but MUST receive 403 on all /admin/* routes."""
    app = create_app(Settings(app_env="development", supabase_url="https://example.supabase.co"))
    staff = AuthorizedUser(
        user_id=uuid4(),
        email="staff@example.com",
        full_name="Staff User",
        roles=frozenset({AppRole.STAFF}),
        is_active=True,
        aal="aal1",
    )

    async def _override_user() -> AuthorizedUser:
        return staff

    async def _override_db() -> AsyncIterator[AsyncMock]:
        yield _make_empty_db_mock()

    app.dependency_overrides[get_authorized_user] = _override_user
    app.dependency_overrides[get_db_session] = _override_db

    admin_only_calls: list[tuple[str, str, dict[str, object] | None]] = [
        ("GET", "/api/v1/admin/users", None),
        ("GET", "/api/v1/admin/audit-logs", None),
        ("GET", "/api/v1/admin/settings", None),
        ("PATCH", "/api/v1/admin/settings", {"working_hours": "16 hours"}),
        ("POST", "/api/v1/admin/products", {"name": "Cable", "sku": "CAB-9", "price_paise": 1000}),
        (
            "POST",
            "/api/v1/admin/inventory/adjustments",
            {"product_id": str(uuid4()), "delta_quantity": 1, "reason": "x"},
        ),
        ("GET", "/api/v1/admin/assistant/overview", None),
        ("POST", "/api/v1/admin/assistant/query", {"message": "summary"}),
        ("GET", "/api/v1/admin/assistant/knowledge", None),
        (
            "POST",
            "/api/v1/admin/assistant/knowledge",
            {"title": "SOP", "category": "policy", "content": "Test content"},
        ),
    ]

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        for method, path, payload in admin_only_calls:
            resp = await client.request(method, path, json=payload)
            assert resp.status_code == 403, f"Expected 403 for {method} {path}, got {resp.status_code}"

        # STAFF CAN read /staff/* operations.
        for path in ("/api/v1/staff/repairs", "/api/v1/staff/cctv-requests", "/api/v1/staff/orders"):
            assert (await client.get(path)).status_code == 200


async def test_guest_payload_tampering_and_unconfirmed_submissions_rejected() -> None:
    """Guest endpoints reject confirmed=false and block client-supplied price/payment fields."""
    app = create_app(Settings(app_env="development", supabase_url="https://example.supabase.co"))

    async def _override_db() -> AsyncIterator[AsyncMock]:
        yield _make_empty_db_mock()

    app.dependency_overrides[get_db_session] = _override_db

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        # Unconfirmed repair rejected (422).
        r1 = await client.post(
            "/api/v1/repairs",
            json={
                "device_type": "MOBILE",
                "brand": "Samsung",
                "model": "A55",
                "issue_description": "Screen cracked after dropping on tile floor.",
                "customer_name": "Test Guest",
                "customer_phone": "9876543210",
                "confirmed": False,
            },
        )
        assert r1.status_code == 422

        # Guest order tampering: client tries to inject total_paise and payment_status=VERIFIED.
        r2 = await client.post(
            "/api/v1/orders/guest",
            json={
                "product_id": str(uuid4()),
                "quantity": 1,
                "customer_name": "Test Guest",
                "customer_phone": "9876543210",
                "delivery_address": "12 Main Road, Chennai",
                "confirmed": True,
                "total_paise": 1,
                "payment_status": "VERIFIED",
            },
        )
        assert r2.status_code == 422

        # Unconfirmed CCTV request rejected (422).
        r3 = await client.post(
            "/api/v1/cctv-requests",
            json={
                "property_type": "SHOP",
                "camera_count": 4,
                "site_city_area": "Coimbatore",
                "site_address": "100 Cross Cut Road",
                "customer_name": "Test Guest",
                "customer_phone": "9876543210",
                "confirmed": False,
            },
        )
        assert r3.status_code == 422

        # Spoofed oversized body rejected cleanly (413).
        r4 = await client.post(
            "/api/v1/track",
            content=b"{}",
            headers={"content-type": "application/json", "content-length": "2000000"},
        )
        assert r4.status_code == 413
