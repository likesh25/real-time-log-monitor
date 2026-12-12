"""Persistent global alert-notification setting.

The setting is centralized so the FastAPI application and the CloudWatch Logs
Lambda can agree on whether user alert notifications should be delivered.

In AWS the source of truth is an item in the existing DynamoDB alert-cooldown
table, which avoids introducing a new paid service. Local development uses a
small JSON file next to the SQLite database volume. The default is ON so
existing installations keep their current behaviour until the dashboard
changes the setting explicitly.
"""

from __future__ import annotations

import json
import logging
import os
import threading
from dataclasses import dataclass, replace
from datetime import datetime
from pathlib import Path
from typing import Protocol

from app.config import Settings
from app.time_utils import from_storage, iso_z, utcnow

logger = logging.getLogger(__name__)

# Shared with aws/lambda/lambda_function.py. Keep both constants in sync.
SETTINGS_KEY = "__config__#alert_notifications"
DEFAULT_ENABLED = True


class NotificationSettingsError(RuntimeError):
    """Raised when the persisted setting cannot be written."""


@dataclass(frozen=True)
class NotificationSetting:
    enabled: bool = DEFAULT_ENABLED
    updated_at: datetime | None = None
    updated_by: str | None = None
    source: str = "default"


class SettingsBackend(Protocol):
    source: str

    def load(self) -> NotificationSetting:
        ...

    def save(self, setting: NotificationSetting) -> None:
        ...


def _parse_bool(value: object, default: bool = DEFAULT_ENABLED) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized in {"true", "1", "yes", "on"}:
            return True
        if normalized in {"false", "0", "no", "off"}:
            return False
    return default


def _parse_datetime(value: object) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        return from_storage(datetime.fromisoformat(value.replace("Z", "+00:00")))
    except ValueError:
        return None


class FileSettingsBackend:
    """File-backed setting used for local development and tests."""

    source = "file"

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path).expanduser()

    def load(self) -> NotificationSetting:
        try:
            with self.path.open("r", encoding="utf-8") as handle:
                payload = json.load(handle)
        except FileNotFoundError:
            return NotificationSetting(source=self.source)
        except (OSError, json.JSONDecodeError):
            logger.warning(
                "Could not read notification setting file %s; using default ON",
                self.path,
                exc_info=True,
            )
            return NotificationSetting(source=self.source)

        if not isinstance(payload, dict):
            return NotificationSetting(source=self.source)

        return NotificationSetting(
            enabled=_parse_bool(payload.get("enabled")),
            updated_at=_parse_datetime(payload.get("updated_at")),
            updated_by=(
                str(payload["updated_by"])
                if payload.get("updated_by") is not None
                else None
            ),
            source=self.source,
        )

    def save(self, setting: NotificationSetting) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(f"{self.path.suffix}.tmp")
        payload = {
            "enabled": setting.enabled,
            "updated_at": iso_z(setting.updated_at or utcnow()),
            "updated_by": setting.updated_by,
        }
        with temporary.open("w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2, sort_keys=True)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, self.path)


class DynamoDBSettingsBackend:
    """DynamoDB-backed setting stored in the existing cooldown table."""

    source = "dynamodb"

    def __init__(self, table_name: str, region: str | None = None) -> None:
        self.table_name = table_name
        self.region = region
        self._client = None

    def _get_client(self):
        if self._client is None:
            import boto3

            kwargs = {"region_name": self.region} if self.region else {}
            self._client = boto3.client("dynamodb", **kwargs)
        return self._client

    def load(self) -> NotificationSetting:
        response = self._get_client().get_item(
            TableName=self.table_name,
            Key={"alert_key": {"S": SETTINGS_KEY}},
            ConsistentRead=True,
        )
        item = response.get("Item") or {}
        if not item:
            return NotificationSetting(source=self.source)

        enabled_value = item.get("enabled")
        if isinstance(enabled_value, dict):
            enabled = _parse_bool(
                enabled_value.get("BOOL", enabled_value.get("S"))
            )
        else:
            enabled = _parse_bool(enabled_value)

        updated_value = item.get("updated_at")
        updated_at = None
        if isinstance(updated_value, dict):
            updated_at = _parse_datetime(
                updated_value.get("S", updated_value.get("N"))
            )

        updated_by_value = item.get("updated_by")
        updated_by = None
        if isinstance(updated_by_value, dict) and updated_by_value.get("S"):
            updated_by = str(updated_by_value["S"])

        return NotificationSetting(
            enabled=enabled,
            updated_at=updated_at,
            updated_by=updated_by,
            source=self.source,
        )

    def save(self, setting: NotificationSetting) -> None:
        timestamp = setting.updated_at or utcnow()
        item = {
            "alert_key": {"S": SETTINGS_KEY},
            "enabled": {"BOOL": bool(setting.enabled)},
            "updated_at": {"S": iso_z(timestamp)},
        }
        if setting.updated_by:
            item["updated_by"] = {"S": setting.updated_by}

        # Deliberately do not write expires_at: the table's TTL must never
        # delete the persistent configuration item.
        self._get_client().put_item(
            TableName=self.table_name,
            Item=item,
        )


class NotificationSettingsStore:
    """Thread-safe access point with last-known-good fallback."""

    def __init__(self, backend: SettingsBackend) -> None:
        self._backend = backend
        self._lock = threading.Lock()
        self._cached = NotificationSetting(source=backend.source)

    def get(self) -> NotificationSetting:
        try:
            setting = self._backend.load()
        except Exception:
            logger.exception(
                "Could not read alert notification setting from %s; "
                "using last-known value",
                self._backend.source,
            )
            with self._lock:
                return replace(self._cached, source=f"{self._backend.source}-cached")

        with self._lock:
            self._cached = setting
        return setting

    def is_enabled(self) -> bool:
        return self.get().enabled

    def update(self, enabled: bool, updated_by: str | None = None) -> NotificationSetting:
        setting = NotificationSetting(
            enabled=enabled,
            updated_at=utcnow(),
            updated_by=updated_by,
            source=self._backend.source,
        )
        with self._lock:
            try:
                self._backend.save(setting)
            except Exception as exc:
                logger.exception("Could not persist alert notification setting")
                raise NotificationSettingsError(
                    "Alert notification setting could not be saved"
                ) from exc
            self._cached = setting
        return setting


def build_notification_settings_store(settings: Settings) -> NotificationSettingsStore:
    table_name = (settings.alert_notifications_table or "").strip()
    if table_name:
        backend: SettingsBackend = DynamoDBSettingsBackend(
            table_name,
            (settings.alert_notifications_region or "").strip() or None,
        )
    else:
        backend = FileSettingsBackend(settings.alert_notifications_file)
    return NotificationSettingsStore(backend)
