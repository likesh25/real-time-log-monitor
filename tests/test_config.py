"""Detection configuration endpoint tests."""

from __future__ import annotations


def test_get_config_returns_persisted_defaults(client):
    response = client.get("/config")

    assert response.status_code == 200
    body = response.json()
    assert body["window_seconds"] == 60
    assert body["min_samples"] == 5
    assert body["error_rate_threshold"] == 0.30
    assert body["cooldown_seconds"] == 300


def test_partial_config_update_and_detector_refresh(client):
    updated = client.put(
        "/config",
        json={
            "window_seconds": 120,
            "error_rate_threshold": 0.5,
            "cooldown_seconds": 600,
        },
    )

    assert updated.status_code == 200
    assert updated.json()["window_seconds"] == 120
    assert updated.json()["error_rate_threshold"] == 0.5
    # Unspecified fields keep their previous values.
    assert updated.json()["min_samples"] == 5

    anomaly_body = client.get("/anomalies/stats").json()
    assert anomaly_body["window_seconds"] == 120
    assert anomaly_body["config"]["error_rate_threshold"] == 0.5
    assert anomaly_body["config"]["cooldown_seconds"] == 600


def test_invalid_config_is_rejected(client):
    empty = client.put("/config", json={})
    too_high = client.put("/config", json={"error_rate_threshold": 2.0})
    too_small = client.put("/config", json={"window_seconds": 1})
    unknown = client.put("/config", json={"unknown_field": 1})

    assert empty.status_code == 422
    assert too_high.status_code == 422
    assert too_small.status_code == 422
    assert unknown.status_code == 422

    # Rejected updates must not change the persisted configuration.
    assert client.get("/config").json()["error_rate_threshold"] == 0.30
