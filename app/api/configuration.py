"""Detection threshold configuration endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.api.deps import get_session
from app.repository import (
    config_row_to_detector,
    config_row_to_schema,
    load_detection_config,
    update_detection_config,
)
from app.schemas import DetectionConfigOut, DetectionConfigUpdate

router = APIRouter(tags=["configuration"])


@router.get("/config", response_model=DetectionConfigOut)
def get_detection_config(
    request: Request,
    session: Session = Depends(get_session),
):
    row = load_detection_config(session, request.app.state.settings)
    return config_row_to_schema(row)


@router.put("/config", response_model=DetectionConfigOut)
def update_detection_configuration(
    payload: DetectionConfigUpdate,
    request: Request,
    session: Session = Depends(get_session),
):
    row = load_detection_config(session, request.app.state.settings)
    row = update_detection_config(session, row, payload)
    detector = request.app.state.detector
    detector.update_config(config_row_to_detector(row))
    data = config_row_to_schema(row)
    request.app.state.realtime.publish_threadsafe(
        {"type": "config_updated", "data": data.model_dump(mode="json")}
    )
    return data
