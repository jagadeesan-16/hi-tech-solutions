"""Unit and security tests for Google Apps Script email notifications."""

import json
from collections.abc import AsyncIterator
from unittest.mock import AsyncMock
from uuid import uuid4

import httpx
import pytest
import respx
from pydantic import SecretStr

from app.core.config import Settings
from app.main import create_app
from app.modules.auth.deps import get_authorized_user, get_db_session
from app.modules.auth.models import AppRole
from app.modules.auth.service import AuthorizedUser
from app.modules.notifications.service import (
    _render_email_html,
    is_valid_email,
    sanitize_subject,
    send_via_google_script,
)

_VALID_HOOK = "https://script.google.com/macros/s/AKfycb1234567890/exec"


def test_config_blocks_non_google_script_webhook_urls() -> None:
    for bad_url in [
        "http://script.google.com/macros/s/abc/exec",
        "https://evil.example.com/macros/s/abc/exec",
        "https://script.google.com/other/path",
    ]:
        with pytest.raises(ValueError, match="GOOGLE_SCRIPT_WEBHOOK_URL"):
            Settings(app_env="development", google_script_webhook_url=bad_url)

    with pytest.raises(ValueError, match="GOOGLE_SCRIPT_WEBHOOK_SECRET"):
        Settings(
            app_env="development",
            email_notifications_enabled=True,
            google_script_webhook_url=_VALID_HOOK,
        )


def test_email_escaping_and_header_injection_protection() -> None:
    assert is_valid_email("owner@example.com") is True
    assert is_valid_email("bad@example.com\r\nBcc:evil@example.com") is False
    assert sanitize_subject("Order\r\nBcc:evil@example.com") == "Order Bcc:evil@example.com"

    rendered = _render_email_html(
        "New Order",
        "<script>alert(1)</script>",
        [("Name", "<img src=x onerror=alert(1)>")],
        "Footer",
    )
    assert "<script>" not in rendered
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in rendered
    assert "&lt;img src=x onerror=alert(1)&gt;" in rendered


@respx.mock
async def test_google_script_disabled_is_noop() -> None:
    cfg = Settings(app_env="development", email_notifications_enabled=False)
    ok = await send_via_google_script(
        cfg,
        to="owner@example.com",
        subject="Test",
        title="Test",
        intro="Hello",
        rows=[],
        footer_note="Note",
    )
    assert ok is False


@respx.mock
async def test_google_script_follows_google_redirect_and_blocks_evil_redirect() -> None:
    cfg = Settings(
        app_env="development",
        email_notifications_enabled=True,
        google_script_webhook_url=_VALID_HOOK,
        google_script_webhook_secret=SecretStr("super-secret-webhook-value-1234"),
    )
    echo_url = "https://script.googleusercontent.com/macros/echo?user_content_key=abc"

    post_route = respx.post(_VALID_HOOK).mock(return_value=httpx.Response(302, headers={"Location": echo_url}))
    get_route = respx.get(echo_url).mock(return_value=httpx.Response(200, json={"ok": True}))

    ok = await send_via_google_script(
        cfg,
        to="owner@example.com",
        subject="New Order HT-ORD-1234",
        title="New Order",
        intro="Order placed",
        rows=[("Order Ref", "HT-ORD-1234")],
        footer_note="Track online",
    )
    assert ok is True
    assert post_route.called
    assert get_route.called
    sent_payload = json.loads(post_route.calls[0].request.content)
    assert sent_payload["secret"] == "super-secret-webhook-value-1234"
    assert sent_payload["to"] == "owner@example.com"

    # Block redirect to untrusted domain (SSRF guard).
    respx.post(_VALID_HOOK).mock(return_value=httpx.Response(302, headers={"Location": "https://evil.example.com/x"}))
    evil_route = respx.get("https://evil.example.com/x").mock(return_value=httpx.Response(200, json={"ok": True}))
    blocked = await send_via_google_script(
        cfg,
        to="owner@example.com",
        subject="Test",
        title="Test",
        intro="Hello",
        rows=[],
        footer_note="Note",
    )
    assert blocked is False
    assert not evil_route.called


async def test_test_email_endpoint_requires_admin() -> None:
    app = create_app(Settings(app_env="development", supabase_url="https://example.supabase.co"))

    async def _override_db() -> AsyncIterator[AsyncMock]:
        yield AsyncMock()

    app.dependency_overrides[get_db_session] = _override_db
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        assert (await client.post("/api/v1/admin/settings/test-email")).status_code == 401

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
        assert (await client.post("/api/v1/admin/settings/test-email")).status_code == 403
