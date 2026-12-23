"""Unit and security tests for the built-in ADMIN-only internal assistant and knowledge base."""

from collections.abc import AsyncIterator
from unittest.mock import AsyncMock
from uuid import uuid4

import httpx

from app.core.config import Settings
from app.main import create_app
from app.modules.assistant.service import classify_intent
from app.modules.auth.deps import get_authorized_user, get_db_session
from app.modules.auth.models import AppRole
from app.modules.auth.service import AuthorizedUser


def test_classify_intent_routes_reports_search_and_guides() -> None:
    assert classify_intent("show business summary") == ("summary", None)
    assert classify_intent("low stock items") == ("low_stock", None)
    assert classify_intent("open repair tickets") == ("repairs", None)
    assert classify_intent("pending guest orders") == ("orders", None)
    assert classify_intent("cctv inquiries") == ("cctv", None)
    assert classify_intent("recent audit log") == ("audit", None)
    assert classify_intent("find usb charger") == ("search_product", "usb charger")
    assert classify_intent("check HT-REP-A1B2C3D4") == ("ref_lookup", "HT-REP-A1B2C3D4")
    assert classify_intent("status of ht-ord-1122aabb") == ("ref_lookup", "HT-ORD-1122AABB")
    assert classify_intent("orders for +91 98765 43210") == ("phone_lookup", "9876543210")
    assert classify_intent("how to upload a product") == ("guide_product_upload", None)
    assert classify_intent("image upload rules") == ("guide_image_upload", None)
    assert classify_intent("how to adjust stock") == ("guide_stock", None)
    assert classify_intent("repair workflow steps") == ("guide_repairs", None)
    assert classify_intent("how do cctv quotations work") == ("guide_cctv", None)
    assert classify_intent("admin security rules") == ("guide_security", None)
    assert classify_intent("charger") == ("unified_search", "charger")
    assert classify_intent("help") == ("unified_search", None)


async def test_assistant_and_knowledge_require_authentication(async_client: httpx.AsyncClient) -> None:
    assert (await async_client.get("/api/v1/admin/assistant/overview")).status_code == 401
    assert (await async_client.post("/api/v1/admin/assistant/query", json={"message": "summary"})).status_code == 401
    assert (await async_client.get("/api/v1/admin/assistant/knowledge")).status_code == 401
    assert (
        await async_client.post(
            "/api/v1/admin/assistant/knowledge",
            json={"title": "Test SOP", "content": "At least ten characters here."},
        )
    ).status_code == 401


async def test_staff_blocked_from_admin_assistant_and_knowledge() -> None:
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
        assert (await client.get("/api/v1/admin/assistant/overview")).status_code == 403
        assert (await client.post("/api/v1/admin/assistant/query", json={"message": "summary"})).status_code == 403
        assert (await client.get("/api/v1/admin/assistant/knowledge")).status_code == 403
        assert (
            await client.post(
                "/api/v1/admin/assistant/knowledge",
                json={"title": "Test SOP", "content": "At least ten characters here."},
            )
        ).status_code == 403


async def test_admin_assistant_returns_guide_and_rejects_extra_fields() -> None:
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
        guide = await client.post(
            "/api/v1/admin/assistant/query",
            json={"message": "How do I upload a product?"},
        )
        assert guide.status_code == 200
        assert guide.json()["intent"] == "guide_product_upload"
        assert len(guide.json()["rows"]) >= 4

        bad = await client.post(
            "/api/v1/admin/assistant/query",
            json={"message": "summary", "sql": "DROP TABLE products"},
        )
        assert bad.status_code == 422

        bad_doc = await client.post(
            "/api/v1/admin/assistant/knowledge",
            json={"title": "My SOP", "content": "Valid long content body.", "extra_field": "nope"},
        )
        assert bad_doc.status_code == 422
