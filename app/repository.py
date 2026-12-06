"""Database queries and aggregation used by the API layer."""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from datetime import datetime, timedelta

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.config import Settings
from app.models import Alert, DetectionConfigRow, LogRecord
from app.processor.detector import (
    AnomalyDetector,
    DetectorConfig,
    LogSample,
    ScopeSnapshot,
    WindowMetrics,
)
from app.schemas import (
    AlertOut,
    AlertStats,
    DetectionConfigOut,
    DetectionConfigUpdate,
    LogOut,
    OverviewStats,
    ServiceStats,
    ServiceStatsResponse,
    TimeseriesBucket,
    TimeseriesResponse,
)
from app.time_utils import from_storage, to_storage, utcnow

LEVELS = ("INFO", "WARNING", "ERROR", "CRITICAL")


def log_to_schema(record: LogRecord) -> LogOut:
    return LogOut(
        log_id=record.log_id,
        timestamp=from_storage(record.timestamp),
        service=record.service,
        level=record.level,  # type: ignore[arg-type]
        message=record.message,
        status_code=record.status_code,
        response_time_ms=record.response_time_ms,
        received_at=from_storage(record.received_at),
    )


def alert_to_schema(alert: Alert) -> AlertOut:
    return AlertOut(
        id=alert.id,
        alert_type=alert.alert_type,
        severity=alert.severity,  # type: ignore[arg-type]
        scope=alert.scope,  # type: ignore[arg-type]
        service=alert.service,
        message=alert.message,
        metric_value=alert.metric_value,
        threshold=alert.threshold,
        window_seconds=alert.window_seconds,
        details=alert.details or {},
        created_at=from_storage(alert.created_at),
        acknowledged=alert.acknowledged,
        acknowledged_at=(
            from_storage(alert.acknowledged_at) if alert.acknowledged_at else None
        ),
    )


def count_logs(session: Session) -> int:
    return int(session.scalar(select(func.count(LogRecord.id))) or 0)


def get_log(session: Session, log_id: str) -> LogRecord | None:
    return session.scalar(select(LogRecord).where(LogRecord.log_id == log_id))


def query_logs(
    session: Session,
    *,
    limit: int,
    offset: int,
    service: str | None = None,
    level: str | None = None,
    search: str | None = None,
    since: datetime | None = None,
    until: datetime | None = None,
) -> tuple[int, list[LogRecord]]:
    conditions = []
    if service:
        conditions.append(LogRecord.service == service)
    if level:
        conditions.append(LogRecord.level == level)
    if search:
        pattern = f"%{search}%"
        conditions.append(
            or_(
                LogRecord.message.ilike(pattern),
                LogRecord.service.ilike(pattern),
                LogRecord.log_id.ilike(pattern),
            )
        )
    if since:
        conditions.append(LogRecord.timestamp >= to_storage(since))
    if until:
        conditions.append(LogRecord.timestamp <= to_storage(until))

    total = int(
        session.scalar(select(func.count(LogRecord.id)).where(*conditions)) or 0
    )
    records = list(
        session.scalars(
            select(LogRecord)
            .where(*conditions)
            .order_by(LogRecord.timestamp.desc(), LogRecord.id.desc())
            .limit(limit)
            .offset(offset)
        ).all()
    )
    return total, records


def recent_log_samples(
    session: Session,
    window_seconds: int,
    *,
    max_samples: int = 5000,
    now: datetime | None = None,
) -> list[LogSample]:
    reference = now or utcnow()
    cutoff = to_storage(reference - timedelta(seconds=window_seconds))
    records = list(
        session.scalars(
            select(LogRecord)
            .where(LogRecord.timestamp >= cutoff)
            .order_by(LogRecord.timestamp.desc())
            .limit(max_samples)
        ).all()
    )
    records.reverse()
    return [
        LogSample(
            log_id=record.log_id,
            timestamp=from_storage(record.timestamp),
            service=record.service,
            level=record.level,
            response_time_ms=record.response_time_ms,
        )
        for record in records
    ]


def _window_records(
    session: Session,
    start: datetime,
    end: datetime,
    service: str | None = None,
) -> list[LogRecord]:
    conditions = [
        LogRecord.timestamp >= to_storage(start),
        LogRecord.timestamp <= to_storage(end),
    ]
    if service:
        conditions.append(LogRecord.service == service)
    return list(
        session.scalars(
            select(LogRecord)
            .where(*conditions)
            .order_by(LogRecord.timestamp.asc())
        ).all()
    )


def _aggregate(records: list[LogRecord]) -> dict:
    total = len(records)
    levels = Counter(record.level for record in records)
    latencies = [record.response_time_ms for record in records]
    errors = levels["ERROR"] + levels["CRITICAL"]
    return {
        "total": total,
        "levels": {level: levels.get(level, 0) for level in LEVELS},
        "errors": errors,
        "criticals": levels["CRITICAL"],
        "error_rate": (errors / total) if total else 0.0,
        "critical_rate": (levels["CRITICAL"] / total) if total else 0.0,
        "avg_response_time_ms": (sum(latencies) / total) if total else 0.0,
        "p95_response_time_ms": _percentile_95(latencies),
    }


