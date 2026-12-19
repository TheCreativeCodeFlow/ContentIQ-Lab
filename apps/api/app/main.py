from __future__ import annotations

import time
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import (
    analysis,
    cohorts,
    edits,
    experiments,
    hooks,
    planner_reports,
    projects,
    publications,
    system,
    time_logs,
    transcription,
)
from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.core.logging import configure_logging
from app.core.security import validate_host_and_origin


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    settings.resolve_path(settings.DATA_DIR).mkdir(parents=True, exist_ok=True)
    settings.resolve_path(settings.MEDIA_STORAGE_DIR).mkdir(parents=True, exist_ok=True)
    settings.resolve_path(settings.DERIVED_CACHE_DIR).mkdir(parents=True, exist_ok=True)
    configure_logging(settings.resolve_path(settings.LOG_DIR))
    yield


def create_app(settings_override: Settings | None = None) -> FastAPI:
    settings = settings_override or get_settings()
    logger = configure_logging(settings.resolve_path(settings.LOG_DIR))

    app = FastAPI(
        title="ContentIQ Lab Local API",
        version="1.0.0",
        description="Local-first creator analytics & pre-publish quality workbench (Sprint 1).",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins_list,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "X-Confirm-Delete", "Idempotency-Key"],
    )

    @app.middleware("http")
    async def loopback_security_and_logging(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        req_id = f"req_{uuid.uuid4().hex[:12]}"
        request.state.request_id = req_id

        blocked = validate_host_and_origin(
            request,
            allowed_hosts=settings.allowed_hosts_list,
            allowed_origins=settings.allowed_origins_list,
        )
        if blocked is not None:
            logger.warning(
                "Blocked request by loopback guard",
                extra={
                    "request_id": req_id,
                    "method": request.method,
                    "path": request.url.path,
                    "status_code": blocked.status_code,
                },
            )
            return blocked

        start = time.perf_counter()
        response = await call_next(request)
        elapsed_ms = int((time.perf_counter() - start) * 1000)
        response.headers["X-Request-Id"] = req_id
        logger.info(
            "HTTP request handled",
            extra={
                "request_id": req_id,
                "method": request.method,
                "path": request.url.path,
                "status_code": response.status_code,
                "duration_ms": elapsed_ms,
            },
        )
        return response

    @app.exception_handler(AppError)
    async def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
        req_id = getattr(request.state, "request_id", None)
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": {
                    "code": exc.code,
                    "message": exc.message,
                    "request_id": req_id,
                    "details": exc.details,
                }
            },
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        req_id = getattr(request.state, "request_id", None)
        details = [
            {"loc": list(err.get("loc", [])), "msg": err.get("msg"), "type": err.get("type")}
            for err in exc.errors()
        ]
        return JSONResponse(
            status_code=422,
            content={
                "error": {
                    "code": "VALIDATION_ERROR",
                    "message": "Request validation failed.",
                    "request_id": req_id,
                    "details": details,
                }
            },
        )

    app.include_router(system.router, prefix="/api/v1")
    app.include_router(projects.router, prefix="/api/v1")
    app.include_router(edits.router, prefix="/api/v1")
    app.include_router(time_logs.router, prefix="/api/v1")
    app.include_router(analysis.router, prefix="/api/v1")
    app.include_router(transcription.router, prefix="/api/v1")
    app.include_router(hooks.router, prefix="/api/v1")
    app.include_router(publications.router, prefix="/api/v1")
    app.include_router(cohorts.router, prefix="/api/v1")
    app.include_router(experiments.router, prefix="/api/v1")
    app.include_router(planner_reports.router, prefix="/api/v1")
    return app


app = create_app()
