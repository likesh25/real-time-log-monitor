"""Send newly created anomaly alerts to Slack."""

import logging
from typing import Callable

import requests
from app.models import Alert

logger = logging.getLogger(__name__)


class SlackNotifier:
    def __init__(
        self,
        webhook_url: str | None = None,
        enabled_provider: Callable[[], bool] | None = None,
    ) -> None:
        self.webhook_url = webhook_url
        self._enabled_provider = enabled_provider

    def notify(self, alert: Alert) -> None:
        if not self.webhook_url:
            return

        if self._enabled_provider is not None and not self._enabled_provider():
            logger.info(
                "Slack notification suppressed for alert id=%s: "
                "global notifications are OFF",
                alert.id,
            )
            return

        payload = {
            "text": (
                f":rotating_light: *{alert.severity.upper()} ALERT*\n"
                f"*Type:* {alert.alert_type}\n"
                f"*Service:* {alert.service or 'All services'}\n"
                f"*Message:* {alert.message}\n"
                f"*Metric value:* {alert.metric_value}\n"
                f"*Threshold:* {alert.threshold}\n"
                f"*Window:* {alert.window_seconds} seconds"
            )
        }

        try:
            response = requests.post(
                self.webhook_url,
                json=payload,
                timeout=5,
            )
            response.raise_for_status()

            logger.info(
                "Slack notification sent for alert id=%s",
                alert.id,
            )
        except requests.RequestException:
            # Notification failure must not interrupt log ingestion.
            logger.exception(
                "Failed to send Slack notification for alert id=%s",
                alert.id,
            )
