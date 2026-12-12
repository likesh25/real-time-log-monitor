"""Shared fixtures for the backend test suite."""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


@pytest.fixture
def settings(tmp_path) -> Settings:
    return Settings(
        _env_file=None,
        environment="test",
        database_url=f"sqlite:///{tmp_path / 'test.db'}",
        log_level="WARNING",
        log_format="text",
        detection_window_seconds=60,
        detection_min_samples=5,
        detection_error_rate_threshold=0.30,
        detection_critical_rate_threshold=0.10,
        detection_latency_p95_threshold_ms=1500,
        detection_cooldown_seconds=300,
        alert_notifications_file=str(tmp_path / "alert_notifications.json"),
    )


@pytest.fixture
def application(settings: Settings):
    return create_app(settings)


@pytest.fixture
def client(application):
    with TestClient(application) as test_client:
        yield test_client


@pytest.fixture
def log_factory():
    """Build valid log payloads; pass overrides for specific scenarios."""

    def make(**overrides) -> dict:
        payload = {
            "log_id": str(uuid4()),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "service": "auth-service",
            "level": "INFO",
            "message": "Request processed successfully",
            "status_code": 200,
            "response_time_ms": 50,
        }
        payload.update(overrides)
        return payload

    return make
