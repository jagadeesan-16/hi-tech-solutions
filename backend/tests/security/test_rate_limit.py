"""Security tests for sliding-window rate limiting."""

from collections.abc import AsyncIterator
from unittest.mock import AsyncMock

import httpx

from app.core.config import Settings
from app.core.rate_limit import SlidingWindowRateLimiter, classify_rate_limit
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
