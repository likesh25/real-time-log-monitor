"""Unit tests for the upgraded log generator."""

from __future__ import annotations

import copy
import random
import threading
from datetime import datetime, timedelta

import pytest
import requests

from app.log_generator import generator as gen
from app.main import LogEntry

ENV_VARS = (
    "LOG_API_URL",
    "LOG_INTERVAL",
    "LOG_TIMEOUT",
    "LOG_RETRIES",
    "LOG_LEVEL",
)


class FakeResponse:
    def __init__(self, status_code: int, text: str = "") -> None:
        self.status_code = status_code
        self.text = text


class FakeSession:
    """Minimal requests.Session stand-in that returns scripted responses."""

    def __init__(self, responses: list) -> None:
        self._responses = list(responses)
        self.calls = 0
        self.payloads: list[dict] = []
        self.closed = False

    def post(self, url: str, json: dict | None = None, timeout=None):
        self.calls += 1
        response = self._responses.pop(0)
        if isinstance(response, Exception):
            raise response
        self.payloads.append(copy.deepcopy(json))
        return response

    def close(self) -> None:
        self.closed = True


def _clear_generator_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ENV_VARS:
        monkeypatch.delenv(name, raising=False)


def _fingerprint(log: dict) -> dict:
    """Fields controlled by the RNG (exclude non-deterministic id/time)."""
    return {
        key: value
        for key, value in log.items()
        if key not in {"log_id", "timestamp"}
    }


def test_generated_logs_satisfy_api_schema():
    for _ in range(100):
        log = gen.generate_log()

        entry = LogEntry(**log)
        assert entry.level in gen.LOG_CONFIG
        assert entry.service in gen.SERVICES


def test_generated_timestamp_is_timezone_aware_utc():
    timestamp = datetime.fromisoformat(gen.generate_log()["timestamp"])

    assert timestamp.tzinfo is not None
    assert timestamp.utcoffset() == timedelta(0)


def test_seeded_generation_is_reproducible():
    first = [gen.generate_log(rng=random.Random(7)) for _ in range(20)]
    second = [gen.generate_log(rng=random.Random(7)) for _ in range(20)]

    assert [_fingerprint(log) for log in first] == [
        _fingerprint(log) for log in second
    ]


def test_incident_mode_produces_more_errors():
    def failure_ratio(incident: bool) -> float:
        rng = random.Random(2026)
        logs = [gen.generate_log(incident=incident, rng=rng) for _ in range(500)]
        failures = sum(
            log["level"] in {"ERROR", "CRITICAL"} for log in logs
        )
        return failures / len(logs)

    normal_ratio = failure_ratio(False)
    incident_ratio = failure_ratio(True)

    assert normal_ratio < 0.25
    assert incident_ratio > 0.60
    assert incident_ratio > normal_ratio


def test_parse_args_uses_documented_defaults(monkeypatch):
    _clear_generator_env(monkeypatch)

    args = gen.parse_args([])

    assert args.api_url == gen.DEFAULT_API_URL
    assert args.interval == 1.0
    assert args.count == 0
    assert args.timeout == 5.0
    assert args.retries == 2
    assert args.incident is False
    assert args.seed is None
    assert args.log_level == "INFO"


def test_parse_args_reads_environment_defaults(monkeypatch):
    _clear_generator_env(monkeypatch)
    monkeypatch.setenv("LOG_INTERVAL", "2.5")
    monkeypatch.setenv("LOG_RETRIES", "4")
    monkeypatch.setenv("LOG_API_URL", "http://example.test/logs")
    monkeypatch.setenv("LOG_LEVEL", "debug")

    args = gen.parse_args([])

    assert args.interval == 2.5
    assert args.retries == 4
    assert args.api_url == "http://example.test/logs"
    assert args.log_level == "DEBUG"


