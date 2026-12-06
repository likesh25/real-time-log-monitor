"""Real-time WebSocket feed tests."""

from __future__ import annotations


def test_websocket_receives_new_log(client, log_factory):
    payload = log_factory(message="websocket-log")

    with client.websocket_connect("/ws/live") as websocket:
        connected = websocket.receive_json()
        assert connected["type"] == "connected"

        response = client.post("/logs", json=payload)
        assert response.status_code == 201

        event = websocket.receive_json()
        assert event["type"] == "log"
        assert event["data"]["log_id"] == payload["log_id"]
        assert event["data"]["message"] == "websocket-log"


def test_websocket_ping_pong(client):
    with client.websocket_connect("/ws/live") as websocket:
        assert websocket.receive_json()["type"] == "connected"

        websocket.send_text("ping")
        pong = websocket.receive_json()

        assert pong["type"] == "pong"
