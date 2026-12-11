
from threading import RLock

from backend.models.incident import (
    Incident,
    IncidentStatus,
)


class IncidentRegistry:

    def __init__(self):
        self._lock = RLock()
        self._incidents: dict[str, Incident] = {}

    def create_incident(self, incident: Incident):
        with self._lock:
            existing = self.find_active_incident(
                incident.service_id
            )

            if existing is not None:
                return existing, False

            self._incidents[incident.incident_id] = (
                incident.model_copy(deep=True)
            )

            return incident.model_copy(deep=True), True

    def get_all_incidents(self):
        with self._lock:
            return [
                incident.model_copy(deep=True)
                for incident in reversed(
                    list(self._incidents.values())
                )
            ]

    def get_incident(self, incident_id: str):
        with self._lock:
            incident = self._incidents.get(incident_id)

            if incident is None:
                return None

            return incident.model_copy(deep=True)

    def find_active_incident(self, service_id: str):
        with self._lock:
            for incident in self._incidents.values():
                if (
                    incident.service_id == service_id
                    and incident.status
                    != IncidentStatus.RESOLVED
                ):
                    return incident.model_copy(deep=True)

            return None

    def get_summary(self):
        incidents = self.get_all_incidents()

        summary = {
            "total_incidents": len(incidents)
        }

        for status in IncidentStatus:
            summary[status.value] = sum(
                incident.status == status
                for incident in incidents
            )

        return summary

    def reset(self):
        with self._lock:
            self._incidents.clear()


incident_registry = IncidentRegistry()
