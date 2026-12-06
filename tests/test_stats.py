"""Statistics and anomaly endpoint tests."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone


def test_overview_and_service_stats(client, log_factory):
    for index in range(3):
        client.post(
            "/logs",
            json=log_factory(service="auth-service", level="INFO", message=f"ok-{index}"),
        )
    for index in range(2):
        client.post(
            "/logs",
            json=log_factory(
                service="payment-service",
                level="ERROR",
                status_code=500,
                message=f"failed-{index}",
                response_time_ms=800,
            ),
        )

    overview = client.get("/stats/overview?window_seconds=300").json()
    assert overview["total_logs"] == 5
    assert overview["levels"]["INFO"] == 3
    assert overview["levels"]["ERROR"] == 2
    assert overview["error_rate"] == 0.4
    assert overview["service_count"] == 2
    assert overview["all_time_total_logs"] == 5

    services = client.get("/stats/services?window_seconds=300").json()
    by_name = {entry["service"]: entry for entry in services["services"]}
    assert by_name["auth-service"]["health"] == "healthy"
    assert by_name["payment-service"]["health"] == "degraded"
    assert by_name["payment-service"]["errors"] == 2


def test_timeseries_returns_aligned_buckets(client, log_factory):
    for index in range(4):
        client.post("/logs", json=log_factory(message=f"bucket-{index}"))

    response = client.get("/stats/timeseries?window_seconds=300&bucket_seconds=60")
    assert response.status_code == 200
    body = response.json()
    assert len(body["buckets"]) == 5
    assert sum(bucket["total"] for bucket in body["buckets"]) == 4
    assert body["buckets"][-1]["timestamp"].endswith("Z")


def test_timeseries_rejects_invalid_bucket_sizes(client):
    assert client.get("/stats/timeseries?window_seconds=20&bucket_seconds=60").status_code == 422
    assert (
        client.get("/stats/timeseries?window_seconds=604800&bucket_seconds=5").status_code
        == 422
    )


def test_timeseries_filters_by_service(client, log_factory):
    for index in range(3):
        client.post(
            "/logs",
            json=log_factory(service="auth-service", level="INFO", message=f"auth-{index}"),
        )
    for index in range(2):
        client.post(
            "/logs",
            json=log_factory(
                service="payment-service",
                level="ERROR",
                status_code=500,
                message=f"pay-{index}",
            ),
        )

    response = client.get(
        "/stats/timeseries?window_seconds=300&bucket_seconds=60&service=auth-service"
    )
    assert response.status_code == 200
    body = response.json()
    assert sum(bucket["total"] for bucket in body["buckets"]) == 3
    assert all(bucket["levels"]["ERROR"] == 0 for bucket in body["buckets"])

    payment = client.get(
        "/stats/timeseries?window_seconds=300&bucket_seconds=60&service=payment-service"
    ).json()
    assert sum(bucket["total"] for bucket in payment["buckets"]) == 2
    assert sum(bucket["levels"]["ERROR"] for bucket in payment["buckets"]) == 2



def test_anomaly_stats_reports_rule_state(client, log_factory):
    for index in range(5):
        client.post(
            "/logs",
            json=log_factory(
                level="ERROR",
                status_code=500,
                message=f"error-{index}",
                response_time_ms=100,
            ),
        )

    body = client.get("/anomalies/stats").json()
    assert body["window_seconds"] == 60
    assert body["global_scope"]["metrics"]["total"] == 5
    assert len(body["global_scope"]["rules"]) == 3

    rules = {rule["alert_type"]: rule for rule in body["global_scope"]["rules"]}
    assert rules["high_error_rate"]["triggered"] is True
    assert rules["critical_rate"]["triggered"] is False
    assert rules["high_latency"]["triggered"] is False
    assert any(scope["service"] == "auth-service" for scope in body["services"])


def test_anomaly_stats_below_minimum_samples(client, log_factory):
    client.post("/logs", json=log_factory(level="ERROR", status_code=500))

    body = client.get("/anomalies/stats").json()
    for rule in body["global_scope"]["rules"]:
        assert rule["sample_sufficient"] is False
        assert rule["triggered"] is False


def test_overview_window_excludes_old_logs(client, log_factory):
    old_timestamp = (datetime.now(timezone.utc) - timedelta(hours=2)).isoformat()
    client.post("/logs", json=log_factory(timestamp=old_timestamp))

    overview = client.get("/stats/overview?window_seconds=300").json()
    assert overview["total_logs"] == 0
    assert overview["all_time_total_logs"] == 1
