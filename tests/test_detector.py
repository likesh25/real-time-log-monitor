"""Unit tests for the sliding-window anomaly detector."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.processor.detector import (
    AnomalyDetector,
    DetectorConfig,
    LogSample,
    percentile_95,
)

BASE = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)
CLOCK_NOW = BASE + timedelta(seconds=60)


def sample(
    index: int,
    *,
    level: str = "INFO",
    service: str = "auth-service",
    latency: int = 100,
    timestamp: datetime | None = None,
) -> LogSample:
    return LogSample(
        log_id=f"log-{index}",
        timestamp=timestamp or BASE + timedelta(seconds=index),
        service=service,
        level=level,
        response_time_ms=latency,
    )


def config(**overrides) -> DetectorConfig:
    values = {
        "window_seconds": 60,
        "min_samples": 10,
        "error_rate_threshold": 0.30,
        "critical_rate_threshold": 0.10,
        "latency_p95_threshold_ms": 1500,
        "cooldown_seconds": 300,
    }
    values.update(overrides)
    return DetectorConfig(**values)


def make_detector(**overrides) -> AnomalyDetector:
    # Fixed clock keeps time-based pruning deterministic.
    return AnomalyDetector(config(**overrides), clock=lambda: CLOCK_NOW)


def test_percentile_95():
    assert percentile_95([]) == 0.0
    assert percentile_95([100]) == 100.0
    assert percentile_95(list(range(1, 101))) == 95.0


def test_no_alert_below_minimum_sample_size():
    detector = make_detector(min_samples=10)

    candidates = []
    for index in range(9):
        candidates.extend(detector.add(sample(index, level="ERROR", latency=3000)))

    assert candidates == []
    snapshot = detector.snapshot()
    assert snapshot.global_scope.metrics.total == 9
    assert snapshot.global_scope.rules[0].sample_sufficient is False


def test_high_error_rate_triggers_global_and_service_alerts():
    detector = make_detector(min_samples=10)

    candidates = []
    for index in range(10):
        candidates.extend(detector.add(sample(index, level="ERROR")))

    types = {(candidate.scope, candidate.alert_type) for candidate in candidates}
    assert ("global", "high_error_rate") in types
    assert ("service", "high_error_rate") in types
    assert all(candidate.service == "auth-service" for candidate in candidates if candidate.scope == "service")


def test_critical_rate_rule_is_evaluated_independently():
    detector = make_detector(
        min_samples=10,
        error_rate_threshold=0.95,
        critical_rate_threshold=0.20,
    )

    candidates = []
    for index in range(10):
        level = "CRITICAL" if index < 3 else "INFO"
        candidates.extend(detector.add(sample(index, level=level)))

    critical = [c for c in candidates if c.alert_type == "critical_rate"]
    errors = [c for c in candidates if c.alert_type == "high_error_rate"]
    assert len(critical) == 2  # global + service
    assert errors == []


def test_latency_spike_triggers_high_latency():
    detector = make_detector(
        min_samples=10,
        error_rate_threshold=0.95,
        latency_p95_threshold_ms=1500,
    )

    candidates = []
    for index in range(10):
        candidates.extend(detector.add(sample(index, latency=2000)))

    latency = [c for c in candidates if c.alert_type == "high_latency"]
    assert len(latency) == 2
    assert all("p95 response time" in candidate.message for candidate in latency)


def test_per_service_attribution_only_flags_failing_service():
    detector = make_detector(min_samples=10, error_rate_threshold=0.30)

    candidates = []
    for index in range(10):
        candidates.extend(detector.add(sample(index, level="ERROR", service="broken")))
    for index in range(10, 20):
        candidates.extend(detector.add(sample(index, level="INFO", service="healthy")))

    service_candidates = {
        candidate.service
        for candidate in candidates
        if candidate.scope == "service" and candidate.alert_type == "high_error_rate"
    }
    assert service_candidates == {"broken"}


def test_old_samples_are_pruned_from_window():
    detector = AnomalyDetector(config(window_seconds=60, min_samples=10))
    start = BASE

    for index in range(10):
        detector.add(sample(index, level="ERROR"), now=start + timedelta(seconds=index))

    snapshot = detector.snapshot(now=start + timedelta(seconds=120))
    assert snapshot.global_scope.metrics.total == 0


def test_seed_loads_only_samples_inside_window():
    detector = AnomalyDetector(config(window_seconds=60))
    now = BASE + timedelta(seconds=120)
    old = sample(1, timestamp=BASE)
    fresh = sample(2, timestamp=now - timedelta(seconds=5))

    detector.seed([old, fresh], now=now)

    assert detector.sample_count() == 1


def test_config_update_changes_thresholds():
    detector = make_detector(min_samples=10, error_rate_threshold=0.95)
    detector.update_config(config(min_samples=10, error_rate_threshold=0.10))

    candidates = []
    for index in range(10):
        level = "ERROR" if index < 2 else "INFO"
        candidates.extend(detector.add(sample(index, level=level)))

    assert any(c.alert_type == "high_error_rate" for c in candidates)
