"""Read-only Phase 1 connectivity check for hosted Supabase PostgreSQL.

Usage:
    cd backend
    .venv\\Scripts\\python.exe -m app.scripts.check_db

Never prints DATABASE_URL, passwords, or secrets. Performs read-only queries only.
"""

import asyncio
import selectors
import sys
from dataclasses import dataclass

from sqlalchemy import text

from app.core.config import Settings, get_settings
from app.core.db import DatabaseManager


@dataclass(frozen=True, slots=True)
class DbCheckResult:
    ok: bool
    env: str
    database_status: str
    pgvector_enabled: bool | None
    postgres_version: str | None
    detail: str


async def run_db_check(settings: Settings) -> DbCheckResult:
    """Run read-only SELECT 1, version, and pgvector extension checks."""
    if settings.database_url is None:
        return DbCheckResult(
            ok=False,
            env=settings.app_env,
            database_status="unconfigured",
            pgvector_enabled=None,
            postgres_version=None,
            detail="DATABASE_URL is not set. Copy backend/.env.example to backend/.env and configure DEV credentials.",
        )

    manager = DatabaseManager(settings)
    try:
        engine = manager.get_engine()
        async with asyncio.timeout(settings.db_connect_timeout_seconds + 3):
            async with engine.connect() as conn:
                ping = await conn.execute(text("SELECT 1"))
                if ping.scalar_one() != 1:
                    return DbCheckResult(
                        ok=False,
                        env=settings.app_env,
                        database_status="unexpected_response",
                        pgvector_enabled=None,
                        postgres_version=None,
                        detail="SELECT 1 did not return expected result.",
                    )
                version_row = await conn.execute(text("SHOW server_version"))
                pg_version = str(version_row.scalar_one())

                ext_row = await conn.execute(
                    text("SELECT EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'vector')")
                )
                pgvector_enabled = bool(ext_row.scalar_one())

        return DbCheckResult(
            ok=True,
            env=settings.app_env,
            database_status="connected",
            pgvector_enabled=pgvector_enabled,
            postgres_version=pg_version,
            detail="Read-only database check succeeded.",
        )
    except Exception as exc:
        # Emit exception class name only; never dump DSN, password, or driver internals.
        return DbCheckResult(
            ok=False,
            env=settings.app_env,
            database_status="error",
            pgvector_enabled=None,
            postgres_version=None,
            detail=f"Database connection failed ({type(exc).__name__}). Verify host, pooler port, TLS, and encoding.",
        )
    finally:
        await manager.dispose()


def format_result(result: DbCheckResult) -> str:
    lines = [
        f"Environment: {result.env}",
        f"Database:    {result.database_status}",
    ]
    if result.postgres_version is not None:
        lines.append(f"PostgreSQL:  {result.postgres_version}")
    if result.pgvector_enabled is not None:
        lines.append(f"pgvector:    {'enabled' if result.pgvector_enabled else 'not enabled yet'}")
    lines.append(f"Detail:      {result.detail}")
    return "\n".join(lines)


def main() -> int:
    if sys.platform == "win32":
        result = asyncio.run(
            run_db_check(get_settings()),
            loop_factory=lambda: asyncio.SelectorEventLoop(selectors.SelectSelector()),
        )
    else:
        result = asyncio.run(run_db_check(get_settings()))
    print(format_result(result))
    return 0 if result.ok else 1


if __name__ == "__main__":
    sys.exit(main())
