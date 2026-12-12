"""Log ingestion and query endpoints."""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_session
from app.models import LogRecord
from app.processor.detector import LogSample
from app.repository import (
    alert_to_schema,
    count_logs,
    get_log,
    log_to_schema,
    query_logs,
)
from app.schemas import IngestResponse, LogEntry, LogListResponse, LogOut
from app.time_utils import from_storage, to_storage, utcnow

router = APIRouter(tags=["logs"])


@router.post("/logs", status_code=201, response_model=IngestResponse)
def receive_log(
    payload: LogEntry,
    request: Request,
    session: Session = Depends(get_session),
):
    """Ingest one validated log entry.

    Duplicate ``log_id`` values are treated idempotently: the API returns
    ``200`` with ``duplicate: true`` instead of creating a second record.
    """
    record = LogRecord(
        log_id=str(payload.log_id),
        timestamp=to_storage(payload.timestamp),
        service=payload.service,
        level=payload.level,
        message=payload.message,
        status_code=payload.status_code,
        response_time_ms=payload.response_time_ms,
        received_at=to_storage(utcnow()),
    )
    session.add(record)

    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        duplicate = IngestResponse(
            message="Duplicate log ignored",
            log_id=str(payload.log_id),
            total_logs_received=count_logs(session),
            duplicate=True,
        )
        return JSONResponse(status_code=200, content=duplicate.model_dump())

    session.refresh(record)

    sample = LogSample(
        log_id=record.log_id,
        timestamp=from_storage(record.timestamp),
        service=record.service,
        level=record.level,
        response_time_ms=record.response_time_ms,
    )
    alerts = request.app.state.alert_service.process(session, sample)
    for alert in alerts:
        request.app.state.slack_notifier.notify(alert)
    total = count_logs(session)
    log_data = log_to_schema(record)
    realtime = request.app.state.realtime
    realtime.publish_threadsafe(
        {"type": "log", "data": log_data.model_dump(mode="json")}
    )
    for alert in alerts:
        realtime.publish_threadsafe(
            {
                "type": "alert",
                "data": alert_to_schema(alert).model_dump(mode="json"),
            }
        )

    return IngestResponse(
        message="Log received successfully",
        log_id=str(payload.log_id),
        total_logs_received=total,
        alerts_created=len(alerts),
    )


@router.get("/logs", response_model=LogListResponse)
def list_logs(
    session: Session = Depends(get_session),
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    service: str | None = Query(default=None, max_length=120),
    level: Literal["INFO", "WARNING", "ERROR", "CRITICAL"] | None = None,
    search: str | None = Query(default=None, max_length=200),
    since: datetime | None = None,
    until: datetime | None = None,
):
    total, records = query_logs(
        session,
        limit=limit,
        offset=offset,
        service=service,
        level=level,
        search=search,
        since=since,
        until=until,
    )
    return LogListResponse(
        total_logs=total,
        logs=[log_to_schema(record) for record in records],
        limit=limit,
        offset=offset,
        has_more=offset + len(records) < total,
    )


@router.get("/logs/{log_id}", response_model=LogOut)
def get_single_log(log_id: UUID, session: Session = Depends(get_session)):
    record = get_log(session, str(log_id))
    if record is None:
        raise HTTPException(status_code=404, detail="Log not found")
    return log_to_schema(record)
