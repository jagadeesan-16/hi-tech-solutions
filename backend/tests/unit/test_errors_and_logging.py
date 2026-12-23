"""Unit tests for error envelope formatting and log secret redaction."""

import json
import logging

import httpx

from app.core.config import Settings
from app.core.errors import ErrorCode
from app.core.logging import JsonLogFormatter, redact_mapping, redact_text
from app.main import create_app


async def test_404_uses_standard_error_envelope(async_client: httpx.AsyncClient) -> None:
    response = await async_client.get("/api/v1/does-not-exist")
    assert response.status_code == 404
    body = response.json()
    assert body["error"]["code"] == ErrorCode.NOT_FOUND
    assert body["error"]["requestId"] == response.headers["x-request-id"]


async def test_unhandled_exception_does_not_leak_stack_trace(test_settings: Settings) -> None:
    app = create_app(test_settings)

    @app.get("/api/v1/boom")
    async def boom() -> None:
        raise RuntimeError("sensitive internal detail: password=supersecret")

    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.get("/api/v1/boom")

    assert response.status_code == 500
    body = response.json()
    assert body["error"]["code"] == ErrorCode.INTERNAL_ERROR
    assert "supersecret" not in response.text
    assert "RuntimeError" not in response.text


async def test_oversized_content_length_rejected(async_client: httpx.AsyncClient) -> None:
    response = await async_client.post(
        "/api/v1/health",
        content=b"x",
        headers={"Content-Length": str(50_000_000)},
    )
    assert response.status_code == 413
    assert response.json()["error"]["code"] == ErrorCode.PAYLOAD_TOO_LARGE


def test_redact_text_strips_bearer_and_jwt() -> None:
    sample_jwt = "eyJhbGciOiJFUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.c2lnbmF0dXJlMTIzNDU"
    redacted = redact_text(f"Authorization: Bearer {sample_jwt}")
    assert sample_jwt not in redacted
    assert "Bearer [REDACTED]" in redacted


def test_redact_mapping_strips_sensitive_keys() -> None:
    cleaned = redact_mapping(
        {
            "method": "GET",
            "authorization": "Bearer abc",
            "nested": {"api_key": "sk-123", "ok": "visible"},
        }
    )
    assert cleaned["method"] == "GET"
    assert cleaned["authorization"] == "[REDACTED]"
    assert cleaned["nested"]["api_key"] == "[REDACTED]"
    assert cleaned["nested"]["ok"] == "visible"


def test_json_formatter_outputs_valid_redacted_json() -> None:
    formatter = JsonLogFormatter()
    record = logging.LogRecord(
        name="app.test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="hello Bearer mysecrettoken",
        args=(),
        exc_info=None,
    )
    record.password = "should-not-appear"
    parsed = json.loads(formatter.format(record))
    assert parsed["message"] == "hello Bearer [REDACTED]"
    assert parsed["password"] == "[REDACTED]"
