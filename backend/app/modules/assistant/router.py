"""ADMIN-only internal assistant and editable knowledge base endpoints."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import request_id_ctx
from app.modules.assistant.models import KnowledgeDocument
from app.modules.assistant.schemas import (
    AssistantQueryRequest,
    AssistantResponse,
    KnowledgeCreateRequest,
    KnowledgeDocumentResponse,
    KnowledgeUpdateRequest,
)
from app.modules.assistant.service import (
    answer_admin_query,
    create_knowledge_doc,
    delete_knowledge_doc,
    list_knowledge_docs,
    update_knowledge_doc,
)
from app.modules.auth.deps import get_db_session, require_admin
from app.modules.auth.service import AuthorizedUser

assistant_router = APIRouter(prefix="/admin/assistant", tags=["admin-assistant"])


def _to_doc(doc: KnowledgeDocument) -> KnowledgeDocumentResponse:
    return KnowledgeDocumentResponse(
        id=doc.id,
        title=doc.title,
        category=doc.category,
        content=doc.content,
        tags=doc.tags,
        is_published=doc.is_published,
        created_at=doc.created_at,
        updated_at=doc.updated_at,
    )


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


@assistant_router.get(
    "/knowledge",
    response_model=list[KnowledgeDocumentResponse],
    summary="List internal knowledge documents (ADMIN only)",
)
async def get_knowledge_docs(
    _admin: Annotated[AuthorizedUser, Depends(require_admin)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> list[KnowledgeDocumentResponse]:
    return [_to_doc(d) for d in await list_knowledge_docs(session)]


@assistant_router.post(
    "/knowledge",
    response_model=KnowledgeDocumentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create internal knowledge document (ADMIN only)",
)
async def add_knowledge_doc(
    payload: KnowledgeCreateRequest,
    admin: Annotated[AuthorizedUser, Depends(require_admin)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> KnowledgeDocumentResponse:
    doc = await create_knowledge_doc(
        session,
        payload=payload,
        actor_id=admin.user_id,
        request_id=request_id_ctx.get(),
    )
    return _to_doc(doc)


@assistant_router.patch(
    "/knowledge/{doc_id}",
    response_model=KnowledgeDocumentResponse,
    summary="Update internal knowledge document (ADMIN only)",
)
async def edit_knowledge_doc(
    doc_id: UUID,
    payload: KnowledgeUpdateRequest,
    admin: Annotated[AuthorizedUser, Depends(require_admin)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> KnowledgeDocumentResponse:
    doc = await update_knowledge_doc(
        session,
        doc_id=doc_id,
        payload=payload,
        actor_id=admin.user_id,
        request_id=request_id_ctx.get(),
    )
    return _to_doc(doc)


@assistant_router.delete(
    "/knowledge/{doc_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete internal knowledge document (ADMIN only)",
)
async def remove_knowledge_doc(
    doc_id: UUID,
    admin: Annotated[AuthorizedUser, Depends(require_admin)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> None:
    await delete_knowledge_doc(
        session,
        doc_id=doc_id,
        actor_id=admin.user_id,
        request_id=request_id_ctx.get(),
    )
