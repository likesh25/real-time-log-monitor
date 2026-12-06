"""Alert history and acknowledgement endpoints."""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session

from app.api.deps import get_session
from app.models import Alert
from app.repository import alert_stats, alert_to_schema, query_alerts
from app.schemas import AlertListResponse, AlertOut, AlertStats
from app.time_utils import to_storage, utcnow

router = APIRouter(tags=["alerts"])


@router.get("/alerts", response_model=AlertListResponse)
def list_alerts(
    session: Session = Depends(get_session),
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    service: str | None = Query(default=None, max_length=120),
    alert_type: str | None = Query(default=None, max_length=40),
    severity: str | None = Query(default=None, max_length=20),
    acknowledged: bool | None = None,
    since: datetime | None = None,
):
    total, alerts = query_alerts(
        session,
        limit=limit,
        offset=offset,
        service=service,
        alert_type=alert_type,
        severity=severity,
        acknowledged=acknowledged,
        since=since,
    )
    return AlertListResponse(
        total=total,
        alerts=[alert_to_schema(alert) for alert in alerts],
        limit=limit,
        offset=offset,
        has_more=offset + len(alerts) < total,
    )


@router.get("/alerts/stats", response_model=AlertStats)
def get_alert_stats(session: Session = Depends(get_session)):
    return alert_stats(session)


@router.post("/alerts/{alert_id}/acknowledge", response_model=AlertOut)
def acknowledge_alert(
    alert_id: int,
    request: Request,
    session: Session = Depends(get_session),
):
    alert = session.get(Alert, alert_id)
    if alert is None:
        raise HTTPException(status_code=404, detail="Alert not found")

    if not alert.acknowledged:
        alert.acknowledged = True
        alert.acknowledged_at = to_storage(utcnow())
        session.commit()
        session.refresh(alert)

    data = alert_to_schema(alert)
    request.app.state.realtime.publish_threadsafe(
        {"type": "alert_acknowledged", "data": data.model_dump(mode="json")}
    )
    return data
