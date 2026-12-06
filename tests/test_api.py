"""API baseline, validation and ingestion tests."""

from __future__ import annotations

import copy

import pytest


def test_home_returns_service_banner(client):
    response = client.get("/")

    assert response.status_code == 200
    assert response.json() == {
        "message": "Real-Time Log Monitoring API is running",
        "status": "healthy",
    }


def test_health_check_is_backward_compatible(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "healthy",
        "service": "log-ingestion-api",
    }


def test_readiness_reports_database_and_detector(client):
    response = client.get("/health/ready")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ready"
    assert body["database"] == "ok"
    assert body["detector"] == "ok"


def test_request_id_is_returned(client):
    response = client.get("/health", headers={"X-Request-ID": "test-request-123"})

    assert response.headers["X-Request-ID"] == "test-request-123"


def test_get_logs_is_empty_initially(client):
    response = client.get("/logs")

    assert response.status_code == 200
    assert response.json()["total_logs"] == 0
    assert response.json()["logs"] == []


def test_post_valid_log_stores_it(client, log_factory):
    payload = log_factory(level="ERROR", status_code=500, message="boom")

    response = client.post("/logs", json=payload)

    assert response.status_code == 201
    body = response.json()
    assert body["message"] == "Log received successfully"
    assert body["log_id"] == payload["log_id"]
    assert body["total_logs_received"] == 1
    assert body["duplicate"] is False

    stored = client.get("/logs").json()
    assert stored["total_logs"] == 1
    assert stored["logs"][0]["service"] == "auth-service"
    assert stored["logs"][0]["level"] == "ERROR"


def test_duplicate_log_id_is_idempotent(client, log_factory):
    payload = log_factory()

    first = client.post("/logs", json=payload)
    second = client.post("/logs", json=payload)

    assert first.status_code == 201
    assert second.status_code == 200
    assert second.json()["duplicate"] is True
    assert second.json()["total_logs_received"] == 1
    assert client.get("/logs").json()["total_logs"] == 1


def test_get_single_log_and_missing_log(client, log_factory):
    payload = log_factory()
    client.post("/logs", json=payload)

    found = client.get(f"/logs/{payload['log_id']}")
    missing = client.get("/logs/00000000-0000-0000-0000-000000000000")

    assert found.status_code == 200
    assert found.json()["log_id"] == payload["log_id"]
    assert missing.status_code == 404


def test_log_filtering_search_and_pagination(client, log_factory):
    for index in range(8):
        client.post(
            "/logs",
            json=log_factory(
                service="auth-service" if index % 2 == 0 else "payment-service",
                level="INFO" if index % 2 == 0 else "ERROR",
                message=f"message-{index}",
                status_code=200 if index % 2 == 0 else 500,
            ),
        )

    by_service = client.get("/logs?service=auth-service").json()
    by_level = client.get("/logs?level=ERROR").json()
    by_search = client.get("/logs?search=message-7").json()
    page = client.get("/logs?limit=3&offset=6").json()

    assert by_service["total_logs"] == 4
    assert by_level["total_logs"] == 4
    assert by_search["total_logs"] == 1
    assert len(page["logs"]) == 2
    assert page["has_more"] is False

    first_page = client.get("/logs?limit=3&offset=0").json()
    assert first_page["has_more"] is True


@pytest.mark.parametrize(
    "field,value",
    [
        ("log_id", "not-a-uuid"),
        ("level", "DEBUG"),
        ("status_code", 99),
        ("status_code", 600),
        ("response_time_ms", -1),
        ("service", ""),
        ("message", ""),
    ],
)
def test_invalid_fields_return_422(client, log_factory, field, value):
    payload = log_factory()
    payload[field] = value

    response = client.post("/logs", json=payload)

    assert response.status_code == 422


def test_missing_required_fields_return_422(client):
    response = client.post("/logs", json={"log_id": "11111111-1111-1111-1111-111111111111"})

    assert response.status_code == 422
    missing = {error["loc"][-1] for error in response.json()["detail"]}
    assert {"timestamp", "service", "level", "message"}.issubset(missing)


def test_naive_timestamp_is_treated_as_utc(client, log_factory):
    payload = log_factory(timestamp="2026-12-06T10:00:00")

    response = client.post("/logs", json=payload)

    assert response.status_code == 201
    stored = client.get("/logs").json()["logs"][0]
    assert stored["timestamp"].endswith("Z")
