"""Shared FastAPI dependencies."""

from __future__ import annotations

from typing import Iterator

from fastapi import Request
from sqlalchemy.orm import Session

from app.database import Database
from app.processor.alert_service import AlertService
from app.processor.detector import AnomalyDetector


def get_session(request: Request) -> Iterator[Session]:
    database: Database = request.app.state.database
    with database.session() as session:
        yield session


def get_detector(request: Request) -> AnomalyDetector:
    return request.app.state.detector


def get_alert_service(request: Request) -> AlertService:
    return request.app.state.alert_service
