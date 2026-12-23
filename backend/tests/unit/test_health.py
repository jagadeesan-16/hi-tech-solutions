"""Unit tests for health, readiness, CORS, and security headers."""

import httpx

from app.core.config import Settings
from app.main import create_app


async def test_health_returns_ok_and_security_headers(async_client: httpx.AsyncClient) -> None:
    response = await async_client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-request-id"]


async def test_ready_reports_unconfigured_without_db_url(async_client: httpx.AsyncClient) -> None:
    response = await async_client.get("/api/v1/ready")
    assert response.status_code == 503
    assert response.json() == {
        "status": "not_ready",
        "checks": {"database": "unconfigured"},
    }


async def test_request_id_echoed_when_safe_and_replaced_when_unsafe(async_client: httpx.AsyncClient) -> None:
    safe = await async_client.get("/api/v1/health", headers={"X-Request-ID": "req-123.abc"})
    assert safe.headers["x-request-id"] == "req-123.abc"

    unsafe = await async_client.get("/api/v1/health", headers={"X-Request-ID": "bad\nvalue;drop"})
    assert unsafe.headers["x-request-id"] != "bad\nvalue;drop"


async def test_docs_disabled_in_production() -> None:
    prod_settings = Settings(
        app_env="production",
        allowed_origins="https://hitechsolutions.example",
        database_url=None,
    )
    app = create_app(prod_settings)
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        assert (await client.get("/docs")).status_code == 404
        assert (await client.get("/openapi.json")).status_code == 404
        health_resp = await client.get("/api/v1/health")
        assert health_resp.headers["strict-transport-security"].startswith("max-age=31536000")
