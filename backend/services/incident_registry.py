
from threading import RLock

from backend.models.incident import (
    Incident,
    IncidentStatus,
)
from backend.models.investigation import InvestigationResult
from backend.models.recovery import RecoveryResult
from backend.models.validation import ValidationResult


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

    def update_investigation(self, result: InvestigationResult):
        with self._lock:
            incident = self._incidents.get(result.incident_id)

            if incident is None:
                return None

            incident.status = IncidentStatus.INVESTIGATING
            incident.root_cause = result.probable_root_cause
            incident.recommended_action = result.recommended_action
            incident.investigation_mode = result.mode.value
            incident.investigation_confidence = result.confidence
            incident.investigation_uncertainty = result.uncertainty
            incident.investigation_rationale = result.rationale
            incident.investigator_provider = result.provider
            incident.investigated_at = result.investigated_at
            incident.updated_at = result.investigated_at

            return incident.model_copy(deep=True)

    def update_recovery(self, result: RecoveryResult):
        with self._lock:
            incident = self._incidents.get(result.incident_id)

            if incident is None:
                return None

            incident.status = IncidentStatus(result.incident_status)
            incident.recovery_action = result.action.value
            incident.recovery_outcome = result.message
            incident.recovery_attempts += 1
            incident.updated_at = result.executed_at

            if result.executed:
                incident.recovery_executed_at = result.executed_at

            return incident.model_copy(deep=True)

    def update_validation(self, result: ValidationResult):
        with self._lock:
            incident = self._incidents.get(result.incident_id)

            if incident is None:
                return None

            incident.status = IncidentStatus(result.incident_status)
            incident.validation_status = result.validation_status
            incident.validation_message = result.message
            incident.validation_checks = result.checks
            incident.validated_at = result.validated_at
            incident.updated_at = result.validated_at

            if result.incident_status == IncidentStatus.RESOLVED.value:
                incident.resolved_at = result.validated_at

            return incident.model_copy(deep=True)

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
