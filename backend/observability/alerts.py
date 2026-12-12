"""Optional incident alert routing through a generic webhook."""

from __future__ import annotations

import json
from dataclasses import dataclass
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from backend.config.settings import settings
from backend.models.incident import Incident


@dataclass(frozen=True)
class WebhookAlertSink:
    url: str
    timeout_seconds: float = 5.0

    def send(self, incident: Incident) -> bool:
        payload = json.dumps(
            {
                "event": "incident_created",
                "incident_id": incident.incident_id,
                "service_id": incident.service_id,
                "severity": incident.severity.value,
                "status": incident.status.value,
                "title": incident.title,
            }
        ).encode("utf-8")
        request = Request(
            self.url,
            data=payload,
            headers={"Accept": "application/json", "Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urlopen(request, timeout=self.timeout_seconds):
                return True
        except (HTTPError, URLError, TimeoutError):
            return False


class AlertService:
    def __init__(self, sink: WebhookAlertSink | None = None):
        self.sink = sink

    def notify_incident(self, incident: Incident) -> bool:
        if self.sink is None:
            return False
        return self.sink.send(incident)


def build_alert_service() -> AlertService:
    if not settings.alert_webhook_url:
        return AlertService()
    return AlertService(
        WebhookAlertSink(
            settings.alert_webhook_url,
            settings.alert_webhook_timeout_seconds,
        )
    )


alert_service = build_alert_service()
