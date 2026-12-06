"""Health and system information endpoints."""

from __future__ import annotations

import time

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.api.deps import get_session
from app.repository import config_row_to_schema, load_detection_config
from app.schemas import HealthReady, SystemInfo

router = APIRouter(tags=["system"])


@router.get("/health")
def health_check():
    """Liveness probe (kept backward-compatible with the original API)."""
    return {"status": "healthy", "service": "log-ingestion-api"}


@router.get("/health/ready", response_model=HealthReady)
def readiness_check(
    request: Request,
    session: Session = Depends(get_session),
):
    database_ok = True
    try:
        request.app.state.database.ping()
    except Exception:
        database_ok = False

    detector_ok = request.app.state.detector is not None
    ready = database_ok and detector_ok
    uptime = time.monotonic() - getattr(request.app.state, "started_at", time.monotonic())

    return HealthReady(
        status="ready" if ready else "not_ready",
        database="ok" if database_ok else "error",
        detector="ok" if detector_ok else "error",
        uptime_seconds=round(uptime, 2),
        version=request.app.state.settings.app_version,
    )


@router.get("/system/info", response_model=SystemInfo)
def system_info(
    request: Request,
    session: Session = Depends(get_session),
):
    settings = request.app.state.settings
    database_ok = "ok"
    try:
        request.app.state.database.ping()
    except Exception:
        database_ok = "error"
    row = load_detection_config(session, settings)
    uptime = time.monotonic() - getattr(request.app.state, "started_at", time.monotonic())

    return SystemInfo(
        version=settings.app_version,
        environment=settings.environment,
        uptime_seconds=round(uptime, 2),
        database=database_ok,
        detection=config_row_to_schema(row),
        websocket_connections=request.app.state.realtime.connection_count,
        log_format=settings.log_format,
    )
