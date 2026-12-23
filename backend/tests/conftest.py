"""Shared pytest fixtures for backend unit tests."""

from collections.abc import AsyncIterator, Iterator

import httpx
import pytest

from app.core.config import Settings, get_settings
from app.main import create_app


@pytest.fixture(autouse=True)
def isolate_settings_from_local_env(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Ensure unit tests never read a developer's real backend/.env file."""
    monkeypatch.setitem(Settings.model_config, "env_file", None)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def test_settings() -> Settings:
    return Settings(
        app_env="development",
        allowed_origins="http://localhost:5173",
        database_url=None,
        supabase_url="https://example-project.supabase.co",
        ai_enabled=False,
        log_level="WARNING",
    )


@pytest.fixture
async def async_client(test_settings: Settings) -> AsyncIterator[httpx.AsyncClient]:
    app = create_app(test_settings)
    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client