def test_parse_args_accepts_overrides(monkeypatch):
    _clear_generator_env(monkeypatch)

    args = gen.parse_args(
        [
            "--api-url",
            "http://localhost:9000/logs",
            "--interval",
            "0.2",
            "--count",
            "3",
            "--incident",
            "--seed",
            "42",
            "--log-level",
            "WARNING",
        ]
    )

    assert args.api_url == "http://localhost:9000/logs"
    assert args.interval == 0.2
    assert args.count == 3
    assert args.incident is True
    assert args.seed == 42
    assert args.log_level == "WARNING"


@pytest.mark.parametrize(
    "argv",
    [
        ["--interval", "0"],
        ["--interval", "abc"],
        ["--count", "-1"],
        ["--timeout", "0"],
        ["--retries", "-1"],
        ["--log-level", "TRACE"],
    ],
)
def test_parse_args_rejects_invalid_values(argv):
    with pytest.raises(SystemExit):
        gen.parse_args(argv)


def test_config_rejects_invalid_values():
    with pytest.raises(ValueError):
        gen.GeneratorConfig(interval=0)
    with pytest.raises(ValueError):
        gen.GeneratorConfig(api_url="")


def test_send_log_returns_true_on_success():
    session = FakeSession([FakeResponse(201)])
    log = gen.generate_log()

    result = gen.send_log(session, log)

    assert result is True
    assert session.calls == 1


def test_send_log_retries_transient_failure_then_succeeds():
    session = FakeSession(
        [requests.ConnectionError("connection reset"), FakeResponse(201)]
    )
    delays: list[float] = []

    result = gen.send_log(
        session,
        gen.generate_log(),
        max_retries=2,
        backoff_base=0.5,
        sleep=delays.append,
    )

    assert result is True
    assert session.calls == 2
    assert delays == [0.5]


def test_send_log_gives_up_after_retry_budget():
    session = FakeSession(
        [FakeResponse(500), FakeResponse(503), FakeResponse(502)]
    )
    delays: list[float] = []

    result = gen.send_log(
        session,
        gen.generate_log(),
        max_retries=2,
        backoff_base=0.5,
        sleep=delays.append,
    )

    assert result is False
    assert session.calls == 3
    assert delays == [0.5, 1.0]


def test_send_log_does_not_retry_client_errors():
    session = FakeSession([FakeResponse(422, '{"detail": "invalid"}')])
    delays: list[float] = []

    result = gen.send_log(
        session,
        gen.generate_log(),
        max_retries=3,
        sleep=delays.append,
    )

    assert result is False
    assert session.calls == 1
    assert delays == []


def test_run_generator_honours_count_and_sends_valid_logs():
    session = FakeSession([FakeResponse(201) for _ in range(3)])
    delays: list[float] = []
    config = gen.GeneratorConfig(
        api_url="http://localhost:8000/logs",
        interval=0.01,
        count=3,
        retries=0,
    )

    sent = gen.run_generator(config, session=session, sleep=delays.append)

    assert sent == 3
    assert session.calls == 3
    # Sleeps happen between logs only, never after the final requested log.
    assert delays == [0.01, 0.01]
    assert len(session.payloads) == 3
    for payload in session.payloads:
        LogEntry(**payload)


def test_run_generator_stops_immediately_when_event_is_set():
    session = FakeSession([])
    stop_event = threading.Event()
    stop_event.set()

    sent = gen.run_generator(
        gen.GeneratorConfig(count=0), session=session, stop_event=stop_event
    )

    assert sent == 0
    assert session.calls == 0


class _StopAfterFirstWait:
    def __init__(self) -> None:
        self.wait_calls = 0

    def is_set(self) -> bool:
        return False

    def wait(self, timeout: float) -> bool:
        self.wait_calls += 1
        return True


def test_run_generator_stops_cleanly_between_logs():
    session = FakeSession([FakeResponse(201)])
    stopper = _StopAfterFirstWait()

    sent = gen.run_generator(
        gen.GeneratorConfig(count=0, interval=0.01),
        session=session,
        stop_event=stopper,
    )

    assert sent == 1
    assert session.calls == 1
    assert stopper.wait_calls == 1


def test_backward_compatible_entry_points_exist():
    assert callable(gen.start_generator)
    assert gen.API_URL.startswith("http")
