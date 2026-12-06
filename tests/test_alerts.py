"""Alert cooldown, history and acknowledgement tests."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select

from app.database import Database
from app.models import Alert
from app.processor.alert_service import AlertService
from app.processor.detector import AnomalyDetector, DetectorConfig, LogSample


def _error_logs(client, log_factory, count: int, service: str = "auth-service"):
    for index in range(count):
        response = client.post(
            "/logs",
            json=log_factory(
                service=service,
                level="ERROR",
                status_code=500,
                message=f"failure-{index}",
                response_time_ms=100,
            ),
        )
        assert response.status_code == 201


def test_alert_cooldown_prevents_duplicate_alerts(client, log_factory):
    _error_logs(client, log_factory, 5)
    first_total = client.get("/alerts").json()["total"]
    assert first_total == 2  # global + service high_error_rate

    _error_logs(client, log_factory, 5, service="auth-service")

    assert client.get("/alerts").json()["total"] == first_total


def test_alert_history_filters_and_acknowledgement(client, log_factory):
    _error_logs(client, log_factory, 5)

    all_alerts = client.get("/alerts").json()
    assert all_alerts["total"] == 2
    alert_id = all_alerts["alerts"][0]["id"]

    by_severity = client.get("/alerts?severity=high").json()
    by_type = client.get("/alerts?alert_type=high_error_rate").json()
    assert by_severity["total"] == 2
    assert by_type["total"] == 2

    acknowledged = client.post(f"/alerts/{alert_id}/acknowledge")
    assert acknowledged.status_code == 200
    assert acknowledged.json()["acknowledged"] is True

    unacknowledged = client.get("/alerts?acknowledged=false").json()
    assert unacknowledged["total"] == 1

    stats = client.get("/alerts/stats").json()
    assert stats["total"] == 2
    assert stats["unacknowledged"] == 1
    assert stats["by_severity"]["high"] == 2

    missing = client.post("/alerts/999999/acknowledge")
    assert missing.status_code == 404


class FakeClock:
    def __init__(self, value: datetime) -> None:
        self.value = value

    def now(self) -> datetime:
        return self.value

    def advance(self, seconds: int) -> None:
        self.value += timedelta(seconds=seconds)


def test_cooldown_expires_and_uses_persisted_history(tmp_path):
    clock = FakeClock(datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc))
    detector = AnomalyDetector(
        DetectorConfig(
            window_seconds=60,
            min_samples=5,
            error_rate_threshold=0.30,
            critical_rate_threshold=0.90,
            latency_p95_threshold_ms=10_000,
            cooldown_seconds=60,
        ),
        clock=clock.now,
    )
    database = Database(f"sqlite:///{tmp_path / 'cooldown.db'}")
    database.create_all()
    service = AlertService(detector, clock=clock.now)

    def sample(index: int) -> LogSample:
        return LogSample(
            log_id=f"cooldown-{index}",
            timestamp=clock.now(),
            service="auth-service",
            level="ERROR",
            response_time_ms=100,
        )

    with database.session() as session:
        for index in range(5):
            service.process(session, sample(index))
        assert session.scalar(select(func.count(Alert.id))) == 2

        clock.advance(10)
        for index in range(5, 10):
            service.process(session, sample(index))
        assert session.scalar(select(func.count(Alert.id))) == 2

        clock.advance(61)
        for index in range(10, 15):
            service.process(session, sample(index))
        assert session.scalar(select(func.count(Alert.id))) == 4

    database.dispose()
