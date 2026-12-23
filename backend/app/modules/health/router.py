"""Minimal public health and readiness endpoints (no secrets or infra details)."""

from typing import Literal

from fastapi import APIRouter, Request, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from app.core.db import DatabaseManager

router = APIRouter(tags=["health"])


class HealthResponse(BaseModel):
    status: Literal["ok"]


class ReadinessChecks(BaseModel):
    database: Literal["ok", "unconfigured", "unavailable"]


class ReadinessResponse(BaseModel):
    status: Literal["ready", "not_ready"]
    checks: ReadinessChecks


@router.get("/health", response_model=HealthResponse, summary="Liveness check")
async def health() -> HealthResponse:
    return HealthResponse(status="ok")


@router.get(
    "/ready",
    response_model=ReadinessResponse,
    responses={status.HTTP_503_SERVICE_UNAVAILABLE: {"model": ReadinessResponse}},
    summary="Readiness check",
)
async def ready(request: Request) -> JSONResponse:
    db_manager: DatabaseManager = request.app.state.db_manager
    db_state = await db_manager.check_readiness()
    is_ready = db_state == "ok"
    payload = ReadinessResponse(
        status="ready" if is_ready else "not_ready",
        checks=ReadinessChecks(database=db_state),
    )
    return JSONResponse(
        status_code=status.HTTP_200_OK if is_ready else status.HTTP_503_SERVICE_UNAVAILABLE,
        content=payload.model_dump(),
    )
