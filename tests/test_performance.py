"""Performance and concurrency smoke tests."""

from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient

from app.main import create_app


def test_high_volume_sequential_ingestion(client, log_factory):
    count = 300
    started = time.perf_counter()

    for index in range(count):
        response = client.post(
            "/logs",
            json=log_factory(
                service=f"service-{index % 5}",
                message=f"volume-{index}",
                response_time_ms=20,
            ),
        )
        assert response.status_code == 201

    elapsed = time.perf_counter() - started
    body = client.get("/logs").json()
    assert body["total_logs"] == count
    assert elapsed < 20, f"ingestion took too long: {elapsed:.2f}s"


def test_concurrent_ingestion_keeps_unique_logs(settings, log_factory):
    app = create_app(settings)
    payloads = [log_factory(message=f"concurrent-{index}") for index in range(40)]

    with TestClient(app) as shared_client:
        def send(payload: dict) -> int:
            return shared_client.post("/logs", json=payload).status_code

        with ThreadPoolExecutor(max_workers=8) as pool:
            statuses = list(pool.map(send, payloads))

        assert statuses == [201] * len(payloads)
        assert shared_client.get("/logs?limit=100").json()["total_logs"] == len(payloads)
