"""Simulated application log generator.

Generates realistic-looking log entries and sends them to the ingestion API.

The original public helpers (``SERVICES``, ``LOG_CONFIG``, ``API_URL``,
``generate_log`` and ``start_generator``) are preserved for backward
compatibility. New behaviour is opt-in through CLI flags or environment
variables.
"""

from __future__ import annotations

import argparse
import logging
import os
import random
import signal
import sys
import threading
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Callable, Mapping, Sequence

import requests

LOGGER = logging.getLogger("log_generator")

SERVICES = [
    "auth-service",
    "payment-service",
    "user-service",
    "inventory-service",
    "api-gateway",
]

LOG_CONFIG: dict[str, dict[str, Any]] = {
    "INFO": {
        "messages": [
            "Request processed successfully",
            "User logged in successfully",
            "Database connection established",
            "API request received",
            "Inventory updated successfully",
        ],
        "status_codes": [200, 200, 201],
        "response_times": (20, 500),
    },
    "WARNING": {
        "messages": [
            "Unusual activity detected",
            "Request rate approaching limit",
            "High response latency detected",
        ],
        "status_codes": [200, 429, 429],
        "response_times": (500, 1500),
    },
    "ERROR": {
        "messages": [
            "Database connection timeout",
            "Payment processing failed",
            "Authentication service unavailable",
            "Internal server error",
        ],
        "status_codes": [500, 500, 503],
        "response_times": (1000, 3000),
    },
    "CRITICAL": {
        "messages": [
            "Database service is unavailable",
            "Critical system failure detected",
            "Payment service outage",
        ],
        "status_codes": [503, 503, 500],
        "response_times": (2000, 5000),
    },
}

# The original distribution: mostly healthy traffic.
NORMAL_LEVEL_WEIGHTS: Mapping[str, int] = {
    "INFO": 75,
    "WARNING": 15,
    "ERROR": 8,
    "CRITICAL": 2,
}

# Incident mode: enough failures to trigger anomaly-detection rules later.
INCIDENT_LEVEL_WEIGHTS: Mapping[str, int] = {
    "INFO": 10,
    "WARNING": 15,
    "ERROR": 50,
    "CRITICAL": 25,
}

DEFAULT_API_URL = os.getenv("LOG_API_URL", "http://localhost:8000/logs")
API_URL = DEFAULT_API_URL  # Backward-compatible module-level constant

LOG_LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")


def _env_number(
    name: str,
    default: int | float,
    cast: Callable[[str], int | float],
) -> int | float:
    """Read a numeric environment variable, falling back safely on bad input."""
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return cast(raw)
    except (TypeError, ValueError):
        LOGGER.warning(
            "Ignoring invalid %s=%r; using default %s", name, raw, default
        )
        return default


