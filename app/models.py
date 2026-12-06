"""ORM models for logs, alerts and detection configuration."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.time_utils import to_storage, utcnow


def _now_naive() -> datetime:
    return to_storage(utcnow())


class LogRecord(Base):
    __tablename__ = "logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    log_id: Mapped[str] = mapped_column(String(36), unique=True, index=True, nullable=False)
    timestamp: Mapped[datetime] = mapped_column(DateTime, index=True, nullable=False)
    service: Mapped[str] = mapped_column(String(120), index=True, nullable=False)
    level: Mapped[str] = mapped_column(String(16), index=True, nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    status_code: Mapped[int] = mapped_column(Integer, nullable=False)
    response_time_ms: Mapped[int] = mapped_column(Integer, nullable=False)
    received_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=_now_naive
    )

    __table_args__ = (Index("ix_logs_timestamp_level", "timestamp", "level"),)

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"<LogRecord {self.log_id} {self.service} {self.level}>"


class Alert(Base):
    __tablename__ = "alerts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    dedup_key: Mapped[str] = mapped_column(String(180), index=True, nullable=False)
    alert_type: Mapped[str] = mapped_column(String(40), index=True, nullable=False)
    severity: Mapped[str] = mapped_column(String(20), index=True, nullable=False)
    scope: Mapped[str] = mapped_column(String(20), index=True, nullable=False)
    service: Mapped[str | None] = mapped_column(String(120), index=True, nullable=True)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    metric_value: Mapped[float] = mapped_column(Float, nullable=False)
    threshold: Mapped[float] = mapped_column(Float, nullable=False)
    window_seconds: Mapped[int] = mapped_column(Integer, nullable=False)
    details: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, index=True, nullable=False, default=_now_naive
    )
    acknowledged: Mapped[bool] = mapped_column(
        Boolean, index=True, nullable=False, default=False
    )
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"<Alert {self.alert_type} {self.scope}:{self.service}>"


class DetectionConfigRow(Base):
    __tablename__ = "detection_config"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    window_seconds: Mapped[int] = mapped_column(Integer, nullable=False)
    min_samples: Mapped[int] = mapped_column(Integer, nullable=False)
    error_rate_threshold: Mapped[float] = mapped_column(Float, nullable=False)
    critical_rate_threshold: Mapped[float] = mapped_column(Float, nullable=False)
    latency_p95_threshold_ms: Mapped[float] = mapped_column(Float, nullable=False)
    cooldown_seconds: Mapped[int] = mapped_column(Integer, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=_now_naive, onupdate=_now_naive
    )
