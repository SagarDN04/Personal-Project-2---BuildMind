"""FastAPI application factory for BuildMind (/api/v1)."""

from __future__ import annotations

import logging
from uuid import uuid4

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint

from buildmind.config import (
    BuildMindError,
    Settings,
    configure_logging,
    get_settings,
    request_id_var,
)
from buildmind.routers import (
    catalog,
    commands,
    estimation,
    exports,
    geometry,
    health,
    previews,
    projects,
    scheduling,
)

logger = logging.getLogger("buildmind.api")


class RequestContextMiddleware(BaseHTTPMiddleware):
    def __init__(self, app: object, *, max_request_bytes: int = 2_097_152) -> None:
        super().__init__(app)  # type: ignore[arg-type]
        self.max_request_bytes = max_request_bytes

    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        req_id = request.headers.get("X-Request-ID") or str(uuid4())
        token = request_id_var.set(req_id)

        content_length = request.headers.get("content-length")
        if content_length is not None:
            try:
                if int(content_length) > self.max_request_bytes:
                    request_id_var.reset(token)
                    return JSONResponse(
                        status_code=413,
                        content={
                            "error": {
                                "code": "PAYLOAD_TOO_LARGE",
                                "message": "Request body exceeds maximum allowed size.",
                                "requestId": req_id,
                                "details": {"maxBytes": self.max_request_bytes},
                            }
                        },
                        headers={"X-Request-ID": req_id},
                    )
            except ValueError:
                pass

        try:
            response = await call_next(request)
            response.headers["X-Request-ID"] = req_id
            return response
        finally:
            request_id_var.reset(token)


def create_app(settings_override: Settings | None = None) -> FastAPI:
    settings = settings_override or get_settings()
    configure_logging(debug=settings.app_debug)

    app = FastAPI(
        title="BuildMind API",
        version="0.1.0-phase0",
        description="Canonical BIM project model, centralized command bus, and preview API.",
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/api/v1/openapi.json",
    )

    app.add_middleware(
        RequestContextMiddleware, max_request_bytes=settings.max_request_bytes
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            settings.frontend_url,
            "http://127.0.0.1:5173",
            "http://localhost:5173",
        ],
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization", "X-Request-ID"],
    )

    @app.exception_handler(BuildMindError)
    async def handle_buildmind_error(_: Request, exc: BuildMindError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": {
                    "code": exc.code,
                    "message": exc.message,
                    "requestId": request_id_var.get(),
                    "details": exc.details,
                }
            },
        )

    @app.exception_handler(RequestValidationError)
    async def handle_request_validation_error(
        _: Request, exc: RequestValidationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={
                "error": {
                    "code": "REQUEST_VALIDATION_ERROR",
                    "message": "Request schema validation failed.",
                    "requestId": request_id_var.get(),
                    "details": {"errors": exc.errors()},
                }
            },
        )

    @app.exception_handler(OperationalError)
    async def handle_db_operational_error(
        _: Request, exc: OperationalError
    ) -> JSONResponse:
        logger.error("Database operational error: %s", type(exc).__name__)
        return JSONResponse(
            status_code=503,
            content={
                "error": {
                    "code": "DATABASE_UNAVAILABLE",
                    "message": (
                        "Database connection failed. Ensure PostgreSQL is running "
                        "and migrations are applied."
                    ),
                    "requestId": request_id_var.get(),
                    "details": {},
                }
            },
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(_: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled exception: %s", type(exc).__name__)
        return JSONResponse(
            status_code=500,
            content={
                "error": {
                    "code": "INTERNAL_SERVER_ERROR",
                    "message": "An unexpected internal error occurred.",
                    "requestId": request_id_var.get(),
                    "details": {},
                }
            },
        )

    api_v1 = "/api/v1"
    app.include_router(health.router, prefix=api_v1)
    app.include_router(projects.router, prefix=api_v1)
    app.include_router(commands.router, prefix=api_v1)
    app.include_router(previews.router, prefix=api_v1)
    app.include_router(geometry.router, prefix=api_v1)
    app.include_router(catalog.router, prefix=api_v1)
    app.include_router(estimation.router, prefix=api_v1)
    app.include_router(exports.router, prefix=api_v1)
    app.include_router(scheduling.router, prefix=api_v1)
    return app


app = create_app()
