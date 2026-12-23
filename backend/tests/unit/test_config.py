"""Unit tests for Settings validation and security invariants."""

import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_derives_supabase_issuer_and_jwks_url() -> None:
    settings = Settings(supabase_url="https://abc123.supabase.co/")
    assert settings.supabase_jwt_issuer == "https://abc123.supabase.co/auth/v1"
    assert settings.supabase_jwks_url == "https://abc123.supabase.co/auth/v1/.well-known/jwks.json"
    assert settings.ai_enabled is False


def test_rejects_wildcard_cors_origin() -> None:
    with pytest.raises(ValidationError, match="wildcard"):
        Settings(allowed_origins="*")


def test_rejects_http_origin_in_production() -> None:
    with pytest.raises(ValidationError, match="https://"):
        Settings(app_env="production", allowed_origins="http://example.com")


def test_rejects_invalid_database_driver_scheme() -> None:
    with pytest.raises(ValidationError, match=r"postgresql\+psycopg://"):
        Settings(database_url="postgres://user:pass@localhost:5432/db")


def test_rejects_ai_enabled_without_model() -> None:
    with pytest.raises(ValidationError, match="LLM_MODEL"):
        Settings(ai_enabled=True, llm_model=None)


def test_empty_secret_strings_normalized_to_none() -> None:
    settings = Settings(database_url="", supabase_secret_key="   ", llm_api_key="")
    assert settings.database_url is None
    assert settings.supabase_secret_key is None
    assert settings.llm_api_key is None
