"""Application configuration loaded from environment variables and `.env`."""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings.

    Every field can be overridden with an environment variable of the same
    name in upper case (for example ``DATABASE_URL`` or ``LOG_LEVEL``).
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "Real-Time Log Monitoring API"
    app_version: str = "2.0.0"
    environment: str = "local"
    debug: bool = False

    database_url: str = "sqlite:///./data/logs.db"
    slack_webhook_url: str | None = None
    # Global alert-notification setting. When a DynamoDB table is configured
    # (AWS deployment), it is the centralized source of truth shared with the
    # Lambda. Otherwise a file on the persistent data volume is used.
    alert_notifications_table: str | None = None
    alert_notifications_region: str | None = None
    alert_notifications_file: str = "data/alert_notifications.json"
    log_level: str = "INFO"
    log_format: str = "json"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    frontend_dist: str = "frontend/dist"

    # Default detection thresholds. They are persisted in the database on
    # first start and can then be changed through the API / dashboard.
    detection_window_seconds: int = Field(default=60, ge=10, le=3600)
    detection_min_samples: int = Field(default=20, ge=5, le=10000)
    detection_error_rate_threshold: float = Field(default=0.30, gt=0, le=1)
    detection_critical_rate_threshold: float = Field(default=0.10, gt=0, le=1)
    detection_latency_p95_threshold_ms: float = Field(default=1500.0, gt=0)
    detection_cooldown_seconds: int = Field(default=300, ge=1, le=86400)

    @field_validator("log_format")
    @classmethod
    def validate_log_format(cls, value: str) -> str:
        normalized = value.strip().lower()
        if normalized not in {"json", "text"}:
            raise ValueError("log_format must be 'json' or 'text'")
        return normalized

    @field_validator("log_level")
    @classmethod
    def validate_log_level(cls, value: str) -> str:
        normalized = value.strip().upper()
        if normalized not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
            raise ValueError("invalid log level")
        return normalized

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return the cached settings instance."""
    return Settings()
