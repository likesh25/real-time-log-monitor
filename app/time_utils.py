"""UTC datetime helpers used across storage and API boundaries.

SQLite does not preserve timezone information, so timestamps are stored as
naive UTC values and converted back to aware UTC values when read.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Annotated

from pydantic import PlainSerializer


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def ensure_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def to_storage(value: datetime) -> datetime:
    """Convert an aware datetime to naive UTC for SQLite storage."""
    return ensure_utc(value).replace(tzinfo=None)


def from_storage(value: datetime) -> datetime:
    """Convert a stored naive datetime back to aware UTC."""
    return ensure_utc(value)


def iso_z(value: datetime) -> str:
    return ensure_utc(value).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _serialize_datetime(value: datetime) -> str:
    return iso_z(value)


UTCDateTime = Annotated[datetime, PlainSerializer(_serialize_datetime, return_type=str)]
