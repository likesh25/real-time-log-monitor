"""FastAPI application factory for the real-time log monitoring backend."""

from __future__ import annotations

import asyncio
import time
from contextlib import asynccontextmanager
from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import SQLAlchemyError

from app.api import alerts, configuration, logs, notifications, stats, system, websocket
from app.config import Settings, get_settings
from app.database import Database
from app.logging_config import configure_logging, get_logger, request_id_var
from app.notification_settings import build_notification_settings_store
from app.processor.alert_service import AlertService
from app.processor.detector import AnomalyDetector
from app.processor.slack_notifier import SlackNotifier
from app.realtime import ConnectionManager
from app.repository import (
    config_row_to_detector,
    load_detection_config,
    recent_log_samples,
)
from app.schemas import LogEntry  # re-exported for backward compatibility

PROJECT_ROOT = Path(__file__).resolve().parent.parent
logger = get_logger(__name__)
request_logger = get_logger("app.request")


def create_app(settings_override: Settings | None = None) -> FastAPI:
    settings = settings_override or get_settings()
    configure_logging(settings.log_level, settings.log_format)

    database = Database(settings.database_url)
    detector = AnomalyDetector()
    alert_service = AlertService(detector)
    notification_settings = build_notification_settings_store(settings)
    slack_notifier = SlackNotifier(
        settings.slack_webhook_url,
        enabled_provider=notification_settings.is_enabled,
    )
    realtime = ConnectionManager()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        database.create_all()
        with database.session() as session:
            row = load_detection_config(session, settings)
            detector.update_config(config_row_to_detector(row))
            samples = recent_log_samples(
                session,
                detector.config.window_seconds,
                max_samples=5000,
            )
            detector.seed(samples)
            sample_count = detector.sample_count()

        app.state.started_at = time.monotonic()
        realtime.bind_loop(asyncio.get_running_loop())
        logger.info(
            "Application started",
            extra={
                "environment": settings.environment,
                "database": settings.database_url.split("?")[0],
                "sample_count": sample_count,
            },
        )
        try:
            yield
        finally:
            database.dispose()
            logger.info("Application stopped")

    app = FastAPI(
        title=settings.app_name,
        description="Real-time log ingestion, anomaly detection and alerting API",
        version=settings.app_version,
        lifespan=lifespan,
    )

    app.state.settings = settings
    app.state.database = database
    app.state.detector = detector
    app.state.alert_service = alert_service
    app.state.slack_notifier = slack_notifier
    app.state.notification_settings = notification_settings
    app.state.realtime = realtime

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def request_logging(request: Request, call_next):
        request_id = request.headers.get("X-Request-ID") or uuid4().hex[:12]
        token = request_id_var.set(request_id)
        started = time.perf_counter()
        status_code = 500
        try:
            response = await call_next(request)
            status_code = response.status_code
            response.headers["X-Request-ID"] = request_id
            return response
        finally:
            duration_ms = round((time.perf_counter() - started) * 1000, 1)
            request_logger.info(
                "%s %s -> %s in %sms",
                request.method,
                request.url.path,
                status_code,
                duration_ms,
                extra={
                    "method": request.method,
                    "path": request.url.path,
                    "status_code": status_code,
                    "duration_ms": duration_ms,
                    "request_id": request_id,
                },
            )
            request_id_var.reset(token)

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={"detail": jsonable_encoder(exc.errors())},
        )

    @app.exception_handler(SQLAlchemyError)
    async def database_error_handler(
        _request: Request, exc: SQLAlchemyError
    ) -> JSONResponse:
        logger.error("Database error: %s", exc, exc_info=exc)
        return JSONResponse(
            status_code=503,
            content={
                "detail": "Database temporarily unavailable",
                "request_id": request_id_var.get(),
            },
        )

    @app.exception_handler(Exception)
    async def unhandled_error_handler(
        _request: Request, exc: Exception
    ) -> JSONResponse:
        logger.error("Unhandled exception: %s", exc, exc_info=exc)
        return JSONResponse(
            status_code=500,
            content={
                "detail": "Internal server error",
                "request_id": request_id_var.get(),
            },
        )

    @app.get("/", tags=["system"])
    def home():
        return {
            "message": "Real-Time Log Monitoring API is running",
            "status": "healthy",
        }

    app.include_router(logs.router)
    app.include_router(stats.router)
    app.include_router(alerts.router)
    app.include_router(configuration.router)
    app.include_router(notifications.router)
    app.include_router(system.router)
    app.include_router(websocket.router)

    frontend_dist = Path(settings.frontend_dist)
    if not frontend_dist.is_absolute():
        frontend_dist = PROJECT_ROOT / frontend_dist
    if (frontend_dist / "index.html").exists():
        app.mount(
            "/dashboard",
            StaticFiles(directory=frontend_dist, html=True),
            name="dashboard",
        )
        logger.info("Serving dashboard from %s", frontend_dist)

    return app


app = create_app()

__all__ = ["app", "create_app", "LogEntry"]
