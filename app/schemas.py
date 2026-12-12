"""Pydantic request/response schemas."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.time_utils import UTCDateTime

LogLevel = Literal["INFO", "WARNING", "ERROR", "CRITICAL"]
Severity = Literal["critical", "high", "medium", "low"]
AlertScope = Literal["global", "service"]
HealthState = Literal["healthy", "degraded", "critical", "unknown"]


class LogEntry(BaseModel):
    """Validated log payload accepted by ``POST /logs``."""

    model_config = ConfigDict(str_strip_whitespace=True)

    log_id: UUID
    timestamp: datetime
    service: str = Field(min_length=1, max_length=120)
    level: LogLevel
    message: str = Field(min_length=1, max_length=10_000)
    status_code: int = Field(ge=100, le=599)
    response_time_ms: int = Field(ge=0)

    @field_validator("timestamp")
    @classmethod
    def normalize_timestamp(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)


class LogOut(BaseModel):
    log_id: str
    timestamp: UTCDateTime
    service: str
    level: LogLevel
    message: str
    status_code: int
    response_time_ms: int
    received_at: UTCDateTime


class IngestResponse(BaseModel):
    message: str
    log_id: str
    total_logs_received: int
    duplicate: bool = False
    alerts_created: int = 0


class LogListResponse(BaseModel):
    total_logs: int
    logs: list[LogOut]
    limit: int
    offset: int
    has_more: bool


class AlertOut(BaseModel):
    id: int
    alert_type: str
    severity: Severity
    scope: AlertScope
    service: str | None
    message: str
    metric_value: float
    threshold: float
    window_seconds: int
    details: dict[str, Any]
    created_at: UTCDateTime
    acknowledged: bool
    acknowledged_at: UTCDateTime | None = None


class AlertListResponse(BaseModel):
    total: int
    alerts: list[AlertOut]
    limit: int
    offset: int
    has_more: bool


class AlertStats(BaseModel):
    total: int
    unacknowledged: int
    last_24h: int
    by_severity: dict[str, int]
    by_type: dict[str, int]
    last_alert_at: UTCDateTime | None = None


class OverviewStats(BaseModel):
    window_seconds: int
    window_start: UTCDateTime
    window_end: UTCDateTime
    total_logs: int
    levels: dict[str, int]
    error_rate: float
    critical_rate: float
    avg_response_time_ms: float
    p95_response_time_ms: float
    service_count: int
    all_time_total_logs: int
    active_alerts: int


class ServiceStats(BaseModel):
    service: str
    total: int
    levels: dict[str, int]
    errors: int
    criticals: int
    error_rate: float
    critical_rate: float
    avg_response_time_ms: float
    p95_response_time_ms: float
    last_seen: UTCDateTime | None = None
    health: HealthState


class ServiceStatsResponse(BaseModel):
    window_seconds: int
    window_start: UTCDateTime
    window_end: UTCDateTime
    services: list[ServiceStats]


class TimeseriesBucket(BaseModel):
    timestamp: UTCDateTime
    total: int
    levels: dict[str, int]
    error_rate: float
    avg_response_time_ms: float
    p95_response_time_ms: float


class TimeseriesResponse(BaseModel):
    window_seconds: int
    bucket_seconds: int
    window_start: UTCDateTime
    window_end: UTCDateTime
    buckets: list[TimeseriesBucket]


class MetricsOut(BaseModel):
    total: int
    error_count: int
    critical_count: int
    error_rate: float
    critical_rate: float
    avg_response_time_ms: float
    p95_response_time_ms: float


class RuleStatusOut(BaseModel):
    alert_type: str
    severity: Severity
    triggered: bool
    value: float
    threshold: float
    sample_sufficient: bool


class ScopeAnomalyOut(BaseModel):
    scope: AlertScope
    service: str | None
    metrics: MetricsOut
    rules: list[RuleStatusOut]


class DetectionConfigOut(BaseModel):
    window_seconds: int
    min_samples: int
    error_rate_threshold: float
    critical_rate_threshold: float
    latency_p95_threshold_ms: float
    cooldown_seconds: int
    updated_at: UTCDateTime | None = None


class DetectionConfigUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    window_seconds: int | None = Field(default=None, ge=10, le=3600)
    min_samples: int | None = Field(default=None, ge=5, le=10000)
    error_rate_threshold: float | None = Field(default=None, gt=0, le=1)
    critical_rate_threshold: float | None = Field(default=None, gt=0, le=1)
    latency_p95_threshold_ms: float | None = Field(default=None, gt=0)
    cooldown_seconds: int | None = Field(default=None, ge=1, le=86400)

    @model_validator(mode="after")
    def require_at_least_one_field(self) -> "DetectionConfigUpdate":
        if not self.model_fields_set:
            raise ValueError("at least one configuration field is required")
        return self


class AnomalyStatsResponse(BaseModel):
    window_seconds: int
    window_start: UTCDateTime
    window_end: UTCDateTime
    config: DetectionConfigOut
    global_scope: ScopeAnomalyOut
    services: list[ScopeAnomalyOut]


class NotificationSettingsOut(BaseModel):
    enabled: bool
    updated_at: UTCDateTime | None = None
    updated_by: str | None = None
    source: str


class NotificationSettingsUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool
    updated_by: str | None = Field(default=None, max_length=120)


class HealthReady(BaseModel):
    status: Literal["ready", "not_ready"]
    database: str
    detector: str
    uptime_seconds: float
    version: str


class SystemInfo(BaseModel):
    version: str
    environment: str
    uptime_seconds: float
    database: str
    detection: DetectionConfigOut
    websocket_connections: int
    log_format: str
