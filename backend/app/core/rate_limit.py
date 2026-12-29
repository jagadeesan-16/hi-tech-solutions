"""Lightweight in-memory sliding-window rate limiter (zero external service / ₹0 cost).

Note: suitable for single-instance Render deployments. If horizontally scaled to
multiple API replicas later, back this interface with a shared store.
"""

import ipaddress
import threading
import time
from collections import deque

from fastapi import Request, status
from fastapi.responses import JSONResponse

from app.core.errors import ErrorCode, error_response


class SlidingWindowRateLimiter:
    """Thread-safe, memory-bounded sliding-window rate limiter."""

    def __init__(self, *, max_keys: int = 10_000) -> None:
        self._max_keys = max_keys
        self._lock = threading.Lock()
        self._buckets: dict[str, deque[float]] = {}

    def _evict_expired(self, now: float, window_seconds: float) -> None:
        cutoff = now - window_seconds
        expired_keys = [k for k, q in self._buckets.items() if not q or q[-1] <= cutoff]
        for k in expired_keys:
            del self._buckets[k]
        if len(self._buckets) >= self._max_keys:
            # Drop oldest entries to keep memory strictly bounded under IP-spray attacks.
            to_drop = len(self._buckets) - self._max_keys + 1
            for k in list(self._buckets.keys())[:to_drop]:
                del self._buckets[k]

    def check(self, key: str, *, limit: int, window_seconds: float = 60.0) -> tuple[bool, int]:
        """Return (allowed, retry_after_seconds)."""
        now = time.monotonic()
        cutoff = now - window_seconds

        with self._lock:
            bucket = self._buckets.get(key)
            if bucket is None:
                if len(self._buckets) >= self._max_keys:
                    self._evict_expired(now, window_seconds)
                bucket = deque()
                self._buckets[key] = bucket

            while bucket and bucket[0] <= cutoff:
                bucket.popleft()

            if len(bucket) >= limit:
                retry_after = max(1, int(window_seconds - (now - bucket[0])) + 1)
                return False, retry_after

            bucket.append(now)
            return True, 0


def classify_rate_limit(method: str, path: str) -> tuple[str, int] | None:
    """Return (bucket_name, max_requests_per_minute), or None if exempt."""
    if path in {"/api/v1/health", "/api/v1/ready"}:
        return None
    if method == "POST" and path == "/api/v1/track":
        return "track", 15
    if method == "POST" and (
        path in {"/api/v1/repairs", "/api/v1/cctv-requests", "/api/v1/orders/guest", "/api/v1/orders/guest/batch"}
        or (path.startswith("/api/v1/quotations/") and path.endswith("/accept"))
    ):
        return "guest_submit", 10
    if method == "POST" and path == "/api/v1/admin/assistant/query":
        return "assistant_query", 40
    if method in {"POST", "PATCH", "PUT", "DELETE"} and (
        path.startswith("/api/v1/admin/") or path.startswith("/api/v1/staff/")
    ):
        return "admin_write", 60
    if method == "GET" and (
        path.startswith("/api/v1/products")
        or path == "/api/v1/categories"
        or path == "/api/v1/public/settings"
        or path.startswith("/api/v1/catalog/images/")
    ):
        return "public_catalog", 120
    return "default", 180


def _is_private_proxy_ip(host: str) -> bool:
    try:
        addr = ipaddress.ip_address(host)
    except ValueError:
        return False
    return addr.is_private or addr.is_loopback


def get_client_ip(request: Request) -> str:
    """Resolve real client IP safely behind trusted internal reverse proxies (e.g., Render).

    Public peer IPs are used directly (ignoring spoofed X-Forwarded-For headers).
    When the immediate peer is a private/loopback proxy, walk X-Forwarded-For from
    the right to find the nearest public client IP so attackers cannot spoof leftmost hops.
    """
    peer_host = request.client.host if request.client and request.client.host else ""
    if not peer_host:
        return "unknown"
    if _is_private_proxy_ip(peer_host):
        xff = request.headers.get("x-forwarded-for", "")
        if xff:
            for candidate in reversed([part.strip() for part in xff.split(",") if part.strip()]):
                try:
                    ip = ipaddress.ip_address(candidate)
                except ValueError:
                    continue
                if not (ip.is_private or ip.is_loopback):
                    return str(ip)
    return peer_host


def rate_limit_response(retry_after: int, request_id: str) -> JSONResponse:
    resp = error_response(
        code=ErrorCode.RATE_LIMITED,
        message="Too many requests. Please slow down and try again.",
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        headers={"Retry-After": str(retry_after)},
    )
    resp.headers["X-Request-ID"] = request_id
    return resp
