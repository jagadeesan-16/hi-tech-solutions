"""Local CLI script to bootstrap a pre-created Supabase Auth user as ADMIN/STAFF.

Usage (from backend/):
    .venv\\Scripts\\python.exe -m app.scripts.grant_admin ^
        --user-id <SUPABASE_AUTH_USER_UUID> ^
        --email admin@example.com ^
        --name "Owner Name" ^
        --role ADMIN

Never exposes an HTTP self-promotion endpoint. Never prints secrets or DSN.
"""

import argparse
import asyncio
import selectors
import sys
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.core.db import DatabaseManager
from app.modules.auth.models import AppRole, Profile, UserRole
from app.modules.auth.service import record_audit_log


async def grant_role_cli(*, user_id: UUID, email: str, full_name: str | None, role: AppRole) -> str:
    settings = get_settings()
    if settings.database_url is None:
        raise RuntimeError("DATABASE_URL is not configured.")

    manager = DatabaseManager(settings)
    try:
        async for session in manager.session():
            stmt = select(Profile).options(selectinload(Profile.roles)).where(Profile.id == user_id)
            profile = (await session.execute(stmt)).scalar_one_or_none()

            if profile is None:
                profile = Profile(
                    id=user_id,
                    email=email.strip().lower(),
                    full_name=full_name.strip() if full_name else None,
                    is_active=True,
                )
                session.add(profile)
                await session.flush()
                existing: set[str] = set()
            else:
                roles_stmt = select(UserRole.role).where(UserRole.user_id == profile.id)
                existing = set((await session.execute(roles_stmt)).scalars().all())

            if role.value in existing:
                return f"No change: {profile.email} already has role {role.value}."

            session.add(UserRole(user_id=profile.id, role=role.value, assigned_by=None))
            record_audit_log(
                session,
                actor_id=None,
                action="role.bootstrap_assigned",
                entity_type="user_role",
                entity_id=str(profile.id),
                summary=f"CLI granted {role.value} to {profile.email}",
                metadata={"role": role.value, "source": "cli_bootstrap"},
            )
            await session.commit()
            return f"Granted {role.value} to {profile.email} ({profile.id})."
        return "No database session available."
    finally:
        await manager.dispose()


def main() -> int:
    parser = argparse.ArgumentParser(description="Grant ADMIN or STAFF role to a pre-created Supabase Auth user.")
    parser.add_argument("--user-id", required=True, help="Supabase Auth User UUID (from Dashboard -> Auth -> Users)")
    parser.add_argument("--email", required=True, help="Email matching the Supabase Auth user")
    parser.add_argument("--name", default=None, help="Optional display name")
    parser.add_argument("--role", default="ADMIN", choices=[r.value for r in AppRole])
    args = parser.parse_args()

    coro = grant_role_cli(
        user_id=UUID(args.user_id),
        email=args.email,
        full_name=args.name,
        role=AppRole(args.role),
    )
    if sys.platform == "win32":
        msg = asyncio.run(coro, loop_factory=lambda: asyncio.SelectorEventLoop(selectors.SelectSelector()))
    else:
        msg = asyncio.run(coro)
    print(msg)
    return 0


if __name__ == "__main__":
    sys.exit(main())