def _positive_float(value: str) -> float:
    """argparse type: a float greater than zero."""
    try:
        number = float(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError(f"{value!r} is not a number") from error
    if number <= 0:
        raise argparse.ArgumentTypeError("value must be greater than zero")
    return number


def _non_negative_int(value: str) -> int:
    """argparse type: an integer of zero or more."""
    try:
        number = int(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError(f"{value!r} is not an integer") from error
    if number < 0:
        raise argparse.ArgumentTypeError("value cannot be negative")
    return number


@dataclass(frozen=True)
class GeneratorConfig:
    """Validated runtime settings for the generator."""

    api_url: str = DEFAULT_API_URL
    interval: float = 1.0
    count: int = 0
    timeout: float = 5.0
    retries: int = 2
    backoff_base: float = 0.5
    incident: bool = False
    seed: int | None = None
    log_level: str = "INFO"

    def __post_init__(self) -> None:
        if not self.api_url:
            raise ValueError("api_url cannot be empty")
        if self.interval <= 0:
            raise ValueError("interval must be greater than zero")
        if self.count < 0:
            raise ValueError("count cannot be negative")
        if self.timeout <= 0:
            raise ValueError("timeout must be greater than zero")
        if self.retries < 0:
            raise ValueError("retries cannot be negative")
        if self.backoff_base < 0:
            raise ValueError("backoff_base cannot be negative")


def generate_log(
    *,
    incident: bool = False,
    rng: Any | None = None,
) -> dict[str, Any]:
    """Generate one log entry.

    Args:
        incident: Bias levels toward ERROR/CRITICAL to simulate an outage.
        rng: Optional ``random.Random`` instance for deterministic tests.
            Defaults to the ``random`` module.
    """
    generator = rng if rng is not None else random
    weights = INCIDENT_LEVEL_WEIGHTS if incident else NORMAL_LEVEL_WEIGHTS
    levels = list(weights)
    level = generator.choices(
        levels, weights=[weights[name] for name in levels], k=1
    )[0]

    config = LOG_CONFIG[level]

    return {
        "log_id": str(uuid.uuid4()),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "service": generator.choice(SERVICES),
        "level": level,
        "message": generator.choice(config["messages"]),
        "status_code": generator.choice(config["status_codes"]),
        "response_time_ms": generator.randint(*config["response_times"]),
    }


def send_log(
    session: requests.Session,
    log: Mapping[str, Any],
    *,
    api_url: str = API_URL,
    timeout: float = 5.0,
    max_retries: int = 2,
    backoff_base: float = 0.5,
    sleep: Callable[[float], None] = time.sleep,
) -> bool:
    """POST one log with retries for transient failures.

    Returns ``True`` when the API accepted the log, otherwise ``False``.
    ``4xx`` responses are not retried because the payload itself is invalid.
    """
    for attempt in range(max_retries + 1):
        try:
            response = session.post(api_url, json=log, timeout=timeout)
        except requests.RequestException as error:
            LOGGER.warning(
                "Request failed (attempt %d/%d): %s",
                attempt + 1,
                max_retries + 1,
                error,
            )
        else:
            if 200 <= response.status_code < 300:
                LOGGER.info(
                    "[SENT] %s | %s | HTTP %s",
                    log["level"],
                    log["service"],
                    log["status_code"],
                )
                return True

            body = getattr(response, "text", "")
            if 400 <= response.status_code < 500:
                LOGGER.error(
                    "[REJECTED] API returned %s: %s",
                    response.status_code,
                    body[:200],
                )
                return False

            LOGGER.warning(
                "[RETRYABLE] API returned %s (attempt %d/%d)",
                response.status_code,
                attempt + 1,
                max_retries + 1,
            )

        if attempt < max_retries:
            delay = backoff_base * (2**attempt)
            LOGGER.info("Retrying in %.2fs...", delay)
            sleep(delay)

    LOGGER.error("[FAILED] Giving up after %d attempt(s)", max_retries + 1)
    return False


def run_generator(
    config: GeneratorConfig,
    *,
    session: requests.Session | None = None,
    sleep: Callable[[float], None] = time.sleep,
    rng: Any | None = None,
    stop_event: threading.Event | None = None,
) -> int:
    """Run the generator loop and return the number of successfully sent logs.

    ``stop_event`` allows graceful shutdown from a signal handler. When no
    ``rng`` is supplied and ``config.seed`` is set, a seeded generator is used.
    """
    owns_session = session is None
    active_session = session if session is not None else requests.Session()
    active_rng = rng
    if active_rng is None and config.seed is not None:
        active_rng = random.Random(config.seed)

    sent = 0
    attempted = 0

    try:
        while config.count == 0 or attempted < config.count:
            if stop_event is not None and stop_event.is_set():
                break

            log = generate_log(incident=config.incident, rng=active_rng)
            if send_log(
                active_session,
                log,
                api_url=config.api_url,
                timeout=config.timeout,
                max_retries=config.retries,
                backoff_base=config.backoff_base,
                sleep=sleep,
            ):
                sent += 1
            attempted += 1

            # Avoid an unnecessary sleep after the final requested log.
            if config.count != 0 and attempted >= config.count:
                break

            if stop_event is not None:
                if stop_event.wait(config.interval):
                    break
            else:
                sleep(config.interval)
    except KeyboardInterrupt:
        LOGGER.info("Interrupted by user; shutting down.")
    finally:
        if owns_session:
            active_session.close()

    LOGGER.info("Summary: sent %d log(s) in %d attempt(s)", sent, attempted)
    return sent


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse CLI arguments, using environment variables as defaults."""
    parser = argparse.ArgumentParser(
        description="Generate simulated application logs and send them to "
        "the ingestion API."
    )
    parser.add_argument(
        "--api-url",
        default=os.getenv("LOG_API_URL", DEFAULT_API_URL),
        help="Ingestion endpoint (default: %(default)s)",
    )
    parser.add_argument(
        "--interval",
        type=_positive_float,
        default=_env_number("LOG_INTERVAL", 1.0, float),
        help="Seconds between logs (default: %(default)s)",
    )
    parser.add_argument(
        "--count",
        type=_non_negative_int,
        default=0,
        help="Number of logs to attempt, 0 = run forever (default: %(default)s)",
    )
    parser.add_argument(
        "--timeout",
        type=_positive_float,
        default=_env_number("LOG_TIMEOUT", 5.0, float),
        help="Request timeout in seconds (default: %(default)s)",
    )
    parser.add_argument(
        "--retries",
        type=_non_negative_int,
        default=int(_env_number("LOG_RETRIES", 2, int)),
        help="Retries for transient failures (default: %(default)s)",
    )
    parser.add_argument(
        "--backoff-base",
        type=_positive_float,
        default=0.5,
        help="Base delay for exponential backoff (default: %(default)s)",
    )
    parser.add_argument(
        "--incident",
        action="store_true",
        help="Bias log levels toward ERROR/CRITICAL",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=None,
        help="Seed the random generator for reproducible runs",
    )
    parser.add_argument(
        "--log-level",
        default=os.getenv("LOG_LEVEL", "INFO").upper(),
        choices=LOG_LEVELS,
        help="Application log level (default: %(default)s)",
    )
    return parser.parse_args(argv)


def configure_logging(level: str = "INFO") -> None:
    """Configure a consistent, timestamped log format for CLI runs."""
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def _install_stop_handlers(
    stop_event: threading.Event,
) -> dict[int, Any]:
    """Install SIGINT/SIGTERM handlers, returning previous handlers."""
    previous: dict[int, Any] = {}

    def request_stop(signum: int, _frame: Any) -> None:
        LOGGER.info("Received signal %s; stopping...", signum)
        stop_event.set()

    for name in ("SIGINT", "SIGTERM"):
        sig = getattr(signal, name, None)
        if sig is None:
            continue
        try:
            previous[sig] = signal.signal(sig, request_stop)
        except (ValueError, OSError):
            # Signals can only be installed from the main thread on some
            # platforms; Ctrl+C / KeyboardInterrupt still works as a fallback.
            LOGGER.debug("Could not install handler for %s", name)

    return previous


def _restore_handlers(previous: Mapping[int, Any]) -> None:
    for sig, handler in previous.items():
        try:
            signal.signal(sig, handler)
        except (ValueError, OSError):
            pass


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point."""
    try:
        from dotenv import load_dotenv

        load_dotenv()
    except ImportError:  # pragma: no cover - python-dotenv is optional
        pass

    args = parse_args(argv)
    configure_logging(args.log_level)

    try:
        config = GeneratorConfig(**vars(args))
    except ValueError as error:
        LOGGER.error("Invalid configuration: %s", error)
        return 2

    LOGGER.info("Starting Real-Time Log Generator...")
    LOGGER.info("Sending logs to: %s", config.api_url)
    LOGGER.info(
        "Mode: %s | interval: %ss | count: %s",
        "INCIDENT" if config.incident else "normal",
        config.interval,
        config.count or "unlimited",
    )

    stop_event = threading.Event()
    previous_handlers = _install_stop_handlers(stop_event)
    try:
        run_generator(config, stop_event=stop_event)
    finally:
        _restore_handlers(previous_handlers)

    LOGGER.info("Log generator stopped.")
    return 0


def start_generator(api_url: str = API_URL) -> None:
    """Backward-compatible entry point retained from the original script."""
    main(["--api-url", api_url])


if __name__ == "__main__":
    sys.exit(main())
