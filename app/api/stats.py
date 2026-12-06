"""Statistics and anomaly endpoints used by the dashboard."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session

from app.api.deps import get_session
from app.models import DetectionConfigRow
from app.repository import (
    config_row_to_schema,
    overview_stats,
    scope_to_schema,
    service_stats,
    timeseries_stats,
)
from app.schemas import (
    AnomalyStatsResponse,
    OverviewStats,
    ServiceStatsResponse,
    TimeseriesResponse,
)

router = APIRouter(tags=["statistics"])


@router.get("/stats/overview", response_model=OverviewStats)
def get_overview(
    session: Session = Depends(get_session),
    window_seconds: int = Query(default=300, ge=10, le=604800),
):
    return overview_stats(session, window_seconds)


@router.get("/stats/services", response_model=ServiceStatsResponse)
def get_service_stats(
    request: Request,
    session: Session = Depends(get_session),
    window_seconds: int = Query(default=300, ge=10, le=604800),
):
    detector = request.app.state.detector
    return service_stats(session, window_seconds, detector.config)


@router.get("/stats/timeseries", response_model=TimeseriesResponse)
def get_timeseries(
    session: Session = Depends(get_session),
    window_seconds: int = Query(default=900, ge=10, le=604800),
    bucket_seconds: int = Query(default=30, ge=5, le=86400),
    service: str | None = Query(default=None, max_length=120),
):
    if bucket_seconds > window_seconds:
        raise HTTPException(
            status_code=422, detail="bucket_seconds cannot exceed window_seconds"
        )
    if window_seconds / bucket_seconds > 1000:
        raise HTTPException(
            status_code=422,
            detail="too many buckets; increase bucket_seconds or reduce window_seconds",
        )
    return timeseries_stats(
        session, window_seconds, bucket_seconds, service=service
    )


@router.get("/anomalies/stats", response_model=AnomalyStatsResponse)
def get_anomaly_stats(
    request: Request,
    session: Session = Depends(get_session),
):
    detector = request.app.state.detector
    snapshot = detector.snapshot()
    row = session.get(DetectionConfigRow, 1)
    if row is None:
        raise HTTPException(status_code=503, detail="Detection configuration unavailable")

    return AnomalyStatsResponse(
        window_seconds=snapshot.window_seconds,
        window_start=snapshot.window_start,
        window_end=snapshot.window_end,
        config=config_row_to_schema(row),
        global_scope=scope_to_schema(snapshot.global_scope),
        services=[scope_to_schema(scope) for scope in snapshot.services],
    )
