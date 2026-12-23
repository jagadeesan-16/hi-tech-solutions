"""Unit tests for the read-only Phase 1 DB check CLI script."""

from pydantic import SecretStr

from app.core.config import Settings
from app.scripts.check_db import format_result, run_db_check


async def test_check_db_reports_unconfigured_without_database_url() -> None:
    settings = Settings(app_env="development", database_url=None)
    result = await run_db_check(settings)
    assert result.ok is False
    assert result.database_status == "unconfigured"
    assert result.env == "development"
    assert "DATABASE_URL" in result.detail
    text = format_result(result)
    assert "unconfigured" in text


async def test_check_db_never_leaks_dsn_on_failure() -> None:
    secret_password = "super_secret_password_999"
    settings = Settings(
        app_env="development",
        database_url=SecretStr(
            f"postgresql+psycopg://app_user:{secret_password}@invalid.example.invalid:5432/postgres?sslmode=require"
        ),
        db_connect_timeout_seconds=1,
    )
    result = await run_db_check(settings)
    assert result.ok is False
    assert result.database_status == "error"
    assert secret_password not in result.detail
    assert "invalid.example.invalid" not in result.detail
    assert secret_password not in format_result(result)
