
from datetime import datetime, timezone

from backend.models.incident import (
    Incident,
    IncidentSeverity,
)

from backend.models.service import ServiceStatus

from backend.models.event import (
    EventType,
    EventSeverity,
)

from backend.services.incident_registry import (
    incident_registry,
)

from backend.simulator.enterprise import (
    enterprise_simulator,
)
from backend.connectors.enterprise import EnterpriseConnector
from backend.connectors.factory import get_monitoring_connector
from backend.observability.alerts import alert_service


class MonitoringAgent:

    def __init__(self, connector: EnterpriseConnector | None = None):
        self.agent_id = "AGENT-001"
        self.agent_name = "Monitoring Agent"
        self.connector = connector or get_monitoring_connector()

    def classify_severity(self, service, event=None):
        if event is not None:
            severity_mapping = {
                EventSeverity.CRITICAL:
                    IncidentSeverity.CRITICAL,

                EventSeverity.ERROR:
                    IncidentSeverity.HIGH,

                EventSeverity.WARNING:
                    IncidentSeverity.MEDIUM,

                EventSeverity.INFO:
                    IncidentSeverity.LOW,
            }

            return severity_mapping[event.severity]

        if service.status == ServiceStatus.FAILED:
            return IncidentSeverity.HIGH

        if service.status == ServiceStatus.DEGRADED:
            return IncidentSeverity.MEDIUM

        return IncidentSeverity.LOW

    def find_latest_failure_event(
        self,
        service_id,
        events
    ):
        for event in events:
            if event.service_id != service_id:
                continue

            if event.event_type == EventType.SERVICE_RESTARTED:
                return None

            if event.event_type == EventType.FAILURE_INJECTED:
                return event

        return None

    def scan(self):
        services = self.connector.get_services()
        events = self.connector.get_events()

        created_incidents = []
        duplicate_incidents = []
        detected_failures = 0

        for service in services:

            if service.status not in (
                ServiceStatus.FAILED,
                ServiceStatus.DEGRADED,
            ):
                continue

            detected_failures += 1

            event = self.find_latest_failure_event(
                service.service_id,
                events
            )

            severity = self.classify_severity(
                service,
                event
            )

            incident = Incident(
                service_id=service.service_id,
                service_name=service.name,

                title=f"{service.name} operational failure",

                description=(
                    service.last_error
                    or "Abnormal service health detected"
                ),

                severity=severity,

                source_event_id=(
                    event.event_id if event else None
                ),

                failure_type=(
                    event.details.get("failure_type")
                    if event else None
                ),

                error_code=(
                    event.details.get("error_code")
                    if event else None
                ),

                evidence={
                    "service_status": service.status.value,
                    "response_time_ms":
                        service.response_time_ms,
                    "error_count": service.error_count,
                    "restart_count": service.restart_count,
                    "last_error": service.last_error,
                    "source_event": (
                        event.model_dump(mode="json")
                        if event else None
                    ),
                },
            )

            saved_incident, created = (
                incident_registry.create_incident(incident)
            )

            if created:
                created_incidents.append(saved_incident)
                alert_service.notify_incident(saved_incident)
            else:
                duplicate_incidents.append(
                    saved_incident.incident_id
                )

        return {
            "agent_id": self.agent_id,
            "agent_name": self.agent_name,
            "status": "completed",
            "services_scanned": len(services),
            "failures_detected": detected_failures,
            "incidents_created": len(created_incidents),
            "duplicates_skipped": len(duplicate_incidents),
            "incidents": created_incidents,
            "duplicate_incident_ids": duplicate_incidents,
            "scan_timestamp": datetime.now(
                timezone.utc
            ).isoformat(),
        }


monitoring_agent = MonitoringAgent()
