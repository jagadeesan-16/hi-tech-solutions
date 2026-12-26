"""HI-Tech Solutions FastAPI application factory and ASGI entrypoint."""

import logging
import re
import time
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import Settings, get_settings
from app.core.db import DatabaseManager
from app.core.errors import ErrorCode, error_response, register_exception_handlers
from app.core.logging import configure_logging, request_id_ctx
from app.core.rate_limit import (
    SlidingWindowRateLimiter,
    classify_rate_limit,
    get_client_ip,
    rate_limit_response,
)
from app.core.security import SupabaseJWTVerifier
from app.modules.assistant.router import assistant_router
from app.modules.auth.router import admin_router, auth_router
from app.modules.catalog.router import admin_catalog_router, catalog_router
from app.modules.health.router import router as health_router
from app.modules.reports.router import reports_router
from app.modules.services.router import services_router, staff_services_router
from app.modules.settings.router import admin_settings_router, public_settings_router

logger = logging.getLogger(__name__)

_SAFE_REQUEST_ID = re.compile(r"^[A-Za-z0-9._-]{1,64}$")


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure the HI-Tech Solutions FastAPI application."""
    cfg = settings or get_settings()
    configure_logging(cfg.log_level)

    db_manager = DatabaseManager(cfg)
    jwt_verifier = SupabaseJWTVerifier(cfg)
    rate_limiter = SlidingWindowRateLimiter()

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        logger.info("Starting HI-Tech Solutions API", extra={"env": cfg.app_env, "aiEnabled": cfg.ai_enabled})
        try:
            yield
        finally:
            await db_manager.dispose()
            logger.info("Stopped HI-Tech Solutions API")

    app = FastAPI(
        title=cfg.app_name,
        version="0.1.0",
        docs_url=None if cfg.is_production else "/docs",
        redoc_url=None if cfg.is_production else "/redoc",
        openapi_url=None if cfg.is_production else "/openapi.json",
        lifespan=lifespan,
    )

    app.state.settings = cfg
    app.state.db_manager = db_manager
    app.state.jwt_verifier = jwt_verifier
    app.state.rate_limiter = rate_limiter

    register_exception_handlers(app)

    # Strict CORS allowlist (never wildcard).
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID", "Idempotency-Key"],
        expose_headers=["X-Request-ID"],
    )

    @app.middleware("http")
    async def request_context_and_security_headers(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        raw_req_id = request.headers.get("X-Request-ID", "")
        request_id = raw_req_id if _SAFE_REQUEST_ID.match(raw_req_id) else str(uuid.uuid4())
        token = request_id_ctx.set(request_id)
        started = time.perf_counter()

        try:
            rule = classify_rate_limit(request.method, request.url.path)
            if rule is not None:
                bucket_name, max_per_min = rule
                client_ip = get_client_ip(request)
                allowed, retry_after = rate_limiter.check(f"{bucket_name}:{client_ip}", limit=max_per_min)
                if not allowed:
                    limited = rate_limit_response(retry_after=retry_after, request_id=request_id)
                    limited.headers["X-Content-Type-Options"] = "nosniff"
                    return limited

            content_length = request.headers.get("content-length")
            if content_length is not None:
                try:
                    # Allow up to 6 MB specifically on multipart image upload routes; 1 MB everywhere else.
                    limit_bytes = 6_291_456 if request.url.path.endswith("/images") else cfg.max_request_body_bytes
                    if int(content_length) > limit_bytes:
                        resp: Response = error_response(
                            code=ErrorCode.PAYLOAD_TOO_LARGE,
                            message="Request body exceeds the allowed limit.",
                            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                        )
                        resp.headers["X-Request-ID"] = request_id
                        return resp
                except ValueError:
                    pass

            response = await call_next(request)
            response.headers["X-Request-ID"] = request_id
            response.headers["X-Content-Type-Options"] = "nosniff"
            response.headers["X-Frame-Options"] = "DENY"
            response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
            response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
            if request.url.path.startswith("/api/") and "cache-control" not in response.headers:
                response.headers["Cache-Control"] = "no-store"
            if cfg.app_env in {"uat", "production"}:
                response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"

            duration_ms = round((time.perf_counter() - started) * 1000, 2)
            logger.info(
                "HTTP request completed",
                extra={
                    "method": request.method,
                    "path": request.url.path,
                    "statusCode": response.status_code,
                    "durationMs": duration_ms,
                },
            )
            return response
        finally:
            request_id_ctx.reset(token)

    api_v1 = APIRouter(prefix="/api/v1")
    api_v1.include_router(health_router)
    api_v1.include_router(auth_router)
    api_v1.include_router(admin_router)
    api_v1.include_router(catalog_router)
    api_v1.include_router(admin_catalog_router)
    api_v1.include_router(services_router)
    api_v1.include_router(staff_services_router)
    api_v1.include_router(assistant_router)
    api_v1.include_router(reports_router)
    api_v1.include_router(public_settings_router)
    api_v1.include_router(admin_settings_router)
    app.include_router(api_v1)

    return app


app = create_app()