def _percentile_95(values: list[int]) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = max(0, math.ceil(0.95 * len(ordered)) - 1)
    return float(ordered[index])


def overview_stats(
    session: Session,
    window_seconds: int,
    now: datetime | None = None,
) -> OverviewStats:
    end = now or utcnow()
    start = end - timedelta(seconds=window_seconds)
    records = _window_records(session, start, end)
    aggregate = _aggregate(records)
    service_count = len({record.service for record in records})
    all_time_total = count_logs(session)
    active_alerts = int(
        session.scalar(
            select(func.count(Alert.id)).where(Alert.acknowledged.is_(False))
        )
        or 0
    )

    return OverviewStats(
        window_seconds=window_seconds,
        window_start=start,
        window_end=end,
        total_logs=aggregate["total"],
        levels=aggregate["levels"],
        error_rate=round(aggregate["error_rate"], 4),
        critical_rate=round(aggregate["critical_rate"], 4),
        avg_response_time_ms=round(aggregate["avg_response_time_ms"], 1),
        p95_response_time_ms=round(aggregate["p95_response_time_ms"], 1),
        service_count=service_count,
        all_time_total_logs=all_time_total,
        active_alerts=active_alerts,
    )


def service_stats(
    session: Session,
    window_seconds: int,
    config: DetectorConfig,
    now: datetime | None = None,
) -> ServiceStatsResponse:
    end = now or utcnow()
    start = end - timedelta(seconds=window_seconds)
    records = _window_records(session, start, end)

    grouped: dict[str, list[LogRecord]] = defaultdict(list)
    for record in records:
        grouped[record.service].append(record)

    known_services = set(session.scalars(select(LogRecord.service).distinct()).all())
    services: list[ServiceStats] = []

    for service in sorted(known_services | set(grouped)):
        group = grouped.get(service, [])
        aggregate = _aggregate(group)
        last_seen = max(
            (from_storage(record.timestamp) for record in group),
            default=None,
        )

        if aggregate["total"] == 0:
            health = "unknown"
        elif (
            aggregate["critical_rate"] >= config.critical_rate_threshold
            or aggregate["p95_response_time_ms"] >= config.latency_p95_threshold_ms
        ):
            health = "critical"
        elif aggregate["error_rate"] >= config.error_rate_threshold:
            health = "degraded"
        else:
            health = "healthy"

        services.append(
            ServiceStats(
                service=service,
                total=aggregate["total"],
                levels=aggregate["levels"],
                errors=aggregate["errors"],
                criticals=aggregate["criticals"],
                error_rate=round(aggregate["error_rate"], 4),
                critical_rate=round(aggregate["critical_rate"], 4),
                avg_response_time_ms=round(aggregate["avg_response_time_ms"], 1),
                p95_response_time_ms=round(aggregate["p95_response_time_ms"], 1),
                last_seen=last_seen,
                health=health,
            )
        )

    return ServiceStatsResponse(
        window_seconds=window_seconds,
        window_start=start,
        window_end=end,
        services=services,
    )


