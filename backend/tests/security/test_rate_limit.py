"""Security tests for sliding-window rate limiting."""

from collections.abc import AsyncIterator
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx

from app.core.config import Settings
from app.core.rate_limit import SlidingWindowRateLimiter, classify_rate_limit, get_client_ip
from app.main import create_app
from app.modules.auth.deps import get_db_session


def test_classify_rate_limit_rules() -> None:
    assert classify_rate_limit("GET", "/api/v1/health") is None
    assert classify_rate_limit("GET", "/api/v1/ready") is None
    assert classify_rate_limit("POST", "/api/v1/track") == ("track", 15)
    assert classify_rate_limit("POST", "/api/v1/repairs") == ("guest_submit", 10)
    assert classify_rate_limit("POST", "/api/v1/cctv-requests") == ("guest_submit", 10)
    assert classify_rate_limit("POST", "/api/v1/orders/guest") == ("guest_submit", 10)
    assert classify_rate_limit("POST", "/api/v1/admin/assistant/query") == ("assistant_query", 40)
    assert classify_rate_limit("GET", "/api/v1/products") == ("public_catalog", 120)


def test_sliding_window_limiter_blocks_over_limit_and_bounds_keys() -> None:
    limiter = SlidingWindowRateLimiter(max_keys=3)
    assert limiter.check("k1", limit=2, window_seconds=60)[0] is True
    assert limiter.check("k1", limit=2, window_seconds=60)[0] is True
    allowed, retry_after = limiter.check("k1", limit=2, window_seconds=60)
    assert allowed is False
    assert retry_after >= 1

    # Different key isolated.
    assert limiter.check("k2", limit=2, window_seconds=60)[0] is True


async def test_track_endpoint_returns_429_after_limit() -> None:
    app = create_app(Settings(app_env="development", supabase_url="https://example.supabase.co"))

    async def _override_db() -> AsyncIterator[AsyncMock]:
        yield AsyncMock()

    app.dependency_overrides[get_db_session] = _override_db
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        for _ in range(15):
            # Validation fails (422), still counted against rate limit bucket.
            r = await client.post("/api/v1/track", json={})
            assert r.status_code == 422

        blocked = await client.post("/api/v1/track", json={})
        assert blocked.status_code == 429
        assert blocked.json()["error"]["code"] == "RATE_LIMITED"
        assert int(blocked.headers["retry-after"]) >= 1

        # Health probe remains exempt.
        health = await client.get("/api/v1/health")
        assert health.status_code == 200


def test_get_client_ip_anti_spoofing_and_private_proxy() -> None:
    # Public peer cannot spoof X-Forwarded-For.
    public_req = SimpleNamespace(
        client=SimpleNamespace(host="1.1.1.1"),
        headers={"x-forwarded-for": "8.8.8.8"},
    )
    assert get_client_ip(public_req) == "1.1.1.1"  # type: ignore[arg-type]

    # Behind a private Render proxy (10.x.x.x), rightmost global hop wins (leftmost spoof ignored).
    proxied_req = SimpleNamespace(
        client=SimpleNamespace(host="10.237.27.12"),
        headers={"x-forwarded-for": "9.9.9.9, 8.8.8.8, 10.0.0.5"},
    )
    assert get_client_ip(proxied_req) == "8.8.8.8"  # type: ignore[arg-type]
