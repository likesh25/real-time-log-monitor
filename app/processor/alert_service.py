"""Persist detector findings as alerts, applying a cooldown per alert key."""

from __future__ import annotations

import threading
from datetime import datetime, timedelta
from typing import Callable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Alert
from app.processor.detector import AnomalyDetector, LogSample
from app.time_utils import to_storage, utcnow


class AlertService:
    """Turn anomaly candidates into de-duplicated database alerts.

    The cooldown is checked against persisted alerts, so it also survives an
    application restart. A process-local lock prevents two concurrent requests
    from creating the same alert at the same moment.
    """

    def __init__(
        self,
        detector: AnomalyDetector,
        clock: Callable[[], datetime] = utcnow,
    ) -> None:
        self.detector = detector
        self._clock = clock
        self._lock = threading.Lock()

    def process(self, session: Session, sample: LogSample) -> list[Alert]:
        candidates = self.detector.add(sample)
        if not candidates:
            return []

        created: list[Alert] = []
        with self._lock:
            now = self._clock()
            cooldown = self.detector.config.cooldown_seconds
            cutoff = to_storage(now - timedelta(seconds=cooldown))

            for candidate in candidates:
                recent_id = session.scalar(
                    select(Alert.id)
                    .where(
                        Alert.dedup_key == candidate.dedup_key,
                        Alert.created_at >= cutoff,
                    )
                    .limit(1)
                )
                if recent_id is not None:
                    continue

                alert = Alert(
                    dedup_key=candidate.dedup_key,
                    alert_type=candidate.alert_type,
                    severity=candidate.severity,
                    scope=candidate.scope,
                    service=candidate.service,
                    message=candidate.message,
                    metric_value=candidate.metric_value,
                    threshold=candidate.threshold,
                    window_seconds=candidate.window_seconds,
                    details=candidate.details,
                    created_at=to_storage(now),
                    acknowledged=False,
                )
                session.add(alert)
                created.append(alert)

            if created:
                try:
                    session.commit()
                except Exception:
                    session.rollback()
                    raise

        return created
