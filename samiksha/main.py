"""FastAPI application entrypoint for Samiksha."""

import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from samiksha.api.audits import router as audits_router
from samiksha.api.bundles import router as bundles_router
from samiksha.api.evidence import router as evidence_router
from samiksha.api.executions import router as executions_router
from samiksha.api.generator import router as generator_router
from samiksha.api.health import router as health_router
from samiksha.api.metrics import router as metrics_router
from samiksha.api.providers import router as providers_router
from samiksha.api.suites import router as suites_router
from samiksha.api.verification import router as verification_router
from samiksha.config import get_settings
from samiksha.db import SessionLocal, init_db
from samiksha.errors import SamikshaError
from samiksha.logging_config import configure_logging
from samiksha.services.audit_service import ensure_default_providers

logger = logging.getLogger("samiksha.main")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    settings.ensure_runtime_dirs()
    configure_logging(
        log_level=settings.log_level,
        log_dir=settings.log_dir,
        secrets=[settings.gemini_api_key.get_secret_value()],
    )
    init_db()
    with SessionLocal() as db:
        ensure_default_providers(db)
    logger.info("Samiksha backend initialized (env=%s, version=%s)", settings.app_env, settings.app_version)
    yield
    logger.info("Samiksha backend shutting down")


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="Samiksha API",
        description="Reproducible Adversarial Stress-Testing and Grounded Verification for Equitable GenAI",
        version=settings.app_version,
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def log_requests(request: Request, call_next):
        start = time.perf_counter()
        response = await call_next(request)
        elapsed_ms = (time.perf_counter() - start) * 1000
        # Intentionally log path only (not query string) to avoid leaking tokens
        logger.info("%s %s -> %s (%.1f ms)", request.method, request.url.path, response.status_code, elapsed_ms)
        return response

    @app.exception_handler(SamikshaError)
    async def samiksha_error_handler(_request: Request, exc: SamikshaError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content=exc.to_dict())

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(_request: Request, exc: RequestValidationError) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={
                "error": {
                    "code": "VALIDATION_ERROR",
                    "message": "Request validation failed.",
                    "detail": {"errors": exc.errors()},
                }
            },
        )

    @app.exception_handler(Exception)
    async def unhandled_error_handler(_request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled server error: %s", type(exc).__name__)
        return JSONResponse(
            status_code=500,
            content={
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": "An unexpected internal error occurred.",
                    "detail": {},
                }
            },
        )

    app.include_router(health_router)
    app.include_router(providers_router)
    app.include_router(suites_router)
    app.include_router(generator_router)
    app.include_router(evidence_router)
    app.include_router(audits_router)
    app.include_router(executions_router)
    app.include_router(bundles_router)
    app.include_router(verification_router)
    app.include_router(metrics_router)

    @app.get("/", tags=["Root"])
    def root() -> dict:
        return {
            "app": settings.app_name,
            "version": settings.app_version,
            "docs": "/docs",
            "health": "/api/v1/health",
        }

    return app


app = create_app()
