"""SQLAlchemy 2.x async database setup and connectivity helpers."""

import asyncio
import logging
from collections.abc import AsyncIterator
from typing import Literal

from sqlalchemy import MetaData, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.core.config import Settings

logger = logging.getLogger(__name__)

# Deterministic constraint naming for clean Alembic autogenerate diffs.
NAMING_CONVENTION: dict[str, str] = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    """Declarative base for all application-owned PostgreSQL tables."""

    metadata = MetaData(naming_convention=NAMING_CONVENTION)


class DatabaseManager:
    """Manages lazy SQLAlchemy async engine lifecycle."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._engine: AsyncEngine | None = None
        self._session_factory: async_sessionmaker[AsyncSession] | None = None

    @property
    def is_configured(self) -> bool:
        return self._settings.database_url is not None

    def get_engine(self) -> AsyncEngine:
        if self._engine is None:
            if self._settings.database_url is None:
                raise RuntimeError("DATABASE_URL is not configured.")
            self._engine = create_async_engine(
                self._settings.database_url.get_secret_value(),
                pool_pre_ping=True,
                pool_size=self._settings.db_pool_size,
                max_overflow=self._settings.db_max_overflow,
                connect_args={"connect_timeout": self._settings.db_connect_timeout_seconds},
            )
            self._session_factory = async_sessionmaker(
                bind=self._engine,
                class_=AsyncSession,
                expire_on_commit=False,
                autoflush=False,
            )
        return self._engine

    async def session(self) -> AsyncIterator[AsyncSession]:
        self.get_engine()
        assert self._session_factory is not None
        async with self._session_factory() as db_session:
            yield db_session

    async def check_readiness(self) -> Literal["ok", "unconfigured", "unavailable"]:
        if not self.is_configured:
            return "unconfigured"
        try:
            engine = self.get_engine()
            async with asyncio.timeout(self._settings.db_connect_timeout_seconds + 2):
                async with engine.connect() as conn:
                    await conn.execute(text("SELECT 1"))
            return "ok"
        except Exception:
            logger.warning("Database readiness check failed", exc_info=False)
            return "unavailable"

    async def dispose(self) -> None:
        if self._engine is not None:
            await self._engine.dispose()
            self._engine = None
            self._session_factory = None
