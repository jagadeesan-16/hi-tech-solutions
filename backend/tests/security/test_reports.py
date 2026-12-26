"""Security tests for ADMIN-only reports dashboard and formula-safe CSV exports."""

from collections.abc import AsyncIterator
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import httpx

from app.core.config import Settings
from app.main import create_app
from app.modules.auth.deps import get_authorized_user, get_db_session
from app.modules.auth.models import AppRole
from app.modules.auth.service import AuthorizedUser
from app.modules.reports.router import sanitize_csv_cell


def _empty_db() -> AsyncMock:
    db = AsyncMock()
    db.add = MagicMock()
    res = MagicMock()
    res.scalar_one.return_value = 0
    res.scalars.return_value.all.return_value = []
    db.execute.return_value = res
    return db


def test_csv_formula_injection_sanitized() -> None:
    assert sanitize_csv_cell("=cmd|'/C calc'!A0") == "'=cmd|'/C calc'!A0"
    assert sanitize_csv_cell("+1+1") == "'+1+1"
    assert sanitize_csv_cell("-100") == "'-100"
    assert sanitize_csv_cell("@SUM(A1)") == "'@SUM(A1)"
    assert sanitize_csv_cell("  =HYPERLINK('https://evil.example')") == "'  =HYPERLINK('https://evil.example')"
    assert sanitize_csv_cell("\n=cmd|'/C calc'!A0") == "'\n=cmd|'/C calc'!A0"
    assert sanitize_csv_cell("Normal Name") == "Normal Name"
    assert sanitize_csv_cell(None) == ""


async def test_reports_require_admin_role() -> None:
    app = create_app(Settings(app_env="development", supabase_url="https://example.supabase.co"))

    async def _override_db() -> AsyncIterator[AsyncMock]:
        yield _empty_db()

    app.dependency_overrides[get_db_session] = _override_db

    paths = [
        "/api/v1/admin/reports/summary",
        "/api/v1/admin/reports/export/orders.csv",
        "/api/v1/admin/reports/export/customers.csv",
        "/api/v1/admin/reports/export/repairs.csv",
        "/api/v1/admin/reports/export/cctv.csv",
    ]

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        # Unauthenticated -> 401
        for path in paths:
            assert (await client.get(path)).status_code == 401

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
        for path in paths:
            assert (await client.get(path)).status_code == 403

        # ADMIN -> 200 (and CSV downloads carry nosniff + attachment)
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
        summary = await client.get("/api/v1/admin/reports/summary")
        assert summary.status_code == 200
        assert summary.json()["total_orders"] == 0

        csv_resp = await client.get("/api/v1/admin/reports/export/orders.csv")
        assert csv_resp.status_code == 200
        assert "text/csv" in csv_resp.headers["content-type"]
        assert "attachment;" in csv_resp.headers["content-disposition"]
        assert csv_resp.headers["x-content-type-options"] == "nosniff"
        assert csv_resp.headers["cache-control"] == "no-store"
