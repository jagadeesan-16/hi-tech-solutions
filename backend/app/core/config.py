"""Validated application configuration loaded from environment variables."""

from functools import lru_cache
from typing import Literal
from urllib.parse import urlparse

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

AppEnv = Literal["development", "uat", "production"]


class Settings(BaseSettings):
    """Server-side configuration. Unused credentials stay optional at startup."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "HI-Tech Solutions API"
    app_env: AppEnv = "development"
    app_url: str = "http://localhost:5173"
    api_url: str = "http://localhost:8000"
    allowed_origins: str = "http://localhost:5173"

    # Database (hosted Supabase PostgreSQL via psycopg 3)
    database_url: SecretStr | None = None
    db_connect_timeout_seconds: int = Field(default=5, ge=1, le=30)
    db_pool_size: int = Field(default=5, ge=1, le=50)
    db_max_overflow: int = Field(default=5, ge=0, le=50)

    # Supabase Auth JWT/JWKS verification
    supabase_url: str | None = None
    supabase_jwks_url: str | None = None
    supabase_jwt_issuer: str | None = None
    supabase_jwt_audience: str = "authenticated"
    supabase_secret_key: SecretStr | None = None
    jwks_cache_ttl_seconds: int = Field(default=300, ge=30, le=3600)
    jwks_min_refresh_interval_seconds: int = Field(default=15, ge=1, le=300)

    # Storage & external limits
    storage_backend: Literal["local", "supabase"] = "local"
    storage_bucket_products: str = "product-images"
    storage_bucket_private: str = "private-documents"
    request_timeout_seconds: float = Field(default=15.0, ge=1.0, le=120.0)
    max_request_body_bytes: int = Field(default=1_048_576, ge=1024, le=20_971_520)

    # Free email notifications (Google Apps Script Web App — ₹0/month)
    email_notifications_enabled: bool = False
    google_script_webhook_url: str | None = None
    google_script_webhook_secret: SecretStr | None = None
    notification_owner_email: str | None = None

    # AI assistant (disabled by default until Phase 6 eval & safety gates pass)
    ai_enabled: bool = False
    llm_model: str | None = None
    llm_api_key: SecretStr | None = None
    embedding_model: str | None = None
    ai_daily_token_limit: int = Field(default=0, ge=0)
    langsmith_tracing: bool = False
    langsmith_api_key: SecretStr | None = None

    # Logging
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    @field_validator(
        "database_url",
        "supabase_secret_key",
        "google_script_webhook_secret",
        "llm_api_key",
        "langsmith_api_key",
        mode="before",
    )
    @classmethod
    def empty_str_to_none(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @field_validator(
        "supabase_url",
        "supabase_jwks_url",
        "supabase_jwt_issuer",
        "google_script_webhook_url",
        "notification_owner_email",
        "llm_model",
        "embedding_model",
        mode="before",
    )
    @classmethod
    def strip_empty_optional_str(cls, value: object) -> object:
        if isinstance(value, str):
            stripped = value.strip()
            return stripped or None
        return value

    @model_validator(mode="after")
    def validate_security_invariants(self) -> "Settings":
        # Reject wildcard CORS origins in all environments (explicit allowlist required)
        origins = self.cors_origins
        if "*" in origins:
            raise ValueError("ALLOWED_ORIGINS must not contain wildcard '*'.")
        for origin in origins:
            parsed = urlparse(origin)
            if parsed.scheme not in {"http", "https"} or not parsed.netloc:
                raise ValueError(f"Invalid origin in ALLOWED_ORIGINS: {origin!r}")
            if self.app_env in {"uat", "production"} and parsed.scheme != "https":
                raise ValueError("ALLOWED_ORIGINS must use https:// in uat and production.")

        # Validate database driver prefix when provided
        if self.database_url is not None:
            raw_db_url = self.database_url.get_secret_value()
            if not raw_db_url.startswith("postgresql+psycopg://"):
                raise ValueError("DATABASE_URL must use the 'postgresql+psycopg://' scheme.")

        # Derive standard Supabase Auth issuer/JWKS URLs when only SUPABASE_URL is set
        if self.supabase_url is not None:
            base = self.supabase_url.rstrip("/")
            if self.supabase_jwt_issuer is None:
                self.supabase_jwt_issuer = f"{base}/auth/v1"
            if self.supabase_jwks_url is None:
                self.supabase_jwks_url = f"{base}/auth/v1/.well-known/jwks.json"

        # Require Supabase URL & secret key when Supabase Storage backend is selected
        if self.storage_backend == "supabase" and (not self.supabase_url or self.supabase_secret_key is None):
            raise ValueError("SUPABASE_URL and SUPABASE_SECRET_KEY are required when STORAGE_BACKEND=supabase.")

        # Validate Google Apps Script webhook URL (strict SSRF protection)
        if self.google_script_webhook_url is not None:
            parsed_hook = urlparse(self.google_script_webhook_url)
            if (
                parsed_hook.scheme != "https"
                or parsed_hook.netloc != "script.google.com"
                or not parsed_hook.path.startswith("/macros/s/")
                or not parsed_hook.path.endswith("/exec")
            ):
                raise ValueError(
                    "GOOGLE_SCRIPT_WEBHOOK_URL must be an https://script.google.com/macros/s/.../exec URL."
                )

        if self.email_notifications_enabled and (
            not self.google_script_webhook_url or self.google_script_webhook_secret is None
        ):
            raise ValueError(
                "GOOGLE_SCRIPT_WEBHOOK_URL and GOOGLE_SCRIPT_WEBHOOK_SECRET are required "
                "when EMAIL_NOTIFICATIONS_ENABLED=true."
            )

        # Prevent enabling AI without model configuration
        if self.ai_enabled and not self.llm_model:
            raise ValueError("LLM_MODEL must be configured when AI_ENABLED=true.")

        return self

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip().rstrip("/") for origin in self.allowed_origins.split(",") if origin.strip()]

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def is_development(self) -> bool:
        return self.app_env == "development"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached process settings."""
    return Settings()
