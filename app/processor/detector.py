"""Sliding-window anomaly detection.

The detector is deliberately independent of FastAPI and SQLAlchemy so it can
be unit-tested with deterministic clocks and reused by future streaming
workers (for example a Kinesis consumer).
"""

from __future__ import annotations

import bisect
import math
import threading
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Callable, Iterable

from app.time_utils import ensure_utc, utcnow

ERROR_LEVELS = frozenset({"ERROR", "CRITICAL"})


@dataclass(frozen=True)
class DetectorConfig:
    window_seconds: int = 60
    min_samples: int = 20
    error_rate_threshold: float = 0.30
    critical_rate_threshold: float = 0.10
    latency_p95_threshold_ms: float = 1500.0
    cooldown_seconds: int = 300

    def __post_init__(self) -> None:
        if self.window_seconds < 1:
            raise ValueError("window_seconds must be positive")
        if self.min_samples < 1:
            raise ValueError("min_samples must be positive")
        if not 0 < self.error_rate_threshold <= 1:
            raise ValueError("error_rate_threshold must be in (0, 1]")
        if not 0 < self.critical_rate_threshold <= 1:
            raise ValueError("critical_rate_threshold must be in (0, 1]")
        if self.latency_p95_threshold_ms <= 0:
            raise ValueError("latency_p95_threshold_ms must be positive")
        if self.cooldown_seconds < 0:
            raise ValueError("cooldown_seconds cannot be negative")


@dataclass(frozen=True)
class LogSample:
    log_id: str
    timestamp: datetime
    service: str
    level: str
    response_time_ms: int


@dataclass(frozen=True)
class WindowMetrics:
    total: int
    error_count: int
    critical_count: int
    error_rate: float
    critical_rate: float
    avg_response_time_ms: float
    p95_response_time_ms: float

    def as_dict(self) -> dict[str, float | int]:
        return {
            "total": self.total,
            "error_count": self.error_count,
            "critical_count": self.critical_count,
            "error_rate": round(self.error_rate, 4),
            "critical_rate": round(self.critical_rate, 4),
            "avg_response_time_ms": round(self.avg_response_time_ms, 1),
            "p95_response_time_ms": round(self.p95_response_time_ms, 1),
        }


@dataclass(frozen=True)
class RuleStatus:
    alert_type: str
    severity: str
    triggered: bool
    value: float
    threshold: float
    sample_sufficient: bool


@dataclass(frozen=True)
class ScopeSnapshot:
    scope: str
    service: str | None
    metrics: WindowMetrics
    rules: list[RuleStatus]


@dataclass(frozen=True)
class DetectorSnapshot:
    window_seconds: int
    window_start: datetime
    window_end: datetime
    config: DetectorConfig
    global_scope: ScopeSnapshot
    services: list[ScopeSnapshot]


@dataclass(frozen=True)
class AnomalyCandidate:
    alert_type: str
    severity: str
    scope: str
    service: str | None
    message: str
    metric_value: float
    threshold: float
    window_seconds: int
    details: dict

    @property
    def dedup_key(self) -> str:
        return f"{self.alert_type}:{self.scope}:{self.service or 'all'}"


def percentile_95(values: list[int]) -> float:
    """Nearest-rank 95th percentile."""
    if not values:
        return 0.0
    ordered = sorted(values)
    index = max(0, math.ceil(0.95 * len(ordered)) - 1)
    return float(ordered[index])


def _metrics(samples: list[LogSample]) -> WindowMetrics:
    total = len(samples)
    if total == 0:
        return WindowMetrics(0, 0, 0, 0.0, 0.0, 0.0, 0.0)

    error_count = sum(1 for sample in samples if sample.level in ERROR_LEVELS)
    critical_count = sum(1 for sample in samples if sample.level == "CRITICAL")
    latencies = [sample.response_time_ms for sample in samples]

    return WindowMetrics(
        total=total,
        error_count=error_count,
        critical_count=critical_count,
        error_rate=error_count / total,
        critical_rate=critical_count / total,
        avg_response_time_ms=sum(latencies) / total,
        p95_response_time_ms=percentile_95(latencies),
    )


