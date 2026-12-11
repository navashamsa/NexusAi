from backend.models.incident import Incident, IncidentStatus
from backend.models.validation import ValidationResult
from backend.services.incident_registry import incident_registry
from backend.simulator.enterprise import enterprise_simulator


class ValidationPreconditionError(RuntimeError):
    """Raised when an incident is not ready for validation."""


class ValidationAgent:
    def __init__(self):
        self.agent_id = "AGENT-004"
        self.agent_name = "Validation Agent"

    def validate(self, incident: Incident) -> ValidationResult:
        if incident.status != IncidentStatus.RECOVERING:
            raise ValidationPreconditionError(
                "Incident must have a completed recovery before validation."
            )

        service = enterprise_simulator.get_service(incident.service_id)

        if service is None:
            raise ValidationPreconditionError(
                f"Service {incident.service_id} was not found."
            )

        checks = {
            "service_healthy": service.status.value == "healthy",
            "response_time_available": service.response_time_ms > 0,
            "last_error_cleared": service.last_error is None,
        }
        passed = all(checks.values())
        incident_status = (
            IncidentStatus.RESOLVED.value
            if passed
            else IncidentStatus.ESCALATED.value
        )

        result = ValidationResult(
            incident_id=incident.incident_id,
            agent_id=self.agent_id,
            agent_name=self.agent_name,
            validation_status="passed" if passed else "failed",
            incident_status=incident_status,
            service_id=service.service_id,
            service_status=service.status.value,
            checks=checks,
            message=(
                "Service recovery validated successfully"
                if passed
                else "Service recovery validation failed; incident escalated"
            ),
        )

        incident_registry.update_validation(result)
        return result


validation_agent = ValidationAgent()
