"""ADMIN-only internal assistant endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.assistant.schemas import AssistantQueryRequest, AssistantResponse
from app.modules.assistant.service import answer_admin_query
from app.modules.auth.deps import get_db_session, require_admin
from app.modules.auth.service import AuthorizedUser

assistant_router = APIRouter(prefix="/admin/assistant", tags=["admin-assistant"])


@assistant_router.get(
    "/overview",
    response_model=AssistantResponse,
    summary="Live internal summary report (ADMIN only, no external API)",
)
async def assistant_overview(
    _admin: Annotated[AuthorizedUser, Depends(require_admin)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> AssistantResponse:
    return await answer_admin_query(session, "summary")


@assistant_router.post(
    "/query",
    response_model=AssistantResponse,
    summary="Ask the built-in internal assistant (ADMIN only, no external API)",
)
async def assistant_query(
    payload: AssistantQueryRequest,
    _admin: Annotated[AuthorizedUser, Depends(require_admin)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> AssistantResponse:
    return await answer_admin_query(session, payload.message)