class AnomalyDetector:
    """Thread-safe, time-based sliding window detector."""

    def __init__(
        self,
        config: DetectorConfig | None = None,
        clock: Callable[[], datetime] = utcnow,
    ) -> None:
        self._config = config or DetectorConfig()
        self._clock = clock
        self._samples: list[LogSample] = []
        self._lock = threading.RLock()

    @property
    def config(self) -> DetectorConfig:
        return self._config

    def update_config(self, config: DetectorConfig) -> None:
        with self._lock:
            self._config = config

    def seed(
        self,
        samples: Iterable[LogSample],
        now: datetime | None = None,
    ) -> None:
        """Replace the window, typically from persisted logs on startup."""
        reference = ensure_utc(now or self._clock())
        cutoff = reference - timedelta(seconds=self._config.window_seconds)
        fresh = sorted(
            (sample for sample in samples if ensure_utc(sample.timestamp) >= cutoff),
            key=lambda sample: sample.timestamp,
        )
        with self._lock:
            self._samples = fresh

    def add(
        self,
        sample: LogSample,
        now: datetime | None = None,
    ) -> list[AnomalyCandidate]:
        reference = ensure_utc(now or self._clock())
        with self._lock:
            bisect.insort(self._samples, sample, key=lambda item: item.timestamp)
            self._prune_locked(reference)
            return self._evaluate_locked(reference)

    def snapshot(self, now: datetime | None = None) -> DetectorSnapshot:
        reference = ensure_utc(now or self._clock())
        with self._lock:
            self._prune_locked(reference)
            samples = list(self._samples)
            config = self._config

        service_groups: dict[str, list[LogSample]] = defaultdict(list)
        for sample in samples:
            service_groups[sample.service].append(sample)

        global_scope = self._build_scope(samples, "global", None, config)
        service_scopes = [
            self._build_scope(group, "service", name, config)
            for name, group in sorted(service_groups.items())
        ]

        return DetectorSnapshot(
            window_seconds=config.window_seconds,
            window_start=reference - timedelta(seconds=config.window_seconds),
            window_end=reference,
            config=config,
            global_scope=global_scope,
            services=service_scopes,
        )

    def sample_count(self) -> int:
        with self._lock:
            return len(self._samples)

    def _prune_locked(self, reference: datetime) -> None:
        cutoff = reference - timedelta(seconds=self._config.window_seconds)
        keep_from = 0
        while (
            keep_from < len(self._samples)
            and self._samples[keep_from].timestamp < cutoff
        ):
            keep_from += 1
        if keep_from:
            del self._samples[:keep_from]

    def _evaluate_locked(self, reference: datetime) -> list[AnomalyCandidate]:
        samples = list(self._samples)
        config = self._config
        candidates: list[AnomalyCandidate] = []

        global_scope = self._build_scope(samples, "global", None, config)
        candidates.extend(
            self._candidates_from_scope(global_scope, config, reference)
        )

        service_groups: dict[str, list[LogSample]] = defaultdict(list)
        for sample in samples:
            service_groups[sample.service].append(sample)

        for service, group in service_groups.items():
            scope = self._build_scope(group, "service", service, config)
            candidates.extend(
                self._candidates_from_scope(scope, config, reference)
            )

        return candidates

    def _build_scope(
        self,
        samples: list[LogSample],
        scope: str,
        service: str | None,
        config: DetectorConfig,
    ) -> ScopeSnapshot:
        metrics = _metrics(samples)
        sufficient = metrics.total >= config.min_samples

        rules = [
            RuleStatus(
                alert_type="high_error_rate",
                severity="high",
                triggered=sufficient
                and metrics.error_rate >= config.error_rate_threshold,
                value=metrics.error_rate,
                threshold=config.error_rate_threshold,
                sample_sufficient=sufficient,
            ),
            RuleStatus(
                alert_type="critical_rate",
                severity="critical",
                triggered=sufficient
                and metrics.critical_rate >= config.critical_rate_threshold,
                value=metrics.critical_rate,
                threshold=config.critical_rate_threshold,
                sample_sufficient=sufficient,
            ),
            RuleStatus(
                alert_type="high_latency",
                severity="medium",
                triggered=sufficient
                and metrics.p95_response_time_ms >= config.latency_p95_threshold_ms,
                value=metrics.p95_response_time_ms,
                threshold=config.latency_p95_threshold_ms,
                sample_sufficient=sufficient,
            ),
        ]

        return ScopeSnapshot(scope=scope, service=service, metrics=metrics, rules=rules)

    def _candidates_from_scope(
        self,
        scope: ScopeSnapshot,
        config: DetectorConfig,
        reference: datetime,
    ) -> list[AnomalyCandidate]:
        if not any(rule.triggered for rule in scope.rules):
            return []

        details = {
            **scope.metrics.as_dict(),
            "scope": scope.scope,
            "service": scope.service,
            "window_start": (
                reference - timedelta(seconds=config.window_seconds)
            ).isoformat(),
            "window_end": reference.isoformat(),
        }
        prefix = "Global" if scope.service is None else scope.service
        candidates: list[AnomalyCandidate] = []

        for rule in scope.rules:
            if not rule.triggered:
                continue

            if rule.alert_type == "high_error_rate":
                message = (
                    f"{prefix} error rate is {rule.value:.1%} "
                    f"({scope.metrics.error_count}/{scope.metrics.total} logs), "
                    f"above the {rule.threshold:.0%} threshold."
                )
            elif rule.alert_type == "critical_rate":
                message = (
                    f"{prefix} critical rate is {rule.value:.1%} "
                    f"({scope.metrics.critical_count}/{scope.metrics.total} logs), "
                    f"above the {rule.threshold:.0%} threshold."
                )
            else:
                message = (
                    f"{prefix} p95 response time is {rule.value:.0f} ms, "
                    f"above the {rule.threshold:.0f} ms threshold."
                )

            candidates.append(
                AnomalyCandidate(
                    alert_type=rule.alert_type,
                    severity=rule.severity,
                    scope=scope.scope,
                    service=scope.service,
                    message=message,
                    metric_value=round(rule.value, 4),
                    threshold=round(rule.threshold, 4),
                    window_seconds=config.window_seconds,
                    details=details,
                )
            )

        return candidates