def timeseries_stats(
    session: Session,
    window_seconds: int,
    bucket_seconds: int,
    now: datetime | None = None,
    service: str | None = None,
) -> TimeseriesResponse:
    end = now or utcnow()
    start = end - timedelta(seconds=window_seconds)
    bucket_count = max(1, math.ceil(window_seconds / bucket_seconds))
    records = _window_records(session, start, end, service=service)

    buckets: list[dict] = []
    for index in range(bucket_count):
        buckets.append(
            {
                "timestamp": start + timedelta(seconds=index * bucket_seconds),
                "levels": Counter(),
                "latencies": [],
            }
        )

    for record in records:
        elapsed = (from_storage(record.timestamp) - start).total_seconds()
        index = min(int(elapsed // bucket_seconds), bucket_count - 1)
        buckets[index]["levels"][record.level] += 1
        buckets[index]["latencies"].append(record.response_time_ms)

    output: list[TimeseriesBucket] = []
    for bucket in buckets:
        levels = Counter(bucket["levels"])
        total = sum(levels.values())
        errors = levels.get("ERROR", 0) + levels.get("CRITICAL", 0)
        latencies = bucket["latencies"]
        output.append(
            TimeseriesBucket(
                timestamp=bucket["timestamp"],
                total=total,
                levels={level: levels.get(level, 0) for level in LEVELS},
                error_rate=round((errors / total) if total else 0.0, 4),
                avg_response_time_ms=round(
                    (sum(latencies) / total) if total else 0.0, 1
                ),
                p95_response_time_ms=round(_percentile_95(latencies), 1),
            )
        )

    return TimeseriesResponse(
        window_seconds=window_seconds,
        bucket_seconds=bucket_seconds,
        window_start=start,
        window_end=end,
        buckets=output,
    )


def query_alerts(
    session: Session,
    *,
    limit: int,
    offset: int,
    service: str | None = None,
    alert_type: str | None = None,
    severity: str | None = None,
    acknowledged: bool | None = None,
    since: datetime | None = None,
) -> tuple[int, list[Alert]]:
    conditions = []
    if service:
        conditions.append(Alert.service == service)
    if alert_type:
        conditions.append(Alert.alert_type == alert_type)
    if severity:
        conditions.append(Alert.severity == severity)
    if acknowledged is not None:
        conditions.append(Alert.acknowledged.is_(acknowledged))
    if since:
        conditions.append(Alert.created_at >= to_storage(since))

    total = int(
        session.scalar(select(func.count(Alert.id)).where(*conditions)) or 0
    )
    alerts = list(
        session.scalars(
            select(Alert)
            .where(*conditions)
            .order_by(Alert.created_at.desc(), Alert.id.desc())
            .limit(limit)
            .offset(offset)
        ).all()
    )
    return total, alerts


def alert_stats(session: Session) -> AlertStats:
    total = int(session.scalar(select(func.count(Alert.id))) or 0)
    unacknowledged = int(
        session.scalar(
            select(func.count(Alert.id)).where(Alert.acknowledged.is_(False))
        )
        or 0
    )
    last_24h_cutoff = to_storage(utcnow() - timedelta(hours=24))
    last_24h = int(
        session.scalar(
            select(func.count(Alert.id)).where(Alert.created_at >= last_24h_cutoff)
        )
        or 0
    )

    by_severity = {
        severity: int(count)
        for severity, count in session.execute(
            select(Alert.severity, func.count(Alert.id)).group_by(Alert.severity)
        ).all()
    }
    by_type = {
        alert_type: int(count)
        for alert_type, count in session.execute(
            select(Alert.alert_type, func.count(Alert.id)).group_by(Alert.alert_type)
        ).all()
    }
    last_alert_at = session.scalar(select(func.max(Alert.created_at)))

    return AlertStats(
        total=total,
        unacknowledged=unacknowledged,
        last_24h=last_24h,
        by_severity=by_severity,
        by_type=by_type,
        last_alert_at=from_storage(last_alert_at) if last_alert_at else None,
    )


def load_detection_config(
    session: Session,
    settings: Settings,
) -> DetectionConfigRow:
    row = session.get(DetectionConfigRow, 1)
    if row is None:
        row = DetectionConfigRow(
            id=1,
            window_seconds=settings.detection_window_seconds,
            min_samples=settings.detection_min_samples,
            error_rate_threshold=settings.detection_error_rate_threshold,
            critical_rate_threshold=settings.detection_critical_rate_threshold,
            latency_p95_threshold_ms=settings.detection_latency_p95_threshold_ms,
            cooldown_seconds=settings.detection_cooldown_seconds,
        )
        session.add(row)
        session.commit()
        session.refresh(row)
    return row


def config_row_to_detector(row: DetectionConfigRow) -> DetectorConfig:
    return DetectorConfig(
        window_seconds=row.window_seconds,
        min_samples=row.min_samples,
        error_rate_threshold=row.error_rate_threshold,
        critical_rate_threshold=row.critical_rate_threshold,
        latency_p95_threshold_ms=row.latency_p95_threshold_ms,
        cooldown_seconds=row.cooldown_seconds,
    )


def config_row_to_schema(row: DetectionConfigRow) -> DetectionConfigOut:
    return DetectionConfigOut(
        window_seconds=row.window_seconds,
        min_samples=row.min_samples,
        error_rate_threshold=row.error_rate_threshold,
        critical_rate_threshold=row.critical_rate_threshold,
        latency_p95_threshold_ms=row.latency_p95_threshold_ms,
        cooldown_seconds=row.cooldown_seconds,
        updated_at=from_storage(row.updated_at) if row.updated_at else None,
    )


def update_detection_config(
    session: Session,
    row: DetectionConfigRow,
    payload: DetectionConfigUpdate,
) -> DetectionConfigRow:
    for field in payload.model_fields_set:
        setattr(row, field, getattr(payload, field))
    row.updated_at = to_storage(utcnow())
    session.commit()
    session.refresh(row)
    return row


def scope_to_schema(scope: ScopeSnapshot) -> dict:
    metrics: WindowMetrics = scope.metrics
    return {
        "scope": scope.scope,
        "service": scope.service,
        "metrics": metrics.as_dict(),
        "rules": [
            {
                "alert_type": rule.alert_type,
                "severity": rule.severity,
                "triggered": rule.triggered,
                "value": round(rule.value, 4),
                "threshold": round(rule.threshold, 4),
                "sample_sufficient": rule.sample_sufficient,
            }
            for rule in scope.rules
        ],
    }


def detector_sample_count(detector: AnomalyDetector) -> int:
    return detector.sample_count()
