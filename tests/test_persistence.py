"""Persistence across application restarts."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import create_app


def test_logs_alerts_and_config_survive_restart(settings, log_factory):
    app_one = create_app(settings)
    with TestClient(app_one) as client:
        client.put("/config", json={"window_seconds": 90})
        for index in range(5):
            response = client.post(
                "/logs",
                json=log_factory(
                    level="ERROR",
                    status_code=500,
                    message=f"persisted-{index}",
                    response_time_ms=100,
                ),
            )
            assert response.status_code == 201
        logs_before = client.get("/logs").json()["total_logs"]
        alerts_before = client.get("/alerts").json()["total"]
        assert logs_before == 5
        assert alerts_before == 2

    app_two = create_app(settings)
    with TestClient(app_two) as client:
        assert client.get("/logs").json()["total_logs"] == logs_before
        assert client.get("/alerts").json()["total"] == alerts_before
        assert client.get("/config").json()["window_seconds"] == 90

        # The detector is reseeded from persisted logs on startup.
        anomalies = client.get("/anomalies/stats").json()
        assert anomalies["window_seconds"] == 90
        assert anomalies["global_scope"]["metrics"]["total"] == 5
