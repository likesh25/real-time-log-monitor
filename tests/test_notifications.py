"""Global alert-notification setting tests."""

from __future__ import annotations

from fastapi.testclient import TestClient
from types import SimpleNamespace
from unittest.mock import MagicMock

from app.main import create_app
from app.notification_settings import (
    DynamoDBSettingsBackend,
    NotificationSetting,
    SETTINGS_KEY,
)
from app.processor.slack_notifier import SlackNotifier


class FakeResponse:
    def raise_for_status(self) -> None:
        return None


def _error_logs(client, log_factory, count: int, offset: int = 0) -> None:
    for index in range(count):
        response = client.post(
            "/logs",
            json=log_factory(
                level="ERROR",
                status_code=500,
                message=f"notification-error-{offset + index}",
                response_time_ms=100,
            ),
        )
        assert response.status_code == 201


def test_notifications_default_to_on(client):
    response = client.get("/notifications")

    assert response.status_code == 200
    body = response.json()
    assert body["enabled"] is True
    assert body["updated_at"] is None
    assert body["source"] == "file"


def test_notification_setting_persists_across_restarts(settings):
    app_one = create_app(settings)
    with TestClient(app_one) as client:
        updated = client.put(
            "/notifications",
            json={"enabled": False, "updated_by": "pytest"},
        )
        assert updated.status_code == 200
        assert updated.json()["enabled"] is False
        assert updated.json()["updated_by"] == "pytest"

    app_two = create_app(settings)
    with TestClient(app_two) as client:
        persisted = client.get("/notifications").json()
        assert persisted["enabled"] is False
        assert persisted["updated_by"] == "pytest"
        assert persisted["updated_at"] is not None


def test_dynamodb_backend_reads_and_writes_shared_item():
    fake = MagicMock()
    backend = DynamoDBSettingsBackend("cooldown-table", "ap-south-1")
    backend._client = fake

    fake.get_item.return_value = {}
    assert backend.load().enabled is True

    fake.get_item.return_value = {
        "Item": {
            "enabled": {"BOOL": False},
            "updated_at": {"S": "2026-01-01T00:00:00.000Z"},
            "updated_by": {"S": "dashboard"},
        }
    }
    loaded = backend.load()
    assert loaded.enabled is False
    assert loaded.updated_by == "dashboard"
    assert loaded.updated_at is not None

    backend.save(NotificationSetting(enabled=False, updated_by="dashboard"))
    saved = fake.put_item.call_args.kwargs
    assert saved["TableName"] == "cooldown-table"
    assert saved["Item"]["alert_key"] == {"S": SETTINGS_KEY}
    assert saved["Item"]["enabled"] == {"BOOL": False}
    # The TTL attribute must never be written for the settings item.
    assert "expires_at" not in saved["Item"]


def test_slack_notifier_respects_global_setting(monkeypatch):
    calls: list[dict] = []

    def fake_post(url, json, timeout):
        calls.append({"url": url, "json": json, "timeout": timeout})
        return FakeResponse()

    monkeypatch.setattr("app.processor.slack_notifier.requests.post", fake_post)
    alert = SimpleNamespace(
        id=1,
        severity="high",
        alert_type="high_error_rate",
        service="auth-service",
        message="too many failures",
        metric_value=0.5,
        threshold=0.3,
        window_seconds=60,
    )

    suppressed = SlackNotifier(
        "https://hooks.example.invalid/test",
        enabled_provider=lambda: False,
    )
    suppressed.notify(alert)
    assert calls == []

    enabled = SlackNotifier(
        "https://hooks.example.invalid/test",
        enabled_provider=lambda: True,
    )
    enabled.notify(alert)
    assert len(calls) == 1
    assert "too many failures" in calls[0]["json"]["text"]


def test_off_suppresses_slack_but_keeps_ingestion_alerts_and_cooldown(
    client, log_factory, monkeypatch
):
    calls: list[dict] = []

    def fake_post(url, json, timeout):
        calls.append({"url": url, "json": json, "timeout": timeout})
        return FakeResponse()

    monkeypatch.setattr("app.processor.slack_notifier.requests.post", fake_post)
    client.app.state.slack_notifier.webhook_url = "https://hooks.example.invalid/test"

    off = client.put("/notifications", json={"enabled": False})
    assert off.status_code == 200

    _error_logs(client, log_factory, 5)
    assert calls == []
    assert client.get("/logs").json()["total_logs"] == 5
    assert client.get("/alerts").json()["total"] == 2

    # The existing cooldown/deduplication still applies while notifications
    # are disabled.
    _error_logs(client, log_factory, 5, offset=5)
    assert client.get("/logs").json()["total_logs"] == 10
    assert client.get("/alerts").json()["total"] == 2


def test_on_delivers_slack_notifications(client, log_factory, monkeypatch):
    calls: list[dict] = []

    def fake_post(url, json, timeout):
        calls.append({"url": url, "json": json, "timeout": timeout})
        return FakeResponse()

    monkeypatch.setattr("app.processor.slack_notifier.requests.post", fake_post)
    client.app.state.slack_notifier.webhook_url = "https://hooks.example.invalid/test"

    assert client.get("/notifications").json()["enabled"] is True

    _error_logs(client, log_factory, 5)
    assert len(calls) == 2
    assert client.get("/alerts").json()["total"] == 2
