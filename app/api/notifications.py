"""Global alert-notification setting endpoints."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request

from app.notification_settings import (
    NotificationSetting,
    NotificationSettingsError,
)
from app.schemas import NotificationSettingsOut, NotificationSettingsUpdate

router = APIRouter(tags=["notifications"])


def _to_schema(setting: NotificationSetting) -> NotificationSettingsOut:
    return NotificationSettingsOut(
        enabled=setting.enabled,
        updated_at=setting.updated_at,
        updated_by=setting.updated_by,
        source=setting.source,
    )


@router.get("/notifications", response_model=NotificationSettingsOut)
def get_notification_settings(request: Request):
    """Return the persisted global notification state (defaults to ON)."""
    return _to_schema(request.app.state.notification_settings.get())


@router.put("/notifications", response_model=NotificationSettingsOut)
def update_notification_settings(
    payload: NotificationSettingsUpdate,
    request: Request,
):
    """Persist the global notification state used by FastAPI and Lambda."""
    try:
        setting = request.app.state.notification_settings.update(
            payload.enabled,
            payload.updated_by,
        )
    except NotificationSettingsError as exc:
        # Keep the message generic: storage errors can contain AWS details.
        raise HTTPException(
            status_code=503,
            detail="Alert notification setting could not be updated",
        ) from exc

    data = _to_schema(setting)
    request.app.state.realtime.publish_threadsafe(
        {
            "type": "notification_settings_updated",
            "data": data.model_dump(mode="json"),
        }
    )
    return data
